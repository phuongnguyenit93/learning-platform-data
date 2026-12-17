# Verifying Resource Closing Paths When Exceptions Are Thrown

A piece of code may close resources properly on the success path yet leak when an operation in the middle throws an exception. Bugs often appear on less-noticed paths: opening the first file succeeds but opening the second file fails, a query throws an error before reading all results, a callback is cancelled, or the `close()` operation itself throws an exception.

In Java, `try-with-resources` is the primary mechanism for ensuring resources are closed when control flow exits the usage scope. However, using this syntax alone is not enough to prove lifecycle safety. One must understand initialization and closing order, how Java preserves the original exception, how multiple resources are handled, and how to test to confirm every branch cleans up properly.

## 1. What Is a Resource Closing Path?

A resource closing path is every execution flow that can lead to terminating usage rights for a resource. A method can exit the usage scope in several ways:

- Reaching the end of the block normally.
- Throwing an exception from the block body.
- Throwing an exception while initializing a subsequent resource.
- Executing `return`, `break`, or `continue`.
- Encountering an error while closing a resource.
- Being cancelled or timing out in an asynchronous API.

For resources with deterministic lifecycles such as files, sockets, streams, JDBC statements, connections, or buffer leases, every path must have a defined cleanup outcome. "Having called `close()`" also does not always mean the physical resource has been released: `Connection.close()` may return a connection to the pool, while a wrapper may only close a representative handle.

### 1.1. Conditions to Prove

| Condition | What to Verify |
| --- | --- |
| No leaks | Resource is closed or returned when scope ends |
| Closed by right owner | Only the responsible component closes the resource |
| Correct order | Dependent resources are closed before resources they rely on |
| Original exception preserved | Work failures are not masked by cleanup errors |
| No skipped cleanup | One close failure does not prevent remaining resources from closing |
| Clear post-close state | After closing, the handle cannot continue being used outside contract |
| Observable | Tests or metrics detect cleanup failures |

### 1.2. Identifying Which Resource Is in Closing Scope

Before testing, determine precisely where a resource is created or borrowed. For example, when calling `DataSource.getConnection()`, the caller owns the lifecycle of the borrowed `Connection` handle and must call `close()`. If the connection comes from a pool, that operation typically returns the handle to the pool; the pool still owns the physical connection.

Conversely, callers must not close `DataSource` themselves if it is merely injected by the application container. Tests must verify the exact managed object is closed, avoiding confusing closing a handle with shutting down a higher-level owner.

## 2. What Does `try-with-resources` Guarantee?

Java has supported `try-with-resources` since Java 7. This syntax accepts resource variables whose types implement `AutoCloseable` or `Closeable`, and automatically invokes `close()` when leaving the `try` block.

```java
try (InputStream input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
```

When the block body ends, Java calls `input.close()`, even if `readAllBytes()` throws an exception or a `return` statement executes. Callers do not need to write a manual `finally` just to close the stream.

`InputStream.readAllBytes()` is available since Java 9; `try-with-resources` syntax is available since Java 7. On Java 7 or 8, the read operation can be replaced with a loop using an intermediate byte array while keeping the same closing mechanism.

### 2.1. Initialization and Closing Order

When declaring multiple resources in the same `try`, Java initializes them from left to right and closes them in reverse order.

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

`InputStream.transferTo()` is also available since Java 9. What matters for verification here is initialization and closing order, independent of how data is copied.

The order is:

1. Open `input`.
2. Open `output`.
3. Run the block body.
4. Close `output`.
5. Close `input`.

Reverse closing order ensures dependent resources close first. If `output` needed `input` to complete the operation, closing output before input is usually the appropriate order.

### 2.2. Initializing the Second Resource Fails

If `input` opens successfully but `output` fails to open, the block body does not run. Java still closes the successfully initialized `input`.

This is a very important case during verification. Testing only exceptions inside the `try` body can miss leaks occurring when partial initialization fails.

### 2.3. `return`, `break`, and `continue`

Statements transferring control flow out of the `try` block still trigger resource closing.

```java
static byte[] readFirstNonEmpty(Path path) throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        byte[] data = input.readAllBytes();
        if (data.length == 0) {
            return new byte[0];
        }
        return data;
    }
}
```

Regardless of which branch executes `return`, `close()` still runs before the method returns a result. Tests should include at least one early-exit case if real logic has such branches.

### 2.4. Using Existing Resource Variables

Since Java 9, a previously declared variable that is `final` or effectively final can be referenced directly in the resource declaration section:

```java
InputStream input = Files.newInputStream(path);
try (input) {
    return input.readAllBytes();
}
```

Ownership boundaries still need clarity. After the `try` block ends, the stream is closed; code must not continue using the `input` variable as if it were still open.

## 3. Original Exception and Suppressed Exceptions

One major reason to prefer `try-with-resources` is how Java handles the case when both the block body and `close()` throw exceptions.

Suppose a read operation throws `IOException`, and then `close()` also throws `IOException`. The read error is the primary exception thrown to the caller. The close error is attached to the primary exception as a suppressed exception.

```java
try (InputStream input = openInput()) {
    readData(input); // Throws IOException: primary error
} // close() also throws IOException: suppressed
```

Callers can inspect secondary errors via `getSuppressed()`:

```java
try {
    processFile(path);
} catch (IOException primary) {
    logger.error("Unable to process file", primary);
    for (Throwable suppressed : primary.getSuppressed()) {
        logger.warn("Error closing resource", suppressed);
    }
    throw primary;
}
```

Do not log only the primary exception and ignore suppressed exceptions if the goal is investigating cleanup errors. Standard Java stack traces also display suppressed sections, but logging or telemetry systems must be configured to retain that information.

### 3.1. Exception Behavior Table

| `try` Body | `close()` | Observed Result |
| --- | --- | --- |
| Succeeds | Succeeds | Block completes normally |
| Throws `E1` | Succeeds | `E1` is thrown |
| Succeeds | Throws `E2` | `E2` is thrown |
| Throws `E1` | Throws `E2` | `E1` is primary exception, `E2` is suppressed |
| Throws `E1` | Multiple closes fail | `E1` primary; close errors attached suppressed in order of occurrence |
| Later resource init throws `E1` | Closing previously initialized resource throws `E2` | `E1` is primary exception, `E2` is suppressed |

With multiple resources, Java closes them in reverse order. If the block body already threw an exception, exceptions from each close are added to the primary exception's suppressed list. If the block body succeeded but multiple closes fail, the exception from the first close is thrown and subsequent close errors are attached as suppressed to that exception.

### 3.2. Do Not Confuse Suppressed with Cause

`getCause()` returns the cause attached to an exception via wrapping. `getSuppressed()` returns secondary errors occurring during processing or cleanup. These are two distinct relationships.

When testing, verify that cleanup errors reside in the suppressed list, rather than checking only `getCause()`. If code catches an exception and wraps it in a new exception, decide whether to keep the original exception as cause and whether to preserve the suppressed list.

## 4. `AutoCloseable` and `Closeable`

`AutoCloseable` is the general contract for objects with a lifecycle-ending `close()` operation. This interface's `close()` method declares it may throw `Exception`.

`Closeable` extends `AutoCloseable` and narrows the exception type of `close()` to `IOException`. The `Closeable` contract also specifies that if the object is already closed, calling `close()` again has no effect.

| Characteristic | `AutoCloseable` | `Closeable` |
| --- | --- | --- |
| Purpose | Resources needing cleanup in general | I/O resources |
| Declared error type | `Exception` | `IOException` |
| Repeated close calls | Not guaranteed idempotent automatically; implementations should consider supporting | Contract specifies repeated closing has no effect |
| Used with try-with-resources | Yes | Yes |
| Examples | JDBC `Connection`, executor wrapper, resource scope | `InputStream`, `OutputStream`, `Reader`, `Writer`, `Channel` |

When designing custom APIs, declare specific exceptions instead of letting `close()` throw `Exception` whenever possible. This helps callers handle the right error types and avoids overly broad exception catches.

An `AutoCloseable` implementation should consider making `close()` idempotent for easier multi-layer management, though that does not replace identifying the owner. If repeated closing is unsafe due to underlying resource semantics, the contract must restrict where it may be called.

## 5. Why Manual `finally` Easily Loses Errors

The following pattern can mask an exception occurring inside the block body:

```java
InputStream input = openInput();
try {
    readData(input);
} finally {
    input.close();
}
```

If `readData()` throws `IOException A` and `close()` throws `IOException B`, exception `B` from `finally` can replace exception `A` propagating out. The caller sees only the close error and loses the original read error.

If manual cleanup is required, preserve the primary exception and add cleanup errors as suppressed. However, for resources compatible with `AutoCloseable`, `try-with-resources` is simpler and less error-prone.

### 5.1. Manual Pattern Preserving the Primary Exception

```java
InputStream input = openInput();
Throwable primary = null;
try {
    readData(input);
} catch (Throwable failure) {
    primary = failure;
    throw failure;
} finally {
    if (primary == null) {
        input.close();
    } else {
        try {
            input.close();
        } catch (Throwable closeFailure) {
            primary.addSuppressed(closeFailure);
        }
    }
}
```

This is an example to explain semantics, not a default template to copy into every codebase. Catching `Throwable` requires care because it includes `Error`; if implementing manual cleanup, ensure serious errors are not swallowed and the method's exception contract is not violated. Prefer `try-with-resources` so the compiler generates equivalent logic.

### 5.2. Common Mistakes When Writing `finally`

- Calling `close()` without checking whether the resource was successfully created.
- Closing a resource whose ownership was not transferred by the caller.
- Closing only the first resource when multiple resources were opened.
- Letting exceptions from `close()` mask the primary exception.
- Logging and then ignoring cleanup failures without metrics or operational visibility.
- Calling close twice across both `catch` and `finally` branches.

If multiple resources must be closed manually, each resource must be guarded separately so closing failure on one resource does not prevent cleaning up remaining resources. The `try-with-resources` construct usually handles this more cleanly.

## 6. Multiple Resources and Partial Initialization Failures

A `try` block can manage multiple resources. For example, a copy operation needs an input stream and an output stream:

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

Cases to verify:

1. Opening input fails: no resources need closing.
2. Opening input succeeds, opening output fails: input must be closed.
3. Both open successfully, copy fails: output and then input must both close.
4. Copy succeeds, output close fails: input must still be closed.
5. Copy fails and both closes fail: copy error is primary, close errors are retained as suppressed.

### 6.1. Verifying Closing Order

Closing order often matters when resources have dependency relationships. For example, a writer may flush to an underlying stream when closing. If the underlying stream is closed before the writer, the flush operation may fail.

Place resources in declaration order so that reverse closing order satisfies dependency relationships. If ordering is more complex, use nested `try-with-resources` blocks or a resource scope with an explicit cleanup order.

### 6.2. Dependent Resource Initialization

Sometimes the second resource is created based on the first resource. If initializing the second fails, the first resource must still be closed.

```java
try (Socket socket = new Socket(host, port);
     InputStream input = socket.getInputStream();
     OutputStream output = socket.getOutputStream()) {
    exchange(input, output);
}
```

If obtaining `InputStream` or `OutputStream` fails after the socket is already open, try-with-resources closes successfully initialized resources. Determine whether the child resource API genuinely owns the socket or is merely a view of the socket; avoid closing the same physical resource through multiple uncoordinated paths.

## 7. Testing Cleanup with Observable Fake Resources

Testing closing paths requires knowing how many times `close()` was called, in what order, and whether exceptions were thrown. A simple way is building a fake resource with counters and configurable failures.

```java
final class TrackingResource implements AutoCloseable {
    private final String name;
    private final List<String> events;
    private final RuntimeException closeFailure;
    private boolean closed;

    TrackingResource(
            String name,
            List<String> events,
            RuntimeException closeFailure) {
        this.name = name;
        this.events = events;
        this.closeFailure = closeFailure;
    }

    @Override
    public void close() {
        events.add("close:" + name);
        closed = true;
        if (closeFailure != null) {
            throw closeFailure;
        }
    }

    boolean isClosed() {
        return closed;
    }
}
```

This fake resource lets tests inspect closing behavior without creating real files, sockets, or connections. In real tests, retain references to each resource to verify state after the `try` block exits.

### 7.1. Testing Closing When the Block Body Throws an Exception

Example using JUnit 5:

```java
@Test
void closesResourceWhenBodyThrows() {
    List<String> events = new ArrayList<>();
    TrackingResource resource =
            new TrackingResource("input", events, null);

    IllegalStateException thrown = assertThrows(
            IllegalStateException.class,
            () -> {
                try (resource) {
                    throw new IllegalStateException("processing failed");
                }
            });

    assertEquals("processing failed", thrown.getMessage());
    assertTrue(resource.isClosed());
    assertEquals(List.of("close:input"), events);
}
```

The test proves exceptions in the `try` body do not bypass cleanup. When the resource was declared beforehand, `try (resource)` syntax requires a final or effectively final variable.

### 7.2. Testing Preservation of Primary and Suppressed Exceptions

```java
@Test
void keepsBodyFailureAndSuppressesCloseFailure() {
    List<String> events = new ArrayList<>();
    IOException closeFailure = new IOException("close failed");
    TrackingIoResource resource =
            new TrackingIoResource(events, closeFailure);

    IOException thrown = assertThrows(
            IOException.class,
            () -> {
                try (resource) {
                    throw new IOException("read failed");
                }
            });

    assertEquals("read failed", thrown.getMessage());
    assertEquals(1, thrown.getSuppressed().length);
    assertSame(closeFailure, thrown.getSuppressed()[0]);
    assertTrue(resource.isClosed());
}
```

In this example, `TrackingIoResource` is a similar fake resource implementing `AutoCloseable` or `Closeable` and throwing the exact `IOException` passed in. The test uses the exact exception instance so `assertSame` confirms the suppressed exception is the one thrown by `close()`.

A minimal implementation of this fake resource:

```java
final class TrackingIoResource implements AutoCloseable {
    private final List<String> events;
    private final IOException closeFailure;
    private boolean closed;

    TrackingIoResource(List<String> events, IOException closeFailure) {
        this.events = events;
        this.closeFailure = closeFailure;
    }

    @Override
    public void close() throws IOException {
        events.add("close:input");
        closed = true;
        if (closeFailure != null) {
            throw closeFailure;
        }
    }

    boolean isClosed() {
        return closed;
    }
}
```

### 7.3. Testing When Only Close Fails

When the block body succeeds, the exception from `close()` must be propagated to the caller:

```java
@Test
void propagatesCloseFailureWhenBodySucceeds() {
    List<String> events = new ArrayList<>();
    IOException closeFailure = new IOException("close failed");
    TrackingIoResource resource =
            new TrackingIoResource(events, closeFailure);

    IOException thrown = assertThrows(
            IOException.class,
            () -> {
                try (resource) {
                    events.add("body");
                }
            });

    assertSame(closeFailure, thrown);
    assertTrue(resource.isClosed());
    assertEquals(List.of("body", "close:input"), events);
}
```

### 7.4. Testing Error When Initializing the Second Resource

A fake factory can force the second open step to fail:

```java
@Test
void closesFirstResourceWhenSecondInitializationFails() {
    List<String> events = new ArrayList<>();
    TrackingResource first =
            new TrackingResource("first", events, null);

    IOException thrown = assertThrows(
            IOException.class,
            () -> {
                try (first;
                     TrackingResource second =
                             throwOpenFailure()) {
                    fail("body must not run");
                }
            });

    assertEquals("second open failed", thrown.getMessage());
    assertTrue(first.isClosed());
    assertEquals(List.of("close:first"), events);
}
```

`throwOpenFailure()` is a fake factory throwing `IOException` before returning the second resource. This test confirms the first resource is closed when initialization does not complete. Do not mock out the entire try block; let Java execute the real try-with-resources mechanism.

Helper used in the test:

```java
static TrackingResource throwOpenFailure() throws IOException {
    throw new IOException("second open failed");
}
```

### 7.5. Testing Closing Order and Multiple Close Failures

```java
@Test
void closesInReverseOrder() {
    List<String> events = new ArrayList<>();
    TrackingResource first =
            new TrackingResource("first", events, null);
    TrackingResource second =
            new TrackingResource("second", events, null);

    try (first; second) {
        events.add("body");
    }

    assertEquals(
            List.of("body", "close:second", "close:first"),
            events);
}
```

When testing multiple close failures, confirm that the error from the first close in reverse order is the thrown exception if the block body succeeded; subsequent close errors are suppressed. If the block body already threw an error, all close errors are added to the block body's exception.

## 8. Testing `finally` and Other Exit Paths

If legacy code uses `finally`, write tests capturing current behavior before refactoring to try-with-resources. This helps detect changes in exception semantics or cleanup ordering.

Scenarios to test:

- Block body completes normally.
- Block body throws a checked exception.
- Block body throws an unchecked exception.
- A `return` before the end of the block.
- A `break` or `continue` branch inside a loop using the resource.
- A later initialization step fails.
- One or more close operations fail.

It is not strictly necessary to write separate tests for every language statement if the compiler already guarantees try-with-resources semantics. Focus on branches with application logic, failable factories, failable cleanups, or meaningful closing order.

## 9. Verifying Resource Wrappers and Pools

A wrapper may implement `AutoCloseable` yet delegate closing to an inner resource. When testing, distinguish whether you are testing the wrapper, the lease, or the physical resource.

Example with a connection pool:

1. Borrow a connection from the pool.
2. Execute an operation that succeeds or throws an exception.
3. Close the connection handle in try-with-resources.
4. Confirm active count drops and the connection returns to the pool or is evicted on error.
5. Confirm the pool remains operational and can issue connections to other borrowers.

Do not only assert that `Connection.close()` was called. Assert the proper effect according to the pool contract. A connection proxy may mark the handle closed while the physical connection remains idle.

For buffer pools or reference-counted buffers, verify reference counts across all paths. An error in a pipeline stage must not cause a missed release or a double release. For cancellable resources, confirm borrowers cannot access the buffer after the lease expires.

## 10. Testing Asynchronous Cleanup

In async code, cleanup typically ties to when the task actually finishes, not when the task-submitting method returns. Branches of concern include:

- Task is accepted and finishes successfully.
- Task is accepted but throws an exception.
- Executor rejects the task.
- Task is cancelled before starting.
- Task is cancelled while running.
- Deadline expires while waiting on I/O.
- Executor shuts down while tasks still hold resources.

### 10.1. Executor Rejects the Task

If the caller creates a resource and submits a task, but the executor rejects the task, the task will never run to close the resource. The submitting component must retain cleanup responsibility.

```java
InputStream input = openInput();
try {
    executor.execute(() -> {
        try (input) {
            process(input);
        } catch (IOException e) {
            reportFailure(e);
        }
    });
} catch (RejectedExecutionException rejected) {
    try {
        input.close();
    } catch (IOException closeFailure) {
        rejected.addSuppressed(closeFailure);
    }
    throw rejected;
}
```

The snippet illustrates keeping the rejection exception as the primary error and adding the closing error as suppressed. In real systems, ensure the resource cannot be closed concurrently by an already-accepted task. With standard executors, if `execute()` returns normally, the task was accepted; if it throws `RejectedExecutionException`, the task was not accepted under an appropriate rejection handler contract. A custom rejection handler must not silently discard tasks if callers still expect the task to handle cleanup.

### 10.2. Cancellation While a Task Is Running

`Future.cancel(true)` requests interrupting the executing thread if the task is already running. It does not guarantee all I/O or native calls stop immediately. Resources must be closed in the task's `finally` when the task actually exits the usage section.

Cancellation tests should use latches to know the task has started and is holding the resource, then cancel and verify:

- The task observes the interruption or API cancellation mechanism.
- The task exits the usage region.
- `close()` is called per contract.
- The caller receives cancellation status.
- No other task uses the resource after it has closed.

If an API is designed to close a resource from a cancelling thread to unblock I/O, verify that behavior is supported by the specific resource type and avoid out-of-contract double close.

## 11. Verifying Shutdown and Lifecycle-Based Cleanup

Application-scoped resources are typically closed when the application stops. Shutdown tests must verify sequence and deadlines, especially when requests or tasks are active.

A typical sequence:

1. Stop accepting new work.
2. Stop issuing new leases from pools.
3. Wait for running work to finish within the allowed deadline.
4. Request cancellation of remaining work per policy.
5. Close component-owned resources.
6. Close pools, clients, and executors according to dependency relationships.
7. Record cleanup failures and remaining open resources.

Tests should verify that a shared dependency is not accidentally closed by a borrowing component. For example, a service receiving an `Executor` via constructor should not call `shutdown()` if it does not own that executor.

JVM shutdown hooks should only serve as a safeguard for certain process-exit scenarios. Do not use shutdown hooks to replace explicit lifecycle management of a framework or application. Hooks are also not guaranteed to run when a process is forcefully killed or a server loses power.

## 12. Closing Path Verification Checklist

Before reviewing or releasing a resource management API, use the following checklist:

### Normal Lifecycle

- [ ] Resources are closed when the block body completes.
- [ ] Resources are closed on `return`, `break`, or `continue`.
- [ ] Multiple resources are closed in reverse order of initialization.
- [ ] Previously opened resources are closed when initializing a subsequent resource fails.

### Exception Paths

- [ ] Exception from the block body remains primary when close also fails.
- [ ] Close failures are preserved in `getSuppressed()`.
- [ ] When the block body succeeds but close fails, the close failure is propagated.
- [ ] Failure closing one resource does not prevent closing remaining resources.
- [ ] No `finally` or catch block masks the original exception.

### Pools and Wrappers

- [ ] Closing a handle returns the resource to the proper owner/pool.
- [ ] The pool is not shut down when a borrower merely returns a lease.
- [ ] Resources are reset or evicted before being reissued.
- [ ] Active leases and physical resources are distinguished in assertions/metrics.

### Async and Shutdown

- [ ] Rejected tasks do not leave resources abandoned.
- [ ] Failed or cancelled tasks still clean up per contract.
- [ ] Resources remain alive throughout the task's entire usage window.
- [ ] Shutdown is time-bounded and closes in proper order.
- [ ] Injected dependencies are not closed by mistake if the component does not own them.

### Test Quality

- [ ] Observable fake resources track close count, order, and failures.
- [ ] Tests cover body errors, initialization errors, and close errors.
- [ ] Suppressed exceptions are asserted rather than checking only the primary exception.
- [ ] Multiple resources and race scenarios are tested when APIs support concurrency.
- [ ] Tests do not rely on `sleep()` or arbitrary timing.

## 13. Review and Cleanup Failure Investigation Workflow

When a resource leak or closing error is discovered, follow a verifiable sequence:

1. Identify the resource type and physical owner.
2. Locate where the resource is created or acquired.
3. List all exit paths from the usage scope: success, exception, timeout, rejection, cancellation, and shutdown.
4. Identify the corresponding release operation and closing order.
5. Check whether cleanup failures mask the primary exception or are ignored.
6. Write tests reproducing each critical path using fake resources or test doubles.
7. Verify effects at the owner layer: pool active count, descriptors, sockets, threads, or native memory.
8. Re-run tests and observe metrics across multiple acquire/use/release cycles.

If resource counts do not return to baseline, distinguish active resources, idle resources legitimately retained by a pool, and genuinely leaked unreferenced resources. Do not conclude a leak exists solely because process memory does not drop immediately; GC, allocators, and pools may retain memory regions for reuse.

## 14. Practical Principles

- Use `try-with-resources` for resources implementing `AutoCloseable` or `Closeable` with deterministic lifecycles.
- Declare resources in an order such that reverse closing satisfies dependency relationships.
- Test errors in the `try` body, errors during resource initialization, and errors inside `close()`.
- Preserve the primary exception and inspect suppressed exceptions when investigating cleanup failures.
- Avoid manual `finally` when try-with-resources is usable; if unavoidable, preserve the original exception.
- Distinguish `AutoCloseable` and `Closeable`, and explicitly document `close()` semantics.
- With pools, confirm closing a lease returns the resource to the pool without closing the physical owner.
- With async work, handle rejection, cancellation, timeouts, and shutdown so there is always a party responsible for cleanup.
- Use observable fake resources to test close count, order, state, and exceptions.
- Monitor cleanup effects at the system layer using active leases, pool metrics, file descriptors, sockets, threads, and native memory.

A resource closing path is reliable only when proven under both success and failure conditions. `try-with-resources` provides a strong foundation for this, while tests must verify closing order, primary exceptions, suppressed exceptions, and effects at the actual owner. When initialization, usage, error, and shutdown branches are all verified, applications reduce leak risks and become easier to investigate when cleanup encounters issues.
