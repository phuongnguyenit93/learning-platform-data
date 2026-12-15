# Applying try-with-resources to Files, Channels, Databases, and Custom Resources

> **Java 7 Topic — try-with-resources.** The `try (Resource r = ...) { ... }` syntax automatically manages the lifecycle of objects implementing `AutoCloseable`. In modern Java (Java 17+), this remains the standard choice for file read/write streams, NIO channels, JDBC resources, and many application-defined objects. The core requirement is clarifying **who owns the resource, when it must be released, and how closing errors are handled**. This lesson uses APIs still appropriate today while noting conveniences added after Java 7.

## 1. General Mechanism: Not Every Resource Is Just a File

A resource with a defined lifecycle typically follows the **acquire → use → release** cycle: obtain access, use it, then return the file descriptor, socket, connection, lock, or external state.

```java
try (SomeResource resource = createResource()) {
    use(resource);
}
```

This is a **syntax pattern**, with `SomeResource` and helper defined by the application. To appear in the header, the resource type must implement `java.lang.AutoCloseable` (or a subtype such as `java.io.Closeable`).

When the `try` block finishes normally, hits `return`, or raises an exception, Java attempts to call `resource.close()`. If multiple resources are declared in the header, they are initialized **from left to right** and then closed **from right to left**, even when a later step fails. `catch`/`finally` attached to the same statement execute after the automatic closing step.

### 1.1. Types of Resources That Can Be Managed

| Group | Typical APIs | Why Closing Is Needed |
| --- | --- | --- |
| Byte-oriented files | `InputStream`, `OutputStream`, `FileInputStream`, `FileOutputStream` | Release file handles and I/O resources |
| Character-oriented files | `Reader`, `Writer`, `BufferedReader`, `BufferedWriter` | Finish reading/writing, flush when specified by API, release handles |
| Stream-based file/directory traversal | `Stream<String>` from `Files.lines`, `Stream<Path>` from `Files.walk`/`Files.list` | Close I/O resources held by the stream |
| NIO channels | `FileChannel`, `SeekableByteChannel`, `SocketChannel` | Release channel and associated file/socket |
| JDBC | `Connection`, `Statement`, `PreparedStatement`, `ResultSet` | Return connection, release statements/cursors and DB resources |
| Custom resources | Application-implemented `AutoCloseable`/`Closeable` | End a session, lease, scope, or resource-owning operation |

**Not every object belongs in `try-with-resources`.** A `String`, `List`, or pure in-memory computation stream does not inherently require `close()`. Only use this mechanism when an object has an explicit close contract, is owned by the current scope, and does not need to outlive the `try` block.

### 1.2. Where Is `close()` Defined?

`AutoCloseable` has the method:

```java
public interface AutoCloseable {
    void close() throws Exception;
}
```

This is an abbreviated signature to explain the contract, not a file to compile. A class can implement `close()` throwing no checked exceptions or declaring a narrower subtype of `Exception`.

`Closeable` (in `java.io`) extends `AutoCloseable` and declares `close() throws IOException`. Many file/channel resources use this interface. Consequently, the compiler does not assume every `close()` throws `IOException`: it checks the **actual static type** of the resource and its `close()` signature.

## 2. Applying to Text Files: `BufferedReader` and `BufferedWriter`

In applications using `Path` and `Files`, the way to read/write multi-line text is to create a reader/writer in the header and work inside the `try` body. Java closes them automatically on scope exit, even if reading/writing fails.

Save as `FileTextResourcesDemo.java`:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileTextResourcesDemo {
    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("text-resource-", ".txt");

        try {
            try (BufferedWriter writer =
                     Files.newBufferedWriter(file, StandardCharsets.UTF_8)) {
                writer.write("alpha");
                writer.newLine();
                writer.write("beta");
                writer.newLine();
            }

            try (BufferedReader reader =
                     Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
                System.out.println("first=" + reader.readLine());
                System.out.println("second=" + reader.readLine());
                System.out.println("third=" + reader.readLine());
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Run with JDK 17+:

```bash
javac -encoding UTF-8 --release 17 FileTextResourcesDemo.java
java FileTextResourcesDemo
```

When the system permits temporary file creation, stdout:

```text
first=alpha
second=beta
third=null
```

**Explanation:**

- `Files.newBufferedWriter` returns `BufferedWriter`; `Files.newBufferedReader` returns `BufferedReader`. Both have a `close()` contract.
- The write block ends and the writer closes **before** the read block starts. This is the right sequence when reading back content just written.
- `writer.newLine()` uses the platform line separator, while `reader.readLine()` recognizes all supported line breaks so content output remains consistent.
- When no lines remain, `readLine()` returns `null`; `"null"` in stdout comes from Java string concatenation.
- `Files.createTempFile` and `Files.newBufferedReader/newBufferedWriter` belong to NIO.2 from Java 7. `StandardCharsets.UTF_8` is also widely used in modern Java.
- `Files.deleteIfExists` in `finally` cleans up the temporary file **owned** by the program; that is filesystem resource management, distinct from closing a stream. For user files, **do not automatically delete files** when a reader/writer closes.
- `main` declares `throws IOException` so the example does not hide I/O errors. In real applications, handle errors per API policy (return status, valid retry, or propagate).

### 2.1. Should You Use try-with-resources When Calling `Files.readString`?

You do not always need to create a reader manually. Since Java 11:

```java
String content = Files.readString(path, StandardCharsets.UTF_8);
Files.writeString(path, "Hello", StandardCharsets.UTF_8);
```

This is a **snippet** with an existing `Path path` and corresponding imports. These utility methods manage the required internal I/O resources themselves; the caller does not receive a `Closeable` object to close manually. When simply reading/writing an entire small file, utility APIs are usually clearer. For large files, streaming data, or line-by-line processing, a reader/writer inside `try-with-resources` provides better memory bounds and scope control.

**Note:** `Files.writeString` normally writes/truncates according to appropriate default options. Before writing critical data, verify `OpenOption`, permissions, and safe file-replacement strategies; `try-with-resources` only addresses resource lifetime, not preventing data overwrites.

## 3. Applying to Byte Streams: Input and Output in the Same `try`

Transferring content from a source to a destination needs an `InputStream` and an `OutputStream`. Placing both in the header ensures they close in order: **output first, input second**.

Save as `StreamCopyResourcesDemo.java`:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class StreamCopyResourcesDemo {
    public static void main(String[] args) throws IOException {
        Path source = Files.createTempFile("copy-source-", ".txt");
        Path target = Files.createTempFile("copy-target-", ".txt");

        try {
            Files.writeString(source, "Java17", StandardCharsets.UTF_8);

            long copied;
            try (
                InputStream input = Files.newInputStream(source);
                OutputStream output = Files.newOutputStream(target)
            ) {
                copied = input.transferTo(output);
            }

            System.out.println("bytes=" + copied);
            System.out.println(
                "text=" + Files.readString(target, StandardCharsets.UTF_8)
            );
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(source);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 StreamCopyResourcesDemo.java
java StreamCopyResourcesDemo
```

Stdout in an environment permitting temporary file operations:

```text
bytes=6
text=Java17
```

**Why is this right?**

- `InputStream` and `OutputStream` are two resources implementing `Closeable`.
- If opening `input` succeeds yet initializing `output` fails, `input` is closed automatically. Java manages only resources **that initialized successfully** in the header.
- When the body finishes, `output` closes before `input`; whether the body has a `return` or throws an exception, automatic closing still applies.
- `InputStream.transferTo` was added in **Java 9**, and `Files.readString`/`writeString` in **Java 11**; the demo runs on Java 17+. `Files.newInputStream` and `Files.newOutputStream` remain current NIO.2 APIs.
- For simple file copying, `Files.copy(...)` also exists. This example intentionally uses two streams to make clear which resources are owned by the `try` block.
- The destination file may be created or overwritten depending on `OpenOption`s; in real applications, ensure you do not copy a source onto itself or lose critical data.

### 3.1. Closing Order Is Not Data-Flow Order

The program reads `input` and writes `output` per body logic; however, close order is determined by **resource position in the header**, independent of whether `read` or `write` was called first. You could make output close last by swapping declaration order, yet you must consider dependencies and initialization failures. A sound order is one that preserves lifecycle and ownership, not merely data-flow order.

### 3.2. Do Streams Need Manual Flushing?

`BufferedWriter` and some output wrappers normally flush during `close()` per contract. However, **do not equate `close` with a guarantee that data is durably persisted to physical storage**: flushing at the Java layer does not automatically mean data was `fsync`ed or committed in a transaction. If an application demands durability, check specific APIs such as `FileChannel.force(...)` and safe file-update strategies.

## 4. Applying to Streams from `Files.lines`, `Files.walk`, `Files.list`

An important difference from ordinary collection streams: certain `Stream`s returned by `Files` hold **open I/O resources** to traverse data lazily.

Java 17+ example:

```java
try (java.util.stream.Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    long nonBlank = lines.filter(line -> !line.isBlank()).count();
    System.out.println("nonBlank=" + nonBlank);
}
```

This is a **snippet inside a method** with `Path path` and appropriate `Files`/`StandardCharsets` imports. `Files.lines` is from Java 8; `String.isBlank` from Java 11. When using such a stream, close it with `try-with-resources` after completing a terminal operation like `count()`.

Similarly:

```java
try (java.util.stream.Stream<Path> entries = Files.list(directory)) {
    entries.forEach(System.out::println);
}

try (java.util.stream.Stream<Path> paths = Files.walk(directory)) {
    long fileCount = paths.filter(Files::isRegularFile).count();
    System.out.println("fileCount=" + fileCount);
}
```

This is a snippet with `Path directory` defined, appropriate imports, and an existing directory. `Files.list`/`Files.walk` are from Java 8 and remain in use. Do not keep the stream alive outside the `try` block and continue processing after the resource has closed.

**Distinction:** `list.stream()` on a pure in-memory `List` holds no file descriptor; `Files.lines(path)` and `Files.walk(dir)` can hold handles to files/directories. Both are `Stream`s, yet **closing obligations depend on the data source and API documentation**, not merely the generic `Stream<T>` type.

### 4.1. Do Not Let an API Return an Already-Closed Stream

Design example **to avoid**:

```java
static java.util.stream.Stream<String> wrong(Path path) throws IOException {
    try (var lines = Files.lines(path)) {
        return lines; // The stream is already closed when the method returns.
    }
}
```

This code is syntactically valid with appropriate imports, yet **has a broken lifecycle**: the method returns a `Stream` whose `close()` has already run. Any consumer attempting to traverse it may fail.

If you want to keep resource ownership inside the method, return materialized data:

```java
static java.util.List<String> readAll(Path path) throws IOException {
    try (var lines = Files.lines(path)) {
        return lines.toList();
    }
}
```

`Stream.toList()` was added in Java 16 and works on Java 17+. For very large files, materializing the entire list is unsuitable; design an API taking a callback/consumer that operates **inside the scope**, or clearly document that the caller must close the resource.

## 5. Applying to NIO Channels: `FileChannel` and `ByteBuffer`

`java.nio.channels.FileChannel` works on files using `ByteBuffer`, supporting positional access, read/write operations, and advanced I/O control. `FileChannel` is a `Channel`/`Closeable` and works with `try-with-resources`.

Save as `FileChannelResourcesDemo.java`:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class FileChannelResourcesDemo {
    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("channel-resource-", ".dat");

        try {
            try (FileChannel channel = FileChannel.open(
                    file,
                    StandardOpenOption.READ,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING
            )) {
                ByteBuffer source = StandardCharsets.UTF_8.encode("channel");
                while (source.hasRemaining()) {
                    channel.write(source);
                }

                channel.position(0);
                ByteBuffer target = ByteBuffer.allocate((int) channel.size());
                while (target.hasRemaining() && channel.read(target) != -1) {
                    // Read until buffer is full or end of file is reached.
                }

                target.flip();
                System.out.println("bytes=" + target.remaining());
                System.out.println(
                    "text=" + StandardCharsets.UTF_8.decode(target)
                );
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 FileChannelResourcesDemo.java
java FileChannelResourcesDemo
```

Stdout in a normal temporary-file environment:

```text
bytes=7
text=channel
```

**Analysis:**

- `FileChannel.open(...)` returns an object that must be closed. On exiting `try`, `channel.close()` is called; no manual `finally { channel.close(); }` is needed.
- `ByteBuffer` is an in-memory byte container and **does not implement `AutoCloseable`** in this API, so `ByteBuffer` is not placed in the header.
- `StandardOpenOption.READ`/`WRITE`/`TRUNCATE_EXISTING` describe the open mode. Here the temporary file already exists, so it can be truncated for test writing.
- The initial `ByteBuffer` holds a 7-byte ASCII string. After writing, `channel.position(0)` resets to the start of the file before reading.
- The write `while` loop handles cases where `FileChannel.write` writes only part of the buffer; the read loop likewise does not assume a single `read` retrieves all data.
- `FileChannel`, `ByteBuffer`, and `StandardOpenOption` are all supported and useful APIs on JDK 17+.

### 5.1. Other Channels

`SeekableByteChannel` from `Files.newByteChannel(...)`, `SocketChannel`, and several other channels/selectors also have lifecycles requiring closing. When creating a channel owned by a request/task, declare it in `try-with-resources` to avoid holding file descriptors or sockets longer than necessary.

Do not assume every NIO object is `AutoCloseable`. For instance, `ByteBuffer` is a data container; `Path` represents a path, not an open file handle. Only manage objects with an actual `close()` contract via try-with-resources.

### 5.2. Correctness of Channel Operations Is More Than Just Closing

`try-with-resources` releases the handle. Yet for files needing durability, multi-threaded synchronization, or random access, also consider `FileChannel.force(...)`, position/locking control, and safe write policies. With asynchronous networking, do not close a channel at the end of a scope **before the async task finishes**. A resource should only be closed when the lifecycle of the work using it has genuinely ended.

## 6. JDBC: Managing `Connection`, `PreparedStatement`, `ResultSet`

In database applications using JDBC, three types typically appear together:

- **`Connection`:** logical connection between the application and the database. If obtained from a connection pool, `close()` normally returns the connection to the pool rather than closing the physical connection, depending on the pool.
- **`PreparedStatement`:** object executing a prepared SQL statement and bound parameters.
- **`ResultSet`:** cursor/result set from a query; may hold driver/database resources and must be closed.

All three implement `AutoCloseable`. Java 7+ allows:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement("SELECT name FROM customers WHERE id = ?")) {

    statement.setLong(1, customerId);

    try (ResultSet rows = statement.executeQuery()) {
        if (rows.next()) {
            String name = rows.getString("name");
            // Use name while ResultSet is still open.
        }
    }
}
```

This is a **snippet** with `DataSource dataSource` and `long customerId` supplied by the caller, plus imports `java.sql.*`/`javax.sql.DataSource`. The query and `customers` schema are illustrative examples and are not assumed to exist in every database.

**Order in the example:** open `connection`, create `statement`, execute query to create `rows`; after use, close `rows`, then `statement`, and finally `connection`. When an exception occurs, Java also attempts to close all successfully initialized resources.

### 6.1. Why Nest `ResultSet` Inside the Statement's `try`?

`executeQuery()` requires an already-configured statement (e.g., calling `setLong`). Therefore the pattern:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, id);
    try (ResultSet resultSet = statement.executeQuery()) {
        // Use resultSet.
    }
}
```

fits the JDBC sequence naturally. Scopes can also be arranged per API, provided you keep the **statement/connection alive long enough while reading `ResultSet`**. Some drivers automatically close result sets when the statement closes; nevertheless, do not rely on that side effect in place of clear ownership in application code.

### 6.2. JDBC Pattern That Compiles on JDK 17

Save as `JdbcLookupPattern.java`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class JdbcLookupPattern {
    private JdbcLookupPattern() {
    }

    public static Optional<String> findName(
            DataSource dataSource, long customerId
    ) throws SQLException {
        String sql = "SELECT name FROM customers WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setLong(1, customerId);

            try (ResultSet rows = statement.executeQuery()) {
                if (rows.next()) {
                    return Optional.ofNullable(rows.getString(1));
                }
                return Optional.empty();
            }
        }
    }
}
```

You can **compile the standard Java API parts** with:

```bash
javac -encoding UTF-8 --release 17 JdbcLookupPattern.java
```

The example **has no `main` and no default stdout**, because it is a *JDBC integration pattern*, not a standalone program making a real connection. To execute queries, you must supply a **JDBC driver**, `DataSource`/connection pool configuration, database address and credentials, and a `customers` table with appropriate columns. The JDK includes standard JDBC interfaces, yet **you must not assume a driver for a specific database is bundled**.

**Key lessons:**

- `PreparedStatement` uses placeholder `?` and `setLong` to bind values instead of concatenating user input into SQL.
- `Optional<String>` is constructed from data read while `ResultSet` is still open; the caller **does not receive a live cursor** after the method returns.
- Even with `return` inside `try (ResultSet ...)`, Java closes `rows` first, then `statement` and `connection` before finishing returning the result.
- `SQLException` is a checked exception, so the method declares `throws SQLException`. Failures in querying, acquiring a connection, or closing resources can all lead to `SQLException`.
- When obtained from a pool, `connection.close()` is the action of **returning the resource to the pool** per the pool's contract; never store this connection in a static field or pass it out for use after the scope ends.
- Do not place an application-wide `DataSource` inside a per-request `try-with-resources`; pool lifecycle belongs to application configuration and the specific pool API.

### 6.3. What `try-with-resources` Does Not Do for JDBC

**Closing a connection does not mean committing a transaction.** When managing transactions manually (`setAutoCommit(false)`), the application must decide to **commit on success and rollback on failure** per the database/connection pool contract. Never treat leaving scope or `close()` as a replacement for `commit`/`rollback`.

Example transaction structure with a connection owned by the method:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // Perform SQL operations, each statement/result set in its own scope.
        connection.commit();
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            error.addSuppressed(rollbackFailure);
        }
        throw error;
    }
}
```

This is an **illustrative snippet inside a method declaring `throws SQLException`**, with `dataSource` already available. In production systems, also account for restoring `autoCommit`, connection state when commit/rollback fails, framework-managed transactions, and pool conventions. If the application uses JPA, Spring transaction manager, or another framework, normally let the **transaction/connection manager** own the lifecycle under its contract rather than arbitrarily closing a shared connection provided by the framework.

## 7. Custom Resources with `AutoCloseable`

An application-written class may represent a session, lease, lock scope, handle, or process requiring structured termination. Simply implement `AutoCloseable` and implement `close()` matching that resource's contract.

Save as `CustomAutoCloseableDemo.java`:

```java
public class CustomAutoCloseableDemo {
    static final class WorkSession implements AutoCloseable {
        private boolean closed;

        WorkSession() {
            System.out.println("open session");
        }

        String execute() {
            if (closed) {
                throw new IllegalStateException("session already closed");
            }
            return "done";
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                System.out.println("close session");
            }
        }
    }

    public static void main(String[] args) {
        try (WorkSession session = new WorkSession()) {
            System.out.println("result=" + session.execute());
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 CustomAutoCloseableDemo.java
java CustomAutoCloseableDemo
```

Stdout:

```text
open session
result=done
close session
```

**How it works:**

- `WorkSession implements AutoCloseable` makes the class eligible for the `try (WorkSession session = ...)` header.
- The constructor can set up the resource; `close()` defines termination. In the example, that means toggling state and logging so we can observe the lifecycle.
- `close()` is overridden **declaring no checked exceptions**, so `main` does not need `throws Exception` just to use this resource.
- `execute()` checks state to prevent reusing the session after it has been closed.
- The `closed` flag allows `close()` in the example to be called multiple times without printing/closing again. That is an **implementation choice of this class**, not a universal guarantee of every `AutoCloseable`.
- Real applications can use this same pattern to release a lease or open/close a context, though the logic must match the real resource (especially in multi-threaded environments).

### 7.1. When Should You Implement `Closeable` Instead of `AutoCloseable`?

If an object represents an I/O resource whose closing fails with `IOException`, implementing `Closeable` can express the contract more clearly. If the class only owns an application state/task unrelated to I/O, `AutoCloseable` is the general-purpose choice.

| Criterion | `AutoCloseable` | `Closeable` |
| --- | --- | --- |
| Package | `java.lang` | `java.io` |
| `close` signature | `throws Exception` | `throws IOException` |
| Target | Any resource needing cleanup | I/O or I/O-like resources |
| Relationship | Base interface | Extends `AutoCloseable` |
| Usable in try-with-resources? | Yes | Yes |

Do not declare `throws Exception` in a custom class's `close` if no checked exception is actually thrown. A narrower signature makes it easier for callers. If closing can fail, do not silently swallow a critical error just to make the signature look “clean”.

## 8. Exceptions in the `try` Body and When Closing Custom Resources

With a custom resource whose `close()` throws errors, both a main work error and cleanup errors can occur simultaneously. Java keeps one **primary** error and attaches closing errors as **suppressed exceptions** per `try-with-resources` rules.

Save as `CustomCloseFailuresDemo.java`:

```java
import java.io.IOException;

public class CustomCloseFailuresDemo {
    static final class FailingResource implements AutoCloseable {
        private final String name;

        FailingResource(String name) {
            this.name = name;
            System.out.println("open " + name);
        }

        @Override
        public void close() throws IOException {
            System.out.println("close " + name);
            throw new IOException("close-" + name);
        }
    }

    public static void main(String[] args) {
        try (
            FailingResource a = new FailingResource("A");
            FailingResource b = new FailingResource("B")
        ) {
            throw new IllegalStateException("work-failed");
        } catch (Exception error) {
            System.out.println("primary=" + error.getMessage());

            for (Throwable suppressed : error.getSuppressed()) {
                System.out.println(
                    "suppressed=" + suppressed.getMessage()
                );
            }
        }
    }
}
```

```bash
javac -encoding UTF-8 --release 17 CustomCloseFailuresDemo.java
java CustomCloseFailuresDemo
```

Stdout:

```text
open A
open B
close B
close A
primary=work-failed
suppressed=close-B
suppressed=close-A
```

**Point-by-point explanation:**

1. A initializes, then B initializes.
2. The body throws `IllegalStateException("work-failed")`: this is primary.
3. Java tries to close B first; `B.close()` throws `IOException("close-B")` and gets **suppressed** onto the primary.
4. Java still tries to close A; `A.close()` throws `IOException("close-A")` and is also suppressed.
5. `catch` runs after the closing phase; `getSuppressed()` returns both close errors in order B, A.

If the body completes normally yet **both closes** fail, the error from `B.close` (called first) is normally **primary**, while `A.close`'s error is suppressed. This preserves diagnostic information and matches the modern multi-resource model.

**Careful:** suppressed does not mean cleanup errors are unimportant. In databases, failed flush/close can impact transaction state or data durability. Log/diagnose primary, cause, and suppressed together while avoiding logging sensitive contents.

## 9. Multiple Resources and Partial Initialization

With:

```java
try (
    ResourceA a = acquireA();
    ResourceB b = acquireB();
    ResourceC c = acquireC()
) {
    doWork(a, b, c);
}
```

This is illustrative code with hypothetical classes/helpers. Java evaluates from left to right:

- If A opens, B opens, and C fails to open: Java closes **B then A** before propagating C's initialization error outward.
- If A opens yet B fails to open: Java closes **A**, without attempting to create C.
- If A fails immediately: B and C are not created, and no resource was registered for automatic closing.
- If a constructor/factory acquires internal resources and fails **before returning the object**, the factory/constructor must clean them up itself. Try-with-resources cannot close an object that failed to initialize.

Placing `acquire...` calls **in the header** is a major advantage when combining multiple resources. If you open them all outside:

```java
ResourceA a = acquireA();
ResourceB b = acquireB(); // If this fails, we haven't entered try yet.
try (a; b) {
    doWork(a, b);
}
```

The existing-variable syntax `try (a; b)` was added in **Java 9** for final/effectively final variables, yet it **does not protect opening B before entering `try`**. If B fails in this example, A can fail to close. Place acquisition inside the managed scope or use an appropriate external cleanup mechanism.

## 10. Ownership: When Must You Not Close?

This question is just as important as “does it implement `AutoCloseable`?”. An object having `close()` does not mean **the current method owns the right to close it**.

### 10.1. Handles Opened by the Method Itself

For example `Files.newInputStream(path)` or `FileChannel.open(path)` inside a method: if the method owns that handle and does not transfer ownership away, use try-with-resources. Close at the narrowest boundary where work with the resource finishes.

### 10.2. Handles Provided by Caller/Framework

If a method receives `InputStream input` from a caller, **normally do not close it** unless the contract states the method receives ownership. Closing a shared stream prematurely will break other callers. Example to avoid:

```java
static void readBorrowed(java.io.InputStream input) throws IOException {
    try (input) {
        input.read();
    }
}
```

This snippet is valid in Java 9+ when parameter `input` is effectively final, yet **only correct if the caller transfers ownership to the method**. If `input` is a borrowed resource, read without closing; the caller retains responsibility for ending its lifecycle.

**Especially avoid** putting `System.in`/`System.out`/`System.err` inside try-with-resources for a small task: these are process-global streams. A wrapper like `Scanner` over `System.in` can close the underlying stream when the wrapper closes; clarify ownership first.

### 10.3. Wrappers Managing Inner Resources

Example:

```java
try (java.io.BufferedInputStream buffered =
         new java.io.BufferedInputStream(Files.newInputStream(path))) {
    int firstByte = buffered.read();
}
```

This is a snippet with `Path path` and `Files` imported, inside a method handling `IOException`. `BufferedInputStream.close()` closes the underlying stream per its class contract, so usually only the wrapper needs to be declared in the header. If both the raw stream and the wrapper are registered, the underlying stream can be closed twice; not every resource allows duplicate closing safely.

**Avoid having two owners both calling `close`**, unless the API explicitly designs for it. `AutoCloseable` does not require `close()` to be idempotent.

### 10.4. JDBC Pools and Transaction Frameworks

A connection issued by a `DataSource` for a request usually must be closed/returned to the pool when done. However, the `DataSource` or pool has application lifetime and is normally **not** closed after each SQL statement. Likewise, a transaction manager framework may own the current connection; follow the framework's API instead of adding another closing scope around a connection the framework manages.

## 11. Choosing Scope Boundaries Based on Real Work

A well-crafted try-with-resources has clear boundaries:

- **Small files:** use `Files.readString`/`writeString` when sensible rather than creating a reader solely to have a `try`.
- **Large files / line-by-line:** use `BufferedReader` or a stream from `Files.lines`, closing immediately after processing completes.
- **Byte copy/transform:** use `InputStream` + `OutputStream`, managing both together when both belong to one task.
- **Channels:** use `FileChannel`/`SeekableByteChannel` within the scope where data is read/written; finish before deleting/renaming files if required by the platform.
- **JDBC:** acquire connection, prepare statement, and read result set within the right scopes; return connection to the pool; separate transaction logic from closing.
- **Custom:** design `close` to perform deterministic cleanup, safely handle errors, and align with the class's ownership model.

Do not hold resources open while performing unrelated computations or network calls. Conversely, do not close while a callback, lazy stream, iterator, or async task **has not yet finished consuming** the resource's data. Try-with-resources is **synchronous lifecycle management bound to lexical code scope**, not something that automatically awaits an async task.

### 11.1. Does Code Return Data or a Live Resource?

A good API pattern returns **materialized values** or transfers ownership explicitly. For instance, `JdbcLookupPattern.findName` returns `Optional<String>`, not a closed `ResultSet`. For file reading, if returning data via a lazy stream is needed, the caller must know it is responsible for closing the stream—or the API can accept a callback that runs inside the scope.

### 11.2. Resource Lifetime and Object Lifetime Are Not Identical

A `Path` or `DataSource` can be used long-term without closing on every statement. A `FileChannel` or `Connection` is a live handle needing management. Just because two objects relate to files or databases does not mean they share the same lifecycle.

## 12. Common Mistakes When Applying to Each Group

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Forgetting to close `Files.lines`/`Files.walk` | Stream can hold file/directory handles | Use `try (Stream<?> lines = ...)` or design clear ownership |
| Letting `ResultSet` escape the statement's `try` | Cursor may close when the method finishes | Read/materialize results while the scope is still open |
| Assuming the JDK includes JDBC drivers for every DB | Standard JDBC API does not include specific drivers | Configure driver, `DataSource`, and DB for the environment |
| Treating `connection.close()` as `commit()` | Does not guarantee transaction completion | Manage commit/rollback per the transaction contract |
| Closing both wrapper and underlying unnecessarily | Prone to double-close and lifecycle bugs | Assign a single owner and verify the wrapper contract |
| Closing a stream borrowed from the caller | Caller may still need the stream | Close only when receiving ownership per contract |
| Acquiring A and B before `try (a; b)` and assuming safety | If opening B fails, A is not yet inside cleanup scope | Acquire directly in header or protect pre-`try` steps yourself |
| Assuming every `close()` only throws `IOException` | `AutoCloseable.close` may declare `Exception` | Check static type / overridden method and checked exceptions |
| Ignoring suppressed exceptions | Can lose cleanup/flush failures | Inspect `getSuppressed()` and preserve cause when wrapping |
| Catching `Exception` and returning success | Can hide read/write/database failures | Return explicit failure or propagate appropriate exceptions |
| Closing a channel while an async task still uses it | Accessing resource after close | Clarify task completion and lifetime |
| Using `try-with-resources` for every object | Not every object is `AutoCloseable` or needs cleanup | Use only for owned resources |
| Relying on `close` to guarantee data durability | Flush/close is not durable sync across all layers | Consult I/O API, transactions/`force` when needed |
| Writing custom `AutoCloseable` whose `close` does no real cleanup | Breaks contract purpose, easy leaks | Build testable `close` with state and clear error policy |

## 13. Project Implementation Process

When adding a `try-with-resources`, verify against this checklist:

1. **Which resource is allocated?** Name the concrete class: `BufferedReader`, `FileChannel`, `Connection`, `ResultSet`, or custom handle.
2. **Is the resource `AutoCloseable`?** If not, use the cleanup mechanism provided by the API rather than assuming header management.
3. **Who owns it?** Does this method create and own it, or is a caller/framework/pool lending it?
4. **Where is it opened?** With multiple resources, try to acquire inside the header so cleanup runs properly if a later step fails.
5. **In what order does it close?** Resources close in reverse declaration order; do wrappers or dependencies have special rules?
6. **What errors come from `close`?** Are there checked exceptions? Must primary/suppressed/cause be preserved?
7. **Is the resource used after the scope?** Avoid returning closed `ResultSet`/lazy streams or closing channels before async work finishes.
8. **What are the external contracts?** With JDBC transactions, make commit/rollback explicit; with files, update/overwrite safely; with custom resources, ensure `close` genuinely releases.
9. **Test error cases:** happy path, failure opening second resource, failure in body, failure on close, and simultaneous failures.
10. **Check versions:** verify utilities used in code (`Files.readString` from Java 11, `InputStream.transferTo` from Java 9, `Stream.toList` from Java 16), without confusing them with `try-with-resources` syntax from Java 7.

There is no need to write a manual `finally` containing `close` when a suitable `AutoCloseable` resource is already owned by the scope. However, `finally` can still be helpful for **non-close** actions such as deleting program-created temporary files or restoring state per contract.

## 14. Self-Check Exercises and Answers

**Question 1.** `Path`, `ByteBuffer`, `FileChannel`, and `InputStream`: which objects are normally placed in a try-with-resources header?  
**Answer:** `FileChannel` and `InputStream` are resources requiring closing. `Path` describes a path and `ByteBuffer` holds bytes; they are not corresponding `AutoCloseable` handles.

**Question 2.** Opening `input` succeeds, yet `Files.newOutputStream(...)` throws an exception in the same header. Is `input` closed?  
**Answer:** Yes, because `input` initialized successfully and is managed by the header; Java skips the body and still attempts to close `input`.

**Question 3.** Why must `try (Stream<String> lines = Files.lines(path))` be used in many cases, whereas `list.stream()` has no similar need?  
**Answer:** A stream from `Files.lines` can hold I/O resources; a stream from an in-memory list holds no file handles.

**Question 4.** In JDBC, which is normally closed last: `ResultSet`, `PreparedStatement`, or `Connection`?  
**Answer:** When created in sequence connection → statement → result set with corresponding scopes, `ResultSet` closes first, then `PreparedStatement`, and `Connection` last.

**Question 5.** A JDBC method closes its connection with try-with-resources without calling commit/rollback after disabling auto-commit. Is that safe?  
**Answer:** You cannot rely on close to decide transaction outcomes. You must manage commit/rollback per the driver/pool/framework contract.

**Question 6.** A custom class implements `AutoCloseable` with `close()` declaring no checked exceptions. Must the caller add `throws Exception`?  
**Answer:** Not solely because of that class, provided the resource's static type is the class with a narrow/non-throwing `close()` and other operations throw no checked exceptions either.

**Question 7.** Both B's and A's `close()` throw errors, while the body threw an error first. Which error is primary?  
**Answer:** The error from the body; closing errors from B and A are added to the suppressed list in reverse closing order.

**Question 8.** A method receives an `InputStream` owned by the caller. Should it automatically put the parameter in `try (input)`?  
**Answer:** No, unless the contract says the method takes ownership. If merely borrowed, the caller retains closing responsibility.

**Question 9.** Should a method return `ResultSet` from inside `try (ResultSet rows = ...)`?  
**Answer:** No; by the time the method returns, the result set is already closed. Return extracted data or design a valid ownership transfer.

**Question 10.** Why might `try (existingResource)` fail to protect the first resource if creating the second resource before `try` fails?  
**Answer:** Because both acquisitions happen before the scope begins; try-with-resources only manages resources from the start of that statement. The existing-variable form also requires Java 9+.

**Practice A – File:** Run `FileTextResourcesDemo`, add a third line, read until `null`, then trigger a controlled I/O error path to observe cleanup.

**Practice B – Channel:** Run `FileChannelResourcesDemo`, change `StandardOpenOption`s and verify compiler/runtime behavior; add `FileChannel.force(true)` when exploring durability, without assuming it is needed for every task.

**Practice C – JDBC:** Write a DAO accepting `DataSource` and returning `Optional<String>` or a materialized DTO using `Connection`, `PreparedStatement`, and `ResultSet` in proper scopes. Then integrate a real driver/test DB and check pool metrics before and after multiple queries.

**Practice D – Custom:** Modify `WorkSession.close()` to throw a controlled checked exception, run `CustomCloseFailuresDemo`, and print `getSuppressed()`. Explain why custom `close` is part of the resource-management contract.

## 15. Official Documentation

- [Java Language Specification 17 — `14.20.3, try-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3): resource specification, closing order, and exception handling.
- [Java SE 17 — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): `close` contract, notes on idempotence.
- [Java SE 17 — Closeable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Closeable.html): I/O resource interface.
- [Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): readers/writers, byte streams, `lines`, `walk`, and file utilities.
- [Java SE 17 — FileChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/FileChannel.html): NIO file channel API.
- [Java SE 17 — JDBC Connection](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Connection.html), [PreparedStatement](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/PreparedStatement.html), [ResultSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/ResultSet.html): JDBC resource lifecycles.
- [Java SE 17 — Throwable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): `getCause()`, `getSuppressed()`, and error tracing.

**Core summary:** `try-with-resources` is not only for files. It manages any `AutoCloseable`-compatible object **that the current scope genuinely owns**: readers/writers, byte streams, file-traversal streams, channels, connections/statements/result sets, or custom sessions. Closing at the right scope reduces resource leaks; properly designing ownership, transactions, exceptions, and lifetimes ensures programs operate safely in modern Java.