# Avoiding Double Close and Mistakenly Closing Shared Resources

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control lifecycles across allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to resolve bottlenecks or leaks. This lesson focuses on **ownership**—resource ownership—to determine which component is responsible for releasing, when calling `close()` is permitted, and how to avoid closing twice or mistakenly closing resources shared across multiple components.

Closing resources is part of lifecycle management, yet calling `close()` in the wrong place can cause severe bugs such as releasing a semaphore twice, returning a connection to a pool while still in use, breaking a shared client, or causing other requests to fail. Conversely, no one taking responsibility for closing a resource can leak file descriptors, sockets, threads, buffers, and connections. Clearly define who creates, who owns, who merely borrows, and who has authority to end the lifecycle.

## 1. What is Ownership?

**Ownership** is the responsibility for managing the entire lifecycle of a resource, including deciding allocation timing, usage scope, release timing, and handling when closing fails. In software design, ownership should be expressed explicitly in APIs and object structures rather than relying on caller guesswork.

A useful rule is: **every resource has a single owner responsible for ending its lifecycle; other components only use the resource under defined borrowing or sharing contracts**.

Examples:

- A service creates a connection pool and owns the pool for the application's lifetime. Request handlers only borrow connections from the pool.
- A request opens a file for reading and owns that stream. Upon finishing processing, the request closes the stream.
- An HTTP client is created once at the application level and shared among multiple requests. Requests use the client but must not unilaterally close it.
- A buffer pool belongs to a memory-managing component. Consumers borrow buffers and must return them according to contract.

Ownership does not necessarily mean the object that created the resource is always the final owner. A factory may create a resource and transfer ownership to the caller. A component may receive ownership from another component during initialization or when registering a resource. What matters is that the handoff point and post-handoff responsibility are clear.

## 2. Distinguishing Owned, Borrowed, and Shared Resources

These three classifications keep API design and code reviews consistent:

| Type | Meaning | Closing authority |
|---|---|---|
| **Owned resource** | Component responsible for the lifecycle and having received ownership | The owner has the right and responsibility to close when the lifecycle ends |
| **Borrowed resource** | Component only borrows for use within a defined scope | Does not close the underlying resource directly; only ends the borrow per contract |
| **Shared resource** | Multiple components simultaneously use a resource with a shared lifecycle | A lifecycle owner or reference-management mechanism decides when to close |

Example with a connection pool:

- `ApplicationRuntime` owns the pool.
- A request calls `dataSource.getConnection()` and receives a borrowed connection.
- The request closes the logical connection after completing its transaction; with a pool, this operation usually returns the connection to the pool for reuse.
- Only `ApplicationRuntime` or the lifecycle manager granted ownership closes the pool when the application stops.

If a request handler also closes the pool after closing the connection, other requests lose the ability to acquire connections. If a request fails to return the connection to the pool, the pool gradually exhausts even while the database remains healthy. Both bugs stem from confusing ownership and lifecycle scopes.

## 3. Why Is Double Close Dangerous?

**Double close** occurs when the same resource or the same release action is executed multiple times outside that resource's contract. Consequences depend on the resource type and implementation:

- Some streams or channels have idempotent `close()`: calling again after closing causes no additional effect.
- Some wrappers free buffers or decrement reference counts; calling twice can push the counter below 0 or free memory still in use elsewhere.
- Returning a connection to a pool twice can corrupt pool state, issue the same connection to two borrowers, or throw errors depending on the library.
- Releasing a semaphore permit twice can raise permits above configuration, breaking concurrency limits; unlocking a lock not owned by the thread can throw errors or violate synchronization.
- Closing a shared executor or client early can cause running tasks or other requests to fail.
- Closing a socket while another thread is using it can cause I/O failures or unintended connection termination.

Do not assume every `close()` is safe when called multiple times. `java.io.Closeable` specifies that closing an already closed object has no effect; `AutoCloseable` is broader and offers no universal idempotence guarantee for all implementations. Read the contract of the specific resource type and design so only one owner performs the release action.

Double close can also be a symptom of an architectural issue: multiple layers both think they own a resource, or ownership was not transferred clearly. Adding a boolean to block duplicate close can mask the immediate error without resolving who actually has closing authority.

## 4. Mistakenly Closing Shared Resources

Shared resources typically outlive a single request or task. Examples include HTTP clients, connection pools, executors, schedulers, caches, metrics registries, buffer pools, and connections to message brokers.

A common mistake is placing an application-level resource inside the `try-with-resources` scope of an individual request:

```java
// Wrong regarding ownership if httpClient is the application's shared client.
public Response handle(Request request) throws IOException {
    try (SharedHttpClient client = httpClient) {
        return client.send(request);
    }
}
```

Once the first request finishes, the shared client is closed. Subsequent requests cannot send. The client's lifecycle does not belong to the request; it belongs to the application-level component that created or received ownership of the client.

Proper design separates client lifecycle from individual request/response lifecycles:

```java
import java.io.IOException;

public final class ApiService {
    private final SharedHttpClient httpClient; // service owns the client

    public ApiService(SharedHttpClient httpClient) {
        this.httpClient = httpClient;
    }

    public Response handle(Request request) throws IOException {
        // Only use the client; do not close the client here.
        return httpClient.send(request);
    }

    public void shutdown() throws Exception {
        // Call only at the end of the service lifecycle if the service owns the client.
        httpClient.close();
    }
}
```

The example above assumes `ApiService` received ownership of `SharedHttpClient`. If the client is only injected as a borrowed/shared reference managed by an external container, `ApiService` must not close it. Constructor contracts must state clearly which case applies.

A response body or stream tied to an individual request has its own lifecycle. Closing a response body is usually required to release a socket or return a resource to the pool; that operation does not mean closing the shared HTTP client. Distinguish application-level resources from request-level resources right in the API.

## 5. Rules for Clear Ownership Design

### One owner responsible for closing

Every resource needs a designated owner. The owner can be the application runtime, a service, a request scope, a transaction scope, or a resource manager. Other components receive references solely for usage.

If multiple objects need lifecycle control rights, use a lifecycle manager to coordinate rather than letting individual objects close on their own. This is especially important for pools, executors, network clients, and native resources.

### Short-lived resources belong in short scopes

Files, streams, result sets, transactions, and borrowed connections usually have clear usage scopes. Place them in `try-with-resources` or `finally` to guarantee release on success, exception, or cancellation.

### Shared resources belong in longer scopes

Pools, clients, schedulers, and executors usually belong to application/service scope. Create them during startup or in the dependency injection container, then close them at shutdown in dependency order. Never put them in request scope merely because requests use them.

### APIs must explicitly state ownership

API names and documentation should clarify whether a function returns an owned resource or a borrowed resource. For example:

- `openFile()` usually returns a stream owned by the caller, which the caller must close.
- `borrowConnection()` returns a borrowed connection, and the caller must return it per the pool contract.
- `sharedClient()` returns a shared reference; the caller must not close it.
- `takeOwnership(resource)` transfers closing responsibility to the receiver when the operation succeeds.

Do not rely on method names alone if semantics are uncommon; document clearly in Javadoc or interface docs.

### Do not implicitly transfer ownership across multiple layers

If a method receives a resource and retains it after returning, clearly specify whether the method takes ownership. If merely using temporarily, do not close the original resource and do not retain references beyond the agreed duration.

## 6. `try-with-resources` and Close Cascade

Java provides `try-with-resources` for objects implementing `AutoCloseable`. Resources are closed automatically when exiting the block, even on exception. If multiple resources are declared in the same block, they are closed in reverse order of initialization.

```java
import java.io.BufferedInputStream;
import java.io.InputStream;
import java.nio.file.Files;

try (InputStream input = Files.newInputStream(path);
     BufferedInputStream buffered = new BufferedInputStream(input)) {
    return buffered.readAllBytes();
}
```

In this example, `buffered` is closed first and then `input`. `BufferedInputStream.close()` also closes the underlying stream. Declaring both variables can result in calling close on `input` a second time. For standard streams obeying the `Closeable` contract, this repetition is safe; however, never apply a multi-owner pattern to resources with different semantics such as reference-counted buffers or native handles.

Usually only the outermost wrapper needs to be managed if the wrapper owns the delegate and close cascade is defined. For example:

```java
try (BufferedInputStream input = new BufferedInputStream(
        Files.newInputStream(path))) {
    return input.readAllBytes();
}
```

Here the outermost wrapper is responsible for closing the underlying stream chain. There is no need to declare the inner stream separately as an independent resource if the wrapper already assumed ownership of it.

When multiple resources are declared, an exception thrown in the block body is preserved as the primary exception; errors when closing resources are recorded as suppressed exceptions under Java's mechanism. This prevents losing the original processing error. If writing `finally` logic manually, take care that exceptions inside `close()` do not mask an exception already being thrown.

## 7. Connection Pool Example: Close the Borrowed Connection, Not the Pool

Suppose an application has a shared pool. The lifecycle owner initializes the pool once and keeps it until the service stops. Requests only borrow connections within transaction scope:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource; // shared reference
    }

    public String findName(long customerId) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                 "select name from customer where id = ?")) {
            statement.setLong(1, customerId);
            try (ResultSet result = statement.executeQuery()) {
                return result.next() ? result.getString("name") : null;
            }
        }
    }
}
```

The repository closes `ResultSet`, `PreparedStatement`, and the borrowed connection. With a pooled datasource, closing a borrowed connection usually returns it to the pool. The repository does not close the shared `DataSource` because it did not receive ownership of the pool.

The lifecycle owner is responsible for closing the pool implementation when the application shuts down:

```java
public final class ApplicationRuntime implements AutoCloseable {
    private final ManagedDataSource dataSource;
    private final CustomerRepository repository;

    public ApplicationRuntime(ManagedDataSource dataSource) {
        this.dataSource = dataSource; // ApplicationRuntime takes ownership
        this.repository = new CustomerRepository(dataSource);
    }

    public CustomerRepository customers() {
        return repository;
    }

    @Override
    public void close() throws Exception {
        dataSource.close(); // close only at the end of the application lifecycle
    }
}
```

`ManagedDataSource` here is an illustrative type for a closeable datasource/pool. In real applications, use the shutdown API of the deployed pool library. If a dependency injection container already owns and closes the pool automatically, `ApplicationRuntime` should not close it as well; pick exactly one lifecycle owner.

## 8. Ownership Transfer: Intentional Transfer of Ownership

A factory often creates a resource and returns it to the caller. Under the usual contract, the caller receives ownership and closing responsibility:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public static InputStream openConfig(Path path) throws IOException {
    return Files.newInputStream(path); // caller receives ownership
}

public static void loadConfig(Path configPath) throws IOException {
    try (InputStream input = openConfig(configPath)) {
        // Read configuration; caller closes input.
    }
}
```

A component can also take ownership from the caller. Ownership should only be considered transferred when the operation accepting the resource succeeds:

```java
import java.util.Objects;

public final class ResourceRegistry implements AutoCloseable {
    private AutoCloseable owned;
    private boolean closed;

    public synchronized void takeOwnership(AutoCloseable resource) {
        if (closed) {
            throw new IllegalStateException("Registry is already closed");
        }
        if (owned != null) {
            throw new IllegalStateException("A resource is already registered");
        }
        owned = Objects.requireNonNull(resource);
    }

    @Override
    public synchronized void close() throws Exception {
        if (!closed) {
            closed = true;
            AutoCloseable resource = owned;
            owned = null;
            if (resource != null) {
                resource.close();
            }
        }
    }
}
```

The example above illustrates a registry taking ownership and clearing the reference before closing so subsequent calls do not close the same reference again; the `closed` state also prevents registering more resources once the registry has ended its lifecycle. If `close()` throws an exception, the registry still treats the close as attempted and does not retry automatically. In production code, clearly define whether the caller retains responsibility if `takeOwnership()` fails. Do not copy this minimal snippet into a general-purpose resource manager without defining error semantics and concurrency.

When transferring ownership, API documentation must answer:

1. Does ownership transfer at the moment of invocation or only after the method returns successfully?
2. If the receiver rejects the resource or initialization fails, who must close it?
3. May the caller continue using the reference after transfer?
4. Who is responsible for closing on application shutdown or when the component is destroyed?

These rules are especially important for sockets, channels, native buffers, and single-use stateful resources.

## 9. Wrappers, Delegates, and Closing Authority

Wrappers often enclose another resource to add logging, buffering, encryption, metrics, or access control. Determine whether the wrapper **owns the delegate** or merely **borrows the delegate**.

- If the wrapper takes ownership, `wrapper.close()` usually closes the delegate and releases wrapper resources.
- If the wrapper only borrows the delegate, `wrapper.close()` should release only internal state owned by the wrapper; it must not close the delegate.
- If the contract is unclear, callers easily close both wrapper and delegate or close neither.

Example of a wrapper owning the underlying stream:

```java
try (BufferedInputStream input = new BufferedInputStream(
        Files.newInputStream(path))) {
    process(input);
}
```

Example of a component receiving a shared stream solely to read a portion of data: the component should accept an interface/reader with documented borrowed semantics, or receive data copied into memory it owns. Never arbitrarily wrap a shared stream in a wrapper with cascading `close()` if the component lacks authority to close the original stream.

One design approach is to separate two APIs: a wrapper that owns the delegate and a wrapper that does not own the delegate. Class names should express semantics, such as `OwnedInput` and `BorrowedInput`, instead of using a single generic wrapper with unpredictable close behavior.

## 10. Idempotent Close and Guarding Closed State

Sometimes a resource-managing class must ensure multiple `close()` calls do not release the delegate multiple times. Closed state can be used as a guard:

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CloseOnce implements AutoCloseable {
    private final AutoCloseable delegate;
    private final AtomicBoolean closed = new AtomicBoolean();

    public CloseOnce(AutoCloseable delegate) {
        this.delegate = Objects.requireNonNull(delegate);
    }

    @Override
    public void close() throws Exception {
        if (closed.compareAndSet(false, true)) {
            delegate.close();
        }
    }
}
```

`compareAndSet` ensures only one thread executes `delegate.close()` in this example; any other thread calling `close()` concurrently returns immediately without waiting for the first close operation to finish. The wrapper marks itself closed before the delegate finishes. If the delegate throws an exception mid-way, subsequent calls will not retry closing. This is an **at-most-once attempt** policy, not a guarantee that the resource was definitively freed. Choose semantics matching the resource type and document them in the contract.

For resources needing close-error handling or waiting on another thread that is closing, a state machine such as `OPEN`, `CLOSING`, `CLOSED` with synchronization and close-failure rules may be needed. Do not build a complex custom state machine if a library or lifecycle container already provides reliable management.

Idempotency is an added layer of protection. It does not replace ownership: if a request handler has no right to close a shared client, wrapping the client in `CloseOnce` still does not make closing from a request valid.

## 11. Reference-Counted Resources and Buffer Pools

Some resources use reference counts to allow multiple consumers to share the same memory region. Each consumer receives a reference or lease; upon finishing, the consumer must release exactly once. Only when the reference count reaches 0 is the memory freed or returned to the allocator.

Common bugs:

- Releasing twice drives the reference count down too far and frees memory while another consumer is still using it.
- Forgetting to release prevents the reference count from reaching 0, causing leaks.
- Keeping a reference after release leads to use-after-release.
- Passing a reference to another thread without transferring or retaining ownership per contract.

With pooled or reference-counted buffers, do not treat `close()` like an ordinary idempotent call. Obey the library contract: every retain/acquire must have a matching release; if the API provides `retain`, `release`, `slice`, or `duplicate`, understand which operations increment reference counts and which share memory.

A helpful mental model is treating every acquire as a **lease** with a lifetime and a single termination point. When transferring the lease to another component, transfer release responsibility as well per contract. Never let two components both think they are the final releaser.

## 12. Concurrency and Safe Shutdown

Closing a shared resource while multiple threads are still using it is a lifecycle race condition. For example, thread A is sending a request through an HTTP client while thread B closes the client. The result can be I/O errors, aborted requests, or inconsistent internal state.

Shutdown should be orchestrated in a clear sequence:

1. Transition the application to stop accepting new work.
2. Stop schedulers, consumers, or producers generating more work.
3. Wait for running requests/tasks to finish within the graceful shutdown timeout.
4. Cancel remaining tasks when the shutdown deadline expires and release resources per policy.
5. Close application-owned dependencies in reverse order of dependency relationships.
6. Log close errors and confirm threads, sockets, connections, and buffers have been reclaimed to the extent verifiable.

If service A uses pool B and client C, A must stop using them before B/C are closed. If a scheduler can spawn jobs using the database, the scheduler must stop before the database pool closes. Closing order should mirror the dependency graph: whatever order things are created in, they generally close in reverse order.

Never let individual requests decide when to close application-level resources. Have a lifecycle coordinator, shutdown hook, or dependency injection container perform it exactly once at the proper scope.

## 13. Commonly Confused Scenarios

| Scenario | Correct behavior | Mistake to avoid |
|---|---|---|
| Request borrows JDBC connection from pool | Close borrowed connection to return to pool after transaction | Closing pool or datasource inside request |
| Multiple requests share HTTP client | Client lives at application/service scope; close response/body per request | First request closing the shared client |
| Wrapper encloses caller-created stream | Clearly document whether wrapper takes ownership | Both caller and wrapper thinking they must close delegate |
| Multiple consumers use reference-counted buffer | Every acquire/retain has exactly one release | Releasing twice or using buffer after release |
| Service shuts down while requests remain | Stop accepting new work, drain/cancel, then close dependencies | Closing pool/client while other requests still use them |
| Factory returns new stream | Caller owns and closes stream | Factory keeping an implicit reference with no lifecycle owner |
| Resource registry receives resource | Ownership transfers per explicit success/failure contract | Both caller and registry closing, or neither closing |
| Application-wide shared executor | Lifecycle owner closes after stopping submissions and draining tasks | A sub-component calling `shutdown()` after finishing its own task |

## 14. Testing Ownership and Close Behavior

Ownership is a testable contract. Do not verify only business outcomes; verify that resources are closed the exact number of times, in the right order, and at the right time.

Useful tests:

- **Close count:** use fake resources counting `close()` calls; verify the owner closes once and borrowers do not close the underlying resource.
- **Shared-use:** create two consumers sharing a client; closing one consumer does not break the other consumer's ability to use the client.
- **Borrow-return:** borrow a connection, complete a request, and verify the connection returns to the pool; the pool continues working for subsequent requests.
- **Exception path:** throw an exception mid-processing and verify the resource is still released.
- **Close failure:** have the delegate throw an exception on close; verify the error is logged and retry/at-most-once policy matches contract.
- **Concurrency:** multiple threads call close concurrently; verify the delegate is not closed redundantly outside contract.
- **Shutdown order:** verify producers/schedulers stop before the pools or clients they depend on.
- **Reference count:** verify acquire/retain/release balance and no use-after-release.

Simple test example for a close-once wrapper:

```java
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.assertEquals;

void closeIsIdempotent() throws Exception {
    AtomicInteger closeCount = new AtomicInteger();
    AutoCloseable delegate = closeCount::incrementAndGet;
    CloseOnce resource = new CloseOnce(delegate);

    resource.close();
    resource.close();

    assertEquals(1, closeCount.get());
}
```

For shared resources, also verify that borrowers cannot close them by mistake. You can inject a fake client into two services, call `close()` on one sub-service, and verify the client remains usable and only the lifecycle owner is allowed to close it.

In production, combine tests with lifecycle metrics: borrowed connection counts, open FDs, outstanding buffers, active threads after shutdown, and graceful shutdown duration. A passing unit test does not replace leak observation in soak tests or real load environments.

## 15. Code Review Checklist

When reviewing code containing `close()`, `shutdown()`, `release()`, or `dispose()`, ask yourself:

1. Who created or received ownership of this resource?
2. Is the current object an owner, a borrower, or merely holding a shared reference?
3. Is the resource closed automatically by a wrapper, pool, framework, or container?
4. Is `close()` idempotent under the specific contract?
5. Are multiple code paths closing the same delegate or releasing the same lease?
6. Do any exception, timeout, cancellation, or retry paths skip release?
7. If the resource is shared across threads, does shutdown wait for borrowers to finish?
8. Is ownership clearly transferred when passing resources through constructors, factories, or registries?
9. Does closing order respect dependency relationships?
10. Are there tests verifying close/release counts, shared-use behavior, and shutdown order?

If you cannot answer who has authority to close, clarify the API or component structure before adding more `close()` calls.

## 16. Key Takeaways

- Ownership is the responsibility for managing a resource's lifecycle and release; each resource should have one clear lifecycle owner.
- Owned, borrowed, and shared resources have different closing rights; borrowers must not unilaterally close shared underlying resources.
- Double close may be harmless for some `Closeable`s, yet dangerous for pools, semaphores, reference-counted buffers, and native resources.
- `try-with-resources` fits short-scoped resources; a wrapper with cascading close should usually be the single close point when it owns the delegate.
- Connections borrowed from a pool must be returned to the pool; the pool is closed only by the component owning the pool's lifecycle.
- Ownership transfer must state the handoff point, failure behavior, and post-handoff closing responsibility.
- Idempotent close is a supplementary safeguard, not a substitute for defining ownership.
- Safe shutdown must stop accepting new work, drain/cancel tasks, and then close dependencies in the right order.
- Test close counts, shared-use, exception paths, concurrency, and shutdown order to catch double closes, mistaken closes, and leaks.

Proper ownership management ensures every resource is released at the right time by the right component. As a result, applications avoid mistakenly closing shared resources, reduce leaks, and keep pools, sockets, buffers, and runtime components stable throughout their lifecycles.
