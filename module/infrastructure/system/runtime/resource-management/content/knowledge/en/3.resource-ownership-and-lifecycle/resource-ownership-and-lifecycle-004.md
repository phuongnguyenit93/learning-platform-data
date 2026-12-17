# Resource Lifetime and Scope-Based Reclamation Principles

## Objectives

A runtime resource needs a clear starting point of use, an entity responsible for managing it, and a clear termination condition. If a resource is allocated within a scope but not reclaimed when that scope ends, the application may hold file descriptors, sockets, database connections, buffers, or native memory longer than needed. When the bug repeats per request or per task, the amount of retained resources can grow steadily until the system bottlenecks or hits limits.

In the runtime resource management module, ownership and lifecycle are the foundation for controlling CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. This lesson helps learners:

- Distinguish variable scope, object lifetime, and the lifecycle of resources external to the JVM.
- Identify who owns a resource, who merely borrows it, and when ownership is transferred.
- Design allocation, usage, and reclamation according to request, task, transaction, session, or application scope.
- Use deterministic resource-closing mechanisms, even under errors, timeouts, or task cancellation.
- Recognize cases where resources are shared, pool-managed, or used asynchronously.

## 1. Resource Lifetime and Lifecycle

**Lifetime** is the interval during which a resource remains valid and permitted for use. **Lifecycle** describes the states and transitions of a resource, from the moment it is created or granted usage rights until it is closed, returned, released, or transferred.

A typical lifecycle consists of these steps:

1. **Acquire**: allocate a new resource or receive usage rights to a resource from another owner.
2. **Use**: use the resource within the permitted scope.
3. **Release**: close, free, or return the resource to the managing entity.
4. **Verify**: confirm that the resource has been reclaimed or is no longer in use.

For example, a request opens a config file, reads its contents, and finishes. The file must be closed immediately after reading completes, even if reading throws an exception. Another request borrows a connection from a connection pool and must return the connection to the pool upon completion; that request does not own the pool and must not close the shared pool.

Lifetime does not necessarily coincide with variable declaration scope. A variable may go out of block scope while the object is still referenced elsewhere. Conversely, a file or socket may already be closed even while a Java variable still holds a reference to its wrapper. Therefore, one cannot look solely at whether a variable remains in scope or has left scope to conclude whether a resource has been freed.

### Common scopes

| Scope | Example | Appropriate termination point |
| --- | --- | --- |
| Expression or block | Temporary file used only for a single read | When the processing block completes |
| Single operation | Buffer serving a single encryption or decryption | When the operation ends |
| Single request | Borrowed connection, request context, and counters | When the response completes or request is cancelled |
| Single transaction | Statements, cursors, and transaction resources | When commit or rollback completes |
| Single task | Resources private to a background task | When the task completes, fails, or is cancelled |
| Single session | State and resources tied to a user session | When the session expires or is closed |
| Application-wide | Connection pool, scheduler, shared client | When the application stops per shutdown procedure |

Choose the smallest scope that still meets usage needs. A resource with too short a lifetime may be created and destroyed repeatedly, increasing overhead. A resource with too long a lifetime may occupy capacity, hold idle connections, or carry stale state into another request. The goal is to match lifetime to actual ownership duration.

## 2. Ownership: Who Is Responsible for Reclamation?

**Ownership** determines the component responsible for managing a resource's lifecycle. A clear design must answer three questions:

- Who creates the resource or acquires it from a pool?
- Which component is permitted to use it and which component merely borrows it?
- Who must close, release, or return the resource when work ends?

An easy-to-apply principle is: each resource has a single owner responsible for reclamation at any one time. Other components may borrow the resource within the duration and conditions defined by the owner. If ownership is transferred, the handoff must be explicit so the receiver takes over responsibility.

### Owning and borrowing resources

Suppose a service has a shared connection pool:

- The application bootstrap component creates the pool and owns the pool's lifecycle.
- A request borrows a connection from the pool.
- The request uses the connection during a transaction and then closes the connection wrapper to return it to the pool.
- The application management component closes the pool on shutdown.

A request must not close the pool because doing so affects other requests. Conversely, if a request fails to return the connection, the pool gradually runs out of available connections.

The contract can be described in a table:

| Action | Owner | Borrower |
| --- | --- | --- |
| Create resource | Permitted | Usually not |
| Use within granted duration | Yes | Yes |
| Close entire resource | Responsible | No, unless a transfer contract specifies otherwise |
| Return lease or handle to owner | Not applicable if owning | Responsible |
| Transfer ownership | Must hand over explicitly | Only becomes owner after receiving handoff |

For APIs with potentially misleading method names, read the API contract. For instance, `close` on a connection issued by a pool usually means returning the connection to the pool, whereas `close` on the pool itself means stopping and freeing the pool itself.

### Avoiding ambiguous ownership

Design bugs often emerge when multiple components each assume another component will reclaim the resource:

- A function creates a socket without specifying who closes the socket.
- A function returns an opened stream, yet documentation does not state that the caller must close it.
- A callback retains a buffer after the calling function has returned the buffer to the pool.
- Multiple components call `close` on the same object without a safe convention.

Make ownership explicit in API names, return types, documentation, and code structure. If a function returns an opened resource, the contract must state that the receiver takes ownership and must close it. If a function only borrows a resource, state the borrow duration and forbid storing or using it after the scope ends.

## 3. Scope-Based Reclamation in Java

For resources implementing the **AutoCloseable** interface, Java provides the **try-with-resources** statement to close resources deterministically when the block ends. This mechanism handles normal control flow as well as exceptions or returns.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class ConfigReader {
    public String readFirstLine(Path path) throws IOException {
        try (BufferedReader reader = Files.newBufferedReader(path)) {
            return reader.readLine();
        }
    }
}
~~~

In the example, `reader` is created and owned inside the `try` scope. Whether the method returns a result or throws an `IOException`, Java still calls `close` on `reader` before leaving the block. The reader does not need to write separate close branches for each path.

When multiple resources appear in the same `try-with-resources` statement, they are closed in reverse order of initialization. For example, if you open a stream and wrap it in a reader, the reader closes first, and then the underlying stream is closed. Note that wrappers may already close the underlying resource; use classes and closing contracts designed to work together.

### Using finally when an API does not support AutoCloseable

If a resource does not implement `AutoCloseable` or requires a specialized release call, use `try`/`finally`:

~~~java
Lock lock = sharedLock;
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
~~~

A lock is not a file or socket, yet it is also a synchronization resource that must be returned. If `unlock` is skipped on an exception, other threads may wait forever. For semaphores, an acquired permit must likewise be released in `finally`.

### Closing in dependency order

When resource A depends on resource B, A must be closed before B. For example, a reader depends on an underlying stream. When using `try-with-resources`, declare resources in creation order so Java closes them in reverse order.

~~~java
try (java.io.InputStream input = Files.newInputStream(path);
     java.io.BufferedReader reader = new java.io.BufferedReader(
         new java.io.InputStreamReader(input))) {
    process(reader.readLine());
}
~~~

Here `reader` is created after `input` and is therefore closed first. In practice, wrappers typically close the underlying stream as well; declaring the stream separately is only necessary if the contract or processing structure requires it. Avoid closing a resource twice if the API does not guarantee idempotent `close`.

## 4. Applying Scopes by Runtime Resource Type

Not all resources are reclaimed by the same operation. Distinguish garbage-collector-managed memory, native resources with explicit close operations, pool-managed resources, and quota-granted capacity.

### Heap objects and references

Objects on the heap are usually reclaimed by the JVM when no longer reachable and the collector decides to perform garbage collection. Reclamation timing is not guaranteed to coincide with the end of a block. Leaving scope merely makes a local variable unused; the object can still survive if references remain from fields, collections, caches, listeners, callbacks, or background tasks.

For example, an unbounded cache can retain millions of objects even after every request has finished. The issue here is references keeping objects alive too long, not a missing `close` call. The fix is to identify the cache owner, set size limits or TTLs, evict expired entries, and avoid holding request references in long-lived objects.

Do not call `System.gc()` as a scope-based reclamation mechanism. It does not guarantee that a specific object will be freed immediately. Manage references and capacity limits according to the actual business lifecycle.

### Off-heap and native memory

Off-heap memory can come from direct `ByteBuffer`s, native libraries, mapped memory, or custom memory management APIs. This memory may reside outside the heap yet still consumes RAM and is bounded by container or process limits.

Do not assume that dropping a Java reference will free native memory immediately. With APIs providing `close` or a closeable arena/scope, allocate the memory within an explicit scope and close that scope once all usage operations have ended. With other APIs, follow the exact release mechanism provided by the library; do not rely on internal JVM tricks to force reclamation.

If a buffer is passed to an asynchronous task, the ownership scope must extend until the last task stops accessing the buffer. Returning the buffer to a pool or closing an arena before then can cause data corruption, access to freed memory, or process crashes.

### Files, streams, and sockets

File descriptors and sockets are finite OS resources. Every open operation needs a corresponding close path. Use `try-with-resources` for streams, readers, writers, channels, or sockets when the API supports `AutoCloseable`.

~~~java
import java.io.IOException;
import java.net.Socket;

public class ClientCall {
    public void sendRequest(String host, int port) throws IOException {
        try (Socket socket = new Socket(host, port)) {
            socket.setSoTimeout(2_000);
            writeRequest(socket.getOutputStream());
            readResponse(socket.getInputStream());
        }
    }

    private void writeRequest(java.io.OutputStream out) throws IOException {
        out.write("ping\n".getBytes(java.nio.charset.StandardCharsets.UTF_8));
        out.flush();
    }

    private void readResponse(java.io.InputStream in) throws IOException {
        int firstByte = in.read();
        if (firstByte == -1) {
            throw new IOException("Peer closed the connection");
        }
    }
}
~~~

The socket is closed when the method completes or fails. Read timeout avoids waiting indefinitely on reads; timeouts do not replace closing the socket. For long-lived connections, the owner may be a client or session; a policy is needed to close it when the session expires or the application shuts down.

### Connection pools and leases

The pool owns physical connections and manages reuse. A request only receives a lease or handle for the duration needed. Upon completion, the request closes the handle per the pool contract to return the connection to a reusable state.

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        performDatabaseWork(connection);
        connection.commit();
    } catch (Exception error) {
        connection.rollback();
        throw error;
    }
}
~~~

With JDBC, closing a `Connection` obtained from a `DataSource`/pool typically returns the connection to the pool instead of closing the physical connection. Pool configuration belongs to application scope and must be closed when the application stops. Never create a new pool per request, and never close the pool from request-handling code.

Transactions also have their own scope. Statements, `ResultSet`s, and connections must be closed or returned promptly; transactions must commit or rollback before the connection returns to the pool. Returning a connection with an unfinished transaction can leak state or cause errors for subsequent requests.

### Pooled buffers and borrowed resources

A buffer allocated from a pool may need to be returned via `release()`, `close()`, or a library-specific call. Follow the exact contract rather than assuming every buffer frees itself.

~~~java
BufferLease lease = bufferPool.acquire();
try {
    ByteBuffer buffer = lease.buffer();
    encodeMessage(buffer);
    send(buffer);
} finally {
    lease.close();
}
~~~

The example illustrates a closeable lease returning a buffer. If `send()` merely places the buffer into an asynchronous queue and will read it after the method returns, closing the lease here is premature. In that case, transfer ownership of the lease to the sending callback or task and close only after the task completes or is safely cancelled.

### Threads, tasks, and CPU

CPU is not an object you can `close` like a file, yet CPU time is a finite capacity that must be bounded. A task needs an execution scope, a deadline, cancellation conditions, and an entity responsible for waiting on or reclaiming it.

Threads and executors also have lifecycles. Shared executors are usually owned by the application; a request submitting a task to an executor only owns its task. A request must not shut down a shared executor upon completion.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(8);
try {
    runApplication(executor);
} finally {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

The snippet illustrates executor lifecycle at application scope. In real services, initialization and shutdown should reside in framework lifecycle hooks or the application management component. Never place this shutdown block inside individual requests if the executor is shared.

Cancelled tasks must stop cooperatively: check interrupts, set I/O timeouts, and release resources in `finally` or `try-with-resources`. Calling `cancel` does not guarantee all I/O operations or native code stop immediately. Reclaim buffers or connections only after confirming the task is no longer accessing them.

## 5. Nested Scopes and Ownership Transfer

Applications often have nested scopes. An application owns a pool; a request borrows a connection; a transaction uses the connection; a query creates a statement and result set. When the transaction ends, statements and result sets must close before the connection returns to the pool. When the application shuts down, the pool is then closed.

<pre>
Application
└── Connection pool (application-owned)
    └── Request (borrows connection)
        └── Transaction
            ├── Statement
            └── ResultSet

End of query: close ResultSet and Statement
End of transaction: commit/rollback
End of request: return connection to pool
Application shutdown: close connection pool
</pre>

A child scope must not keep a resource after its parent scope has ended, unless ownership is explicitly transferred. If a request spawns a background task that continues using a connection after the response completes, the connection no longer belongs to the request's lifetime. Ownership must be transferred to the task and the task must have its own deadline, cancellation, and cleanup; it is usually better for the background task to borrow resources within its own execution scope.

### Transfer rules

When transferring ownership, determine:

1. When the receiving side assumes responsibility.
2. Whether the handing-over side is still permitted to use the resource.
3. Who reclaims it if the transfer fails.
4. What happens when the receiving task is cancelled or fails to start.

Without a transfer, the creating or acquiring party remains the owner and must close the resource. Do not rely on implicit assumptions like “the callback will definitely close it”; handle the case where the callback never runs.

### Shared resources

Some resources are used concurrently by multiple requests. In such cases, one owner manages the shared lifecycle, while users receive bounded handles or access rights. For example:

- A shared HTTP client is created by the application and closed on shutdown.
- Each request uses the client to send requests without closing the client.
- A shared cache has an eviction policy and size limit.
- A shared scheduler accepts tasks; each task still has its own state and deadline.

If a library uses reference counting, every `retain`/`acquire` must have a matching `release`. Avoid releasing twice or forgetting to release on error branches. Reference counting is only safe when the API contract and synchronization rules are well understood.

## 6. Common Scope Management Mistakes

| Mistake | Consequence | Redesign approach |
| --- | --- | --- |
| Opening file/socket without closing in exception branch | Growth in open file descriptors or sockets | Use `try-with-resources` or `finally` |
| Request closes shared pool | Other requests lose connections | Only application-scoped owner closes the pool |
| Request forgets to return connection | Pool runs out of available connections | Place connection in `try-with-resources`; configure acquisition timeout |
| Background task uses buffer after return to pool | Data overwritten or invalid memory access | Transfer lease to task and return after task ends |
| Cache holds objects indefinitely | Heap growth and heavy GC activity | Set size limits, TTL, and eviction policy |
| Task does not check interrupt or timeout | Lingering tasks holding threads and resources | Design cooperative cancellation and I/O deadlines |
| Shared executor shut down per request | Subsequent requests cannot submit tasks | Put executor in application lifecycle |
| Resource closed inconsistently in multiple places | Double close, state corruption, or race condition | Designate one owner and transfer contract |
| Relying solely on GC to free native resources | External JVM resources retained longer than expected | Use deterministic close/release APIs |

Another common mistake is creating a resource in a local scope and storing it in a static field or singleton without a termination policy. Moving the reference into a long-lived object extends the resource's lifetime. If sharing is genuinely needed, the long-lived owner must have limits, health checks, timeouts, and an explicit shutdown lifecycle.

## 7. Observing and Verifying Lifecycle

Ownership is only useful when it can be verified while the application runs. Record counts of opened, in-use, waiting, and returned resources. Metrics should be tagged by resource type and scope, while avoiding user IDs or sensitive data in metric labels.

| Resource type | Metrics to track | Anomaly signals |
| --- | --- | --- |
| File descriptor/socket | Open count, create/close rate, open failures | Open count rises steadily even after load drops |
| Connection pool | Active, idle, pending, acquire timeouts, connection hold time | Active stays at max, pending grows, or hold time rises |
| Buffer/off-heap | Allocated capacity, in-use, lease count, release count | Capacity does not drop after tasks finish |
| Heap | Used heap, allocation rate, GC pauses, retained objects | Live set grows across similar load cycles |
| Thread/task | Thread count, running/waiting tasks, cancelled tasks, completion time | Queue grows, threads don't drop, or tasks exceed deadlines |
| Semaphore/permit | Permits used, permits remaining, wait time | Permits not returned or wait times lengthen |

A practical test is to run steady load, stop load, wait for remaining work to finish, and observe resources. Temporary resource counts may rise under high load; what matters is whether short-scoped resources return to baseline after load ends.

To investigate a pool:

1. Note maximum limits and acquisition timeouts.
2. Observe active, idle, and pending counts under load.
3. Record lease or connection hold times.
4. Stop load and wait for running requests/tasks to finish.
5. Check whether resources are returned and pending count returns to zero.

For files and sockets, compare open handle counts before and after a load cycle. For heap, distinguish reachable objects from native memory; heap dumps do not capture all off-heap regions. For tasks, test both completed and cancelled tasks and ensure cleanup occurs in both cases.

Do not conclude a memory leak from a single high heap measurement. The heap may retain allocated regions for reuse; examine post-GC live set trends, object-retaining references, and native/container metrics. Similarly, a connection pool keeping configured idle connections is not automatically a leak; compare against configured bounds and expected behavior.

## 8. Designing a Safe Scope

When designing an operation that uses resources, apply this sequence:

1. **Choose the owner**: identify the component creating or receiving the resource and responsible for ending its lifecycle.
2. **Choose the scope**: set a lifetime just sufficient for the work, such as a request, transaction, or task.
3. **Bounded acquisition**: set timeouts, quantity limits, or appropriate deadlines so waits are not infinite.
4. **Keep usage within scope**: do not store handles externally without transferring ownership.
5. **Cleanup on every path**: use `try-with-resources`, `finally`, or lifecycle hooks; handle exceptions, timeouts, cancellation, and shutdown.
6. **Close in dependency order**: child resources close before parent resources.
7. **Verify**: measure acquire and release counts and detect persistent divergence.

Example of a request-handling method borrowing a connection and a semaphore permit:

~~~java
public Result handle(Request request) throws Exception {
    if (!concurrencyLimit.tryAcquire(500, TimeUnit.MILLISECONDS)) {
        throw new TimeoutException("Request capacity is exhausted");
    }

    try {
        try (Connection connection = dataSource.getConnection()) {
            connection.setNetworkTimeout(
                commandExecutor,
                2_000
            );
            return executeRequest(connection, request);
        }
    } finally {
        concurrencyLimit.release();
    }
}
~~~

In the example, the request borrows one permit and one connection. The permit is always returned in `finally`; the connection is returned to the pool when the `try` block ends. The pool and semaphore are assumed to be shared resources owned by an application-scoped component. Adapt the example to actual APIs: not every driver supports network timeouts, and a single operation's timeout does not replace the overall request deadline.

## 9. Ownership and Lifecycle Review Checklist

- [ ] Every resource has a clearly identified owner.
- [ ] APIs clearly distinguish owned resources from borrowed resources.
- [ ] Lifetime does not exceed actual usage need.
- [ ] Every acquire operation has a corresponding release operation.
- [ ] Cleanup runs on normal completion, exception, timeout, and cancellation.
- [ ] Child resources close before parent resources.
- [ ] Buffers, leases, or connections are not returned while tasks are still using them.
- [ ] Shared resources are closed only by the owner at the appropriate scope.
- [ ] Tasks and threads have deadlines, cancellation, and shutdown procedures.
- [ ] Metrics or logs exist to reconcile acquire/release counts and resource hold times.

When ownership, lifetime, and reclamation operations are designed cohesively, the application can release resources on time, limit leaks, and avoid unintentionally retaining shared resources. This provides the basis for load control, timeout placement, and diagnosing resource bottlenecks at both JVM and container levels.
