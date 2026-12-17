# Designing Idempotent Close and Preventing Use-After-Close

## 1. Why Must Resource Closing Lifecycles Be Explicitly Designed?

Files, sockets, database connections, streams, channels, native buffers, and other runtime resources all have a start and end of usage. When work finishes, the application must release or return the resource to its manager. If the close operation lacks a clear contract, a repeated `close()` call can cause errors, an operation may continue using a closed resource, or two threads may race between usage and release.

In runtime resource management, a good lifecycle design must answer four questions:

1. Which component owns the resource and is responsible for closing it?
2. When does the resource transition from the active state to the closed state?
3. What happens if `close()` is called multiple times or from multiple threads?
4. How will an operation using the resource after close be detected and handled?

Two properties commonly needed are **idempotent close** and **use-after-close protection**. `close()` can be called repeatedly without releasing the resource a second time or corrupting state. Any operations invalid after closing must be consistently blocked.

## 2. Distinguishing Idempotent Close and Thread-Safe Close

A close operation is *idempotent* if calling it once or multiple times leaves the object in the same terminal state and subsequent calls cause no unintended side effects.

For example, closing a wrapper twice can be defined as:

```java
resource.close(); // Performs release
resource.close(); // Does not release a second time
```

Idempotence helps handle complex control paths: both the owning layer and calling layer might attempt to end the lifecycle, or an error branch might invoke close before a `finally` block runs. However, ownership must remain clear; idempotence is not an excuse for multiple components to arbitrarily manage the same resource.

**Thread-safe close** is a distinct property. It guarantees that multiple threads calling `close()` concurrently do not release the resource multiple times or corrupt state. A class may be idempotent when used by a single thread yet unsafe when multiple threads close concurrently.

Furthermore, **safety between usage operations and close operations** is a third requirement. Ensuring `close()` runs only once is not enough to prevent thread A from reading a resource while thread B closes it. If an object is used concurrently, the contract must specify whether close waits for running operations, cancels them, or rejects closing while active operations remain.

| Property | Question to answer | Common mechanism |
|---|---|---|
| Idempotent | Does calling close multiple times cause duplicate release? | State flag and check before closing |
| Thread-safe close | Do two threads calling close concurrently close only once? | `synchronized`, lock, or atomic state transition |
| Use-after-close protection | Are method calls after close blocked? | State check in every public operation |
| Use-close coordination | Can close run in the middle of an active operation? | Lock wrapping both operation and close, or lease/reference-count mechanism |

## 3. Defining the Lifecycle Contract and States

A simple model has two states:

- **OPEN:** the resource is still valid and operations are permitted.
- **CLOSED:** the resource has been closed; new usage operations are rejected.

For resources with lengthy or asynchronous close operations, it can be modeled more explicitly:

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> CLOSING: close begins
    CLOSING --> CLOSED: release completes
    CLOSING --> CLOSE_FAILED: release fails
    CLOSE_FAILED --> CLOSED: policy terminates after failure
    CLOSED --> CLOSED: repeated close
```

Before writing code, decide the meaning of a close failure. A common policy is: once closing begins, the object transitions to a state disallowing usage; if closing the underlying resource fails, the wrapper remains in the closed state and does not retry closing automatically. The error is returned to the caller for recording or handling. This policy prioritizes preventing use of a resource whose state is no longer certain.

Another design may allow retrying close after failure via the `CLOSE_FAILED` state. Choose this approach only when the API and underlying resource clearly define that retrying `close()` is safe. Never assume a failed close operation can always be retried: the first attempt may already have partially released the resource.

The contract should state clearly:

- Whether `close()` is idempotent.
- Whether it may be called concurrently from multiple threads.
- Whether close waits for currently running operations.
- Which exception is thrown on use after close.
- If closing the underlying resource fails, whether the object allows retry.
- Whether the object closes child resources or externally passed resources.

## 4. Preventing Use-After-Close

Every public method using the resource must check state before accessing the underlying resource. If already closed, the method must exit early with the exception specified in the contract.

Minimal example for a wrapper used only from a single thread or externally synchronized:

```java
public final class SimpleManagedResource implements AutoCloseable {
    private boolean closed;

    public void execute() {
        ensureOpen();
        // Perform operation on resource
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("Resource is closed");
        }
    }

    @Override
    public void close() {
        if (closed) {
            return;
        }

        closed = true;
        // Release resource exactly once
    }
}
```

This example demonstrates the state rule, yet is not safe when multiple threads access concurrently. If one thread reads `closed` while another thread updates it, lack of synchronization can prevent the reading thread from observing the updated state under the Java memory model. Furthermore, a usage operation can pass `ensureOpen()` right before another thread closes the resource.

### 4.1. Do not rely on a single AtomicBoolean check alone

`AtomicBoolean.compareAndSet(false, true)` is useful for allowing only one thread to win the right to execute the close action. However, it does not protect the entire usage operation:

```java
if (!closed.get()) {
    // Another thread can call close() right between these two lines.
    delegate.execute();
}
```

This is a time-of-check to time-of-use race condition. After checking that it is not closed, another thread can close the resource before `delegate.execute()` begins. An atomic flag protects flipping the flag, but does not automatically create mutual exclusion between usage and closing.

If the object is used only on a single thread, explicitly specify thread confinement and use a simple state flag. If multiple threads can use it, use a coordination mechanism spanning the entire duration the operation accesses the resource.

## 5. Java Example: Safe Closing With Multiple Concurrent Readers

The following example wraps an `InputStream`. Multiple threads may read concurrently per the wrapper's contract; `close()` acquires the write lock and therefore waits for active read operations holding the read lock to complete. After transitioning to the closed state, subsequent reads are rejected.

```java
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class ManagedInput implements AutoCloseable {
    private final InputStream delegate;
    private final ReentrantReadWriteLock lifecycleLock =
        new ReentrantReadWriteLock(true);
    private boolean closed;

    public ManagedInput(InputStream delegate) {
        this.delegate = Objects.requireNonNull(delegate);
    }

    public int read(byte[] buffer) throws IOException {
        Lock readLock = lifecycleLock.readLock();
        readLock.lock();
        try {
            ensureOpen();
            return delegate.read(buffer);
        } finally {
            readLock.unlock();
        }
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("Resource is closed");
        }
    }

    @Override
    public void close() throws IOException {
        Lock writeLock = lifecycleLock.writeLock();
        writeLock.lock();
        try {
            if (closed) {
                return;
            }

            // Prevent any new operations before closing delegate.
            closed = true;
            delegate.close();
        } finally {
            writeLock.unlock();
        }
    }
}
```

Key points in this example:

1. Every read operation holds the read lock from the state check until delegate access completes.
2. `close()` holds the write lock, so it waits for current readers to finish and blocks new readers from entering the protected region during closing.
3. `closed` is set to `true` before calling `delegate.close()`. If the delegate throws `IOException`, the wrapper still rejects further use.
4. Subsequent calls to `close()` observe `closed == true` and return without closing the delegate a second time.
5. A fair lock (`true`) helps prevent waiting writers from being continually bypassed by incoming readers, reducing the risk of close being delayed indefinitely by continuous readers.

This is a *single close attempt* policy: if `delegate.close()` fails, the caller receives the exception, while the wrapper does not retry closing automatically. That must be documented clearly in the contract. If the underlying resource requires retry upon close failure, a dedicated state model and retry rule are needed.

The example assumes `delegate` supports concurrent reads. Some streams or clients do not guarantee that; the wrapper must obey the underlying resource's contract. A long-blocking read operation also holds the read lock for a long time, making `close` wait. If bounded close duration is needed, the design must add timeouts or cancellation according to the underlying API's capabilities.

Do not call `close()` from the very thread holding the read lock inside a read operation or callback executed inside the protected region. `ReentrantReadWriteLock` does not support upgrading a read lock to a write lock this way, so the call can deadlock against itself. Finish the operation and release the read lock before closing.

Never return `delegate` directly to callers. If a caller keeps a raw reference and uses it outside the lock, all of the wrapper's lifecycle protections can be bypassed.

## 6. Closing Resources According to Ownership

Idempotent close makes repeated close calls less risky, yet does not replace an ownership model. Every resource needs an owner responsible for ending its lifecycle.

### 6.1. Owned resources and borrowed resources

- **Owned resource:** an object that created or received ownership of the resource. The owner is responsible for closing the resource when finished.
- **Borrowed resource:** an object that merely borrows or uses a resource owned by another component. It must not unilaterally close that resource.
- **Transferred ownership:** ownership is explicitly transferred to another component; after transfer, the previous party stops closing or using the resource.

For instance, a repository receiving a shared `DataSource` usually only borrows it. The repository can acquire connections, call `connection.close()` when done to return connections to the pool, yet must not close `DataSource` if the lifecycle of `DataSource` belongs to the application. Conversely, if a component creates `DataSource` itself and is designated its owner, that component must close the pool when stopping.

With connection pools, `Connection.close()` usually returns the lease to the pool. It does not necessarily close the physical socket. Distinguish the lifecycle of the connection handle borrowed by a request from the lifecycle of the pool and physical connections managed by the pool.

### 6.2. Rules when wrapping resources

A wrapper must declare clearly whether it owns or only borrows its delegate:

- If the wrapper owns the delegate, `wrapper.close()` closes the delegate.
- If the wrapper only borrows the delegate, `wrapper.close()` closes only the wrapper's internal state and resources; it does not close the delegate.
- If ownership is transferred into the wrapper, the construction API must make the ownership transfer explicit.
- Do not both close the delegate directly at the caller and close the delegate through the wrapper, unless the underlying resource contract allows it and closing is genuinely idempotent.

One naming approach that reduces ambiguity is separating ownership-taking factories from borrowing factories, such as `wrapOwned(input)` and `wrapBorrowed(input)`. If a project does not use such names, convey the same meaning in API documentation.

## 7. Closing Child Resources and Handling Multiple Errors

A composite object may own multiple child resources—for example, a client owning a connection manager and a scheduler. When closing, release in reverse order of creation or dependency: resources created later and depending on other resources close first.

If closing one child resource fails, remaining child resources must still be attempted. Do not let the first exception leave subsequent resources forgotten.

`try-with-resources` automatically closes resources in reverse order of declaration. If the block body has thrown an exception and `close()` also throws an exception, the closing exception is recorded as a suppressed exception on the primary exception. This preserves the original cause while retaining release error details.

Example:

```java
try (InputStream input = openInput();
     OutputStream output = openOutput()) {
    copy(input, output);
}
// output is closed first, then input.
```

For child resources stored in fields of a composite object, apply the same principle: mark the parent object as no longer allowing new operations, then sequentially close every child resource in the appropriate order. Capture the first error and attach subsequent closing errors via `addSuppressed()`; finally rethrow the representative error if the contract permits throwing exceptions.

Never silently ignore closing errors. If an API chooses to log instead of throwing, ensure logs include sufficient context and callers know release may be incomplete.

## 8. Using try-with-resources Properly

Java provides `AutoCloseable` so resources are closed automatically upon leaving the `try` scope:

```java
try (ManagedInput input = new ManagedInput(openStream())) {
    byte[] buffer = new byte[8192];
    int count;

    while ((count = input.read(buffer)) >= 0) {
        process(buffer, count);
    }
}
```

`try-with-resources` makes the release path explicit and still calls `close()` when the body exits via exception or `return`. It does not automatically make every `AutoCloseable` implementation idempotent or thread-safe. That remains the responsibility of the specific contract and implementation.

In Java, `Closeable` specifies that calling `close()` on an already closed stream has no effect; `AutoCloseable` is broader and does not impose the same idempotence guarantee on every resource type. When writing new abstractions, document their behavior explicitly rather than inferring from the interface name.

Avoid manually calling `close()` inside the `try` body and then continuing to use the resource. If early termination is needed, close and exit the scope; any operations after the close point must be treated as invalid.

## 9. Lifecycle in Asynchronous Tasks

A resource may be borrowed during a request and then used by callbacks or background tasks. In that case, request completion does not mean the background task has finished. Closing the resource as soon as the request ends can expose the background task to use-after-close.

Useful rules:

- Pass a resource to a background task only when ownership or a lease is explicitly transferred.
- If the background task only borrows the resource, the owner must keep the resource open until the task completes.
- When cancellation occurs, stop work per the executor or library contract and release the lease exactly once.
- Never assume `Future.cancel()` always stops I/O or releases all resources immediately.
- When the application shuts down, stop accepting new work, wait for or cancel running work within a deadline, and only then close dependencies they rely on.

If multiple tasks need to use a shared resource while external close is possible, a lease or reference-counting mechanism is required. Each task acquires a lease before use and returns the lease upon completion; the owner closes the resource only after stopping new leases and seeing active lease count drop to 0. This mechanism is more complex than a simple lock and requires thorough verification of exception, cancellation, and timeout paths to prevent lease leaks.

## 10. Anti-Patterns That Cause Lifecycle Bugs

### 10.1. Setting the flag only after closing

```java
delegate.close();
closed = true;
```

If `delegate.close()` throws an exception, the flag is not updated. A subsequent call may close a resource in an undefined state again. If choosing a single close attempt policy, transition state to closed before invoking the delegate.

### 10.2. Setting a flag without protecting usage operations

A volatile or atomic flag lets threads see the updated state, yet leaves a gap between checking and accessing. A lock or lease must wrap the entire operation to coordinate with `close`.

### 10.3. Closing borrowed resources as well

A component closing a shared `DataSource`, executor, or client can break other components. Separate ownership from usage rights.

### 10.4. Swallowing exceptions when closing

```java
try {
    delegate.close();
} catch (Exception ignored) {
    // Completely ignored
}
```

Swallowing errors hides signals that file descriptors, sockets, or native resources may remain unreleased. Rethrow, attach suppressed exceptions, or log with context per contract.

### 10.5. Returning raw references externally

If a wrapper exposes a getter returning the underlying resource directly, callers can access it after the wrapper has closed or close the resource before its owner does. Prefer exposing required operations through the wrapper so lifecycle guards always remain in effect.

### 10.6. Relying on the garbage collector to close resources

The garbage collector manages heap memory, not deterministic closing timing for sockets, files, or connections. `Cleaner`/finalization may assist as fallback reclamation in some cases, but does not replace explicit, deterministic `close()`.

## 11. Testing Close Contracts and Use-After-Close

Tests should focus on observable behavior of the resource-managing class:

| Scenario | Outcome to verify |
|---|---|
| Call close once | Delegate is closed per policy |
| Call close multiple times sequentially | Delegate is not closed redundantly outside contract |
| Multiple threads call close concurrently | Only one actual release occurs |
| Call methods after close | Expected documented exception is thrown; delegate is not accessed |
| Close while operation is running | Complies with policy: waits, cancels, or rejects in a controlled manner |
| Delegate.close() throws error | State and retry capability match contract |
| First child resource close fails | Remaining child resources are still attempted |
| Wrapper borrowing delegate | Closing wrapper does not close caller's resource |
| Background async task still running | Resource is not closed before lease or task finishes |

For concurrency tests, use latches or barriers to trigger exact contention timing rather than relying on `sleep`. Fake delegates recording `close()` counts and post-close access counts can be used. Tests must verify both returned status and actual effects on the underlying resource.

## 12. Pre-Release Design Checklist

- Clearly identify the owner and parties that only borrow the resource.
- Document valid states and the exception thrown on use-after-close.
- Specify whether `close()` is idempotent and thread-safe.
- Coordinate running operations with close; do not rely on a single atomic flag alone.
- Choose a policy when underlying close fails: single termination or controlled retry.
- Close child resources in appropriate order and preserve secondary errors.
- Do not expose raw handles that bypass lifecycle guards.
- Handle cancellation and shutdown before closing shared resources.
- Test repeated close, concurrent close, use-after-close, and release failures.

Designing idempotent close and blocking use-after-close makes resource lifecycles predictable. When ownership, state, and concurrency policies are explicitly defined, applications reduce risks of duplicate releases, invalid resource accesses, leaks, and cascading failures during shutdown or exception handling.
