# Resource Ownership in Call Chains and Across Thread Handoffs

A resource such as a file handle, socket, database connection, lock, direct buffer, native allocation, or memory segment often has a lifetime longer than a single Java statement. Without clearly defining who is responsible for closing the resource, an application can leak file descriptors, hold connections too long, free memory while users remain active, or close a resource while another thread is operating on it.

**Resource ownership** is the contract defining which component is responsible for managing a resource's entire lifecycle: creating or receiving ownership, deciding when to stop using it, coordinating with other users, and closing/releasing it exactly once. Other components may only borrow usage rights without having authority to close the resource.

This contract must be explicit in both patterns:

- **Synchronous call chains:** a method receives a resource, uses it within the scope of the call, and returns a result.
- **Asynchronous handoffs:** a method sends a resource to an executor, callback, queue, or another thread, and the originating method may return before usage completes.

This lesson belongs to the **Resource Lifecycle** chapter of the `RUNTIME_JVM_RUNTIME` module. The content focuses on identifying the owner, distinguishing an owner from a borrower, safely transferring ownership between components/threads, and handling races between usage, cancellation, and close.

## 1. Resources and Lifecycles Differ from Ordinary Java Objects

### 1.1 Resources Can Hold State That GC Does Not Fully Manage

A Java object may be a wrapper for an off-heap resource or an operating-system-managed resource:

- `FileInputStream` holds a file descriptor or handle.
- `Socket` holds an endpoint and connection state.
- JDBC `Connection` holds a session to a database.
- `DirectByteBuffer` holds a native memory region.
- `MemorySegment` can represent a native memory region or file mapping.
- A JNI wrapper holds a pointer to a structure allocated by a native library.
- An `Executor` holds threads and a queue.
- `Lock`/`Condition` holds synchronization state and can block progress.

The garbage collector tracks Java object reachability. It cannot infer the business-appropriate moment to close a socket, return a connection to a pool, or flush file data. An unreachable wrapper may become eligible for cleanup, but cleanup timing is not guaranteed to be immediate and does not replace a resource-closing protocol.

### 1.2 Three Lifecycles to Distinguish

| Lifecycle | Question |
|---|---|
| Object lifetime | How long does the Java object remain reachable on the heap? |
| Resource lifetime | How long is the file/socket/native memory/connection held? |
| Operation lifetime | Which work is currently using the resource, and when does that work actually end? |

These three lifecycles are related but not identical. For example, a method creates a buffer and submits an asynchronous write. The method returns and the local variable disappears, yet native I/O may still be reading the backing memory. If the resource is closed or returned to a pool too early, the in-flight operation will access invalid memory.

### 1.3 Ownership Is a Contract, Not Just a Reference

Holding a reference to an object does not imply owning the resource. One component may hold a reference solely to read data, while another component is responsible for closing it.

A good ownership contract answers:

1. Who creates or initially receives ownership?
2. Which component is allowed to close?
3. Which components are only permitted to borrow?
4. How long does the borrow last?
5. If transferred to another thread, when does usage start and end?
6. Who coordinates cancellation, timeouts, and shutdown?
7. Is close idempotent, and how are close errors handled?

## 2. Single Owner, Borrowers, and Shared Ownership

### 2.1 Single Owner

The easiest model to control is a single owner responsible for closing the resource. The owner may allow borrowers to use it within a defined scope, but borrowers do not close the resource on their own.

~~~text
Service
  |
  +-- owns --> FileChannel
                 |
                 +-- borrowed by --> Parser
                 |
                 +-- borrowed by --> Decoder
  |
  +-- closes FileChannel after both uses complete
~~~

Example:

~~~java
final class ReportReader {
    Report read(Path path) throws IOException {
        try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
            return parse(channel);
        }
    }

    private Report parse(FileChannel channel) throws IOException {
        // parse only borrows channel; it does not close channel.
        // The owner is the read() method.
        return decode(channel);
    }

    private Report decode(FileChannel channel) throws IOException {
        // Read data and return result.
        return new Report();
    }
}
~~~

The `read` method opens and closes the channel. `parse` and `decode` only borrow usage rights for the duration of the call. Keeping close responsibility in one place clarifies ordering and avoids accidental double closes.

### 2.2 Borrowers Must Not Retain the Resource Beyond the Borrow Scope

If `parse` saves the channel into a field or submits it to an executor and returns, the resource's lifetime has escaped the `read` method. Then the owner closing the channel at the end of the method will close it prematurely.

Borrowers must obey these rules:

- Do not close a resource managed by an owner.
- Do not retain a reference after the borrow scope ends.
- Do not pass the reference to another thread unless allowed by the contract.
- Do not return a data view that could access already-closed backing memory.
- Do not assume the resource remains open after the callback/method returns.

If longer usage is needed, there must be an explicit ownership transfer or a new time-bounded lease/reference.

### 2.3 Shared Ownership

There are situations where multiple components need to use a resource independently—for example, a connection pool, shared memory segment, or channel used by multiple workers. Approaches include:

- A higher-level owner keeps the resource open until all consumers finish.
- Reference counting or lease counting.
- A pool manages lifetime and issues leases to borrowers.
- An intermediary service serializes access and takes responsibility for closing.

Shared ownership is more complex than single ownership because you must know precisely when the last consumer stops using the resource. If one borrower forgets to release, the resource stays held forever. If released too early, other consumers can hit use-after-close.

### 2.4 Do Not Confuse Reference Counting with Java Reference Count

The number of Java variables referencing an object is not a domain reference count. The JVM does not expose an exact reference count for applications to decide when to close resources.

Reference counting in an ownership protocol is the count of registered, uncompleted leases or consumers. The application must increment and decrement the count according to strict rules, including when exceptions, timeouts, or cancellations occur.

## 3. AutoCloseable and try-with-resources

### 3.1 AutoCloseable Represents a Closeable Resource

Java provides `AutoCloseable` so an object can be closed via `close()`. `Closeable` is a subinterface for certain I/O types whose `close` declares `IOException`.

Example:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
~~~

Upon leaving the block, Java automatically calls `close()` even if the body throws an exception or returns early.

### 3.2 try-with-resources Clarifies Ownership Scope

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(SQL);
     ResultSet resultSet = statement.executeQuery()) {

    return mapRows(resultSet);
}
~~~

Resources in try-with-resources are closed in the reverse order of declaration. In the example, `ResultSet` closes first, then `PreparedStatement`, and finally `Connection`. Distinguish whether a connection is direct or a pool proxy/handle: `close()` on a pooled connection typically returns the logical connection to the pool rather than necessarily closing the physical database socket.

### 3.3 Exceptions on Close

If the body throws an exception and `close()` also throws an exception, the body exception is the primary exception and the close error is recorded as a suppressed exception.

~~~java
try (Resource resource = open()) {
    use(resource); // throws IOException
} // close() may also throw IOException
~~~

When investigating, inspect `getSuppressed()` as well so cleanup errors are not overlooked.

~~~java
try {
    perform();
} catch (Exception error) {
    for (Throwable suppressed : error.getSuppressed()) {
        logger.warn("Cleanup failed", suppressed);
    }
    throw error;
}
~~~

The example illustrates observing suppressed exceptions; production code should preserve specific exception types and apply appropriate logging policies.

### 3.4 Caller-Owned vs. Callee-Created Resources

APIs should clarify whether a method closes an input resource.

Borrower API:

~~~java
void decode(InputStream input) throws IOException {
    // Does not close input; the caller remains the owner.
}
~~~

Ownership-taking API:

~~~java
void importAndClose(InputStream ownedInput) throws IOException {
    try (InputStream input = ownedInput) {
        // The method takes ownership and is responsible for closing.
    }
}
~~~

Method names or API documentation should clarify the semantics. If a method silently closes a stream that the caller still believes it owns, errors may surface on a later read and be very hard to trace.

## 4. Ownership in Method Call Chains

### 4.1 The Owner Should Sit at the Resource Creation Boundary

A practical principle: the component that opens a resource is usually its owner and responsible for closing it, unless the API explicitly states ownership is transferred to another component.

~~~text
Controller
   |
   v
Service.openResource()  <-- creates and owns
   |
   v
Parser.parse(resource)  <-- borrows
   |
   v
Validator.check(resource) <-- borrows
   |
   v
Service closes resource
~~~

If multiple layers need the resource, pass the reference via parameters and document the borrower contract. Avoid storing resources in static fields or singletons merely to reduce parameter passing.

### 4.2 Returning a Resource from a Method

If a method creates a resource and returns it to the caller, ownership usually transfers to the caller:

~~~java
FileChannel openForRead(Path path) throws IOException {
    return FileChannel.open(path, StandardOpenOption.READ);
}

try (FileChannel channel = openForRead(path)) {
    consume(channel);
}
~~~

`openForRead` does not close the channel before returning. The caller receives ownership and must close it.

The API should document:

- Who closes the resource?
- Can the caller transfer the resource to another component?
- Are there thread-usage restrictions?
- Can the resource be used after the method returns?
- Which exceptions can close throw?

### 4.3 Do Not Return Views When the Owner Closes the Backing Resource

A method may return a `ByteBuffer` slice or stream view of a file mapping. If the owner closes the `Arena` or mapping before the caller uses the view, the caller receives a live Java object whose backing memory is no longer valid.

Example of a lifetime bug:

~~~java
MemorySegment loadHeader(Path path) throws IOException {
    try (Arena arena = Arena.ofConfined();
         FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        return channel.map(FileChannel.MapMode.READ_ONLY,
                0, 64, arena);
    }
}
~~~

The method returns a `MemorySegment` after the arena has already closed. The segment is no longer valid; the caller holding a reference does not extend the arena's lifetime.

A proper design is to let the caller own the `Arena` or return an owner object wrapping both the `Arena` and the segment:

~~~java
final class MappedHeader implements AutoCloseable {
    private final Arena arena;
    private final MemorySegment segment;

    MappedHeader(Path path) throws IOException {
        this.arena = Arena.ofShared();
        try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
            this.segment = channel.map(
                    FileChannel.MapMode.READ_ONLY, 0, 64, arena);
        } catch (Throwable error) {
            arena.close();
            throw error;
        }
    }

    MemorySegment segment() {
        return segment;
    }

    @Override
    public void close() {
        arena.close();
    }
}
~~~

Callers use the wrapper in try-with-resources. This is an outline; production constructors must handle exceptions according to specific signatures and avoid publishing the object before initialization completes.

## 5. Transferring Ownership Between Components

### 5.1 Transfer vs. Borrow

**Borrow:** a component receives permission to use a resource within a defined scope; the original owner remains responsible for closing.

**Transfer:** the original owner hands over management and closing responsibility to the receiving component. Once the transfer succeeds, the previous owner must not continue using or closing the resource unless the contract defines shared use.

~~~text
Before transfer:
Producer owns resource
Consumer borrows? No — not yet.

After transfer:
Producer --transfer--> Consumer
Producer: no longer use/close
Consumer: now owns and must close
~~~

Java does not have general move semantics like some languages. Transfer is usually expressed through APIs, object state, wrappers, or conventions. Because references can be copied, design to prevent the previous owner from continuing to access the resource after transfer.

### 5.2 Transferring Ownership via Constructor

~~~java
final class OwnedInput implements AutoCloseable {
    private final InputStream input;

    OwnedInput(InputStream input) {
        this.input = Objects.requireNonNull(input);
    }

    InputStream input() {
        return input;
    }

    @Override
    public void close() throws IOException {
        input.close();
    }
}
~~~

If the constructor is defined as taking ownership, the caller must not continue closing or using the stream after creating `OwnedInput`. The API should state that rule clearly.

### 5.3 Transfers Need a Commit Point

If a transfer fails halfway, it must be clear who still owns the resource. For example, submitting a task can fail with `RejectedExecutionException`. If code marks the resource transferred before the executor accepts the task, the resource can leak. If the caller closes the resource right on submit while the task was accepted, the task may use a closed resource.

A safe workflow:

1. The caller retains ownership while preparing the task.
2. Submit the task to the executor.
3. Only after the executor accepts the task does the contract consider ownership transferred.
4. If submission is rejected, the caller still owns it and must close or retry.
5. The task receiving ownership must close it in `finally`/try-with-resources.

Not every executor API automatically manages resources inside tasks cancelled before running. You need a protocol for tasks that are rejected, cancelled, or removed from the queue.

## 6. Passing Resources Between Threads

### 6.1 Thread Handoffs Must Define When Usage Begins

A reference can be passed through a `BlockingQueue` or executor, but that does not automatically resolve ownership. You must determine:

- Can the producer continue using it after enqueueing?
- Is the consumer allowed to close the resource?
- Does the queue hold the resource if the consumer has not received it yet?
- If enqueueing fails, who closes it?
- If the consumer shuts down before processing, who cleans up?
- If a task is cancelled while running, who waits for the operation to finish?

A simple transfer pattern:

~~~java
void submitOwned(InputStream input, ExecutorService executor) {
    try {
        executor.submit(() -> {
            try (InputStream owned = input) {
                process(owned);
            } catch (IOException error) {
                report(error);
            }
        });
        // By this method's contract, ownership transfers to the task
        // upon successful submission.
    } catch (RejectedExecutionException rejected) {
        closeQuietly(input); // Caller still retains ownership.
        throw rejected;
    }
}
~~~

Note with this example that a `Future` can be cancelled before the task starts running. If the task never runs, the inner try-with-resources block never executes and the resource may not be closed. Production code must tie cleanup to task/queue state and handle cancellation before start.

### 6.2 Handoff via BlockingQueue

~~~java
BlockingQueue<OwnedMessage> queue = new ArrayBlockingQueue<>(100);

void publish(OwnedMessage message) throws InterruptedException {
    queue.put(message); // Contract: ownership transfers when put succeeds.
}

void consume() throws InterruptedException {
    OwnedMessage message = queue.take();
    try (message) {
        handle(message);
    }
}
~~~

If the queue is drained during shutdown, every message not yet received by a consumer still needs to be closed. If `offer()` returns false, the producer retains ownership. If `put()` is interrupted before enqueueing succeeds, the producer also retains ownership.

### 6.3 Executor Queues and Tasks That Never Run

A task can be:

- Rejected immediately at submission.
- Sitting in the queue when the executor shuts down.
- Removed from the queue.
- Cancelled before starting.
- Cancelled while running.

If a task owns a resource, cleanup must be defined for each case. One design approach is a wrapper task with ownership state and an idempotent cleanup method invoked if the task does not run or when the task completes. Avoid relying solely on `finally` inside `run()` to clean up resources for tasks that never run.

## 7. Asynchronous Operations and Buffer Lifetimes

### 7.1 Returning from a Method Does Not Mean the Operation Finished

With asynchronous I/O or native APIs, submission can return immediately while the kernel or native library still uses the buffer. The resource must remain alive until completion is confirmed.

~~~text
Thread A:
  allocate buffer
  submit async write
  method returns

Native I/O:
  continues reading buffer
  completion event arrives

Only after completion:
  buffer may be reused or closed
~~~

If the buffer is returned to a pool immediately after submit, another request can overwrite the data while the old operation is still reading. This is an ownership/lifetime bug even without a visible data race in Java code.

### 7.2 CompletionStage

~~~java
ByteBuffer buffer = acquireBuffer();
CompletionStage<Void> write = submitWriteAsync(buffer);

write.whenComplete((ignored, error) -> {
    releaseBuffer(buffer);
});
~~~

This illustrates the concept with an application wrapper named `submitWriteAsync`; it completes the stage only when the write operation has actually finished consuming the buffer. Standard asynchronous NIO APIs may return a `Future` or use a `CompletionHandler` instead of a `CompletionStage`. Release only after the completion callback confirms the operation is no longer using the buffer. If the callback can run on an arbitrary thread, the pool must support that thread or dispatch release back to the managing executor.

### 7.3 Callbacks Need an Ownership Contract

An API accepting callbacks must specify:

- Can the callback be invoked synchronously during submit or always asynchronously?
- Can the callback be invoked multiple times?
- On which thread can the callback run?
- Is the callback allowed to retain the buffer after returning?
- Who closes the resource if the callback throws an exception?
- Who handles cleanup if the callback is never invoked due to cancellation?

If the callback only borrows the buffer while executing, it must not store the buffer for use after returning. If it needs to keep it longer, the callback must receive a separate transfer or lease.

## 8. Cancellation, Timeouts, and Close Races

### 8.1 Cancelling Does Not Necessarily Stop an Operation Immediately

`Future.cancel(true)` may request interrupting the running thread, but it does not guarantee every I/O or native operation stops instantaneously. With some APIs, cancellation only changes the `Future` state; the underlying operation may still complete afterward.

Therefore, do not close buffers or native memory immediately when cancel is called if the operation can still access that memory.

### 8.2 Lifecycle States

~~~text
CREATED
   |
   v
SUBMITTED
   |
   +---- rejected/cancelled-before-start ---> CLOSED
   |
   v
RUNNING
   |
   +---- cancellation requested
   |             |
   |             v
   |        STOPPING
   |             |
   v             v
COMPLETED -----> CLOSED
~~~

Cancellation requested is a stop request, not necessarily the state where the operation has stopped. Transition to `CLOSED` only when no actor can access the resource anymore.

### 8.3 Close Races

One thread may call `close()` while another thread is reading or writing. The outcome depends on the API:

- Some streams/channels cause blocking operations to terminate with an exception.
- Some native APIs require not freeing the handle until the operation completes.
- `MemorySegment` enforces scope/lifetime checks; access after close may throw `IllegalStateException`.
- Traditional `DirectByteBuffer` has no public close; cleanup depends on the runtime.

Do not apply a single close rule to all resources. Read the API contract and synchronize closing with in-progress operations.

### 8.4 Idempotent Close

An idempotent close method can be called multiple times without freeing twice or corrupting state. However, not all APIs guarantee the same semantics.

Application-written wrappers can use `AtomicBoolean`:

~~~java
final class NativeHandle implements AutoCloseable {
    private final AtomicBoolean closed = new AtomicBoolean();
    private long address;

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            long value = address;
            address = 0;
            freeNative(value);
        }
    }
}
~~~

This example only illustrates preventing double-close in a simple wrapper. If a native operation can be using `address` on another thread, `AtomicBoolean` is not enough: you must coordinate in-flight operations, locks, or reference counts before calling `freeNative`.

## 9. Reference Counting and Leases

### 9.1 When Is Reference Counting Needed?

Reference counting is useful when multiple independent operations borrow a resource concurrently and the owner must close only after the last operation completes.

One model:

- The owner creates the resource with an initial count of 1.
- Each new lease increments the count.
- Each completed lease releases once.
- The owner closes the resource when no leases remain and no new leases are accepted.

### 9.2 Race Between Acquire and Close

Using `AtomicInteger` alone does not solve every race. If the owner checks that the count is 0 and starts closing at the same time another thread increments the count, the new thread could receive a lease to a closed resource.

You need a closing state synchronized with the acquire operation. You can use a lock or an atomic state combining a closing bit and count in a single variable. The key is that acquire and the transition to closing must have a single linearization point.

### 9.3 Simple Lease Manager Example

~~~java
final class SharedResource implements AutoCloseable {
    private final Object lock = new Object();
    private final AutoCloseable delegate;
    private int leases;
    private boolean closing;
    private boolean closed;

    SharedResource(AutoCloseable delegate) {
        this.delegate = delegate;
    }

    Lease acquire() {
        synchronized (lock) {
            if (closing || closed) {
                throw new IllegalStateException("Resource is closing");
            }
            leases++;
            return new Lease(this);
        }
    }

    private void release() throws Exception {
        boolean closeNow = false;
        synchronized (lock) {
            if (leases <= 0) {
                throw new IllegalStateException("Unbalanced release");
            }
            leases--;
            if (closing && leases == 0 && !closed) {
                closed = true;
                closeNow = true;
            }
        }
        if (closeNow) {
            delegate.close();
        }
    }

    @Override
    public void close() throws Exception {
        boolean closeNow = false;
        synchronized (lock) {
            if (closing || closed) {
                return;
            }
            closing = true;
            if (leases == 0) {
                closed = true;
                closeNow = true;
            }
        }
        if (closeNow) {
            delegate.close();
        }
    }

    static final class Lease implements AutoCloseable {
        private final SharedResource owner;
        private final AtomicBoolean released = new AtomicBoolean();

        private Lease(SharedResource owner) {
            this.owner = owner;
        }

        @Override
        public void close() throws Exception {
            if (released.compareAndSet(false, true)) {
                owner.release();
            }
        }
    }
}
~~~

This is an instructional example of acquire/close coordination, not a complete production implementation. Production code needs to define waiting for close completion, handling exceptions from `delegate.close()`, shutdown timeouts, thread interruption, and whether close is blocking. If multiple waiters need to await the closed state, a `Condition` or `CompletableFuture` can be added.

### 9.4 Leases Must Be Released on Every Path

~~~java
try (SharedResource.Lease lease = shared.acquire()) {
    performOperation();
}
~~~

If a task is cancelled before starting, a lease acquired at submission time must be released by the cleanup path for unstarted tasks. Placing release only inside the task body is insufficient.

## 10. Resources Across CompletableFuture and Pipelines

### 10.1 Choosing Where to Own the Resource

A pipeline has multiple stages:

~~~text
read -> decode -> transform -> write
~~~

You can choose one of two models:

**One owner spanning the pipeline:** the resource is opened before the first stage, passed across stages as a borrow, and closed only when the pipeline completes or fails.

**Transfer between stages:** each stage receives ownership from the previous stage and is responsible for closing or transferring it onward. This model can reduce the duration the resource is held, but requires explicit cleanup if a stage is rejected or cancelled.

Never allow multiple stages to believe they are the owner simultaneously.

### 10.2 CompletionStage Can Change Execution Threads

~~~java
CompletableFuture.supplyAsync(this::openResource, ioExecutor)
    .thenApplyAsync(this::decode, cpuExecutor)
    .thenAcceptAsync(this::persist, ioExecutor);
~~~

Async continuations can run on different threads. If a resource is passed between stages, ensure:

- The previous operation has finished using it before the next stage starts.
- No other stage uses it concurrently if the resource is not thread-safe.
- Exceptions in any stage still trigger cleanup.
- Cancellation does not bypass cleanup.
- Executor shutdown does not drop tasks holding resources.

### 10.3 Using whenComplete for Cleanup

~~~java
Resource resource = open();
CompletableFuture<Result> work = startAsync(resource);

return work.whenComplete((result, error) -> closeQuietly(resource));
~~~

This pattern is safe only if `whenComplete` is attached immediately after the operation is created and all completion/cancellation paths trigger the callback per `CompletableFuture` semantics. If `startAsync` throws synchronously before returning a future, the resource must be closed in catch/finally. If the underlying operation continues running after cancellation, the callback may fire before the native operation actually stops; in that case you need a completion signal from the underlying API.

A more general pattern:

~~~java
Resource resource = open();
try {
    CompletableFuture<Result> work = startAsync(resource);
    return work.whenComplete((result, error) -> closeQuietly(resource));
} catch (Throwable error) {
    closeQuietly(resource);
    throw error;
}
~~~

You still need to verify the cancellation semantics of `startAsync`. A cleanup callback is only valid when it genuinely marks the point where the operation is no longer using the resource.

## 11. Thread Safety Does Not Mean Ownership Safety

A resource can be thread-safe yet still closed prematurely. Conversely, a resource can have a clear owner yet suffer unsafe concurrent access by multiple borrowers.

| Aspect | Question |
|---|---|
| Thread safety | Does concurrent access from multiple threads corrupt state? |
| Ownership safety | Who has the right to close/release and when? |
| Lifetime safety | Does the resource remain valid throughout the entire operation? |
| Visibility/ordering | Does the receiving thread see data written earlier during handoff? |

`BlockingQueue`, `ExecutorService`, and `CompletableFuture` typically provide memory consistency guarantees for publishing data per their APIs. However, memory visibility does not automatically transfer ownership or guarantee the resource has not been closed.

For example, putting a `ByteBuffer` into a `BlockingQueue` ensures the consumer sees the published state per the memory consistency contract, but the producer must still stop mutating the buffer if ownership has transferred.

## 12. Ownership for Common Resource Types

### 12.1 Files and Streams

- The component opening the stream is usually the owner.
- A parsing method receiving a stream is usually a borrower.
- The caller closes the stream after parsing finishes.
- If a stream is transferred to a background task, the task takes ownership and closes on completion.
- If a stream is wrapped in `BufferedInputStream`, understand that closing the wrapper typically closes the underlying stream.

### 12.2 Database Connections

- The `DataSource`/pool usually owns the physical connections.
- Callers receive a logical connection handle and must close the handle.
- Closing returns the connection to the pool per pool semantics.
- Do not retain a connection in an async task after the transaction/scope ends.
- Do not share a single JDBC `Connection` concurrently across multiple threads unless the driver/API and application have an explicit contract; normally assign connections per task/transaction.

### 12.3 Sockets and Channels

- The owner opens the socket/channel and closes it after all operations complete.
- Borrowers may read/write within a lease.
- Close can cause blocking operations to terminate; understand the specific API.
- Async I/O requires keeping buffers alive until completion.
- Shutdown must stop accepting new work, wait for or cancel operations, and then close the channel.

### 12.4 Direct Buffers and Native Memory

- The owner manages the buffer or pool.
- Borrowers use it only during the lease.
- Do not return a buffer to the pool while a native/I/O operation is still using it.
- `DirectByteBuffer` cleanup depends on the runtime; there is no public close method.
- Native allocations need an `AutoCloseable` wrapper or an FFM `Arena` with a defined lifetime.

### 12.5 MemorySegment and Arena

With the FFM API, `Arena` is the owner of `MemorySegment` instances allocated within its scope. Closing the `Arena` invalidates the segments. If a segment is shared across multiple threads, choose the appropriate `Arena` and coordinate so it is not closed while operations are still using it.

~~~java
try (Arena arena = Arena.ofShared()) {
    MemorySegment segment = arena.allocate(4096);
    submitAsync(segment);
    // Do not close the arena before the async operation finishes.
}
~~~

This example illustrates a common bug: if `submitAsync` is asynchronous and the block exits immediately, the arena closes too early. Tie the arena's lifetime to the completion stage or to an owner enclosing the operation.

## 13. Cleaner and Finalization Do Not Replace Ownership

### 13.1 Cleaner Is a Fallback

`Cleaner` can register a cleanup action when an object is no longer reachable and is processed by the cleaner mechanism. It is a useful fallback for native resources, but it does not provide deterministic release timing.

The cleanup action must not hold a strong reference back to the object being reclaimed, otherwise the object may never become phantom reachable. The action should hold only the minimal native handle/state needed for release.

### 13.2 Finalization Is Not a Resource Management Strategy

Finalization has non-deterministic timing, can delay object reclamation, and is deprecated for removal in Java. Do not rely on `finalize()` to close sockets, files, or native memory.

### 13.3 Proactive Close First, Fallback Second

A native resource wrapper can:

- Implement `AutoCloseable`.
- Be explicitly closed in try-with-resources.
- Use `Cleaner` as a safety net if the caller forgets close.
- Ensure close is idempotent.
- Disallow new operations after transitioning to closing.
- Wait for in-flight operations before freeing the native handle.

`Cleaner` cannot fix a broken ownership protocol; it only mitigates the impact of some missed cleanup paths.

## 14. Shutdown and Managing Active Resources

Shutdown is often when ownership bugs surface:

- The executor stops accepting new tasks.
- The queue still has unstarted tasks.
- Running tasks hold files/sockets/buffers.
- Callbacks may still be pending.
- The connection pool begins closing.
- Native resources must be released after the last consumer finishes.

A shutdown sequence can be:

1. Stop accepting new requests/tasks.
2. Mark the service as transitioning to closing.
3. Stop issuing new leases.
4. Wait for in-flight operations within a configured timeout.
5. Cancel remaining operations per supported APIs.
6. Clean up resources of tasks rejected or cancelled before starting.
7. Wait for confirmation that native/asynchronous operations have actually stopped using buffers.
8. Close pools, channels, executors, and owner resources in dependency order.
9. Log any remaining live resources or close failures.

Closing the owner before borrowers finish causes use-after-close errors. Waiting indefinitely for borrowers can hang shutdown. You need deadlines, a cancellation policy, and clear error reporting.

## 15. Diagnosing Resource Leaks and Use-After-Close

### 15.1 Symptoms of a Leak

- File descriptor or socket count increases over time.
- Database pool runs out of connections even when request rate does not increase.
- Direct/mapped memory increases and does not drop after peaks.
- Thread count or executor queue grows.
- Many file handles remain open after a job ends.
- Heap dumps show wrapper/resource objects retained by caches, queues, or `ThreadLocal`.
- Native memory/RSS grows while heap remains stable.

### 15.2 Symptoms of Premature Close

- `IOException` reporting stream/channel closed.
- `IllegalStateException` when accessing an out-of-scope `MemorySegment`.
- Native crashes or access violations from freed pointers.
- Async writes send corrupted data because a buffer was reused before completion.
- Executor tasks receive a resource that the producer closed right after submission.

### 15.3 Investigation Tools

- JFR to inspect I/O, sockets, files, thread parking, allocations, and version-dependent runtime events.
- Thread dumps to find blocked tasks, stalled workers, or executor starvation.
- Heap dumps to locate object graphs holding wrappers/references.
- `BufferPoolMXBean` to monitor direct/mapped buffer pools.
- Native Memory Tracking to view certain native memory categories managed by HotSpot.
- OS tools such as `lsof`, `/proc`, handle tools, or Process Explorer to inspect handles depending on the platform.
- Application metrics for active leases, pool checkout duration, in-flight operations, queue depth, and close failures.

### 15.4 Useful Ownership Metrics

A resource pool or wrapper can record:

| Metric | Purpose |
|---|---|
| active resources | Number of resources currently open/held. |
| active leases | Number of borrowers currently using resources. |
| lease duration | Detect borrowers holding resources too long. |
| close count/failure | Verify cleanup runs and whether errors occur. |
| in-flight operations | Avoid closing resources while operations are still running. |
| rejected/cancelled tasks | Detect cleanup paths for unstarted tasks. |
| pool idle bytes/count | Detect pools retaining too many resources after peaks. |

Do not log sensitive contents or exploitable handles. Use safe internal identifiers to correlate lifecycle events.

## 16. Ownership Design Process

When adding a resource to the codebase:

1. **Identify the actual resource:** file descriptor, connection, native allocation, buffer, mapping, thread, or executor.
2. **Choose the owner:** one concrete component responsible for closing/freeing.
3. **Define the borrower contract:** scope, access rights, thread safety, and reference-retention rules.
4. **Choose the transfer point:** if ownership transfers, identify the exact operation that commits the transfer.
5. **Define failure paths:** rejection, exception, timeout, cancel-before-start, cancel-while-running, and shutdown.
6. **Ensure exactly-once cleanup:** idempotent close or release-once token.
7. **Coordinate in-flight operations:** do not free the resource until all consumers have stopped accessing it.
8. **Ensure memory visibility:** publish data via executor/queue/future per memory consistency contracts.
9. **Set timeouts and metrics:** track lease duration, queues, active operations, and close failures.
10. **Test the lifecycle:** success, failure, interruption, cancellation, concurrent close, and shutdown.

### 16.1 Ownership Table for a Pipeline

| Component | Rights | Responsibility |
|---|---|---|
| Request handler | Creator/receiving owner | Opens resource or receives ownership from caller. |
| Parser | Borrower | Uses during call; does not close. |
| Async writer | Owner after transfer or leased borrower | Keeps buffer alive until completion; releases at the right time. |
| Queue | Holds pending items | Cleans up items on shutdown/drain per contract. |
| Resource pool | Owner of pooled backing resources | Issues/revokes leases, bounds capacity, closes on shutdown. |
| Service shutdown | Owner coordinator | Stops issuing leases, waits for operations, closes resources in order. |

## 17. Comprehensive Example: Handing Off a File Handle to a Worker

Suppose a service receives a file upload and wants to process it on a worker thread. A clear ownership design:

~~~java
final class UploadTask implements Runnable {
    private final InputStream ownedInput;

    UploadTask(InputStream ownedInput) {
        this.ownedInput = Objects.requireNonNull(ownedInput);
    }

    @Override
    public void run() {
        try (InputStream input = ownedInput) {
            processUpload(input);
        } catch (IOException error) {
            reportFailure(error);
        }
    }
}

void acceptUpload(InputStream input, ExecutorService executor) {
    UploadTask task = new UploadTask(input);
    try {
        executor.execute(task);
        // Ownership transfers to the task after execute accepts the task.
    } catch (RejectedExecutionException rejected) {
        closeQuietly(input); // Transfer did not happen.
        throw rejected;
    }
}
~~~

This pattern handles submission rejection, but it still requires a policy for tasks accepted into the queue and then cancelled before running. Standard executors do not automatically call close on resources held inside tasks. You can use a task wrapper with cancel-before-run cleanup, or a queue/dispatcher with explicit lifecycle ownership.

If a task is running, cancellation must request stopping processing and wait for it to exit the usage region before closing the input. Closing the stream may interrupt I/O depending on the specific API, but do not assume all `InputStream`/native sources respond identically.

## 18. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Holding a reference to a resource means owning it. | A reference only grants access; ownership is the contractual responsibility to close/free. |
| When a method returns, the resource it passed is no longer used. | Async tasks, callbacks, and native operations can continue after the method returns. |
| try-with-resources closes every resource used inside it. | Only resources declared in its header are automatically closed; borrowers should not close caller-owned resources. |
| Cancelling a `Future` means the operation has stopped. | Cancellation may only be a request; verify the underlying operation is no longer using the resource. |
| An executor accepting a task automatically cleans up resources if the task doesn't run. | Executors have no knowledge of resource ownership inside tasks; explicit cleanup is needed for reject, cancel-before-start, and shutdown. |
| An `AtomicBoolean` close is enough to make native pointers safe. | It prevents double-close but does not protect in-flight native operations. |
| A thread-safe resource needs no ownership protocol. | Thread safety does not determine who closes or how long the lifetime lasts. |
| GC will close sockets/files in time. | GC timing is non-deterministic and does not replace explicit close. |
| `Cleaner` is the primary way to manage native memory. | `Cleaner` is a fallback; owners should proactively close and coordinate in-flight operations. |
| Putting a buffer into a `BlockingQueue` transfers ownership automatically. | The queue only transfers the reference and memory visibility; transfer is an application contract. |
| Closing a `FileChannel` always ends all related mappings/views. | Mappings have their own lifetime; understand the mapping's API and owner. |
| Reference counting only needs `AtomicInteger`. | Acquire/close need a synchronization point to avoid issuing new leases after close starts. |

## 19. Pre-Release Checklist

- Every resource has an owner identified in code or API contract.
- Borrower methods do not close or retain resources beyond the borrow scope.
- APIs returning resources state clearly that the caller receives ownership.
- Transfers have a commit point and handle rejections.
- Unstarted tasks, running tasks, and cancelled tasks all have cleanup paths.
- Async operations retain buffers/native memory until actual completion.
- Callback contracts specify threads, invocation counts, and parameter lifetimes.
- Shared resources have a balanced lease/reference-count protocol.
- Acquire and close are synchronized so no leases are issued after closing starts.
- Close/free never occurs while in-flight operations remain active.
- try-with-resources is used at owner scope; suppressed exceptions are observed when needed.
- Shutdown stops issuing new leases, handles queues/tasks, and closes in dependency order.
- `Cleaner`/finalization are not used instead of proactive closing.
- Metrics track active resources, lease duration, in-flight operations, and close failures.
- Tests cover success, exceptions, rejection, cancellation, concurrent close, and shutdown.

## 20. Key Takeaways

- Ownership determines who is responsible for closing/releasing a resource; holding a Java reference does not confer ownership.
- A single-owner model with clearly scoped borrowers is usually easiest to control.
- try-with-resources fits owner scopes; resources opened in a method and not transferred should be closed there.
- APIs returning resources typically transfer ownership to callers; APIs accepting resources must clarify whether they borrow or take ownership.
- Cross-thread transfers complete only at a clear commit point; failed submissions or unstarted tasks still require cleanup.
- Returning from a method does not mean asynchronous/native operations have stopped using a buffer or handle.
- Cancellation is a stop request; close/free only after confirming no consumers remain accessing the resource.
- Reference counting must balance acquire/release and synchronize with the transition to closing.
- Thread safety, memory visibility, and ownership safety are distinct concerns; all three must be addressed.
- Direct buffers, mappings, `MemorySegment`/`Arena`, JNI handles, and connection pools each have distinct lifetime semantics.
- `Cleaner` is a safety net, not a replacement for explicit close.
- Good ownership design must cover success, exceptions, rejection, timeouts, cancellation, and shutdown.
