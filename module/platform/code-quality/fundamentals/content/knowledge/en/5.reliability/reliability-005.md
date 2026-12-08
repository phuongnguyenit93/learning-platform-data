# Resource Lifecycles and Cleanup on Every Execution Path

A program can run properly thousands of times and then gradually slow down and stop serving because every request leaks one database connection, one open file, or one semaphore permit. Conversely, closing a resource too early can cause asynchronous work to fail even though the original calling thread returned normally. To build reliable code, you must manage the **entire resource lifecycle**, from acquisition or borrowing through proper release.

In the **Reliability** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, this topic helps clarify the properties that make source code **reliable, understandable, and easy to change**. The focus is ensuring resources are cleaned up on every path: success, early return, exceptions, task cancellation, and partial initialization failures.

## 1. Resources and Resource Lifecycles

A **resource** is a finite object or capability that a program must manage during execution. Many resources require explicit release operations, because a Java object becoming unreferenced does not mean the underlying external resource is immediately returned.

| Resource type | When used | Typical release method | Consequence if held too long |
| --- | --- | --- | --- |
| Files, streams | Reading/writing data | Close stream or reader/writer | File descriptor exhaustion, unwritten data not flushed |
| Database connections | Queries, transactions | Close connection or return to pool per contract | Connection pool exhaustion, subsequent requests wait |
| Sockets, network connections | Network communication | Close socket/stream per protocol | Socket leaks, held buffers and connections |
| Locks | Protecting shared data regions | Corresponding unlock | Deadlocks or other threads waiting indefinitely |
| Semaphore permits | Limiting concurrent work | Release acquired permit | New work cannot get permission to run |
| Component-owned executor or thread pool | Executing background work | Stop accepting work and finish tasks per policy | Keeps threads alive, process fails to shut down cleanly |
| Temporary files | Storing intermediate data | Delete after use or per retention policy | Disk full, sensitive data left behind |
| Thread-bound context | Passing information within a task | Clear or restore context | Data from an old request leaks into a new request |

Distinguish the **Java object** from the **underlying finite resource**. The garbage collector primarily manages memory for collectible objects; never rely on GC timing or finalizers to ensure files are closed, connections returned, or locks released. These operations need explicit lifecycle boundaries.

### 1.1. Four stages

~~~text
Unowned
     |
     | acquire / open
     v
Owned and in use
     |
     | completion, error, early return, cancellation
     v
Cleaning up
     |
     | close / release / delete
     v
Released
~~~

When calling **acquire**, the program must know who is responsible for **release**. That boundary determines whether the resource is released at the right time and exactly once per contract.

Three classic mistakes:

- **Leaks:** allocated but never released on some execution path.
- **Premature release:** the resource is closed before its last consumer finishes work.
- **Use-after-release or wrong-owner release:** code continues reading a closed stream, releases an unacquired permit, or a helper function closes a shared object.

## 2. What Does "Every Path" Include?

The happy path is only one part of a program. Example:

~~~java
InputStream input = Files.newInputStream(path);
String header = readHeader(input);

if (header.isBlank()) {
    return; // input was never closed.
}

process(input); // May throw IOException.
input.close();
~~~

This snippet can leak the resource on early **return** or when **readHeader/process** throws an exception. Furthermore, opening one stream may succeed while a subsequent initialization step fails; you must not forget to close resources opened earlier.

When reviewing resource-management code, inspect these paths:

| Scenario | Question |
| --- | --- |
| Normal completion | Is the resource closed after its last use? |
| Early return | Does any branch bypass cleanup? |
| Exception during processing | Is there cleanup even if execution never reaches the last line? |
| Exception during close | Is the original processing error preserved? |
| Opening multiple resources | If opening the second resource fails, is the first already-opened resource closed? |
| Task cancellation or interruption | Are resources closed and interrupt signals handled per policy? |
| Asynchronous work | Is the resource closed before the async task actually completes? |
| Shared resources | Does any component mistakenly close a resource it does not own? |

Not every situation—such as the OS force-killing the process—can be guaranteed by a Java **finally** block. When crash recovery is required, combine OS mechanisms, durable storage, transactions, or startup cleanup routines.

## 3. Try-with-Resources: The Standard Approach for AutoCloseable

Java provides **try-with-resources** syntax for objects implementing **AutoCloseable** or **Closeable**. Resources are closed automatically upon exiting the try block, including on early return or exceptions.

### 3.1. Safe file-reading example

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class LineCounter {
    public long countNonEmptyLines(Path path) throws IOException {
        try (BufferedReader reader =
                     Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            long count = 0;
            String line;

            while ((line = reader.readLine()) != null) {
                if (!line.isBlank()) {
                    count++;
                }
            }

            return count;
        }
    }
}
~~~

After reading the entire file, the method returns the non-empty line count; **reader.close()** still runs. If **readLine()** throws an **IOException**, Java also attempts to close the reader before propagating the exception to the caller.

Declaring the resource directly in the try header makes **its lifecycle visible to readers**: the resource belongs to this block's scope and will be released upon exit.

### 3.2. Multiple resources are closed in reverse order

~~~java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(destination)) {
    input.transferTo(output);
}
~~~

In this example:

1. **input** is opened first.
2. **output** is opened second.
3. Upon exiting the block, Java closes **output** first, then closes **input**.
4. If opening **output** fails, the already-opened **input** is still closed by Java.

This is a major advantage over manual close statements scattered at the end of a method. Note: when writing files, **close()** can surface delayed flush/write errors. Never report success for a critical save operation before closing and error checks finish.

### 3.3. Primary exceptions and exceptions during close

Suppose processing a file throws **IOException A**, and then closing the file also throws **IOException B**. With try-with-resources, **A** is preserved as the primary exception, while **B** is attached to A's **suppressed exceptions** list.

~~~java
try (AutoCloseable resource = openResource()) {
    process(resource);
} catch (Exception error) {
    log(error);
    for (Throwable suppressed : error.getSuppressed()) {
        log(suppressed);
    }
    throw error;
}
~~~

**openResource**, **process**, and **log** here are illustrative helpers. The key point is that **error.getSuppressed()** helps diagnose both the error that failed the task and errors arising during cleanup; this is distinct from the cause chain from **getCause()**.

If no exception occurs inside the try body yet **close()** fails, the close exception becomes the error to handle. Therefore, "reaching the end of the try body" is not enough to declare success.

## 4. Finally: For Resources That Do Not Use AutoCloseable

Not every resource has a `close` method. For some resources such as **Lock** or **Semaphore**, an explicit **acquire/release** pair is needed. **finally** is suitable because it executes whether the try block exits normally or via an exception, provided the JVM continues executing.

### 4.1. Locks must be released on every path

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public final class Counter {
    private final Lock lock = new ReentrantLock();
    private long value;

    public void increment() {
        lock.lock();
        try {
            value = Math.addExact(value, 1L);
        } finally {
            lock.unlock();
        }
    }
}
~~~

If **Math.addExact** detects overflow and throws an exception, the lock is still unlocked. If **unlock()** were only called after the try body, the exception path would leave other threads blocked indefinitely.

The right order is **acquire the lock successfully, then enter try/finally**. With **lockInterruptibly()**, **InterruptedException** can occur before acquiring the lock; placing that call inside a block whose finally unconditionally unlocks could attempt to unlock a lock it never held.

### 4.2. Only release semaphore permits actually acquired

~~~java
import java.util.concurrent.Semaphore;

public final class LimitedOperation {
    private final Semaphore permits = new Semaphore(5);

    public void execute() throws InterruptedException {
        permits.acquire(); // May be interrupted before acquiring a permit.
        try {
            performWork();
        } finally {
            permits.release();
        }
    }

    private void performWork() {
        // Work requiring a concurrency limit.
    }
}
~~~

If **acquire()** throws **InterruptedException**, the try block never starts and **release()** is never called. Once a permit is acquired, even if **performWork()** throws, the permit is returned. Releasing a permit never acquired can accidentally raise the concurrency limit above design capacity.

For calls like **tryAcquire()** that can return **false**, check the return value and release only when acquisition succeeded.

### 4.3. Avoid returning or throwing from finally

~~~java
public int dangerousExample() {
    try {
        throw new IllegalStateException("Processing failed");
    } finally {
        return 0; // Masks the original exception: an anti-pattern to avoid.
    }
}
~~~

Returning inside `finally` prevents callers from seeing the real failure. Likewise, if **finally** throws a new exception, it can suppress the exception propagating out. This is why try-with-resources should be preferred wherever possible, and cleanup errors handled explicitly.

## 5. Ownership Determines Who May Close

Practical rule: **the component that creates or borrows a resource for its own use is usually responsible for ending that usage, unless the contract explicitly transfers ownership**.

However, "whoever calls the creation method" is not an absolute rule: a factory might return a shared object, a library might manage resources on the caller's behalf, or an API might transfer ownership outright to the recipient. Always read the actual contract.

### 5.1. Ownership, borrowing, and transfer

| Relationship | Example | Responsibility |
| --- | --- | --- |
| **Scoped ownership** | Function opens a file to read | Function closes the reader/stream before returning |
| **Contractual borrowing** | Obtaining a Connection from a DataSource pool | Close the Connection to return it to the pool; never close the pool itself |
| **Application-level sharing** | ExecutorService shared across requests | Application lifecycle manager is responsible for shutdown |
| **Caller-owned** | Function receives an InputStream parameter and only reads | Do not close it unless the API transfers ownership |
| **Ownership transfer** | Function creates and returns a new InputStream | API documentation must state the recipient must close it |

Example of **not** closing a caller-owned stream unless permitted by contract:

~~~java
public long countBytes(InputStream borrowedInput) throws IOException {
    long count = 0;
    byte[] buffer = new byte[8192];
    int read;
    while ((read = borrowedInput.read(buffer)) != -1) {
        count += read;
    }
    return count; // Do not close borrowedInput here.
}
~~~

Here, the method reads from a passed-in stream and assumes **the caller retains ownership**. If the method closes the stream unilaterally, the caller can no longer reuse it. Conversely, if a method **opens** the stream itself, close the resource within that scope or document clearly that ownership transfers to the recipient.

### 5.2. A resource lifecycle may outlive a single call

A **Connection** borrowed from a pool typically belongs to one operation and is returned promptly afterward. Meanwhile, a shared **DataSource** or **ExecutorService** can live for the entire application lifecycle.

Closing a shared resource at the end of every request breaks other requests. Conversely, never stopping shared resources on application shutdown leaves threads and connections dangling unexpectedly. Finding the right **ownership boundary** is essential for proper cleanup.

## 6. Transaction-Bound Resources: JDBC

JDBC resources typically include **Connection**, **PreparedStatement**, and **ResultSet**. Each has its own lifecycle. With a connection pool, **Connection.close()** generally returns the connection to the pool per pool contract rather than closing the physical socket immediately; you must still call close when done borrowing.

### 6.1. Reading data across three resource layers

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class UserRepository {
    private final DataSource dataSource;

    public UserRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public String findDisplayName(long userId) throws SQLException {
        String sql = "SELECT display_name FROM users WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, userId);

            try (ResultSet resultSet = statement.executeQuery()) {
                return resultSet.next()
                        ? resultSet.getString("display_name")
                        : null;
            }
        }
    }
}
~~~

Whether data is found and **returned** early, no rows match, or **executeQuery()** throws, all opened resources are closed by scope. Closing **ResultSet**, **PreparedStatement**, and **Connection** should never rely on callers remembering to clean up internal objects.

### 6.2. Closing a connection does not replace commit/rollback decisions

If you disable **auto-commit** to run multiple statements in one transaction, you must explicitly decide to **commit** on success or **rollback** on failure. Never rely solely on **Connection.close()** to resolve transaction state: behavior when closing a connection with an open transaction depends on the DBMS and configuration.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class BatchFlagUpdater {
    private final DataSource dataSource;

    public BatchFlagUpdater(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void markBoth(long firstId, long secondId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                String sql = "UPDATE tasks SET processed = TRUE WHERE id = ?";
                try (PreparedStatement statement =
                             connection.prepareStatement(sql)) {
                    statement.setLong(1, firstId);
                    if (statement.executeUpdate() != 1) {
                        throw new IllegalStateException("First row missing");
                    }

                    statement.setLong(1, secondId);
                    if (statement.executeUpdate() != 1) {
                        throw new IllegalStateException("Second row missing");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

This example assumes **firstId** and **secondId** are distinct, both rows exist in the same transactional database, and the caller manages connections per the DataSource contract. If updating the second row fails, the program **attempts rollback**, records any rollback error, and then try-with-resources **closes/returns the connection**. This snippet does not solve every case, such as losing connection during `commit()` leaving the outcome undetermined; those cases need business-level reconciliation.

Resource cleanup and maintaining **data consistency** are two related yet distinct responsibilities. Closing a connection does not automatically guarantee correct transaction logic.

## 7. Temporary Files, Lazy Streams, and Less Visible Resources

### 7.1. Temporary files do not vanish just because a method finishes

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class TemporaryReport {
    public String renderReport() throws IOException {
        Path tempFile = Files.createTempFile("report-", ".txt");
        try {
            Files.writeString(tempFile, "Temporary report");
            return Files.readString(tempFile);
        } finally {
            Files.deleteIfExists(tempFile);
        }
    }
}
~~~

In this example, the file is **attempted to be deleted** despite returns or IOExceptions. If deletion also fails, the deletion error can mask an earlier processing error because the code uses `finally` directly. For critical data, define a policy to record both errors (e.g., attaching cleanup errors as suppressed), provide retry cleanup, and ensure stale files do not linger indefinitely.

When a file must remain for user download or another task, never delete it inside the creating scope. Transfer ownership or manage it under a defined retention period.

### 7.2. Some Streams hold underlying resources

Not every Java **Stream** needs closing. Streams backed by in-memory collections generally hold no external resources, whereas a Stream opened by **Files.lines()** can hold a file channel.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public long countWarnings(Path logFile) throws IOException {
    try (Stream<String> lines =
                 Files.lines(logFile, StandardCharsets.UTF_8)) {
        return lines.filter(line -> line.contains("WARN")).count();
    }
}
~~~

Terminal operations like **count()** execute Stream processing, yet do not replace **close()** on Streams backed by external resources. Wrap Streams in try-with-resources whenever the API contract requires closing.

### 7.3. ThreadLocal context in thread pools

Thread pools reuse threads across requests. If one request sets a **ThreadLocal** and forgets to clear it, stale data can persist when the same thread handles another request.

~~~java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

public void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        processRequest();
    } finally {
        REQUEST_ID.remove();
    }
}
~~~

This illustrates the lifecycle of **thread-bound context**, not closing a file descriptor. If code temporarily overrides a context owned by another layer, restore the previous value per contract instead of unconditionally removing it. Also remember **ThreadLocal does not automatically propagate cleanly across all asynchronous mechanisms**.

## 8. Asynchronous Work: Close Resources When Work Truly Finishes

Consider opening an InputStream on the request thread, submitting work using it to another thread, and exiting try-with-resources. By the time the worker thread begins reading, the stream may **already be closed**.

**Principle:** a resource must remain alive until **the last task using it has completed**. An async task's execution boundary can differ from the calling method's boundary.

### 8.1. Keep opening and closing inside the task

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public CompletableFuture<byte[]> loadSmallFile(
        Path path, Executor executor) {
    return CompletableFuture.supplyAsync(() -> {
        try (var input = Files.newInputStream(path)) {
            return input.readAllBytes();
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }, executor);
}
~~~

This snippet targets **small files** that fit in memory; large files need streaming designs. By opening the stream **inside the task**, ownership and closing stay on the same execution path. If the task is never submitted or is canceled before starting, no stream is opened and abandoned.

Calling **CompletableFuture.cancel()** does not by default guarantee running tasks are interrupted and resources closed immediately. Cancellation, timeouts, and executor shutdown must be designed for the actual workload.

### 8.2. Shutting down an owned executor

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public void runOwnedExecutor() throws InterruptedException {
    ExecutorService executor = Executors.newFixedThreadPool(2);
    try {
        submitTasks(executor);
    } finally {
        executor.shutdown();
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    }
}
~~~

This example assumes the method **owns the executor**, tasks have appropriate stop policies, and the caller accepts interruption exceptions. **shutdown()** stops accepting new work without guaranteeing running tasks have finished; **awaitTermination()** waits up to a limit; **shutdownNow()** only requests cancellation and cannot force non-cooperative tasks to terminate.

In production code, if **awaitTermination()** is interrupted, follow an appropriate cancellation policy and usually restore the interrupt flag when catching **InterruptedException**. For an application-wide shared executor, a per-request method **must never call shutdown**.

## 9. How to Test Cleanup on Failure Paths

Business tests checking only return values can miss resource leaks. Actively verify resources are closed during normal execution and on errors.

### 9.1. Fake resource tracking close calls

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;

final class TrackingResource implements AutoCloseable {
    boolean closed;

    String read() {
        throw new IllegalStateException("Read failed");
    }

    @Override
    public void close() {
        closed = true;
    }
}

class ResourceCleanupTest {
    @Test
    void closesResourceEvenWhenReadingFails() {
        TrackingResource resource = new TrackingResource();

        assertThrows(IllegalStateException.class, () -> {
            try (TrackingResource owned = resource) {
                owned.read();
            }
        });

        assertTrue(resource.closed);
    }
}
~~~

This example verifies that a read failure **does not skip close()**. You can extend the test double to count close calls, throw exceptions inside `close`, and verify **suppressed exceptions**.

However, tests with fakes only prove control flow within test scope. Real connection leaks, thread shutdown failures, or lock releases in concurrent systems still require integration tests, load tests, and runtime observability.

### 9.2. Path and cleanup responsibility matrix

| Failure point | What to verify |
| --- | --- |
| Opening the first resource fails | `close` is not called on an unallocated resource |
| Opening the second resource fails | The first already-opened resource is closed |
| Processing throws an exception | Owned resources are closed; original exception is preserved |
| Closing the resource throws an exception | Error is propagated or recorded per contract |
| Early return during processing | Return path still executes cleanup |
| Acquiring lock or permit is interrupted | Never unlock/release if not acquired |
| SQL transaction fails | Rollback is attempted and statement/connection closed |
| Asynchronous task has not finished | Resource is not closed before task finishes using it |
| Timeout or cancellation occurs | Stop policy and resource reclamation are enforced |

### 9.3. Operational signals to monitor

- Active connection count, connection pool wait times, and pool-wait timeouts.
- File descriptors, sockets, and temp files climbing steadily over time.
- Active threads remaining after canceling or finishing a batch of work.
- Semaphore permits or locks held abnormally long.
- **close**, **rollback**, **shutdown**, and **suppressed exception** errors in logs and traces.

A single measurement is not enough to diagnose a leak. Watch trends across load cycles, correlate with active task counts, and review resource ownership on the relevant execution paths.

## 10. Misconceptions That Lead to Bugs

**"GC will close resources for me."** GC provides no guarantee on when external resources close. Close or return resources per contract as soon as you finish using them.

**"Just call close on the last line of the method."** Early returns and exceptions skip that line. Use try-with-resources or `finally` appropriately.

**"Close as early as possible."** Closing before an async task finishes using a resource breaks the task. Close timing must follow the last use and ownership.

**"I didn't create the DataSource, so I don't need to close the Connection."** When borrowing a connection from a pool, you usually must close the **Connection** to return the borrowed lease, even without owning the whole pool.

**"`finally` always runs in every situation."** Power loss, sudden process termination, or abnormal JVM exit prevents Java cleanup blocks. Durable resources need reclamation or recovery mechanisms.

**"`close()` cannot fail."** Closing or flushing can throw errors; decide how to report them and preserve the original failure.

**"Rollback is enough, no need to close."** Rollback handles transactional changes; close handles resource leases. Both require attention.

## 11. Resource Lifecycle Review Checklist

1. **List resources:** Files, streams, connections, statements, locks, permits, executors, temp files, and scoped contexts.
2. **Identify the owner:** Who creates/borrows, who uses, and who is responsible for closing or returning?
3. **Determine lifetime scope:** How long must the resource live, especially with async work?
4. **Enumerate all exit points:** Success, early return, initialization exception, processing error, interrupt/cancel, and cleanup failure.
5. **Choose release mechanism:** Try-with-resources for AutoCloseable; `finally` for locks/permits; explicit lifecycle hooks for executors and long-lived resources.
6. **Preserve error details:** Never mask the original exception; record close/rollback errors and suppressed exceptions.
7. **Check business impact:** Closing connections does not replace commit/rollback; deleting temp files must not break consumers still reading them.
8. **Verify:** Add failure-path tests, integration tests, and runtime resource metrics.

The goal is to make cleanup responsibility **structurally explicit in the code**, so future control-flow edits cannot silently introduce new leaks.

## 12. Practice Scenario

A report-generation service performs these steps:

~~~text
1. Borrow Connection from pool
2. Create temporary PDF file
3. Query data and write file contents
4. Submit file-upload task to shared executor
5. Close Connection and delete temporary file
6. Return HTTP 202
~~~

Occasionally, the upload task reports **file not found**. Over the following weeks, the system also starts reporting exhausted DB connections whenever queries fail.

Answer these questions:

1. Why does the upload task sometimes fail to find the file even though report creation succeeded?
2. Which step should own the temporary file lifecycle to fit asynchronous processing?
3. Where should try-with-resources be placed so the Connection returns to the pool even on query-error paths?
4. If closing the file fails while writing the file also failed, how should error information be preserved?
5. What is the difference between stopping a component-owned executor versus an application-wide shared executor?

**Reference notes:** The temp file was deleted before the upload task finished. Transfer file ownership to the upload task, delete only after upload finishes or is confirmed failed, and add cleanup for orphaned files. The DB connection needs try-with-resources around the query scope so it closes even when reading/writing throws. The primary processing error should be preserved alongside close errors, such as via suppressed exceptions. A shared executor should only be stopped by its owning lifecycle manager.

## 13. Key Takeaways

- **Every resource needs a clear owner and lifecycle boundary**: open or borrow, use, close or return.
- **Every path** includes success, early return, exceptions, partial initialization failure, cancellation, and cleanup errors.
- Prefer **try-with-resources** for AutoCloseable; use **finally** for locks, permits, and resources with custom release APIs.
- **Closing at the right time** matters as much as closing at all: avoid leaks, premature closes, and closing resources owned by other components.
- **Rollback, close, shutdown, and temp-file deletion** address distinct responsibilities; design them per contract and test failure paths.
