# Writing Ownership Contracts and Resource API Review Criteria

A resource management API can work properly in normal cases yet still cause leaks, mistaken resource closures, or concurrency bugs when used across multiple components. The root cause often lies in an unclear ownership contract: who creates the resource, who may use it, who must close it, when ownership transfers, and what happens when operations fail.

For runtime resources such as files, sockets, database connections, threads, executors, buffers, and native memory regions, ownership is part of API design. Callers need to know whether a resource belongs to them or is merely borrowed for a period of time. Implementations need to know when reclamation can occur. Reviewers need to verify those rules are consistently expressed in data types, method names, documentation, error flows, and tests.

## 1. What is Ownership?

Ownership is the responsibility for managing a resource's lifecycle. The owner has authority to decide when the resource is closed or released and bears responsibility for ensuring that happens properly. Usage rights and ownership are related but not identical.

For example, a service may own a `DataSource` and connection pool. Each request borrows a `Connection` from the pool to execute queries. The request is allowed to use the connection during the borrow period and must return it to the pool when done. The request does not own the pool and must not close the pool after each query.

Similarly, an application may own an `ExecutorService`, while a task only uses threads managed by the executor. The task must not unilaterally stop the executor upon completion. The application or lifecycle-managing component is responsible for shutting down the executor.

### 1.1. Distinguishing owner and borrower

| Role | Rights and responsibilities | Example |
| --- | --- | --- |
| Owner | Creates or takes over resource, defines lifecycle, closes/releases upon termination | Service owning an HTTP client or connection pool |
| Borrower | Uses resource within granted scope and duration, returns if required by contract | Request borrowing a connection from a pool |
| Factory/provider | Issues resources or leases per defined policy | `DataSource`, buffer allocator, resource manager |
| Container/scope | Holds multiple resources and closes them in order when scope ends | Application context, request scope, resource scope |
| Observer/view | Only reads or observes state, does not alter lifecycle | Metrics view, read-only buffer view |

A single component can hold multiple roles at different levels. A service can be a borrower of a `DataSource` provided by the application container, while being the owner of a `PreparedStatement` inside a method. Therefore, contracts must specify ownership for each specific resource, not merely state generally that a class “manages resources”.

### 1.2. Ownership must have a scope

Ownership is always tied to a time scope or execution scope:

- **Method scope:** the resource exists only within a single method call.
- **Request scope:** the resource is held throughout a request or transaction.
- **Task scope:** the resource is bound to an asynchronous task.
- **Component scope:** the resource lives alongside a service or component lifecycle.
- **Application scope:** the resource is shared application-wide and closed when the application stops.

The longer the scope, the more explicit rules must be regarding concurrency, shutdown, timeouts, and recoverability. A connection used within a method is usually easier to manage than a connection stored in a field and shared across multiple requests.

## 2. Common Types of Ownership Contracts

An API should choose one clear model and apply it consistently. There are four common types.

### 2.1. APIs that create new resources and transfer ownership to the caller

When a factory creates a resource and returns it, the caller receives responsibility for closing that resource. Names and documentation must clearly state that the result is an independent resource owned by the caller.

```java
public InputStream openDocument(Path path) throws IOException {
    return Files.newInputStream(path);
}

try (InputStream input = documentService.openDocument(path)) {
    // Caller owns input and must close it.
}
```

The contract must answer:

- Is the returned resource a new resource or an independent handle?
- Must the caller close it, and using which operation?
- If initialization fails mid-way, does the implementation release partially created parts?
- Does the resource depend on another owner, such as the application context?
- How long may the caller hold the resource after the creating method finishes?

An API returning a new `InputStream` usually transfers stream-closing authority to the caller. If the stream depends on an internal client or context inside the service, documentation must explicitly state how long the stream remains valid and who closes the underlying client.

### 2.2. APIs that lend resources

For resources owned elsewhere, an API can grant temporary usage rights. Borrowers must not close the owner or hold the resource beyond the contracted duration.

For example, `DataSource.getConnection()` usually grants a connection to the caller. The caller must call `close()` upon finishing. If the connection comes from a pool, that operation returns the connection to the pool; it does not close the `DataSource` or the pool.

```java
try (Connection connection = dataSource.getConnection()) {
    // Use connection only within this scope.
    runQuery(connection);
}
```

The contract must clearly distinguish “closing a borrowed handle” from “closing the underlying resource”. If two operations share the same name with different semantics, documentation must describe them precisely. Type names such as `Connection`, `Lease`, or `BorrowedBuffer` help users recognize intent, though names do not replace the contract.

### 2.3. APIs using resources within callbacks

An API can retain ownership and only let the caller use the resource inside a callback. When the callback ends, the API reclaims or returns the resource itself.

```java
public <T> T withConnection(SqlWork<T> work) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        return work.execute(connection);
    }
}
```

This pattern consolidates borrow and return operations in one place. However, the contract must forbid or control callbacks storing the connection in fields, returning it outside, or passing it to asynchronous tasks running after the callback. If a callback launches background work and returns immediately, the resource may be closed while the task is still using it.

Callback APIs fit short, synchronous usage scopes. If asynchrony is needed, the API should provide an abstraction with an independent lifecycle, such as a lease closeable after task completion or an async method managing the entire usage duration.

### 2.4. APIs taking ownership from the caller

An API can receive a resource and assume responsibility for closing it. This is a transfer of ownership into the component.

```java
public final class DocumentWorker implements AutoCloseable {
    private final InputStream input;

    public DocumentWorker(InputStream ownedInput) {
        this.input = Objects.requireNonNull(ownedInput);
    }

    @Override
    public void close() throws IOException {
        input.close();
    }
}
```

When using this style, the caller must not continue closing or using the resource after handoff. Parameter names such as `ownedInput` and documentation help convey intent. The API must also specify the transfer point: immediately when the constructor is invoked, when the constructor succeeds, or after an `adopt()` method completes.

If the constructor can fail after receiving the resource, specify who closes the resource in that case. An easy-to-verify principle is that ownership transfers only when acceptance succeeds; if it fails before that point, the caller remains responsible. If an API chooses a different rule, document and test it explicitly.

## 3. State and Ownership Transfer Models

A good contract describes resources across valid states and transitions between them. Do not describe only the happy path.

A common lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Created: allocate
    Created --> Owned: acquire ownership
    Owned --> Borrowed: lend / lease
    Borrowed --> Owned: return
    Owned --> Closed: close / release
    Borrowed --> Invalid: owner shutdown or lease expired
    Invalid --> Closed: cleanup
    Closed --> [*]
```

The diagram above is a general model. Some resources lack a `Borrowed` state, while pools may have additional states such as `Idle`, `Validating`, `InUse`, `Evicted`, or `Broken`.

### 3.1. Defining the transfer point

For every API creating, receiving, or returning a resource, determine:

1. Before the call, who owns the resource?
2. After the call succeeds, who owns the resource?
3. If the call throws an exception or returns an error, who retains ownership?
4. Can there be multiple simultaneous owners?
5. Does the previous owner retain usage rights after transfer?
6. Who is responsible for cleanup if the new component cannot finish initialization?

For instance, a `register(InputStream)` method might merely register a reference for reading during processing, or it might take ownership and close the stream when the component stops. Those two semantics differ drastically. Ambiguous method names make callers close streams too early or forget to close them.

### 3.2. Avoiding multiple uncoordinated owners

Two components that both believe they are the owner can close a resource while the other is still using it. Conversely, if each side assumes the other will close it, the resource leaks.

If usage rights must be shared, designate a single owner responsible for the lifecycle and issue leases or handles to borrowers. For shared resources with reference counting, the contract must describe who increments/decrements references, release conditions when count hits 0, and how repeated closes or callback failures are handled.

Do not use reference counting merely to avoid identifying an owner. Incorrect counts can cause premature release or hold resources indefinitely. If the API does not genuinely require shared ownership, a single clear owner with time-bounded borrowers is usually easier to control.

## 4. `close()` and Release Contracts

For resources with explicit closing operations, the API must describe the semantics of `close()` or `release()` concretely.

### 4.1. Is closing idempotent?

An idempotent operation can be called multiple times with the same final outcome as a single call. If `close()` supports safe repeated calls, state so explicitly. If not, the component must guarantee only one place invokes close.

```java
public final class ManagedFile implements AutoCloseable {
    private final AtomicBoolean closed = new AtomicBoolean();
    private final FileChannel channel;

    public ManagedFile(FileChannel channel) {
        this.channel = Objects.requireNonNull(channel);
    }

    @Override
    public void close() throws IOException {
        if (closed.compareAndSet(false, true)) {
            channel.close();
        }
    }
}
```

This example illustrates protecting the close operation from competing calls. In real APIs, also consider the case where `channel.close()` throws an exception: the `closed` flag is already set, so subsequent calls do not retry. This decision must match the underlying resource's contract. If cleanup retry is required, states may need to distinguish `CLOSING`, `CLOSED`, and `CLOSE_FAILED`.

### 4.2. Synchronizing close with usage

Idempotent does not mean thread-safe. One thread may be reading while another thread calls `close()`. The API must define the behavior:

- `close()` waits for running operations to finish.
- `close()` cancels or fails running operations.
- `close()` marks no new operations accepted while allowing current operations to complete.
- Closing concurrently with usage is unsupported and callers must synchronize.

Do not leave this behavior to chance depending on the underlying socket or library implementation. If the API permits concurrent use, describe thread-safety and provide appropriate coordination mechanisms.

### 4.3. Failures during closing

Closing resources can fail. With files or sockets, a close error may indicate the final state is uncertain. With multiple resources, failure to close one resource should not prevent remaining resources from being closed.

Java `try-with-resources` automatically closes resources in reverse order of declaration. If the block body already threw an exception and `close()` also throws an exception, the closing error is recorded as a suppressed exception to preserve the primary error.

An API managing multiple resources should define:

- Does it continue closing remaining resources when one close fails?
- Which exception is thrown first and which exceptions are kept as suppressed?
- Are logs or metrics emitted for cleanup failures?
- Is there a retry or background cleanup mechanism?
- After a close error, is the resource considered unusable?

Do not silently swallow closing exceptions if doing so hides leaks or operational failures. At the same time, do not let cleanup errors mask the original exception and hide the primary failure cause from callers.

## 5. Ownership With Pools and Leases

The pool holds ownership of physical resources. Borrowers receive a lease or handle representing temporary usage rights. Closing the lease returns the resource to the pool; closing the pool terminates the lifecycle of physical resources.

```mermaid
flowchart TD
    A[Pool owns physical connection] --> B[Borrower requests lease]
    B --> C[Pool validates and grants lease]
    C --> D[Borrower uses connection]
    D --> E[Lease close / return]
    E --> F{Connection healthy?}
    F -->|Yes| G[Reset and return to idle pool]
    F -->|No| H[Evict and close physical connection]
    G --> B
    H --> I[Pool may create replacement]
```

### 5.1. Lease contracts

A lease should specify:

- Who issues the lease and who owns the physical resource.
- When the lease becomes valid and when it expires.
- Whether the caller may carry the lease across multiple threads or tasks.
- Does lease `close()` return the resource, destroy the resource, or only end usage rights?
- Is closing a lease multiple times safe?
- If the pool shuts down while a lease is held, what behavior will the borrower observe?
- If a connection fails or expires, who marks and evicts it?

Example of a simple abstraction:

```java
public interface ConnectionLease extends AutoCloseable {
    Connection connection();

    @Override
    void close(); // Returns connection to pool or evicts if no longer valid.
}
```

The `ConnectionLease` type separates a handle with its own lifecycle from the physical `Connection`. In implementation, `connection()` must reject access after the lease closes; `close()` must not return the same connection to the pool multiple times. If the API cannot guarantee thread-safety, clearly document that borrowers must not use a lease concurrently.

### 5.2. Resetting state before reuse

A connection may retain transactions, isolation levels, schemas, session variables, warnings, or auto-commit states from prior use. A buffer may contain sensitive data. A worker thread may hold `ThreadLocal` values from an old request.

Before a resource is issued to the next borrower, the pool or owner must:

1. End any open transactions per defined policy.
2. Restore configurations and session state to defaults.
3. Scrub sensitive data if the resource may contain prior user data.
4. Validate that the connection remains healthy per appropriate policy.
5. Evict the resource if reset or validation fails.

Not all state can be reset safely. If you cannot verify that a resource has returned to a clean state, evict it instead of returning it to the pool.

### 5.3. Do not hold leases longer than necessary

Holding leases too long reduces available resources and increases wait times for other borrowers. Avoid unrelated work while holding a connection, such as calling external APIs or waiting on user input.

If a request needs both a DB and an HTTP service, restrict DB connection hold duration to the query/transaction portion. Avoid opening a transaction and then waiting on a long network operation unless consistency requirements strictly mandate it.

Metrics should capture borrow duration, hold duration, wait time, open lease count, and overdue leases. A pool with plenty of connections can still bottleneck the system if borrowers hold connections too long.

## 6. Ownership in Asynchronous APIs

Asynchrony complicates lifecycles because a method can return before work finishes. If a resource is only valid during the initial call scope, a background task may access a closed resource.

Unsafe example:

```java
try (InputStream input = openInput()) {
    executor.submit(() -> process(input));
}
```

The `try` block ends right after submitting the task, so the stream may be closed before the task finishes reading.

A safer approach is to transfer ownership to the task and let the task close the resource:

```java
InputStream input = openInput();
executor.submit(() -> {
    try (input) {
        process(input);
    } catch (IOException e) {
        reportFailure(e);
    }
});
```

This example transfers stream-closing responsibility to the task after successful submission. Real APIs must also handle `submit()` rejection or exceptions; if the task is not accepted, the submitting component must close the stream because the task will not run to do so.

A good API can encapsulate this rule:

```java
public Future<Result> processAsync(OwnedInput input) {
    try {
        return executor.submit(() -> {
            try (input) {
                return processor.process(input.stream());
            }
        });
    } catch (RejectedExecutionException e) {
        input.close();
        throw e;
    }
}
```

This remains a skeleton example; the `OwnedInput` type needs an explicit ownership transfer contract and closing on submission failure must preserve cleanup error details. If the task is cancelled, the API must define whether cancel closes the resource immediately or the task closes it upon stopping. Cancelling a `Future` does not automatically guarantee all I/O or native operations stop immediately.

### 6.1. Ownership of async results

If an asynchronous task returns a resource, when does the caller receive ownership? Usually when the `CompletionStage` completes successfully and provides the result. If the caller cancels the stage or stops consuming the result, a policy is needed so the resource is not abandoned.

APIs can avoid returning resources directly by returning materialized data or accepting a processing callback inside a managed scope. If a resource must be returned, documentation must explicitly specify that the caller closes it and handle the case where the result completes after the caller is no longer interested.

### 6.2. Cancellation and deadlines

Async contracts must answer:

- Does cancellation propagate to I/O operations or child tasks?
- On cancel, who closes resources currently in use by the task?
- Does it wait for the task to stop before closing, or close to fail the task immediately?
- Does deadline expiration release leases, buffers, and connections?
- If cleanup takes time, is completion signaled before or after cleanup?

Rules must be consistent. If completion signals success before resources are returned, callers may observe unreleased state. If completion occurs only after cleanup, completion latency includes close duration. Choose based on API semantics and document clearly.

## 7. Ownership With Threads, Executors, and Contexts

Threads and executors are also resources with lifecycles. The component creating an executor usually owns it and must shut it down when the component stops. Code receiving an executor via dependency injection or from a caller usually only borrows it, unless the contract clearly states ownership is transferred.

A class should never call `shutdown()` on an executor it merely received to execute work. Doing so can break other components sharing the executor.

```java
public final class ReportService {
    private final Executor executor;

    public ReportService(Executor executor) {
        this.executor = Objects.requireNonNull(executor);
    }

    public void createReport(Runnable task) {
        executor.execute(task);
    }
}
```

In this example, the service only needs `Executor` and does not own shutdown operations. If the service creates an `ExecutorService` itself, it must implement `AutoCloseable` or have lifecycle hooks to close its owned executor.

### 7.1. ThreadLocal and per-request contexts

Worker threads are usually reused. Data bound to a thread can outlive a request if not cleared. `ThreadLocal.remove()` should be called in `finally` when the context is no longer needed.

```java
try {
    requestContext.set(context);
    handleRequest();
} finally {
    requestContext.remove();
}
```

If context is passed to an async task, do not rely on the task running on the same thread. Pass context explicitly or use a context propagation mechanism with clear contracts for capture, restore, and cleanup timing.

## 8. Ownership With Buffers and Off-Heap Memory

Buffers can follow one of several models: caller-created objects, pool-issued buffers, slices/views sharing memory, or native memory managed via reference counting.

APIs must distinguish:

- Independent buffers that may be kept after the method returns.
- Views or slices sharing memory with the original buffer.
- Borrowed buffers valid only within a callback or lease.
- Buffers issued by a pool that must be returned to the exact pool.
- Native allocations requiring release/close per a dedicated contract.

A `ByteBuffer.slice()` or `duplicate()` creates a view with its own position and limit while still sharing memory contents with the original buffer. If the owner frees native memory while a view is still in use, the view can become invalid. Documentation must describe this relationship; returning a new Java object does not mean the memory is owned independently.

With reference-counted buffers, check all paths incrementing and decrementing references. Every retain must have a matching release. Never release twice and never access after the reference count reaches 0. When passing buffers across multiple pipeline stages or callbacks, clearly specify which stage is responsible for release across success, failure, and cancellation.

Never use finalizers or `Cleaner` as the primary mechanism to guarantee buffer return timing. Those mechanisms can serve as a last line of defense in some libraries, but do not replace explicit release contracts.

## 9. Designing APIs to Make Ownership Recognizable

A good API makes lifecycle rules understandable from names, return types, and usage structure. Documentation remains necessary, yet callers should not have to guess whether a handle should be closed.

### 9.1. Prefer lifecycle-expressive types

In Java, `AutoCloseable` and `Closeable` make resources fit naturally with `try-with-resources`. If a handle represents a lease, use a dedicated type instead of returning the physical resource directly. If an API is read-only, consider returning a read-only interface or immutable view rather than an object with mutation and close capabilities.

Names that often clarify semantics:

| Method name | Semantics to convey |
| --- | --- |
| `open...()` | Creates/opens a new handle; caller usually must close |
| `acquire...()` | Obtains resource from manager or pool; must know how to release |
| `borrow...()` | Temporarily borrows; physical ownership stays with issuer |
| `lease...()` | Grants time- or scope-bounded usage rights |
| `release...()` | Returns acquired/borrowed resource |
| `close()` | Ends lifecycle of handle or owner; must describe exact scope |
| `adopt...()` | Assumes ownership from caller |
| `with...()` | Uses resource inside a callback whose lifecycle is managed by the API |

These are design conventions, not mandatory Java standards. If an existing codebase uses different conventions, remain consistent and document semantics clearly.

### 9.2. Avoid returning resources with hidden ownership

APIs like `getInputStream()`, `currentBuffer()`, or `connection()` can return a handle without telling the caller whether to keep or close it. Specify whether it is a borrowed view, a new resource, or a component-owned handle.

If an API returns a view dependent on an owner, documentation must state when the view becomes invalid. If callers need longer usage, provide a method creating an independent copy or a method acquiring a time-bounded lease.

### 9.3. Do not overload a single `close()` with unexpected meanings

`close()` on a handle might close a physical resource, return to a pool, or release access rights. All three behaviors are valid in different abstractions, yet must be documented. Do not force callers to inspect internal implementations to understand what a `close()` call does.

An API should separate `closePool()` from `releaseLease()` if the two operations have different scopes and appear on the same abstraction. If implementing `AutoCloseable`, explicitly document which handle `close()` terminates.

### 9.4. Reduce paths where callers must remember cleanup

`try-with-resources`, `withResource` callbacks, scope objects, and structured concurrency can make cleanup more natural. However, abstractions must preserve semantics and not obscure when resources close.

A `ResourceScope` can register multiple resources and close them when the scope ends. The contract must state closing order, behavior on registration failure, handling of resources whose ownership is transferred out, and exception aggregation.

## 10. Ownership Contract Template for APIs

For every API that creates, issues, accepts, or releases resources, document the contract using this structure:

| Item | Content to document |
| --- | --- |
| Resource | Resource type and returned handle |
| Initial owner | Component owning prior to the call |
| Result owner | Component owning after the call succeeds |
| Borrow scope | Duration or scope the handle is permitted for use |
| Release operation | Method to return/close/release |
| Transfer point | Moment when ownership transfers |
| Failure behavior | Who cleans up if initialization, submission, or callback fails |
| Concurrency | Whether concurrent usage/closing is allowed |
| Shutdown | Behavior when the owner or pool stops |
| Observability | Relevant metrics, logs, or diagnostic data |

Example contract for an API acquiring a buffer from a pool:

```text
API: BufferLease acquire(int minimumCapacity)

Initial owner: BufferPool
Result owner: BufferPool continues to own the physical buffer
Borrower: Caller holding BufferLease
Borrow scope: From successful acquire until lease.close()
Release: Call close() exactly once; implementation guards repeated calls
Transfer: Usage rights granted upon successful acquire return
Failure: If acquire fails, pool leaves no buffer held by borrower
Concurrency: Lease must not be used concurrently from multiple threads
Shutdown: Pool stops issuing new leases; open leases handled per shutdown policy
Observability: Track active leases, hold time, wait time, and acquire timeout counts
```

This template forces designers to answer easily overlooked questions before an API sees broad adoption.

## 11. Resource API Review Criteria

Reviews should verify contracts across data types, control flow, errors, and operations. An API is not considered safe simply because it has `close()` or implements `AutoCloseable`.

### 11.1. Ownership and transfer

- [ ] Can a single owner of the physical resource be uniquely identified?
- [ ] Does the caller know whether the returned result is an owned resource, borrowed handle, or view?
- [ ] Is the ownership transfer point clear and consistent across success/failure?
- [ ] Is there any path where both caller and callee assume the other will close?
- [ ] Is there any path where two owners both close or use after transfer?
- [ ] Can the resource be held longer than the published scope?

### 11.2. Cleanup and errors

- [ ] Are resources closed in `finally`, `try-with-resources`, or an equivalent scope?
- [ ] Does cleanup run on partial initialization, exceptions, timeouts, cancellation, and rejection?
- [ ] When closing multiple resources, does failing to close one block closing the rest?
- [ ] Do cleanup exceptions lose the original exception?
- [ ] Is repeated closing safe, or is only one owner permitted to call it?
- [ ] Is state after a close failure defined?

### 11.3. Concurrency and asynchrony

- [ ] Does the API document thread-safety and handle-sharing rules?
- [ ] Can close be called while in use, and what is the outcome?
- [ ] Can callbacks or tasks retain the resource beyond callback scope?
- [ ] If task submission fails, who closes prepared resources?
- [ ] Do cancellation and deadlines release leases, connections, and buffers?
- [ ] Is completion signaled before or after cleanup?

### 11.4. Pools and reuse

- [ ] Does the borrower's `close()` return the lease or close the physical resource?
- [ ] Is state reset complete and safe?
- [ ] Are faulty resources evicted from the pool?
- [ ] Are pool size, queues, wait times, and hold times bounded?
- [ ] How does pool shutdown handle borrowers currently holding leases?
- [ ] Are metrics present for active, idle, pending, wait time, hold time, and timeouts?

### 11.5. Usability and observability

- [ ] Do API names and return types hint at ownership?
- [ ] Can `try-with-resources` be used where appropriate?
- [ ] Does documentation include correct cleanup examples and warnings about borrowed views?
- [ ] Do logs/metrics contain enough information to locate resource leaks or close failures?
- [ ] Is there a way to check open resources when a component shuts down?
- [ ] Is the contract tested on failure branches and race conditions?

## 12. Common Design Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Returning a new resource without stating caller must close | Files/sockets/connections leak | State ownership clearly, use `AutoCloseable` and try-with-resources examples |
| Returning a borrowed view and caller closes owner | Other components lose an in-use resource | Return explicit view/lease types, restrict closing authority |
| Both caller and callee close | Double close or operations on closed handle | Designate one owner, define transfer point |
| No one takes cleanup responsibility when submission fails | Resource leaks before task runs | Caller cleans up if task is not accepted |
| Callback keeps resource for async task | Task accesses closed resource | Transfer ownership or provide async API managing lifetime |
| Pool returns unreset resource | Data or state leaks across requests | Reset, validate, or evict before reuse |
| Close uncoordinated with running operations | Race conditions, I/O errors, or use-after-free | Publish semantics and synchronize lifecycle |
| Swallowing exceptions in close | Cleanup failures go undetected | Preserve exceptions, suppressed exceptions, and metrics |
| Using Cleaner as primary cleanup | Resources freed late, non-deterministically | Close explicitly by owner and scope |
| Service shuts down shared executor | Disrupts other components | Distinguish injected executors from self-owned executors |

## 13. Testing Ownership Contracts

Tests should verify observable lifecycle behavior, not merely check that a `close()` method is called on the happy path.

### 13.1. Testing normal paths

- Create or acquire the resource successfully.
- Caller uses the resource within valid scope.
- Exit the scope and verify the resource is returned/closed exactly once.
- Verify the original owner remains functional if the borrower only returned a lease.

### 13.2. Testing failure paths

- Constructor or factory fails after partial allocation.
- Callback throws an exception.
- Task is rejected by the executor.
- I/O timeout or cancellation occurs during usage.
- One of several close operations throws an exception.
- Pool validation or reset fails.

In each case, identify the owner at the moment of failure and verify cleanup is executed by the responsible party. If the physical resource is pool-managed, verify it is properly returned or evicted rather than only checking that the lease closed.

### 13.3. Testing contention

For APIs supporting multiple threads, test concurrent close, two competing borrowers, shutdown while leases are open, and cancellation during I/O. Use synchronization barriers or latches to create repeatable race conditions; avoid relying on `sleep()` to guess timing.

Important properties to verify:

- One physical resource is never issued to two exclusive borrowers simultaneously.
- Repeatedly closing a lease does not return the resource to the pool multiple times if the contract permits repeated close.
- Resources are not used after leases expire.
- Shutdown does not leak managed resources.
- One failing borrower does not corrupt another borrower's lease.

### 13.4. Testing leaks over time

Run many acquire/use/release cycles and monitor open resource counts. After load stops and cleanup finishes, counts should return to baseline per pool policy. For pools retaining idle resources, do not demand physical count hit 0; distinguish active leases from idle resources still owned by the pool.

File descriptors, sockets, thread counts, direct memory, pool active/idle counts, and unclosed leases can be observed. A valid test must establish appropriate thresholds and cleanup wait durations, avoiding false leak conclusions merely because GC or eviction has not run yet.

## 14. Example Review of an API With Unclear Ownership

Suppose an API looks like this:

```java
public InputStream getReport(String reportId) {
    return reportStore.open(reportId);
}
```

The name `getReport()` does not tell whether a new stream is created that the caller must close, or the stream belongs to `reportStore` and is merely borrowed. If the caller does not know, both mistakes can occur: forgetting to close the stream or closing a stream another component is using.

If the caller owns the stream, rename and document the contract clearly:

```java
/**
 * Opens a new report stream. The caller owns the returned stream
 * and must close it after use.
 */
public InputStream openReport(String reportId) throws IOException {
    return reportStore.open(reportId);
}
```

If the stream is only borrowed inside a callback, the API can manage the lifecycle:

```java
public <T> T withReport(String reportId, IOFunction<InputStream, T> action)
        throws IOException {
    try (InputStream input = reportStore.open(reportId)) {
        return action.apply(input);
    }
}
```

In the callback case, documentation must state the stream is valid only while the callback runs and must not be retained for later use. If callers need asynchronous processing, provide a separate async API that manages the stream until the task completes.

Reviews should also check whether `reportStore.open()` can return null, who cleans up if initialization fails, whether callback exceptions are preserved when close fails, and whether `reportStore` remains alive for the entire duration the stream is used.

## 15. Integrating Ownership With the Application Lifecycle

Application-scoped resources must be created and closed according to the application lifecycle. For example, HTTP clients, connection pools, schedulers, executors, and buffer allocators are usually initialized when the component starts and closed when the component stops.

Shutdown order matters. A common sequence is:

1. Stop accepting new requests or tasks.
2. Stop issuing new leases from pools.
3. Wait for running requests and tasks to finish within permitted deadlines.
4. Cancel or time out remaining work per policy.
5. Return or close resources owned by components.
6. Close clients, pools, and executors according to dependency relationships.
7. Record cleanup failures and verify open resource counts.

If the HTTP client or DB pool is closed before running requests finish, requests can fail mid-flight. If waiting forever, shutdown may never complete. Therefore, set drain deadlines and a policy for handling remaining tasks.

With dependency injection, distinguish container-created beans from externally injected beans. A component should only close resources it owns per the container contract. Never call `close()` on a shared dependency if the component is solely a borrower.

## 16. Practical Principles

- Designate one owner responsible for the lifecycle of every physical resource.
- Distinguish owned resources, borrowed handles, leases, and views in APIs.
- Document transfer points and who cleans up when calls fail.
- Use `AutoCloseable`/`Closeable` and `try-with-resources` for resources with deterministic lifecycles.
- Explicitly describe `close()` semantics: physical close, return to pool, or lease termination.
- Specify whether close is idempotent, thread-safe, and coordinated with running operations.
- With async tasks, ensure resources live long enough and have an owner during submission, cancellation, or timeout.
- With pools, reset state before reissuing and evict resources that cannot be verified safe.
- Do not let borrowers shut down executors, clients, or pools they do not own.
- Test ownership on the happy path, exceptions, rejection, cancellation, shutdown, and contention.
- Track active leases, hold times, resource counts, and cleanup failures to detect leaks.

A good ownership contract lets API users know their exact usage rights and cleanup responsibilities. When owners, borrowers, transfer points, scopes, and failure behavior are clearly published, resources are far less likely to be closed mistakenly or forgotten, and reviewers can evaluate lifecycles directly from API structure rather than guessing from implementation.
