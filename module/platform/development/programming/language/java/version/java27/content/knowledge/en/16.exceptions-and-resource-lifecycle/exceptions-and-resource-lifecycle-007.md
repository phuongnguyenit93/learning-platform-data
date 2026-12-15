# Explicit Resource Lifecycle Management and Leak Detection in Java 27

In the **Exceptions and Resource Lifecycle** chapter, handling `Exception` properly is only part of safe programming. Applications must also return finite resources borrowed from the operating system, runtime, or external services: file descriptors, sockets, database connections, I/O streams, thread pools, and native memory regions.

**Java manages object memory with a garbage collector (GC), but GC does not replace a resource-closing protocol.** An unreachable object may still remain uncollected for some time; meanwhile, a file or socket attached to it can keep holding system resources. Java 27 provides an explicit, stable model: define **who owns the resource**, scope **how long it is used**, and close it with `try-with-resources` or a corresponding controlled cleanup mechanism.

This lesson focuses on Java SE 27 APIs that remain current today. Approaches relying on `finalize()`, calling `System.gc()` hoping to close files, or assuming the JVM immediately releases resources when a variable leaves scope **are not reliable lifecycle strategies**.

## 1. How Do Resources Differ from Ordinary Java Objects?

Not every Java object requires `close()`. A `String`, a data record, or an `ArrayList` holding only values generally needs no explicit cleanup. However, an object managing *off-heap* resources or a subsystem with an independent lifecycle may require a close action:

| Resource kind | Current Java API examples | If not closed |
| --- | --- | --- |
| File / I/O stream | `Files.newInputStream`, `Files.newBufferedReader`, `FileChannel` | Handle count rises; files remain unreleased or locked |
| Directory / file-reading stream | `Files.lines`, `Files.list`, `Files.walk` | Holds file/directory-reading resources until closed |
| Socket | `Socket`, `ServerSocket`, NIO channels | Occupies connections/descriptors; may fail to release in time under heavy load |
| JDBC | `Connection`, `Statement`, `ResultSet` | Holds connections or cursors; exhausts connection pool |
| Executor | `ExecutorService` | Tasks/threads or queues persist beyond need |
| Scoped native memory | `Arena.ofConfined()`, `Arena.ofShared()` | Native memory is not freed at the intended time |
| Custom application resource | Class implementing `AutoCloseable` | Class flush, release, or cleanup procedures never run |

*Note:* The term "leak" does not mean only an ever-growing heap. It also covers **resource leaks**: resources allocated or borrowed and not returned in reasonable time, leading to quota exhaustion, degraded throughput, or system hangs.

### 1.1. A Simple Lifecycle Model

```text
acquire/open
    |
    v
use (permitted usage scope)
    |
    +---- succeeds ---------+
    |                       |
    +---- throws exception -+--> close/release --> closed or close error reported
    |                       |
    +---- early return -----+
```

The goal is to ensure every path after **successful acquisition** has a proper cleanup path. If opening a second resource fails, the first resource must still be closed; do not cover only the business happy path.

### 1.2. Distinguishing Three Types of Incidents

- **Heap memory leak:** Objects remain unnecessarily reachable, such as an unboundedly growing cache collection.
- **Resource leak:** Forgetting to close files, cursors, connections, executors, or native arenas on time.
- **Contention without a leak:** A connection is still actively held by a slow query, a task is blocked, or a pool is configured too small. Symptoms can resemble a leak, yet the root cause differs.

Diagnosing the incident kind correctly determines whether to inspect a heap dump, thread dump, pool counters, file descriptors, or native-memory metrics.

## 2. Ownership Rules: Who Opens, Who Closes?

A good contract clearly states **which component is responsible for closing the resource**. A common practical rule is: **the component that creates or borrows a resource closes it when work finishes**, unless the API documentation explicitly transfers ownership.

Example of a method opening a file and completing all work locally:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static long countLines(Path path) throws IOException {
    try (var lines = Files.lines(path)) {
        return lines.count();
    }
}
```

Here `countLines` creates the file-backed stream and owns it. The method returns a `long`, never letting the resource escape its scope, so it can close immediately.

Conversely, if a factory **returns an open resource**:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static BufferedReader openReader(Path path) throws IOException {
    return Files.newBufferedReader(path);
}
```

The caller receives ownership and must close it:

```java
try (BufferedReader reader = openReader(path)) {
    System.out.println(reader.readLine());
}
```

**Do not close `reader` inside `openReader` before returning it**, because the returned object would become unusable. The contract should state explicitly: "caller owns the returned reader and must close it".

### 2.1. Borrowed Resources vs. Owned Resources

Some methods only **borrow** a resource managed by the caller:

```java
static String firstLine(BufferedReader borrowed) throws IOException {
    return borrowed.readLine();
    // Do not call borrowed.close(): ownership lies outside.
}
```

Calling `close()` inside `firstLine` can break subsequent work the caller still needs to do with the reader. The parameter name `borrowed` merely expresses the contract; Java has no built-in type system distinguishing owned vs. borrowed references.

Mental model table:

| Situation | Who closes? |
| --- | --- |
| Method opens file, reads everything, and returns data | The method |
| Factory returns an open stream/reader | The caller, unless API says otherwise |
| Method only uses a connection passed in by caller | The caller or outer transaction scope |
| Connection acquired from a pool | The borrower calls `close()` to return it to the pool per implementation contract |
| Class holds a resource for repeated use | The class implements `AutoCloseable`, and the class's owner closes it when done |

Do not apply "whenever you see `AutoCloseable`, close it immediately" if the object is *borrowed* and still used elsewhere.

## 3. `AutoCloseable` and `Closeable`: Resource-Closing Contracts

`java.lang.AutoCloseable` is the foundational interface for objects that must release resources. Its method is:

```java
public interface AutoCloseable {
    void close() throws Exception;
}
```

When an object is declared in the resource specification of `try-with-resources`, Java automatically calls `close()` upon exiting the `try` block under language rules.

`java.io.Closeable` extends `AutoCloseable`, narrowing the `close()` exception to `IOException`:

```java
public interface Closeable extends AutoCloseable {
    void close() throws IOException;
}
```

Key differences to remember:

- `AutoCloseable.close()` may declare throwing `Exception`; concrete classes should narrow the exception type or throw no checked exception if possible.
- The general contract of `AutoCloseable` **does not require `close()` to be idempotent**. Closing twice can have implementation-specific behavior.
- `Closeable` specifies that closing an already-closed resource has no effect, though you should still check the specific resource documentation when designing wrappers.
- Avoid letting `AutoCloseable.close()` throw `InterruptedException`, because it interacts awkwardly with interrupted state and suppressed exceptions.
- Closing a resource **does not mean** deleting the object from the heap immediately; after closing, the object may remain referenced while its underlying resource must be managed per contract.

### 3.1. Not Every Stream Needs Closing

Pure in-memory streams generally hold no external resources:

```java
var result = java.util.List.of(1, 2, 3)
    .stream()
    .map(n -> n * 2)
    .toList();
```

In this case, there is no need for `try-with-resources` just to close `List.stream()`. However, `Files.lines`, `Files.list`, or `Files.walk` return streams **with resources that must be closed**. The rule is to **check the stream source and API docs**, not just the `Stream<T>` type.

## 4. `try-with-resources`: The Default Choice

The most modern syntax for closing resources in Java is `try-with-resources`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String readFirstLine(Path path) throws IOException {
    try (var reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Whether `readLine()` finishes, throws an exception, or the method hits an early `return`, Java still calls `reader.close()` when leaving scope. If opening the reader fails, no resource was successfully initialized, so there is no reader to close.

Closing runs **before control flow leaves the statement**, even on a `return` inside `try`. Exceptions from `close()` can still affect how the block exits, so never treat `close()` as an operation that always succeeds.

### 4.1. Multiple Resources and Closing Order

Multiple resources can be declared in the same resource specification:

```java
try (var first = Files.newBufferedReader(firstPath);
     var second = Files.newBufferedReader(secondPath)) {
    System.out.println(first.readLine());
    System.out.println(second.readLine());
}
```

The order is:

1. Open `first`.
2. Open `second`.
3. Run the `try` body.
4. Close `second`.
5. Close `first`.

**Closing happens in reverse order of successful initialization.** If opening `second` fails, Java still closes `first`. This is a major advantage over writing nested `finally` blocks manually.

### 4.2. Using Pre-Existing Variables (Java 9+)

If a resource is a `final` or effectively final local variable, you can pass that variable directly into the resource specification:

```java
var reader = Files.newBufferedReader(path);

try (reader) {
    System.out.println(reader.readLine());
}
// reader is now closed
```

Important conditions: the variable must satisfy `final`/effectively final rules and be in a valid scope. Do not interpret this syntax as "cloning" the resource or making ownership automatically obvious; the `try` block itself takes responsibility for calling `close()` on that object.

**Avoid reusing a resource after it has been closed**, unless the specific API explicitly documents which operations remain valid.

## 5. Exceptions During Close: Primary and Suppressed Exceptions

Releasing resources can also fail: output flushing may fail, sockets may error, or connections may drop during `close`. If the `try` body already threw an exception, Java must preserve the **primary cause** without losing the resource-closing error.

With `try-with-resources`:
- An exception thrown in the `try` body is the **primary exception**.
- Exceptions from `close()` while handling the primary are recorded as **suppressed exceptions** on the primary.
- If the body threw no exception yet multiple `close()` calls fail, the error from the resource closed **first** (in reverse order) is primary, and subsequent close errors are suppressed.

### 5.1. Standalone Runnable Example

```java
import java.io.IOException;

public class SuppressedExceptionDemo {
    static final class FailingResource implements AutoCloseable {
        private final String name;

        FailingResource(String name) {
            this.name = name;
        }

        @Override
        public void close() throws IOException {
            System.out.println("Closing " + name);
            throw new IOException("Close failure: " + name);
        }
    }

    public static void main(String[] args) {
        try (var first = new FailingResource("first");
             var second = new FailingResource("second")) {
            throw new IllegalStateException("Business failure");
        } catch (Exception primary) {
            System.out.println("Primary: " + primary.getMessage());

            for (Throwable suppressed : primary.getSuppressed()) {
                System.out.println("Suppressed: " + suppressed.getMessage());
            }
        }
    }
}
```

Output:

```text
Closing second
Closing first
Primary: Business failure
Suppressed: Close failure: second
Suppressed: Close failure: first
```

Suppressed information matters when debugging: reading only the primary's message can miss evidence that resources failed to close. Printing or logging full stack traces usually displays suppressed exceptions; when logging manually, ensure that information is not stripped.

### 5.2. Why Careless `finally` Usage Fails

Traditional pattern:

```java
Resource resource = acquire();

try {
    use(resource);
} finally {
    resource.close();
}
```

If `use()` throws an exception and `close()` throws another, the exception from `close()` **overwrites** the original business error. Moreover, with multiple resources, manually coordinating ordered closing and preserving suppressed exceptions is error-prone.

Therefore `try-with-resources` is the default choice whenever the type implements `AutoCloseable`. Use `finally` when a resource does not support `AutoCloseable` or when a special protocol cannot be expressed by a simple `close()`.

## 6. Handling Close Errors Responsibly

Never silently ignore `close()` failures on resources that may flush data or commit important work.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void export(Path path, String data) throws IOException {
    try (var writer = Files.newBufferedWriter(path)) {
        writer.write(data);
    }
}
```

For many writers, closing includes flushing buffers; if an I/O error occurs, the method can still throw `IOException`. The caller must decide whether to retry, report failure, or clean up incomplete output files.

**Closing is not a transaction commit.** JDBC transactions require explicit commit/rollback along business boundaries. Similarly, writing critical files requires a temporary-file and atomic-replace strategy where supported, rather than assuming `close()` guarantees durable writes or atomic updates.

### 6.1. A Custom `AutoCloseable` Wrapper

If a class owns a resource, make ownership and closed state explicit:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ManagedInput implements AutoCloseable {
    private final InputStream input;
    private boolean closed;

    public ManagedInput(Path path) throws IOException {
        input = Files.newInputStream(path);
    }

    public int read() throws IOException {
        if (closed) {
            throw new IllegalStateException("Input already closed");
        }
        return input.read();
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }
        closed = true;
        input.close();
    }
}
```

Usage:

```java
try (var input = new ManagedInput(path)) {
    System.out.println(input.read());
}
```

This example is intentionally simple and assumes **no concurrent access**. If multiple threads can read and close concurrently, design proper synchronization rather than using a bare boolean. Setting `closed = true` before calling `input.close()` prevents repeated close calls in this design, yet **does not guarantee the I/O layer released cleanly if `close()` throws**; handling that failure depends on the specific resource contract.

Do not add `finalize()` to this class. In modern Java, finalization is deprecated for removal and is no longer a reliable solution for deterministic cleanup.

## 7. Avoiding Ownership Bugs with Multi-Layer Wrappers

Many APIs offer wrappers such as `BufferedInputStream`, `BufferedReader`, `GZIPInputStream`, or decoding readers. When a wrapper owns the underlying resource, **closing the wrapper closes the underlying resource**.

```java
import java.io.BufferedInputStream;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static int readFirstByte(Path path) throws Exception {
    try (InputStream input =
             new BufferedInputStream(Files.newInputStream(path))) {
        return input.read();
    }
}
```

Here `BufferedInputStream` owns the underlying `InputStream`. There is no need to place both the inner stream and outer stream into two separate resource declarations only to invoke `close()` twice. Design should clearly specify where ownership transfers to the wrapper.

**Risk when building custom wrappers:** if a wrapper's constructor performs multiple allocation steps and fails halfway, the wrapper must clean up already-allocated resources itself before throwing. `try-with-resources` closes only resources that finished initializing and entered the resource specification.

### 7.1. When Multiple Sequential Components Must Be Opened

When resource B depends on A, use:

```java
try (var a = acquireA();
     var b = acquireB(a)) {
    use(a, b);
}
```

If `acquireB(a)` throws, `a.close()` still runs. If both A and B were created, B closes before A. Ensure `b.close()` does not close A again if both are declared as independent resources and B's contract did not take ownership of A.

## 8. File- and Directory-Backed Streams: Easily Overlooked Leaks

The Stream API can obscure I/O resources behind pipelines that look like ordinary collection transformations.

**Wrong:**

```java
import java.nio.file.Files;
import java.nio.file.Path;

// Do not repeat this on a server:
// long count = Files.lines(Path.of("app.log")).count();
```

`Files.lines(path)` returns a stream tied to an open file. The terminal operation `count()` only **consumes the stream**; it does not fulfill the source's `close()` obligation.

**Right:**

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static long nonBlankLines(Path path) throws IOException {
    try (var lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank()).count();
    }
}
```

For directories:

```java
static long countRegularFiles(Path root) throws IOException {
    try (var paths = Files.walk(root, 2)) {
        return paths
            .filter(Files::isRegularFile)
            .count();
    }
}
```

`Files.list` and `Files.walk` must likewise be closed. Traversal can raise I/O exceptions late in the pipeline; some Stream APIs wrap these as `UncheckedIOException`. Do not put `try` around only stream creation and assume subsequent traversal steps cannot fail.

### 8.1. Process and Return Data Rather Than an Open File-Backed Stream

A method can read and materialize results into a collection:

```java
static java.util.List<String> readAllNonBlank(Path path)
        throws IOException {
    try (var lines = Files.lines(path)) {
        return lines
            .filter(line -> !line.isBlank())
            .toList();
    }
}
```

Once `toList()` completes, the stream closes before the method returns the collection. However, this loads all results onto the heap; for very large files, process in chunks or design a streaming API with explicit ownership rather than always collecting into a list.

If an API **returns a `Stream<String>`** reading a file to the caller, it must document that the caller is responsible for calling `close()` and must not use the stream after closing.

## 9. JDBC: Returning Connections and Closing Cursors

JDBC is a common real-world source of resource leaks on servers. `Connection`, `PreparedStatement`, and `ResultSet` all work with `try-with-resources`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

static void printOpenOrders(DataSource dataSource) throws SQLException {
    String sql = "SELECT id FROM orders WHERE status = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setString(1, "OPEN");

        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Here `ResultSet` closes first, then `PreparedStatement`, and finally `Connection`. With a connection pool, `connection.close()` usually **returns the connection to the pool** rather than immediately closing the physical socket—though exact behavior depends on the pool/implementation contract.

**Do not close a connection managed by a framework/transaction manager** if you are only borrowing it within a transaction scope. In that case, the transaction-management code is the owner, and business methods simply use the supplied connection.

### 9.1. Transactions Require Their Own Policy

When auto-commit is disabled, the application must explicitly define when to commit, roll back, and handle exceptions. Never treat `close()` as a replacement for commit/rollback. Pools or frameworks may alter transaction state when a connection is returned; verify that policy in your tool's documentation.

### 9.2. Signs of Connection Leaks

- `getConnection()` wait times steadily grow.
- The pool reports "connection timeout" or runs out of available connections.
- Total borrowed connections do not return to normal levels after requests complete.
- Some queries are legitimately running very slowly, holding connections validly yet longer than expected.

Monitor **active / idle / pending / acquisition timeout** metrics alongside logging acquire and release points by request correlation ID; avoid writing passwords or sensitive credentials into logs.

## 10. `ExecutorService` and Task Lifecycles

Since Java SE 19, `ExecutorService` implements `AutoCloseable`. In Java 27 you can use `try-with-resources` to bind an executor's lifecycle to a scope:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ExecutorLifecycleDemo {
    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<Integer> answer = executor.submit(() -> 6 * 7);
            System.out.println(answer.get()); // 42
        }
    }
}
```

`executor.close()` initiates an orderly shutdown, stops accepting new tasks, and **waits for already-submitted tasks to finish** per contract. If the thread closing the executor is interrupted while waiting, default `close` invokes `shutdownNow`, continues waiting for active tasks to finish, and restores the interrupted status before returning.

**Important warning:** `close()` can block indefinitely or fail to finish if tasks do not terminate or ignore interruption. In production systems needing deadlines, proactively establish timeout, cancellation, and task-monitoring policies; `try-with-resources` does not enforce business-logic timeouts on its own.

### 10.1. Distinguish Short Scopes from Shared Services

- An executor created exclusively for a batch inside a method: close at the end of the batch.
- An executor shared across the lifetime of a service: let the service/application lifecycle manage and close it at shutdown, **not** after every request.
- A task may create or use child resources; the task must close its own child resources, because closing the executor does not automatically close files or connections opened inside tasks.

Never adopt a "create an executor per request and forget shutdown" pattern merely because executors do not directly hold file descriptors. Threads and queues are also finite resources that require management.

## 11. Native Memory: Using `Arena` for Controlled Scopes

The Foreign Function & Memory API is a standard API in modern Java (finalized in Java 22). `java.lang.foreign.Arena` manages the lifecycle of one or more native `MemorySegment` instances. Confined or shared arenas can be closed explicitly:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class NativeMemoryScopeDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment memory = arena.allocate(16);
            memory.set(ValueLayout.JAVA_BYTE, 0, (byte) 42);

            System.out.println(
                memory.get(ValueLayout.JAVA_BYTE, 0)
            ); // 42
        } // Native memory managed by arena is released
    }
}
```

Once the arena closes, memory segments tied to that scope can no longer be accessed per contract. `Arena.ofConfined()` permits access from the owning thread; `Arena.ofShared()` permits multi-threaded access under API conditions.

**Do not use `Arena.ofAuto()` as the default for memory needing deterministic release by a deadline**, because automatic arena lifetimes depend on reachability/GC. `Arena.global()` has global lifetime and cannot be closed via `close()`; use it only when intentionally accepting that unbounded lifetime.

Not every native allocation or memory from third-party libraries is automatically tracked by Native Memory Tracking (NMT). Using FFM or JNI libraries still requires tracking the specific ownership contract of each resource.

## 12. `Cleaner` and GC: Safety Net, Not a Timing Guarantee

`java.lang.ref.Cleaner` can assist with cleanup after an object becomes unreachable, yet **does not guarantee cleanup runs promptly or before process exit**. It is not a replacement for `close()` on resources with clear lifetimes.

Some APIs have internal cleanup mechanisms to mitigate forgotten closes. Even so, applications must still use explicit resource lifecycles per API contracts. Never rely on:
- `System.gc()` closing resources immediately.
- `finalize()` running on time or remaining supported long-term.
- Objects leaving a block automatically making file descriptors/sockets disappear.
- Stable heap usage proving there is no native/resource leak.

Java has deprecated finalization for removal; avoid writing new code relying on finalizers to release resources.

## 13. What Signals Reveal a Resource Leak?

Leaks typically show up as **drift growing over time after workloads finish**, not in a single isolated snapshot.

| Symptom | Likely issue to check | Signal or tool |
| --- | --- | --- |
| "Too many open files", unable to open new sockets | File descriptor / socket leak | Descriptor counts, I/O metrics, `lsof`, `/proc/<pid>/fd` on Linux |
| Cannot obtain a JDBC connection | Unreturned pool connections, long transactions, stuck queries | Pool active/idle/pending, checkout duration |
| Growing thread count, shutdown hangs | Unclosed executor, stuck tasks | Thread dumps, executor metrics, JFR |
| Process RSS grows while heap stays flat | Native memory, direct buffers, thread stacks | NMT if enabled, OS metrics, native profilers |
| Post-GC heap grows across cycles | Objects stay reachable, unbounded caches | JFR `OldObjectSample`, heap histogram/dump, GC metrics |
| Windows reports file in use by application | Unclosed handles or lingering locks | Handle inspection, monitoring, app-level open/close logs |
| Unit tests pass, high-load runs fail | Per-request accumulating leak | Load tests comparing before/after resource counts |

**Do not conclude a leak from a single warning.** Pools may intentionally retain resources for reuse; threads may be executing slow work; heap usage fluctuates with GC. Always compare state after load stops and across equivalent processing checkpoints.

### 13.1. Six-Step Investigation Process

1. **Identify the resource kind**: descriptor, connection, thread, heap, native memory, or file lock.
2. **Capture a baseline** before ramping load: handle counts, active connections, threads, post-GC heap used, RSS, throughput.
3. **Run a reproducible workload**, tracking acquire and release counts.
4. **Stop the workload**, allow reasonable time for in-flight work to finish, and re-measure metrics.
5. **Isolate code paths** that open without closing, including exception paths, early returns, timeouts, and cancellations.
6. **Fix with structured ownership and closing**, add repeated-iteration tests, and compare before/after metrics instead of only checking that exceptions stopped.

Logging with resource IDs and trace IDs helps match unbalanced acquire/release pairs. Never log sensitive paths, access tokens, or confidential file contents into uncontrolled diagnostic logs.

## 14. Current JDK Tools: `jcmd`, JFR, and NMT

Java 27 ships standard diagnostic tools. The commands below are **examples for authorized environments** and should not be run on production without evaluating overhead and data-access policies.

### 14.1. Finding Processes and Listing Supported Commands

```text
jcmd -l
jcmd <pid> help
```

`jcmd -l` lists discoverable JVM processes; attaching may require matching user and permissions. Not every launcher, process, or container exposes processes in the exact same way.

### 14.2. Capturing JDK Flight Recorder

```text
jcmd <pid> JFR.start name=ResourceTrace settings=profile duration=60s filename=resource-trace.jfr
jcmd <pid> JFR.check
```

JFR records runtime events for investigating CPU, allocations, threads, and certain I/O activity depending on configuration. Recordings can be analyzed with Java Mission Control or compatible tools.

Crucial point: **JFR does not automatically provide a list of "all currently open unclosed files" in every scenario**. Combine event data with OS descriptor or pool counts, ownership logs, and call paths. Recordings may contain sensitive application data; protect and limit retention of `.jfr` files.

### 14.3. Native Memory Tracking (NMT)

To analyze JVM-managed native memory, start the JVM with:

```text
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Then:

```text
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
# After reproducing the issue:
jcmd <pid> VM.native_memory summary.diff
```

NMT must be enabled at JVM startup with the appropriate flag; it incurs overhead. `reserved` and `committed` differ, and `reserved` should not be treated as actual RAM currently consumed. NMT tracks JVM allocation categories, **not all third-party library native allocations**, and **does not replace file-descriptor metrics**.

### 14.4. Heap Dumps and Thread Dumps

Heap histograms or heap dumps help when objects stay reachable—for example, a pool or cache accidentally holding references to resource wrappers. Thread dumps help locate tasks blocked on I/O, stuck threads, or unclosed executors.

Heap dumps can be very large, cause pauses, and contain sensitive data. Collect them in a controlled way following operational guidelines and security policies. Do not reach for a heap dump first when the clear symptom is file-descriptor exhaustion while heap remains flat.

### 14.5. OS-Level Inspection

On Linux, you can inspect a process's file descriptors via `/proc/<pid>/fd` or tools like `lsof -p <pid>`; on Windows, process handle tools such as Process Explorer can be used depending on permissions. Metrics vary across operating systems and containers; make sure to measure the exact target process/container under investigation.

## 15. Testing Resource Closing on Both Success and Failure Paths

A good test verifies that **`close` is called even when code throws midway**. Mock/fake resources can be used instead of opening real files:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class ResourceCloseTestDemo {
    static final class TrackingResource implements AutoCloseable {
        private final AtomicInteger closeCount;

        TrackingResource(AtomicInteger closeCount) {
            this.closeCount = closeCount;
        }

        @Override
        public void close() {
            closeCount.incrementAndGet();
        }
    }

    static void run(boolean fail, AtomicInteger closeCount) {
        try (var resource = new TrackingResource(closeCount)) {
            if (fail) {
                throw new IllegalStateException("Simulated failure");
            }
        }
    }

    public static void main(String[] args) {
        AtomicInteger closes = new AtomicInteger();

        run(false, closes);
        if (closes.get() != 1) {
            throw new AssertionError("Expected close after success");
        }

        try {
            run(true, closes);
            throw new AssertionError("Expected failure");
        } catch (IllegalStateException expected) {
            // Proves the exception escapes while close still executed.
        }

        if (closes.get() != 2) {
            throw new AssertionError("Close missing on failure path");
        }

        System.out.println("Close checks passed");
    }
}
```

This is a unit-level test for scope logic, not a substitute for JDBC pool or file-descriptor integration tests. In integration/load tests, monitor **in-use** resource counts before and after many calls, especially under timeouts, interruptions, exceptions, and request cancellations.

### 15.1. Edge Cases Worth Testing

| Test case | Expected behavior |
| --- | --- |
| Open resource, normal execution | Closed at the proper time |
| Early `return` from `try` body | Resource is still closed |
| `try` body throws `IOException`/runtime exception | Resource is still closed |
| Opening second resource fails | First resource is closed |
| Both business operation and `close()` fail | Primary preserved; close error in `getSuppressed()` |
| Multiple resources fail on `close()` | Reverse close order, suppressed preserved accurately |
| Method borrows caller's resource | Method does not close caller's resource |
| Callback/task uses resource after scope closes | Design rejects it or intentionally extends scope |
| Executor holds a non-terminating task | Timeout/cancellation/monitoring prevents indefinite hang |
| Repeating operation thousands of times | In-use resource count returns to baseline |

## 16. Designing Resource Scopes in Asynchronous Code

One of the subtlest mistakes is **closing a resource before a background task finishes using it**:

```java
// WRONG if the task runs after try has already closed reader:
// try (var reader = Files.newBufferedReader(path)) {
//     executor.submit(() -> consume(reader));
// }
```

This is not `try-with-resources` malfunctioning; **the resource-owning scope is too short** for the task's lifetime. There are two main approaches:

1. **Await task completion before closing** the resource (when the resource is safe for that thread/task).
2. **Have the task create and own its own resource**, closing it inside the task itself.

Example of the second approach:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class AsyncResourceDemo {
    static long count(Path path) throws IOException {
        try (var lines = Files.lines(path)) {
            return lines.count();
        }
    }

    public static void main(String[] args) throws Exception {
        Path path = Path.of("input.txt");

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<Long> task = executor.submit(() -> count(path));
            System.out.println(task.get());
        }
    }
}
```

The task owns the `Files.lines` stream it opened; the reader/stream always closes when the task exits, even if an exception occurs. The executor closes only after tasks have completed per the `ExecutorService.close()` contract. In complex async code, also manage cancellation, deadlines, and explicit per-task cleanup.

## 17. Comprehensive Example: Reading a File, Filtering Data, and Closing Every Scope

The program below uses a file-backed stream, processes lines, and returns a materialized result. It demonstrates *open — use — close* without letting the stream escape the method.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Objects;

public class ResourceLifecycleExample {
    static List<String> loadNonBlankLines(Path path) throws IOException {
        Objects.requireNonNull(path, "path");

        try (var lines = Files.lines(path)) {
            return lines
                .map(String::strip)
                .filter(line -> !line.isEmpty())
                .toList();
        }
    }

    public static void main(String[] args) throws IOException {
        Path path = Path.of("app.log");
        List<String> data = loadNonBlankLines(path);

        System.out.println("Loaded lines: " + data.size());
    }
}
```

**Execution path:** `Files.lines` opens the resource → stream pipeline reads data → `toList()` finishes → `lines.close()` is invoked → method returns a list independent of the reader/stream.

**Limitation:** If `app.log` is very large, `toList()` can consume substantial heap. For large datasets, process in batches or read incrementally inside the `try` scope without buffering everything in memory. To write output, split processing into a method receiving a `BufferedWriter` borrowed from an outer scope, or declare a writer scope alongside the reader rather than opening and closing a new output per line.

## 18. Common Mistakes Table

| Mistake | Consequence | Correct alternative |
| --- | --- | --- |
| Not closing `Files.lines()` after a terminal operation | Descriptor may remain open | `try (var lines = Files.lines(path)) { ... }` |
| Waiting for GC to close connections | Pool can exhaust before GC runs | Close within the pool-borrowing scope |
| Using `finalize()` for cleanup | No timing guarantee; deprecated API | `AutoCloseable` and `try-with-resources` |
| Writing `finally` to close multiple resources while ignoring suppressed | Loses root-cause info | Use `try-with-resources` |
| Closing a resource the caller still uses | Causes subsequent "closed" errors | Define clear ownership |
| Returning a file-backed stream without stating who closes it | Callers easily forget to close | Return data or document the owner |
| Creating an executor per request without shutting down | Grows threads/queues and retains tasks | Tie lifecycle to an appropriate scope |
| Closing a resource before an async task finishes | Task reads from a closed resource | Let the task own the resource or await before closing |
| Treating flat heap as proof of no leak | Misses native/descriptor leaks | Track metrics matching the resource type |
| Using NMT to count all file descriptors | NMT does not measure file descriptors | Use OS-level handle/FD metrics |
| Forgetting to handle writer `close()` errors | Can miss flush/output failures | Report/propagate `IOException`; manage output transactions |
| Using `try-with-resources` on an app-wide shared resource per request | Closes shared resource prematurely | Move closing to application shutdown |

## 19. Checklist for Adopting in a New API

Before considering a resource-handling flow safe, check:

1. **Where is the resource opened?** Are allocation/borrowing paths controlled?
2. **Who is the owner?** Is the resource borrowed or was ownership transferred?
3. **How long is the usage scope?** Could callbacks, tasks, or virtual threads access it after the method returns?
4. **Do all success, exception, and early-return paths close properly?**
5. **If there are multiple resources, does closing order match dependencies?**
6. **Are close exceptions observed or retained as suppressed exceptions?**
7. **Do transactions, flushing, and commits have requirements separate from `close`?**
8. **Is there a resource pool?** Do active/idle/pending metrics return to normal?
9. **Are files, network sockets, or native memory involved?** Have the right counters and diagnostic tools been chosen?
10. **Are there repeated-run, exception, async, and cancellation tests?**
11. **Does the resource hold sensitive data?** Are logs, JFR recordings, and heap dumps protected?
12. **Does anything rely on finalizers or GC to close?** If so, redesign with an explicit lifecycle.

**Concluding principle:** *Knowing where something is created is not enough; you must know who owns it, until when it is used, how it closes on failure, and how to measure that it was actually returned.* Java 27 provides `AutoCloseable` and `try-with-resources` to make that responsibility an explicit part of program structure.

## Official References

- [Java SE 27 API — AutoCloseable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/AutoCloseable.html): resource-closing contract, exceptions, and `try-with-resources`.
- [Java SE 27 API — Closeable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Closeable.html): I/O resource-closing contract.
- [Java Language Specification 27 — §14.20.3 try-with-resources](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.20.3): closing order, primary and suppressed exceptions.
- [Java SE 27 API — Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): `lines`, `list`, `walk`, and APIs opening filesystem streams.
- [Java SE 27 API — ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): `close`, shutdown, termination.
- [Java SE 27 API — Arena](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html): native memory scope and lifetime.
- [Java SE 27 API — Cleaner](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ref/Cleaner.html): cleanup without timing guarantees.
- [Java SE 27 — The jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): Flight Recorder and Native Memory Tracking.
- [Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-XX:NativeMemoryTracking` option.
- [Oracle Java SE 27 Troubleshooting — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): JFR, JMC, and native memory diagnostics.
