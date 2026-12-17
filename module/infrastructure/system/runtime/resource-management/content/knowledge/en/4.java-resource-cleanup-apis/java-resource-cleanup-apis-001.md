# Closeable, AutoCloseable, and the Resource Closing Contract

In Java, an object can hold off-heap resources such as file descriptors, sockets, database connections, native buffers, or handles allocated by operating system libraries. The Garbage Collector manages the lifecycle of Java objects, but it does not guarantee that external resources will be released in a timely manner when the application stops using them. Therefore, objects that own resources need an explicit and controllable way to be closed.

AutoCloseable and Closeable standardize that operation. They allow an application to describe release behavior via the close() method and combine with the try-with-resources syntax to close resources deterministically, even when the processing body throws an exception. To use these APIs safely, it is necessary to understand the closing contract, resource ownership, closing order, and error handling during cleanup.

Within **RUNTIME_RESOURCE_MANAGEMENT**, this is the foundation for controlling the lifecycle of files, sockets, connection pool leases, streams, and other runtime resources, reducing the risk of leaks and avoiding holding resources longer than necessary.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the role and inheritance relationship between AutoCloseable and Closeable.
- Choose the appropriate interface when designing a resource-owning object.
- Describe the close() contract regarding ownership, idempotency, post-close state, and exceptions.
- Use try-with-resources to close one or more resources in the proper order.
- Understand primary exceptions and suppressed exceptions when both processing and resource closing fail.
- Design wrappers and resource groups without accidentally closing borrowed resources or performing unnecessary duplicate closes.
- Test lifecycles and detect cleanup errors in an application.

## 1. Why Is a Resource Closing Contract Needed?

A Java object may become unreferenced and eligible for collection, yet the file descriptor or socket it opened may remain alive until handled by the library or operating system. That timing is unsuitable for operational requirements: the application may continuously open new files, hold DB connections for too long, or exhaust socket limits before GC runs.

For example, if every HTTP request opens a file and only waits for GC to release the stream, the number of open file descriptors can grow at the request rate. When the process hits the operating system limit, opening a new file will fail even though the heap still has plenty of memory.

Explicit resource closing provides three benefits:

1. **Timely release:** resources are returned immediately when the scope of work ends.
2. **Bounded occupancy time:** connections, sockets, files, and buffers are not held beyond their necessary lifecycle.
3. **Verifiability:** development teams can test the close count, closing order, and behavior when cleanup fails.

close() is part of lifecycle design. It is not an optional hint to make GC run faster, nor does it replace designing timeouts, load limits, or backpressure mechanisms.

## 2. Relationship Between AutoCloseable and Closeable

Both interfaces represent an object with a close operation. Closeable belongs to the java.io package and extends AutoCloseable.

~~~java
public interface AutoCloseable {
    void close() throws Exception;
}

public interface Closeable extends AutoCloseable {
    void close() throws IOException;
}
~~~

The snippet above simplifies the signatures to clarify the relationship. Closeable narrows the declared exception type from Exception down to IOException, fitting data sources or destinations that can encounter I/O errors.

| Characteristic | AutoCloseable | Closeable |
|---|---|---|
| Package | java.lang | java.io |
| Relationship | Base interface | Extends AutoCloseable |
| close() signature | throws Exception | throws IOException |
| Scope | Any type of resource needing closure | Usually a data source or destination |
| Used with try-with-resources | Yes | Yes, because it inherits AutoCloseable |
| Idempotency | Strongly encouraged | The Closeable contract specifies that calling it again on an already-closed stream has no effect |

### 2.1. When to Choose AutoCloseable?

Choose AutoCloseable when an object owns a resource that needs to be released, but is not necessarily an I/O stream. For example:

- A wrapper managing a native handle.
- A lease representing a connection borrowed from a pool.
- A session working with an external library.
- A group of resources that need to be closed together.
- An object managing a subscription or event registration that has an unsubscribe operation.

For example, a lease can represent the right to use a resource for a period of time:

~~~java
public interface ConnectionLease extends AutoCloseable {
    Connection connection();

    @Override
    void close();
}
~~~

In this design, close() may return the connection to the pool instead of closing the physical socket. The contract must state that clearly so callers do not mistakenly think the connection has been destroyed.

### 2.2. When to Choose Closeable?

Choose Closeable when the object type describes a data source or destination and closing errors belong to the I/O domain. Stream and reader/writer classes in Java typically follow this model.

~~~java
public final class ReportInput implements Closeable {
    private final InputStream input;

    public ReportInput(InputStream input) {
        this.input = Objects.requireNonNull(input);
    }

    public int read(byte[] buffer) throws IOException {
        return input.read(buffer);
    }

    @Override
    public void close() throws IOException {
        input.close();
    }
}
~~~

This example assumes ReportInput owns the input passed into it. If the constructor only borrows the caller's stream, the wrapper must not close that stream on its own. Ownership must be defined in the API documentation and method naming.

### 2.3. Narrowing Exceptions in Implementations

AutoCloseable.close() declares throws Exception, but an implementation does not need to declare such a broad exception. Declare the most specific exception possible:

~~~java
public final class NativeSession implements AutoCloseable {
    @Override
    public void close() throws NativeResourceException {
        // Release the handle and report cleanup errors in the native domain.
    }
}
~~~

NativeResourceException is an example of an API-specific checked exception. If closing cannot fail according to the class contract, close() can be implemented without declaring a checked exception. A narrow signature helps API users handle errors accurately and avoids forcing every caller to catch Exception.

## 3. Contract of the close() Method

Implementing AutoCloseable or Closeable only provides the API form. A resource-managing class must clearly define what close() does, who has the right to call it, and how object state changes.

### 3.1. Resource Ownership

Before closing, determine whether an object **owns** or merely **borrows** a resource:

- **Owned resource:** the object is responsible for releasing the resource and may close it when its lifecycle ends.
- **Borrowed resource:** the object only uses a resource managed by another party; it must not unilaterally end the lifecycle of that resource.

For example, a report reader class may own a stream that it opens itself from a path. Conversely, if the class accepts an InputStream passed in by the caller for temporary reading, it must clearly specify whether the caller transfers ownership or merely lends it.

The API can make this explicit with two separate factories:

~~~java
public static ReportReader open(Path path) throws IOException {
    return new ReportReader(Files.newInputStream(path), true);
}

public static ReportReader wrapBorrowed(InputStream input) {
    return new ReportReader(input, false);
}
~~~

In the example, the true parameter indicates the class owns the stream; false indicates the stream is borrowed. The constructor and close() method must obey that ownership flag. Another option is to separate two wrapper types to avoid carrying a state flag in the same class.

Practical rule: only one component should be responsible for closing the physical resource. Multiple components can use the resource, but ownership must be transferred explicitly.

### 3.2. What Does Closing Mean?

Depending on the resource type, close() may:

- Close an open file or socket.
- Close a stream and release the underlying resource owned by the stream.
- Return a connection lease to a pool.
- Flush remaining buffered data and then close the write destination.
- Unregister a listener or subscription.
- Release a native handle or off-heap memory region.
- Stop accepting new work and release internal resources according to the class contract.

Do not let the name close() be misleading. For instance, returning a connection to a pool is different from closing a physical connection; stopping task acceptance is different from waiting for all tasks to finish. API documentation must clearly state the behavior and when the resource is actually returned.

### 3.3. State After Closing

The contract must define what happens when a caller continues using the object:

- Operation methods throw IOException or a closed-state exception.
- Methods return an empty result or an end-of-stream indicator if the API specifies so.
- Read-only metadata methods may continue working if they do not require the underlying resource.

Do not let post-close() behavior depend arbitrarily on the implementation. If the class does not allow reuse, clearly document that a closed object is a terminal state.

### 3.4. Idempotency

An idempotent close operation means calling it multiple times produces no additional side effects beyond the first close. Closeable specifies that calling close() on an already-closed stream has no effect. AutoCloseable does not require every implementation to be idempotent, but Java documentation strongly encourages this property.

Idempotency is useful when multiple control branches can converge on cleanup, or when both a wrapper class and a caller might close during error handling. However, idempotency does not replace ownership: if two objects both believe they own a handle, the design remains hard to control.

When implementing multiple close() calls, determine:

- Is the second call always safe?
- If the first call throws an exception partway through, is a subsequent call allowed to attempt releasing again?
- If two threads call concurrently, does only one thread perform cleanup or do both?
- Is the closed state updated before or after calling the underlying API?

There is no single way to mark closed that fits every resource. If marked before releasing, subsequent calls will not retry when the underlying operation fails. If marked only after success, two threads may perform cleanup together unless synchronized. Choose the behavior based on the semantics of the underlying resource and document it clearly in the contract.

### 3.5. Thread Safety and Concurrent Calls

AutoCloseable does not automatically guarantee that a class is safe when multiple threads use or close it concurrently. Class documentation must state:

- Are operations concurrent with close() allowed?
- Does close() wait for in-flight operations to finish?
- Does one thread closing cause another thread currently reading/writing to fail immediately?
- Are multiple close() calls serialized?

For example, closing a socket may cause pending read/write operations to terminate with an error. Another wrapper may wait for tasks to complete before closing. This is a design decision of the class, not an automatic property of the interface.

### 3.6. Blocking, Timeout, and Interrupts

Closing a resource may need to flush data, wait for I/O, or wait for tasks to stop. If close() can block for a long time, the API must describe that and consider providing a separate shutdown method with a timeout.

Do not allow a cleanup operation to wait indefinitely without observability or control mechanisms. In particular, AutoCloseable documentation advises implementations to avoid throwing InterruptedException, because that exception can be handled as a close exception in try-with-resources and affect the thread's interrupt status. If closing involves waiting, design a clear interrupt policy, preserve the interrupt status when appropriate, and do not swallow cancellation signals.

## 4. Using try-with-resources

Try-with-resources was introduced in Java 7. This construct automatically calls close() for each declared resource upon exiting the try block, regardless of whether the block completes normally or via an exception.

~~~java
Path source = Paths.get("input.txt");
Path target = Paths.get("output.txt");

try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    byte[] buffer = new byte[8192];
    int count;

    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
}
~~~

When the try block ends, output is closed first, then input. The closing order is the reverse of the declaration order. This is useful when resources are built with dependency relationships: a resource created later typically depends on one created earlier.

### 4.1. Declaring Multiple Resources

Multiple resources can be declared in the same try header, separated by semicolons. Each resource must implement AutoCloseable.

Example with JDBC:

~~~java
String sql = "select id, name from customer";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql);
     ResultSet resultSet = statement.executeQuery()) {

    while (resultSet.next()) {
        long id = resultSet.getLong("id");
        String name = resultSet.getString("name");
        processCustomer(id, name);
    }
}
~~~

The closing order is ResultSet, PreparedStatement, then Connection. Each resource is closed even if processing a record throws an error. In pooled APIs, Connection.close() typically returns the connection to the pool; understand the contract of the driver or pool in use.

### 4.2. Dependent Resources

If a wrapper owns the underlying resource, only declare the wrapper in try-with-resources:

~~~java
try (BufferedInputStream input =
         new BufferedInputStream(Files.newInputStream(source))) {
    // Read data.
}
~~~

When input.close() is called, the wrapper closes the underlying stream it owns. There is no need to declare both the underlying stream and the wrapper if that would result in closing the same resource twice. Although Closeable encourages safe repeated closing, a single owner makes the lifecycle easier to understand.

### 4.3. Resource Initialization Can Fail

Resources in the declaration section are initialized from left to right. If initializing a later resource fails, previously initialized resources that succeeded are still closed.

This is especially important when opening a chain of dependent resources, such as opening a file first, creating a parser next, and then creating a buffered reader. Callers do not have to write multiple finally branches manually to reclaim partially opened resources.

### 4.4. Using Existing Resource Variables

Since Java 9, try-with-resources allows using a previously declared variable if that variable is final or effectively final:

~~~java
InputStream input = Files.newInputStream(source);

try (input) {
    // Read data.
}
~~~

In earlier Java versions, declaring the variable directly in the try header is the common compatible approach. Follow the language standard used by the project.

## 5. Exceptions During Closing and Suppressed Exceptions

Cleanup can also fail. For example, writing data to a file partially succeeds but an error occurs during flush or close; a socket encounters an error on release; a driver reports an error when returning a connection to the pool. A good contract must preserve information about both the main processing error and the closing error.

### 5.1. Exceptions from the try Body and from close()

There are two cases:

1. The try body finishes normally, but close() throws an exception: the close exception is propagated to the caller.
2. The try body already threw an exception, and then close() also fails: the exception from the try body remains the primary exception; the close error is attached to the suppressed exceptions list.

Example:

~~~java
try (Resource resource = openResource()) {
    performWork(resource); // Throws WorkException.
}
~~~

If performWork() throws WorkException and resource.close() throws IOException, the caller receives WorkException as the primary exception. IOException can be read via getSuppressed().

~~~java
try {
    useResource();
} catch (Exception failure) {
    for (Throwable suppressed : failure.getSuppressed()) {
        logCleanupFailure(suppressed);
    }
    throw failure;
}
~~~

This is an example illustrating how to observe suppressed exceptions; in real applications, catch exception types appropriate for the API and the class's error-handling policy.

### 5.2. When Multiple Closes Fail

If multiple resources are declared, they are still closed in reverse order. When the try body succeeds but multiple close operations fail, the error from the first close is propagated and subsequent close errors are attached as suppressed. If the try body already failed, the try body error remains the primary exception and close errors are attached to it.

Therefore, do not ignore getSuppressed() when investigating cleanup failures. If only the primary exception is logged, operations teams may miss failures to release files, sockets, or connections that occurred after a business error.

### 5.3. Avoiding Masking the Primary Exception with finally

The following manual pattern can lose the original exception:

~~~java
Resource resource = openResource();
try {
    performWork(resource);
} finally {
    resource.close(); // Can mask the error from performWork().
}
~~~

If both performWork() and close() throw exceptions, the error from finally can replace the original error. Try-with-resources handles this exception relationship automatically and stores close errors as suppressed.

When finally must be used because an API does not support AutoCloseable, actively preserve the primary exception and record cleanup errors. Never silently ignore important close errors.

## 6. Closing Resources in Real-World Scenarios

### 6.1. Files and Streams

File streams, readers, writers, and I/O wrappers typically implement Closeable. Upon finishing operations, closing the stream releases the file descriptor and underlying resources.

~~~java
try (BufferedReader reader =
         Files.newBufferedReader(Paths.get("customers.csv"))) {
    String line;
    while ((line = reader.readLine()) != null) {
        processLine(line);
    }
}
~~~

For buffered writers, close() usually flushes remaining data and then closes the stream. flush() only pushes buffered data down to the next layer; it does not replace close() and does not release the file descriptor.

### 6.2. Sockets

Sockets are typically tied to operating system resources and network connections. When a communication session lifecycle ends, close the socket or stream owning the socket according to the API contract. Closing one side may cause pending read/write operations on another thread to terminate with an error; account for this in task cancellation design.

Do not keep a socket open just because the Java object is still referenced. For long-lived connections, define the session owner, idle timeout, heartbeat, and closing conditions.

### 6.3. Pooled Connections

For a connection pool, Connection.close() usually means returning the lease to the pool. Do not assume that a physical socket is closed on every call. If a caller forgets to close a connection, the pool can be exhausted even while the DB is healthy.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement("select count(*) from orders");
     ResultSet resultSet = statement.executeQuery()) {

    if (resultSet.next()) {
        long count = resultSet.getLong(1);
        recordOrderCount(count);
    }
}
~~~

Closing ResultSet and PreparedStatement before Connection releases dependent resources in the right order. Do not hold a connection while performing non-DB work such as calling external APIs, waiting for users, or processing large files.

### 6.4. Buffers and Native Resources

A class managing direct buffers, native handles, or library-allocated memory may implement AutoCloseable to provide an explicit lifecycle. The contract must state clearly who owns the memory region, whether it can be used after closing, and whether close() waits for in-flight native operations.

Do not assume every buffer object can or should be released by calling the same public method. Use library-supported APIs and avoid relying on unpromised internal details.

## 7. Designing Classes That Own Multiple Resources

A high-level class may open multiple dependent resources. For instance, a reader may own a file stream, a decoder, and a buffer. When the class closes, it must release resources in the appropriate order, even if one cleanup step fails.

### 7.1. Prefer Composition and try-with-resources

If possible, let one class own the underlying resource and let try-with-resources manage each independent layer. This leverages the suppressed exceptions mechanism and reduces manual cleanup code.

~~~java
try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(Files.newInputStream(path), StandardCharsets.UTF_8))) {
    consume(reader);
}
~~~

The outermost reader closes the decoder, and the decoder closes the underlying stream it owns. Therefore, the example only declares the outermost wrapper. Choose a consistent ownership model across the entire chain and avoid separately declaring delegates already owned by the wrapper.

### 7.2. Closing All Resources Even When One Step Fails

If implementing a resource group manually, do not stop cleanup immediately after the first error. Remaining resources still need to be closed. Nested try-with-resources can be used to preserve ordering and automatic suppressed handling:

~~~java
try (FirstResource first = openFirst()) {
    try (SecondResource second = openSecond(first)) {
        try (ThirdResource third = openThird(second)) {
            perform(first, second, third);
        }
    }
}
~~~

When a resource is created based on a prior resource, the nested structure makes dependency relationships visible. Previously created resources are still closed when a later initialization step or processing fails.

If a composite AutoCloseable is needed, clearly define closing order, how exceptions are aggregated, concurrent close behavior, and state after a failed close. Avoid writing a resource-closing loop that swallows all exceptions or stops after the first element.

### 7.3. Do Not Close Borrowed Resources

A wrapper that only observes or transforms data does not necessarily own the source stream. If the wrapper closes the delegate, the caller may lose access to the resource unexpectedly.

Two common models:

- **Owning wrapper:** the wrapper's close() closes the delegate.
- **Non-owning wrapper:** close() only releases the wrapper's internal state; the delegate remains the caller's.

Factory names, constructors, documentation, and tests must be consistent with the chosen model. Do not force users to read source code just to know whether a wrapper closes the underlying resource.

## 8. Common Design Mistakes

- **Relying on GC to close files or sockets:** reclamation timing is non-deterministic and resources can be exhausted before GC runs.
- **Not defining ownership:** caller and wrapper both close, or both think the other will close.
- **Not using try-with-resources:** exceptions in the processing body can skip cleanup or lose the primary error.
- **Closing in the wrong order:** closing the underlying resource before the dependent wrapper finishes.
- **Swallowing close() exceptions:** failing to detect unflushed data or connections not returned to the pool.
- **Assuming every close() is idempotent:** AutoCloseable does not require every implementation to support repeated closing.
- **Assuming close() is always fast and non-blocking:** flush, I/O, or waiting for tasks can take time.
- **Not specifying post-close() behavior:** callers continue using the object and encounter unpredictable errors.
- **Using flush() instead of close():** data is pushed out, but the handle remains open.
- **Closing shared resources too early:** one component ends the lifecycle of a resource another component still needs.
- **Handling only the primary exception:** ignoring cleanup errors recorded in suppressed exceptions.

## 9. Testing the Closing Contract

Testing does not only verify that the close() method is called. It must check lifecycle outcomes and behavior when cleanup encounters errors.

### 9.1. Testing Close Count

For a simple resource, use a fake or mock with a counter to verify:

- Closing in try-with-resources calls cleanup once when the block ends.
- Multiple exit paths such as return or exception still close the resource.
- Repeated close() calls adhere to the published idempotency contract.
- A wrapper only closes the delegate if it owns the delegate.

### 9.2. Testing Closing Order

Create fake resources that record close() call order. When declaring A, then B, then C in try-with-resources, the expected order is C, B, A. Test both the case where the processing body fails and the case where initializing a later resource fails.

### 9.3. Testing Suppressed Exceptions

Have the try body throw an exception and have one or more close() calls also throw exceptions. Verify:

- The exception from the body is the primary exception.
- Cleanup errors appear in getSuppressed().
- All initialized resources are attempted to be closed in order.

Then test the case where the processing body succeeds but close() fails to confirm the cleanup error is propagated to the caller.

### 9.4. Integration and Sustained Load Testing

For operating system resources, check file descriptor, socket, and connection lease counts before and after multiple work cycles. Run sustained load to observe resource, queue, and pool trends. A unit test where close() succeeds is not enough to prove the application does not leak under real concurrency conditions.

When possible, add controlled fault injection tests: DB connection loss, file write failure, socket disconnection, or native operation errors. Verify that cleanup still attempts to release remaining resources and logs preserve both the primary error and closing errors.

## 10. Checklist When Designing a Resource Management API

- [ ] The resource type implements the appropriate AutoCloseable or Closeable interface.
- [ ] The close() signature declares the narrowest possible exception.
- [ ] Documentation clearly states whether the resource is owned or borrowed.
- [ ] Exactly what close() releases, returns to a pool, flushes, or unregisters is specified.
- [ ] Behavior for calling close() multiple times is defined.
- [ ] State and behavior when using the object after close() are described.
- [ ] Thread safety and concurrent close are specified.
- [ ] Blocking, timeout, and interrupts have a clear policy.
- [ ] Dependent resources are closed in reverse order of initialization.
- [ ] Cleanup errors are preserved; the primary exception is not masked.
- [ ] Wrappers do not accidentally close borrowed resources and do not create multiple owners.
- [ ] Unit tests exist for close count, order, exceptions, and ownership.
- [ ] Integration or sustained load tests exist for critical files, sockets, pools, and native resources.

## 11. Adoption Process in a Service

Closing contracts can be introduced into the development workflow through these steps:

**1. Inventory off-heap resources.** Find points that open files, create sockets, acquire connections, allocate buffers, register listeners, or create native handles.

**2. Identify owners.** For each resource, record which component creates it, which uses it, and which is responsible for closing it. If ownership transfers, mark the handoff point.

**3. Choose interface and signature.** Use Closeable for I/O-domain data sources/destinations; use AutoCloseable for other resource types. Narrow checked exceptions in implementations.

**4. Define the contract.** Describe idempotency, post-close state, possible errors, blocking, thread safety, and impact on in-flight operations.

**5. Structure try-with-resources scopes.** Place resource scopes as close to usage as possible. Declare in dependency order so the system closes in reverse order automatically.

**6. Check error paths.** Examine partial open failures, processing body failures, close() failures, and multiple simultaneous errors. Preserve suppressed exceptions.

**7. Test and observe.** Verify close count, order, ownership, descriptors, sockets, pools, and resource trends under realistic load.

**8. Document the API.** Update usage examples and lifecycle descriptions so callers understand who must close and when.

A clear close() contract gives every resource an owner, an endpoint, and deterministic error handling. Combined with try-with-resources, applications can reclaim resources within the proper scope, limit leaks, and preserve evidence when cleanup encounters issues.
