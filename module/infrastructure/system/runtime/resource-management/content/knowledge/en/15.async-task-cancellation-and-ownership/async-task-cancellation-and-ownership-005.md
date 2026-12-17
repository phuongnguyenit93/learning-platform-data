# Closing I/O to Help Stop Waiting Tasks When the API Permits

## Why Interrupt Alone Is Sometimes Not Enough

An asynchronous task may be waiting on a socket read, file I/O, a database, or an HTTP service response. When the caller cancels the task, `Future.cancel(true)` usually sends an interrupt signal to the running thread. However, an interrupt is a cooperative request; it does not forcibly stop every kind of I/O or native call.

Some APIs respond to interrupts by throwing `InterruptedException` or closing a channel. Some APIs allow another thread to close a resource to wake up a blocked operation. Some libraries only support timeouts or dedicated cancel commands; some native calls cannot be stopped safely right away.

Therefore, when the API permits, a more effective way to stop a waiting task is to combine **a cancellation signal, interrupt, and closing the specific I/O resource owned by the task**. Closing the resource can cause the waiting operation to fail and route the task onto its cleanup path. This approach is only safe when ownership is clear: never accidentally close a socket, channel, or connection shared with other tasks.

## 1. Cancellation Is a Stop Request, Not Forced Termination

In Java, cancellation typically involves multiple steps:

1. The caller or coordinator marks the task as cancelled.
2. Send an interrupt if the task is running on an interruptible thread.
3. Close the task's private I/O resource if the API supports closing from another thread to unblock.
4. The task receives the signal via exception, interrupt flag, or callback.
5. The task stops new work and cleans up resources in `finally`/`try-with-resources`.
6. The owner confirms the task has actually terminated and resources have been returned.

`Future.cancel(true)` does not mean all code in the task has stopped immediately. It requests interrupting the executing thread if the task has started; the task might ignore interrupts, be stuck in a native call, or need time for cleanup. The `Future` state may transition to cancelled before the task's code finishes exiting and cleaning up.

Do not release memory leases, connection permits, or resource ownership simply because `cancel()` returned `true`. Only release them once the task is no longer using the resource, or when the API has confirmed the operation was cancelled and the resource was safely closed/reclaimed.

## 2. Distinguishing Interrupt, Timeout, and Close

| Mechanism | Meaning | Limitations |
|---|---|---|
| Interrupt | Sets interrupt status and asks the thread to stop cooperatively | Does not automatically stop all blocking I/O or native calls |
| Timeout | Limits how long an operation waits | On timeout, API may throw an exception; must clean up and stop next steps |
| Close resource | Ends the resource in use; some APIs wake up blocked threads | Only close resources with proper ownership; behavior is API-dependent |
| API-specific cancel | Requests the driver/client/system to abort a specific operation | May be best-effort or depend on server/driver |
| Overall deadline | Limits the entire request/task lifecycle | Must propagate remaining time to each dependency |

These mechanisms complement one another. Timeouts protect tasks from waiting indefinitely; interrupts convey stop signals; closing unblocks certain operations; API-specific cancel asks dependencies to stop processing when supported.

### 2.1. Not Every InputStream Is Guaranteed to Unblock on Close

There is no universal rule that calling `close()` on any `InputStream` from another thread will always wake up a thread blocked in `read()`. Behavior depends on the implementation and I/O type.

With Java's `Socket`, `Socket.close()` closes the socket; a thread blocked reading from the socket will receive a `SocketException` when woken up. With channels implementing `InterruptibleChannel`, the JDK clearly defines behavior on interrupt or when the channel is closed from another thread. With other file/network/native libraries, read the contract and test on the exact version.

Do not call `close()` indiscriminately on shared resources just to wake up one task. If a connection or channel is used by multiple tasks concurrently, closing it can break operations for all borrowers.

## 3. Ownership: Who Has Authority to Close a Resource?

Ownership determines which component is responsible for a resource's lifecycle. In asynchronous tasks, distinguish:

- **Owner**: creates/opens the resource or receives ownership from a pool; responsible for closing/returning it at the right time.
- **Borrower**: uses the resource within a granted scope; must obey the lease contract.
- **Cancellation coordinator**: requests the task to stop and may invoke cancellation hooks to close task-owned resources.
- **Task**: stops using the resource, handles exceptions, and runs cleanup.

Important rules:

1. Every resource has one owner responsible for final cleanup.
2. The cancellation coordinator only closes resources explicitly registered as belonging to that task.
3. Do not close a shared `HttpClient`, connection pool, datasource, or shared socket to cancel an individual request.
4. For resources borrowed from a pool, return the lease via the pool's API; do not close the physical resource yourself if the contract only asks to return the lease.
5. `close()` should be idempotent if the API allows; otherwise, use an ownership token/atomic state to guarantee cleanup happens only once.
6. A task must not continue accessing a resource after ownership has transferred or the resource has been closed.

### 3.1. Private vs. Shared Resources

| Resource | What cancellation should usually target | What to avoid |
|---|---|---|
| A task's private socket | Close that socket to unblock read/write | Closing another task's socket |
| Private `SocketChannel` | Close channel or interrupt blocked thread per contract | Closing a shared channel multiplexed by many tasks |
| Private `FileChannel` | Close the task-owned channel | Closing a channel shared across workers |
| Private JDBC statement | `Statement.cancel()` if driver supports it; close statement/result set per lifecycle | Closing the entire `DataSource` or pool to cancel one query |
| Pooled JDBC connection | Cancel statement; then close logical connection to return to pool when safe | Assuming `Connection.close()` always closes the physical socket |
| HTTP request | Cancel request/future per client API; close response body stream if owned | Closing shared `HttpClient` for a single request |
| Private direct buffer | Stop accessing and return lease to buffer pool | Reusing buffer while I/O is still reading/writing |
| Shared executor | Cancel specific task and stop admission per owner | Shutting down a shared executor from an arbitrary request |

## 4. Closing a Socket to Wake Up a Blocking Read

`Socket.close()` is a clear example of closing a resource to unblock I/O. When one thread is reading from a socket and another thread closes the socket, the pending read fails with `SocketException` when woken up. With `ServerSocket.close()`, a thread blocked in `accept()` is likewise woken up with a socket-closed error.

Example task owning a private socket:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

final class SocketReadTask implements Callable<String> {
    private final InetSocketAddress address;
    private final AtomicBoolean cancelled = new AtomicBoolean();
    private final AtomicReference<Socket> activeSocket = new AtomicReference<>();
    private final int connectTimeoutMillis;
    private final int readTimeoutMillis;
    private final int maxBytes;

    SocketReadTask(InetSocketAddress address,
                   int connectTimeoutMillis,
                   int readTimeoutMillis,
                   int maxBytes) {
        this.address = address;
        this.connectTimeoutMillis = connectTimeoutMillis;
        this.readTimeoutMillis = readTimeoutMillis;
        this.maxBytes = maxBytes;
    }

    void cancelIo() {
        cancelled.set(true);
        Socket socket = activeSocket.get();
        if (socket != null) {
            try {
                socket.close(); // Wake up blocked read on this private socket.
            } catch (IOException closeFailure) {
                // Record sampled metric/log in production applications.
            }
        }
    }

    @Override
    public String call() throws Exception {
        if (cancelled.get()) {
            throw new CancellationException("Task cancelled before start");
        }

        Socket socket = new Socket();
        if (!activeSocket.compareAndSet(null, socket)) {
            socket.close();
            throw new IllegalStateException("Task already owns an active socket");
        }

        try (socket) {
            if (cancelled.get()) {
                throw new CancellationException("Task cancelled before connect");
            }

            socket.connect(address, connectTimeoutMillis);
            socket.setSoTimeout(readTimeoutMillis);

            if (cancelled.get()) {
                throw new CancellationException("Task cancelled before read");
            }

            byte[] bytes = socket.getInputStream().readNBytes(maxBytes);

            if (cancelled.get()) {
                throw new CancellationException("Task cancelled during read");
            }
            return new String(bytes, StandardCharsets.UTF_8);
        } finally {
            activeSocket.compareAndSet(socket, null);
        }
    }
}
```

The coordinator can combine both signals:

```java
SocketReadTask task = new SocketReadTask(
        address, 1_000, 2_000, 8_192);
Future<String> future = executor.submit(task);

// When deadline/caller cancellation occurs:
task.cancelIo();
future.cancel(true);
```

This example illustrates an important race: the task registers the socket into `activeSocket` before starting connect/read; if cancellation arrives before the socket is registered, the `cancelled` flag is still checked after registration and the task will not start I/O. If cancellation arrives while read is blocked, the coordinator closes the task-owned socket to wake up the read. `try-with-resources` remains where the task cleans up normally; `Socket.close()` can be called multiple times without reopening the resource.

If I/O completes right as cancellation arrives, the task may still have produced a result before observing the cancel flag. The orchestration layer must check request/generation/deadline state before committing or returning the result to the caller; closing the socket does not replace validating late results.

In real applications, record errors when closing resources instead of silently ignoring them; bound data size; control connect/read timeouts; and ensure the socket is never shared with another task. `SO_TIMEOUT` applies to socket read operations; connect timeout is passed separately to `connect()`.

## 5. InterruptibleChannel: Clear Contract for NIO

`InterruptibleChannel` is an interface for channels that can be closed when a thread blocked in I/O is interrupted or when the channel is closed from another thread.

For a blocked channel:

- If the thread is interrupted, the channel closes, the thread receives `ClosedByInterruptException`, and the interrupt status is set.
- If another thread closes the channel, the blocked thread receives `AsynchronousCloseException`.

Common classes implementing this contract include `FileChannel`, `SocketChannel`, and several other channels.

```java
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (FileChannel channel = FileChannel.open(
        Path.of("input.bin"), StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);
    while (channel.read(buffer) >= 0) {
        buffer.flip();
        process(buffer);
        buffer.clear();
    }
}
```

If another thread owns the channel and needs to cancel the task, closing the channel can wake up the blocked thread per the `InterruptibleChannel` contract. After receiving the exception, the task must stop using the channel and run cleanup. Do not use a channel after it has been closed.

### 5.1. SocketChannel and Selector

With non-blocking `SocketChannel` managed via a `Selector`, the task typically waits on `select()`. To wake up the selector, call `selector.wakeup()`; this makes a thread inside `select()` return. Afterward, the thread checks cancellation state, cancels keys/closes channels, and cleans up according to the owner.

`SelectionKey.cancel()` marks the key as no longer valid, but should not be treated as the sole mechanism to wake up a thread waiting in `select()`. Combine `wakeup()` when waking up the selector is required and close task-owned channels if connections must terminate.

## 6. Timeout and Close Are Two Different Layers of Protection

Closing resources stops operations when cancellation occurs; timeouts let operations terminate on their own if cancellation never arrives or a dependency is unresponsive. An I/O task should have timeouts at multiple layers:

| Operation | Timeout to consider |
|---|---|
| Socket connect | Connect timeout |
| Socket read | Read timeout or overall deadline |
| Acquiring connection from pool | Acquisition timeout |
| Database query | Query timeout and cancellation API |
| HTTP request | Request timeout, connect timeout, and cancellation |
| Waiting on semaphore/lock | Acquisition timeout |
| Entire task | Overall deadline from receipt to completion |

Do not mechanically add independent timeouts together. If a request has a 3-second deadline and already spent 2 seconds acquiring a connection, the query cannot continue using another 3-second timeout. Pass the remaining time to each dependency.

`Socket.setSoTimeout()` limits the wait time of a single read operation; it does not set a connect timeout and does not automatically bound an entire sequence of multiple reads. If each read can receive partial data and wait again, an overall deadline is needed to prevent a task from extending indefinitely across many small successful reads.

## 7. Behavior by I/O API

### 7.1. HTTP Client

With `java.net.http.HttpClient`:

- A timeout can be set via `HttpRequest.Builder.timeout(Duration)`.
- `HttpClient.send()` is a synchronous API and can throw `InterruptedException` when the thread is interrupted.
- `sendAsync()` returns a `CompletableFuture`; callers can request cancelling the future, but cancellation of the exchange and the remote server stopping processing should not be assumed to be instantaneous.
- If using `BodyHandlers.ofInputStream()`, the caller owns the response body stream and must close it when finished.

Example:

```java
HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

try (InputStream body = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream()).body()) {
    return body.readAllBytes();
}
```

If using an async future, calling `cancel(true)` is a cancellation request. Check the documentation of the running JDK for cancellation behavior and close bodies/resources when a response has already been delivered. Do not close a shared `HttpClient` to cancel a single request.

### 7.2. JDBC

JDBC provides `Statement.cancel()` to request cancelling a running statement if supported by the driver and DBMS. `Statement.setQueryTimeout(seconds)` sets a query timeout according to the driver/JDBC contract. Both must be tested against the actual driver and database.

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setQueryTimeout(3);
    try (ResultSet result = statement.executeQuery()) {
        return mapRows(result);
    }
}
```

If another thread needs to cancel the query, it can call `statement.cancel()` when supported by the driver. Never close the `DataSource` or the entire pool by default to cancel one query. After the statement/result set has been cleaned up, close the logical `Connection` to return it to the pool per contract. Server-side cancellation, post-cancel connection state, and connection reusability depend on the driver/database; monitor the pool and evict broken connections per pool policy.

### 7.3. Files and Streams

With `FileChannel`, the `InterruptibleChannel` contract defines behavior on interrupt/close while blocked. With `InputStream` or other file libraries, behavior when closing from another thread depends on the implementation. Read the specific documentation and test on the target deployment OS/JDK.

Do not close a stream being read concurrently by multiple consumers unless ownership allows it. If you need to cancel one consumer, give that consumer its own stream/channel or an abstraction with a dedicated cancellation handle.

### 7.4. Asynchronous Channels

With `AsynchronousSocketChannel`, read/write operations return a `Future` or use a `CompletionHandler`. Cancelling the `Future` requests cancelling the operation; closing the channel causes pending operations to terminate with an asynchronous close error per contract. The completion handler must distinguish successful completion, failure, and cancellation so buffers/leases are cleaned up exactly once.

### 7.5. Native and Foreign Function Calls

You cannot assume interrupting or closing a Java wrapper will safely stop a running native function. You need a dedicated cancellation API from the library, a native-layer timeout, or a design enabling native calls to check cancellation. If unsupported, the task may only stop after the native call returns.

Do not free native memory or handles while a native function can still access them. Premature freeing can cause use-after-free, memory corruption, or process crashes.

## 8. Race Between Cancellation and Resource Registration

A common bug occurs when cancellation arrives right as the task is opening a resource:

1. The task checks `cancelled == false`.
2. The coordinator sets `cancelled = true` but sees no resource yet to close.
3. The task opens the socket/channel and starts reading.
4. No new cancellation event arrives to close the resource; the task blocks.

To avoid this race, the task must publish its owned resource via a thread-safe handle and re-check cancellation after registration. The socket pattern in section 4 does this with an `AtomicReference` and a double flag check.

With a general abstraction, you can use a `CancellationScope` with `register(resource)` and `cancel()` operations. The scope's contract must ensure:

- If already cancelled before registering, the newly registered resource is closed immediately and never used.
- If cancel happens concurrently with register, one of the two sides closes the resource.
- If the task unregisters the resource before cancellation, the coordinator no longer closes it.
- If cancel already closed the resource, the task does not continue using it.
- Cleanup does not run twice if the resource does not support idempotent closing.

Do not use a standalone boolean variable without synchronizing with the resource registration step. Cancellation state and active resources must share an explicit coordination protocol.

## 9. Cleanup and Returning Ownership at the Right Time

### 9.1. `try-with-resources` for Normal Cleanup

`try-with-resources` ensures `close()` is invoked when exiting the block normally or via an exception. When cancellation closes the resource from another thread, the task still flows through the `finally`/close path to exit the scope.

```java
try (Socket socket = openSocket()) {
    performRequest(socket);
} // closes on success, error, or exception.
```

If the cancellation coordinator can also call close, know whether the close API is idempotent. For non-idempotent resources, use an owner/close-once guard so only one party performs the final release.

### 9.2. Do Not Return Buffers While I/O Is Still Using Them

If direct buffers are pool-managed, the task holds the lease until I/O completes or is cancelled and callbacks confirm no further buffer access. Returning the buffer to the pool immediately upon calling `Future.cancel(true)` can allow the task or native I/O to keep writing into memory already reassigned to another task.

With asynchronous I/O, buffer ownership must last until the completion/cancellation callback per the API contract. Do not infer that a cancelled future means the kernel or native layer has stopped accessing the buffer.

### 9.3. Logical Close vs. Physical Close

For connection pools, `Connection.close()` usually returns the logical connection to the pool rather than immediately closing the physical socket. This is only safe after statements/result sets and running operations have finished per the driver/pool contract. Closing a physical connection from outside the pool can break another borrower if connections are misused.

## 10. Deadlines, Cancellation Tokens, and Task State

A task should have explicit states:

| State | Meaning | Action |
|---|---|---|
| `NEW` | Not started yet | Can cancel before allocating resources |
| `RUNNING` | Processing | Check cancellation at checkpoints |
| `WAITING_IO` | Waiting on I/O | Use timeouts and close task-owned resources if API supports |
| `CANCEL_REQUESTED` | Stop request received | Do not start new work; issue interrupt/close |
| `CLEANING_UP` | Closing resources/returning leases | Do not reassign resources to another task before safe cleanup |
| `COMPLETED` | Finished successfully | Results committed |
| `FAILED` | Finished with error | Record cause and clean up |
| `CANCELLED` | Stopped and cleanup done | Can release ownership and permits |

`CANCEL_REQUESTED` differs from `CANCELLED`: sending a request does not mean the task has stopped. Transition to `CANCELLED` only after the task exits and resource cleanup completes.

Deadlines should be propagated across all steps. If the deadline has expired, do not start new I/O. If waiting on I/O, use appropriate timeouts or cancellation hooks; then verify the task actually stopped before returning permits.

## 11. Example Coordinating Future, Timeout, and Resource Close

```java
ExecutorService executor = Executors.newFixedThreadPool(8);
SocketReadTask task = new SocketReadTask(
        address, 1_000, 2_000, 8_192);
Future<String> future = executor.submit(task);

try {
    return future.get(3, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    task.cancelIo();       // Close task-owned socket to unblock I/O if waiting.
    future.cancel(true);   // Also send interrupt to the worker.
    throw timeout;
} catch (InterruptedException interrupted) {
    task.cancelIo();
    future.cancel(true);
    Thread.currentThread().interrupt();
    throw interrupted;
}
```

This snippet illustrates issuing both signals when the caller's deadline expires or it is interrupted. In production, the executor is a resource with its own owner and must be shut down according to the service lifecycle; do not create and abandon an executor per request.

`Future.get(timeout)` only limits how long the caller waits for the result. On timeout, it does not automatically stop the task; therefore the code calls `cancelIo()` and `cancel(true)`. Conversely, `cancel(true)` does not prove cleanup finished either. If the caller needs to know precisely when the task stopped, the task should emit a separate completion signal from `finally`, and the cancel-before-start path must be handled separately.

## 12. Observing and Testing Cancellation

Recommended metrics:

| Metric | Purpose |
|---|---|
| Cancellation requested | Count of stop requests from callers/deadlines/shutdown |
| Cancellation completed | Count of tasks actually terminating after cleanup |
| Cancellation latency | Time from request until the task stops completely |
| I/O close count/failure | Count of resources closed to unblock and close errors |
| Timeout by dependency | Distinguish connect/read/query/request timeouts |
| In-flight task age | Detect tasks waiting abnormally long |
| Resource lease active | Connections/buffers/files/channels still held |
| Late completion | Results returned after task was cancelled or deadline expired |

### 12.1. Testing Critical Races

1. Cancel before the task starts.
2. Cancel between creating the resource and registering its handle.
3. Cancel right before starting read.
4. Cancel while the socket/channel is blocked.
5. Timeout occurs on its own before caller cancellation.
6. Resource close throws an exception.
7. I/O completes concurrently with cancellation.
8. Repeated cancel calls.
9. Task is interrupted but the library does not respond.
10. Executor shutdown while tasks are waiting on I/O.

Verify after each test: did the task terminate within expected bounds; were resources closed/returned exactly once; were no buffers reused prematurely; did the connection pool not leak; was the interrupt flag preserved when required; did no late callback/response overwrite the cancelled state?

## 13. Common Design Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Calling only `Future.cancel(true)` | Task may remain blocked in APIs not responding to interrupts | Combine timeouts and API-specific close/cancel when supported |
| Closing shared socket/client/pool | Breaks other tasks | Only close task-owned resources or private handles |
| Assuming every `InputStream.close()` unblocks read | Task may remain stuck | Check implementation contract; use APIs with clear semantics |
| Closing connection pool to cancel one query | Affects the entire service | Cancel the specific statement/request |
| Releasing permit immediately when cancel is requested | Task still runs and holds resource | Release after task actually stops/cleans up |
| Returning direct buffer before async I/O ends | Use-after-reuse and data overwrite | Hold lease until completion/cancel confirmation |
| Using timeouts only at the caller | Background task keeps running after caller stops waiting | Pair timeouts with cancellation and resource close |
| Cancelling before resource is published without re-checking | Resource opens post-cancellation with nobody closing it | Use registration protocol and check cancelled after register |
| Swallowing `InterruptedException` | Shutdown/cancellation does not propagate | Restore interrupt or exit per contract |
| Treating Future cancelled as task terminated | Cleanup may still be unfinished | Track actual completion from worker/finally |
| Freeing native memory while native call runs | Memory corruption/crash | Wait for API confirmation of stop before freeing |

## 14. Cancellation and Ownership Design Checklist

Before shipping asynchronous tasks to production, confirm:

1. Who owns the socket/channel/stream/statement/buffer/connection lease?
2. Is the resource private to the task or shared?
3. How does the API respond to interrupt, close, timeout, or dedicated cancel per contract?
4. Are there connect/read/query/request timeouts and an overall deadline?
5. Is cancellation state checked before the task enters blocking I/O?
6. Are races between cancel and resource registration handled?
7. Is resource close idempotent; if not, who guarantees closing exactly once?
8. Does the task clean up in `finally`/`try-with-resources`?
9. Are buffer/connection permits returned only after I/O has truly stopped using the resource?
10. Is `InterruptedException` handled properly and never swallowed?
11. Is `Future` cancellation distinguished from task termination?
12. Are there metrics for cancellation latency, close failures, timeouts, and resource leases?
13. Are there tests for cancel before start, during connect/read, at completion, on timeout, and during shutdown?

## Conclusion

Closing I/O can help stop a waiting task when the API explicitly defines that behavior, such as closing a `Socket` to wake up a blocked read or closing an `InterruptibleChannel` to terminate a waiting operation. However, `close()` is not a universal cancellation mechanism for every `InputStream`, driver, HTTP client, or native call. You must check contracts and test against the exact implementation.

Design cancellation around ownership: the task registers the resources it owns, the coordinator issues cancellation/interrupts and closes only task-owned resources, and the task handles exceptions and cleans up in `finally`. Combine timeouts and deadlines so nothing waits indefinitely; never close shared pools/resources, never return buffers/permits before I/O actually ends, and never treat `Future.cancel(true)` as proof the task finished cleanup. That way, cancellation cleanly frees workers and resources without breaking other tasks.
