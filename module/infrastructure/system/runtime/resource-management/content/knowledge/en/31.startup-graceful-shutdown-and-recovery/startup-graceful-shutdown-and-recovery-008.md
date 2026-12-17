# Closing Clients, Connection Pools, Files, and Buffers by Ownership

Closing resources at the right time is part of ownership design, not an afterthought tacked onto the end of a program. If a request closes a shared HTTP client itself, other requests fail. If code closes a physical connection instead of returning a lease to the pool, the pool loses capacity. If a caller releases a buffer while an async consumer is still reading, the application risks use-after-release errors. Conversely, without clear ownership, file descriptors, sockets, direct memory, and connections can outlive their intended lifecycles.

Core principle: **every resource has a defined owner; the owner is responsible for ending its lifetime and releasing the resource exactly once per contract.** Code merely borrowing a resource must return the lease or usage right it received. When ownership transfers, the recipient assumes cleanup responsibility. At shutdown, producers and consumers must stop before closing the resources they use.

This lesson belongs to **RUNTIME_RESOURCE_MANAGEMENT**: managing application runtime resources including CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. Learners control allocation and reclamation lifecycles, set timeouts, cap load, monitor JVM/container metrics, and resolve bottlenecks or leaks. The focus is designing explicit ownership for clients, pools, files, and buffers, and closing them in proper order across request lifecycles and graceful shutdown.

## 1. What Is an Ownership Contract?

An ownership contract answers four questions for each resource:

1. Who creates or receives the resource from a factory?
2. Who is permitted to use it and over what time window?
3. Who is authorized to close, release, or return the resource?
4. When ownership transfers, who bears responsibility afterward?

Holding a reference to a resource does not equate to owning it. Multiple components may hold references to an HTTP client or pool, yet only one component is responsible for closing that shared resource.

### 1.1. Owner, Borrower, and Shared Owner

| Role | Responsibility | Example |
|---|---|---|
| Owner | Creates/receives ownership, manages lifetime, closes when scope ends | Application runtime creates HTTP client |
| Borrower | Uses temporarily, never closes underlying resource; returns lease per contract | Request borrows JDBC connection |
| Shared user | Uses resource owned at a broader scope | Multiple services share a client |
| New owner | Receives ownership via explicit transfer | Factory creates stream and transfers to caller |
| Coordinator | Orchestrates shutdown and waits for child owners to finish | Application lifecycle manager |

A borrower can own a lease without owning the underlying physical resource. For example, a `Connection` returned from a pool represents a single connection borrow; the borrower must call `close` to return the lease, while the pool keeps and reuses the physical connection.

In dependency-injection applications, the container may own singleton clients or pools if it constructs them and manages their destroy lifecycle. Services receiving objects via injection are merely borrowers; they must not call `close` on shared beans. If a resource is created outside the container, explicitly designate which component receives ownership and register cleanup in the appropriate lifecycle.

### 1.2. References Do Not Automatically Transfer Ownership

Passing an object to a constructor does not always mean the constructor takes ownership. APIs must clarify:

- `create...()` typically returns a new resource and transfers ownership to the caller.
- `borrow...()` returns a lease or temporary view; the caller must return it per contract.
- `use...()` lends the resource only within a callback and retains no reference outside.
- `set...()` must clarify whether the object is copied, borrowed, or ownership-transferred.
- `close()` must be invoked only by the owner or an explicitly authorized party.

Method names do not replace contract documentation. When an API leaves ownership ambiguous, inspect the documentation of the library or wrapper before deciding who closes it.

## 2. Resource Lifetimes and Scopes

Resources generally live in one of these scopes:

| Scope | Common resources | End point |
|---|---|---|
| Request | File stream, JDBC lease, response buffer | Request completion/cancellation |
| Task | Temporary buffer, input stream, lock/permit | Task completion/abort |
| Component | File watcher, consumer, worker | Component stop |
| Application | HTTP client, connection pool, shared cache | Graceful shutdown |
| Process/OS | Native mapping, file descriptor, socket | Explicit release or process exit |

Do not put longer-lived resources into shorter scopes if creation/closing overhead is high and they are designed for sharing. Likewise, do not store request-scoped resources in singletons or static fields where request completion loses its natural cleanup path.

### 2.1. Lifetimes Must Span All Uses

A resource may only be closed when no valid operation is still using it. With async work, the caller method returning does not mean the operation ended. Owners must tie cleanup to genuine operation completion, not merely future creation or cancellation dispatch.

~~~text
Application owns HTTP client and pool
       |
       +-- Request A borrows client
       |       +-- Operation A uses socket
       |
       +-- Request B borrows client
               +-- Operation B uses socket

Shutdown:
  stop new requests
  wait/cancel active operations
  close client
  close separately-owned pool (if any)
~~~

Closing the client/pool when Request A ends breaks Request B. Close app-scoped resources only after the application owner has stopped admission and handled all active borrowers.

## 3. Closing Rules and Java APIs

### 3.1. `AutoCloseable` and `try-with-resources`

`AutoCloseable` lets resources close automatically upon exiting a `try` block:

~~~java
try (InputStream input = Files.newInputStream(path);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
~~~

Resources declared later are closed first. Here, `output` closes first, then `input`. If the `try` body throws and `close()` also throws, the body exception remains the primary exception; close errors attach as suppressed exceptions.

`try-with-resources` fits resources with lexical lifetimes owned within the block. Do not use it for app-scoped clients or pools when the block represents a single request.

### 3.2. `Closeable` and `AutoCloseable`

- `Closeable` is a common abstraction for I/O; `close()` declares `IOException` and its interface contract describes repeated closes as doing nothing further.
- `AutoCloseable` is broader, may throw different exceptions, and does not inherently guarantee idempotency across all implementations.
- For custom classes, design `close()` to be safe under repeated calls where appropriate, yet keep a single owner to prevent double-close races.

Never assume every object with a `close()` method has identical semantics. Some `close()` methods return leases to a pool, some close physical resources, and some merely stop accepting new work.

### 3.3. Closing in Reverse Dependency Order

If A requires B to function, B must remain alive while A stops. Shutdown therefore typically reverses initialization order:

~~~text
Create:
  file/pool/client
       |
       v
  repository/service
       |
       v
  request handlers / consumers

Close:
  stop admission
       |
       v
  stop handlers / consumers
       |
       v
  drain or cancel operations
       |
       v
  close repositories/services
       |
       v
  close client/pool/file owners
~~~

Exact order follows the dependency graph. For example, a service may need a client to flush telemetry during stopping; the telemetry exporter must stop and flush before the transport client closes.

## 4. HTTP Clients and Connection Pools

HTTP clients are commonly reused across requests to share connection pools, TLS/session state, caches, and executors as supported by the implementation. Creating a new client per request increases handshakes, socket churn, ephemeral port consumption, CPU, and memory.

### 4.1. App-Scoped Clients

When the application creates one client and injects it into multiple services:

- Application lifecycle is the owner.
- Services and request handlers merely borrow the client.
- Request completion must never close the shared client.
- Shutdown stops admission, awaits/cancels operations, and then the application owner closes the client.

The wrapper below assumes ownership of the client. Pass only clients created by the wrapper/application owner or explicitly transferred; if the client was merely borrowed from another container/owner, the wrapper must not close it. The `closed` flag blocks access after shutdown, yet does not replace stopping admission and draining borrowers, because checks and closes can race while threads still use the client.

Example wrapper:

~~~java
final class ApplicationHttpResources implements AutoCloseable {
    private final HttpClient client;
    private final AtomicBoolean closed = new AtomicBoolean();

    ApplicationHttpResources(HttpClient client) {
        this.client = Objects.requireNonNull(client);
    }

    HttpClient client() {
        if (closed.get()) {
            throw new IllegalStateException("HTTP resources are closed");
        }
        return client;
    }

    @Override
    public void close() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }
        // Call the lifecycle API appropriate for your JDK/client implementation.
        client.close();
    }
}
~~~

This example assumes the target JDK/client provides `HttpClient.close()` (lifecycle API on `java.net.http.HttpClient` since JDK 21). On older JDKs or other client libraries, use the shutdown/close mechanism supported by that version; do not copy this method blindly without verifying the version.

### 4.2. Client-Owned Pools vs. Injected Pools

Two distinct models exist:

**Client owns an internal pool**

- Creating the client creates or manages a pool internally.
- The application only closes the client via the implementation's API.
- Never attempt to close internal pools via reflection or internal APIs.

**Application owns the pool and injects it into the client**

- Application lifecycle manager owns the pool.
- The client is a borrower of the pool or a dependent resource.
- Shut down the client first to stop dispatching and release leases; close the pool afterward.
- Never leave the client active after the pool closes.

Configuration docs must explicitly state where the pool is created, who closes it, and whether closing the client closes the pool. Avoid having two owners close one pool—or having no owner close it.

### 4.3. Connection Pools: Close the Lease, Not the Pool

With JDBC:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement("select id, name from item");
     ResultSet resultSet = statement.executeQuery()) {
    while (resultSet.next()) {
        consume(resultSet.getLong("id"), resultSet.getString("name"));
    }
}
~~~

If `dataSource` is a pool, `connection.close()` returns the connection lease to the pool. It normally does not close the physical database socket immediately. The pool remains an app-scoped resource and is closed only by its owner during application shutdown.

With direct unpooled JDBC connections, `close()` normally closes the physical connection. The same method carries different semantics by implementation; borrowers should simply follow the `DataSource`/pool contract.

### 4.4. Pools Must Outlive All Leases

JDBC pool shutdown sequence:

1. Stop accepting new requests and new database jobs.
2. Stop consumers/workers issuing new queries.
3. Wait for running transactions and queries within the grace period.
4. Cancel remaining operations per policy; verify driver/database reaction to cancellation.
5. Wait for connection leases to return or drain time to expire.
6. Owner closes the pool.

Closing the pool while borrowers hold connections causes queries to fail or cleanup to remain incomplete. If pool closing times out, log remaining active/pending leases and their owners.

### 4.5. Timeouts, Cancellation, and Lease Cleanup

A request timeout does not automatically return a JDBC lease if the query keeps executing. Needed:

- Query/statement timeouts configured at the driver/database layer.
- Cancellation sent via supported APIs and tracked until query termination.
- Connection returned to the pool only once the operation stops using it.
- Transactions committed/rolled back per semantics; never return connections with indeterminate transaction state.

Do not call `connection.close()` from another thread merely to drive down pool metrics if the query owner has not stopped and the driver does not guarantee thread-safe closing.

## 5. Files, Streams, Channels, and File Locks

File descriptors are OS resources. Streams/channels usually own descriptors or wrap them; closing a wrapper may close the underlying resource.

### 5.1. Ownership of Stream Wrappers

~~~java
try (BufferedInputStream buffered =
             new BufferedInputStream(Files.newInputStream(path))) {
    process(buffered);
}
~~~

When a wrapper is designed to close the underlying stream, closing `buffered` closes the raw stream. Because the wrapper takes ownership, managing the wrapper suffices in this scope. If a wrapper does not own its underlying resource per API contract, the owner must retain and close both in the right order.

### 5.2. `FileChannel` and Locks

`FileChannel` is a closeable resource. `FileLock` must also be released; closing the channel normally releases locks attached to it per API contract, yet code should still make ownership explicit:

~~~java
try (FileChannel channel = FileChannel.open(
        path, StandardOpenOption.READ, StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    updateFile(channel);
}
~~~

Ensure locks are released before channels close. If a channel/lock is shared across operations, the component owner must coordinate so the channel is not closed while operations still use it.

### 5.3. Transferring Stream Ownership

A factory can open a stream and transfer ownership to the caller:

~~~java
InputStream openOwnedStream(Path path) throws IOException {
    return Files.newInputStream(path);
}

try (InputStream input = openOwnedStream(path)) {
    process(input);
}
~~~

The `openOwnedStream` contract states the caller receives ownership and must close it. Another API may restrict usage to a callback to prevent callers from keeping resources past scope:

~~~java
void withInput(Path path, IOConsumer<InputStream> action)
        throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        action.accept(input);
    }
}
~~~

Callbacks must not stash the stream for use after the method returns. If async processing is needed, transfer ownership to a separate task scope and close only on completion.

### 5.4. Mapped Files Have Independent Lifetimes

`FileChannel.map()` creates a `MappedByteBuffer`; closing the `FileChannel` does not guarantee immediate unmapping. With traditional APIs, mappings can persist until buffers become unreachable and JVM cleanup runs. Therefore:

- Do not treat channel closure as proof the mapping was freed.
- Avoid storing mapped buffers in unbounded static caches.
- Cap active mappings and mapped regions.
- Do not rely on reflection into internal cleaners as a default cleanup contract.
- If deterministic lifetimes are required, use publicly supported scoped mapping/unmapping APIs/JDKs and test on the exact version.

From JDK 22 onward, the Foreign Function & Memory API provides `Arena`/`MemorySegment` for explicitly scoped native memory lifetimes; mapped segments can be bound to an arena and released when the arena closes per API contract. This differs from traditional `MappedByteBuffer`; do not mix the semantics of the two APIs.

Example scoped mapping on JDK 22+:

~~~java
try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ);
     Arena arena = Arena.ofConfined()) {
    MemorySegment mapped = channel.map(
            FileChannel.MapMode.READ_ONLY, 0, channel.size(), arena);
    consume(mapped);
}
~~~

`arena` is declared after `channel`, so it closes first; the mapping ends before the channel closes. Segments must never be retained or accessed after the block ends.

## 6. Heap Buffers, Direct Buffers, and Reference-Counted Buffers

The word "buffer" covers resources with very different lifecycles:

| Type | Memory/lifetime | Cleanup |
|---|---|---|
| `byte[]` / heap buffer | Java heap | Drop references; GC reclaims when unreachable |
| `ByteBuffer.allocateDirect()` | Native/off-heap memory | Cleanup depends on JVM/GC; no universal close contract |
| FFM `MemorySegment` | Native memory within `Arena` scope | Owner closes `Arena` |
| Ref-counted buffer (e.g., Netty `ByteBuf`) | Heap or direct, reference counted | Call `release()` once per ownership reference |
| Pooled buffer lease | Pool-managed buffer | Return/release lease per pool contract |

Do not apply the same cleanup method to all buffer types. `ByteBuffer.clear()` only resets position/limit; it neither wipes content nor frees direct memory. Dropping references to direct buffers also does not guarantee immediate native memory reclamation.

### 6.1. Heap Buffers

For `byte[]` or heap `ByteBuffer`, ownership is usually object-reference ownership:

- Components holding references keep objects reachable.
- Once finished, clear references from queues/caches/fields so GC can reclaim them.
- Never retain large payloads in callbacks or `ThreadLocal`s after requests.
- Calling `close()` is unnecessary for `byte[]` or heap `ByteBuffer`.

If objects reside in shared caches, queues, or collections, the collection owner must enforce eviction/clear policies. Callers merely dropping local references will not reclaim memory while the cache keeps referencing them.

### 6.2. Direct `ByteBuffer`

`ByteBuffer.allocateDirect()` allocates off-heap memory for I/O. The `ByteBuffer` API exposes no universal `close()`/`release()`. Cleanup depends on the JVM and garbage collection implementation.

Practices:

- Cap buffer count and total retained capacity.
- Reuse buffers via bounded pools with explicit owners.
- Never store direct buffers in unbounded static maps.
- Never rely on `System.gc()` for timely reclamation.
- Monitor direct buffer pools and container memory.

If deterministic native lifetimes are required, consider FFM `Arena`/`MemorySegment` on supported JDKs rather than calling internal cleaners directly.

### 6.3. `Arena` and `MemorySegment`

Example using an arena as owner for native allocations:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    segment.set(ValueLayout.JAVA_BYTE, 0, (byte) 42);
    consume(segment);
}
~~~

When the scope closes, the arena frees its segments per contract. `MemorySegment` must not be accessed after the arena closes. With `Arena.ofConfined()`, access is restricted to the owning thread; when cross-thread sharing is required, pick an appropriate shared arena while controlling concurrency/lifetime.

Never return a segment outside a scope and close the arena right away. If ownership transfers to an async task, the arena must outlive the task or the task must receive a distinct scope.

### 6.4. Reference-Counted Buffers

Some networking libraries, notably Netty, use reference counting to determine when buffers can be reused/freed. Every ownership reference must be released exactly once.

Rules:

- When a component creates a buffer and holds initial ownership, that component is responsible for releasing it.
- Upon transferring ownership to a consumer, the producer no longer releases after a successful transfer.
- When multiple components must retain a buffer simultaneously, use `retain` per contract to add ownership references.
- Every retained reference requires a matching `release`.
- `slice`/`duplicate` can share storage/reference counts; never assume a new view creates an independent ownership reference.
- When submitting async tasks, ownership travels with the task and releases when the task finishes or is evicted from the queue.

Conceptual example:

~~~java
ByteBuf buffer = allocator.buffer();
boolean transferred = false;
try {
    encode(buffer);
    submitToConsumer(buffer);
    transferred = true; // Consumer assumes ownership per contract.
} finally {
    if (!transferred) {
        buffer.release();
    }
}
~~~

This example holds only when `submitToConsumer` transfers ownership on successful submission and retains nothing on failure. If the API only borrows the buffer, the producer keeps ownership and releases only after the completion callback. Document queue/consumer contracts explicitly rather than assuming.

### 6.5. Buffers Rejected or Cancelled Before Execution

If a task holding a buffer is submitted to a bounded queue and rejected, the current owner still must release it. If a task enters a queue and is cancelled before starting, the queue/task coordinator must clean up the payload. If the task is running, the consumer releases only after stopping all buffer access.

Every path must be specified:

- Submission succeeds and consumer finishes.
- Submission fails/is rejected.
- Task is removed from the queue.
- Cancelled before start.
- Cancelled while running.
- Queue drained on shutdown.
- Consumer throws an exception.

Leaks typically hide on less-tested branches like rejection, timeout, or shutdown rather than the happy path.

## 7. Safely Transferring Ownership Across Async Boundaries

Async boundaries obscure ownership because methods return before resource usage finishes. Three common patterns exist:

### 7.1. Synchronous Callback Borrowing

The caller keeps the resource open throughout the callback; the callback must never leak references outside:

~~~java
withConnection(connection -> {
    executeQuery(connection);
});
~~~

The owner of `withConnection` acquires and returns the lease after the callback returns.

### 7.2. Transferring to a Task

~~~java
OwnedBuffer owned = createOwnedBuffer();
try {
    executor.execute(() -> {
        try (owned) {
            consume(owned.buffer());
        }
    });
    // Ownership transferred to the task if execute succeeded.
} catch (RejectedExecutionException rejected) {
    owned.close();
    throw rejected;
}
~~~

This illustration assumes `OwnedBuffer` is an application-defined wrapper closed at most once; the lambda holds ownership after successful submission. Real implementations must also handle shutdown races, queue eviction, and cancellation-before-start. If the executor uses policies that run tasks on the caller or silently discard tasks, ownership contracts must reflect that policy.

`OwnedBuffer` should implement `AutoCloseable`. Never use silent rejection/discard policies on tasks holding resources unless the policy includes a cleanup hook for dropped tasks. Some executor policies can return without running the task—for instance `CallerRunsPolicy` once the executor has shut down—leaving `transferred` true while no consumer ever releases the buffer. Use explicit reject policies or wrappers coordinating cleanup across all dropped tasks. If `shutdownNow` returns unstarted tasks, the coordinator must release resources owned by those tasks.

### 7.3. Completion Callbacks Holding Resources Until Operation Completion

~~~java
OwnedBuffer owned = createOwnedBuffer();
CompletionStage<Result> stage;
try {
    stage = client.sendAsync(owned.buffer());
} catch (Throwable failure) {
    owned.close();
    throw failure;
}

stage.whenComplete((result, failure) -> owned.close());
~~~

This example is valid only if the completion stage signals that the operation no longer accesses the buffer. Some clients copy payloads before returning; others use the buffer until network writes finish. Verify the client's contract. If cancellation completes the future before I/O genuinely stops, tie cleanup to actual termination callbacks.

### 7.4. Never Release Merely Because the Caller Stopped Waiting

Caller timeouts or `Future.cancel(true)` do not always prove an operation stopped. Releasing resources right when the caller stops waiting lets still-running operations access freed buffers or pooled connections. Owners must track actual completion/abort and release only afterward.

## 8. Safe Closing on Partial Initialization Failure

Initializing multiple resources can fail mid-way. Already-created resources must still be closed:

~~~java
RuntimeResources initialize() throws Exception {
    HttpClient client = createClient();
    ConnectionPool pool = null;
    FileChannel channel = null;

    try {
        pool = createPool();
        channel = FileChannel.open(path, StandardOpenOption.READ);
        // Constructor takes ownership on successful initialization.
        return new RuntimeResources(client, pool, channel);
    } catch (Exception | Error failure) {
        closeAndSuppress(failure, channel, pool, client);
        throw failure;
    }
}
~~~

This is pseudocode: `ConnectionPool` and `RuntimeResources` are application abstractions. The `closeAndSuppress` helper closes in argument order, skips nulls, attaches close errors to the primary exception via `addSuppressed`, and restores the interrupt flag after attempting all closes:

~~~java
static void closeAndSuppress(
        Throwable primary, AutoCloseable... resources) {
    boolean interrupted = false;
    for (AutoCloseable resource : resources) {
        if (resource == null) {
            continue;
        }
        try {
            resource.close();
        } catch (InterruptedException failure) {
            interrupted = true;
            if (failure != primary) {
                primary.addSuppressed(failure);
            }
        } catch (Exception failure) {
            if (failure != primary) {
                primary.addSuppressed(failure);
            }
        }
    }
    if (interrupted) {
        Thread.currentThread().interrupt();
    }
}
~~~

In production code, use properly typed helpers to:

- Close in reverse initialization order.
- Never skip cleaning up created resources.
- Preserve the initialization exception as the primary exception.
- Attach close errors as suppressed exceptions.
- Never close resources whose ownership a factory failed to transfer to the caller.

For lexical resources, `try-with-resources` is usually simpler and safer than manual cleanup. For long-lived object graphs, a lifecycle owner can keep an ordered list of acquired resources and close them in dependency order.

## 9. Ownership-Based Graceful Shutdown

Shutdown is a coordinated sequence, not calling `close()` blindly across every field at once.

### 9.1. Phases

1. **Stop admission:** stop accepting new requests/jobs and switch readiness to non-serving.
2. **Stop producers:** stop schedulers, message pollers, file watchers, and background producers.
3. **Drain consumers:** let running requests/tasks finish within the grace period.
4. **Cancel remaining work:** send cancellation to operations exceeding deadlines or shutdown budgets.
5. **Wait for termination:** wait for workers/I/O to actually stop or wait limits to expire.
6. **Close component resources:** close component-owned streams, channels, leases, and buffers.
7. **Close shared clients/pools:** the application owner closes clients/pools after borrowers stop.
8. **Flush observability:** flush logs/traces/metrics while transports remain alive.
9. **Finish:** confirm resources are closed and the process can exit.

Order between steps can vary with the dependency graph. For instance, a telemetry exporter may need an HTTP client to flush; stop/flush the exporter before closing the transport client.

### 9.2. Grace Periods and Shutdown Deadlines

Set one overall shutdown deadline. Each phase receives remaining time rather than waiting indefinitely:

\[
T_{shutdown}=T_{stop}+T_{drain}+T_{cancel}+T_{close}+T_{flush}
\]

When the grace period expires:

- Stop waiting on tasks incapable of finishing within budget.
- Issue cancellation per contract.
- Record still-alive operations/resources.
- Close resources that can be closed safely.
- Allow the supervisor/process manager to apply hard termination at the final deadline.

Do not hold the process forever just because one borrower fails to return a lease. Nor pretend resources are released while operations still use them; explicitly record incomplete cleanup.

### 9.3. Lifecycle Owner Example

~~~java
final class ApplicationRuntime implements AutoCloseable {
    private final HttpServer server;
    private final ExecutorService workers;
    private final Repository repository;
    private final ConnectionPool pool;
    private final AtomicBoolean closed = new AtomicBoolean();

    ApplicationRuntime(
            HttpServer server,
            ExecutorService workers,
            Repository repository,
            ConnectionPool pool) {
        this.server = server;
        this.workers = workers;
        this.repository = repository;
        this.pool = pool;
    }

    @Override
    public void close() throws Exception {
        if (!closed.compareAndSet(false, true)) {
            return;
        }

        server.stop(1); // Stop accepting requests; grace semantics depend on server.
        workers.shutdown();
        try {
            if (!workers.awaitTermination(10, TimeUnit.SECONDS)) {
                List<Runnable> neverStarted = workers.shutdownNow();
                cleanupAbandonedTasks(neverStarted);
                if (!workers.awaitTermination(2, TimeUnit.SECONDS)) {
                    throw new TimeoutException(
                            "Workers still use shared dependencies");
                }
            }
        } catch (InterruptedException interrupted) {
            List<Runnable> neverStarted = workers.shutdownNow();
            cleanupAbandonedTasks(neverStarted);
            Thread.currentThread().interrupt();
            throw interrupted;
        }

        // closeAll closes in reverse list order: repository first, then pool.
        closeAll(List.of(pool, repository));
    }
}
~~~

This is an illustrative skeleton; server, repository, and pool must implement corresponding lifecycle contracts. `cleanupAbandonedTasks` must release resources held by unstarted tasks. If workers still fail to terminate after the grace period, or if shutdown is interrupted, the example does not close dependencies workers might still use; it raises an error so the process manager terminates the process at the hard deadline. `closeAll` continues closing the pool even if `repository.close()` throws. If `Repository` owns the pool, include only `repository` in `closeAll` and do not close the pool a second time in `ApplicationRuntime`.

## 10. Handling Exceptions During Close

Cleanup failures must neither mask primary errors nor skip closing subsequent resources.

### 10.1. `try-with-resources` and Suppressed Exceptions

~~~java
try (ResourceA a = openA();
     ResourceB b = openB()) {
    use(a, b);
}
~~~

If `use()` throws and `b.close()`/`a.close()` also fail, Java keeps the body exception as primary and attaches close errors to `getSuppressed()`. If only close errors occur, the first is thrown and later close errors become suppressed.

Log both primary and suppressed exceptions. Logging only `getMessage()` drops cleanup failure details.

### 10.2. Closing Multiple Resources in a Lifecycle Owner

With lists of long-lived resources, continue closing remaining resources even when one `close()` fails:

~~~java
static void closeAll(List<? extends AutoCloseable> resources)
        throws Exception {
    Exception first = null;
    boolean interrupted = false;
    for (int i = resources.size() - 1; i >= 0; i--) {
        try {
            resources.get(i).close();
        } catch (InterruptedException failure) {
            interrupted = true;
            if (first == null) {
                first = failure;
            } else if (first != failure) {
                first.addSuppressed(failure);
            }
        } catch (Exception failure) {
            if (first == null) {
                first = failure;
            } else if (first != failure) {
                first.addSuppressed(failure);
            }
        }
    }
    if (interrupted) {
        Thread.currentThread().interrupt();
    }
    if (first != null) {
        throw first;
    }
}
~~~

The list must be ordered by acquisition so the loop closes in reverse dependency order. In production, define handling for `Error`, interruption, and resources with dedicated close timeouts; the snippet above focuses on checked/runtime `Exception`s.

### 10.3. Never Swallow Close Errors Silently

Some cleanup can be best-effort, yet requires a policy:

- Log with resource name, owner, and lifecycle phase.
- Increment cleanup failure metrics.
- Preserve suppressed exceptions.
- Never log secrets or sensitive data.
- Distinguish retryable close errors from unrecoverable ones.

Never catch and ignore all exceptions just to make shutdown report success. If file flushing or transaction rollback failed, data state may be unsafe.

## 11. Common Ownership Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Each request creates and closes a shared client | Socket/TLS churn, high latency | Use an app-scoped client |
| Request closes an injected pool | Other requests lose connections | Borrowers never close owner resources |
| Not closing JDBC leases | Pool exhaustion | `try-with-resources` around each lease |
| Two components both assume ownership | Double-close/races | Designate one lifecycle owner |
| No component assumes ownership | File/FD/native leaks | Explicit transfer contracts |
| Closing pools before workers stop | Queries/operations cut off unexpectedly | Stop/drain workers first |
| Closing channels while async writes run | I/O failures or truncated data | Bind channel lifetime to operation |
| Releasing direct/ref-counted buffers early | Use-after-release/corruption | Transfer/retain per contract |
| Forgetting to release buffers on queue rejection | Native memory leaks | Clean up on rejection branches |
| Releasing the same reference twice | Double-release exceptions/corruption | Atomic ownership state and single owner |
| Cleaning up only the happy path | Leaks on timeout/cancel/shutdown | Test every terminal path |
| Relying on GC to close files/sockets/pools | Nondeterministic resource release | Explicit close at the owner |

## 12. Observing Ownership and Detecting Leaks

To confirm resources close properly, monitor:

- Open client/pool counts and lifetimes.
- Active/idle/pending connections and lease ages.
- File descriptor counts by process and type.
- Component-owned open channels/streams/locks.
- Direct buffer counts/capacity/used memory.
- Library ref-count leak detectors where available.
- Tasks still holding resources after timeout.
- Close attempts, close successes, and cleanup failures.
- Shutdown durations and resources still active past the grace period.

### 12.1. Balancing Acquire and Release

For resources with explicit acquire/release:

\[
\text{outstanding}=\text{acquired}-\text{released}
\]

where `released` increments only when release genuinely succeeds per contract. If `acquired` grows while `outstanding` fails to return to baseline after workload stops, track down unreleased owners or non-terminating operations.

Never use resource IDs as metric labels since cardinality can be unbounded. Use bounded-cardinality resource type, pool, component, and outcome labels; keep per-instance details in sampled logs/traces.

### 12.2. Leak Detection in Tests

Tests should verify:

- Resources close when blocks succeed.
- Resources still close when bodies throw exceptions.
- Partial initialization closes already-created resources.
- Borrowers close leases while pools stay alive.
- Owners close pools after borrowers finish.
- Rejection/cancellation-before-start releases payloads.
- Async completions release at the right time.
- Close failures do not block remaining resources from closing.
- Invoking application shutdown twice causes no dangerous double-close.

For direct/native memory, check usage trends across repeated workload cycles rather than asserting heap usage alone. For files/sockets, compare FD/socket counts before and after tests, allowing for runtime/system descriptors.

## 13. Ownership Design Checklist

Before creating resources:

- Identify the owner and lifetime scope.
- Determine whether the resource is shared or exclusive.
- Document whether APIs return owned resources, borrowed views, or leases.
- Specify who closes the underlying resource and who only returns leases.
- Define behavior on partial initialization failure.

During usage:

- Resources are used only within valid lifetimes.
- Borrowers never close shared owner resources.
- Ownership transfers occur only at explicit boundaries.
- Async tasks hold resources until actual completion/abort.
- All success/error/reject/cancel paths include cleanup.
- Buffer reference counts balance per ownership reference.

At shutdown:

- Stop admission and producers first.
- Drain/cancel operations within a finite deadline.
- Wait for consumers to stop before closing dependencies.
- Close in reverse dependency-graph order.
- Close clients before pools when clients depend on injected pools.
- Close pools after leases return or grace periods expire.
- Release file locks/channels/streams and buffers by owner.
- Flush telemetry before closing transports needed by exporters.
- Record cleanup failures and lingering resources.

Clear ownership defines who may use a resource, who must close it, and when its lifetime ends. When app-scoped clients/pools, task-scoped files/channels, and ownership-referenced buffers are managed properly, applications avoid double-close, use-after-release, and resource leaks; graceful shutdown can also stop producers, drain consumers, and release resources in exact dependency order.
