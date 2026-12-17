# Closing Order and Suppressed Exceptions When Multiple Errors Occur

## Objectives

When an operation uses multiple resources, errors can occur in the main processing section and simultaneously during the resource reclamation step. For example, a program reads data from one file, writes results to another file, and then closes both. Reading may fail while closing the writer or reader also raises an error. If only one exception is retained, information about the remaining errors can vanish and incident investigation becomes difficult.

In the runtime resource management module, cleanup APIs must ensure files, streams, sockets, connections, buffers, and native resources are reclaimed in the right order, even when multiple close operations fail together. This lesson enables learners to:

- Understand the initialization order and closing order of multiple resources in try-with-resources.
- Distinguish primary exceptions from suppressed exceptions.
- Read and record cleanup errors using Throwable.getSuppressed().
- Handle cases where resource initialization fails or multiple close() operations raise errors.
- Design AutoCloseable and cleanup code so that the original error cause is not masked.

## 1. Why Does Closing Order Matter?

One resource often depends on another. A Reader may wrap an InputStream; a BufferedWriter may wrap an OutputStream; Statement and ResultSet are used through a Connection. If the underlying resource is closed before the wrapper or child resource, cleanup operations may fail or fail to execute properly.

The principle is to **close resources in reverse order of creation**. A resource created later usually depends on a resource created earlier, so the child resource must be terminated first before terminating the underlying resource.

Example:

~~~text
Creation:
InputStream
  -> InputStreamReader
       -> BufferedReader

Closing:
BufferedReader
  -> InputStreamReader
       -> InputStream
~~~

Closing the wrapper first gives the wrapper a chance to flush or finish necessary work before the underlying stream stops operating. Some wrappers automatically close the underlying resource on close(); understand each API's contract to avoid unnecessary duplicate closing.

Closing order also matters for resources outside the JVM:

- Finish ResultSet and Statement before returning Connection to the pool.
- Stop tasks using a buffer before returning the buffer to the pool.
- Close a socket or channel before releasing the management component that depends on it.
- Stop an executor and wait for tasks to finish before closing the client or pool that those tasks use.

## 2. Closing Order in try-with-resources

Java has supported try-with-resources since Java 7. Resources declared in the header of a try statement must implement **AutoCloseable**. When control flow leaves the block, Java automatically calls close() for the resources that were successfully initialized.

Resources are initialized from left to right and closed from right to left:

~~~java
try (Resource first = openFirst();
     Resource second = openSecond();
     Resource third = openThird()) {
    process(first, second, third);
}
~~~

The sequence is:

1. Call openFirst() and assign resource first.
2. Call openSecond() and assign resource second.
3. Call openThird() and assign resource third.
4. Run the try body.
5. Close third, then second, and finally first.

Java still attempts to close the remaining resources if one close() throws an exception. One closing error does not cause earlier closing steps to be skipped.

### Failed Resource Initialization

If initializing the third resource fails, the try body does not execute. Previously initialized resources that succeeded are still closed in reverse order: second then first. The exception from the third initialization is the primary exception; exceptions raised while closing second or first are attached to the primary exception as suppressed exceptions.

A resource whose initialization failed was never successfully assigned to the try statement's resource variable, so try-with-resources cannot call close() on it. If a constructor or factory partially allocated resources before failing, the constructor/factory itself must release the partially allocated resources before throwing the exception.

### Null-Valued Resources

If a resource expression evaluates to null, try-with-resources skips calling close() for that resource. This helps handle certain APIs that may return null, though null should not be used as a substitute for a clear ownership contract.

## 3. Primary Exceptions and Suppressed Exceptions

The **primary exception** is the error retained as the main failure result of the try-with-resources statement. A **suppressed exception** is an additional error that occurs while closing a resource when a primary exception already exists, or when an earlier resource close already failed.

There are three cases to distinguish.

### Case A: The try Body Fails and close() Also Fails

If the try body throws an exception, that exception is kept as the primary exception. Errors from close() are added to the suppressed list in the order the closes occur.

With two resources first and second:

~~~text
try body: throws WorkException
Close second: throws CloseSecondException
Close first: throws CloseFirstException

Primary exception: WorkException
Suppressed:
  1. CloseSecondException
  2. CloseFirstException
~~~

The original business or processing error remains the primary cause for the caller to handle. Cleanup errors are preserved to investigate why resources did not close normally.

### Case B: The try Body Succeeds, but close() Fails

If the try body completes normally, the exception from the first failing close() becomes the primary exception. Errors from subsequent close() calls are added to the primary exception as suppressed.

With two resources:

~~~text
try body: completes normally
Close second: throws CloseSecondException
Close first: throws CloseFirstException

Primary exception: CloseSecondException
Suppressed:
  1. CloseFirstException
~~~

This means a method intended to return a result can still terminate with an exception if closing a resource fails. Java must report the cleanup failure rather than silently treating the operation as successful.

### Case C: Resource Initialization Fails

If a subsequent resource initialization expression throws an exception, the initialization exception is the primary exception. Resources initialized earlier are closed and any closing errors are added to the primary exception.

~~~text
Initialize first: succeeds
Initialize second: throws OpenSecondException
Close first: throws CloseFirstException

Primary exception: OpenSecondException
Suppressed:
  1. CloseFirstException
~~~

This is why a resource's constructor/factory must clean up its own partial allocations. try-with-resources only manages resources that were successfully initialized and brought into its management scope.

## 4. Example Observing Closing Order and Suppressed Exceptions

The following example creates two resources. The try body throws IOException, and both close() operations also throw IOException so the full order can be observed:

~~~java
import java.io.IOException;

public class SuppressedDemo {
    static class DemoResource implements AutoCloseable {
        private final String name;

        DemoResource(String name) {
            this.name = name;
        }

        @Override
        public void close() throws IOException {
            System.out.println("close " + name);
            throw new IOException("close failed: " + name);
        }
    }

    public static void main(String[] args) {
        try (DemoResource first = new DemoResource("first");
             DemoResource second = new DemoResource("second")) {
            throw new IOException("work failed");
        } catch (IOException primary) {
            System.out.println("primary: " + primary.getMessage());

            for (Throwable secondary : primary.getSuppressed()) {
                System.out.println(
                    "suppressed: " + secondary.getMessage()
                );
            }
        }
    }
}
~~~

Expected output:

~~~text
close second
close first
primary: work failed
suppressed: close failed: second
suppressed: close failed: first
~~~

The output shows:

- second is closed before first.
- The exception from the try body remains the primary exception.
- Both close errors are stored in the exact order they occurred in the suppressed array.

Do not only log the primary exception's message and ignore the suppressed list. A failure to close a file, socket, or connection can be a vital clue for detecting corrupted resources, inconsistent pool state, or secondary I/O failures.

## 5. Reading Suppressed Exceptions via API

Every Throwable object provides the **getSuppressed()** method:

~~~java
try {
    runOperation();
} catch (Exception primary) {
    System.err.println("Primary failure: " + primary);

    for (Throwable suppressed : primary.getSuppressed()) {
        System.err.println("Cleanup failure: " + suppressed);
    }

    throw primary;
}
~~~

getSuppressed() returns a Throwable array containing exceptions suppressed on the target object. This array does not include the exception's cause. Cause and suppressed are two distinct relationships:

| Relationship | Meaning | API |
| --- | --- | --- |
| Cause | An error used to explain the underlying cause of another error | getCause() |
| Suppressed | Additional error occurring during processing or resource reclamation | getSuppressed() |

An exception can have both a cause and suppressed exceptions. For example, a service layer might wrap an IOException into a ServiceException, while the original IOException still retains resource-closing errors in its suppressed list.

### Reading Stack Traces

When calling printStackTrace() or using a logger to log the entire Throwable, Java typically displays suppressed errors under the **Suppressed:** label beneath the stack trace of the exception containing them.

~~~java
try {
    runOperation();
} catch (Exception error) {
    error.printStackTrace();
}
~~~

When logging, pass the Throwable object itself to the logger rather than only passing error.getMessage(). Logging only the message can lose the stack trace, cause, and suppressed exceptions. Check the logging framework's formatting configuration to ensure it prints the full exception tree.

### Suppressed Is Not the Cause List

Do not use getCause() to look for resource-closing errors. In the example where the try body fails, getCause() may return null if the original exception has no cause, while getSuppressed() holds the close() errors. Conversely, an exception wrapped by another layer may appear in the cause chain and have its own suppressed exceptions on each node.

During investigation, traverse both the cause chain and suppressed exceptions on each throwable if the full error chain needs to be reconstructed.

## 6. What Happens When Multiple close() Calls Fail Together?

Suppose the try body completes normally and three resources are declared in the order first, second, third. Java closes third first:

- If third.close() fails, third's exception becomes the tentative primary exception.
- Java continues calling second.close(). If this fails, second's error is added to third's error as suppressed.
- Java continues calling first.close(). If this fails, first's error is also added as suppressed.

If the try body already threw an exception, the body's exception remains the primary exception; all three close errors are added to suppressed in the order third, second, first.

This ensures reclamation of remaining resources is still attempted. However, the program cannot guarantee that resources were successfully released if close() itself failed. Record the error and apply an appropriate operational response, such as evicting a broken connection from the pool or marking a client unusable according to the library contract.

### Inspecting the Entire Error List

A general way to inspect is iterating over the suppressed list:

~~~java
static void logCleanupFailures(Throwable primary) {
    for (Throwable cleanupFailure : primary.getSuppressed()) {
        System.err.println(
            "Resource cleanup failed: " + cleanupFailure
        );
    }
}
~~~

If a suppressed exception itself has a cause or its own suppressed exceptions, traverse deeply when investigating complex incidents. Do not assume the list has only one element.

## 7. Designing Safe AutoCloseable Implementations

A class implementing AutoCloseable must clearly define what happens when close() is called. The following principles help make cleanup predictable:

1. **Release in dependency order**: close child components before underlying components.
2. **Set closed state clearly**: after closing succeeds, the object does not continue allocating or using resources.
3. **Handle multiple close calls**: if the contract allows, close should be idempotent so subsequent calls do not corrupt state.
4. **Do not ignore cleanup errors**: if releasing fails, throw an appropriate exception so the caller notices.
5. **Handle partial allocations**: constructors or factories must release already-created resources if initialization fails before returning the object.
6. **Avoid retaining references outside scope**: after close, do not allow callbacks or tasks to continue using reclaimed resources.

Example of a wrapper managing two child resources:

~~~java
public class CombinedResource implements AutoCloseable {
    private final AutoCloseable first;
    private final AutoCloseable second;
    private boolean closed;

    public CombinedResource(
            AutoCloseable first,
            AutoCloseable second) {
        this.first = first;
        this.second = second;
    }

    @Override
    public void close() throws Exception {
        if (closed) {
            return;
        }
        closed = true;

        Throwable failure = closeAndCollect(second, null);
        failure = closeAndCollect(first, failure);

        if (failure instanceof Exception) {
            throw (Exception) failure;
        }
        if (failure instanceof Error) {
            throw (Error) failure;
        }
        if (failure != null) {
            throw new AssertionError(failure);
        }
    }

    private static Throwable closeAndCollect(
            AutoCloseable resource,
            Throwable failure) {
        try {
            resource.close();
        } catch (Throwable closeFailure) {
            if (failure == null) {
                return closeFailure;
            }
            if (failure != closeFailure) {
                failure.addSuppressed(closeFailure);
            }
        }
        return failure;
    }
}
~~~

This example illustrates a wrapper closing multiple child resources itself. It keeps the first closing error as the primary exception and attaches subsequent closing errors using addSuppressed(). The closed flag is set before calling the child resources to prevent repeated closing or reentrant calls; thus this example adopts a policy of attempting to close each resource once. If close fails, internal resource state may be indeterminate and the wrapper does not automatically retry. A production class may need to track the state of each resource and define explicit recovery behavior. The example also assumes close() is coordinated sequentially; if multiple threads can call close concurrently, state must be synchronized. Do not write this mechanism manually if try-with-resources can be used directly.

### addSuppressed() and Limitations

Throwable provides **addSuppressed(Throwable)** to add an additional error to the primary throwable. This method is used inside the try-with-resources mechanism and can be useful when coordinating cleanup manually.

Several caveats apply:

- Do not pass null.
- Do not suppress a throwable onto itself; doing so throws IllegalArgumentException.
- A Throwable can be constructed with suppression disabled; in that case, suppressed exceptions are not recorded as usual.
- Do not modify the suppressed list arbitrarily across multiple layers, as this makes it difficult to locate where errors originated.

For most applications, let try-with-resources manage the primary/suppressed relationship. Only use addSuppressed() in custom lifecycle management code when genuinely coordinating multiple resources within a single method.

## 8. Comparing try-with-resources with try/finally

A standard finally block can lose the original exception if cleanup itself throws an exception:

~~~java
Resource resource = openResource();
try {
    performWork(resource);
} finally {
    resource.close();
}
~~~

If performWork() throws WorkException and close() throws CloseException, the exception from finally can become the error propagated outward, masking WorkException. This loses information about why the work failed.

With try-with-resources:

~~~java
try (Resource resource = openResource()) {
    performWork(resource);
}
~~~

WorkException is preserved as the primary exception and CloseException is recorded in getSuppressed(). This is why try-with-resources should be preferred for resources implementing AutoCloseable.

If finally must be used to manage a resource that does not support AutoCloseable, save the primary exception, attempt cleanup, and attach cleanup errors to the primary exception via addSuppressed(). If there was no primary error, the cleanup error must be thrown. The manual approach must handle Error cases as well and ensure a throwable is never suppressed onto itself.

### Placement of catch

Where catch is placed affects which exception is treated as the primary exception:

~~~java
try (Resource resource = openResource()) {
    performWork(resource);
} catch (Exception error) {
    handleFailure(error);
}
~~~

The outer catch only runs after resources have been closed. Thus error may be an exception from the try body accompanied by suppressed exceptions from close(), or a cleanup exception if the body completed normally.

If an exception is caught and ignored inside the try body, the try-with-resources statement may be considered to have completed normally. In that case, a close() error can become the primary exception. Only catch exceptions when they can truly be handled; if failure needs to be reported to the caller, rethrow or translate the error according to the method contract.

## 9. Applying to Files, Sockets, and Connection Pools

### Files and Streams

A file copy operation typically has an input stream and an output stream. If input is declared before output, output is closed before input. This makes sense because data needs to be written and flushed before closing the read source.

~~~java
try (java.io.InputStream input = Files.newInputStream(source);
     java.io.OutputStream output = Files.newOutputStream(target)) {
    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
}
~~~

If copying fails and both close() calls also fail, the copy exception is primary; errors closing output and then input are in suppressed. If copying succeeds but closing output fails, the output close error is primary and the input close error is suppressed.

### Sockets and Socket Streams

A socket owns its input/output streams. Closing the socket closes the associated streams. If code declares both the socket and streams obtained from the socket in the same try-with-resources, understand that closing the wrapper may close the socket before the socket resource is processed. Typically, just manage the socket in one scope and use the streams within that scope; let the socket be responsible for closing the streams.

~~~java
try (java.net.Socket socket = new java.net.Socket(host, port)) {
    java.io.InputStream input = socket.getInputStream();
    java.io.OutputStream output = socket.getOutputStream();
    exchange(input, output);
}
~~~

### JDBC and Connection Pools

When using JDBC, ResultSet and Statement are typically created from Connection. try-with-resources can be nested or ordered to express dependency relationships:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement("select id from account");
     ResultSet resultSet = statement.executeQuery()) {
    while (resultSet.next()) {
        processAccount(resultSet.getLong("id"));
    }
}
~~~

Closing order is ResultSet, PreparedStatement, then Connection. If Connection comes from a pool, close() on the Connection wrapper typically returns the connection to the pool. Do not call close() on the DataSource or pool within a single request's scope.

If ResultSet.close() fails, Java still tries to close statement and connection. When the body has no errors, the ResultSet close error is primary; errors closing statement and connection are suppressed in the order they occur. If reading data already failed, the read error remains primary and all close errors become suppressed.

## 10. Cleanup Failure Investigation Procedure

When logs contain suppressed exceptions or the application reports resource-closing errors, follow this sequence:

1. **Find the primary exception**: determine whether the error came from processing, initialization, or cleanup.
2. **Read suppressed exceptions**: inspect all results from getSuppressed(), not just the first element.
3. **Cross-reference closing order**: use the resource declaration order to identify which close() call produced each error.
4. **Check dependencies**: confirm whether child resources were closed before underlying resources.
5. **Check post-failure state**: determine whether file descriptors, sockets, connections, or buffers are still held.
6. **Remediate by resource type**: evict broken connections from the pool, close clients per lifecycle, or fix cleanup wrappers.
7. **Preserve full evidence**: log the full Throwable, including stack trace, cause, and suppressed exceptions.

Do not automatically retry every failed close(). Some close operations are not idempotent or leave resource state indeterminate after failure. Follow the API contract and the library's recovery policy.

## 11. Verification Checklist

- [ ] Resources are declared in an order expressing dependency relationships.
- [ ] Closing order is verified to be the reverse of declaration order.
- [ ] All successfully initialized resources are closed even when a subsequent resource fails initialization.
- [ ] Exceptions from the try body are kept as primary when close() also fails.
- [ ] Additional close errors are read via getSuppressed().
- [ ] Loggers record the entire Throwable instead of only logging the message.
- [ ] Code does not confuse suppressed exceptions with cause.
- [ ] AutoCloseable wrappers close child resources in the right order and do not ignore errors.
- [ ] Constructors/factories self-clean if partial allocation fails.
- [ ] close() is not retried without understanding the contract and resource state.

By understanding closing order and suppressed exceptions, developers can ensure remaining resources are reclaimed while preserving the original error cause and all related cleanup errors. This makes troubleshooting resource incidents in Java applications more accurate and verifiable.
