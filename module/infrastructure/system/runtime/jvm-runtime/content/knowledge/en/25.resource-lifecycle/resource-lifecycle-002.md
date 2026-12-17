# AutoCloseable, try-with-resources, and Exception Handling on Close

The JVM manages object lifecycles on the heap using the garbage collector, but many critical application resources live off-heap or are tied to the operating system: file descriptors, sockets, database connections, transactions, locks, native handles, and streams. When a Java object is no longer reachable, GC can reclaim its heap memory; that does not guarantee external resources are released in a timely manner.

Java provides the `AutoCloseable` interface and the `try-with-resources` construct to deterministically close resources when a block of work finishes. This mechanism also handles the case where both the `try` body and the `close()` operation throw exceptions. The exception that broke the primary work is preserved as the primary exception; errors raised during closing are attached to the suppressed exceptions list so the original cause is not masked.

Understanding the resource-closing contract, closing order, and exception rules helps prevent file/socket/connection leaks, avoid losing the root error, and keep control flow maintainable. This lesson walks from `AutoCloseable` and `Closeable` to how try-with-resources works, suppressed exception handling, file/JDBC examples, testing, and diagnosing failures in a JVM environment.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why GC does not replace closing resources outside the heap.
2. Describe the `AutoCloseable` contract and its relationship to `Closeable`.
3. Use try-with-resources for one or multiple resources.
4. Explain the initialization and closing order of resources.
5. Distinguish the primary exception from suppressed exceptions.
6. Read suppressed exceptions using `Throwable.getSuppressed()`.
7. Handle errors in `close()` without masking errors from the `try` body.
8. Design an `AutoCloseable` implementation with clear state and ownership.
9. Apply try-with-resources to files, streams, JDBC, and native resources.
10. Test closing order, cleanup on initialization failure, and multiple simultaneous exceptions.

## 1. Why Is Explicit Resource Lifecycle Management Needed?

### 1.1. Java Objects and Off-Heap Resources

A Java object may represent a resource managed by the operating system or an external service. For example:

- `FileInputStream` holds a file descriptor or file handle.
- `Socket` holds a socket and network resources.
- `Connection` represents a database connection or a lease to a connection pool.
- `ResultSet` and `Statement` hold a cursor or driver execution state.
- `FileChannel` holds a channel and may be associated with a native handle.
- A JNI wrapper may hold a pointer, native allocation, mutex, or handle from a C/C++ library.

GC only knows about object/reference relationships and memory regions managed by the JVM. GC does not know the business-appropriate moment to commit a transaction, close a socket, return a connection to a pool, or free a native handle.

### 1.2. Why Waiting for GC Is Not Enough

Suppose a request opens a file and then finishes. If the code merely drops the reference to the stream, the object may become eligible for garbage collection, but GC does not necessarily run right away. The file handle can remain held for an indeterminate amount of time.

This can lead to:

- Exhausting file descriptors or sockets.
- Running out of connections in a database connection pool.
- Transactions holding locks longer than expected.
- Buffers/native handles being retained off-heap.
- Files being impossible to delete or replace on certain platforms.
- Resources being held across multiple requests, degrading service capacity.

A resource's lifecycle must be tied to a concrete scope of work: open when starting to use it, close when the work ends, even when an exception occurs.

### 1.3. Heap Memory and External Resources Have Different Lifecycles

| Type | Primary Management Mechanism | Release Timing |
|---|---|---|
| Java object on heap | Garbage collector | When the object is unreachable and GC collects it |
| File/socket handle | Resource closing API | When the corresponding close/dispose is called |
| JDBC connection | JDBC driver/pool | When `Connection.close()` is called |
| Native allocation | Native library/JNI contract | When the corresponding release function is called |
| Lock/transaction | Concurrency/database API | On unlock/commit/rollback or transaction completion |

A Java class can hold both heap objects and external resources. In that case, the two lifecycles must be managed separately.

### 1.4. Ownership Rules

Every resource needs an owner responsible for closing it. A clear design must answer:

- Who opens the resource?
- Who owns the right to close it?
- Where is resource ownership transferred?
- If a subsequent initialization step fails, who closes what was already opened?
- Can the resource be used after closing?
- Is closing multiple times safe?

Try-with-resources enforces cleanup according to lexical scope, but it does not automatically solve all ownership questions. APIs still need to specify clearly which party is responsible for closing.

## 2. What Is AutoCloseable?

### 2.1. Basic Contract

`AutoCloseable` is an interface in `java.lang`, introduced in Java 7. It defines a `close()` operation so that a resource can be released when no longer needed.

Abbreviated contract:

~~~java
public interface AutoCloseable {
    void close() throws Exception;
}
~~~

The `close()` method can throw `Exception`. Implementations can declare a narrower exception type, such as `IOException` or `SQLException`.

A class implementing `AutoCloseable` can be used in try-with-resources:

~~~java
try (MyResource resource = new MyResource()) {
    resource.use();
}
~~~

When the try block finishes, resource-closing logic executes according to language semantics, even if the body exits via an exception.

### 2.2. AutoCloseable Does Not Close Objects Automatically Everywhere

Simply implementing the interface does not cause a resource to close automatically everywhere. A resource is only closed when code calls `close()`, uses try-with-resources, or another lifecycle-management mechanism invokes `close()`.

~~~java
AutoCloseable resource = openResource();
// Dropping the reference does not guarantee timely resource closing.
~~~

The interface is a contract callers can rely on; it is not a finalizer or GC mechanism.

### 2.3. Closeable and AutoCloseable

`java.io.Closeable` extends `AutoCloseable` and narrows the exception on `close()` to `IOException`:

~~~java
public interface Closeable extends AutoCloseable {
    void close() throws IOException;
}
~~~

| Criterion | AutoCloseable | Closeable |
|---|---|---|
| Package | `java.lang` | `java.io` |
| Exception | `Exception` | `IOException` |
| Scope | General resources | I/O resources |
| Idempotence | Not required by the general contract | Repeated close has no additional effect |
| Try-with-resources | Yes | Yes, because `Closeable` extends `AutoCloseable` |

The `AutoCloseable.close()` contract does not mandate idempotence. Calling it multiple times may produce side effects depending on the implementation. However, implementations should generally track closed state explicitly and consider allowing safe repeated closes if appropriate for the resource type.

### 2.4. What Should a Close Contract Specify?

A good resource API should describe:

- Which operation releases the resource?
- Which exceptions can `close()` throw?
- After closing, which methods may no longer be called?
- Is calling close multiple times safe?
- Is close blocking?
- Must a specific thread owning the resource perform the close?
- Does close commit, roll back, or simply release the resource?

Especially with databases, closing a connection does not mean committing a transaction. Transaction policy must be managed separately.

## 3. try-with-resources

### 3.1. Basic Syntax

Try-with-resources is a Java 7 syntax construct that allows declaring resources in the `try` header. Each resource must be a variable whose type implements `AutoCloseable`.

~~~java
try (BufferedReader reader =
         Files.newBufferedReader(Path.of("input.txt"))) {
    String line = reader.readLine();
    System.out.println(line);
}
~~~

Upon leaving the try block, `reader.close()` is invoked automatically. Closing occurs whether:

- The body runs to completion normally.
- There is a `return`.
- There is a `break` or `continue` exiting the corresponding scope.
- An exception is thrown.
- An error occurs during body execution.

If initializing a resource fails, any resources successfully initialized earlier are still closed.

### 3.2. Initialization and Closing Order

Multiple resources are initialized from left to right and closed in the reverse order.

~~~java
try (Resource first = openFirst();
     Resource second = openSecond();
     Resource third = openThird()) {
    performWork();
}
~~~

Order:

1. Open `first`.
2. Open `second`.
3. Open `third`.
4. Run the body.
5. Close `third`.
6. Close `second`.
7. Close `first`.

Closing in reverse order generally aligns with dependencies: a resource opened later may depend on a resource opened earlier.

~~~mermaid
flowchart TD
    A["Open first"] --> B["Open second"]
    B --> C["Open third"]
    C --> D["Perform work"]
    D --> E["Close third"]
    E --> F["Close second"]
    F --> G["Close first"]
~~~

### 3.3. If Initializing a Resource Fails

Example:

~~~java
try (Resource first = openFirst();
     Resource second = openSecond();
     Resource third = openThird()) {
    performWork();
}
~~~

If `openThird()` throws an exception:

- `first` was already opened, so it must be closed.
- `second` was already opened, so it must be closed.
- `third` was not successfully initialized, so there is no instance to close.
- The exception from `openThird()` is preserved as the primary exception.
- Any exceptions thrown while closing `second` or `first` are added to the primary exception's suppressed list.

This is a key benefit of try-with-resources: cleanup of already-opened resources still happens even if initialization of a resource chain is interrupted.

### 3.4. Multiple Resources in One try

Multiple resources can be declared in the same header:

~~~java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
~~~

`output` is closed before `input` because it is declared later. Each resource is closed once by the try-with-resources logic when the scope ends.

If closing order carries business significance, declare resources in the desired opening and dependency order.

### 3.5. Using Existing Variables — Java 9 and Later

Since Java 9, try-with-resources allows using variables declared outside if they are final or effectively final:

~~~java
BufferedReader reader = Files.newBufferedReader(Path.of("input.txt"));

try (reader) {
    System.out.println(reader.readLine());
}
~~~

In the example, `reader` is not reassigned after initialization. This syntax is convenient when a resource is passed in or prepared beforehand.

In Java 7/8, resource variables must be declared in the header or managed in a way compatible with the target source version.

### 3.6. Null Resources

If a resource expression evaluates to `null`, try-with-resources skips the close operation for that resource. This is useful when a resource is optional, but `null` should not be used to hide initialization errors or invalid states.

## 4. How try-with-resources Handles Exceptions

### 4.1. Primary Exception and Close Exception

A try-with-resources block can produce exceptions from two places:

- The try body or resource initialization.
- The `close()` method when the JVM automatically closes the resource.

If the body has thrown an exception and close also throws an exception, the exception from the body is kept as the primary exception. The exception from close is attached to the primary exception as a suppressed exception.

Example:

~~~java
try (Resource resource = new Resource()) {
    throw new IOException("Error processing data");
}
~~~

Suppose `resource.close()` also throws `IOException("Error closing")`. The exception received by the caller is the data-processing error; the closing error is stored in `getSuppressed()`.

### 4.2. Why Not Let the Close Exception Mask the Primary Exception?

Suppose code is reading a file and a format error occurs in the body. Afterward, closing the stream fails due to the filesystem or device. If the close exception replaced the data-processing exception, operators could lose the original cause that made the task fail.

Try-with-resources preserves the primary exception and retains the cleanup error as additional information. This helps diagnose both business/processing errors and resource-release failures.

### 4.3. Reading Suppressed Exceptions

`Throwable` provides `getSuppressed()`:

~~~java
try (Resource resource = new Resource()) {
    throw new IOException("Primary failure");
} catch (IOException primary) {
    System.err.println("Primary: " + primary.getMessage());

    for (Throwable suppressed : primary.getSuppressed()) {
        System.err.println("Suppressed: " + suppressed.getMessage());
    }
}
~~~

Illustrative output:

~~~text
Primary: Primary failure
Suppressed: Close failure
~~~

An exception can have multiple suppressed exceptions if multiple resources throw errors while closing.

### 4.4. When the Body Does Not Throw an Exception but Close Fails

If the body completes normally but `close()` throws an exception, the close exception is thrown out of try-with-resources and becomes the exception the caller must handle.

~~~java
try (Resource resource = new Resource()) {
    resource.use();
} catch (IOException closeFailure) {
    // Handle the error raised during closing.
}
~~~

If there are multiple resources and multiple close calls fail, the first resource closed in reverse order produces the thrown exception; subsequent close errors are attached to that exception as suppressed exceptions.

### 4.5. When Resource Initialization Fails

If a resource in the header throws an exception during initialization, the initialization exception is the primary exception. Resources successfully initialized earlier are still closed. Any close errors during cleanup are suppressed onto the initialization exception.

### 4.6. Exception Flow Diagram

~~~mermaid
flowchart TD
    A["Initialize resources and run try body"] --> B{"Primary exception?"}
    B -->|No| C["Close resources"]
    C --> D{"close throws exception?"}
    D -->|No| E["Continue normally"]
    D -->|Yes| F["Throw exception from close"]
    B -->|Yes| G["Preserve primary exception"]
    G --> H["Close resources in reverse order"]
    H --> I{"close throws exception?"}
    I -->|Yes| J["Attach close error to getSuppressed()"]
    I -->|No| K["Continue cleanup"]
    J --> K
    K --> L["Rethrow primary exception"]
~~~

The diagram illustrates the general semantics. The compiler may generate different bytecode and temporary variables across versions, but observable behavior follows the language rules.

## 5. Modeling try-with-resources with finally

### 5.1. Implementation Idea

Try-with-resources is semantically equivalent to the following logic:

1. Keep a reference to the resource.
2. Track the primary exception if one occurs.
3. In cleanup, call close.
4. If a primary exception already exists, attach the close exception to the suppressed list.
5. If no primary exception exists, throw the close exception.

Simplified pseudo-code for one resource:

~~~java
Resource resource = open();
Throwable primary = null;

try {
    performWork(resource);
} catch (Throwable failure) {
    primary = failure;
    throw failure;
} finally {
    if (resource != null) {
        if (primary != null) {
            try {
                resource.close();
            } catch (Throwable closeFailure) {
                primary.addSuppressed(closeFailure);
            }
        } else {
            resource.close();
        }
    }
}
~~~

This is illustrative pseudo-code showing semantics, not a complete Java translation that compiles for every method signature. The compiler handles checked exception details, rethrow analysis, and multiple resources.

### 5.2. Manual finally Is Error-Prone

The following style can lose the primary exception:

~~~java
Resource resource = open();

try {
    performWork(resource);
} finally {
    resource.close();
}
~~~

If `performWork()` throws exception A and `close()` throws exception B, exception B can replace exception A on the exit path. The caller no longer sees the original cause as intended.

Try-with-resources implements the suppressed-exception rules automatically, making it a better fit for resources implementing `AutoCloseable`.

### 5.3. finally Is Still Useful for Non-Resource Cleanup

Not every cleanup requires `AutoCloseable`. `finally` remains appropriate for:

- Restoring temporary state.
- Releasing a lock when the API does not provide a resource wrapper.
- Resetting a context or `ThreadLocal`.
- Cleanup logic not naturally expressed as `close()`.

For locks, `try/finally` can be used:

~~~java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
~~~

If you want to use try-with-resources for locks, you need a wrapper with clear semantics and must avoid obscuring lock ownership and thread affinity.

## 6. Designing Classes That Implement AutoCloseable

### 6.1. A Minimal Resource

~~~java
import java.io.IOException;

public final class ManagedResource implements AutoCloseable {
    private boolean closed;

    public void use() throws IOException {
        if (closed) {
            throw new IOException("Resource is already closed");
        }

        System.out.println("Using resource");
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }

        closed = true;
        releaseUnderlyingResource();
    }

    private void releaseUnderlyingResource() throws IOException {
        System.out.println("Releasing underlying resource");
    }
}
~~~

The example shows an implementation that tracks closed state and disallows use after close. In a real class, `releaseUnderlyingResource()` would call the API to release the corresponding handle, file, socket, or resource.

Setting the closed state before or after releasing depends on resource semantics. If releasing can fail and may be retried, the implementation must define appropriate state transitions instead of setting a flag mechanically.

### 6.2. Closing Multiple Internal Components

A resource wrapper may own multiple child resources. When closing, it must attempt to release all components, even if one component fails to close.

~~~java
@Override
public void close() throws Exception {
    Exception failure = null;

    try {
        closeReader();
    } catch (Exception ex) {
        failure = ex;
    }

    try {
        closeWriter();
    } catch (Exception ex) {
        if (failure == null) {
            failure = ex;
        } else {
            failure.addSuppressed(ex);
        }
    }

    if (failure != null) {
        throw failure;
    }
}
~~~

This example illustrates a cleanup policy. The reader/writer order must match actual dependencies. In production code, use clear structure, preserve specific exception types, and avoid catching overly broadly when unnecessary.

If child resources are already declared in try-with-resources, you can let the language manage closing order instead of writing manual suppression logic.

### 6.3. Idempotence and Closed State

Repeated closing can occur because multiple layers think they own the resource. Fix ownership first; idempotent close is only an additional safeguard.

- With `Closeable`, the contract requires that calling close again has no further effect.
- With `AutoCloseable` in general, idempotence is not mandatory.
- If an implementation allows repeated closes, ensure it does not free a native handle twice.
- If repeated closing is an error, document it clearly in the API and use an appropriate exception.

### 6.4. Thread Safety

Not every resource allows multiple threads to call use/close concurrently. If close can run while another thread is using the resource, the class must define a policy:

- Do not support concurrent close/use.
- Synchronize closing with in-progress operations.
- Have a state machine to prevent use-after-close.
- Assign ownership to a single thread or component.

A simple boolean flag does not guarantee thread safety by itself. When needed, use synchronization or an appropriate lifecycle mechanism.

### 6.5. close Should Release Resources, Not Perform Unexpected Business Work

`close` is typically where flushing and releasing occur according to the resource contract, but it should not unexpectedly commit a transaction, write extra business data, or perform undocumented long-running operations.

For transactions, explicitly call commit or rollback based on the work outcome, then close the connection in try-with-resources.

## 7. Practical Examples with Files and Streams

### 7.1. Reading a File

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReadFile {
    public static void main(String[] args) throws IOException {
        Path path = Path.of("input.txt");

        try (BufferedReader reader = Files.newBufferedReader(path)) {
            String line;
            while ((line = reader.readLine()) != null) {
                System.out.println(line);
            }
        }
    }
}
~~~

`BufferedReader` implements `Closeable`, so it works in try-with-resources. When the loop finishes or throws an exception, the reader is closed.

### 7.2. Copying Streams

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public final class CopyFile {
    public static void copy(Path source, Path target) throws IOException {
        try (InputStream input = Files.newInputStream(source);
             OutputStream output = Files.newOutputStream(target)) {
            input.transferTo(output);
        }
    }
}
~~~

`output` is closed before `input`. If copying throws an exception, both streams are still closed. If both copying and closing fail, the copy error is the primary exception and the close error is suppressed.

### 7.3. Flush and Close

Some output streams buffer data. `close()` typically performs the necessary flush before releasing the resource according to the implementation's contract. If the application needs to detect write errors, let the exception from close propagate or handle it explicitly.

Do not swallow close errors on output streams because data may not have been successfully written to the destination.

## 8. JDBC and Database Resource Examples

### 8.1. Connection, Statement, and ResultSet

JDBC defines closeable resources such as `Connection`, `Statement`, `PreparedStatement`, and `ResultSet`. These JDBC interfaces support try-with-resources.

Example:

~~~java
String sql = "SELECT id, name FROM customer WHERE active = ?";

try (Connection connection = dataSource.getConnection()) {
    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setBoolean(1, true);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                long id = resultSet.getLong("id");
                String name = resultSet.getString("name");
                System.out.println(id + ": " + name);
            }
        }
    }
}
~~~

The closing order is:

1. `ResultSet`.
2. `PreparedStatement`.
3. `Connection`.

Each resource is closed within its ownership scope. Closing statements and result sets before the connection helps avoid leaving cursors or statements open after the connection finishes.

### 8.2. Connection Pool

In applications using a connection pool, `Connection.close()` usually returns the connection to the pool instead of closing the physical socket immediately. The caller must still call close to return the lease so other requests can use it.

Forgetting to call close can exhaust the pool even when the database server is operating normally.

### 8.3. Transactions Do Not Auto-Commit on Close

Try-with-resources guarantees calling close. It does not decide whether a transaction succeeded or failed.

Explicit transaction management example:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        performDatabaseWork(connection);
        connection.commit();
    } catch (SQLException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

This is a conceptual pattern. Real code must consider connection state, exception translation, rollback policy, and the framework's transaction manager.

If using Spring or another transaction manager, do not arbitrarily mix manual transaction management with transaction boundaries owned by the framework.

### 8.4. Handling JDBC Exceptions

Exceptions from querying, rolling back, and closing can occur together. Preserve the primary business/database error and retain rollback/close errors as suppressed exceptions or causes according to the persistence layer's policy.

When logging, log both the primary stack trace and suppressed exceptions. Logging only the primary exception's message can miss important cleanup failures.

## 9. Suppressed Exceptions in More Detail

### 9.1. Throwable.getSuppressed()

Every `Throwable` can contain a list of suppressed exceptions. You can read them:

~~~java
static void logFailure(Throwable failure) {
    System.err.println("Primary failure:");
    failure.printStackTrace(System.err);

    for (Throwable suppressed : failure.getSuppressed()) {
        System.err.println("Suppressed failure:");
        suppressed.printStackTrace(System.err);
    }
}
~~~

When logging, avoid printing only `getMessage()`, as the message may lack stack traces or sufficient diagnostic context.

### 9.2. Multiple Close Exceptions

Suppose three resources are opened in order A, B, C. When closed in order C, B, A:

- If the body threw exception P, P is primary.
- If `C.close()` throws C1, C1 is suppressed onto P.
- If `B.close()` throws B1, B1 is also suppressed onto P.
- If `A.close()` throws A1, A1 is also suppressed onto P.
- Finally, P is thrown.

If the body did not throw an exception:

- If `C.close()` throws C1, C1 becomes the thrown exception.
- If `B.close()` and `A.close()` also throw errors, they are suppressed onto C1.

### 9.3. Suppression Can Be Disabled

A subclass of `Throwable` can be constructed with suppression disabled via the appropriate constructor. In that case, `addSuppressed()` does not store new exceptions and `getSuppressed()` returns an empty array.

This is a special case when designing custom exceptions. For standard exceptions, suppression is enabled.

### 9.4. Do Not Self-Suppress an Exception

`Throwable.addSuppressed()` does not allow a throwable to suppress itself; doing so throws `IllegalArgumentException`. When writing manual cleanup logic, avoid cases where the primary failure and close failure are actually the same exception object.

Compiler-generated try-with-resources follows language semantics, while manual exception-management code must still watch out for this rule.

### 9.5. Suppressed vs. Cause

| Relationship | Meaning | API |
|---|---|---|
| Cause | Current exception occurred due to another underlying cause | `getCause()` / `initCause()` |
| Suppressed | Secondary exception raised during processing/cleanup | `getSuppressed()` / `addSuppressed()` |

Do not use suppressed instead of cause to represent a root cause. The two relationships carry different meanings in the exception tree.

## 10. Combining try-with-resources with catch and finally

### 10.1. catch Following try-with-resources

You can place `catch` after a try-with-resources block:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    return reader.readLine();
} catch (IOException failure) {
    throw new UncheckedIOException("Cannot read input", failure);
}
~~~

The resource is closed before the exception reaches the outer catch. If close also fails while the body fails, the suppressed exception remains inside the caught exception.

### 10.2. finally Runs After Resources Are Closed

If the construct has both catch and finally:

~~~java
try (Resource resource = openResource()) {
    performWork(resource);
} catch (IOException failure) {
    handle(failure);
} finally {
    restoreContext();
}
~~~

The resource-closing logic of try-with-resources executes before control passes to the outer catch or finally. This is useful when `finally` needs to run after the resource has already been released.

### 10.3. Do Not Accidentally Throw a New Exception from finally

If `catch` handles an exception and `finally` throws another exception, the error from `finally` can mask the earlier result. Have a clear policy for additional cleanup in `finally`.

For resources implementing `AutoCloseable`, prefer letting try-with-resources manage closing and suppressed exceptions.

## 11. Resource Factories and Ownership Transfer

### 11.1. Factory Returning a Resource

A factory can create and return a resource:

~~~java
try (InputStream input = resourceFactory.open()) {
    consume(input);
}
~~~

The caller receives ownership and is responsible for closing per the factory's contract.

### 11.2. Wrapper Owning a Child Resource

If a wrapper receives a stream in its constructor and takes responsibility for closing it, the wrapper can implement `AutoCloseable` and close the stream when the wrapper closes.

Clearly document whether the constructor takes ownership or merely borrows the resource. If both the caller and the wrapper think they own it, double closes can occur.

### 11.3. Borrowed Resource

A method receiving a resource from the caller but only borrowing it for use should normally not close that resource itself:

~~~java
void writeReport(OutputStream output) throws IOException {
    // Uses output, but the caller still owns and closes it.
    output.write("report".getBytes(StandardCharsets.UTF_8));
}
~~~

Caller manages the lifecycle:

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    writeReport(output);
}
~~~

The API should state clearly whether the resource is borrowed or ownership is transferred. This is important when designing libraries and service boundaries.

## 12. Testing Resource Lifecycles

### 12.1. Verify close Is Called on Normal Completion

Create a fake resource that records closed state:

~~~java
final class TrackingResource implements AutoCloseable {
    boolean closed;

    @Override
    public void close() {
        closed = true;
    }
}
~~~

A test can assert that `closed` becomes true after the try block finishes.

### 12.2. Verify close When the Body Throws an Exception

Test that the resource closes when the body throws an exception. Verify that the primary exception is preserved and the resource is closed.

### 12.3. Verify Suppressed Exceptions

Use a fake resource whose `close()` throws an exception. Throw an exception in the body as well. Verify:

- The caught exception is the exception from the body.
- `getSuppressed()` contains the close error.
- Stack traces and messages of both are preserved.

### 12.4. Verify Multiple Resources and Closing Order

A fake resource can record its name into a list when closed:

~~~java
List<String> closed = new ArrayList<>();

try (TrackingResource first = new TrackingResource("first", closed);
     TrackingResource second = new TrackingResource("second", closed)) {
    // Work
}

// Expected order: second, first
~~~

The example requires an appropriate constructor on the fake resource; the goal is to verify reverse closing order.

### 12.5. Verify Mid-Initialization Failure

Create the first resource successfully and have the second resource throw an exception in its factory. Verify that the first resource is still closed and the initialization exception is preserved as primary.

### 12.6. Verify Borrowed Resources Are Not Closed

If a method only borrows a stream or connection, tests must verify that the method does not close the caller's resource. The caller closes it after the method returns.

## 13. Diagnosing Failures in Production

### 13.1. Connection Pool Exhaustion

Symptoms:

- Requests wait a long time to acquire a connection.
- Pool active connections increase and idle connections decrease.
- Timeouts when borrowing connections.
- Connection count does not drop after requests finish.

Investigation steps:

1. Identify code paths that open connections.
2. Check that every branch closes the connection.
3. Check whether exception or return paths skip cleanup.
4. Check for long-held transactions.
5. Use pool metrics and leak detection if supported by the framework.
6. Inspect thread dumps while requests are waiting for connections.

### 13.2. File Descriptor / Socket Exhaustion

Symptoms:

- Errors opening files or sockets.
- Open descriptor count grows continuously.
- Network connections remain in abnormal states.
- The process cannot create additional sockets or file handles.

Check ownership, close paths, connection lifecycles, and resource wrappers. GC is not a reliable fix for unclosed resources.

### 13.3. Close Errors Appearing After a Primary Processing Error

If logs only display the primary exception, suppressed exceptions may be overlooked. Check whether the logger/framework prints the full throwable. Ensure telemetry does not extract only the message.

### 13.4. Blocked close Operations

Some close operations can wait on I/O, flushing, or communication with a remote peer. If thread dumps show many threads stuck inside close:

- Identify the resource type and implementation.
- Check socket/database/client timeouts.
- Check whether close is running on an appropriate thread.
- Review shutdown order and backpressure.
- Do not offload close to a background thread without a clear ownership and completion policy.

### 13.5. Native Resources Not Released

JNI wrappers should implement `AutoCloseable` so callers can close handles explicitly. Do not rely on finalizers or GC timing to release native resources.

If native resources can be shared, define explicit reference counting or ownership. Double-closing or using a handle after close can cause a native crash.

## 14. Common Design Mistakes

### 14.1. Swallowing Exceptions in close

~~~java
@Override
public void close() {
    try {
        release();
    } catch (Exception ignored) {
        // Ignore error
    }
}
~~~

Swallowing errors can mislead the application into thinking the resource was released successfully. If close fails, propagate the exception or record it according to a documented policy.

### 14.2. Using finalize to Close Resources

Finalization does not guarantee execution timing, incurs overhead, and is deprecated for removal in modern JDKs. Do not use finalizers as the primary lifecycle mechanism.

`Cleaner` can be useful as a defensive measure for some native wrappers, but it does not replace explicit close. `Cleaner` runs asynchronously and does not provide deterministic cleanup timing.

### 14.3. Closing a Resource the Caller Is Still Using

A component should not close a resource borrowed from the caller if the contract does not transfer ownership. Accidental closing can cause hard-to-reproduce errors in caller code.

### 14.4. Closing a Resource Twice from Two Owners

Two layers thinking they both own a stream/connection leads to double closes or inconsistent state. Design explicit ownership transfer or borrowed-reference contracts.

### 14.5. Using try-with-resources for Objects That Should Not Close in the Current Scope

Not every object implementing `AutoCloseable` should be closed in every method using it. For example, a connection managed by a transaction manager may not belong to the method's direct closing authority. Follow the framework's ownership contract.

### 14.6. Catching Throwable and Continuing Execution

Catching `Throwable` in cleanup code can catch severe VM errors or unrecoverable failures. Try-with-resources handles cleanup at the language level; application code should catch only exception types it can handle.

## 15. AutoCloseable and try-with-resources Checklist

- [ ] Does the resource have an explicit close/dispose API?
- [ ] Does the class implement `AutoCloseable` or `Closeable` per contract?
- [ ] Does ownership belong to the caller or the callee?
- [ ] Is the resource declared right where ownership begins?
- [ ] Are all resources closed on return or exception?
- [ ] Are multiple resources declared in dependency order for proper reverse closing?
- [ ] If initializing a later resource fails, are earlier resources still closed?
- [ ] Is the primary exception preserved when close also fails?
- [ ] Are suppressed exceptions logged/observed?
- [ ] Can close be called multiple times, and does the contract state this clearly?
- [ ] Is close thread-safe or does it have thread-ownership constraints?
- [ ] Are database transaction commits/rollbacks managed explicitly?
- [ ] Are resources borrowed from callers protected from accidental closing?
- [ ] Do tests cover normal exit, body failure, close failure, and init failure?
- [ ] Can production metrics detect resource exhaustion or leaks?

## 16. Misconceptions to Avoid

1. **Assuming GC will close files/sockets right when the object is no longer used.** GC manages heap memory and does not guarantee closing timing for external resources.
2. **Assuming simply implementing `AutoCloseable` makes a resource self-closing.** Callers must use try-with-resources or call close.
3. **Assuming `AutoCloseable` and `Closeable` have the same exception contract.** `AutoCloseable` allows `Exception`; `Closeable` narrows it to `IOException`.
4. **Assuming every `AutoCloseable` must be idempotent.** The general contract does not require it; `Closeable` requires repeated closes to have no additional effect.
5. **Assuming resources are closed in declaration order.** They are closed in reverse order.
6. **Assuming that if the second resource fails to initialize, the first resource is left open.** Try-with-resources still closes resources that were initialized successfully.
7. **Assuming a close exception always replaces a body exception.** When the body already failed, the close exception is suppressed.
8. **Assuming close exceptions are always ignored.** If the body did not fail, the close error is thrown.
9. **Assuming suppressed exceptions are the same as cause.** Cause and suppressed represent two different relationships.
10. **Assuming `getMessage()` shows all cleanup errors.** You must inspect the stack trace and `getSuppressed()`.
11. **Assuming a manual `finally` is always equivalent to try-with-resources.** A manual `finally` can mask the primary exception if close throws.
12. **Assuming `Connection.close()` always closes the physical socket.** With pools, it usually returns the connection to the pool.
13. **Assuming closing a connection auto-commits a transaction.** Commit/rollback requires its own policy.
14. **Assuming a method receiving a resource must close it.** If it only borrows the resource, ownership remains with the caller.
15. **Assuming dropping a class reference is enough to release a native handle.** Native resources require explicit release.
16. **Assuming `Cleaner` or finalizers replace try-with-resources.** They do not provide deterministic scope-based cleanup.
17. **Assuming close is always fast and non-blocking.** Some resources must flush or communicate with the OS or a remote peer.
18. **Assuming multiple threads can safely close/use a resource concurrently.** Thread safety depends on the implementation and ownership contract.

## Conclusion

`AutoCloseable` provides a resource-closing contract; `Closeable` is the I/O variant with `IOException` and an idempotent close requirement. Try-with-resources invokes close automatically on scope exit, closes multiple resources in reverse order, and still cleans up already-opened resources if a subsequent initialization step fails.

When the body or resource initialization already threw an exception, that exception is preserved as primary; errors raised during close are attached to `getSuppressed()`. If the body completes normally but close fails, the close exception is propagated to the caller. These rules preserve the primary cause while retaining evidence of cleanup failures.

Establish ownership before using try-with-resources: resources opened by a method are typically closed by that method; resources borrowed from a caller remain owned by the caller. With JDBC, closing a connection returns the lease to the pool, while transactions still require explicit commit or rollback. With JNI, close must release native handles according to contract. Combine try-with-resources, exception logging, and lifecycle testing to prevent resource exhaustion and preserve full diagnostic evidence when cleanup fails.
