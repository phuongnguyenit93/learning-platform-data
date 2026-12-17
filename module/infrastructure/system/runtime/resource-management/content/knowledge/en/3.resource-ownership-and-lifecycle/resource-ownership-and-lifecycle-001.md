# Identifying Components Responsible for Allocation, Usage, and Reclamation

## Why does ownership determine runtime stability?

A runtime application typically creates and uses many types of resources: heap objects, direct buffers, threads, CPU slots, files, sockets, database connections, and pooled elements. Each resource has a different way of being allocated and ending its lifecycle. Java objects can be reclaimed by the garbage collector (GC) when they are no longer reachable; file descriptors, sockets, and connections must be closed or returned to the pool properly; thread pools need to be shut down; CPU permits must be returned when a task completes.

When **who owns a resource** is not clearly defined, common failures include:

- Resources are never released because every component assumes another component will close them.
- One component closes a resource while another component is still using it.
- Shared resources are closed too early or held forever because no entity is responsible for terminating them.
- Pools are exhausted because borrowers forget to return leases, or resources are returned to the pool multiple times.
- Cleanup does not run on exception, timeout, cancellation, or shutdown.

In runtime resource management, ownership is the contract that defines which component is responsible for orchestrating a resource's lifecycle. This contract must answer: who creates or acquires the resource, who is allowed to use it, whether ownership is transferred or only borrowed, who closes or returns it, and what happens when an operation fails.

## 1. Distinguishing Allocation, Usage, and Ownership

These three roles are related but do not necessarily belong to the same component.

| Role | Responsibility | Example |
|---|---|---|
| **Allocator / Factory** | Creates a new resource or acquires one from the OS, JVM, or pool | `Files.newInputStream()`, `new Socket()` / `SocketChannel.open()`, `DataSource.getConnection()`, creating an `ExecutorService` |
| **User / Borrower** | Uses the resource within the granted scope and duration | Reading a stream, running a query on a connection, writing data to a buffer, executing a task on an executor |
| **Owner** | Sets lifecycle policy, decides sharing/transfer, ensures cleanup and error handling | Service managing an executor, request scope owning a response body, connection pool managing physical connections |
| **Releaser** | Performs the action that ends the usage contract | Calling `close()`, returning a lease to a pool, releasing a semaphore permit, shutting down an executor |

In simple cases, one component creates, uses, and closes the resource. When a resource is shared or managed by a pool, the roles separate. For example, a `DataSource`/connection pool owns the physical connections; request-handling code only borrows a connection lease. When the borrower calls `close()` on the lease, the pool typically takes the connection back for reuse rather than closing the physical socket immediately.

**Design rule:** every resource needs a single owner with ultimate responsibility. There can be multiple borrowers, but usage rights and termination timing must be clearly defined. If ownership transfers from A to B, the transfer point and post-transfer cleanup responsibility must be unambiguous.

## 2. Resource Lifecycle Model

A common lifecycle can be described with the following states:

```mermaid
stateDiagram-v2
    [*] --> Unallocated
    Unallocated --> Acquired: allocate / borrow
    Acquired --> InUse: start use
    InUse --> InUse: reuse within scope
    InUse --> Releasing: close / return / cancel
    Acquired --> Releasing: setup failed
    Releasing --> Released: cleanup succeeds
    Releasing --> Failed: cleanup fails
    Failed --> Released: retry / fallback cleanup
    Released --> [*]
```

This is a conceptual model. A pool may have additional states such as `IDLE`, `VALIDATING`, `EVICTED`; a socket may have a half-closed state; a task may have queued, running, cancelled, or completed states. What matters is not letting any resource fall into a state where no one tracks it.

### 2.1. Acquire: obtaining usage rights

Acquire can mean allocating a new resource or borrowing from a pool. Before acquiring, you need to know:

- Which component creates the resource and which component becomes the owner?
- Is acquisition bounded in count?
- Is there a timeout when waiting for the resource?
- If acquisition fails partway through, how are the already created parts cleaned up?
- Does the borrower receive true ownership or only a time-bounded lease?

Unbounded acquisition is the source of many forms of resource exhaustion. For example, if every request opens a new connection without a max size, socket count can grow with traffic until the database or operating system refuses further connections.

### 2.2. Use: using within the contract scope

A borrower should only use a resource within the granted duration and permissions. If an API allows concurrent use, thread-safety rules must exist. If the API only allows one borrower at a time, do not share the same handle across multiple requests.

The usage scope should be expressed clearly via lexical scope, request scope, task scope, or lease. The clearer the scope, the easier it is to guarantee cleanup on exception or timeout.

### 2.3. Release: closing, returning, or transferring

Release does not have a single meaning:

- **Close**: terminates a directly owned resource, such as closing a file stream or socket created by the component.
- **Return**: returns a borrowed resource to a pool, such as closing a JDBC connection lease.
- **Shutdown**: stops accepting new work and terminates a resource-managing service, such as an executor or server listener.
- **Release permit**: returns the right to use part of a budget, such as a semaphore permit after completing CPU work.
- **Transfer**: hands ownership over to another component; the receiver takes over cleanup.

Do not conflate these operations. Closing a connection lease is usually different from closing a physical connection; cancelling a task does not mean the running thread has stopped immediately; dropping an object reference does not mean native memory is immediately returned to the OS.

## 3. Principles for Determining the Owner

### 3.1. Owner by lifetime scope

The owner is usually the component whose lifecycle encompasses the resource. If a server lives for the entire duration of the application, the application startup component can own the server socket and server worker executor. If a file is only needed for a single operation, the processing request or method can own that stream.

| Scope | Example appropriate owner | End of lifecycle |
|---|---|---|
| Application | Shared HTTP client, scheduler, connection pool, main executor | Application shutdown |
| Service | Internal cache, dedicated worker pool, client to a dependency | Service stop/redeploy |
| Request / Job | File stream, DB connection lease, response body, temporary buffer | Request/job complete or fail |
| Task | CPU permit, lock, temporary buffer | Task complete/cancel |
| Pool lease | Borrowed connection or buffer | Return lease to pool |

An application-level component can own the pool, while a request owns the lease borrowed from the pool. When the request ends, the lease is returned; when the application shuts down, the pool then closes the remaining physical connections.

### 3.2. The owner must have authority to terminate the resource

A component should only be considered the owner if it can orchestrate cleanup or explicitly delegate cleanup. If code creates a socket but passes the handle through multiple layers without specifying who closes it, ownership has been lost.

When transferring, express it through the API and naming. For example, `openFile()` returns a stream that the caller must close; `borrowConnection()` returns a lease that the caller must close to return to the pool; `registerSharedClient()` receives a client owned elsewhere and should not close that client when the service stops.

### 3.3. Do not close a resource just because one code branch no longer uses it

Shared resources require an owner that outlives borrowers. A request must not close a shared HTTP client or shared executor after finishing, because other requests are still using it. Conversely, the owner must not shut down a pool while valid borrowers remain, unless the shutdown policy has stopped accepting requests and waits for or cancels borrowers within a deadline.

### 3.4. Single ownership, bounded borrowing

A safe design typically has one primary owner and multiple borrowers. A borrower must not unilaterally forward ownership if the API does not permit it. If a transfer is needed, clearly define the handoff point and ensure the old owner does not perform cleanup again.

Reference counting can be used for shared resources, but concurrent increments/decrements, duplicate releases, forgotten references, and reference cycles must be handled. For resources with simple lifecycles, clear scoping and `try-with-resources` are usually easier to control.

## 4. Ownership by Runtime Resource Type

### 4.1. Heap objects and caches

For ordinary Java objects, the JVM/GC manages physical memory. However, **logical ownership** still resides with the component holding the reference and deciding how long the object is kept alive. For example, a cache service is the logical owner of cache entries; requests only read or use the returned data.

Heap leaks often occur when the logical owner retains references longer than required: caches without eviction, listeners not deregistered, continuously growing static maps, thread-locals holding objects on long-lived threads, or callbacks capturing closures referencing the request context.

Responsibilities of the logical owner include:

- Setting size limits and eviction/TTL policies for caches.
- Removing listeners, callbacks, and references when a component or request ends.
- Not keeping large requests, responses, or entity graphs in singleton objects unnecessarily.
- Clarifying whether mutable objects may be shared across threads and who is allowed to mutate them.

GC only reclaims objects that are no longer reachable. It does not know which data has lost business value. Dropping references and managing caches remain the application's responsibility.

### 4.2. Native memory and direct buffers

Direct buffers or native memory regions reside outside the Java heap. The owner must manage maximum capacity, concurrent buffer count, and usage lifecycle. For direct buffers managed via `ByteBuffer`, one should not rely on the assumption that the buffer will be freed immediately when the variable goes out of scope. The reclamation mechanism depends on the JVM; the standard `ByteBuffer` API does not provide a standard `close()` for callers.

A manageable design is to let a buffer pool own the buffers, while borrowers borrow a buffer under a lease and return it upon completion. The pool must limit total capacity, validate buffer state before reuse, and stop issuing corrupted buffers. When the pool shuts down, the pool drops the references it owns; native memory reclamation for direct buffers still follows the JVM's cleanup mechanism and should not be assumed to occur synchronously at the exact moment references are dropped. If using native APIs or the Foreign Function & Memory API with `Arena`/`MemorySegment` in supported JDKs, the owner must close the arena according to the API contract.

Never return a buffer to the pool while an asynchronous task is still reading/writing it. This creates a data race or causes one request's data to be overwritten by another request. If a buffer needs to be passed to a background task, lease ownership must be transferred or retained until the task finishes.

### 4.3. Platform threads, virtual threads, and executors

Threads are created by the JVM/OS, but the actual owner is usually the executor or concurrency-managing component. Code submitting a task to an executor does not own the worker thread; it owns the lifecycle of the task or the data the task is borrowing.

The owner of an executor must:

- Configure maximum workers and a bounded queue.
- Define how tasks are rejected under overload.
- Stop accepting new tasks on shutdown.
- Wait for running tasks for a defined duration.
- Cancel remaining tasks or signal cooperative stopping when the deadline expires.
- Release worker-bound resources such as `ThreadLocal` when a worker terminates or when the task scope requires.

Individual requests should not create a new executor if an executor can be shared at the service level. Nor should a request shut down a shared executor after submitting a task.

Example of managing an executor according to service lifecycle:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class ReportService implements AutoCloseable {
    private final ExecutorService workers = new ThreadPoolExecutor(
            8, 8, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.AbortPolicy());

    void submit(Runnable task) {
        workers.submit(task);
    }

    @Override
    public void close() {
        workers.shutdown(); // Do not accept any more new tasks.
        try {
            if (!workers.awaitTermination(20, TimeUnit.SECONDS)) {
                workers.shutdownNow(); // Ask tasks to stop cooperatively.
                if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Worker pool has not stopped completely");
                }
            }
        } catch (InterruptedException e) {
            workers.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

`shutdownNow()` typically sends interrupts and returns tasks that have not started; it does not safely force-stop arbitrary running code. Tasks need to check interruption or use timeout-capable APIs so they can terminate cooperatively. The snippet illustrates a shutdown policy; real-world applications need to record still-running tasks and handle errors according to service requirements.

Virtual threads change thread creation cost, but they do not eliminate ownership of tasks and the resources those tasks hold. One million virtual threads can still hold too many sockets, connection leases, buffers, or request contexts if the application allows all of them to proceed to dependencies without load limits.

### 4.4. CPU slots, semaphores, and tasks

CPUs are not objects that get `close()`d. Applications typically control concurrency via executors, semaphores, or admission control. The component managing the limiter owns the permit budget; a task borrows a permit when entering the CPU-limited work region and returns it upon finishing.

```java
import java.util.concurrent.Semaphore;

final class CpuBoundService {
    private final Semaphore permits = new Semaphore(4);

    void process() throws InterruptedException {
        permits.acquire();
        try {
            performCpuWork();
        } finally {
            permits.release();
        }
    }

    private void performCpuWork() {
        // Compute work requiring bounded concurrency.
    }
}
```

`finally` ensures the permit is returned even when processing throws an exception. If a permit is passed through asynchronous callbacks, release responsibility must be transferred to the final completing callback and must not be released in both places. A limiter is only meaningful if every entry path into the work region obeys the same contract.

Container CPU limits are enforced by cgroups/the deployment runtime. Application-level semaphores or executors help control internal concurrency; they do not replace container CPU quotas. The owner needs to coordinate both layers to avoid creating too many runnable tasks when the container is already being throttled.

### 4.5. Files, streams, and file descriptors

The component opening a file or stream is usually the direct owner and must close it when finished. Java supports `AutoCloseable`, so `try-with-resources` is the default choice:

```java
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;

String firstLine(Path path) throws java.io.IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

When a method returns the read data, the stream can be closed immediately within the method. If a method returns a stream to the caller, the contract must clearly state that the caller becomes the owner and needs to close the stream. Never open a stream and return an object simply wrapping that stream without documenting ownership.

For shared file handles or memory-mapped files, the owner must outlive all borrowers. Do not close the channel or unmap the memory region while consumers are still accessing it. For bounded file descriptors, monitor open handle counts and lifetimes to detect leaks.

### 4.6. Sockets and network connections

Sockets often have multiple layers of owners:

- The server component owns the listening socket and closes it when the server stops.
- The connection handler owns a client socket for the duration of the session.
- A request handler may borrow streams or buffers from the connection but must not close the connection if the connection still serves other requests.
- A shared HTTP client may own a connection manager/pool; a request only borrows the stream/response body and must close the body to return the connection to the pool.

Closing at the wrong layer can drop an active connection or cause leaks. With keep-alive protocols, properly closing the response body usually allows the client to reuse the connection. If the response body is forgotten, the connection may not return to the pool and the pool gradually exhausts.

Timeouts also belong to the ownership contract: connect timeout bounds connection establishment time; read/write timeout bounds I/O waits; idle timeout/lifetime bounds how long a connection stays in the pool. Timeouts must be paired with cleanup so sockets or leases do not remain held after a request has expired.

### 4.7. Connection pools and leases

The connection pool is the owner of the set of physical connections. Borrowers acquire a connection lease, use it, and call `close()` to return the lease to the pool. Do not directly close the underlying socket or physical connection if the pool API specifies that `close()` is strictly a return operation.

Example with JDBC:

```java
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(
             "select status from jobs where id = ?")) {
    statement.setLong(1, jobId);
    try (var result = statement.executeQuery()) {
        if (result.next()) {
            return result.getString("status");
        }
    }
}
```

If `dataSource` is configured with a connection pool, `connection.close()` typically returns the lease to the pool. The pool manages physical connections, validates connection health, handles idle eviction, and manages shutdown. The request is only responsible for returning the lease even when the query fails.

The pool owner must configure:

- `maxPoolSize` appropriate to the application budget and dependency connection limits.
- Acquisition timeout so requests do not wait indefinitely.
- Idle timeout and maximum lifetime to retire unsuitable connections.
- Appropriate validation/health checks to avoid issuing broken connections.
- Metrics for active, idle, pending borrowers, timeouts, and leak detection.

If multiple services share one database, the pool limit must be calculated across total replicas and maximum scale. A reasonable pool size on a single instance can create too many connections when deployed across dozens of replicas.

### 4.8. Bounded buffers, queues, and caches

Buffers may be allocated by the owner per request, acquired from a pool, or shared in a pipeline. The owner must define when data consumption finishes and when the buffer may be reused. Never reuse a buffer before asynchronous I/O completes.

Queues hold work and often simultaneously retain objects, payloads, buffers, or references to requests. An unbounded queue can turn a brief overload spike into continuous heap growth. The queue owner must set capacity, rejection/drop policies, timeouts, and backpressure.

Cache owners must enforce capacity limits and eviction policies. TTL alone is not always sufficient if entry removal only occurs on access; consider size-based eviction or periodic cleanup mechanisms.

## 5. Proper Cleanup on Errors and Asynchrony

### 5.1. Cleanup must be on every exit path

A piece of code can exit via return, exception, timeout, cancellation, or shutdown. Cleanup placed at the end of a method without `finally` or `try-with-resources` can be skipped when a branch throws an error.

```java
var permitAcquired = false;
try {
    limiter.acquire();
    permitAcquired = true;
    doWork();
} finally {
    if (permitAcquired) {
        limiter.release();
    }
}
```

The example above shows the need to track whether acquisition succeeded before releasing. For `AutoCloseable` resources, `try-with-resources` is usually simpler and less error-prone.

### 5.2. Close in reverse order of creation

If A creates B and B creates C, C usually depends on B, and B depends on A. When terminating, close C first, then B, then A. `try-with-resources` closes resources in the reverse order of declaration.

For example: open a connection, create a statement, open a result set, then close the result set, statement, and finally return the connection. For services, you can stop accepting requests first, wait for requests to finish, close request-scoped resources, and then shut down the pools/clients that requests depend on.

### 5.3. Cleanup must be idempotent and safe when called repeatedly

In environments with concurrent retries, cancellations, and shutdowns, the same cleanup may be invoked from multiple code paths. A `close()` or release API should have clear rules for a second call: no-op, controlled error reporting, or violation logging. Never let duplicate releases increment permit counts or return the same connection to the pool twice.

If cleanup can run concurrently, synchronize state or use an abstraction that guarantees only one party executes the release. Do not use an unsynchronized boolean as a guard when multiple threads may invoke it concurrently.

### 5.4. Cancellation must propagate to the entity holding the resource

Cancelling a future does not guarantee the running task stops immediately. Tasks need to receive cancellation signals, check interrupts, apply I/O timeouts, and close resources upon termination. If a background task holds a connection lease, buffer, or semaphore permit, the task owner must guarantee cleanup when the task completes or cancels.

With asynchronous callbacks, do not close a resource immediately after registering the callback if the callback still needs it. You can hold the lease until the stage completes and use a single completion handler to release on both success and failure.

### 5.5. Do not mask the original error when cleanup fails

Cleanup can throw exceptions. `try-with-resources` preserves the exception inside the body as the primary error and records closing errors as suppressed exceptions. If writing `finally` manually, avoid letting cleanup exceptions overwrite the original business error; log thoroughly and apply appropriate retry/fallback policies.

## 6. Designing APIs That Express Ownership

Good APIs let callers know whether they receive ownership or only borrow a resource.

| API form | Contract to express |
|---|---|
| `open...()` returning `AutoCloseable` | Caller owns the handle and must close it |
| `borrow...()` / `acquire...()` returning a lease | Caller must return/close the lease on every exit path |
| `getShared...()` returning a shared client | Caller only uses it; must not close if not the owner |
| `create...()` transferring a resource to caller | Ownership transfers at the time of return |
| `register...()` receiving an external resource | Must state whether the component takes ownership or only borrows |
| `submit(task)` to an executor | Executor owns workers; caller/task owns task data per a separate contract |

Method names do not replace contract documentation, but names like `borrow`, `open`, `create`, `shared`, and `close` help API users recognize intent. Dedicated wrapper/lease types can be used instead of returning raw handles if physical resources and borrowing rights need clear separation.

Example of a wrapper representing a lease:

```java
interface ConnectionLease extends AutoCloseable {
    java.sql.Connection connection();

    @Override
    void close(); // Returns the lease to the pool.
}
```

The `close()` contract must state clearly that it returns the lease to the pool and does not close the pool. Callers must not retain the inner `Connection` after the lease has closed.

## 7. Ownership and Application Shutdown

Shutdown is the moment that most clearly tests ownership quality. A shutdown sequence typically includes:

1. Stop accepting new requests or tasks.
2. Mark the service as no longer issuing new leases and stop generating secondary work.
3. Wait for running requests/tasks to complete within a drain deadline.
4. Cancel or request stopping of remaining work when the deadline expires.
5. Close remaining short-lived resources managed by owners.
6. Shut down executors, clients, and connection pools in dependency order.
7. Record still-open resources, running tasks, or failed cleanups before the process exits.

The actual order depends on architecture. For example, if an executor needs the database to finish running tasks, the database pool must remain open until the executor finishes draining. If the database is closed first, tasks may fail en masse during shutdown.

Shutdown needs a deadline. Waiting indefinitely causes rollouts or deployments to hang; stopping immediately can lose work or leave transactions unfinished. The policy must balance drain time, reliability, and service availability requirements.

## 8. Observing Ownership and Detecting Leaks

A resource is hard to manage if its count and lifecycle cannot be measured. Metrics should be collected per owner or pool:

| Resource type | Useful metrics |
|---|---|
| Heap/cache | Entry count, estimated size, evictions, hit/miss, entry age, heap after GC |
| Direct/off-heap buffer | Total capacity/used, borrowed buffer count, idle, allocation/reuse, lease hold duration |
| Thread/executor | Active workers, queue depth, completed/rejected tasks, task age, shutdown duration |
| CPU limiter | Permits in use, permit wait time, rejects/timeouts, concurrency level |
| File/socket | Open FDs, socket states, connection age, open/close counts, close errors |
| Connection pool | Active/idle/pending, acquisition latency, timeouts, leak detection, connection lifetime |
| Queue | Current depth, capacity, enqueue/dequeue rate, oldest item age, rejected items |

Logs should link resources to their owner and scope: request/job id, pool name, service name, acquisition timestamp, hold duration, release reason, and cleanup result. Do not log sensitive data such as credentials or full payloads just to trace resources.

Common symptoms:

- Active connection count increases and does not drop after requests finish: check for borrowers forgetting to close or hung tasks.
- Open file descriptors steadily increase over time: check streams, sockets, file watchers, and error paths.
- Borrowed buffer count is consistently higher than running I/O operations: check unreturned leases or incomplete callbacks.
- Queue depth and task age increase: check backpressure, load limits, and slow dependencies.
- Thread count grows over time: check repeated executor creation, non-terminating threads, and blocked tasks.
- Post-GC heap grows alongside cache entry count: check whether the logical owner enforces capacity limits and eviction.

Do not conclude a leak from a single snapshot. Look at trends over time, compare against throughput and load, and correlate acquire/release counts. If acquires grow faster than releases over a sustained period after load stabilizes, that is a signal to investigate.

## 9. Composite Example: Handling a Request With Multiple Resources

Suppose a request receives a file, queries a database, and sends the result over a socket. An ownership map might look like this:

| Resource | Allocator/Owner component | Borrower | Termination action |
|---|---|---|---|
| Request body stream | HTTP server/request scope | Handler | Close when body is read or request ends |
| DB connection lease | Connection pool | Repository/handler | `close()` to return lease to pool |
| Prepared statement/result set | Repository | Query logic | Close before returning connection lease |
| Temporary buffer | Request scope or buffer pool | Parser/encoder | Clear and return to pool after final consumer finishes |
| Response socket | HTTP server/client connection manager | Response writer | Complete response; close body/connection per server API |
| CPU permit | Service limiter | Handler/task | Release in `finally` after CPU-bound section |

The processing sequence should clearly reflect scopes:

```java
Response handle(Request request, DataSource dataSource,
                Semaphore cpuPermits) throws Exception {
    Payload payload;
    cpuPermits.acquire();
    try {
        var input = request.body(); // Request scope manages body stream lifecycle.
        payload = parse(input);
    } finally {
        cpuPermits.release();
    }

    try (var connection = dataSource.getConnection();
         var statement = connection.prepareStatement(
                 "select result from tasks where id = ?")) {
        statement.setLong(1, payload.taskId());
        try (var result = statement.executeQuery()) {
            if (!result.next()) {
                return Response.notFound();
            }
            String value = result.getString(1);
            cpuPermits.acquire();
            try {
                return Response.ok(encode(payload, value));
            } finally {
                cpuPermits.release();
            }
        }
    }
}
```

This example illustrates ownership boundaries, not a complete HTTP framework. In real systems, determine whether the framework automatically closes the request body or the handler must close it; if the framework owns the body, the handler must not close it in violation of the contract. Also bound the wait time to acquire connections and CPU permits, handle cancellation, and ensure the response does not retain buffers after the method finishes.

Points to check during code review: does each resource have an owner, does each lease release on every exit path, does any borrower use after release, and does shutdown keep higher-level owners alive long enough for borrowers to finish?

## 10. Common Ownership Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Opening file/socket without closing in error path | FD growth, resource exhaustion | `try-with-resources`, assign owner at point of opening |
| Two components both think they are owner | Double close or race | Assign a single owner; other components only borrow |
| No component accepts ownership | Leak | Transfer ownership explicitly when creating/returning handle |
| Request closes shared client/executor | Other requests fail | Let application/service scope own shared resources |
| Borrower forgets to return connection/buffer lease | Pool exhaustion | Clear scope, auto-close wrapper, leak detection |
| Releasing permit in both callback and caller | Permit count exceeds limit | Designate one final release point |
| Returning buffer before async I/O finishes | Data race, corrupted data | Hold lease until final completion |
| Shutting down dependency before workers | Tasks fail during drain | Close in dependency order with deadline |
| Unbounded queue or pool | Growth in memory, latency, connection count | Capacity, timeout, reject, and backpressure |
| Relying solely on GC to free native resources | Delayed or untimely reclamation | Use explicit cleanup APIs and lifecycle-managing owners |

## 11. Checklist for Determining Ownership During Design or Review

For each runtime resource, answer the following questions:

1. **What is the resource?** Heap object, native buffer, thread, permit, file, socket, connection, queue, or cache entry?
2. **Who allocates it?** Which component calls the API to create a new one or acquire from a pool?
3. **Who is the final owner?** Which component is responsible for ensuring the resource terminates on time?
4. **Who is allowed to use it?** Is there one borrower or multiple borrowers? Is concurrent use safe?
5. **Ownership or lease?** Is ownership of the handle transferred, or is it only borrowed and must be returned?
6. **How is it released?** `close`, return, shutdown, release permit, or transfer?
7. **Where is it released?** Is it inside `try-with-resources`, `finally`, or a completion handler covering every exit path?
8. **What happens on error/cancel/timeout?** Is the resource released and does the task stop cooperatively?
9. **Are there bounds?** Which max size, queue capacity, timeout, TTL, admission control, or CPU/memory limits apply?
10. **How is it observed?** Are there metrics for acquire/release, in-use, idle, age, timeouts, and leaks?
11. **In what order does shutdown run?** Does the owner stop accepting work, drain borrowers, and close dependencies in the right order?

If you cannot answer the question “who will close or return this resource when a request fails?”, ownership is not yet fully designed.

## Conclusion

Ownership is the lifecycle contract of a runtime resource. The allocator creates or provides the resource; the borrower uses it within a scope; the owner holds ultimate responsibility for limits, sharing, and cleanup; the releaser performs close, return, shutdown, or permit release according to contract. Roles can reside in the same component or be separated when using pools and shared resources.

Good design starts with a clear owner, bounded usage scopes, transparent borrowing/transfer rights, and cleanup covering success, exception, timeout, cancellation, and shutdown. When combined with bounded pools/queues and acquire/release tracking metrics, an application can keep heap, off-heap, threads, CPU, files, sockets, connections, and buffers under control without leaking or mistakenly closing resources currently in use.
