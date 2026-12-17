# Distinguishing Exclusively Owned Resources and Borrowed Resources

In a runtime application, a component may create, open, or acquire a resource to perform work. That component needs to know whether it is responsible for ending the resource's lifecycle or merely granted usage rights for a period of time. This distinction is **resource ownership**.

When ownership boundaries are unclear, applications are prone to two opposing classes of bugs: releasing a resource while another component is still using it, or failing to release it because every component assumes somewhere else will do it. Consequences can include read/write errors on a closed resource, inconsistent data, connections returned to the pool too early, file descriptor exhaustion, or steadily growing off-heap memory.

Ownership management is part of runtime resource management. It applies to heap and off-heap memory, threads, files, sockets, connection pools, buffers, and logical quotas such as semaphore permits. The goal is to clearly define who may use a resource, who is responsible for reclaiming it, and when that responsibility ends.

## Learning Objectives

After this lesson, learners can:

- Distinguish exclusively owned resources, borrowed resources, transferred resources, shared resources, and pooled resources.
- Identify the owner, users, and lifetime of a resource.
- Design APIs that clearly express which component is allowed to close, return, or transfer a resource.
- Properly manage the lifecycle of connections, sockets, files, threads, and off-heap buffers.
- Recognize use-after-close, double close, resource leaks, and premature return of resources to a pool.
- Verify ownership in asynchronous processing flows as well as under timeouts, cancellation, and shutdown.

## 1. What is Ownership?

Ownership is the responsibility for managing a resource's lifecycle. The owner decides when the resource is created or acquired, who may use it, when it expires, and how to release or return it.

Three roles must be distinguished:

- **Owner:** the component responsible for ending the resource's lifecycle—for example, closing a file, closing a socket, freeing native memory, shutting down an executor, or returning a resource to a pool.
- **Borrower:** the component granted permission to use the resource within a specified scope or duration. The borrower must obey the usage contract and must not unilaterally terminate the resource's lifecycle unless assigned that responsibility.
- **Consumer:** the component performing operations on the resource. A consumer may simultaneously be the owner or a borrower, depending on design.

For example, a service that opens a file to read configuration is the owner of the file handle and must close it after reading. A function receiving an `InputStream` from a caller solely to parse data may be a borrower; if the contract says the caller retains ownership, the function must not close the stream itself. Conversely, if an API accepts a stream with a commitment to take over closing responsibility, ownership has been transferred to that API.

Ownership is not just the question “who calls close?”. It also answers:

- Which scope does the resource belong to: a single statement, a request, a session, a component, or the entire process?
- Who has permission to use it and for how long?
- May the resource be shared concurrently?
- What happens when an operation fails, times out, is cancelled, or the process shuts down?
- When returning or closing the resource, how are existing references and tasks using it handled?

## 2. Five Common Ownership Models

### 2.1. Exclusive ownership

One component has authority to manage the resource's lifecycle and is responsible for releasing it. Other components may temporarily borrow usage rights, but may not unilaterally close or transfer the resource.

Examples:

- A repository opens a file and is responsible for closing the file.
- A component creates an `ExecutorService` and is responsible for shutting down the executor when the component stops.
- An object manages a native memory region and is responsible for freeing that memory region.
- A server socket is owned by a server component and closed when the server stops accepting connections.

This model is easy to reason about because there is a single place with ultimate responsibility. Prefer clear ownership in small scopes: a request owns the request's stream; a component owns the component's pool; the application owns the application's shared executor.

### 2.2. Borrowing

A borrower may only use the resource according to contract. Usage rights may be bounded by a function call scope, a lease, a lock, or a deadline. The borrower must not close, return to a pool, or continue using the resource after borrowing rights end.

For example, a function receives a `Connection` from its caller to run a query. If the caller owns the connection, the function only creates and closes the `PreparedStatement`/`ResultSet` it opens itself; the function does not close `Connection`.

~~~java
void loadCustomer(Connection connection, long customerId)
        throws SQLException {
    String sql = "SELECT id, name FROM customers WHERE id = ?";

    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setLong(1, customerId);

        try (ResultSet resultSet = statement.executeQuery()) {
            if (resultSet.next()) {
                System.out.println(resultSet.getString("name"));
            }
        }
    }
    // Connection still belongs to the caller and remains valid.
}
~~~

In this example, the function borrows `Connection` but owns the statement and result set it creates. Ownership can differ at each resource level within the same operation.

Borrowing is usually suitable when:

- The function only needs to operate on the resource briefly.
- The caller needs to reuse the resource after the function returns.
- Multiple functions coordinate on the same transaction or session.
- The resource-managing component wants to retain control over when closing occurs.

Borrowers must obey contracts regarding thread-safety, usage duration, and reference retention. A non-thread-safe resource does not automatically become safe merely by being passed through multiple functions.

### 2.3. Ownership transfer

Transfer occurs when the current owner hands lifecycle management responsibility to another component. After a successful transfer, the previous owner must not continue using or releasing the resource unless the contract explicitly permits shared access.

For example, an API accepts an `InputStream` and commits to closing it itself after processing. The caller has transferred ownership to the API:

~~~java
void importAndClose(InputStream input) throws IOException {
    try (InputStream ownedInput = input) {
        parseAndStore(ownedInput);
    }
}

void caller(Path path) throws IOException {
    InputStream input = Files.newInputStream(path);

    // From the point of the call, importAndClose is responsible for closing input.
    importAndClose(input);

    // Do not read or close input again here.
}
~~~

The snippet illustrates a transfer contract. In real APIs, function names, documentation, and parameter types should state clearly that the function takes ownership. Java cannot automatically check all ownership violations at compile time, so API conventions and reviews remain important.

Transfer can also occur when placing a resource into a queue for a worker to process. If the worker receives ownership of a file or buffer, the producer must stop using it after enqueuing succeeds. If enqueuing fails, the producer must retain release responsibility. Therefore, clearly define when the transfer point occurs and who handles the failure path.

### 2.4. Shared ownership

Multiple components simultaneously hold rights to use a resource. This model requires a mechanism to determine when no one is using the resource anymore and who has the final authority to release it.

Examples include a shared cache, a connection pool, a shared buffer, or a singleton service with an application-wide lifecycle. Shared ownership is more complex because one component may want to close the resource while another component is still using it.

Ways to control it:

- Have a single higher-level owner manage the lifecycle, while other components only borrow.
- Use reference counting when the number of participating holders can vary and the library provides safe support.
- Use locks, read/write locks, or appropriate synchronization to prevent closing while in use.
- Use time-bounded leases with clear renewal and revocation rules.
- Use a lifecycle manager to coordinate the shutdown order of components.

In many applications, the “one owner, many borrowers” model is easier to control than giving every consumer permission to close the same resource.

CPUs differ from files, sockets, or buffers: a request does not own a fixed portion of CPU to close later. The operating system and runtime schedulers distribute CPU time within host or container limits. Applications manage this capacity indirectly by limiting concurrent running tasks, setting quotas or semaphore permits, and throttling work intake. The component owning the executor or admission controller is responsible for managing those limits; tasks only use processing capacity while running and must not unilaterally alter the shared budget.

### 2.5. Pooled lease

The pool owns physical resources and grants consumers temporary usage rights. A consumer receives a handle or lease; upon completion, the consumer returns the lease to the pool. Returning a lease usually does not mean closing the physical resource.

For example, a connection pool owns the physical database connections. A request borrows a `Connection` proxy. When the request calls `close`, the proxy typically returns the connection to the pool for another request to use. If the borrower holds the connection too long or forgets `close`, the pool runs short of available connections. If the borrower uses the connection after calling `close`, it may be operating on a connection already issued to another request.

~~~java
try (Connection connection = dataSource.getConnection()) {
    loadCustomer(connection, customerId);
}
// close returns the connection to the pool per the DataSource contract.
~~~

For pooled resources, distinguish:

- **Physical resource:** created, configured, validated, and destroyed by the pool.
- **Lease/handle:** represents usage rights for a period of time.
- **Borrower:** uses the lease and must return it exactly once when done.
- **Pool:** tracks idle, leased, faulty, or evictable resources.

Never retain a lease after returning it to the pool. Do not share a single borrowed connection across multiple concurrent requests unless the driver and transaction design explicitly permit it.

## 3. Ownership and Responsibility Comparison Table

| Model | Who may use it? | Who is responsible for releasing? | Primary risk |
|---|---|---|---|
| Exclusive ownership | Owner and borrowers permitted by owner | Owner | Owner forgets to close or closes while borrower is still using |
| Borrowing | Borrower within granted scope/duration | Original owner | Borrower closes by mistake or uses after expiry |
| Transfer | Component receiving ownership | Receiving component after transfer point | Both sides close it or both assume the other will close it |
| Shared | Multiple consumers per contract | Shared owner or final management mechanism | One consumer closes too early; insufficient synchronization |
| Pool/lease | Borrower while holding lease | Pool owns physical resource; borrower returns lease | Forgetting to return, returning twice, or using expired lease |

The same type of resource can pass through multiple models over its lifecycle. A server may own a listening socket, transfer an accepted socket to a connection handler, and then the handler borrows a buffer from a buffer pool and returns the buffer after processing. Describe ownership separately for each object rather than assuming all resources in a request share the same owner.

## 4. Defining Ownership Boundaries Along the Lifecycle

A typical lifecycle can be represented by these states:

1. **Unallocated:** no resource or usage right exists yet.
2. **Created or acquired:** an owner creates the resource or obtains a lease from a pool.
3. **In use:** owner or borrower operates according to contract.
4. **Transferred or shared:** rights and responsibilities change at a defined transfer point.
5. **Closed, released, or returned:** the resource is freed or returned to the pool.
6. **Terminated:** the handle is no longer valid; must not be reused.

The diagram below shows the basic lifecycle of a resource borrowed from a pool:

~~~mermaid
stateDiagram-v2
    [*] --> Available: Pool creates and manages
    Available --> Leased: Borrower acquires successfully
    Leased --> InUse: Start using
    InUse --> Returned: Borrower releases per contract
    Leased --> Returned: Cancelled before use
    Returned --> Available: Pool validates and reuses
    InUse --> Invalid: Error detected or lease expired
    Invalid --> Destroyed: Pool destroys resource
    Available --> Destroyed: Pool shuts down or expires
    Destroyed --> [*]
~~~

For exclusively owned resources, states are usually simpler: the owner creates, uses, and then closes. For shared resources, additional states are needed for active references or active borrowers. For asynchronous resources, the lifetime may extend beyond when the calling function returns; therefore, the release point must be tied to when the work actually finishes.

A good design must clearly answer these questions:

- Who creates or acquires the resource?
- At what moment does ownership begin?
- Is a function receiving the resource a borrower or a new owner?
- May the resource be stored in a field or passed to another thread?
- Who handles partial initialization or operation failures?
- Who releases on the success path, exceptions, timeouts, and cancellation?
- How is use after release prevented?
- Which component shuts down first so resources are not closed while consumers remain active?

## 5. Ownership in Java: try-with-resources and AutoCloseable

Java provides the `AutoCloseable` interface and the `try-with-resources` construct to express resources with a close operation. When exiting the block, Java automatically calls `close`, even if an exception occurs. Many resources such as `InputStream`, `OutputStream`, `Connection`, `Statement`, and `ResultSet` support this mechanism.

~~~java
try (BufferedInputStream buffered =
         new BufferedInputStream(Files.newInputStream(path))) {
    parse(buffered);
}
~~~

When declaring multiple resources in the same `try-with-resources`, Java closes them in the reverse order of declaration. A wrapper like `BufferedInputStream` also typically closes the underlying stream it wraps, so only the outermost handle needs to be managed if the wrapper is responsible for closing the underlying handle. Nested closing must follow each API's contract.

When an exception occurs inside the block and `close` also throws an exception, Java preserves the primary exception and records the closing error as a suppressed exception. This prevents losing the original error during cleanup.

A useful principle is to **close the resource in the exact scope that owns it**. If a method creates a file stream, that method usually closes the stream. If a method receives a stream borrowed from the caller, it does not close the stream. If a method takes ownership, API documentation must clearly state that the method will close the stream even if processing fails.

Two different contracts can be expressed through naming and documentation:

~~~java
// Borrowed: caller retains ownership of the stream.
void parseBorrowed(InputStream input) throws IOException {
    parse(input);
}

// Owned: method takes responsibility for closing the stream.
void parseOwned(InputStream input) throws IOException {
    try (InputStream owned = input) {
        parse(owned);
    }
}
~~~

Java does not have a borrow checker system like some languages. After a resource is closed, the Java reference can still exist; the compiler does not guarantee that the reference won't be reused. Therefore, limit variable scope, avoid storing borrowed handles in long-lived fields, and document ownership contracts explicitly.

## 6. Applying Ownership to Runtime Resources

### 6.1. Files and sockets

The component opening a file or socket is usually the owner and must close it on every exit path. If a socket is transferred to a connection handler, the server must not continue closing the socket independently of the handler's lifecycle, unless shutdown is coordinating the termination of all connections.

For server sockets:

- The server component owns the listening socket.
- The server accepts a client socket.
- Client socket ownership is transferred to the connection handler upon successful handoff.
- The handler closes the client socket when the session ends.
- The server closes the listening socket when stopping accepting connections.
- On shutdown, the server asks handlers to stop and waits for handlers to release sockets within a deadline.

Avoid closing the same socket from multiple uncoordinated places. Calling `close` can cause pending read/write operations to fail; that can be a valid cancellation mechanism during shutdown, but it must be intentional behavior.

### 6.2. Connection pools

The `DataSource` or pool component owns the pool and physical connections. Requests only own the issued lease/handle. Requests must close the handle in `finally` or `try-with-resources` to return it to the pool.

Do not hold connections longer than the necessary query or transaction scope. Avoid making HTTP calls, waiting for user input, or performing lengthy computations while holding a connection. The longer a connection is held, the more connections are needed to serve the same throughput.

If a connection fails, the borrower must follow the API to mark or evict the broken connection. Do not directly close the physical socket underneath a pool proxy unless the API permits it. If a lease is forgotten, leak detection may log long borrow durations; such logs are an investigation signal, not sole proof of a bug.

### 6.3. Threads and ExecutorService

A thread pool or `ExecutorService` typically belongs to the component that created it. That component must decide when to stop accepting tasks, wait for running tasks, and terminate workers.

Tasks executed by an executor do not own the worker thread. A task must not call `shutdown` on a shared executor simply because its own task completed. A service receiving an `ExecutorService` externally usually only borrows the right to submit tasks, unless the contract clearly states the service takes ownership.

~~~java
final class ReportService {
    private final ExecutorService executor;

    // Executor injected from outside: ReportService only borrows it.
    ReportService(ExecutorService executor) {
        this.executor = executor;
    }

    Future<Report> generateAsync() {
        return executor.submit(this::generate);
    }

    private Report generate() {
        // Generate report.
        return new Report();
    }
}
~~~

In this example, the lifecycle manager or the component that created the executor is responsible for shutting it down. When stopping the application, stop accepting new work, wait for current tasks for a defined duration, and then request cancellation of remaining tasks if needed. Never shut down a shared executor inside a normal request.

### 6.4. Heap and Java objects

Heap objects are reclaimed by the garbage collector when no longer reachable from GC roots. Even so, logical ownership is still necessary. A cache, listener, static collection, or callback can retain references causing objects to survive longer than expected. This is a reference-retention leak even though there is no `close` operation.

A cache-managing component should have size limits, an eviction policy, and a clear lifecycle. When a component stops, it must deregister listeners or remove references it registered if the contract requires it. Passing an object reference to a consumer does not necessarily transfer business ownership of the object.

### 6.5. Off-heap memory and buffers

Off-heap memory is not managed by the garbage collector in the same way as ordinary heap objects. Allocation APIs may require explicit release or provide a closeable scope/arena. The component creating the memory region or owning the arena must be responsible for freeing it after all usage operations finish.

With a buffer pool, the pool owns the physical memory while the borrower owns the lease. The borrower must return the buffer exactly once. Do not retain a `ByteBuffer` after returning it to the pool, because the buffer may have been issued to another consumer and data could be overwritten.

~~~java
ByteBuffer buffer = bufferPool.acquire();

try {
    buffer.clear();
    readDataInto(buffer);
    buffer.flip();
    process(buffer);
} finally {
    bufferPool.release(buffer);
}

// Do not read or write buffer after release.
~~~

The example assumes `bufferPool` provides a matching acquire/release contract. In real implementations, verify whether the API supports release on exception, whether buffers can be shared, and whether consumers can keep slices/duplicates. A slice or duplicate still references the underlying memory, so returning the buffer while a view is still in use can cause hard-to-detect data corruption.

With APIs that manage native memory by scope, only close the scope after all operations using that memory have completed. Never allow an asynchronous task to continue accessing memory after the scope is closed.

## 7. Ownership in Asynchronous Processing

A common mistake is passing a resource reference to another thread while the previous owner has already closed or returned the resource. The calling function may finish very quickly, while the asynchronous task is still running.

Lifecycle bug example:

~~~java
void handleRequest() throws IOException {
    try (InputStream input = openRequestBody()) {
        executor.submit(() -> parse(input));
    }
    // Block ends and input is closed while the task may not have finished yet.
}
~~~

The task may start after `input` has closed. There are two common design approaches:

1. Keep ownership in the coordinating component and release only after the task completes.
2. Create a data copy or transfer ownership to the task, so the task closes it upon completion.

Example transferring ownership to the task after successful submission:

~~~java
void handleRequest() throws IOException {
    InputStream input = openRequestBody();

    try {
        executor.submit(() -> {
            try (InputStream ownedInput = input) {
                parse(ownedInput);
            } catch (IOException exception) {
                recordFailure(exception);
            }
        });
        // Ownership has transferred to the task after successful submission.
    } catch (RejectedExecutionException exception) {
        // Submission failed: caller remains owner and must close.
        input.close();
        throw exception;
    }
}
~~~

This example illustrates the ownership contract. Real systems also need to define handling when a task is cancelled before running, when the executor shuts down, or when a task is removed from the queue. If a task never starts, the `try-with-resources` block inside the task will not run; therefore, a task/lease management mechanism is needed to release resources even when tasks are discarded. Another approach is to read the data into a bounded byte array before submitting, so the task receives data independent of the request stream.

For asynchronous processing, clearly determine:

- Is successful submission the point of ownership transfer?
- Who closes the resource if submission is rejected?
- Who closes it if the task is cancelled before starting?
- Who releases it if a running task is interrupted?
- Is the resource safe to access from multiple threads?
- Is the task's deadline shorter than the resource's lifetime?

Cancellation does not automatically release all resources. Tasks must respond to interrupts or cancellation tokens, exit operations cleanly, and run the required cleanup.

## 8. Leases, Timeouts, and Borrow Duration Limits

A lease is the right to use a resource for a period of time. It is commonly used with connection pools, distributed locks, worker leases, or resources managed by a central service.

A lease should define:

- Start and expiration times.
- Whether renewal is permitted and under what conditions.
- Whether early release is possible.
- What happens if the borrower dies or loses connection.
- Whether there is a fencing token or generation to prevent an old borrower from continuing to write after the lease has been granted to a new borrower.

Acquisition timeout limits how long to wait to obtain the resource. Usage timeout limits how long the resource may be held or operated on. These two timeouts serve different purposes.

For example, a request waits up to 100 ms to obtain a connection from the pool. Once acquired, the transaction has a 1-second query timeout and an overall 2-second request deadline. If the caller times out while the query is still running, the connection may still be held. The driver or data access layer needs to support appropriate cancellation; the caller must wait for or handle actual termination before returning the connection.

With distributed leases, expiration does not necessarily stop an old process. A process might pause for a long time and then resume running after its lease expired. If the old process still writes data, it can corrupt the new owner's results. Monotonically increasing fencing tokens or generation validation on the write-receiving side helps reject operations from stale owners.

## 9. Common Ownership Bugs

| Bug | Symptom | Common cause | Prevention |
|---|---|---|---|
| Resource leak | Connections, files, sockets, or buffers held forever | No clear owner; missing cleanup on error path | Assign owner; use finally/try-with-resources; monitor borrow duration |
| Use-after-close | Reading/writing after resource closed or returned to pool | Borrower holds reference longer than lease | Restrict scope; don't store borrowed handles in fields; check state |
| Double close/release | Resource closed or returned twice | Multiple components think they are owner | Single owner or contractually idempotent release |
| Premature close | One consumer closes while another still uses | Shared ownership lacking synchronization | Single lifecycle manager; ref count or lock if needed |
| Ownership ambiguity | Nobody or multiple places handle cleanup | API doesn't specify borrowed vs. owned | Document contract in method name, docs, and wrapper type |
| Pool starvation | Pool has no available resources | Borrower forgets to return or holds too long | Try-with-resources; acquisition timeout; leak detection |
| Stale lease | Old consumer keeps using after lease expiry | No expiry/generation check | Fencing token, generation token, and server-side checks |
| Async lifetime bug | Task runs on closed resource | Caller releases before task completes | Controlled ownership transfer or hold lease until completion |
| Shutdown race | Component stops while other tasks still use resource | Unclear shutdown order | Stop accepting work, drain, cancel with deadline, then release |

Double close does not always fail: some APIs define `close` as idempotent. However, do not rely on that if the contract does not guarantee it. Similarly, leak detection may report an operation holding a resource for a long time without it necessarily being a leak; evaluate actual processing time and workload.

## 10. Observing Ownership via Metrics and Logs

Ownership can be verified through metrics showing where resources are and how long they are held.

| Resource | Metrics to track | Signals to investigate |
|---|---|---|
| Connection pool | Active, idle, pending, acquisition latency, usage duration, timeouts | Active constantly hits max; pending grows; hold time grows |
| Thread pool | Active workers, queue depth, task duration, rejected tasks, shutdown duration | Queue grows steadily; tasks don't finish; rejections rise |
| File/socket | Open descriptors, socket count by state, connection age | Count rises over time or doesn't drop after load |
| Heap | Heap used after GC, allocation rate, object retention | Post-GC size steadily grows; cache or listener retains references |
| Off-heap | Direct buffer used/capacity, native memory, process RSS/container memory | Container memory grows while heap is stable |
| Buffer pool | Borrowed count, available count, lease duration, failed acquires | Borrowed buffers not returned or abnormal borrow duration |
| Lease/permit | In-flight count, acquire wait, timeouts, expired leases | Permits not released or borrowers continue after expiry |

Useful logs should include the resource or lease identifier, owner/component, acquire timestamp, release timestamp, and outcome. Avoid logging sensitive data such as request bodies, credentials, or secret connection strings. For high-frequency resources, use aggregated metrics and sampling rather than logging every operation.

When investigating a suspected leak, compare currently borrowed counts against acquired and released counts over the same period. If active count does not drop after load decreases, look for stack traces or owners of lingering leases. On the JVM, thread dumps, heap dumps, Java Flight Recorder, and Native Memory Tracking can provide additional evidence. Always correlate against container limits and dependency health.

## 11. Designing APIs to Make Ownership Clear

Good APIs make responsibilities clear right from naming, data types, and documentation.

Practical principles:

- Method names express ownership when needed, e.g., `openOwnedStream`, `withBorrowedConnection`, or `acquireLease`.
- If a method takes ownership, documentation must explicitly state it will close or release on every exit path.
- If a method only borrows, it must not close the caller's resource and must not retain references beyond the agreed scope.
- Use wrappers like `Lease`, `Handle`, or `ResourceScope` to bundle release operations and validity state.
- Avoid returning an already closed resource or a handle that the caller does not know needs closing.
- Avoid passing long-lived resources into short-lived objects or vice versa without management rules.
- When sharing, define thread-safety, closing rights, shutdown order, and how consumers register/deregister.
- Design cleanup to work under exceptions, cancellation, and partial initialization.

A simple lease wrapper can express borrowing rights:

~~~java
interface Lease<T> extends AutoCloseable {
    T value();

    @Override
    void close();
}
~~~

Consumers use the lease within a clear scope:

~~~java
try (Lease<Connection> lease = connectionPool.acquire()) {
    Connection connection = lease.value();
    loadCustomer(connection, customerId);
}
~~~

The example assumes `Lease.close()` returns the resource to the pool and does not close the pool. In real libraries, check the lease contract, especially behavior on repeated close, lease expiration, and broken connections.

## 12. Composite Example: Handling a Request Across Multiple Resource Types

Suppose an API receives an uploaded file, processes its contents, saves data to a database, and submits a background task for indexing.

Ownership can be assigned as follows:

1. The HTTP server owns the client connection socket and manages the request lifecycle.
2. The request handler borrows the request body stream for the duration of request processing.
3. If processed synchronously, the handler reads the stream and lets the request-owning component close it per the framework's contract.
4. The handler acquires a connection lease, runs the transaction, and returns the lease immediately after the transaction finishes.
5. A buffer is borrowed from the buffer pool to read data; the handler returns the buffer in `finally`.
6. If background processing is needed after the request finishes, the handler must pass copied data or transfer ownership of a resource with an independent lifetime to the task.
7. The indexing service owns the executor and shuts it down when the service stops.
8. Workers receiving tasks must release the resources they received even when processing fails or is cancelled.

The transfer point must be explicit. If a task only receives a `ByteBuffer` view while the handler already returned the underlying buffer to the pool, the task may read overwritten data. If a task receives a request stream while the request ends before the task finishes reading, the stream may already be closed. If a task is enqueued and then removed from the queue on shutdown, the cancellation mechanism must return the transferred resource.

A processing flow with clear ownership:

~~~mermaid
flowchart TD
    A[Request handler] --> B[Borrow request body]
    B --> C[Borrow buffer from pool]
    C --> D[Read and validate data]
    D --> E[Borrow connection lease]
    E --> F[Write transaction]
    F --> G[Return connection lease]
    G --> H[Return buffer]
    H --> I{Background processing needed?}
    I -- No --> J[End request]
    I -- Yes --> K[Create independent payload or transfer ownership]
    K --> L[Submit task]
    L --> M[Worker processes and releases worker resources]
    M --> J
~~~

If the database write succeeds but submitting the task fails, the application needs a consistency policy such as a transactional outbox or controlled retry. Resource ownership and business consistency are separate concerns, though they can interact in the same processing flow.

## 13. Ownership Review Checklist

- [ ] Every file, socket, connection, executor, buffer, and native memory region has a defined owner.
- [ ] APIs clearly state whether resources are borrowed or ownership is transferred.
- [ ] Borrowers know their scope, duration, and permitted operations.
- [ ] Every acquired resource has a release path on success, exception, and cancellation.
- [ ] Pooled resources are returned exactly once and not used after return.
- [ ] Shared resources are not closed while other consumers are still using them.
- [ ] Asynchronous tasks do not use resources after the owner has released them.
- [ ] Submission failure or task cancellation before execution is handled.
- [ ] Shutdown stops accepting new work, drains or cancels tasks with a deadline, and then closes underlying resources.
- [ ] Metrics show borrowed counts, borrow durations, wait times, and timeout counts.
- [ ] There is a way to inspect owners/stack traces of long-held resources.
- [ ] Container memory budgets account for heap, off-heap, native allocations, and thread stacks.

## Conclusion

Ownership determines who has the right to use a resource and who is responsible for ending its lifecycle. Exclusively owned resources require a clear owner; borrowed resources may only be used within the granted scope and duration; transfers must have a defined handoff point; sharing requires coordination; pooled resources must be returned via leases according to contract.

When designing APIs and processing flows, identify the owner at the moment of creation or acquisition, tie release to the right lifecycle, and verify failure paths, timeouts, cancellation, and shutdown. Clear ownership boundaries prevent leaks, use-after-close, premature pool returns, and hard-to-reproduce resource contention bugs.
