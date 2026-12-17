# Transferring Ownership Across APIs and Asynchronous Boundaries

A runtime resource can be passed across many functions, classes, and threads during processing. That does not mean every place holding a reference has the right to release the resource. Without clearly defining who is responsible for ending the lifecycle, applications easily run into two opposite bugs: closing a resource too early so another place uses an invalidated object, or failing to close a resource because each component assumes another component will do it.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, ownership is part of controlling the lifecycle of CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. When transferring resources across APIs or asynchronous boundaries, the contract must answer: who owns the resource, when the transfer takes effect, and who must release it on success, failure, timeout, or task cancellation.

## 1. Ownership Is Lifecycle Management Responsibility

Ownership (resource ownership) is the responsibility for managing the usage and lifecycle termination of a resource. The owner must know within what interval the resource remains valid, to whom it may be transferred, and when it must be released.

Three concepts must be distinguished:

- **Reference:** a variable or object that can access the resource. Having a reference does not automatically mean having the right to close or release the resource.
- **Borrow:** a component is permitted to use the resource for an agreed duration without taking responsibility for ending its lifecycle.
- **Ownership transfer:** a component hands over lifecycle management responsibility to another component. After the transfer point, the previous side must not continue using or releasing the resource under normal contract.

For example, a function receiving an `InputStream` to read data may merely borrow the stream. If the function closes the stream itself while the caller still needs to read further, the API has violated the contract. Conversely, a function receiving a stream to process completely and committing to close it when finished can take ownership from the caller.

A resource should have a single logical owner at any given time. Multiple places may hold references to read or operate on it, but closing authority must be clear. If a resource is truly shared, a dedicated sharing protocol is needed, such as reference counting, leases, or a central manager object.

## 2. Ownership Model Across the Lifecycle

A common lifecycle can be described as follows:

1. **Allocation:** a component creates a file handle, socket, buffer, connection, or other resource and becomes the initial owner.
2. **Local usage:** the owner uses the resource or lends it to other components within the contract scope.
3. **Transfer:** the owner transfers responsibility to an API, task, queue, or consumer.
4. **Post-transfer usage:** the receiver continues processing and managing the resource.
5. **Release:** the final owner closes it, returns it to a pool, or decrements the reference count according to protocol.

The basic states can be visualized as:

| State | Responsible entity | Usage rights |
|---|---|---|
| Newly allocated | Creating component | Permitted to use |
| Currently lent | Original owner | Borrower may use within agreed scope |
| Transferring | Per API contract | Must clearly determine whether the handoff has been accepted |
| Transferred | Receiving side | Receiver may use and is responsible for releasing |
| Closed/reclaimed | No active owner | Any further use is invalid |

Transferring does not necessarily create a copy. With a stream, socket, or direct buffer, the receiver usually continues working on the same underlying resource. Therefore, the sender must stop using the resource after a successful handoff.

A useful rule is: **every resource must have a clear path from creation to exactly one lifecycle termination point**. If there are multiple exit paths such as success, exception, timeout, and cancellation, all of them must converge on an appropriate release mechanism.

## 3. Designing Ownership Contracts for Synchronous APIs

A synchronous API can specify one of three primary contracts.

### 3.1. APIs that only borrow the resource

The caller retains ownership and closing responsibility. The API only uses the resource while the call is executing and does not store the reference for use after returning.

Example:

```java
static long countBytes(InputStream input) throws IOException {
    // Function only borrows input and does not close it.
    long total = 0;
    byte[] buffer = new byte[8192];

    int read;
    while ((read = input.read(buffer)) != -1) {
        total += read;
    }
    return total;
}

try (InputStream input = Files.newInputStream(path)) {
    long size = countBytes(input);
    // Caller can still continue using input here.
}
```

The contract of `countBytes` must state clearly that the function does not close the stream and does not retain the stream after returning. The caller closes the stream with `try-with-resources`.

### 3.2. APIs that take ownership

The caller transfers ownership to the API. The API is responsible for releasing the resource whether processing succeeds or throws an exception.

```java
static long countBytesAndClose(InputStream input) throws IOException {
    try (InputStream owned = input) {
        long total = 0;
        byte[] buffer = new byte[8192];

        int read;
        while ((read = owned.read(buffer)) != -1) {
            total += read;
        }
        return total;
    }
}
```

After calling `countBytesAndClose`, the caller must not read or close the stream in normal flow anymore. Function names and documentation should clearly indicate that the function takes ownership. In practice, prefer APIs whose contracts are easy to recognize rather than forcing users to infer behavior from implementation.

### 3.3. APIs that create and return a resource

When an API allocates and returns a resource to the caller, ownership transfers from the API to the caller at the moment the result is successfully returned.

```java
static InputStream openReport(Path path) throws IOException {
    return Files.newInputStream(path);
}

try (InputStream report = openReport(path)) {
    consume(report);
}
```

Documentation must state that the caller must close the returned stream. If the API returns a wrapper, state clearly whether closing the wrapper closes the underlying resource. For instance, closing a `BufferedInputStream` usually closes the underlying stream it wraps; callers need to know that the wrapper owns the underlying stream's lifecycle.

### 3.4. Contract table to avoid ambiguity

| API form | Ownership after successful call | Who closes or releases? | May reference be kept after return? |
|---|---|---|---|
| `read(input)` borrow only | Caller retains ownership | Caller | No, unless contract explicitly grants a longer borrow duration |
| `consumeAndClose(input)` takes ownership | API receives | API | May hold during processing; must release before completing contract |
| `openResource()` returns new resource | Caller receives | Caller | Yes, within caller-managed lifecycle |
| `submit(resource)` takes async ownership | Task/queue receives after acceptance | Task or discarded-task cleanup component | Yes, within asynchronous processing scope |

Do not reuse a single method for both “borrowing” and “taking ownership” without clear documentation conventions. An understandable API must define behavior on both success and failure.

## 4. Organizing Release in Java

Java does not have a static ownership type system like some languages with a borrow checker. Therefore, responsibility is typically expressed through interfaces, API names, documentation, and control structures.

### try-with-resources for scope-owned resources

For resources implementing `AutoCloseable`, `try-with-resources` helps guarantee `close()` is called upon exiting the scope, even when exceptions occur.

```java
try (Socket socket = new Socket(host, port)) {
    InputStream input = socket.getInputStream();
    OutputStream output = socket.getOutputStream();
    handle(input, output);
}
```

Pay attention to the ownership relationship between wrappers and underlying resources. If closing a wrapper closes the underlying stream, do not let two independent components take closing responsibility without a contract. Repeated closing is only safe if the specific resource type and API promise it; do not assume every `close()` is idempotent.

### Returning resources to a pool

For connection pools, releasing usually means returning the connection to the pool rather than closing the physical socket. The owner of the connection lease must call `close()` promptly so the pool reclaims usage rights and reuses the connection.

```java
try (Connection connection = dataSource.getConnection()) {
    runQuery(connection);
} // Connection is returned to the pool per the JDBC pool contract.
```

If a connection is held across multiple API layers, clearly specify which layer is responsible for closing it. Holding a connection while unnecessarily waiting on asynchronous work can exhaust the pool even when CPU remains low.

### Using wrappers to express ownership

Resource-wrapping types can be created so names and APIs express responsibility:

```java
final class OwnedInput implements AutoCloseable {
    private final InputStream input;

    OwnedInput(InputStream input) {
        this.input = Objects.requireNonNull(input);
    }

    InputStream stream() {
        return input;
    }

    @Override
    public void close() throws IOException {
        input.close();
    }
}
```

This wrapper does not automatically prevent callers from retaining the inner `InputStream` after closing. It only makes the ownership contract clearer; documentation must still forbid use after `OwnedInput` has closed. In real designs, access APIs can be restricted or closed state checked to detect errors early.

## 5. Transferring Ownership Across Asynchronous Boundaries

An asynchronous boundary arises when a function submits work to an executor, another thread, an internal queue, a message broker, or a callback invoked at a later time. The key difference is that the resource's lifetime may outlast the scope of the submitting function.

For example, a caller opens a file inside `try-with-resources`, submits the stream to an executor, and exits the scope. When the worker begins reading, the stream may already be closed. This is a use-after-close bug caused by the resource's lifetime being shorter than the task's lifetime.

```java
try (InputStream input = Files.newInputStream(path)) {
    executor.execute(() -> process(input));
}
// Scope ends and input closes; the worker may not have finished reading yet.
```

To transfer properly, pinpoint the exact moment the receiver accepts the work. A common convention is:

- If the submission call returns successfully, the task or queue receives ownership.
- If submission is rejected before acceptance, the caller retains ownership and must decide to retry or release.
- Once ownership is received, the task must release the resource whether processing succeeds or fails.
- If the task is cancelled or removed from the queue before running, the component removing the task must release the resource held by the task.

This rule must be documented in the API contract, because not all libraries or queues share the same semantics for acceptance, cancellation, and task cleanup.

### 5.1. Transferring ownership to an executor

The example below uses `ExecutorService.submit` and models the contract: if `submit` returns a `Future`, the task was accepted and took ownership; if the executor rejects and throws `RejectedExecutionException`, the caller still owns the resource. Using `Callable` stores processing exceptions inside the `Future` rather than conflating them with submission rejection errors.

This assumption requires the executor's rejection policy to signal failure when not accepting a task, such as `AbortPolicy`. Some policies like `DiscardPolicy`, `DiscardOldestPolicy`, or `CallerRunsPolicy` when an executor has shut down can drop or alter task execution without throwing an exception. When using such policies, a cleanup mechanism for discarded tasks is required; ownership transfer cannot be inferred solely from `submit` returning.

```java
static Future<Void> submitOwned(
        ExecutorService executor,
        InputStream input) {
    Objects.requireNonNull(executor);
    Objects.requireNonNull(input);

    return executor.submit(() -> {
        try (InputStream owned = input) {
            process(owned);
            return null;
        }
    });
}
```

The caller needs to handle the rejection case:

```java
InputStream input = Files.newInputStream(path);
try {
    Future<Void> result = submitOwned(executor, input);
    input = null; // Ownership transferred; caller does not reuse.
} finally {
    if (input != null) {
        input.close(); // Only close if transfer failed.
    }
}
```

The example illustrates the transfer principle, though production code should encapsulate ownership state in an explicit type rather than using a nullable variable. The core point is that the caller only relinquishes ownership after submission is accepted. The worker closes the resource in `finally` or `try-with-resources` to guarantee cleanup on processing errors.

### 5.2. Tasks cancelled before running

Closing a resource in the `finally` block of `run()` only handles tasks that have actually started running. If a task is sitting in the queue and gets cancelled, discarded, or returned from `shutdownNow()`, `run()` may never be invoked. In that case, the resource held by the task still needs to be released.

A task owning a resource should have two termination paths:

1. **Executed:** the worker uses the resource and closes it in `finally`.
2. **Removed before running:** the queue-managing component invokes cleanup intended for unstarted tasks.

If a race between starting execution and cancellation can occur, synchronize state so only one side wins the right to end the lifecycle. A simple state model is `QUEUED → RUNNING → DONE` or `QUEUED → CANCELLED`. Only transitioning from `QUEUED` to `RUNNING` permits the worker to use the resource; only transitioning from `QUEUED` to `CANCELLED` permits the cancellation path to release it before execution. If the task is already `RUNNING`, the cancellation path must not close the resource being used by the worker unless a separate coordinated cancellation protocol exists.

With an executor using `shutdownNow()`, tasks returned in the unstarted list must be processed according to the application's cleanup contract. Never assume the executor automatically knows how to close files, buffers, or connections held by tasks.

## 6. Ownership in CompletableFuture and Callback Chains

With `CompletableFuture`, work may run after the submitting method returns. Resources must remain valid until the final stage finishes using them. If multiple stages access the same resource, define which stage owns it and which stages merely borrow it.

A common mistake is opening a stream in a short scope and capturing that stream in a lambda. The scope closes before the lambda runs. Another mistake is closing a resource in an early completion callback while another stage is still reading.

Distinguish:

- **Processing completion:** the stage has finished using the resource.
- **Future completion:** the Future has transitioned to a result, failure, or cancelled state.
- **Future cancellation:** does not necessarily mean the running thread has stopped or the resource in use is immediately released.

In particular, `CompletableFuture.cancel()` is not a general-purpose resource-closing mechanism. Cancelling a Future does not guarantee that a running supplier is interrupted; if work is still queued and never runs, a completion handler inside the supplier may never execute either. Consequently, cleanup must be tied to task lifecycle and queue state, not solely to a `whenComplete` callback at the call site.

A good design should specify:

1. Who owns the resource before submitting the stage?
2. Which stage takes ownership when accepted by the executor?
3. If the executor rejects, who closes or retains it for retry?
4. If a stage fails, who closes it?
5. If the Future is cancelled before running, who cleans up the queued task?
6. If cancelled while running, by what mechanism does the worker stop using and release it?

For multi-stage pipelines, a safe approach is usually to pass an independent materialized result between stages, or use a shared lifecycle-managing object with clear rules. Do not pass a short-lived stream or buffer across multiple callbacks without controlling which stage uses it last.

## 7. Ownership Across Queues and Message Brokers

Queues and message brokers stretch the time gap between producer and consumer. Ownership of data and resources must be defined separately on both sides.

### Producer

The producer may retain ownership of the payload until the queue confirms receipt of the data. Once the queue has copied or persisted the payload per contract, the producer may release the original buffer. If the producer sends a reference to shared memory or a zero-copy buffer, send confirmation alone may not permit immediate release; follow the transport library's retain/release or lease contract.

### Consumer

When the consumer receives a message, the consumer is responsible for releasing local resources created to process the message, such as decoding buffers or temporary files. Acknowledging a message to the broker and releasing local resources are two distinct operations:

- **Ack:** confirms delivery status so the broker knows it can complete or delete the delivery per policy.
- **Close/release:** frees runtime resources held by the consumer.

If the consumer acks too early and then fails before completing the work, the message may not be redelivered even though local resources were closed. If the consumer holds messages or buffers too long before acking, in-flight deliveries and memory can grow. The ordering must match the system's delivery semantics and business idempotency.

### Crossing process boundaries

Between two processes or two machines, you usually cannot directly transfer ownership of a Java object or file descriptor as in an in-process call. Systems pass a transferable representation, such as serialized bytes, an object storage key, a message ID, or metadata about a shared resource.

If a message only contains a URI or ID pointing to an external file/object, determine who owns the underlying data, retention period, access permissions, leases, and deletion timing. Successfully sending a reference does not mean ownership of the underlying data was transferred.

## 8. Controlled Sharing: Reference Counting and Leases

Not every resource can be handed to a single exclusive owner. Some libraries allow multiple components to hold usage rights concurrently via reference counting.

With reference counting:

- A component receiving an additional usage right must increment the counter per the API, typically via an operation like `retain()`.
- Each usage right must be terminated exactly once via an operation like `release()`.
- When the count reaches 0, the underlying memory or resource may be freed.
- Do not use the resource after your own reference right has been released.

For example, Netty's `ByteBuf` can use reference counting. When passing a buffer to an asynchronous task, follow the pipeline's contract so the task holds a valid reference and releases it upon completion. You cannot simply capture the buffer in a lambda and assume it stays alive.

Reference counting makes sharing explicit but increases complexity: missing a release causes leaks; extra releases cause use-after-free errors. Check every branch: success, exception, cancellation, and submission rejection.

A lease is another way to manage time-bounded usage rights. A component is allowed to use a connection, lock, or shared resource during the lease interval; once expired or revoked, usage rights end. The using component must stop operating when the lease becomes invalid and must not assume permanent ownership.

Ownership transfer and reference-counted sharing are two distinct contracts. Do not mix them casually for the same resource without clearly defining each retain/release or transfer point.

## 9. Timeouts, Errors, and Cancellation Must Have Cleanup Paths

Asynchronous lifecycles have more branches than a synchronous call. The following table serves as a starting point for contract design:

| Event | Who usually holds ownership? | Action needed |
|---|---|---|
| Resource created successfully | Caller | Use or prepare for transfer |
| API rejects before accepting | Caller | Retry, close, or return to pool as decided by caller |
| Queue/executor accepts task | Task/queue | Receiver ensures cleanup when running or discarded |
| Processing succeeds | Task/consumer | Close, release, or return resource to pool |
| Processing throws exception | Task/consumer | Cleanup in finally path and record error |
| Task cancelled before running | Component removing task | Release resources held by task |
| Timeout while running | Worker currently using resource | Coordinated cancellation, stop using, then cleanup |
| Shutdown with pending tasks | Shutdown-managing component | Clean up unstarted tasks and their resources |

Timeouts must be set according to useful work duration and resource limits. A timeout at the caller does not automatically stop downstream work. If the caller stops waiting while the worker is still running, the worker must still retain ownership until it completes or stops safely.

Similarly, closing a connection actively in use by a worker from another thread can cause errors or unexpected behavior if the API does not support it. A cooperative cancellation mechanism is required: signal cancellation, stop accepting further data, exit the I/O loop, or use a closeable API to wake blocked operations. Only after the worker stops using the resource should cleanup occur per contract.

Implementation principles:

- Every exit path must have an entity responsible for cleanup.
- Use `finally` or `try-with-resources` for resources whose ownership the task has received.
- Do not close resources currently borrowed by another worker without a synchronization protocol.
- Distinguish the timeout for waiting on a result from the timeout of the I/O operation itself.
- Bound hold durations for connections, sockets, and buffers so resources are not held indefinitely.
- Log or emit metrics when tasks are rejected, discarded, expired, or cleanup fails.

## 10. Impact on Runtime Resource Budgets

Unclear ownership directly alters runtime resource utilization.

**Leaks from missing cleanup:** if a task is dropped from a queue without releasing its buffer, off-heap memory can grow even as running task count drops. If connections are not returned to the pool, available connections shrink and new requests must wait.

**Premature closing:** if a caller closes a stream immediately after enqueuing, the worker hits read errors. Retries can generate extra load, tie up threads, and increase latency.

**Holding resources too long:** if tasks sit in a queue while already holding a connection or file handle, resources are occupied without making processing progress. A deep queue can turn into an exhausted pool.

**Unbounded transfers:** if the system accepts unlimited tasks and each task holds a buffer or payload, memory grows with queue depth. Backpressure and queue limits help control the number of concurrently held resources.

The following metrics can be tracked:

| Category | Metric or signal | What to detect |
|---|---|---|
| Queue/task | Queue depth, task age, rejected or cancelled task count | Work holding resources too long or backlog growth |
| Heap/off-heap | Live heap after GC, direct memory, held buffers | Missing cleanup or excessively long buffer hold times |
| Connection pool | Active, idle, pending, connection hold time | Unreturned connections or connections held across waiting tasks |
| File/socket | Open handle count, socket count, lifetime | Missing close or forgotten tasks |
| Thread | Thread count, blocked/waiting state, running tasks | Threads blocked waiting on resources or dependencies |
| Cleanup | Close/release counts, cleanup errors, open resource count | Unhandled lifecycle termination branches |

Attach metrics to task types or owning components to pinpoint where resources are retained. A JVM-wide aggregate number may not show which queue or consumer is driving up hold times.

## 11. Real-World Scenarios and Fixes

### Scenario A: API returns while worker is still reading stream

A caller opens a file in `try-with-resources`, submits a lambda, and exits the scope. The worker reads afterward and gets a stream-closed error.

**Cause:** the caller still closed the resource even though the task needed it after the function returned.

**Fix:** transfer ownership to the task when accepted by the executor; the caller only closes if submission is rejected. The task closes in `finally`. If the executor can discard tasks before running, add a cleanup path for discarded tasks.

### Scenario B: Connection pool exhausts despite low throughput

An API acquires a connection, creates an asynchronous task, and returns a response. Tasks wait in the queue for several minutes before running; connections are held during the entire wait time.

**Cause:** connection ownership was transferred too early or the resource was held during unnecessary wait time.

**Fix:** acquire the connection only when the worker actually begins processing, or strictly bound connection hold duration. Do not pass a borrowed connection from a request thread to a worker if the contract and pool forbid it.

### Scenario C: Direct memory grows after cancelling many tasks

Tasks hold pooled buffers. When cancelling Futures, the suppliers do not run, so the `finally` blocks inside suppliers never execute.

**Cause:** cleanup was attached only to the task's execution path; pre-execution cancellation bypassed that path.

**Fix:** manage task state in the queue and release buffers when tasks are removed prior to execution. If a task has already started running, the worker is responsible for releasing once it stops using the buffer.

### Scenario D: Buffer released twice

The producer releases the buffer after enqueuing, and the consumer also releases it after processing. The queue actually passes only the reference without incrementing reference count or copying.

**Cause:** two components both thought they had authority to terminate the same ownership.

**Fix:** determine whether the queue copies the payload, takes ownership, or only borrows a reference. With reference-counted buffers, retain properly when passing to the consumer and release exactly once per reference.

### Scenario E: Consumer acks message while temporary data keeps growing

A consumer acks early and continues processing a buffer or temporary file. The broker has completed the delivery, while the consumer's runtime resources remain open.

**Cause:** confusing delivery acknowledgement with resource release.

**Fix:** manage delivery state and local resource lifecycle separately. Ack only according to the system's processing semantics while ensuring files, buffers, and connections have independent cleanup paths.

## 12. Testing Ownership Contracts

Do not test business outcomes alone. Verify that resources are closed at the right time and exactly once across critical paths.

A test suite should include:

1. **Synchronous success:** API takes ownership and releases after processing finishes.
2. **Exception:** inject a failure mid-processing and verify cleanup still happens.
3. **Borrowing:** API does not close the caller's resource when only borrowing.
4. **Rejected submission:** caller retains usage or release rights per contract.
5. **Task completes successfully:** worker releases upon completion.
6. **Task cancelled while queued:** resource is cleaned up even though `run()` was never called.
7. **Shutdown:** returned or discarded tasks are cleaned up properly.
8. **Cancellation while running:** worker safely stops using and then releases.
9. **Reference counting:** retain and release counts balance across all branches.
10. **Sustained load:** open connections, files, sockets, and buffers do not grow unboundedly.

Fake resources counting `close()` or `release()` calls can detect missing closes and duplicate closes. For pools, observe active/idle resource counts before and after the test. For task queues, measure pending tasks, discarded tasks, and resources attached to those tasks.

## 13. Process for Designing Ownership for an Asynchronous API

When adding an API that receives a resource and transfers processing elsewhere, follow this sequence:

1. **List resources:** which streams, buffers, connections, sockets, file handles, threads, or leases are held in the task?
2. **Identify initial owner:** which component allocates or receives the resource?
3. **Choose the contract:** does the API borrow, take ownership, or create and return the resource?
4. **Define the transfer point:** is the task accepted upon successful enqueue, upon broker confirmation, or when the consumer starts?
5. **Define pre-transfer failure:** does the caller retain the resource, retry, or release?
6. **Define post-transfer cleanup:** success, exception, timeout, cancellation, queue removal, and shutdown all have a responsible entity.
7. **Verify lifetime:** will the resource remain valid for the entire duration the worker needs it?
8. **Set bounds:** queues, pools, concurrency, and hold times have limits so runtime budgets do not grow unboundedly.
9. **Measure and test:** monitor open resources, hold durations, and cleanup branches.

Before releasing the API, be able to write one clear sentence for each side: “After the call is accepted, which party owns the resource?” and “If the call is not accepted or the task never runs, which party releases it?”. If you cannot answer both questions, the ownership contract is not yet complete.

Proper ownership transfer enables components to coordinate without closing resources prematurely or holding them indefinitely. When API boundaries, queues, and callbacks all clearly designate owners, the application can consistently manage the lifecycle of files, sockets, connections, heap/off-heap buffers, and other runtime resources—even when work ends in failure or cancellation.
