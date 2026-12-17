# finally and Handling Reclamation Errors Without Masking the Original Error

A Java application frequently opens files, streams, sockets, connections, locks, buffers, or resources managed by external libraries. These resources must be reclaimed on time, whether processing succeeds, throws an exception, or is cancelled partway through. If cleanup does not run, the application may hold file descriptors, connections, or locks for too long, exhausting resources and blocking other requests.

Difficulty arises when the reclamation operation itself fails. For example, data reading throws an IOException, and then close() throws another IOException. If code uses finally and lets the resource-closing error escape directly, the cleanup error can replace the original read error. When that happens, the most important information about why the work failed is lost.

This lesson belongs to the RUNTIME_RESOURCE_MANAGEMENT module, focusing on the allocation and reclamation lifecycle of CPU, heap/off-heap memory, threads, files, sockets, connection pools, and buffers. The goal is to properly understand the role of finally, how to use try-with-resources, the suppressed exception mechanism, and how to preserve the original error while still recording reclamation failures.

## 1. Why Must Resources Be Reclaimed on Every Execution Path?

The Garbage Collector automatically reclaims objects on the heap when they are no longer referenced, but it does not guarantee external resources are released in a timely manner. An object representing a file or socket can remain on the heap after the application has stopped using that resource. Waiting for GC to run in order to close files, sockets, or connections is unsafe.

Several resources requiring explicit reclamation:

| Resource | Common reclamation action | Risk if missed |
|---|---|---|
| File/input/output stream | close() | File descriptor exhaustion, unflushed data |
| Socket and network stream | Close socket/stream | Held connections, buffers, and OS resources |
| Database connection | Return connection to pool via close() | Pool exhaustion, other requests wait or time out |
| Lock | unlock() | Other threads blocked indefinitely |
| Semaphore permit | release() | Capacity artificially held, subsequent work cannot acquire permits |
| Pooled buffer | Return buffer to pool or release | Increased retained memory, pool exhaustion |
| Transaction | Commit or rollback based on outcome | Held locks/database resources or inconsistent state |

Resource reclamation must happen even when the processing body throws an exception. If close() is only called at the end of the success path, every error path risks leaking. Java provides finally and try-with-resources to ensure cleanup runs when control flow leaves the try region.

## 2. How finally Works

A finally block executes when control flow exits a try or catch block, whether normally or due to an exception. It is suitable for cleanup actions that must run after processing.

Example:

~~~java
Lock lock = new ReentrantLock();
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
~~~

If updateSharedState() throws an exception, unlock() is still called. This guarantees the lock is released after being successfully acquired.

However, finally does not automatically preserve exceptions. If cleanup inside finally throws a new exception, the new exception can replace the exception propagating out of try or catch.

~~~java
try {
    throw new IOException("Data read error");
} finally {
    throw new IOException("Resource close error");
}
~~~

The caller only receives the error Resource close error. The error Data read error occurred, yet is no longer the exception thrown. This is exception masking, which hides the root cause.

A return statement inside finally can also replace the return value or discard an exception:

~~~java
static int readValue() {
    try {
        throw new IllegalStateException("Unable to read value");
    } finally {
        return 0; // Masks the exception being propagated out.
    }
}
~~~

Therefore, do not place return, break, continue, or uncontrolled exception-throwing operations inside finally. This block should focus on cleanup with well-defined behavior.

## 3. finally Is Suitable for Cleanup That Does Not Throw Exceptions

finally remains useful when the cleanup operation is simple, does not throw checked exceptions, or cannot fail under valid usage conditions.

Example releasing a permit after successful acquisition:

~~~java
Semaphore permits = new Semaphore(5);
if (!permits.tryAcquire()) {
    throw new RejectedExecutionException("Capacity exhausted");
}
try {
    processMessage();
} finally {
    permits.release();
}
~~~

Importantly, only enter try/finally after acquiring the permit successfully. If tryAcquire() returns false, release() must not be called because the application would increase the permit count beyond initial capacity.

Another example is restoring thread state:

~~~java
boolean interruptedBefore = Thread.currentThread().isInterrupted();
try {
    performOperation();
} finally {
    if (interruptedBefore) {
        Thread.currentThread().interrupt();
    }
}
~~~

This snippet illustrates preserving a previously set interrupt flag without reading-and-clearing it. Normally, do not arbitrarily clear or reset the interrupt flag; it may be a work cancellation signal from a calling layer. If an API throws InterruptedException, handle it according to the caller's contract and restore the flag when necessary.

For cleanup operations that can throw exceptions such as closing files, sockets, or connections, prefer try-with-resources when the resource implements AutoCloseable.

## 4. try-with-resources and AutoCloseable

Since Java 7, try-with-resources allows declaring resources directly in the header of a try statement. Resources must implement AutoCloseable; the Closeable interface also inherits AutoCloseable.

~~~java
try (InputStream input = Files.newInputStream(path)) {
    consume(input);
}
~~~

Upon exiting the try block, Java automatically calls close() for successfully initialized resources. Closing still happens whether the processing body completes normally, throws an exception, or executes return.

For a single resource, this construct is equivalent in purpose to placing cleanup in finally, but adds well-defined exception handling rules: if the try body already threw an exception, errors from close() are attached to the primary exception as suppressed exceptions.

A resource class can implement AutoCloseable itself:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class ReportFile implements AutoCloseable {
    private final BufferedWriter writer;

    ReportFile(Path path) throws IOException {
        this.writer = Files.newBufferedWriter(path);
    }

    void writeLine(String line) throws IOException {
        writer.write(line);
        writer.newLine();
    }

    @Override
    public void close() throws IOException {
        writer.close();
    }
}
~~~

Then use it:

~~~java
import java.nio.file.Paths;

try (ReportFile report = new ReportFile(Paths.get("daily-report.txt"))) {
    report.writeLine("Report complete");
}
~~~

This example delegates closing responsibility for the writer to ReportFile. In real applications, ensure the resource object has a clear single owner and is not closed concurrently from multiple places. If the contract requires supporting repeated closes, design appropriate close state and synchronization; do not add a naive state flag and assume the close succeeded when it just threw an exception.

### 4.1. Rules for Closing Multiple Resources

When declaring multiple resources in the same try-with-resources, Java closes them in reverse order of declaration. This is useful when a later resource depends on an earlier one.

~~~java
try (
    InputStream input = Files.newInputStream(source);
    OutputStream output = Files.newOutputStream(target)
) {
    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
}
~~~

output is closed first, then input. With multiple stream layers or wrappers, declare them in an order such that reverse closing matches dependency relationships.

If initializing a later resource fails, previously initialized resources that succeeded are still closed. This avoids leaks when opening multiple resources fails partway through.

### 4.2. Pre-existing Resources

Since Java 9, a resource variable declared outside can be used if it is final or effectively final:

~~~java
InputStream input = Files.newInputStream(path);
try (input) {
    consume(input);
}
~~~

In Java 7 and Java 8, declaring the resource directly in the try header is the standard compatible approach. Check the target Java version before using Java 9 syntax.

## 5. What Is a Suppressed Exception?

A suppressed exception is a secondary exception stored on another exception via Throwable.addSuppressed(). This mechanism solves the case where a primary error already occurred and the cleanup operation also fails.

Example:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    throw new IOException("Error parsing content");
}
~~~

Suppose the processing body throws IOException and input.close() also throws IOException. Then:

- The exception from the processing body is the primary exception thrown out.
- The exception from close() is attached to the primary exception via addSuppressed().
- The caller can read the list of secondary exceptions via getSuppressed().

Inspection example:

~~~java
try {
    readAndProcess();
} catch (IOException primary) {
    System.err.println("Primary error: " + primary.getMessage());
    for (Throwable secondary : primary.getSuppressed()) {
        System.err.println("Reclamation error: " + secondary.getMessage());
    }
    throw primary;
}
~~~

getCause() and getSuppressed() serve two different purposes:

| Mechanism | Meaning |
|---|---|
| getCause() | The underlying cause used to construct or wrap the current exception |
| getSuppressed() | Secondary exceptions occurring during processing/reclamation when another exception must be preserved as the primary error |

Do not replace the primary error with a cleanup error merely because cleanup happened later. The primary error usually explains why the work failed; suppressed errors explain why reclamation also did not complete as expected.

### 5.1. Multiple Errors During Closing

With multiple resources, Java closes in reverse declaration order. If the processing body already failed, errors raised while closing each resource are added to the primary error's suppressed list. If the processing body succeeded but closing the first resource fails, that close error is thrown; subsequent close errors are attached as suppressed to the first close error.

This ordering preserves all cleanup errors without losing the exception representing the initial cause. During diagnosis, read both the main stack trace and the Suppressed: sections printed by the logger or runtime.

### 5.2. Do Not Confuse Suppressed with Ignoring Errors

A suppressed exception does not mean the cleanup error is unimportant. It is still recorded and can be logged or inspected. The difference is that it does not replace the primary exception.

If the processing body succeeds but close() fails, the exception from close() is still thrown to the caller. There is no primary exception to prioritize in that case.

## 6. Manual finally When try-with-resources Cannot Be Used

Some legacy APIs do not implement AutoCloseable, or a cleanup procedure involves multiple specialized operations. In such cases, finally may be required. If cleanup can throw exceptions, save the primary error and attach cleanup errors to it.

Example with a JDBC Connection, assuming the processing body can only throw SQLException, RuntimeException, or Error:

~~~java
static void executeUpdate(Connection connection) throws SQLException {
    Throwable primaryFailure = null;
    try {
        runUpdate(connection);
    } catch (SQLException | RuntimeException | Error failure) {
        primaryFailure = failure;
        throw failure;
    } finally {
        try {
            connection.close();
        } catch (SQLException closeFailure) {
            if (primaryFailure != null) {
                primaryFailure.addSuppressed(closeFailure);
            } else {
                throw closeFailure;
            }
        }
    }
}
~~~

Here, if runUpdate() fails, that error is still thrown and the close() error is attached as suppressed. If runUpdate() succeeds but close() fails, the connection-closing error is thrown since it is the only error.

This pattern illustrates a specialized scenario. When the resource API implements AutoCloseable, try-with-resources is shorter and less error-prone. If the processing body can throw other checked exception types, the declaration and handling must be expanded accordingly; do not copy the pattern blindly without verifying the method signature.

### 6.1. If Cleanup Consists of Multiple Steps

Suppose it is necessary to close a stream, delete a temporary file, and return a permit. Each operation can have different failure behavior. Decide:

- Which operations must run even if a previous operation failed?
- Which error is considered primary if the work body succeeded?
- Where are subsequent cleanup errors recorded?
- Can cleanup be safely retried?

If multiple resources are all AutoCloseable, declare them in the same try-with-resources so the runtime manages ordering and suppressed exceptions. For non-resource operations, place them in separate finally blocks and ensure one cleanup failure does not accidentally prevent other required cleanups from running.

Avoid writing a long finally block with multiple consecutive exception-throwing statements without error recording. If the first statement fails, subsequent statements may not run.

## 7. Designing Safe close() Implementations

A resource-owning class should have clear closing rules:

1. **Identify the owner:** one component is responsible for closing the resource. Borrowing components only use it per contract and do not close someone else's resource unilaterally.
2. **Close exactly once or support safe repeated closing:** many APIs require idempotent close to avoid errors when cleanup is invoked from multiple branches. If unsupported, clarify the contract and prevent duplicate closes.
3. **Release child resources:** if the class owns multiple resources, close all required resources even if one close operation fails; preserve secondary errors.
4. **Do not swallow exceptions:** if reclamation fails, notify the caller or record the error according to the contract. Do not catch and silently ignore exceptions.
5. **Do not perform unnecessary long work:** close() should complete in predictable time. If network flushing or waiting on external services is required, apply a timeout.
6. **Do not assume finalize replaces close:** finalization has no execution timing guarantee and is unsuitable as a resource lifecycle management mechanism.

AutoCloseable.close() can declare throwing Exception; Closeable.close() is typically restricted to IOException. The signature should reflect actual cleanup error types so callers can handle them appropriately.

### 7.1. Closing Multiple Resources Inside a Class

If a class already owns resources in fields, the close() method can use try-with-resources to close them and leverage suppressed exceptions:

~~~java
final class DualStream implements AutoCloseable {
    private final InputStream first;
    private final InputStream second;

    DualStream(InputStream first, InputStream second) {
        this.first = first;
        this.second = second;
    }

    @Override
    public void close() throws IOException {
        try (InputStream firstResource = first;
             InputStream secondResource = second) {
            // Resources are closed when exiting this block.
        }
    }
}
~~~

The example assumes the constructor takes ownership of both streams. If a constructor opens the first stream itself and then opens the second stream and the second open fails, the constructor must close the first stream before throwing the error; if that close also fails, attach the close error to the initialization error via addSuppressed(). Never let two owners share responsibility for closing a single resource.

## 8. JDBC: Closing Connections Without Losing SQL Errors

JDBC is a common example because Connection, Statement, and ResultSet can all be closed. In modern JDBC implementations, they implement AutoCloseable, so try-with-resources can be used:

Assuming dataSource, orderId, and mapOrder are provided in the enclosing class:

~~~java
String sql = "SELECT id, status FROM orders WHERE id = ?";
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, orderId);
    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return mapOrder(resultSet);
        }
    }
}
~~~

Resources are closed in reverse order: ResultSet, PreparedStatement, then Connection. When using a connection pool, calling close() on a connection typically returns the connection to the pool; it does not necessarily close the physical socket immediately.

Do not hold a connection while processing data unrelated to the database. Acquiring the connection right before the query and returning it immediately upon completion reduces how long pool slots are occupied.

If a transaction is needed:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        performFirstChange(connection);
        performSecondChange(connection);
        connection.commit();
    } catch (SQLException | RuntimeException | Error failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

The example above illustrates keeping the operation error as the primary error if rollback also fails. When the outer block exits, try-with-resources continues closing the connection; if close also fails while an exception is propagating, the close error is suppressed. In real systems, also handle transaction timeout policies, indeterminate connection states, and retries based on business idempotency.

## 9. When to Catch and Log Cleanup Errors?

Not all cleanup errors have the same severity. Some errors closing temporary files can be recorded and handled later; errors returning connections or releasing locks can exhaust pools or cause stalls. Handling decisions must be based on the resource's contract.

Practical principles:

- If cleanup fails and there is no primary error, let the cleanup error be reported to the caller or translated into a business error with full cause preserved.
- If a primary error already exists, keep that exception as the thrown error; store the cleanup error via suppressed exception.
- Log the primary exception along with its stack trace to preserve context. When needed, log suppressed exceptions as well; avoid logging the same error across multiple layers causing duplication.
- Do not log and swallow an error if the caller needs to know reclamation failed in order to decide on retries, marking a resource broken, or opening a circuit breaker.
- If cleanup is best-effort and does not affect correctness, record it per a clear policy with metrics and alerts if frequency rises.

When wrapping an exception, preserve the cause:

~~~java
try {
    processFile();
} catch (IOException failure) {
    throw new ReportProcessingException(
            "Unable to generate report", failure);
}
~~~

If failure has suppressed exceptions, they remain on the wrapped cause object. Logging tools can display the cause chain and suppressed list; verify logger configuration does not truncate this section.

## 10. Common Implementation Mistakes

| Practice | Issue | Remedy |
|---|---|---|
| Calling close() only at the end of the success branch | Mid-execution exceptions skip cleanup | Use try-with-resources or finally |
| Throwing a new exception in finally | Can mask errors in the processing body | Use try-with-resources or attach cleanup errors with addSuppressed() |
| return inside finally | Replaces the result or discards earlier exceptions | Avoid return/break/continue inside finally |
| Catching exceptions from close() and ignoring them | Loss of signal that a resource was not reclaimed | Propagate, suppress, or handle best-effort with observability |
| Closing the same resource in both try and finally | Double close, potentially causing errors or unpredictable behavior | Designate one owner and one cleanup path |
| Opening multiple resources but manually closing one short | Leak when an earlier close operation fails | Declare multiple resources in try-with-resources |
| Holding a connection during unrelated processing | Pool is occupied longer and other requests must wait | Narrow the try scope containing the connection |
| Relying on GC/finalize to close sockets/files | Non-deterministic reclamation timing | Close explicitly using lifecycle APIs |
| Logging suppressed but dropping the primary exception | Loses the direct cause of the failed work | Preserve and rethrow the primary error |

## 11. Verifying and Observing Reclamation Lifecycle

To confirm cleanup works properly, test both success paths and error paths:

1. The resource is closed when the processing body completes normally.
2. The resource is closed when the processing body throws a checked exception.
3. The resource is closed when the processing body throws a runtime exception or error.
4. When both the processing body and close fail, the body exception remains the primary error and the close failure appears in getSuppressed().
5. When the processing body succeeds but close fails, the close error is reported to the caller.
6. With multiple resources, all initialized resources are closed in reverse declaration order.
7. No code path closes the same resource twice outside the designed contract.

In runtime environments, monitor active/idle/pending connections, file descriptors, sockets, borrowed buffers, close failure counts, and reclamation latency if available. A metric that climbs steadily after load drops can indicate unreturned resources.

When investigating, separate business processing errors from cleanup errors. For instance, a request failing due to a database query while the connection also fails to return to the pool are two separate issues; suppressed exceptions help show both in the same stack trace.

## 12. Cleanup Construct Selection Checklist

| Scenario | Recommended Construct |
|---|---|
| Files, streams, sockets, JDBC resources implementing AutoCloseable | try-with-resources |
| Multiple resources needing ordered closing | Multiple declarations in one try-with-resources |
| Releasing a lock after acquiring it | try/finally |
| Returning a semaphore permit after successful acquisition | try/finally |
| Restoring context or thread state | try/finally, preserving prior state |
| Legacy API not implementing AutoCloseable | try/finally with primary-error preservation rule |
| Cleanup can fail while work can also fail | Prefer try-with-resources; if manual, use suppressed exceptions |
| Best-effort cleanup per business requirements | Catch and record error per clear policy, with metrics |

Before writing cleanup code, answer three questions: who owns the resource, when must the resource be returned, and if cleanup fails, which exception must be preserved as the primary error? These three questions help select the right construct and avoid masking incident causes.

## 13. Completion Criteria

A reliable resource reclamation implementation must satisfy:

- Every resource has a clear owner and lifecycle boundary.
- Resources implementing AutoCloseable are managed via try-with-resources when appropriate.
- finally always runs necessary cleanup and contains no return or arbitrary exceptions that could mask earlier errors.
- If both the processing body and cleanup fail, the body error is preserved as the primary exception; cleanup errors are stored in the suppressed list.
- If only cleanup fails, the cleanup error is still reported to the caller.
- Multiple resources are closed in an order matching dependency relationships.
- No duplicate closing, no swallowed errors, and no reliance on GC to reclaim OS resources.
- Tests cover success, exception, and resource-closing error paths; metrics detect trends of unreturned resources.

finally guarantees the opportunity to run cleanup, while try-with-resources adds ordered resource closing and exception preservation rules. By understanding suppressed exceptions and resource ownership, Java applications can reclaim files, sockets, connections, and buffers predictably while preserving complete diagnostic information when both work and cleanup fail.
