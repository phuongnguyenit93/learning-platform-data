# Releasing on Success, Error, Timeout, and Cancellation Paths

## 1. Why Must Release Be Designed for Every Execution Path?

A runtime resource is often allocated at one step and only released at another. An application may open a file, acquire a connection from a pool, create a socket, allocate a buffer, register a callback, or start a background task. If code only releases resources at the end of the success path, exception, timeout, and cancellation branches can skip cleanup.

The consequences do not necessarily appear immediately on the failing request. File descriptors may remain held, connections may not return to the pool, sockets may stay open, buffers may continue occupying native memory, or worker threads may keep running after the caller has returned a timeout. When the issue repeats, in-use resource counts climb steadily until hitting limits.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, resource lifecycle management covers CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. This lesson focuses on one operational rule: every resource must have a clear owner, a deterministic termination point, and must be released when work succeeds, fails, times out, or is cancelled.

Three concepts must be distinguished:

- **Business completion:** the task outcome is decided, such as a successful query or a rejected request.
- **Execution termination:** the thread or task is no longer running.
- **Resource reclamation:** the file/socket is closed, the connection is returned to the pool, the buffer is released, or the executor is shut down.

These three moments are related but do not always coincide. A caller may receive a timeout while a background task continues running. A request may return an error while its connection is still undergoing cleanup. A proper design must track all the way until the resource is actually returned.

## 2. Ownership: Who Has the Right and Responsibility to Release?

Ownership is the contract specifying which component is responsible for a resource's lifecycle. A variable holding a reference to an object does not automatically mean that variable owns the resource. You must know where the resource was created, who is allowed to close it, and whether ownership can be transferred.

### 2.1. Owner, borrower, and user

The following roles can be distinguished:

| Role | Responsibility | Example |
|---|---|---|
| Owner | Creates or receives ownership; decides termination timing and is responsible for release | Service owning an HTTP client or executor |
| Borrower | Borrows the resource within a scope; must return or close the lease per contract | Request acquiring a JDBC connection from a pool |
| User | Uses the resource without authority to close it | Helper function reading data from a caller-managed stream |
| Pool/manager | Holds underlying resources and issues leases to multiple borrowers | Database connection pool managing physical connections |

An API must express this contract clearly. For example:

- A function `openFile()` creates and returns a new stream: the caller usually owns the stream and must close it.
- A function taking an `InputStream` parameter: the caller usually retains ownership of the stream; the function only reads, unless documentation explicitly states the function takes ownership.
- A function acquiring a connection from a pool: the caller owns the lease during use; calling `close()` usually returns the lease to the pool.
- A function returning a singleton HTTP client: the caller may only borrow the client; it must not close the client itself without owning it.
- A service creating an executor at initialization: the service is responsible for shutting down the executor when the service stops.

Do not infer ownership from variable names or from whether a function could call `close()`. The contract must be established in APIs, documentation, and code structure.

### 2.2. Ownership must be transferred explicitly

When one component passes a resource to another component, there must be a clear handoff point. After handoff, the previous side stops using or closing the resource if the contract transferred full ownership.

For example, a request handler opens a file and hands the stream to a background upload task. There are two design options:

1. The handler retains ownership and waits for upload completion before closing the stream.
2. The handler transfers ownership to the upload task; the task takes responsibility for closing the stream on all termination branches.

Never let both the handler and the task think they are the owner. Doing so easily produces double-close, reading on a closed stream, or premature closing while another task still uses it.

A safer approach is to pass data describing the work to the executor and let the task open the resource when it begins executing. That way, if the task is rejected or sits in the queue and gets cancelled before running, it has not opened any file/socket/connection yet and needs no cleanup for uncreated resources.

### 2.3. Ownership scope should be short and clear

The scarcer the resource, the shorter its hold scope should be. Connections should only be held around database operations. File streams should be closed immediately after reading finishes. Buffers borrowed from a pool should be returned as soon as the consumer stops reading data.

A good ownership scope can answer:

- Who creates or borrows the resource?
- Who has permission to use it?
- To whom can ownership be transferred?
- What condition ends usage?
- Which call closes or returns the resource?
- If cleanup fails, how is the error handled?

## 3. Invariants When Releasing Resources

Regardless of how an execution path ends, a lifecycle design should uphold these invariants.

### 3.1. Every resource has an owner and a termination point

Do not open a resource without knowing who closes it. If a resource is created in a function, prefer scoping its lifetime to that function using `try-with-resources` or `finally`. If it needs to live longer, transfer ownership to a component with a defined lifecycle.

### 3.2. Cleanup must run on every termination branch

Branches to consider include:

- Successful result.
- Synchronous exception.
- Failure while opening or initializing the resource.
- Timeout while waiting for the resource or during ongoing I/O.
- Cancellation from caller, shutdown, or orchestrator.
- Error during cleanup itself.

Use `finally` or `try-with-resources` to bind cleanup to the usage scope rather than placing the close statement at the end of a success branch.

### 3.3. Release in reverse order of acquisition

If resource B depends on resource A, B must normally be released before A. For example, after opening a connection and creating a statement and result set, close the result set, then the statement, and then return the connection. Reverse order prevents closing an underlying resource while a child resource is still using it.

With multiple independent resources, still keep a consistent acquire/release order to simplify reviews and reduce deadlock risks.

### 3.4. Cleanup must not mask the original error

If primary processing fails and then `close()` also fails, the primary error must still be preserved. Cleanup errors should be recorded as secondary errors. Java `try-with-resources` supports suppressed exceptions for this case.

Do not catch a cleanup exception and ignore it completely. If recovery is impossible, at minimum emit contextual logs and metrics so it is visible that a resource may not have been returned.

### 3.5. Do not rely on the Garbage Collector to close resources

GC manages reclaimability of heap objects. It is not a reliable lifecycle mechanism for files, sockets, connections, locks, or native buffers. GC timing is not guaranteed to align with business timing.

Finalizers are deprecated from use and unsuitable as a primary cleanup mechanism. `Cleaner` can assist in some fallback scenarios, but does not replace deterministic closing. Bounded resources must be released explicitly.

### 3.6. Do not release while valid users remain

Premature cleanup is also an ownership bug. If multiple tasks are reading the same buffer, one task must not return the buffer to the pool before the remaining tasks finish. If an HTTP client is shared across an entire service, individual requests must not close the client after each call.

For shared resources, coordinate lifetimes with a higher-level owner, reference counting, locks, or lease-based APIs. The mechanism must ensure the resource is closed only when no valid borrowers remain.

## 4. Success Path: Structured Release

The success path is usually the most obvious, yet termination points and closing order must still be clearly defined.

### 4.1. Using try-with-resources for AutoCloseable resources

For files, streams, sockets, or JDBC objects supporting `AutoCloseable`, `try-with-resources` is the default choice:

    try (InputStream input = Files.newInputStream(path)) {
        byte[] buffer = new byte[8192];
        int count;

        while ((count = input.read(buffer)) != -1) {
            process(buffer, count);
        }
    }

Upon leaving the block, the stream is closed even if `process()` or `read()` throws an exception. If multiple resources appear in the same declaration, Java closes them in reverse order of creation.

Example with JDBC:

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(
                 "select status from orders where id = ?")) {

        statement.setLong(1, orderId);

        try (ResultSet result = statement.executeQuery()) {
            if (result.next()) {
                return result.getString("status");
            }
        }
    }

In this example, `ResultSet` is closed before `PreparedStatement`, and then `Connection` is closed. If the connection is pool-managed, `close()` usually returns the lease to the pool rather than closing the physical socket. This is a key point: the caller ends usage rights, while the pool continues owning and managing the connection.

### 4.2. Separating usage from ownership

A helper function that only needs to read a stream should accept the stream from its caller and not close it itself if the contract does not transfer ownership:

    int countBytes(InputStream input) throws IOException {
        int total = 0;
        byte[] buffer = new byte[4096];
        int count;

        while ((count = input.read(buffer)) != -1) {
            total += count;
        }

        return total;
    }

The caller owns the lifecycle:

    try (InputStream input = Files.newInputStream(path)) {
        int total = countBytes(input);
        recordSize(total);
    }

This approach keeps ownership from being hidden inside helpers. If a helper closes `input` itself while the caller still wants to read further, the contract becomes hard to use and error-prone.

### 4.3. Closing a resource does not mean data is durable

For file outputs, `close` typically flushes Java-layer buffers and closes the handle, but does not necessarily guarantee data has been durably persisted to the storage device. If business requirements demand durability, understand the API contract and consider `FileChannel.force` or appropriate synchronization mechanisms.

Similarly, closing a connection does not mean the transaction committed. Transactions must be committed or rolled back according to their own rules before the connection returns to the pool.

## 5. Error Path: Preserving the Primary Error While Cleaning Up

Exceptions can occur at any point: creating a resource, reading data, processing, writing data, committing, or closing the resource. Cleanup must be placed so it does not depend on whether subsequent lines of code execute.

### 5.1. finally for resources that do not support try-with-resources

For legacy APIs that do not implement `AutoCloseable`, use `finally`:

    LegacyHandle handle = openLegacyHandle();

    try {
        use(handle);
    } finally {
        handle.release();
    }

Note that `openLegacyHandle()` can fail before the `handle` variable is assigned. If initialization consists of multiple steps, each step needs corresponding rollback or cleanup. With multiple resources, `try-with-resources` is usually simpler and less error-prone.

### 5.2. Suppressed exceptions in try-with-resources

Suppose processing throws an `IOException`, and then `close()` also throws an `IOException`. Java keeps the exception from the body as the primary error and attaches the close error to the suppressed list. Thus, the cause of task failure is not replaced by the cleanup error.

Suppressed exceptions can be observed as follows:

    try {
        processFile();
    } catch (Exception error) {
        for (Throwable suppressed : error.getSuppressed()) {
            logCleanupFailure(suppressed);
        }
        throw error;
    }

In practice, loggers should record both the original exception and suppressed exceptions. Never log only the message while discarding stack traces or request context.

### 5.3. Transactions need rollback before returning the connection

A failed transaction needs to be rolled back before the connection returns to the pool. If a connection is returned with an open transaction or dirty session state, the next request may receive a connection in an unexpected state.

Illustrative example:

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            updateOrder(connection, orderId);
            writeAuditRecord(connection, orderId);
            connection.commit();
        } catch (Exception error) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }

            throw error;
        }
    }

When `commit` fails, code also enters the rollback branch. If rollback fails, the rollback error is attached as a suppressed exception and the original error is still thrown. Upon leaving `try-with-resources`, the connection is closed or returned to the pool.

Applications must obey driver and pool contracts regarding connection state after errors. A connection that is no longer safe to reuse may need to be evicted from the pool via the library's API.

### 5.4. Cleanup failures must be observable

A `close` call can fail due to I/O errors, abnormal socket states, or library bugs. If cleanup failures are simply ignored, active resource metrics may rise while operations have no visibility into why.

Record at minimum the resource type, cleanup operation, owning component, request/job correlation ID, and exception. Avoid logging sensitive payloads or credentials.

## 6. Timeout: Expiration of Wait Time Does Not Mean the Task Stopped

A timeout bounds how long a caller is willing to wait for an operation. It does not automatically prove the underlying operation has stopped or that resources have been freed.

For example, a caller waits on a `Future` for 2 seconds and receives a `TimeoutException`. The thread executing the query or reading the socket may still be running. If the caller immediately treats the resource as reclaimed, the system can accept additional requests and increase concurrency while the old request still holds a connection.

### 6.1. Distinguishing timeout types

| Timeout type | What does it bound? | What to verify |
|---|---|---|
| Acquire timeout | Time waiting to obtain a connection or resource from a pool | Is the request woken up and prevented from receiving a late lease unexpectedly? |
| Connect timeout | Time to establish a connection | Is a partially connecting socket cancelled/closed? |
| Read/write timeout | Time waiting on I/O | Is I/O actually stopped, and is the socket still usable? |
| Query timeout | Time permitted for a query | Do the driver/database receive cancel and what is the connection state afterward? |
| Request deadline | Total time budget for the entire request | Do child steps receive remaining deadline instead of overly long independent timeouts? |
| Shutdown deadline | Time waiting for tasks to finish when application stops | After deadline, which tasks are interrupted/cancelled and which resources still need reclamation? |

Timeouts must be coordinated. For example, if a request deadline has 1 second remaining, acquire timeout and read timeout should not each independently wait 5 seconds. A shared deadline prevents total wait time from exceeding the budget.

### 6.2. Timeouts must lead to an explicit decision

When a timeout occurs, the application must decide on one of these actions:

- Simply stop waiting for the result and let the task continue in the background.
- Request task cancellation and wait for cleanup.
- Close the socket or stream to force I/O to terminate.
- Send a cancel command for a remote query or task.
- Mark the resource invalid and evict it from the pool.
- Return an error to the caller while continuing to track the task until termination.

Not every API supports all actions. Read the library contract and verify actual behavior with timeout tests.

### 6.3. Propagating deadlines down to child steps

Rather than having each layer invent a new timeout, upper layers should pass the deadline or remaining time budget down to lower layers. For example:

    long remainingMillis = deadline.remainingMillis();

    if (remainingMillis <= 0) {
        throw new TimeoutException("Request deadline exceeded");
    }

    Connection connection =
        dataSource.getConnection(remainingMillis, TimeUnit.MILLISECONDS);

This is pseudocode to illustrate the idea; pool connection acquisition APIs vary. The key point is that child steps must use remaining time, never reset the entire budget.

### 6.4. I/O timeouts and connection state

After a read timeout, a socket may no longer be synchronized with the application protocol. Do not assume the connection is still reusable. With HTTP clients or database drivers, follow the library's rules: close the response body, cancel the request, validate the connection, and evict broken connections if necessary.

If a timeout occurs only on the caller while a background operation continues running, the task owner must retain cleanup responsibility. Never shift that responsibility to a caller that already stopped waiting.

## 7. Cancellation: Task Cancellation Must Cooperate With Running Code

Cancellation is a request to stop work before completion. Cancelling is not the same as removing a result from UI or stopping waiting on a `Future`. Executing code must receive the signal, stop at a safe point, and clean up resources.

### 7.1. Interrupt is a signal, not forced thread termination

In Java, `Future.cancel(true)` requests interrupting the executing thread if the implementation can do so. It does not guarantee the thread stops immediately. Code must cooperate by:

- Using APIs that respond to interrupts.
- Checking interrupted status at appropriate points.
- Never swallowing `InterruptedException`.
- Exiting loops or transitioning to cleanup branches.
- Closing held resources when the task finishes.

Example:

    void runJob(BlockingQueue<Job> jobs) {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                Job job = jobs.take();
                try (InputStream input = openInput(job)) {
                    process(job, input);
                }
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } catch (IOException error) {
            handleIoFailure(error);
        }
    }

In real code, I/O inside `process()` might not respond to interrupts as desired. If rapid cancellation is required, use I/O timeouts, close the resource from an authorized owner, or use the library's dedicated cancel mechanism. The example above opens the stream after dequeuing the job and closes the stream immediately after processing the job, even if processing throws an error.

If catching `InterruptedException` without rethrowing, usually restore the interrupt flag via `Thread.currentThread().interrupt()`. Ignoring the signal can strip calling layers or executors of the ability to stop tasks promptly.

### 7.2. Future.cancel does not replace cleanup

Example:

    Future<?> future = executor.submit(() -> runJob(jobs));

    try {
        future.get(2, TimeUnit.SECONDS);
    } catch (TimeoutException timeout) {
        future.cancel(true);
    }

The `cancel` call requests cancellation. The task must respond to the interrupt or cancellation signal and release resources itself in `finally`/`try-with-resources`. The caller must also decide whether to wait for the task to actually finish.

With `CompletableFuture`, `cancel` may complete the future's state as cancelled, but should not be assumed to interrupt the executing thread. Stopping behavior depends on the execution source and APIs used by the task. If true cancellation is required, hold onto the task handle or cancellation token and propagate the signal to the underlying I/O.

### 7.3. Cancellation must propagate down to child resources

A request may spawn a chain of sub-tasks: querying a database, calling an HTTP service, reading files, and writing to object storage. When the request is cancelled, the system must determine which sub-tasks must stop.

Example:

    try (InputStream input = openInput()) {
        RemoteRequest remote = createRemoteRequest(input);
        remote.executeWithDeadline(deadline);
    } catch (CancellationException cancelled) {
        recordCancellation();
        throw cancelled;
    }

This is an illustrative model. Real APIs must ensure the remote request is cancelled or closed when cancellation occurs. If the remote client keeps sending data after the caller abandoned the request, it may hold sockets and buffers until completion or timeout.

Cancellation must propagate across layers using a consistent contract. Every layer must know how to stop child work and who closes those child resources.

### 7.4. Tasks cancelled before starting

A task may sit in a queue and be cancelled before a worker runs it. If the producer already opened a file or borrowed a connection before submitting, that resource might never be used or closed by the task.

Good design is to pass only work-describing data through the queue, and open resources inside the task when the worker begins. If resources must be created prior to submission, the producer must handle rejected submissions, queue draining, or pre-start task cancellation.

### 7.5. Shutdown is a form of coordinated cancellation

When a service stops, the executor should stop accepting new tasks first, then wait for running tasks to complete within a duration. Once the deadline expires, interrupts or cancellations may be requested per shutdown policy.

Example:

    executor.shutdown();

    try {
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            List<Runnable> neverStarted = executor.shutdownNow();
            recordTasksNotStarted(neverStarted);
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }

`shutdownNow()` requests stopping running tasks via interrupts and returns the list of unstarted tasks in standard implementations. It does not guarantee all running tasks have stopped. Returned unstarted tasks may carry previously created data or resources; the owner must process them if ownership needs releasing.

## 8. Race Conditions Between Completion, Timeout, and Cancellation

In asynchronous systems, multiple events can occur almost simultaneously:

- A task finishes right as the caller times out.
- The caller cancels while a callback is processing the response.
- Shutdown starts while a worker is returning a connection.
- One callback fails while another callback also invokes cleanup.

Without coordination, code may close a resource twice, release a buffer still in use, or miss cleanup.

### 8.1. Lifecycle state model

A task lifecycle can be described as follows:

    NEW
      |
      v
    RUNNING
      | \
      |  \ timeout / cancel
      |   v
      |  CANCELLING
      |   |
      v   v
    CLEANING
      |
      v
    RELEASED

This is a conceptual model. In code, states may be represented with an enum, atomic state, or framework abstraction. The rule is that only one branch wins the right to run final cleanup; remaining branches observe the state and do not continue using released resources.

### 8.2. Ensuring cleanup runs only once

If multiple callbacks may call `close`, a guard mechanism is needed. Simple example:

    final class OnceClose implements AutoCloseable {
        private final AtomicBoolean closed = new AtomicBoolean();
        private final AutoCloseable delegate;

        OnceClose(AutoCloseable delegate) {
            this.delegate = delegate;
        }

        @Override
        public void close() throws Exception {
            if (closed.compareAndSet(false, true)) {
                delegate.close();
            }
        }
    }

This wrapper illustrates a resource whose contract permits closing once. `AtomicBoolean` ensures only one thread wins the right to call `delegate.close()`. However, this wrapper alone does not solve the case where one thread is actively using `delegate` while another thread closes it. Usage state and closing state must both be coordinated.

Not every resource needs a dedicated wrapper. If a single lexical scope owns the resource, `try-with-resources` is already clear enough. Add synchronization only when ownership is genuinely shared across threads or callbacks.

### 8.3. Shared resources need shared lifetime

A shared HTTP client or scheduler may be used by multiple requests. A request does not own the client; it only owns its own request/response. A higher-level service owns the client and closes it when the service stops.

If multiple borrowers must hold the same closeable resource, reference counting or lease tokens can be used. Each borrower receives a lease; when the lease is returned, the counter decrements. The underlying resource is closed only when the owner initiates shutdown and zero valid leases remain.

Reference counting must handle concurrent acquisition alongside shutdown, prevent incrementing counts after the resource has closed, and avoid forgotten releases. If a framework or pool already provides this abstraction, use the built-in abstraction.

### 8.4. Never let callbacks use resources after release

Asynchronous callbacks must know whether a resource is still valid. For example, if a timeout closes a response body, a callback reading the body afterward must receive a cancelled status or explicit error. Never let a callback continue processing a buffer already returned to the pool and issued to another request.

Design the order: cancel callbacks or block new callbacks, wait for currently running callbacks to finish if needed, and only then release shared resources. Setting a cancelled flag without coordinating with running consumers is insufficient for safety.

## 9. Cleanup Patterns by Resource Type

### 9.1. Files and streams

- Open files in small scopes using `try-with-resources`.
- If passing streams to another component, document whether ownership is retained or transferred.
- On mid-processing errors, close streams in the same scope.
- For output files needing durability, distinguish `close` from `force`/`sync`.
- Do not open files before enqueuing a task if the task can be cancelled before running.

### 9.2. Sockets and HTTP responses

- Set appropriate connect/read/request timeouts.
- Close sockets or response bodies on completion, error, or cancellation.
- If connections are reused by a pool, complete or close the body per client contract to return the connection.
- After a protocol error or timeout, do not assume a socket remains reusable.
- With shared clients, requests do not close the client; the client-owning component closes it on shutdown.

### 9.3. JDBC connections and transactions

- Close `ResultSet` and `Statement` before `Connection`.
- Commit on business success; rollback on failure.
- Ensure transactions end before returning connections to the pool.
- Set acquire/query timeouts and handle cancellation per driver.
- If a connection is in an unsafe state, evict it from the pool via supported APIs.

### 9.4. Direct buffers and buffer pools

- Distinguish code-owned buffers from pool-borrowed buffers.
- Borrowed buffers must be returned exactly once after all consumers finish.
- Do not retain references longer than needed; do not assume GC will release on time.
- If using native APIs with dedicated release operations, call the exact operation per contract.
- When buffers are shared across tasks, define explicit lifetimes or reference counts.

Some JVM-managed direct buffers have reclamation lifecycles tied to objects and implementation; not every `DirectByteBuffer` exposes a public `release()` API. Do not invoke internal APIs or unsupported mechanisms just to force reclamation. Prefer bounding live buffer quantities, using pools with clear contracts, and monitoring direct memory.

### 9.5. Threads, executors, and ThreadLocal

- The component creating an executor is responsible for shutdown.
- Tasks are responsible for closing resources they open while running.
- When tasks are rejected or never start, the owner handles previously prepared resources.
- When catching `InterruptedException`, preserve or propagate the interrupt signal per contract.
- Clear `ThreadLocal` at the end of tasks if the data belongs strictly to the request.
- Never shut down a shared executor from an individual request.

## 10. Designing APIs to Make Ownership Clear

A good API clarifies who closes a resource right from its signature and documentation.

### 10.1. Returning a new resource

If a function creates a new resource and returns it to the caller, documentation should state the caller owns it and must close it:

    InputStream openDocument(DocumentId id) throws IOException;

Callers can use:

    try (InputStream document = openDocument(id)) {
        consume(document);
    }

### 10.2. Accepting a caller-owned resource

If a function merely uses the passed resource, documentation should state the function does not close the resource:

    void parse(InputStream input) throws IOException;

This avoids surprises when the caller wants to continue reading or reusing the stream after the call.

### 10.3. Transferring ownership

If a function takes ownership, its name or documentation must say so explicitly. For instance, `enqueueUpload` may take stream ownership and guarantee closing the stream when upload completes, fails, or is cancelled. If enqueuing is rejected before taking ownership, the caller still must close the stream.

The contract should define the exact moment of successful transfer. An easy-to-follow rule is: ownership transfers only when the API confirms acceptance of the work; prior to that moment, the caller remains responsible.

### 10.4. Using scoped abstractions

Abstractions like `try-with-resources`, scoped contexts, lease objects, transaction scopes, or structured task scopes can make ownership clearer. Choose abstractions matching your Java version and libraries; never assume every API shares identical semantics.

## 11. Observing and Verifying Cleanup

Proper cleanup must be verified with metrics, not merely by checking whether code calls `close()`.

Useful metrics include:

| Resource | Metrics to track | Signals to investigate |
|---|---|---|
| File/socket | Open handle count, open/close rate, socket states | Count grows steadily or fails to drop after load ends |
| Connection pool | Active, idle, pending, acquire timeouts, lease duration | Active fails to drop, pending rises, or connections fail to return to idle |
| Thread/executor | Active workers, queue depth, task age, rejected tasks | Workers keep running long after cancellation or queue does not drain |
| Heap | Live set, retained objects, GC | Request objects remain reachable after tasks end |
| Direct/native memory | Direct buffer usage, process RSS, container memory | RSS rises while heap remains stable |
| Cancellation | Cancel request count, time until task truly terminates | Caller timed out while task continues holding resources |

Record the duration from cancel/timeout request until the task terminates and resources are returned. This metric indicates whether cancellation is effective. Also distinguish tasks the caller stopped waiting on from tasks still genuinely running.

### 11.1. Testing termination branches

A lifecycle test should proactively inject failures at every point:

1. Failure immediately after opening the first resource.
2. Failure after opening multiple nested resources.
3. Failure during read/write operations.
4. Failure during commit or completion operations.
5. Timeout while waiting on the pool.
6. Timeout during I/O.
7. Cancellation before the task starts.
8. Cancellation while the task is using the resource.
9. Shutdown while tasks are still running.
10. Cleanup itself throwing an exception.

After each scenario, verify that active file/socket/connection counts, queues, threads, and memory return to expected baselines. Do not merely check that the caller receives the right exception; verify resources are actually returned.

### 11.2. Fault injection and repeated testing

A single successful run does not prove there are no leaks. Repeat failure and cancellation scenarios under load to check whether resource counts creep upward. Fault injection can slow down the database, close connections mid-flight, make the file system return errors, or delay callbacks.

When checking, allow sufficient time for cleanup mechanisms and pool eviction to complete. Idle connections remaining in a pool are normal; what must be verified is that active leases are returned and the pool stays within limits.

## 12. Process for Reviewing a Processing Flow

When reviewing an endpoint, consumer, or background job, follow this process:

1. List every resource created or borrowed in the task.
2. Note the owner, borrower, and ownership transfer point of each resource.
3. Mark lifetime start and end points in the code.
4. Check the success path: are resources closed/returned in the right order?
5. Check every exception point: does cleanup run and is the original error preserved?
6. Check timeouts: does the underlying operation actually stop or continue running in a controlled way?
7. Check cancellation: do signals propagate down to child tasks and I/O?
8. Check races between completion, timeout, cancellation, and shutdown.
9. Check whether rejected or pre-start cancelled tasks lose prepared resources.
10. Identify metrics and tests proving resources were released.

A simple ownership table can be used during review:

| Resource | Owner | Borrower | When released? | Mechanism |
|---|---|---|---|---|
| Executor | Application service | Background job | On service shutdown | shutdown/awaitTermination |
| JDBC connection lease | Request scope | Repository method | After commit/rollback | try-with-resources |
| ResultSet | Repository method | Mapper | After reading results | try-with-resources |
| HTTP response body | Request task | Parser | After parse or cancel | close body |
| File stream | Upload task | Encoder | After upload or failure | try-with-resources |
| Shared HTTP client | Application service | Every request | On service shutdown | client.close per API |

## 13. Final Checklist

Before shipping a processing flow to production, confirm:

- Every resource has a clear owner and APIs describe ownership.
- Resources borrowed from pools are returned exactly once.
- Every resource opened in a scope has appropriate `try-with-resources` or `finally`.
- Multiple resources are closed in reverse order of acquisition.
- Cleanup exceptions do not mask the original exception.
- Transactions commit/rollback before returning connections.
- Timeouts propagate down to child steps according to remaining deadline.
- Caller timeout is not mistaken for task termination.
- Cancellation propagates down to child tasks, sockets, streams, or queries where APIs support it.
- `InterruptedException` is not swallowed.
- Tasks rejected or cancelled before running do not leak prepared resources.
- Shared resources are closed only by high-level owners after borrowers finish.
- Races between completion, timeout, cancellation, and shutdown are coordinated.
- Metrics exist demonstrating active resources drop after tasks end.
- Tests exist for success, exception, timeout, cancellation, and cleanup failure.

Releasing resources is part of the processing flow, not an afterthought placed behind business logic. When ownership and lifetimes are clearly designed, applications can finish requests cleanly across success, error, timeout, and cancellation; scarce resources are returned on time, and incidents do not silently accumulate over repeated executions.
