# Reclaiming in Reverse Order of Dependent Allocation

A runtime application often creates multiple resources with dependency relationships. A `ResultSet` requires a valid `Statement`; a `Statement` requires a `Connection`; a reading stream may require an open socket or file; a running worker may require a database client and connection pool. If an underlying resource is closed before the components using it finish, the application can suffer I/O errors, failed requests, unflushed writes, or background tasks accessing closed objects.

The safe rule is to **allocate underlying resources first and dependent resources afterward; when finishing, reclaim dependent resources first and underlying resources afterward**. For a linear allocation chain, that is LIFO (Last In, First Out) order. For systems with multi-branch dependencies, terminate using components before closing the resources they rely on. This is a core part of ownership and runtime resource lifecycle management: each resource has a clear owner, clear start/end timing, and an appropriate release rule.

## 1. Why Does Reclamation Order Matter?

Runtime resources do not exist in isolation. Higher-level components frequently hold references to or use services from lower-level components. For example:

```mermaid
flowchart TD
    A[Connection pool] --> B[Connection]
    B --> C[Statement]
    C --> D[ResultSet]
```

Arrows in the diagram indicate usage dependencies: `ResultSet` requires `Statement`, `Statement` requires `Connection`, and `Connection` is acquired from `Connection pool`. The allocation sequence generally goes from base to top:

1. Acquire a connection from the pool.
2. Create a statement on the connection.
3. Execute the query and obtain a result set.
4. Read data from the result set.

Upon completion, reclamation runs in the reverse direction:

1. Close the result set.
2. Close the statement.
3. Close the connection to return it to the pool.
4. Only close the connection pool once all components using the pool have stopped.

If the connection is closed before reading the result set finishes, subsequent read operations may fail. If the pool is closed while workers are still acquiring connections, running requests may error or fail to complete.

This principle applies to files, sockets, streams, buffers, transactions, locks, thread pools, schedulers, and clients connecting to external services.

## 2. Dependency Model and Allocation Order

### 2.1. Underlying resources and dependent resources

Suppose resource A requires B to remain active throughout A's lifetime. We say A **depends on** B. Then:

- B must be allocated or initialized before A.
- A must terminate before B is reclaimed.
- B may only be closed when no A is still using it.

For example, a `BufferedInputStream` uses a `FileInputStream`. The file must be opened before creating the outer wrapping stream; upon completion, the wrapping buffer/stream needs to flush or release state before the underlying file closes.

### 2.2. Reverse order in a dependency chain

For a chain:

\[
B \rightarrow A \rightarrow C
\]

where A depends on B and C depends on A, the allocation order is B, A, C; the reclamation order is C, A, B.

In practice, dependency relationships may form a graph rather than a chain. In that case, close in **reverse topological order**: a component may only be reclaimed after all components depending on it have finished. Independent resources do not strictly require a single fixed order; using LIFO by allocation order is a simple and safe convention when resources are created in nested scopes.

```mermaid
flowchart TD
    subgraph Acquire[Allocation order]
      direction TB
      A1[1. Open file] --> A2[2. Create input stream]
      A2 --> A3[3. Create parser]
    end
    subgraph Release[Reclamation order]
      direction TB
      R1[1. Close parser] --> R2[2. Close stream]
      R2 --> R3[3. Close file]
    end
```

### 2.3. Not all resources have the same ownership relationship

A resource may be **owned** by the component that created it, or only **borrowed** from another component. A borrowing component is granted usage rights for a period of time, but must not unilaterally close the owner's resource.

Examples:

- A function receiving an `InputStream` from a caller usually only reads the stream; the caller is responsible for closing the stream.
- A function opening a file itself for processing usually owns the stream and must close it before returning.
- A service receiving a shared `DataSource` usually does not close the `DataSource` after each request; the bootstrap component or application container manages the pool's lifecycle.
- A request acquiring a `Connection` from a pool owns the connection handle in request scope and must close the handle to return it to the pool.

Before designing cleanup, determine who owns the resource, who only borrows it, and when ownership is transferred. If multiple components each believe they are the owner, double-close can occur. If no component takes closing responsibility, the resource can leak.

## 3. Practical Rules

### 3.1. Allocate underlying first, dependent afterward

Create resources according to usage relationships. Do not create a higher-level component and only afterward initialize a dependency it needs to operate, unless the API supports lazy initialization with clear state rules.

Example with JDBC:

| Order | Action | Resource created |
|---:|---|---|
| 1 | `dataSource.getConnection()` | Connection handle |
| 2 | `connection.prepareStatement(...)` | PreparedStatement |
| 3 | `statement.executeQuery()` | ResultSet |
| 4 | Read results | Use ResultSet |

### 3.2. Reclaim dependent first, underlying afterward

When work ends, release resources in reverse order. Closing higher-level components first gives them the opportunity to flush data, finish operations, and release references to underlying components.

| Dependent resource | Underlying resource | Termination order |
|---|---|---|
| ResultSet | Statement | Close ResultSet first |
| Statement | Connection | Close Statement first |
| Connection handle | Connection pool | Return handle first; pool closes after application stops |
| Buffered stream/writer | File stream | Flush/close wrapper before closing underlying file |
| Reader/Writer over socket | Socket | Close streams using socket before closing socket, per API contract |
| Worker task | Executor and clients used by task | Finish tasks first; then stop executor and close clients |
| Service depending on database client | Database client/pool | Stop service first; close client afterward |

Some wrappers take ownership of the underlying resource and close it automatically. In that case, designate only one owner responsible for closing the wrapper; avoid closing the same resource redundantly across scopes if the API does not guarantee idempotent `close`.

### 3.3. Reclaim in the right scope

Resources should be closed in the smallest scope that accurately defines their lifecycle:

- Resource used only within one function: close before the function returns.
- Resource tied to one request: close when the request finishes or is cancelled.
- Resource shared across one service: close when the service stops.
- Resource shared application-wide: close during the application context shutdown phase.

Do not hold files, sockets, connections, or buffers longer than necessary. Conversely, do not close a shared resource simply because an individual request has completed.

## 4. Using try-with-resources in Java

Java provides `try-with-resources` to automatically close resources implementing `AutoCloseable`. Resources are initialized in declaration order and closed in reverse order when leaving the `try` block, even on exception.

```java
try (Connection connection = dataSource.getConnection()) {
    try (PreparedStatement statement =
             connection.prepareStatement("SELECT id, name FROM customer WHERE active = ?")) {
        statement.setBoolean(1, true);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                long id = resultSet.getLong("id");
                String name = resultSet.getString("name");
                processCustomer(id, name);
            }
        }
    }
}
```

When exiting the nested scopes, Java closes `ResultSet`, then `PreparedStatement`, and finally `Connection`. For a connection obtained from a pool, `close()` typically returns the handle to the pool per driver/pool contract; it does not necessarily close the physical database connection.

Multiple resources can be declared in a single `try` if later resources do not need separate nested scopes:

```java
try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    parse(reader);
}
```

`Files.newBufferedReader` creates the necessary stream chain and returns the outermost reader. The scope manages this reader; on close, the wrapper releases delegates per the library contract. Wrappers such as `BufferedInputStream` and `InputStreamReader` usually close their underlying delegates, so do not register the same wrapper/delegate chain as multiple independent owners if doing so leads to unnecessary duplicate closes.

### 4.1. Exceptions during processing and closing

If the `try` body throws an exception, `try-with-resources` still attempts to close initialized resources. If closing operations also fail, Java preserves the primary exception and records additional closing errors as *suppressed exceptions*. This keeps the original error from being obscured by cleanup errors.

This is why structured lifecycle management should be preferred over scattered manual `close()` calls across branches. For APIs that do not support `AutoCloseable`, organize `try`/`finally` so cleanup always runs and does not lose the primary exception.

### 4.2. Partially initialized resources

Suppose opening a file succeeds, creating a decoder succeeds, but creating a parser fails. Only resources already successfully initialized need cleanup. `try-with-resources` handles this automatically: if initializing a subsequent resource fails, previously created resources are still closed in reverse order.

If managing manually, track explicitly which resources have been allocated. Never call `close()` on an uninitialized variable or assume every step succeeded.

## 5. Examples With Files, Streams, and Buffers

A file reading pipeline may involve a file descriptor, byte stream, buffer, and parser. The parser uses the buffer; the buffer uses the stream; the stream uses the file descriptor.

```mermaid
flowchart TD
    A[File descriptor] --> B[FileInputStream]
    B --> C[BufferedInputStream]
    C --> D[Parser]
```

When finishing:

1. The parser stops reading and releases internal state.
2. The buffer is closed, or flushed if it is a write stream.
3. The underlying stream is closed to release the file descriptor.

For write streams, the flush step is critical: buffered data must be pushed down to the underlying stream before the file closes. Standard wrapper `close()` methods usually perform the required flush per API contract. Do not call `flush()` alone and forget `close()`, because the file descriptor may still remain open.

Example:

```java
try (BufferedWriter writer = Files.newBufferedWriter(
        outputPath, StandardCharsets.UTF_8)) {
    writer.write("runtime resource report");
    writer.newLine();
    writer.write("completed");
}
```

`Files.newBufferedWriter` returns a wrapper managing the required resource chain. Closing the writer when leaving scope flushes and closes the stream per the library contract.

Not all buffers share the same lifecycle. `ByteBuffer.allocate()` creates an on-heap buffer managed by Java memory management; direct buffers use off-heap memory and follow different management rules. When a library provides `close`, `release`, or reference-counting APIs, obey the library's contract. Never assume every direct buffer can be freed immediately simply by dropping references.

## 6. Examples With Sockets and Connection Pools

### 6.1. Sockets and streams

A socket provides a data channel; input/output streams are built on top of that socket. Active streams depend on the socket remaining open. When ending a session:

- Stop sending/receiving new data.
- Complete or cancel pending operations per timeout policy.
- Close streams/wrappers per API contract.
- Close the socket to free operating system resources.

If a socket is closed while another thread is still reading or writing, that operation may fail. Therefore, before closing a shared socket, coordinate worker state and ensure no valid work still needs the socket.

### 6.2. Connection pools

A connection pool is a long-lived resource at application level. Requests only borrow a connection handle for the duration of their work. When a request finishes, close the handle to return the connection to the pool; do not close the pool after each request.

The lifecycle typically takes this form:

```mermaid
flowchart TD
    A[Application startup] --> B[Create connection pool]
    B --> C[Service accepts requests]
    C --> D[Acquire connection]
    D --> E[Execute query]
    E --> F[Close ResultSet and Statement]
    F --> G[Close Connection handle, return to pool]
    G --> C
    C --> H[Service shutdown]
    H --> I[Close connection pool]
```

Closing the pool too early can prevent running requests from acquiring connections or completing. Closing the handle too late keeps the connection occupied, exhausting the pool and forcing other requests to wait. Therefore, request scope must manage the handle; application scope manages the pool.

## 7. Dependent Resources in Background Tasks and Application Shutdown

An easily overlooked case is the shutdown order for services with asynchronous workers. Suppose workers read messages, query a database, and write results to files. Workers depend on the message consumer, database client, file service, and executor. If the database pool is closed before workers finish, running workers may fail mid-flight.

Shutdown order should proceed from consuming components down to underlying dependencies:

1. Stop accepting new work or stop consuming new messages.
2. Mark the service as stopping so no new tasks are created.
3. Wait for running tasks to complete within a bounded duration.
4. Cancel remaining tasks when the deadline expires and handle incomplete state per business policy.
5. Stop the executor/scheduler and confirm workers are no longer using dependencies.
6. Close clients, connection pools, file services, or shared underlying resources.
7. Terminate the application context.

The exact order depends on architecture. If the executor is owned by a service, the service must stop and await the executor before closing clients used by tasks. If a framework manages lifecycle, declare dependency relationships or destroy order so the framework executes properly.

Pseudocode example:

```java
public void shutdown() throws InterruptedException {
    stopAcceptingNewWork();

    executor.shutdown();
    boolean workersStopped = executor.awaitTermination(20, TimeUnit.SECONDS);
    if (!workersStopped) {
        executor.shutdownNow();
        workersStopped = executor.awaitTermination(5, TimeUnit.SECONDS);
    }

    if (!workersStopped) {
        // Notify lifecycle manager to handle deadline/escalation.
        // Do not close dependencies that running tasks are still using.
        throw new IllegalStateException("Workers are still using application dependencies");
    }

    databaseClient.close();
}
```

This illustrative code must be adapted to the task cancellation mechanism and actual APIs. `shutdownNow()` primarily sends interrupt requests; it does not guarantee all tasks stop immediately. Tasks must respond to interruption or have I/O timeouts. If tasks are still running, dependencies cannot be considered safe to close; the lifecycle manager must apply an escalation policy or terminate the process at the defined deadline. Do not proceed to close dependencies currently in use by tasks.

### 7.1. Shutdown deadlines

Shutdown also needs a time budget. Waiting forever can prevent a process from stopping within container/orchestrator deadlines. Closing dependencies too early can cause running work to fail. Set an overall deadline, allocate time across stopping intake, draining tasks, cancelling tasks, and closing dependencies; log remaining task counts and reasons for incomplete shutdown.

## 8. Locks and Scoped Releasable Resources

Locks also have lifecycles: a thread acquires a lock to protect a data region and must release the lock on every exit path. When holding nested locks, releasing in reverse order of acquisition makes scopes easier to read and reduces the risk of omissions.

```java
lockA.lock();
try {
    lockB.lock();
    try {
        updateSharedState();
    } finally {
        lockB.unlock();
    }
} finally {
    lockA.unlock();
}
```

Lock acquisition order across multiple threads must still be designed consistently to avoid deadlocks. The rule of releasing locks in reverse order does not replace a system-wide lock ordering strategy.

For semaphores, permits, transactions, or tracing spans, use `try`/`finally` or equivalent scoped APIs to ensure return/closing on exceptions, early returns, or cancellation.

## 9. Handling Errors During Reclamation

Cleanup can also fail. For example, flushing a file may throw `IOException`, closing a socket may fail, or rolling back a transaction may fail. One cleanup error must not cause remaining resources to be forgotten.

When managing manually, you must:

- Attempt to close every allocated resource, even if an earlier close failed.
- Preserve the primary exception from the work; record cleanup errors as suppressed exceptions or correlated logs.
- Never mask the original error with an exception thrown in `finally`.
- Never assume `close()` always succeeds or is always idempotent.
- Design cleanup to be safely callable multiple times only when the API contract permits; otherwise, track ownership state explicitly.

For Java resources implementing `AutoCloseable`, `try-with-resources` is the default choice because the language defines reverse-order closing and suppressed exception preservation.

### 9.1. Partially allocated resources

If the third allocation step fails, the two previously created resources must still be reclaimed. A safe pattern is to immediately place each successful creation inside a cleanup scope. Avoid writing a long chain of allocations and starting `try`/`finally` only after all steps succeed, because a mid-chain error can leak already opened resources.

### 9.2. Timeouts and cancellation

When a request exceeds its deadline or a user cancels an operation, cleanup must begin even though the normal processing path did not complete. Cancelling a task does not mean resources have already been released; the task must stop I/O operations, close streams, return connections, and release locks in `finally` or an equivalent mechanism.

## 10. Common Design Mistakes

- **Closing underlying dependencies too early.** For example, closing the connection pool while workers are still querying the database.
- **Closing in creation order instead of reverse order.** Dependent resources are closed after their foundation has become invalid.
- **Not designating an owner.** Multiple components close the same resource or no one takes closing responsibility.
- **Closing a borrowed resource.** A utility function closes a stream/connection passed by the caller even though the caller still needs it.
- **Double-closing wrapper and delegate.** Both the wrapper and calling code close an underlying resource that the wrapper already owned.
- **Cleanup running only on the success path.** Exceptions, early returns, timeouts, or cancellation skip closing.
- **Calling `shutdownNow` and immediately closing dependencies.** Tasks may not yet have responded to interrupts and may still be using dependencies.
- **Waiting indefinitely on shutdown.** A hung worker can prevent the process from stopping.
- **Closing pool handles too late.** Connections are not returned to the pool, forcing other requests to wait or time out.
- **Ignoring close errors.** Cleanup exceptions mask the original error or prevent remaining resources from being released.

## 11. Lifecycle Design Checklist

Before putting a component into operation, check:

- [ ] Every resource has a clear owner and rules for borrowed/owned status or ownership transfer.
- [ ] Underlying resources are created before dependent resources.
- [ ] Dependent resources terminate before underlying resources.
- [ ] For nested allocation chains, cleanup runs in LIFO order.
- [ ] For dependency graphs, all consumers have stopped before dependencies are closed.
- [ ] Resources are closed in the right scope and on exception/cancellation paths as well.
- [ ] Partially initialized resources are cleaned up when later steps fail.
- [ ] Wrappers and delegates have a unified ownership rule to prevent double-close.
- [ ] Workers are drained or stopped before the clients/pools they use are closed.
- [ ] Shutdown has a deadline, timeouts, and logging for tasks that do not stop on time.
- [ ] Cleanup errors are recorded without masking the primary exception.
- [ ] Connections, files, sockets, buffers, locks, and permits are returned/closed per API contract.

When designing lifecycles, start by asking which component is using which resources and who is responsible for releasing each resource. From those relationships, determine the allocation order from base to dependents, and then determine reclamation in the reverse direction. LIFO is an easy-to-apply rule for nested scopes; for services and workers sharing dependencies, stop consumers before closing dependencies. Combining clear ownership, structured cleanup, timeouts, and exception handling helps applications prevent leaks, premature closes, and failures during shutdown.
