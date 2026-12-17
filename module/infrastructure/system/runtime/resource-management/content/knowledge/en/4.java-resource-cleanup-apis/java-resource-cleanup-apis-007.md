# Designing Resource Management Classes with Explicit Lifecycle States

A resource management class in Java must clearly express what state the resource is in, which operations are allowed at that moment, and who is responsible for terminating the lifecycle. If state is only implied via a null variable or by calling close in multiple places, the application easily suffers from use-after-close bugs, double releases, leaks on partial initialization, or shutting down while other tasks are still using the resource.

Lifecycle management is a core part of runtime resource management. The scope can be a FileChannel, socket, connection pool, thread pool, direct buffer, cache, or a component aggregating multiple resources. A clear design helps the application allocate and reclaim on time, enforce timeouts, bound load, monitor JVM/container metrics, and handle stalls or leaks.

This lesson focuses on designing resource management classes with explicit state: state models, API contracts, safe initialization, controlled closing, concurrency handling, multi-resource cleanup, and operational error observability.

## Learning Objectives

After this lesson, learners will be able to:

- Identify the lifecycle states of a resource manager and valid state transitions.
- Design factories or start methods so partially initialized objects are never exposed.
- Validate state before performing operations and define behavior when APIs are called at the wrong time.
- Implement safe close, idempotent per contract, with cleanup error handling.
- Protect resources when multiple threads use them concurrently or when shutdown happens concurrently.
- Reclaim multiple resources in reverse order of allocation while preserving exceptions.
- Test lifecycles across success, failure, timeout, cancellation, and shutdown paths.

## 1. Why Does a Resource Management Class Need Explicit State?

A resource manager usually does more than hold a reference to a Java object. It may:

- Open a file or socket and hold the handle throughout its active lifetime.
- Create a connection pool, thread pool, or buffer pool.
- Allocate direct memory or native resources.
- Coordinate multiple tasks sharing a single resource.
- Reject new operations while shutting down.
- Close child resources in the proper order.
- Record initialization errors, operational errors, and release errors.

For example, a socket manager might receive a send command before the socket is connected, or another thread might call close while a write operation is still running. If the class does not define states and state transition rules, outcomes depend on thread execution order and are often hard to reproduce.

A well-designed class must answer four questions:

1. Is the resource ready to be used?
2. Is accepting new operations allowed?
3. Are any operations currently using the resource when close is called?
4. If initialization or release fails, can the object still be used or must it transition to an error state?

State is part of the API contract. It is not merely for logging. Each state must map to allowed operations, rejected operations, and specific cleanup responsibilities.

## 2. Lifecycle State Model

A common model for a resource manager consists of these states:

| State | Meaning | Allowed Operations |
|---|---|---|
| NEW | Object has been created but resources are not yet opened | Call start/open, or close if the design permits closing before opening |
| OPENING | Allocating and configuring resources | Only the initializing thread performs internal work |
| OPEN | Resources are ready | Perform operations supported by the class |
| CLOSING | Stopping new work acceptance and reclaiming resources | Reject new operations; only cleanup continues |
| CLOSED | Successfully closed | Only allow state queries or post-close operations specified in docs |
| FAILED | Initialization or cleanup failed; usage state is no longer reliable | Reject usage; requires a clear error-handling policy |

Not every class needs all six states. A wrapper created from an already-open FileChannel may only need OPEN, CLOSING, CLOSED, and FAILED. A service with a separate start method may need NEW and OPENING. Only add a state when it represents a phase with distinct behavior.

A reference state transition diagram:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> OPENING: start
    OPENING --> OPEN: allocation succeeds
    OPENING --> FAILED: allocation fails
    NEW --> CLOSED: close before start
    OPEN --> CLOSING: close
    CLOSING --> CLOSED: cleanup succeeds
    CLOSING --> FAILED: cleanup fails
    OPEN --> FAILED: fatal error per contract
    CLOSED --> [*]
    FAILED --> [*]
~~~

State transitions should be defined before writing code:

- NEW transitions to OPENING only once if the class does not support restart.
- OPENING transitions to OPEN only after all required resources are created and configured successfully.
- OPEN transitions to CLOSING when shutdown starts.
- CLOSING transitions to CLOSED when cleanup completes.
- If initialization or cleanup fails, transition to FAILED and retain error details for diagnosis.
- CLOSED is a terminal state. To reopen resources, typically create a new instance.

Distinguish an operation error from a lifecycle error. A query failing due to invalid data does not necessarily move the resource manager to FAILED. Only transition state when an error renders the resource unsafe to continue using or prevents the class from upholding its contract. If an error affects only a single request, report the error on that request and keep the state OPEN if the resource remains valid.

### States and Invariants

Each state should have clear invariants:

- OPEN: all required resources are allocated; required configurations are complete; the class can accept operations.
- CLOSING: no new operations are accepted; already-accepted operations are completing or being cancelled per policy.
- CLOSED: resources have been released or returned to their respective owners; no valid usage rights remain.
- FAILED: the class rejects business operations; original and cleanup errors are saved for observability.
- NEW: no usable handles have been exposed and no child resources have been left unmanaged.

Invariants make code reviews easier. Whenever a method changes state, verify that it preserves all invariants, even when exceptions occur.

## 3. Defining the Class Contract Before Implementation

Before writing a resource manager, determine:

**Ownership:** does the class create and own the resource, or receive a borrowed resource from the caller? If the class receives ownership, its close must terminate the resource's lifecycle. If it only borrows, its close must not close the resource owned by the caller.

**Readiness timing:** does the constructor return an already OPEN object, or must the caller invoke start? For resources requiring multi-step initialization, a factory method usually makes it easier to ensure the object is only returned after initialization succeeds.

**Restartability:** can the object be restarted after close? If not, document a single-use lifecycle. Avoid silently reusing a CLOSED instance.

**Repeated close behavior:** is a second close a no-op, an error, or a status report? For most classes implementing AutoCloseable, an idempotent close is easier to use, but define clearly how to handle the case where the first close failed.

**Concurrency:** may multiple threads call concurrently? Does close wait for in-flight operations? Can operations blocked on I/O be cancelled? A thread-safe resource does not automatically make the entire wrapper thread-safe.

**Cleanup errors:** if closing one child resource fails, does the class continue closing remaining resources? How are the first error and subsequent errors reported?

**Shutdown:** when does the class stop accepting new work, how long does it wait at most, and how does it handle remaining tasks?

These decisions must be consistent across code, API documentation, and how other components use the class.

## 4. Safe Initialization and Avoiding Exposing Incomplete Objects

A constructor may allocate multiple resources. If the third step fails after the first two resources are open, the first two resources must be released. If the object has already been registered in a registry or shared with another thread before initialization completes, consumers can observe an incomplete state.

Two common organizational patterns:

- Use a factory method to allocate all resources into local variables, creating and returning the manager only after every required step succeeds.
- Use NEW/OPENING/OPEN if the component needs a separate start lifecycle; do not allow consumers to invoke business operations before the OPEN state.

Example of a factory opening two files and creating the manager only after both are ready:

~~~java
public final class FilePair implements AutoCloseable {
    private final FileChannel data;
    private final FileChannel index;
    private enum State { OPEN, CLOSING, CLOSED, FAILED }
    private State state = State.OPEN;
    private IOException closeFailure;

    private FilePair(FileChannel data, FileChannel index) {
        this.data = data;
        this.index = index;
    }

    public static FilePair open(Path dataPath, Path indexPath)
            throws IOException {
        FileChannel data = FileChannel.open(
            dataPath, StandardOpenOption.READ);

        FileChannel index = null;
        try {
            index = FileChannel.open(indexPath, StandardOpenOption.READ);
            return new FilePair(data, index);
        } catch (IOException | RuntimeException failure) {
            if (index != null) {
                try {
                    index.close();
                } catch (IOException cleanupFailure) {
                    failure.addSuppressed(cleanupFailure);
                }
            }
            try {
                data.close();
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
            throw failure;
        }
    }

    @Override
    public synchronized void close() throws IOException {
        if (state == State.CLOSED) {
            return;
        }
        if (state == State.FAILED) {
            throw new IOException("Previous cleanup failed", closeFailure);
        }
        state = State.CLOSING;

        IOException failure = null;
        try {
            index.close();
        } catch (IOException exception) {
            failure = exception;
        }

        try {
            data.close();
        } catch (IOException exception) {
            if (failure == null) {
                failure = exception;
            } else {
                failure.addSuppressed(exception);
            }
        }

        if (failure != null) {
            closeFailure = failure;
            state = State.FAILED;
            throw failure;
        }
        state = State.CLOSED;
    }
}
~~~

The example illustrates three principles. First, the manager is created only after both channels open successfully. Second, if opening index fails, the previously opened data channel is still closed and cleanup errors are attached to the initialization error via addSuppressed. Third, close transitions state to CLOSING before cleaning up, transitions to CLOSED only when both channels close successfully, and transitions to FAILED if an error occurs.

In production code, also consider serious errors like Error and the corresponding cleanup policy. Do not catch every Throwable and continue running the application normally. If initialization fails, the caller must receive the original error; cleanup errors must be retained for investigation.

If resources are opened in a constructor, ensure the constructor leaves no allocated resources behind when throwing an exception. Factory methods usually make rollback clearer because each acquire step has a corresponding cleanup point.

## 5. Checking State Before Operating

A business method should only run when the manager is in an allowed state. Checking must occur atomically/synchronized with the operation to prevent a race where thread A checks OPEN, thread B closes the resource, and then thread A continues using a closed handle.

Simple wrapper example for FileChannel:

~~~java
public final class ManagedFile implements AutoCloseable {
    public enum State {
        OPEN, CLOSING, CLOSED, FAILED
    }

    private final FileChannel channel;
    private State state = State.OPEN;
    private IOException closeFailure;

    private ManagedFile(FileChannel channel) {
        this.channel = channel;
    }

    public static ManagedFile open(Path path) throws IOException {
        FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ);
        return new ManagedFile(channel);
    }

    public synchronized int read(ByteBuffer destination)
            throws IOException {
        ensureOpen();
        return channel.read(destination);
    }

    private void ensureOpen() throws ClosedChannelException {
        if (state != State.OPEN) {
            throw new ClosedChannelException();
        }
    }

    public synchronized State state() {
        return state;
    }

    @Override
    public synchronized void close() throws IOException {
        if (state == State.CLOSED) {
            return;
        }
        if (state == State.FAILED) {
            throw new IOException(
                "Resource cleanup previously failed", closeFailure);
        }

        state = State.CLOSING;
        try {
            channel.close();
            state = State.CLOSED;
        } catch (IOException exception) {
            closeFailure = exception;
            state = State.FAILED;
            throw exception;
        }
    }
}
~~~

In the example, read and close both synchronize on the same instance. Therefore close waits for an in-flight read holding the monitor to finish; once close changes the state, new read operations see a state other than OPEN and are rejected. Calling close again after successful closure is a no-op.

This is a simple design suitable when operations are short or must be serialized. Because read holds the monitor throughout I/O, multiple concurrent reading threads are also serialized. If I/O can take a long time or requires parallel processing, use an appropriate concurrency coordination mechanism instead of expanding synchronized arbitrarily.

In the example, if close throws IOException, state transitions to FAILED. A subsequent close reports that the previous cleanup failed; the class does not assume it can retry close again. Some APIs have idempotent close and allow retries, but that decision must be based on the specific resource's contract.

## 6. Idempotent Close and the Meaning of the CLOSED State

Idempotent means calling an operation multiple times has the same final effect as calling it once. With AutoCloseable, an idempotent close usually helps callers write safe cleanup across multiple exit paths:

~~~java
try (ManagedFile file = ManagedFile.open(path)) {
    process(file);
}
~~~

If code has another cleanup path that also calls close, idempotent close avoids duplicate releases when the first call succeeded. However, distinguish:

- First close succeeds: state transitions to CLOSED.
- First close fails: state must reflect incomplete cleanup or uncertain outcome.
- Close called while CLOSING: calling thread must wait, return per contract, or receive a closing status.
- Close called after CLOSED: usually a no-op.
- Close called after FAILED: only retry if the resource API allows it and the class explicitly designed a retry mechanism.

Do not set state = CLOSED before cleanup actually completes if CLOSED is defined as the resource having been successfully released. If new operations must be blocked immediately, use CLOSING first, then transition to CLOSED only when cleanup finishes.

Wrapper idempotency also does not automatically make every cleanup operation safe. For example, returning the same buffer to a pool twice can cause the pool to lease the same buffer to two borrowers. The wrapper must control lease state so release occurs strictly once.

## 7. Managing Concurrency Between Operations and Close

This is the most critical part when a resource manager is used from multiple threads. Three questions must be resolved:

1. Is close allowed to start while an operation is running?
2. Are new operations allowed to start after close has been requested?
3. Does close wait for current operations to finish or actively cancel them?

For resources with short operations, synchronized may suffice. For multiple parallel read operations and an exclusive close operation, `ReentrantReadWriteLock` can be used:

- Each operation using the resource acquires the read lock, checks the OPEN state, and performs the operation.
- close acquires the write lock; the write lock is granted only after active readers release their locks.
- Once the write lock is granted, close transitions state to CLOSING, closes the resource, and then transitions to CLOSED or FAILED.
- Using a fair lock can reduce the chance of new readers continually barging ahead of a waiting writer.

Coordination skeleton example:

~~~java
private final ReentrantReadWriteLock lifecycleLock =
    new ReentrantReadWriteLock(true);

private volatile State state = State.OPEN;

public <T> T use(ResourceOperation<T> operation) throws IOException {
    Lock readLock = lifecycleLock.readLock();
    readLock.lock();
    try {
        if (state != State.OPEN) {
            throw new ClosedChannelException();
        }
        return operation.run(channel);
    } finally {
        readLock.unlock();
    }
}

@Override
public void close() throws IOException {
    Lock writeLock = lifecycleLock.writeLock();
    writeLock.lock();
    try {
        if (state == State.CLOSED) {
            return;
        }
        if (state == State.FAILED) {
            throw new IOException("Previous cleanup failed", closeFailure);
        }

        state = State.CLOSING;
        try {
            channel.close();
            state = State.CLOSED;
        } catch (IOException exception) {
            closeFailure = exception;
            state = State.FAILED;
            throw exception;
        }
    } finally {
        writeLock.unlock();
    }
}
~~~

ResourceOperation is a functional interface defined by the class that receives the channel and may throw IOException. This is an illustrative skeleton; complete code must define the interface type, channel field, and appropriate error-handling rules.

A fair lock helps prevent a waiting writer from being continuously bypassed by new readers during normal usage. close still waits for operations holding the read lock to finish. If an operation gets stuck indefinitely, close can also wait indefinitely; therefore I/O needs timeouts, cancellation, or a socket-closing mechanism to wake up waiting operations.

Callbacks passed into use must not retain the channel for use after the callback ends, must not close the channel themselves, and should not call close on the same manager while holding the read lock. Calling close inside the callback can cause a deadlock by attempting to upgrade a read lock to a write lock. If cancelling the current operation is needed, design a separate cancellation API rather than upgrading the lock.

## 8. Stopping New Work Acceptance and Controlled Shutdown

A shared resource manager often needs more than a single close command. The shutdown sequence should be designed as a protocol:

1. Transition state to CLOSING to reject new requests.
2. Stop accepting or registering new tasks.
3. Wait for already-accepted operations to complete within a defined time window.
4. Request cancellation of remaining tasks once the deadline expires.
5. Close dependent resources in reverse order of initialization.
6. Record cleanup errors and transition to CLOSED or FAILED.

For example, a service owns an executor and a connection pool. During shutdown, the service should stop submitting tasks, drain workers, and only then close the pool if tasks might still need the database. Closing the pool before workers finish can cause running tasks to fail because connections become unavailable.

Do not hold a global lock while waiting indefinitely. Have a timeout for draining and rules when the timeout expires. Threads performing I/O must respond to interrupts or cancellation tokens. For sockets, close can be used to wake up blocked I/O operations if the API contract specifies so.

A JVM shutdown hook does not replace a lifecycle manager. Hooks are only a fallback when the process begins terminating; the application should still have an explicit shutdown sequence orchestrated by the framework or component.

## 9. Managing Multiple Child Resources in One Class

A resource manager may own multiple resources: channels, buffer pools, executors, timers, or clients connected to other services. It needs a consistent cleanup ordering rule.

If resource B depends on A, B must usually be closed before A. For example, workers need a connection pool to complete work, so the executor must be drained/shut down before the pool is closed. If a wrapper opens multiple resources in order A then B, cleanup usually follows order B then A.

Try-with-resources closes resources in reverse order of declaration:

~~~java
try (FileChannel data = FileChannel.open(dataPath);
     FileChannel index = FileChannel.open(indexPath)) {
    rebuildIndex(data, index);
}
~~~

index is closed before data. If closing one resource raises an exception, Java continues closing remaining resources and preserves additional closing errors as suppressed exceptions.

When implementing close manually for multiple resources, maintain the same property: attempt to close every resource, keep the first error as the primary error, and attach subsequent errors via addSuppressed.

~~~java
@Override
public void close() throws IOException {
    IOException failure = null;

    try {
        index.close();
    } catch (IOException exception) {
        failure = exception;
    }

    try {
        data.close();
    } catch (IOException exception) {
        if (failure == null) {
            failure = exception;
        } else {
            failure.addSuppressed(exception);
        }
    }

    if (failure != null) {
        throw failure;
    }
}
~~~

The snippet assumes the manager owns both index and data, and close on each resource can be called in this order. In real code, add state and synchronization to ensure close executes only once per contract. Do not ignore cleanup errors just because another resource already failed to close.

## 10. Resource Scopes and Registry Cleanup

When a component must manage a dynamic number of child resources at runtime, a scope or registry can be used. The scope takes ownership of each registered resource and closes them when the scope ends.

The contract must state clearly:

- A successful add is the moment the scope takes ownership.
- If the scope is already closed, add is rejected and the caller retains ownership of the passed resource.
- close runs only once.
- Resources are closed in reverse order of registration.
- One close failure does not prevent remaining resources from being cleaned up.
- The first error is thrown; subsequent errors are attached as suppressed exceptions.

Simple implementation example:

~~~java
public final class ResourceScope implements AutoCloseable {
    private final List<AutoCloseable> resources = new ArrayList<>();
    private boolean closed;

    public synchronized <T extends AutoCloseable> T add(T resource) {
        if (closed) {
            throw new IllegalStateException("Scope is closed");
        }
        resources.add(resource);
        return resource;
    }

    @Override
    public void close() throws Exception {
        List<AutoCloseable> toClose;

        synchronized (this) {
            if (closed) {
                return;
            }
            closed = true;
            toClose = new ArrayList<>(resources);
            resources.clear();
        }

        Exception failure = null;
        for (int i = toClose.size() - 1; i >= 0; i--) {
            try {
                toClose.get(i).close();
            } catch (Exception exception) {
                if (failure == null) {
                    failure = exception;
                } else {
                    failure.addSuppressed(exception);
                }
            }
        }

        if (failure != null) {
            throw failure;
        }
    }
}
~~~

Taking a snapshot under synchronized and closing outside the monitor avoids calling arbitrary cleanup code while holding the scope's monitor. Once close marks closed, new adds are rejected. Callers must close the resource themselves if add fails because ownership was not transferred.

This is an educational example; if a scope is used widely across a system, clearly define policies for Errors, concurrent closing, resources registering other resources during cleanup, and deadline-based cancellation. Do not treat a simple registry as a replacement for an application-wide lifecycle manager.

## 11. Timeouts, Cancellation, and Cleanup Failures

Timeouts and cancellation must coordinate with lifecycle states. When a manager transitions to CLOSING, it must stop accepting new operations. Already-accepted operations may:

- Complete normally during the drain window.
- Be cancelled by a deadline.
- Be interrupted by an interrupt.
- Be woken up by closing a socket or channel.
- Fail because a dependency has shut down.

Not every API supports instant cancellation. Future.cancel(true) only requests an interrupt; running code must check interrupts or call responsive I/O APIs. Closing a resource while another thread is using it can be a valid cancellation approach for some APIs, but must rely on the contract and handle resulting exceptions in consumers.

Several principles:

- Set an overall deadline for a request or task, then allocate timeouts to sub-operations.
- Do not return a connection or buffer to a pool until the using operation has genuinely ended.
- Do not mark CLOSED while consumers are still permitted access.
- When cleanup fails, save the original error, related resource, and final state.
- Do not retry close blindly; verify whether the API guarantees idempotent close.
- Separate business errors from lifecycle errors so a recoverable request error does not shut down the manager.

If initialization fails partway through, clean up already-created resources in reverse order. If cleanup also fails, the initialization error remains the primary error and cleanup errors are attached. This lets operators see both the initial cause and the incomplete rollback.

## 12. Applying to Each Runtime Resource Group

| Resource Group | States/Lifecycle to Manage | Manager Responsibility |
|---|---|---|
| CPU and tasks | Accepting, saturated, draining, stopped | Limit concurrency, reject or apply backpressure, manage task deadlines |
| Heap objects | Created, reachable, evicted/unreferenced | Bound caches, detach listeners, avoid unintended reference retention |
| Off-heap buffers | Available, leased, in-use, returned, destroyed | Issue leases, enforce single release, disallow use after return |
| Thread pools | Running, shutting down, terminated | Stop accepting tasks, drain, cancel on deadline, and await workers |
| Files | Open, closing, closed, failed | Close handles on every exit path, prevent read/write after close |
| Sockets | Bound/connected, active, closing, closed | Manage accept/read/write, timeouts, and shutdown |
| Connection pools | Starting, ready, draining, closed, failed | Manage physical connections, leases, acquisition timeouts, and pending requests |
| Buffer pools | Initializing, ready, draining, closed | Track idle/borrowed buffers and handle abandoned leases |

CPU is not an object to call close on; CPU managers are typically executors or admission controllers. Heap objects do not necessarily require close either, but components managing caches or listeners still need states and dereferencing rules. A general lifecycle model must be adapted to the traits of each resource type.

## 13. Metrics and Logs for Lifecycle States

Internal state is only useful if operators can observe it. Expose appropriate metrics or logs:

- Current state of the manager: OPEN, CLOSING, CLOSED, or FAILED.
- Start time, shutdown start time, and cleanup duration.
- Active operation count and operations rejected while CLOSING.
- Child resources opened, in use, waiting, and closed.
- Close count, cleanup failure count, and exception types.
- Queue depth, rejected tasks, pool active/idle/pending counts, and acquisition time.
- Heap, direct memory, native memory, process RSS, and container memory.
- Drain duration and remaining tasks at deadline expiration.

Avoid creating metric labels with unique values per resource ID because cardinality can grow unbounded. Use resource type, component, state, and outcome as labels; identifying details can belong in sampled logs.

When a manager enters FAILED, logs should include component, resource type, previous transition, failed transition, and original exception. Avoid logging credentials, file contents, tokens, or sensitive data in cleanup logs.

## 14. Testing Lifecycle Management Classes

Tests must verify behavior by state and state transition order, not merely verify that a single close call succeeded.

| Scenario | Expected Outcome |
|---|---|
| Successful initialization | State transitions to OPEN and valid operations work |
| Mid-step initialization failure | Acquired resources are cleaned up; manager is never exposed as OPEN |
| Operation called before OPEN | Rejected with exception or result per contract |
| Single close call | Resources are cleaned up and state becomes CLOSED |
| Multiple close calls after success | No duplicate release; outcome matches idempotent contract |
| Concurrent operation and close | No new operations after closing; accepted operations follow policy |
| One child resource close fails | Remaining resources are still cleaned up; secondary errors are preserved |
| Drain timeout | Remaining tasks are cancelled or reported per policy; manager does not falsely report CLOSED |
| Task rejected on submit | Resource ownership remains with caller or is cleaned up per contract |
| Repeated shutdown | Does not corrupt closed state |

Use fake resources or mocks that record open/close counts and allow intentionally throwing exceptions. For concurrency tests, use latches/barriers to control ordering: one operation holds the resource, another thread calls close, then confirm close finishes only after the operation is allowed to end. Avoid sleep-based tests because thread scheduling timing is unstable.

Several key assertions:

- close is called strictly the expected number of times per contract.
- State never skips across an invalid transition.
- No business operations execute after CLOSED or FAILED.
- Initialization errors remain primary when cleanup raises secondary errors.
- No child resources are skipped if one close fails.
- After shutdown, active tasks, connections, and borrowed buffers return to expected levels.

## 15. Design Checklist

- [ ] The class clearly distinguishes resources it owns from resources it only borrows.
- [ ] States are defined via an enum or equivalent model.
- [ ] Every state transition has explicit conditions and behaviors.
- [ ] OPEN is published only after all required resources are ready.
- [ ] Failed initialization rolls back already-allocated resources.
- [ ] APIs reject operations in invalid states.
- [ ] close has an explicit contract for repeated calls, failures, and retries.
- [ ] Synchronization protects usage operations and close from race conditions.
- [ ] Shutdown stops new work acceptance, drains/cancels, and closes in dependency order.
- [ ] Multi-resource cleanup preserves the primary error and suppressed exceptions.
- [ ] Metrics expose state, in-flight operation counts, and cleanup duration.
- [ ] Tests cover success, failure, timeout, cancellation, and concurrent calls.

## Conclusion

A well-designed resource management class models its lifecycle with explicit states, upholds invariants in every state, and controls every acquire, use, transfer, and release point. Factory methods or controlled start prevent exposing unready objects. close must block new operations, handle in-flight operations, reclaim all child resources, and report cleanup errors completely.

When the class is used concurrently, state must be synchronized with actual operations; during shutdown, stop accepting new work, drain or cancel by deadline, and only then close dependent resources. Combining clear API contracts, explicit states, safe cleanup, metrics, and transition-based tests makes resource lifecycles predictable and operationally stable.
