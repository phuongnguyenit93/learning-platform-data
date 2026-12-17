# Managing Multiple Resources with try-with-resources

## Why Manage Multiple Resources Within One Scope?

A runtime operation often requires multiple resources simultaneously. When reading and transferring a file, an application may open an input stream, an output stream, and a buffer. When querying a database, an application may hold a connection, a prepared statement, and a result set. When calling an HTTP service, an application may hold a response body, a decoding stream, and a target file.

Every resource must be terminated on time. Forgetting to close a stream or connection can leave file descriptors and sockets held open; connection pools can become exhausted; native buffers can continue occupying memory; and other tasks may have to wait even after primary processing has finished. The problem becomes harder when a single operation involves multiple interdependent resources and an initialization or processing step can throw an exception.

Java provides **try-with-resources** to bind the lifecycle of multiple resources to a single block. Resources declared in the resource specification section are automatically closed when the `try` block exits, even when an exception or `return` occurs. This mechanism expresses ownership directly at the point of use and guarantees closing order in reverse of initialization order.

In runtime resource management, try-with-resources is an important tool for managing files, streams, sockets, JDBC resources, and handles implementing `AutoCloseable`. It supports deterministic scope-based reclamation; setting load limits, timeouts, pool sizes, and managing asynchronous resources still require separate design.

## 1. Requirements for a Resource to Be Used with try-with-resources

The resource must implement the `java.lang.AutoCloseable` interface. This interface defines the `close()` method:

```java
public interface AutoCloseable {
    void close() throws Exception;
}
```

`java.io.Closeable` extends `AutoCloseable` and narrows the `close()` exception type to `IOException`. Many common Java APIs already implement one of these two interfaces, for example:

| Group | Examples |
|---|---|
| Files and streams | `InputStream`, `OutputStream`, `Reader`, `Writer`, `BufferedReader` |
| NIO | `FileChannel`, `DirectoryStream`, I/O streams created by `Files.lines()`, `Files.list()`, and `Files.walk()` |
| Networking | `Socket`, `ServerSocket`, `SocketChannel` |
| JDBC | `Connection`, `Statement`, `PreparedStatement`, `ResultSet` |
| Custom resources | Classes implementing `AutoCloseable` to release handles or return leases to a pool |

Not every object needing cleanup implements `AutoCloseable`. For example, `Lock`, `Semaphore`, certain native APIs, and some third-party library handles require `unlock()`, `release()`, or custom APIs. For these resources, use `try/finally` or create an `AutoCloseable` wrapper with a clear contract.

### 1.1. Contract of `close()`

`close()` is the termination point of resource usage rights. Specific meanings depend on the API:

- Closing a file stream usually closes the underlying file descriptor.
- Closing a socket terminates or releases the socket according to protocol state.
- Closing a JDBC connection lease issued by a connection pool usually returns the lease to the pool; it does not necessarily close the physical connection immediately.
- Closing `Files.lines(path)` or `Files.walk(path)` releases the I/O resources held by the stream.
- Closing a wrapper stream usually closes the underlying stream as well if the wrapper is designed with cascading close semantics.

Do not assume every `close()` behaves identically. Read the API contract to know whether the operation closes a physical resource, returns a lease to a pool, or only releases a wrapper layer.

Because `AutoCloseable.close()` declares `throws Exception`, the compiler may require a method calling try-with-resources to catch or declare exceptions arising from initialization, the body, and resource closing. Many concrete types like `Closeable` only throw `IOException`, but closing errors still need to be handled according to the actual type's contract.

## 2. Syntax and Operational Rules

Basic syntax:

```java
try (ResourceType resource = acquireResource()) {
    use(resource);
}
```

Multiple resources can be declared in the same resource specification section, separated by semicolons:

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

Key rules:

1. Resources are initialized from left to right.
2. When the `try` block ends, resources are closed in reverse order, from right to left.
3. If initializing a resource fails, previously initialized resources that succeeded are still closed.
4. Resources are closed whether the block ends normally or via `return`, `break`, `continue`, or an exception.
5. If the body throws an exception and `close()` also throws an exception, the exception from the body is kept as the primary exception; errors from closing are attached to the suppressed exceptions list.
6. If the body does not throw an exception but one or more `close()` calls fail, the first closing error in close execution order is thrown; subsequent closing errors are suppressed.

If the body has already computed a value to `return` but a `close()` call fails, the exception from cleanup will be propagated outward instead of the return value. Therefore, callers must handle both errors in the main operation and errors when terminating resources.

In a `try` construct that also has `catch` and `finally`, resource closing completes before control enters the corresponding `catch`; the `finally` block runs after `try`/`catch`. Thus, code in `catch` can handle closing errors, while code in `finally` should not assume the resources are still open.

Lifecycle diagram:

```mermaid
flowchart TD
    A[Start try] --> B[Initialize resource 1]
    B --> C[Initialize resource 2]
    C --> D[Initialize next resource]
    D --> E[Run try body]
    E --> F[Close last resource]
    F --> G[Close resources in reverse order]
    G --> H[Proceed to catch/finally or continue after try]
    C -. Initialization fails .-> G
    D -. Initialization fails .-> G
    E -. Exception / return .-> F
```

The diagram illustrates the general idea: only resources that were successfully initialized need to be closed. If initializing the third resource fails, the first and second resources are still closed in reverse order.

### 2.1. Initialization and Closing Order

Example with three resources A, B, and C:

```java
try (Resource a = openA();
     Resource b = openB();
     Resource c = openC()) {
    use(a, b, c);
}
```

The order is:

| Phase | Order |
|---|---|
| Initialization | `openA()` → `openB()` → `openC()` |
| Usage | `use(a, b, c)` |
| Closing | `c.close()` → `b.close()` → `a.close()` |

Reverse closing order properly handles common dependency relationships: C is created based on B, B is created based on A; thus C terminates before B and A. If resource C depends on resource B, do not close B before C finishes.

### 2.2. Resources Declared in try Have Limited Scope

Variables declared in the resource specification section are only usable within the corresponding `try` body. After the block ends, the resource has been closed and the variable is no longer in scope.

```java
try (var reader = Files.newBufferedReader(path)) {
    String line = reader.readLine();
    process(line);
}
// reader has been closed and cannot be used here.
```

Do not return a closed resource outside the block. If the caller needs to continue using it, ownership must be transferred and closing must belong to the caller's scope.

## 3. Managing Multiple Resources in a Single Block

### 3.1. Copying Data Between Two Files

A copy operation requires an input stream and an output stream. Both must be closed even if reading, writing, or flushing fails.

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void copy(Path source, Path target) throws java.io.IOException {
    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(
                 target,
                 StandardOpenOption.CREATE,
                 StandardOpenOption.TRUNCATE_EXISTING,
                 StandardOpenOption.WRITE)) {
        input.transferTo(output);
    }
}
```

Input is opened first, output is opened second; when exiting, output is closed before input. This fits because output is initialized later and may need to complete write operations before input ends. If creating output fails, the already-opened input is still closed automatically.

`transferTo()` is available since Java 9. On older Java versions, data can be read/written using a buffer in a loop while keeping the same try-with-resources structure.

### 3.2. JDBC: Connection, Statement, and Result Set

A JDBC query typically has a dependency relationship: `PreparedStatement` is created from `Connection`; `ResultSet` is created from `PreparedStatement`. All three can be declared within try-with-resources:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

String findStatus(DataSource dataSource, long jobId) throws java.sql.SQLException {
    String sql = "select status from jobs where id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, jobId);

        try (ResultSet result = statement.executeQuery()) {
            if (result.next()) {
                return result.getString("status");
            }
            return null;
        }
    }
}
```

`ResultSet` closes first, followed by `PreparedStatement`, and finally `Connection`. The nested structure clearly shows that the result set only lives while reading results; the statement lives during the query; and the connection lives throughout the database operation.

If `DataSource` uses a connection pool, `connection.close()` usually returns the lease to the pool. Therefore, application code must call `close()` even if the query throws an exception. Do not hold a connection during long CPU processing or HTTP calls if unnecessary, because holding connection leases too long reduces the pool's serving capacity.

### 3.3. Reading Streams Returned by Files

Some `Files` methods return a `Stream` associated with I/O resources. These streams must be closed:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

List<String> findLargeLines(Path path) throws IOException {
    try (java.util.stream.Stream<String> lines = Files.lines(path)) {
        return lines
                .filter(line -> line.length() > 200)
                .collect(java.util.stream.Collectors.toList());
    }
}
```

`Files.lines()`, `Files.list()`, and `Files.walk()` can hold file descriptors or directory handles until the stream is closed. Completing a terminal operation should not be treated as a substitute for `close()`; manage I/O streams using try-with-resources.

Not every Java Stream owns off-heap resources. Streams from collections generally do not hold files/sockets. However, if a stream API has a `close()` contract or is created from an I/O source, close it according to the source's contract.

## 4. Dependent Resources and Closing Order

### 4.1. Using a Single Resource Specification When Relationships Are Clear

When resources are independent at initialization or can be declared sequentially in the same scope, a single try-with-resources block keeps code concise and makes closing order obvious.

For example, opening a reader and writer:

```java
try (var reader = Files.newBufferedReader(source);
     var writer = Files.newBufferedWriter(target)) {
    String line;
    while ((line = reader.readLine()) != null) {
        writer.write(line);
        writer.newLine();
    }
}
```

Writer is closed before reader. If the writer depends on the reader during processing, closing the writer first still makes sense because writing must finish before the reader is closed.

### 4.2. Using Nested try Blocks When Scopes Differ

Not every resource has the same lifetime. If an outer resource needs to outlive an inner resource, nested try blocks can be used:

```java
try (var connection = dataSource.getConnection()) {
    configureSession(connection);

    try (var statement = connection.prepareStatement(SQL);
         var result = statement.executeQuery()) {
        consume(result);
    }

    recordAudit(connection);
}
```

In this example, the statement and result set are only needed within the query scope. The connection is also used to record an audit after the query, so the connection's scope encloses the inner scope.

### 4.3. Later Resource Initialization Depends on Earlier Resource

If resource B needs resource A to initialize, A must be created before B. When closing, B is closed before A.

```java
try (var socket = new java.net.Socket(host, port)) {
    var input = socket.getInputStream();
    var output = socket.getOutputStream();
    exchange(input, output);
}
```

Socket is the sole resource in the specification; the streams are used within the socket's scope. `Socket.close()` terminates the socket and releases the streams attached to it. This approach avoids closing the same underlying resource through multiple handles. If a different API requires closing streams separately, follow that API's contract.

An important review principle is not to close the same physical resource redundantly through multiple wrappers or aliases. If the outer wrapper is already responsible for closing the delegate, only manage the outermost wrapper in the resource specification.

## 5. What Happens When Initialization or Processing Fails?

### 5.1. Initializing the Second Resource Fails

Suppose resource A opened successfully, but resource B fails to open:

```java
try (var input = Files.newInputStream(source);
     var output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

If `newOutputStream(target)` throws `IOException`, the `try` body does not run. Java still calls `input.close()` to release the already-opened input. There is no need to write an extra `finally` to close input.

This is very important when opening multiple resources in a chain: each successful initialization is tracked and automatically cleaned up if a later initialization fails.

### 5.2. Exception in the Body and Exception on Close

When the body throws an exception, Java still closes all resources in reverse order. If one or more `close()` calls also throw exceptions, the original exception remains the primary exception. Errors during closing are attached via the *suppressed exception* mechanism.

Illustrative example:

```java
final class DemoResource implements AutoCloseable {
    private final String name;

    DemoResource(String name) {
        this.name = name;
    }

    void use() throws java.io.IOException {
        throw new java.io.IOException("Error using " + name);
    }

    @Override
    public void close() throws java.io.IOException {
        throw new java.io.IOException("Error closing " + name);
    }
}

try (var first = new DemoResource("A");
     var second = new DemoResource("B")) {
    first.use();
} catch (Exception e) {
    System.out.println("Primary exception: " + e.getMessage());
    for (Throwable suppressed : e.getSuppressed()) {
        System.out.println("Cleanup exception: " + suppressed.getMessage());
    }
}
```

In this example, the body throws an error when using A. When exiting the block, B is closed before A; both closes fail. The error using A is the primary exception; the two closing errors are accessed via `getSuppressed()` in the order they occurred.

Do not just log `e.getMessage()` and ignore the stack trace or suppressed exceptions. If a closing error is a sign of a failing file system, socket, or pool, that information can be critical for finding the root cause.

### 5.3. No Exception in the Body, but Close Fails

If the body runs successfully but `close()` throws an exception, the close exception is propagated out of the try block. With multiple resources, the first failing resource in close execution order produces the primary exception; errors from subsequent closes are added to suppressed exceptions.

Thus, try-with-resources does not make cleanup errors disappear. It guarantees every close is attempted and preserves error details in a structured way.

### 5.4. Comparison with Manual try/finally

Manual code is error-prone when both the body and `close()` throw exceptions:

```java
Resource resource = open();
try {
    use(resource);
} finally {
    resource.close();
}
```

If `use()` throws an exception and `close()` also throws an exception, the exception from `close()` can mask the original error. With multiple resources, code also has to nest `try/finally` blocks and manually ensure reverse-order closing.

Try-with-resources handles these cases automatically and keeps closing errors as suppressed exceptions. Only use manual `try/finally` when the resource does not implement `AutoCloseable` or requires a specialized cleanup protocol; in that case, preserve the original exception and avoid leaking resources.

## 6. Reusing Resource Variables and Java Version Differences

Since Java 7, new variables can be declared in the resource specification section. Since Java 9, a variable declared outside can be used if it is `final` or *effectively final*:

```java
java.io.BufferedReader reader = Files.newBufferedReader(path);
try (reader) {
    process(reader);
}
```

Java 9 allows referencing an existing resource variable without redeclaring the variable name. After the block ends, reader remains a variable in the outer scope, but the resource is closed; do not continue using it.

`var` is only supported from Java 10 onward for local variables with inferred types. For example, `try (var input = ...)` requires Java 10 or higher. If the project runs on Java 8 or Java 9, declare types explicitly. Choose syntax according to the JDK version the project compiles and runs on. `Stream.toList()` is only available from Java 16; the example using `Collectors.toList()` above is compatible with Java 8 and higher.

A reassigned variable cannot be used in a Java 9-style resource specification, because the variable must be final or effectively final. This helps Java stably identify which handle needs closing.

## 7. Implementing AutoCloseable for Custom Resources

When an application manages a group of related resources, a class implementing `AutoCloseable` can be created to consolidate ownership into a single object. For example, a component that opens a temporary file and provides a writer:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class TemporaryReport implements AutoCloseable {
    private final BufferedWriter writer;
    private boolean closed;

    TemporaryReport(Path path) throws IOException {
        this.writer = Files.newBufferedWriter(path);
    }

    void writeLine(String line) throws IOException {
        if (closed) {
            throw new IllegalStateException("Report is already closed");
        }
        writer.write(line);
        writer.newLine();
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }
        closed = true;
        writer.close();
    }
}
```

Callers can use it:

```java
try (var report = new TemporaryReport(java.nio.file.Paths.get("report.tmp"))) {
    report.writeLine("runtime resource summary");
    report.writeLine("all resources released");
}
```

The `TemporaryReport` class owns the writer and is responsible for closing it. The caller only owns `TemporaryReport` within the scope. There is no need to declare both `TemporaryReport` and `report.writer` in the same try-with-resources, because closing report already closes the writer according to wrapper ownership.

This example illustrates idempotent close in single-threaded usage. If the same instance can be closed concurrently from multiple threads, the `closed` field must be protected with synchronization or an appropriate atomic mechanism. Do not add thread-safety arbitrarily if the API does not require it, but clearly state the usage contract.

### 7.1. Rules When Writing `close()`

- Close internal resources in reverse order of creation.
- Attempt to clean up remaining resources even if one close fails.
- Do not mask the original exception if cleanup is called during an error-handling flow.
- Specify clearly whether `close()` may be called multiple times or only once.
- Do not allow the object to continue providing handles after closing.
- If cleanup can block, consider a timeout or an appropriate separate shutdown API.

If a class owns multiple resources, a simple approach is for the class itself to use internal try-with-resources inside `close()` or build a sequential closing structure with error handling. Avoid writing a resource-closing loop that stops immediately on the first error, leaving remaining resources leaked.

## 8. Resources That Do Not Support AutoCloseable

Some resources have acquire/release APIs but do not implement `AutoCloseable`. For example, `Lock` needs `unlock()` and `Semaphore` needs `release()`. Use `finally` to guarantee the release action:

```java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

With a semaphore:

```java
permits.acquire();
try {
    performLimitedWork();
} finally {
    permits.release();
}
```

To use try-with-resources, a wrapper representing a permit lease can be created:

```java
final class PermitLease implements AutoCloseable {
    private final Semaphore semaphore;
    private boolean released;

    PermitLease(Semaphore semaphore) {
        this.semaphore = semaphore;
    }

    @Override
    public void close() {
        if (!released) {
            released = true;
            semaphore.release();
        }
    }
}

PermitLease acquirePermit(Semaphore semaphore) throws InterruptedException {
    semaphore.acquire();
    return new PermitLease(semaphore);
}

try (var ignored = acquirePermit(permits)) {
    performLimitedWork();
}
```

The wrapper represents the permit as a scoped lease. In a multi-threaded implementation, if the same lease could be closed from multiple threads, the release operation must be protected so the permit is not returned multiple times. For `Lock`, do not transfer the lease to another thread if the lock's contract requires unlocking on the same thread that acquired the lock.

## 9. Asynchronous Resources and Limits of Lexical Scope

Try-with-resources closes resources when control flow leaves the `try` block. It does not automatically wait for a submitted asynchronous task.

Unsafe example:

```java
try (var input = Files.newInputStream(path)) {
    executor.submit(() -> consume(input));
} // input may close before the task starts or finishes.
```

The task may start after the stream has already closed. Choose one of the following designs:

- Process synchronously inside the scope before closing.
- Wait for the task to complete inside the scope, with an appropriate timeout.
- Transfer resource ownership to the task and let the task close it upon completion.
- Read the necessary data into an independent object before closing the resource, then pass that data to the task.

```java
void submitFile(Path path, ExecutorService executor) throws IOException {
    executor.submit(() -> {
        // The task opens the resource itself after the worker starts running.
        try (InputStream input = Files.newInputStream(path)) {
            consume(input);
        } catch (IOException e) {
            reportFailure(e);
        }
    });
}
```

The snippet above assumes `Path`, `Files`, `InputStream`, `IOException`, `ExecutorService`, `consume`, and `reportFailure` are already imported or defined in the application. The task receives `Path`, then opens and owns the stream within its own scope. If the task is rejected or cancelled before running, the file stream was never opened so no handle is abandoned. While the task is running, cancellation still needs to be handled cooperatively; `try-with-resources` closes the stream when the task actually leaves the block. This is usually simpler than transferring an open handle across an asynchronous boundary.

With `CompletableFuture`, cleanup can be attached to a completion stage, but ensure all success/failure/cancel branches pass through a single release point. Do not let try-with-resources close the resource immediately after creating the future if the future still uses the resource.

## 10. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using multiple resources but closing only the last one | Other handles leak | Declare all in try-with-resources or nested scopes |
| Closing in creation order | Dependency is closed while dependent resource is still in use | Let try-with-resources close in reverse order |
| Opening a later resource fails setup, forgetting to close earlier resource | Leak when setup fails | Declare resources in the same specification or nested try blocks |
| Closing both wrapper and delegate as two separate resources | Double close or state error | Only manage the wrapper that owns the delegate |
| Thinking a stream with a terminal operation closes itself | File descriptor may remain open | Close I/O streams with try-with-resources |
| Catching an exception and ignoring `getSuppressed()` | Loss of cleanup failure cause | Log the full exception and suppressed exceptions |
| Using TWR with a resource not implementing `AutoCloseable` | Does not compile | Use `finally` or a lease wrapper |
| Sending a resource to an async task then leaving the block | Task uses an already-closed resource | Wait for completion or transfer ownership to the task |
| Thinking TWR applies a timeout automatically | `close()` can block for a long time | Design separate timeout/cancellation per API |
| Using `var` in an older JDK project | Does not compile | Use explicit types matching the Java version |

## 11. try-with-resources Review Checklist

When reviewing code that manages multiple resources, check:

1. Does every resource needing cleanup implement `AutoCloseable` or have a corresponding `finally`?
2. Are resources declared in a single specification or nested scopes matching their actual lifetimes?
3. Do initialization and closing orders reflect dependency relationships?
4. If a resource in the middle fails to initialize, are previously opened resources closed?
5. If the body throws an exception and close also fails, are the primary exception and suppressed exceptions preserved?
6. Does the wrapper close the delegate, and does the code accidentally close the same resource twice?
7. With a connection pool, does `close()` mean returning a lease to the pool or closing a physical connection?
8. Are any I/O streams like `Files.lines()`, `Files.list()`, or `Files.walk()` left unclosed?
9. Is any resource used after its scope ends or passed to an asynchronous task?
10. Are appropriate timeouts and cancellation in place for acquire/use/close operations that can block?
11. Does the project's Java version support the syntax being used?
12. Do logs/metrics record cleanup failures, lease hold times, and pool exhaustion?

## Conclusion

Try-with-resources binds the lifecycle of multiple `AutoCloseable` resources to a single scope, initializing from left to right and closing from right to left. If an initialization step fails, already-opened resources are still closed. If both the body and `close()` fail, Java keeps the body's exception as the primary error and stores cleanup errors in suppressed exceptions.

When managing files, streams, JDBC, sockets, and dependent resources, choose scopes according to actual lifetimes, declare in dependency order, avoid duplicate closing of wrappers/delegates, and check all error paths. For resources that do not implement `AutoCloseable` or are transferred to asynchronous tasks, establish separate release/ownership contracts. Following these rules helps applications release file descriptors, sockets, connection leases, and buffers on time, reducing leak risks and pool exhaustion under increasing load.
