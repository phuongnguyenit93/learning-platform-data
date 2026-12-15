# Closing Resource-Backed Streams with try-with-resources in Java

## 1. Goal: Release Resources When Data Processing Finishes

In Java, reading a file or traversing a directory often requires resources outside the JVM heap: file descriptors, OS handles, buffers, character decoders, or connections to data sources. Some resources remain live while the program processes elements from a `Stream`. If you finish using them without closing properly, the system can suffer:

- Exhausting file handles or file descriptors when serving many requests.
- Inability to delete, rename, or overwrite files when desired on some operating systems.
- Connections or buffers continuing to hold resources even after logical processing ends.
- Written data not finishing buffer flushing, leaving the target file truncated.
- I/O errors during closing being ignored or masking errors that happened during processing.

Java provides **try-with-resources** to bind resource lifetimes to a lexical block. Introduced in Java 7, this mechanism remains valid in Java 8 and newer JDKs, and is the default choice for resource-owning objects implementing `AutoCloseable` or `Closeable`.

Core example:

```java
Path path = Path.of("data.txt");
try (Stream<String> lines = Files.lines(path)) {
    long nonEmpty = lines.filter(s -> !s.isBlank()).count();
    System.out.println(nonEmpty);
}
```

This is an illustrative example requiring `data.txt` to exist and imports `java.nio.file.*`, `java.util.stream.*`. `Files.lines` returns a `java.util.stream.Stream<String>` **holding a file resource**; when the `try` block ends, the JVM calls `close()` on the stream, even if processing throws an exception or returns early.

**Direct topic:** "Closing resource-backed Streams with try-with-resources", under "Files and I/O". This lesson focuses on **Streams that genuinely own resources**, contrasting `java.io.InputStream/OutputStream` with `java.util.stream.Stream<T>`, closing contracts, usage scopes, close exceptions, and runnable code.

After studying, you should be able to answer accurately:

1. Which Streams must be closed? Which usually hold no off-JVM resources?
2. How do `Files.lines`, `Files.list`, and `Files.walk` return Streams, and why is `try` needed?
3. Does `BufferedReader.lines()` automatically make the Stream own the `BufferedReader`?
4. Does a terminal operation like `count()`, `findFirst()`, or `forEach()` close the Stream automatically?
5. With multiple resources, in what order are they closed?
6. If both the `try` body and `close()` throw errors, which error takes precedence?
7. How can an already-open resource appear in the `try` header since Java 9?
8. Who is responsible for closing when returning a Stream to a caller?
9. Does closing a writer mean atomic writes or guarantee data is durable on disk?
10. How do you automatically test **normal, short-circuit, exception, close failure, and initializer failure** cases?

## 2. Distinguishing the Two "Stream" Families in Java

The word `Stream` can confuse learners because Java has two distinct API families:

| API family | Example types | Role | When must it be closed? |
| --- | --- | --- | --- |
| Byte I/O stream | `InputStream`, `OutputStream`, `FileInputStream` | Reads/writes byte sequences from files, sockets, memory… | When owning a source/sink with closeable resources |
| Character I/O stream | `Reader`, `Writer`, `BufferedReader`, `BufferedWriter` | Reads/writes characters with charset/buffering | When owning a reader/writer with closeable resources |
| Data-processing Stream | `java.util.stream.Stream<T>` | Pipeline `filter/map/flatMap/count/findFirst…` | **Depends on source**: I/O-backed streams must be closed |
| Primitive processing stream | `IntStream`, `LongStream`, `DoubleStream` | Primitive pipelines, implements `BaseStream` | Depends on source, like `Stream<T>` |
| NIO directory stream | `DirectoryStream<Path>` | Iterates directory entries, implements `Closeable` | Must be closed after iteration |

### 2.1. `InputStream` Is Not `Stream<T>`

`java.io.InputStream` is an abstract class for reading **bytes**. It has no `filter` or `map` methods from the Stream API. `java.util.stream.Stream<String>` is an element-processing pipeline, and has no `InputStream.read(byte[])`.

Both have closing methods per their respective contracts, yet they **cannot substitute for each other** in API calls.

Examples:

```java
try (InputStream in = Files.newInputStream(path)) {
    int firstByte = in.read();
}
```

and:

```java
try (Stream<String> lines = Files.lines(path)) {
    Optional<String> firstLine = lines.findFirst();
}
```

Both snippets sit inside a method with `Path path` and proper imports. The first closes a **byte stream**. The second closes a **stream pipeline owning a file source**.

### 2.2. Collection Streams Usually Have No Resources to Close

```java
List<String> names = List.of("Lan", "Minh", "Hoa");

long count = names.stream()
        .filter(name -> name.length() >= 3)
        .count();
```

In this example the Stream comes from an in-memory `List` and opens no file descriptor. There is no need to write `try-with-resources` just to avoid "file leaks" because no file was opened. The `Stream` Javadoc explicitly notes that most streams from collections, arrays, or generating functions **do not need closing**.

Conversely:

```java
try (Stream<String> lines = Files.lines(path)) {
    // ...
}
```

requires managing the file handle lifecycle because the returned Stream is tied to an **open file**.

**Rule of thumb:** ask **whether the Stream's source holds an I/O resource**, rather than concluding that every `Stream<T>` must be closed or that every `Stream<T>` auto-closes when finished.

## 3. How Does Try-with-resources Actually Work?

Basic form:

```java
try (ResourceType resource = openResource()) {
    use(resource);
}
```

This is a template; `ResourceType` must implement `AutoCloseable`, and `openResource`/`use` must exist.

Resource initializer expressions are evaluated before the `try` body. Once a resource is initialized successfully, Java inserts closing logic on every exit path from the block, including when:

- Code finishes normally.
- A `return`/`break`/`continue` exits the block.
- Code in the body throws an exception.
- A resource **declared later** fails during initialization.
- Multiple resources must close and one `close()` call throws an exception.

If a resource in the header evaluates to `null`, `close()` is not called on it. To keep contracts clear, it is better for factories to return a valid object or throw, rather than returning an ambiguous `null`.

### 3.1. Difference from Manual `try/finally`

Not recommended to write manually every time:

```java
InputStream in = Files.newInputStream(path);
try {
    use(in);
} finally {
    in.close();
}
```

The manual approach can work for simple cases, yet handling **multiple resources, body errors, and close errors** properly is much trickier. In `try-with-resources`, the compiler generates closing logic and **suppressed exceptions** according to the Java Language Specification.

Use:

```java
try (InputStream in = Files.newInputStream(path)) {
    use(in);
}
```

when you are the **owner** of the stream. No extra `finally { in.close(); }` is needed, as that causes unnecessary double closing.

### 3.2. `Closeable` and `AutoCloseable`

- `AutoCloseable` has `void close() throws Exception`: the general interface for resources used in try-with-resources.
- `Closeable` in `java.io` extends `AutoCloseable` and has `close() throws IOException`: standard for I/O streams, readers, writers, and directory streams.
- `BaseStream` in the Stream API extends `AutoCloseable`; `close()` on this interface **declares no checked exception**.
- Individual implementations may have their own close behavior; do not assume no `close()` can ever fail.

Per the `AutoCloseable` contract, resource implementers should release resources promptly even if closing fails. **Not every `AutoCloseable` is idempotent**; call close repeatedly only if the specific implementation guarantees it is safe.

### 3.3. When Closing Happens

`close()` occurs **when exiting the `try` block**, not when `Files.lines(...)` returns, not after each element, and **not automatically merely because a terminal operation finishes**.

This is an advantage: you have a visually clear scope, letting reviewers see right away when the file is released.

## 4. Core Case: `Files.lines(Path)`

`Files.lines(Path)` opens a file and returns a `Stream<String>` that reads lines lazily. Current Java versions also provide the overload:

```java
Stream<String> lines(Path path) throws IOException;
Stream<String> lines(Path path, Charset cs) throws IOException;
```

These are abbreviated signatures; both are static methods on `Files`. The variant without a charset uses **UTF-8**.

### 4.1. Correct Pattern

```java
Path file = Path.of("logs", "service.log");

try (Stream<String> lines =
             Files.lines(file, StandardCharsets.UTF_8)) {
    long errors = lines
            .filter(line -> line.contains("ERROR"))
            .count();
    System.out.println(errors);
}
```

This illustrative snippet needs the file to exist and imports `java.nio.file.*`, `java.nio.charset.*`, `java.util.stream.*`. The stream is consumed **before the try block finishes**. Upon exiting the block, the file handle is closed.

### 4.2. Avoid Opening a File and Forgetting to Close

Anti-pattern:

```java
Stream<String> lines = Files.lines(file);
long errors = lines.filter(s -> s.contains("ERROR")).count();
// Never closed.
```

Even though `count()` finishes, the code never calls `lines.close()`. When many requests repeat this pattern, file handles can stay open longer than expected. Do not rely on the garbage collector "eventually cleaning up" instead of an explicit resource lifecycle.

### 4.3. Short-Circuit Operations Do Not Auto-Close Resources

`findFirst()`, `anyMatch()`, `findAny()`, and `limit(n)` typically do not read the entire source. Yet finishing the pipeline **does not call `close()` on a file-backed Stream**.

Correct:

```java
try (Stream<String> lines = Files.lines(file)) {
    Optional<String> firstError = lines
            .filter(s -> s.startsWith("ERROR"))
            .findFirst();
}
```

The `finally` generated by try-with-resources closes the file **even when only partially read**. Avoid concluding "once the matching line is found, the stream closes itself".

### 4.4. Files Can Change While the Stream Is Reading

The `Files.lines` Javadoc specifies that file content **should not be modified while executing the terminal operation**; if modified, results may be undefined per contract. Try-with-resources manages file handle lifecycle; **it does not provide an immutable snapshot or file lock**.

If the application needs a consistent version, design file publishing/renaming, snapshots, or transactions appropriately, not just a `try` block.

## 5. `Files.list`, `Files.walk`, and `Files.find`: Streams Holding Open Directories

Common NIO APIs:

```java
Stream<Path> list(Path dir) throws IOException;
Stream<Path> walk(Path start, FileVisitOption... options)
        throws IOException;
Stream<Path> find(Path start, int maxDepth,
        BiPredicate<Path, BasicFileAttributes> matcher,
        FileVisitOption... options) throws IOException;
```

These are abbreviated signatures on `Files`; `BasicFileAttributes` is in `java.nio.file.attribute` and `BiPredicate` is in `java.util.function`.

They can hold **directory handles** and traverse lazily. The Javadoc requires closing streams promptly, typically using try-with-resources.

### 5.1. Single-Level Directory Listing

```java
Path folder = Path.of("uploads");

try (Stream<Path> entries = Files.list(folder)) {
    List<String> names = entries
            .map(path -> path.getFileName().toString())
            .sorted()
            .toList();
    System.out.println(names);
}
```

`Files.list` lists only **direct entries** in the directory without recursing. `Stream.toList()` requires Java 16+, fitting the lesson's Java 17+ program.

**Do not write** `Files.list(folder).toList()` repeatedly without capturing/closing the stream; even a short expression can leak open directories.

### 5.2. Traversing a Directory Tree

```java
try (Stream<Path> paths = Files.walk(folder)) {
    long files = paths
            .filter(Files::isRegularFile)
            .count();
    System.out.println(files);
}
```

`Files.walk` walks the directory tree lazily and can open directory handles during traversal. Close the stream to release open directory handles. By default it does not follow symbolic links unless the appropriate option is passed; do not treat results as an immutable snapshot if the directory tree is updated concurrently.

### 5.3. `Files.find` Must Also Be Closed

`Files.find` returns a `Stream<Path>` matching a file-attribute predicate. It belongs to the same family as `Files.walk` and holds references to open directories. Pattern:

```java
try (Stream<Path> matches =
        Files.find(folder, 5,
                (path, attrs) -> attrs.isRegularFile())) {
    long count = matches.count();
}
```

This is a snippet with an existing `Path folder`, Java 17+.

### 5.4. Do Not Return `Files.walk` Directly Unless the Caller Knows to Close

Risk:

```java
public Stream<Path> findPaths(Path folder) throws IOException {
    return Files.walk(folder); // Transfers resource ownership to caller.
}
```

This is **not syntactically invalid**, yet the API is easy to misuse if callers do not know they must close it. If you intentionally return a `Stream`, **document ownership** and require callers to do:

```java
try (Stream<Path> paths = findPaths(folder)) {
    // Traverse immediately while open.
}
```

If callers only need a small list, consider collecting into a `List` inside try-with-resources in the service and returning **data detached from the resource**.

## 6. `BufferedReader.lines`: Close the `Reader`, Not Just the Pipeline

`BufferedReader` is a `Reader` owning an underlying I/O source. `reader.lines()` returns a `Stream<String>` to iterate lines.

Preferred pattern:

```java
try (BufferedReader reader =
        Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
    long count = reader.lines().count();
    System.out.println(count);
}
```

Here **reader** is the resource in the header. When `try` ends, `reader.close()` releases the file handle.

### 6.1. Pitfall: Closing Only the Stream Created from the Reader

Do not use the following pattern as a guarantee the reader is closed:

```java
BufferedReader reader =
        Files.newBufferedReader(file, StandardCharsets.UTF_8);

try (Stream<String> lines = reader.lines()) {
    System.out.println(lines.count());
}
// reader still needs closing; do not assume Stream.close() closes reader.
```

`BufferedReader.lines()` is not guaranteed to attach an `onClose` handler that closes the `Reader` itself. Manage the **`BufferedReader`** lifecycle explicitly.

If you want both reader and stream in the header, you can write:

```java
try (BufferedReader reader = Files.newBufferedReader(file);
     Stream<String> lines = reader.lines()) {
    long count = lines.count();
}
```

On exit, the stream closes first, then the reader closes. Still, with `Reader` owning the file source, **declaring only the reader** is usually simpler and sufficient.

### 6.2. `BufferedReader.readLine` Also Needs Closing

`readLine()` can be called in a loop without `java.util.stream.Stream`. The reader is still an I/O resource:

```java
try (BufferedReader reader = Files.newBufferedReader(file)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

This is illustrative code with an application-defined `process`. Same ownership rule as `reader.lines()`.

## 7. Reading `InputStream` and Writing `OutputStream` in try-with-resources

When handling binary data, choose `InputStream` and `OutputStream`. Since Java 9, `InputStream.transferTo(OutputStream)` transfers bytes between two streams:

```java
Path source = Path.of("input.bin");
Path target = Path.of("output.bin");

try (InputStream in = Files.newInputStream(source);
     OutputStream out = Files.newOutputStream(target)) {
    long copied = in.transferTo(out);
    System.out.println(copied);
}
```

This example assumes the source file exists and target creation is permitted. `Files.newInputStream` and `Files.newOutputStream` open resources; closing both happens in order: **`out.close()` first, `in.close()` second**.

### 7.1. Distinguishing `close` and `flush`

`OutputStream.flush()` requests pushing buffered bytes to the output destination per the implementation contract. `close()` ends the resource lifecycle, typically flushing corresponding buffers and then releasing the handle.

**Do not use `flush()` as a substitute for `close()`**. A flushed output stream can still hold a file descriptor or socket.

Conversely, **a successful `close` does not automatically guarantee all updates are durable on the storage device** or that a file replacement was atomic. If the system requires durability or atomic replacement, use appropriate APIs/protocols such as file-channel force or temp file + atomic move where supported by the filesystem; that is a separate problem beyond resource lifecycle.

### 7.2. If a Writer Fails During `close`

Some write failures only surface during `flush`/`close`. With try-with-resources, exceptions from `close` are propagated or recorded as suppressed depending on context. Never catch and ignore all `IOException`s just to let the app continue as if data were written successfully.

### 7.3. Process and Socket Streams

Streams from sockets, processes, or external connections also have resource ownership, yet closing effects can differ: closing a network stream might terminate part or all of the communication depending on implementation. Do not assume closing a wrapper only affects "one harmless object".

Before auto-closing, determine who owns the connection, whether other code still needs it, and whether half-close or a custom protocol is expected.

## 8. Charsets and Recommended Readers/Writers

In modern Java, **specify the charset explicitly** when data has a defined format, usually UTF-8:

```java
try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String firstLine = reader.readLine();
}
```

and:

```java
try (BufferedWriter writer =
             Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
    writer.write("Xin chào Java");
    writer.newLine();
}
```

Two illustrative examples with `Path path`, ensuring read/write logic uses the proper path. `newBufferedWriter` opens a write target and can create/overwrite files depending on options; verify overwrite rules when working with production files.

### 8.1. Do `Files.readString` / `Files.writeString` Require the Caller to Close?

Convenience methods like:

```java
String content = Files.readString(path, StandardCharsets.UTF_8);
Files.writeString(path, content, StandardCharsets.UTF_8);
```

manage file resources internally during the call. They **do not return an open Stream** for the caller to close. They fit moderate files, though they read the entire file into memory; for large files or streaming needs, consider `Files.lines`/`BufferedReader` inside try-with-resources.

### 8.2. `Files.readAllLines` Also Does Not Return an Open Stream

`Files.readAllLines(path, charset)` returns a `List<String>` containing the contents read into memory, not a file-backed `Stream<String>` needing caller cleanup. Unlike `Files.lines(path)`, which returns a lazy `Stream` that must be closed.

Table:

| API | Result | Caller must close result? | Notes |
| --- | --- | --- | --- |
| `Files.lines(path)` | Lazy `Stream<String>` | **Yes** | Stream tied to file handle |
| `Files.newBufferedReader(path)` | `BufferedReader` | **Yes** | Reader holds file |
| `BufferedReader.lines()` | `Stream<String>` over reader | **Close owning reader** | Does not transfer reader ownership |
| `Files.readAllLines(path)` | `List<String>` | No | Reads everything into memory |
| `Files.readString(path)` | `String` | No | Reads everything into memory |
| `Files.writeString(path,text)` | `Path` | No | Resource managed inside method |
| `Files.list(dir)` | Lazy `Stream<Path>` | **Yes** | Stream tied to directory |
| `Files.walk(dir)` | Lazy `Stream<Path>` | **Yes** | Can open multiple directories |
| `Files.find(dir,depth,predicate)` | Lazy `Stream<Path>` | **Yes** | Similar to `walk` |
| `list.stream()` | Stream from in-memory List | Usually no | No I/O ownership |

**Note:** "No need for caller to close" does not mean the file cannot fail. `Files.readString` and `writeString` can still throw `IOException`, yet they do not hand an open resource to the caller across multiple operations.

## 9. Multiple Resources in One `try`: Closed Right to Left

`try-with-resources` can declare multiple `AutoCloseable` objects separated by semicolons:

```java
try (InputStream in = Files.newInputStream(source);
     OutputStream out = Files.newOutputStream(target)) {
    in.transferTo(out);
}
```

Per the Java Language Specification:

1. Resources are **initialized left to right**: `in`, then `out`.
2. Upon exit, resources **are closed in reverse order**: `out.close()`, then `in.close()`.
3. If closing one resource throws an error, Java **still attempts to close** the other successfully initialized resources.
4. If the second resource **fails initialization**, the first already-opened resource is closed automatically.

This properly manages both layered resources and independent resources.

### 9.1. Illustrating Deterministic Order

A mock resource that only logs events:

```java
final class LoggedResource implements AutoCloseable {
    private final String name;
    private final List<String> events;

    LoggedResource(String name, List<String> events) {
        this.name = name;
        this.events = events;
        events.add("open:" + name);
    }

    @Override
    public void close() {
        events.add("close:" + name);
    }
}
```

Then:

```java
List<String> events = new ArrayList<>();

try (LoggedResource a = new LoggedResource("A", events);
     LoggedResource b = new LoggedResource("B", events)) {
    events.add("body");
}

System.out.println(events);
```

Output:

```text
[open:A, open:B, body, close:B, close:A]
```

This is a split snippet illustration requiring `import java.util.*`; the full runnable example in section 18 includes an equivalent mock resource and tests errors as well.

### 9.2. Should You Declare Both Wrapper and Underlying Source in the Same Header?

Example:

```java
try (InputStream raw = Files.newInputStream(file);
     BufferedInputStream buffered = new BufferedInputStream(raw)) {
    // Read from buffered.
}
```

`BufferedInputStream.close()` closes the underlying `raw` source by implementation. On try exit, Java closes `buffered` and then closes `raw` again. For standard classes supporting repeated close, this usually causes no issue, yet **do not generalize double-close safety to every kind of resource**.

A simpler pattern when the wrapper owns the source:

```java
try (BufferedInputStream in = new BufferedInputStream(
        Files.newInputStream(file))) {
    // Read from in.
}
```

In this case, closing the **outermost wrapper** closes the inner source. Use this pattern only when the wrapper's contract confirms it owns and closes that source. If the wrapper **should not** close a caller-owned source, design ownership differently.

## 10. Body Errors vs. Close Errors: Suppressed Exceptions

One of the finest parts of try-with-resources is **error precedence**.

Suppose:

- Inside the `try` body, code throws `IllegalStateException("body-failed")`.
- Resource Y fails to close with `IOException("close-Y")`.
- Resource X fails to close with `IOException("close-X")`.

Instead of letting the last close error **hide the primary error**, Java:

1. Propagates the primary body error: `IllegalStateException("body-failed")`.
2. Adds `close-Y` and `close-X` to the primary error's **suppressed** list, in the order encountered while closing resources.
3. Lets callers inspect them via `Throwable.getSuppressed()`.

```java
try (Resource x = openX();
     Resource y = openY()) {
    throw new IllegalStateException("body-failed");
} catch (IllegalStateException error) {
    Throwable[] suppressed = error.getSuppressed();
    // Can include close failures for Y then X.
}
```

This is an **illustrative pattern** assuming the factories and `Resource` exist.

### 10.1. Suppressed vs. Cause

- **Cause** (`getCause()`) is the underlying reason for an exception **wrapped by another exception**, such as an `IOException` wrapped in an `UncheckedIOException`.
- **Suppressed exceptions** (`getSuppressed()`) are independent errors arising during cleanup that are preserved so **the primary error is not lost**.

An exception can have **both** a cause and suppressed exceptions simultaneously. Do not substitute `getSuppressed()` for `getCause()` or vice versa.

### 10.2. When the Body Succeeds Yet `close` Fails

If the body succeeds yet a resource's `close()` throws an exception, the close exception becomes the **primary propagated exception**. If multiple resources fail on close, one is chosen as primary and subsequent close errors are suppressed in closing order.

Therefore, "try-with-resources always swallows close errors" is **false**. It manages error precedence cleanly and does not turn resource-closing failures into successes.

### 10.3. Full Visibility in Logging

When handling exceptions:

```java
catch (IOException error) {
    logger.error("I/O operation failed", error);
}
```

This is a snippet with an application-provided `logger`. Standard logging libraries typically print suppressed exceptions in stack traces; for programmatic diagnostics, inspect `error.getSuppressed()`. Do not log only `error.getMessage()` and discard the entire cause/suppressed chain.

### 10.4. Do Not Catch `Throwable` and Ignore It

Do not write:

```java
catch (Throwable ignored) {
    // Ignores everything, including critical I/O errors.
}
```

In Java, catching every `Throwable` can swallow severe conditions that should never be ignored. In data-processing code, catch the checked/unchecked exceptions that business logic genuinely understands and report errors with context. Resources still close even when exceptions propagate.

## 11. Failure When Initializing a Second Resource

Consider:

```java
try (Resource first = openFirst();
     Resource second = openSecond()) {
    use(first, second);
}
```

If `openFirst()` succeeds yet `openSecond()` throws an exception **before returning a Resource**, Java automatically closes `first`. The `try` body **does not run**.

If `first.close` also fails, that close error may be attached as suppressed on `second`'s initialization error.

This is how try-with-resources prevents leaks in multi-step initialization chains. In manual code, you would need proper nested `try`/`finally` blocks to avoid forgetting to close `first` when opening `second` fails.

### 11.1. Null Resources

If an initializer returns `null` instead of throwing an error, try-with-resources does not call `close()` on the null variable. However, code inside may still hit `NullPointerException` when using it. Resource-managing factories should **return a valid object or throw clearly**, never using `null` to signify file-open failure.

## 12. Java 9+ Syntax: `try` with Existing Effectively Final Variables

Since **Java 9**, a resource can be a variable **already declared beforehand**, provided it is `final` or **effectively final** (never reassigned) and definitely assigned.

Java 17+ example:

```java
BufferedReader reader =
        Files.newBufferedReader(file, StandardCharsets.UTF_8);

try (reader) {
    String first = reader.readLine();
}
```

Compare with declaring directly in the header:

```java
try (BufferedReader reader =
        Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
    String first = reader.readLine();
}
```

Both automatically close the resource at scope exit. However, if a `reader` variable already exists and is not owned by this method, **do not arbitrarily put it into `try(reader)`**, as doing so revokes the caller's ability to use the reader after the method returns.

### 12.1. What Is "Effectively Final"?

```java
BufferedReader reader = Files.newBufferedReader(file);
try (reader) {
    // ...
}
```

`reader` is never reassigned, so it is effectively final.

Conversely:

```java
BufferedReader reader = Files.newBufferedReader(file);
reader = Files.newBufferedReader(otherFile); // Reassigned.
// try (reader) { ... } // Compile error because not effectively final.
```

This is an intentional **compile error** example, not standalone runnable. Beyond the compile error, reassigning after opening risks leaking the first reader without closing it. Use a fresh variable per resource and keep scopes short.

### 12.2. Note on the Java 8 Module Name

This lesson belongs to the Java 8 module because many `Stream` and `Files.lines/list/walk` APIs appeared in Java 8. However, `try (existingResource)` syntax was **added in Java 9**, absent in original Java 8. If your source level must strictly be `--release 8`, declare the resource directly in the header; do not use Java 9 syntax or Java 16's `Stream.toList()`.

In this lesson's complete program, **Java 17+** is required, so this Java 9 syntax is used and explained clearly.

## 13. A Stream Terminal Operation Does Not Mean Close

This is core for `java.util.stream.Stream`.

### 13.1. Pipeline Completes Yet the File Remains Open If Unclosed

```java
Stream<String> lines = Files.lines(file);

long count = lines.count();
// count finished, yet lines.close() is still needed if this is an I/O-backed stream.
```

Completing a terminal operation prevents the stream from being validly reused per contract, yet **does not automatically call `close`** just because `count` finished. Avoid relying on implementation quirks without an ownership protocol.

### 13.2. Use try-with-resources for All Exit Paths

```java
try (Stream<String> lines = Files.lines(file)) {
    if (someCondition) {
        return lines.findFirst().orElse(null);
    }
    return lines.filter(s -> !s.isBlank()).findFirst().orElse(null);
}
```

This is an illustrative method returning `String`, with `file`/`someCondition` already available. Whichever `return` executes, the JVM still calls `lines.close()`.

### 13.3. A Stream Cannot Be Reused After a Terminal Operation

Example:

```java
try (Stream<String> lines = Files.lines(file)) {
    long all = lines.count();
    // long second = lines.count(); // Wrong: cannot reuse stream.
}
```

You must create a new stream for a new pipeline; if a file resource needs reopening, read from `Files.lines(file)` in a fresh try-with-resources rather than reusing a consumed stream.

### 13.4. Closing After Short-Circuiting Still Matters

If a pipeline uses:

```java
try (Stream<String> lines = Files.lines(file)) {
    return lines
            .filter(s -> s.contains("FATAL"))
            .findAny()
            .isPresent();
}
```

this illustrative snippet needs only one matching line to stop. Yet the file-backed Stream still must be closed. **Do not wait to read the whole file before closing**, since short-circuiting is often the whole point of lazy traversal.

## 14. `Stream.onClose()`: Hook Called on Actual Close

`BaseStream.onClose(Runnable closeHandler)` registers a handler that runs when the Stream is closed. It is not a "terminal operation finished" callback.

Example:

```java
AtomicInteger closed = new AtomicInteger();

try (Stream<String> values =
        Stream.of("A", "B").onClose(closed::incrementAndGet)) {
    System.out.println(values.findFirst().orElseThrow());
}

System.out.println(closed.get()); // 1.
```

In this example, `Stream.of` holds no file handle, yet we attach an `onClose` hook to demonstrate lifecycle. The handler runs only when `values` is closed by try-with-resources.

### 14.1. `onClose` Does Not Mean "Auto-Close"

Wrong:

```java
Stream<String> stream = Files.lines(file)
        .onClose(() -> log("closed"));

stream.count();
// Handler is not guaranteed to run if close is never called.
```

`onClose` only registers an action to run when `close` happens. To ensure the handler runs and the file is released, you still need `try-with-resources` or `close()` with proper ownership.

### 14.2. Multiple `onClose` Handlers

According to the Javadoc, close handlers execute in **registration order**; if one handler throws an exception, remaining handlers still run and subsequent exceptions may be attached as suppressed. Do not write handlers containing complex logic, blocking network calls, or attempts to reuse the closed stream.

### 14.3. `Stream.map`/`filter` Are Not New Resource Ownership Boundaries

When writing:

```java
try (Stream<String> lines = Files.lines(file)) {
    long n = lines
            .filter(s -> !s.isBlank())
            .map(String::trim)
            .count();
}
```

the intermediate operations are part of the same pipeline. You do not declare additional resources for each `filter` or `map`. Closing the root I/O-backed stream in try-with-resources is the clean, manageable pattern.

**Do not detach the pipeline from the scope** and close the source prematurely, because lazy operations execute only when the terminal operation is called.

## 15. API Boundaries and Ownership: Who Must Close?

A design can **create and process the resource inside the same method**:

```java
long countNonEmpty(Path file) throws IOException {
    try (Stream<String> lines = Files.lines(file)) {
        return lines.filter(s -> !s.isBlank()).count();
    }
}
```

Here the service opens, uses, and closes the stream; the caller receives only primitive `long` and cannot accidentally use a closed resource.

Or the service **returns a Stream**:

```java
Stream<String> streamLines(Path file) throws IOException {
    return Files.lines(file);
}
```

Now ownership is **transferred to the caller**. Document the contract:

> The caller must close the Stream with try-with-resources after consumption; lazy operations are valid only before close.

Correct caller:

```java
try (Stream<String> stream = streamLines(file)) {
    List<String> lines = stream.limit(10).toList();
}
```

### 15.1. Pitfall: Returning an Already-Closed Stream

Wrong:

```java
Stream<String> badStream(Path file) throws IOException {
    try (Stream<String> lines = Files.lines(file)) {
        return lines; // Returns a reference that closes right as the block exits.
    }
}
```

The caller receives a dead stream and can hit `IllegalStateException` at the terminal operation. Either return **materialized data** from inside the block, or return a **live stream and transfer ownership** as in the previous pattern.

### 15.2. Pitfall: Accidentally Closing a Borrowed Resource

Suppose a caller already has a reader it plans to keep using:

```java
long countBorrowed(BufferedReader reader) {
    return reader.lines().count();
}
```

This example **does not own the reader** and does not close it. Still, it **consumes the reader's contents**, so document the read position after the method runs. Do not put `reader` inside `try (reader)` if the caller expects to keep using it.

If a method accepts a reader and intends to close it after use, explicitly state that it **takes ownership**, e.g., naming it `consumeAndCloseReader` or stating it in Javadoc.

### 15.3. Preferred Design Direction

- Low-level APIs return I/O-backed Streams when callers need lazy processing and accept the ownership contract.
- High-level service APIs should usually return **completed data** or a scope-managing object so fewer callers have to remember to close.
- Do not store a singleton `Stream<String>` field from `Files.lines` and share it across requests; Streams are not meant for repeated/multi-pass consumption, and file handles have their own lifecycle.
- If caching is needed, cache **the read data** or design a cache with an explicit lifecycle, never cache an indefinitely open stream.

## 16. Handling I/O Errors: Checked `IOException` and `UncheckedIOException`

`Files.lines(file)` can throw **`IOException` when opening the file**. Because it is a lazy stream, file-reading errors occur **after the method has returned**, while you invoke the terminal operation.

With stream-backed I/O APIs, read errors inside the pipeline can surface as **`UncheckedIOException`** because pipeline functions do not declare checked `IOException`.

Example:

```java
try (Stream<String> lines = Files.lines(file)) {
    long count = lines.count();
} catch (UncheckedIOException error) {
    IOException cause = error.getCause();
    // Handle I/O error occurring during traversal.
} catch (IOException error) {
    // Handle file-open error.
}
```

This is a general illustration; exact exception details depend on the API and actual situation. Code must import `java.io.*` and `java.nio.file.*`.

**Note:** in Java, `UncheckedIOException` extends `RuntimeException`, not `IOException`; catching `IOException` alone misses I/O errors wrapped inside the pipeline.

### 16.1. Do Not Catch and Silently Return Misleading Numbers

Wrong in business logic:

```java
try (Stream<String> lines = Files.lines(file)) {
    return lines.count();
} catch (Exception error) {
    return 0; // Confuses an I/O failure with a 0-line file.
}
```

If the file fails to open or fails mid-read, returning 0 hides the error and makes metrics look valid. Fall back only when the domain truly permits it, and distinguish "no data" from "read failed".

### 16.2. Closing Itself Can Raise Errors

Even when the entire body succeeds, `close()` can throw per implementation. With `InputStream`/`Reader`/`Writer`, the error is typically `IOException`; with `Stream.close` declaring no checked exception, the error can be wrapped in an unchecked type.

Do not assume try-with-resources **always guarantees the operation succeeded**. It guarantees an attempt to close per contract, not turning an underlying failure into valid data.

### 16.3. `InterruptedException` and Resource Closing

A task may be interrupted while executing; if an exception exits the `try` body, opened resources still close per rule. However, try-with-resources does not automatically abort external asynchronous I/O and does not replace network-client timeouts or cancellation.

When implementing `AutoCloseable.close()` yourself, Javadoc advises against throwing `InterruptedException` from `close` because interactions with interrupted status and suppression can cause unpredictable behavior.

## 17. Key Operational Principles

### 17.1. Avoid Holding File Handles Too Long

Do not open `Files.lines` at the start of an HTTP request and perform lots of unrelated work before consuming it; keep the `try` scope tight around reading data. Do not make slow network/database I/O calls inside a `filter` callback unnecessarily: the file-source stream keeps the handle open throughout the terminal operation.

### 17.2. Keeping Large Files Under Control

`Files.readAllLines` and `Files.readString` are convenient yet load the whole content into memory. For large files, stream/split by line when appropriate; still close them. Lazy processing by itself **does not guarantee constant memory** if the pipeline includes `sorted()`, `distinct()`, `toList()`, or large aggregations; evaluate stateful behavior and output size.

### 17.3. Do Not Assume Deleting Open Files Behaves Identically Across OSes

Operating systems differ in file-locking and unlink semantics. For portable code, finish processing and close the stream before calling `Files.delete` or `Files.move` whenever possible. Do not rely on one Linux or Windows machine's behavior as a universal contract.

### 17.4. Closing a Wrapper May Close the Underlying Source

For instance, a `BufferedReader` built over an `InputStreamReader` wrapping an `InputStream`. Closing the outer wrapper in standard implementations closes the underlying source. If you do not want to close the underlying source (such as `System.in`), remember that the outer wrapper can claim ownership.

### 17.5. Do Not Accidentally Close `System.in`/`System.out`

`System.in` and `System.out` are process-wide streams provided by the runtime. In typical applications, do not write:

```java
try (InputStream in = System.in) {
    // After the block, System.in is closed for the rest of the program.
}
```

Or:

```java
try (PrintStream out = System.out) {
    out.println("hello");
}
```

Syntactically valid, yet **closing a shared global stream** affects the entire application. Only close resources that your method/module actually owns. To write to `System.out`, simply use it without closing after every call.

### 17.6. File Copy and Atomic Write Are Different Requirements

`try-with-resources` guarantees closing `InputStream`/`OutputStream` upon completion, yet does not guarantee all-or-nothing updates to the target file. If the program crashes mid-way, the target may hold partial data.

When updating critical configuration files:

1. Write data to a **temporary file** on the same filesystem when appropriate.
2. Close the writer/output stream cleanly.
3. Verify content/metadata if business rules require it.
4. Use `Files.move` with `ATOMIC_MOVE` if supported by the filesystem, handling `AtomicMoveNotSupportedException`.
5. Maintain backup/rollback/durability policies if needed.

This is an operational complement, not a replacement for closing rules.

## 18. Complete Java 17+ Program: Read/Write, Multiple Resources, and Suppressed Exceptions

Create file **`ResourceStreamDemo.java`**. The program:

- Creates a temporary directory and a UTF-8 file containing lines including a blank line.
- Uses `Files.lines` to count non-empty lines and find the first with `findFirst`.
- Uses `BufferedReader.lines()` while managing closing of the reader itself.
- Uses `BufferedWriter` to write text and verifies contents after close.
- Copies bytes via `InputStream.transferTo(OutputStream)` inside one `try` with two resources.
- Lists/walks the directory via `Files.list` and `Files.walk`, closing Streams in proper scope.
- Attaches `Stream.onClose` to verify the hook runs upon close.
- Uses mock resources to verify close order is **reverse of open order**.
- Verifies the body error is preserved and close errors appear in `getSuppressed()`.
- Verifies that when a later resource's initializer fails, the earlier resource still closes.
- Uses Java 9 `try(existing)` syntax for an effectively final resource.
- Deletes the temporary directory in `finally` using a separate `Files.walk` inside try-with-resources.

```java
import java.io.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;
import java.util.concurrent.atomic.*;

public class ResourceStreamDemo {
    static final class LoggedResource implements AutoCloseable {
        final String name;
        final List<String> events;
        final boolean failOnClose;

        LoggedResource(String name,
                       List<String> events,
                       boolean failOnClose) {
            this.name = name;
            this.events = events;
            this.failOnClose = failOnClose;
            events.add("open:" + name);
        }

        void touch() {
            events.add("use:" + name);
        }

        @Override
        public void close() throws IOException {
            events.add("close:" + name);
            if (failOnClose) {
                throw new IOException("close-" + name);
            }
        }
    }

    static LoggedResource failToOpenSecond() throws IOException {
        throw new IOException("open-second-failed");
    }

    static void require(boolean ok, String why) {
        if (!ok) {
            throw new AssertionError(why);
        }
    }

    static void deleteTree(Path root) throws IOException {
        if (root == null || !Files.exists(root)) {
            return;
        }
        try (Stream<Path> walk = Files.walk(root)) {
            for (Path path : walk
                    .sorted(Comparator.reverseOrder())
                    .toList()) {
                Files.deleteIfExists(path);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory(
                "java-twr-stream-");
        try {
            Path file = root.resolve("words.txt");
            Files.writeString(file,
                    "alpha\n\nbeta\nalpha\n",
                    StandardCharsets.UTF_8);

            try (Stream<String> lines =
                    Files.lines(file, StandardCharsets.UTF_8)) {
                long count = lines
                        .filter(s -> !s.isBlank())
                        .count();
                require(count == 3, "nonEmpty");
                System.out.println("nonEmptyLines=" + count);
            }

            try (Stream<String> lines = Files.lines(file)) {
                String first = lines
                        .filter(s -> !s.isBlank())
                        .findFirst()
                        .orElseThrow();
                System.out.println("firstNonEmpty=" + first);
            }

            try (BufferedReader reader =
                    Files.newBufferedReader(
                            file, StandardCharsets.UTF_8)) {
                System.out.println("bufferedReaderLines="
                        + reader.lines().count());
            }

            Path out = root.resolve("out.txt");
            try (BufferedWriter writer =
                    Files.newBufferedWriter(
                            out, StandardCharsets.UTF_8)) {
                writer.write("OUT");
                writer.newLine();
            }

            System.out.println("writtenText="
                    + Files.readString(
                            out, StandardCharsets.UTF_8)
                            .strip());

            Path copy = root.resolve("copy.txt");
            long bytesCopied;
            try (InputStream in = Files.newInputStream(file);
                 OutputStream outBinary =
                         Files.newOutputStream(copy)) {
                bytesCopied = in.transferTo(outBinary);
            }

            require(bytesCopied == 18
                    && Files.mismatch(file, copy) == -1,
                    "copy");
            System.out.println("copyBytes=" + bytesCopied);
            System.out.println("copyMatches="
                    + (Files.mismatch(file, copy) == -1));

            try (Stream<Path> entries = Files.list(root)) {
                System.out.println("listedFiles="
                        + entries
                                .map(p -> p.getFileName().toString())
                                .sorted()
                                .toList());
            }

            try (Stream<Path> walked = Files.walk(root)) {
                System.out.println("walkedPaths="
                        + walked.count());
            }

            AtomicInteger closes = new AtomicInteger();
            try (Stream<String> values = Stream
                    .of("x", "y")
                    .onClose(closes::incrementAndGet)) {
                System.out.println("collectionStreamFirst="
                        + values.findFirst().orElseThrow());
            }
            System.out.println("onCloseCount=" + closes.get());

            List<String> events = new ArrayList<>();
            try (LoggedResource a =
                         new LoggedResource(
                                 "A", events, false);
                 LoggedResource b =
                         new LoggedResource(
                                 "B", events, false)) {
                a.touch();
                b.touch();
            }
            System.out.println("closeOrder="
                    + String.join(",", events));

            List<String> failureEvents = new ArrayList<>();
            String primary = "none";
            List<String> suppressed = new ArrayList<>();

            try (LoggedResource x =
                         new LoggedResource(
                                 "X", failureEvents, true);
                 LoggedResource y =
                         new LoggedResource(
                                 "Y", failureEvents, true)) {
                throw new IllegalStateException("body-failed");
            } catch (IllegalStateException error) {
                primary = error.getMessage();
                for (Throwable item : error.getSuppressed()) {
                    suppressed.add(item.getMessage());
                }
            }

            require(primary.equals("body-failed")
                    && suppressed.equals(
                            List.of("close-Y", "close-X")),
                    "suppression");
            System.out.println("primaryFailure=" + primary);
            System.out.println("suppressedCloseFailures="
                    + suppressed);
            System.out.println("failureCloseOrder="
                    + String.join(",", failureEvents));

            List<String> initEvents = new ArrayList<>();
            String init = "none";
            try (LoggedResource first =
                         new LoggedResource(
                                 "first", initEvents, false);
                 LoggedResource second = failToOpenSecond()) {
                first.touch();
            } catch (IOException error) {
                init = error.getMessage();
            }
            System.out.println("initializationFailure=" + init);
            System.out.println("openedBeforeFailure="
                    + String.join(",", initEvents));

            LoggedResource existing =
                    new LoggedResource(
                            "existing", new ArrayList<>(), false);
            List<String> existingEvents = existing.events;

            try (existing) {
                existing.touch();
            }
            System.out.println("existingResource="
                    + String.join(",", existingEvents));

            System.out.println("ALL CHECKS PASSED");
        } finally {
            deleteTree(root);
        }
    }
}
```

Run with JDK 17 or higher:

```bash
javac ResourceStreamDemo.java
java ResourceStreamDemo
```

**Exact stdout**, without printing the random temporary directory path:

```text
nonEmptyLines=3
firstNonEmpty=alpha
bufferedReaderLines=4
writtenText=OUT
copyBytes=18
copyMatches=true
listedFiles=[copy.txt, out.txt, words.txt]
walkedPaths=4
collectionStreamFirst=x
onCloseCount=1
closeOrder=open:A,open:B,use:A,use:B,close:B,close:A
primaryFailure=body-failed
suppressedCloseFailures=[close-Y, close-X]
failureCloseOrder=open:X,open:Y,close:Y,close:X
initializationFailure=open-second-failed
openedBeforeFailure=open:first,close:first
existingResource=open:existing,use:existing,close:existing
ALL CHECKS PASSED
```

### 18.1. Explaining the `Files.lines` Section

`Files.writeString` creates a file with four logical lines: `"alpha"`, a blank line, `"beta"`, `"alpha"`. Filtering `!isBlank()` yields **3 lines**, whereas `reader.lines().count()` counts the blank line too, yielding **4**. The first non-empty line is `"alpha"`.

When both `try` blocks for `Files.lines` finish, the streams are closed. Notably, `findFirst` does not need to read to EOF, yet still closes thanks to try-with-resources.

### 18.2. Explaining the Write and Copy Section

`BufferedWriter` writes `"OUT"` and a newline, then closes before `Files.readString` reads the content back. `strip()` returns `"OUT"`.

The UTF-8 source file uses only ASCII characters and `\n` newlines, totaling **18 bytes**. `InputStream.transferTo` copies 18 bytes; `Files.mismatch(file,copy)==-1` verifies there is no difference according to the API.

`Files.mismatch` was added in Java 12, matching the Java 17+ target of this example. On original Java 8, you can compare byte arrays instead, though no change is needed here.

### 18.3. Explaining the Directory Section

When `Files.list(root)` runs, there are three files: `copy.txt`, `out.txt`, `words.txt`. The `sorted()` pipeline ensures deterministic filename order in output. `Files.walk(root)` counts both the root path and the three files beneath it, totaling **4**. Both directory streams are closed in `try`.

### 18.4. Explaining `onClose`

The stream from `Stream.of("x","y")` holds no file to release, yet the `onClose` handler counts **1** because the `try` block calls `close()` once. `findFirst` does not trigger the handler on its own; it triggers when the resource scope closes.

### 18.5. Explaining Reverse Close Order

`open:A,open:B,use:A,use:B,close:B,close:A` shows left-to-right opening and right-to-left closing. Closing order is language-defined, independent of thread scheduling.

### 18.6. Explaining Suppressed Exceptions

The primary error `"body-failed"` propagates. Both `close()` calls throw `IOException("close-Y")` and `IOException("close-X")`, preserved in the suppressed list in order **Y then X**. This is why try-with-resources beats manual cleanup that can easily lose the initial error.

### 18.7. Explaining Initializer Failure

`first` opens successfully, and `failToOpenSecond()` throws `IOException("open-second-failed")`. The body never runs, yet `first.close()` still executes. The log `open:first,close:first` confirms this.

### 18.8. Explaining `try(existing)`

`existing` was created outside the `try`; the variable is effectively final. Java 9+ allows writing `try (existing)`; when leaving scope, `close` executes. Do not use this pattern on a resource "borrowed" from a caller if the method does not own it.

### 18.9. Why `deleteTree` Also Must Close `Files.walk`

`deleteTree` creates a `Stream<Path>` from `Files.walk(root)` and collects `sorted(reverseOrder())` to delete files before directories. It also uses try-with-resources to close directory handles so cleanup itself does not introduce a second leak.

In large applications, consider cleanup error handling and tree-size bounds. This demo creates a tiny temp directory, so collecting with `toList` is appropriate.

## 19. Common Mistakes to Avoid

### Mistake 1: Thinking Every `Stream<T>` Needs Closing

Streams from `List.stream()` generally hold no file descriptor; closing is needed for **I/O-backed sources** or `onClose` handlers. **Fix:** check the source and ownership rather than applying a vague rule based on type name.

### Mistake 2: Thinking Terminal Operations Auto-Close `Files.lines`

`count/forEach/findFirst` do not guarantee file closure. **Fix:** wrap all consumption in `try (Stream<String> lines = Files.lines(...))`.

### Mistake 3: Using `Files.list` or `Files.walk` Without Closing

These operations can hold directory handles; **the returned stream must be closed** after traversal. Do not repeatedly call `Files.walk(root).count()` inline without capturing and closing the stream.

### Mistake 4: Closing Only the `BufferedReader.lines` Stream, Not the Reader

`BufferedReader` is the file-owning resource; the stream from `reader.lines()` is not guaranteed to close the reader. **Fix:** place the reader in try-with-resources.

### Mistake 5: Returning an Already-Closed `Files.lines` Stream

`return lines` inside `try` closes the resource before the caller uses it. **Fix:** materialize results inside `try`, or return a live stream and document that the caller must close it.

### Mistake 6: Forgetting Ownership When an API Returns a `Stream`

Callers do not know they must close it, easily leaking files. **Fix:** clear Javadoc, scoped callbacks, or APIs returning Lists/summaries as appropriate.

### Mistake 7: Closing Global Streams `System.in`/`System.out`

These are process-wide shared resources. **Fix:** close only resources you truly own; avoid cutting off I/O for other parts of the program.

### Mistake 8: Thoughtlessly Closing Both Wrapper and Underlying Resource

Double closing may be harmless for some standard classes, yet is not guaranteed across all `AutoCloseable`s. **Fix:** when a wrapper owns the source, usually manage only the outermost wrapper.

### Mistake 9: Using `flush` Instead of `close`

`flush` does not release file handles. **Fix:** always end writer/output lifecycles with `close` per contract.

### Mistake 10: Thinking `close` Guarantees Atomic/Durable File Updates

Closing a writer does not make multi-byte writes transactional. **Fix:** use temp files/atomic moves/durability protocols if business logic requires them.

### Mistake 11: Ignoring `IOException` During Closing

A close failure can mean data was not completely written. **Fix:** handle/propagate errors properly; check suppressed exceptions when the body also failed.

### Mistake 12: Confusing `getCause` and `getSuppressed`

Cause is a wrapped underlying error; suppressed errors are cleanup errors retained when another exception took precedence. **Fix:** understand both for debugging.

### Mistake 13: Writing Manual `finally` That Lets Close Errors Mask Body Errors

Without suppression logic, close exceptions can wipe out primary error context. **Fix:** prefer try-with-resources.

### Mistake 14: Opening Two Resources and Closing Only If Both Succeed

If opening the second resource fails, the first can leak. **Fix:** declare both in the same try-with-resources so Java closes already-opened resources.

### Mistake 15: Returning/Throwing Early and Bypassing Close

With try-with-resources, close still runs. **Fix:** make the `try` scope cover all exit paths; do not move the pipeline outside the scope.

### Mistake 16: Opening Files Without Defining a Charset

Default charsets can vary by version and API overload. **Fix:** pass `StandardCharsets.UTF_8` when the format specifies UTF-8; know which overloads have fixed contracts.

### Mistake 17: Assuming `Files.lines` Reads the Whole File Immediately

`Files.lines` returns a lazy stream. **Fix:** keep the source open while the terminal operation runs; understand checked `IOException` on open vs. `UncheckedIOException` during lazy traversal.

### Mistake 18: Catching `IOException` Yet Forgetting `UncheckedIOException`

Some pipeline read errors are wrapped in the unchecked type. **Fix:** identify the exception types the API can emit and inspect `getCause()`.

### Mistake 19: Traversing a Stream Twice

A stream is single-use; it cannot be reused for a second terminal operation. **Fix:** open a new stream in a new scope or materialize data if small enough.

### Mistake 20: Using `Stream.onClose` and Thinking It Auto-Closes

`onClose` is a callback when closed, not an auto-closer. **Fix:** actually close via try-with-resources.

### Mistake 21: Closing the Resource Right After Returning a Lazy Pipeline

The caller processes the pipeline only after the source is closed, failing. **Fix:** consume inside `try` or transfer ownership properly.

### Mistake 22: Not Bounding File Size Before `readAllLines`/`toList`/`sorted`

Reading/collecting everything can pressure memory. **Fix:** choose streaming and bounded operations, avoiding unnecessary stateful pipelines.

### Mistake 23: Closing a Resource "Borrowed" from a Caller

The caller still needs the reader/stream, yet the method closes it. **Fix:** distinguish owned vs. borrowed resources in API contracts.

### Mistake 24: Using a ZIP/JAR `FileSystem` Without Closing the Owner

Some filesystems/providers return a `FileSystem` or `ZipFile` with its own lifecycle. **Fix:** close the appropriate **owner resource** per Javadoc rather than expecting an arbitrary `Stream<Path>` to close the entire provider.

### Mistake 25: Relying on GC or JVM Shutdown to Release Handles

Cleanup may be delayed, causing failures under high load or leaking into subsequent requests. **Fix:** close proactively as soon as the resource is no longer needed.

### Mistake 26: Reading or Deleting Open Files Based on Single-OS Behavior

Operating systems differ in file locking and unlink semantics. **Fix:** close streams before deleting/moving when possible; do not depend on one dev machine's quirks.

### Mistake 27: Failing to Clean Up Resources Created in Unit Tests

Tests creating files/temp directories can leave clutter and cause locks on Windows. **Fix:** use `finally` cleanup, and close directory streams used to walk files for deletion.

### Mistake 28: Catching `Exception` and Returning 0 for Every Failure

Reporting a missing file or read error as "0-line file" corrupts data. **Fix:** distinguish invalid paths, empty files, decode errors, and I/O failures.

### Mistake 29: Opening a Resource in a Constructor Without Providing `close`

A class holding a `BufferedReader`/`Stream` long-term needs a close contract in component lifecycle. **Fix:** implement `AutoCloseable` if truly owning resources, or open and close per operation.

### Mistake 30: Keeping `Files.walk` Open Across Unrelated Work

Directory handles tie up resources while unused. **Fix:** narrow the `try` scope strictly to the traversal actually needed.

## 20. Practice Exercises and Answers

**Exercise 1.** What type does `Files.lines(path)` return and does it need closing?

**Answer:** It returns `Stream<String>` backed by an open file; use try-with-resources or an equivalent construct to close after use.

**Exercise 2.** Does `List.of(1,2,3).stream().count()` need try-with-resources to close a file?

**Answer:** No, it is a Stream backed by an in-memory `List`, with no file resource. (Streams can still have `onClose` hooks in special cases.)

**Exercise 3.** After reading an `InputStream`, which method releases the resource?

**Answer:** `close()`. If the method owns the stream, put the `InputStream` in a try-with-resources header to close automatically.

**Exercise 4.** `Files.lines(path).findFirst()` has finished running. Can you assume the file is closed?

**Answer:** No. Terminal operations—even short-circuiting ones—do not guarantee closing the stream; use try-with-resources.

**Exercise 5.** How do `Files.list(dir)` and `Files.walk(dir)` differ in traversal?

**Answer:** `list` yields direct entries, while `walk` traverses the directory tree from the starting path. Both return Streams that can hold directory handles and need closing.

**Exercise 6.** Does `Files.find(...)` need to be closed?

**Answer:** Yes. It returns a `Stream<Path>` backed by file-tree traversal and requires closing resources.

**Exercise 7.** A `BufferedReader reader` has `reader.lines()`. Is closing only the returned Stream enough to guarantee `reader` is closed?

**Answer:** Not per contract. Put the `BufferedReader` itself in try-with-resources.

**Exercise 8.** Why does `Files.readAllLines` not require closing its return value?

**Answer:** It returns a `List<String>` already read into memory, not an open file-backed Stream. The method manages file access internally.

**Exercise 9.** When a header declares resource A then B, in what order does the JVM close them?

**Answer:** Closes B first then A; initializes A first then B.

**Exercise 10.** If the body throws E and `B.close` throws F, which exception is primary?

**Answer:** E; F is added to `E.getSuppressed()`. If `A.close` also fails, A's error is typically added next to suppressed.

**Exercise 11.** If the body completes normally yet `close` throws `IOException`, does try-with-resources return normally?

**Answer:** Not necessarily. The close failure can become the primary propagated error; never assume the resource was written/closed cleanly if it failed.

**Exercise 12.** If opening A succeeds and opening B fails, is A closed?

**Answer:** Yes. Java closes previously initialized resources when a later resource fails, even though the body never ran.

**Exercise 13.** How do `getCause()` and `getSuppressed()` differ?

**Answer:** Cause represents a wrapped exception relationship, whereas suppressed records secondary errors (typically from cleanup) preserved when another error took precedence.

**Exercise 14.** Since which version is `try (reader)` with a pre-declared variable supported?

**Answer:** Java 9, when the variable is final/effectively final and definitely assigned. Original Java 8 requires declaring the resource in the header.

**Exercise 15.** A method returns `Stream<String>` from `Files.lines`. Who must close it?

**Answer:** The caller, if the method transfers ownership to the caller. Document the contract clearly and instruct callers to use try-with-resources.

**Exercise 16.** Why is `return lines` inside `try (Stream<String> lines = Files.lines(...))` wrong?

**Answer:** The `try` closes the stream upon leaving the block, so the caller receives an already-closed reference; lazy traversal afterward will fail.

**Exercise 17.** Does `try(BufferedWriter w = Files.newBufferedWriter(...))` guarantee atomic file updates on the filesystem?

**Answer:** No. It guarantees lifecycle closing; atomic replacement/durability requires separate mechanisms.

**Exercise 18.** Does `Stream.onClose(handler)` run immediately after `count()`?

**Answer:** Not automatically; the handler runs when `close()` is called. Try-with-resources calls `close` when exiting the block.

**Exercise 19.** Why should you avoid closing `System.out` after printing a report?

**Answer:** It is a process-wide shared stream; closing it can prevent other parts of the application from printing.

**Exercise 20.** Can `Files.lines` throw `IOException` on open and `UncheckedIOException` while the pipeline runs?

**Answer:** Yes, depending on when the error occurs. Because the stream is lazy, read errors after creating the stream can be wrapped in `UncheckedIOException`.

**Exercise 21.** Does a stream using `limit(5)` on `Files.walk` still need closing?

**Answer:** Yes. Partial traversal does not guarantee closing directory handles; use try-with-resources.

**Exercise 22.** Can closing only an outer `BufferedInputStream` wrapper close the underlying `FileInputStream`?

**Answer:** Yes, per standard wrapper implementation when it owns the source; still understand ownership and do not assume double close is safe for every `AutoCloseable`.

**Exercise 23.** In the demo program, why does `words.txt` contain 4 lines yet `nonEmptyLines=3`?

**Answer:** One line is blank; the filter drops blank lines before counting.

**Exercise 24.** Why does `Files.walk(root).count()` in the demo return 4?

**Answer:** There is the root directory and three files inside. When walking `root`, `Files.walk` includes `root` itself.

**Exercise 25.** If an app needs to stream a huge file, is `Files.readAllLines` optimal for memory?

**Answer:** No. It materializes the whole list; `Files.lines`/`BufferedReader` can traverse lazily, though you must close them and avoid pipelines that needlessly accumulate all data.

## 21. Production Checklist

- [ ] Distinguish `java.io.InputStream/OutputStream` from `java.util.stream.Stream<T>`.
- [ ] Identify whether a Stream's source holds an I/O resource (file, directory, socket, process) or is just an in-memory collection.
- [ ] Consume `Files.lines` inside `try (Stream<?> ... )` and close promptly.
- [ ] Place `Files.list`, `Files.walk`, and `Files.find` inside a scope guaranteeing close.
- [ ] For `BufferedReader.lines()`, close the **owning `BufferedReader`**, not just the pipeline.
- [ ] Manage method-owned `InputStream`/`OutputStream`/`Reader`/`Writer` with try-with-resources.
- [ ] Close each resource per its ownership contract; never arbitrarily close `System.in`/`System.out`.
- [ ] Do not rely on `count/findFirst/forEach/toList/limit` to auto-close a Stream.
- [ ] Never return an already-closed Stream outside a `try` scope.
- [ ] If a method returns a live Stream, document in Javadoc that the caller must close it.
- [ ] Use Java 9 `try(existing)` syntax only when the variable is final/effectively final and appropriately owned.
- [ ] Declare multiple resources left to right so they auto-close right to left.
- [ ] Verify that if a later resource fails to open, previously opened resources still close.
- [ ] Test/log both body errors and close errors, inspecting `getSuppressed()`.
- [ ] Do not confuse suppressed exceptions with cause, and do not log only the message when diagnostics are needed.
- [ ] Recognize `AutoCloseable.close` can throw; never assume `close` cannot fail.
- [ ] Avoid double-closing a wrapper unless sure the contract supports it.
- [ ] Specify a clear charset, typically `StandardCharsets.UTF_8`.
- [ ] Distinguish `Files.readString`/`readAllLines` returning materialized data from `Files.lines` returning a lazy Stream.
- [ ] Never materialize huge files with `toList`/`sorted`/`readAllLines` beyond your memory budget.
- [ ] Never treat `close`/`flush` as transactional, atomic file replacement, or durable persistence.
- [ ] Test short-circuiting, exceptions, close failures, initializer failures, `onClose`, and early returns where appropriate.
- [ ] Clean up created temporary files properly, and close streams used during cleanup.
- [ ] Avoid keeping resources open across unrelated work, and do not rely on GC for timely cleanup.
- [ ] Never swallow `UncheckedIOException`/`IOException` and return fake valid-looking data.
- [ ] Clearly mark post-Java-8 APIs in Java 17+ examples.

## 22. Actively Maintained Official Documentation

1. [Oracle Java SE 26 — Files: lines/list/walk/find, newBufferedReader/newBufferedWriter, readString/readAllLines, and closing contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html)
2. [Oracle Java SE 26 — Stream: most in-memory streams need no closing; I/O-backed streams need try-with-resources](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
3. [Oracle Java SE 26 — BaseStream: close/onClose and AutoCloseable](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/BaseStream.html)
4. [Oracle Java SE 26 — AutoCloseable: close contract and guidance when close may fail](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html)
5. [Oracle Java SE 26 — Closeable: IOException, closing I/O resources](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Closeable.html)
6. [Oracle Java SE 26 — BufferedReader: readLine/lines and reader lifecycle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/BufferedReader.html)
7. [Oracle Java SE 26 — InputStream: transferTo and close](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStream.html)
8. [Oracle Java SE 26 — OutputStream: flush and close](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/OutputStream.html)
9. [Oracle Java SE 26 — Throwable: getSuppressed/addSuppressed and errors during try-with-resources cleanup](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Throwable.html)
10. [Java Language Specification (JLS 26) — `14.20.3 Try-With-Resources: close order, initializer failure, suppressed, and existing resource`](https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.20.3)
11. [dev.java — Catching and Handling Exceptions: try-with-resources and suppressed exceptions](https://dev.java/learn/exceptions/catching-handling/)

**Remember:** what needs closing is not "every pipeline named Stream", but **an open resource owned by your code**. For `Files.lines`, `Files.list`, `Files.walk`, and similar I/O-backed Streams, always place the source inside **try-with-resources** and consume it within that scope. Terminal operations do not replace `close()`; Java closes resources automatically in reverse order, keeps the `try` body error as primary, and preserves close failures in `getSuppressed()`. For caller-owned resources, define closing responsibility clearly when designing the API.
