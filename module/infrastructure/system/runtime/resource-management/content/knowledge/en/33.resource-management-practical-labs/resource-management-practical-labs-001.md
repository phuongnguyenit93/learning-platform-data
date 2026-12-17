# Building a ResourceScope with Rollback on Allocation Failure

An application often needs to create multiple resources before it can serve work: database connections, statements, caches, sockets, thread pools, listeners, and buffers. If the fourth step fails after the first three resources have been created, the application must close those resources in the proper order and preserve the original initialization failure.

`ResourceScope` is an object that manages the lifecycle of a group of resources. Each time an allocation succeeds, the scope takes ownership of the resource and registers its close action. When an allocation fails, the scope rolls back the already-acquired resources in reverse order of allocation. When the work finishes normally, the same scope performs cleanup like a `try-with-resources` block.

This practical lab builds a `ResourceScope` in Java, tests cleanup ordering, handles resource close failures, and applies the scope to application startup.

## 1. Objectives and Contract of ResourceScope

A ResourceScope must guarantee the following behaviors:

1. Take ownership of a resource after the factory successfully creates it.
2. Record the resource immediately after allocation so cleanup is never missed.
3. Close resources in LIFO order: the resource created last is closed first.
4. When an allocation fails, roll back all already-registered resources.
5. Preserve the allocation failure as the primary error; attach cleanup errors for investigation.
6. Continue attempting to close the remaining resources if one normal close operation fails.
7. Do not close repeatedly when `close` is called multiple times.
8. Reject new allocations after the scope has been closed or rolled back.

The ownership contract must be explicit: once `acquire()` returns successfully, ResourceScope is responsible for closing the resource. Calling code may use the resource but must not close it manually before the scope ends. If a resource is closed manually and the scope closes it again, the outcome depends on the idempotency of that resource class; therefore, let a single lifecycle manager own closing.

The ResourceScope in this lab is designed for a single coordinating thread that owns the scope. Do not share the same instance across multiple threads performing concurrent allocations or closes. If asynchronous work needs resources, define its completion boundary clearly and close the scope only after those tasks have stopped.

## 2. Why Scoped Rollback Is Needed

Suppose startup has the following allocation chain:

1. Create a connection pool.
2. Create a cache that depends on the database.
3. Create a message consumer that uses the cache and database.
4. Open an HTTP listener to accept requests.

If the fourth step fails to bind the port, the previous three resources must be reclaimed. The close order should be:

1. Close the message consumer so it stops accepting work.
2. Close the cache to release cache resources and references.
3. Close the connection pool after dependent components have stopped.

This is LIFO order. If the pool is closed before the consumer, the consumer may still be using connections, causing cleanup to fail or hang.

Lifecycle diagram:

~~~mermaid
flowchart TD
    A[NEW] --> B[Acquire resource 1]
    B --> C[Acquire resource 2]
    C --> D[Acquire resource 3]
    D --> E{Next acquire succeeded?}
    E -->|Yes| F[Continue initialization]
    F --> G[READY or work completed]
    E -->|No| H[Keep allocation failure as primary error]
    H --> I[Close resource 3]
    I --> J[Close resource 2]
    J --> K[Close resource 1]
    K --> L[Mark scope as closed]
~~~

A scope turns a scattered cleanup list into a testable lifecycle contract. Each resource is registered once at the point it is created, rather than having to remember to close it across multiple `if/else` or `catch/finally` branches.

## 3. Data Structure and API

We need a structure that can insert resources at the head and pop from the head. `Deque` fits because `push()` inserts at the head and `pop()` retrieves the most recently added element.

Main API:

| Component | Responsibility |
|---|---|
| `ResourceFactory<T>` | Creates a resource; may throw an exception |
| `acquire(factory)` | Creates a resource and registers ownership |
| `ensureOpen()` | Prevents using a closed scope |
| `rollback(primaryFailure)` | Closes registered resources and preserves the allocation failure |
| `close()` | Cleans up all resources in LIFO order |

The factory is responsible for creating a complete resource. If the factory partially allocates something and then fails before returning, the factory must reclaim that incomplete allocation itself. ResourceScope can only manage resources that have been returned successfully and recorded in the scope.

## 4. Implementing ResourceScope

Create the file `ResourceScope.java`:

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;

public final class ResourceScope implements AutoCloseable {

    @FunctionalInterface
    public interface ResourceFactory<T extends AutoCloseable> {
        T create() throws Exception;
    }

    private final Deque<AutoCloseable> resources = new ArrayDeque<>();
    private boolean closed;

    public <T extends AutoCloseable> T acquire(
            ResourceFactory<T> factory) throws Exception {

        Objects.requireNonNull(factory, "factory");
        ensureOpen();

        final T resource;
        try {
            resource = Objects.requireNonNull(
                    factory.create(),
                    "factory returned null");
        } catch (Exception | Error allocationFailure) {
            rollback(allocationFailure);
            throw allocationFailure;
        }

        try {
            resources.push(resource);
            return resource;
        } catch (RuntimeException | Error registrationFailure) {
            closeOne(resource, registrationFailure);
            rollback(registrationFailure);
            throw registrationFailure;
        }
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("ResourceScope is closed");
        }
    }

    private void rollback(Throwable primaryFailure) {
        try {
            close();
        } catch (Throwable cleanupFailure) {
            if (cleanupFailure != primaryFailure) {
                primaryFailure.addSuppressed(cleanupFailure);
            }
        }
    }

    private void closeOne(
            AutoCloseable resource,
            Throwable primaryFailure) {

        try {
            resource.close();
        } catch (Throwable cleanupFailure) {
            if (cleanupFailure != primaryFailure) {
                primaryFailure.addSuppressed(cleanupFailure);
            }
        }
    }

    @Override
    public void close() throws Exception {
        if (closed) {
            return;
        }

        // Mark closed before calling cleanup to prevent new allocations during closing.
        closed = true;

        Throwable firstFailure = null;
        while (!resources.isEmpty()) {
            AutoCloseable resource = resources.pop();

            try {
                resource.close();
            } catch (Throwable closeFailure) {
                if (firstFailure == null) {
                    firstFailure = closeFailure;
                } else if (firstFailure != closeFailure) {
                    firstFailure.addSuppressed(closeFailure);
                }
            }
        }

        if (firstFailure != null) {
            if (firstFailure instanceof Exception) {
                throw (Exception) firstFailure;
            }
            if (firstFailure instanceof Error) {
                throw (Error) firstFailure;
            }
            throw new AssertionError("Unexpected throwable type", firstFailure);
        }
    }
}
~~~

Key decisions in this code:

- `ArrayDeque` stores resources in registration order. `push()` and `pop()` guarantee LIFO cleanup.
- `acquire()` calls the factory first, then registers the resource. An incompletely created resource is never placed into the scope.
- If the factory throws an exception or error, `rollback()` calls `close()` to reclaim all already-registered resources.
- If pushing the new resource onto the stack fails, the scope attempts to immediately close the newly created resource and then rolls back older resources.
- `close()` marks the scope as closed before invoking close methods. This prevents factories or callbacks from reusing the scope during cleanup.
- `close()` continues closing remaining resources when another `close()` throws a throwable. The first failure is preserved; subsequent failures are attached via `addSuppressed()`.
- `rollback()` preserves the allocation failure as the primary error. Cleanup errors do not mask the cause of startup failure.

Catching `Throwable` on the cleanup path is solely to finish the remaining close attempts and then rethrow the first failure. It does not turn a serious error into success and does not ignore that error.

`close()` is idempotent at the scope level: the first call pops all resources from the stack and attempts to close them; subsequent calls do not run cleanup again. A resource that fails during close is also not automatically retried. If a resource requires a dedicated recovery procedure, implement that procedure in the corresponding resource management class.

## 5. Using the Scope in a Block of Work

For work with a clear lifetime, `try-with-resources` is the natural usage pattern:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

public final class UserRepository {
    private final DataSource dataSource;

    public UserRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public int countActiveUsers() throws Exception {
        try (ResourceScope scope = new ResourceScope()) {
            Connection connection = scope.acquire(
                    dataSource::getConnection);

            PreparedStatement statement = scope.acquire(
                    () -> connection.prepareStatement(
                            "select count(*) from users where active = ?"));

            statement.setBoolean(1, true);

            ResultSet resultSet = scope.acquire(
                    statement::executeQuery);

            if (!resultSet.next()) {
                throw new IllegalStateException("count query returned no row");
            }

            return resultSet.getInt(1);
        }
    }
}
~~~

Resources are created in the order connection, statement, result set. Upon leaving the block, the scope closes the result set, statement, and then connection.

If `executeQuery()` fails, `acquire()` triggers a rollback. The already-registered statement and connection are closed immediately. When the `try-with-resources` block ends, Java calls `scope.close()` once more; that call is safe because the scope is already closed.

In real code, `try-with-resources` can be used directly for some single resources. ResourceScope is useful when an operation requires multiple resources with dependency relationships and you want to centralize cleanup ordering in one place.

## 6. Rollback When a Factory Fails to Allocate

Create a mock example to observe the close order. Each resource records its name in a list when closed:

~~~java
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public final class ResourceScopeDemo {

    private static AutoCloseable named(
            String name,
            List<String> closedOrder) {

        return () -> closedOrder.add(name);
    }

    public static void main(String[] args) {
        List<String> closedOrder = new ArrayList<>();

        try (ResourceScope scope = new ResourceScope()) {
            scope.acquire(() -> named("database-pool", closedOrder));
            scope.acquire(() -> named("cache", closedOrder));

            scope.acquire(() -> {
                throw new IOException("listener bind failed");
            });
        } catch (Exception failure) {
            System.out.println("Startup failed: " + failure.getMessage());
        }

        System.out.println(closedOrder);
        // [cache, database-pool]
    }
}
~~~

The listener factory throws `IOException`. The scope immediately rolls back the previously registered resources. The output shows that the cache is closed before the database pool, matching the dependency order.

Note that the failing factory has not returned a resource. Therefore, ResourceScope cannot close the internal allocations that the factory performed before throwing. The factory must protect that part itself.

Example of creating a socket and performing a handshake:

~~~java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;

static Socket createConnectedSocket(
        String host,
        int port,
        int timeoutMillis) throws IOException {

    Socket socket = new Socket();

    try {
        socket.connect(
                new InetSocketAddress(host, port),
                timeoutMillis);
        return socket;
    } catch (IOException | RuntimeException | Error failure) {
        try {
            socket.close();
        } catch (IOException cleanupFailure) {
            if (cleanupFailure != failure) {
                failure.addSuppressed(cleanupFailure);
            }
        }
        throw failure;
    }
}
~~~

If connect fails, the factory closes the socket itself before throwing. Only when the factory returns the socket successfully does ResourceScope take ownership and become responsible for closing it later.

## 7. Preserving Allocation Failures and Cleanup Failures

In a failed startup, the allocation failure is usually the root cause to investigate. Cleanup may raise additional errors, but they should not replace the original failure.

Example:

- Creating the connection pool succeeds.
- Creating the cache succeeds.
- Creating the listener fails because the port is already in use.
- Closing the cache also fails.
- Closing the connection pool succeeds.

Expected outcome:

- Primary exception: listener bind error.
- Suppressed exception: cache close error.
- The connection pool is still attempted to be closed even though cache cleanup failed.

ResourceScope achieves this using `addSuppressed()`. If multiple resources fail when closing, the first close error is thrown from `close()` and subsequent close errors are attached to it. When rolling back due to an allocation failure, that composite exception is in turn attached to the original allocation failure.

Test example:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ResourceScopeTest {

    @Test
    void keepsAllocationFailureAndSuppressesCleanupFailure() {
        List<String> closed = new ArrayList<>();

        IOException failure = assertThrows(
                IOException.class,
                () -> {
                    ResourceScope scope = new ResourceScope();
                    scope.acquire(() -> () -> {
                        closed.add("database");
                        throw new IOException("database close failed");
                    });
                    scope.acquire(() -> {
                        throw new IOException("cache allocation failed");
                    });
                });

        assertEquals("cache allocation failed", failure.getMessage());
        assertEquals(List.of("database"), closed);
        assertEquals(1, failure.getSuppressed().length);
        assertEquals(
                "database close failed",
                failure.getSuppressed()[0].getMessage());
    }
}
~~~

This test verifies that the allocation failure remains the primary error, the previous resource is attempted to be closed, and the cleanup failure is preserved. In a project, add assertions for exception types, close order, and close call counts.

## 8. Managing Long-Lived Resources in Application Startup

A scope used in `try-with-resources` closes when leaving the block. For resources that must survive for the entire serving lifetime of the application, startup must transfer scope ownership to the object managing the application lifecycle.

The following example illustrates the ownership transfer pattern:

~~~java
public final class ApplicationRuntime implements AutoCloseable {
    private final ResourceScope resources;

    public ApplicationRuntime(ResourceScope resources) {
        this.resources = resources;
    }

    @Override
    public void close() throws Exception {
        resources.close();
    }
}

public final class ApplicationBootstrap {

    public ApplicationRuntime start() throws Exception {
        ResourceScope scope = new ResourceScope();

        try {
            DataSourceHandle database = scope.acquire(
                    this::createDatabase);

            CacheHandle cache = scope.acquire(
                    () -> createCache(database));

            ConsumerHandle consumer = scope.acquire(
                    () -> createConsumer(database, cache));

            HttpListener listener = scope.acquire(
                    () -> createListener(consumer));

            listener.start();

            // ApplicationRuntime takes ownership of closing the scope on shutdown.
            return new ApplicationRuntime(scope);

        } catch (Exception | Error startupFailure) {
            try {
                scope.close();
            } catch (Throwable cleanupFailure) {
                if (cleanupFailure != startupFailure) {
                    startupFailure.addSuppressed(cleanupFailure);
                }
            }
            throw startupFailure;
        }
    }

    private DataSourceHandle createDatabase() throws Exception {
        throw new UnsupportedOperationException("implementation omitted");
    }

    private CacheHandle createCache(DataSourceHandle database) throws Exception {
        throw new UnsupportedOperationException("implementation omitted");
    }

    private ConsumerHandle createConsumer(
            DataSourceHandle database,
            CacheHandle cache) throws Exception {
        throw new UnsupportedOperationException("implementation omitted");
    }

    private HttpListener createListener(ConsumerHandle consumer) throws Exception {
        throw new UnsupportedOperationException("implementation omitted");
    }
}
~~~

The `DataSourceHandle`, `CacheHandle`, `ConsumerHandle`, and `HttpListener` classes are application resource types and must implement `AutoCloseable`.

When startup succeeds, `ApplicationRuntime` holds the scope. When the application performs a graceful shutdown, the runtime calls `close()` and resources are closed in the order listener, consumer, cache, database. If any startup step fails, the catch block closes the scope and rethrows the original error.

Do not return the scope and continue using it in multiple places without a designated owner. Ownership transfer must have a single clear point: bootstrap owns it during initialization; runtime owns it after startup succeeds.

## 9. Nested ResourceScopes

A large component can have its own scope. The parent scope registers the child scope as a resource:

~~~java
try (ResourceScope applicationScope = new ResourceScope()) {
    ResourceScope messagingScope =
            applicationScope.acquire(ResourceScope::new);

    messagingScope.acquire(this::createConsumerConnection);
    messagingScope.acquire(this::createSubscription);

    ResourceScope httpScope =
            applicationScope.acquire(ResourceScope::new);

    httpScope.acquire(this::createHttpListener);
}
~~~

When the parent scope closes, `httpScope` is closed before `messagingScope` because the HTTP scope was created later. Each child scope in turn closes its internal resources in LIFO order.

This organization lets modules manage their own resources and reduces the need for bootstrap to know every cleanup detail. However, dependency relationships between modules must still be expressed through registration order. If the HTTP listener needs the messaging consumer to shut down properly, define the scope creation order accordingly.

## 10. Testing Scope Invariants

Do not merely test that `close()` is called. Test the critical lifecycle invariants.

| Scenario | Expected Outcome to Verify |
|---|---|
| Two resources allocated successfully | Closed in reverse order |
| Second factory throws an exception | First resource is rolled back |
| Third factory fails | Second resource, then first, is closed |
| One close throws an exception | Remaining resources are still attempted to be closed |
| Multiple closes fail | First failure is preserved; subsequent failures are suppressed |
| Factory returns null | Scope rolls back prior resources and throws an error |
| Calling close twice | Each resource is attempted to be closed only once |
| Acquire after scope is closed | Throws IllegalStateException, factory is not called |
| Registration fails after creating resource | Newly created resource is attempted to be closed |
| Factory partially allocates then fails | Factory reclaims unhanded parts itself |
| Child scope registered in parent scope | Child scope closes at its position in LIFO order |
| Startup succeeds | Runtime holds scope until graceful shutdown |

Example LIFO order test:

~~~java
@Test
void closesResourcesInReverseOrder() throws Exception {
    List<String> closed = new ArrayList<>();

    try (ResourceScope scope = new ResourceScope()) {
        scope.acquire(() -> () -> closed.add("first"));
        scope.acquire(() -> () -> closed.add("second"));
        scope.acquire(() -> () -> closed.add("third"));
    }

    assertEquals(
            List.of("third", "second", "first"),
            closed);
}
~~~

Example idempotency test:

~~~java
@Test
void closeIsIdempotent() throws Exception {
    AtomicInteger closeCount = new AtomicInteger();

    ResourceScope scope = new ResourceScope();
    scope.acquire(() -> closeCount::incrementAndGet);

    scope.close();
    scope.close();

    assertEquals(1, closeCount.get());
}
~~~

Example test disallowing acquire after close:

~~~java
@Test
void rejectsAcquireAfterClose() throws Exception {
    AtomicBoolean factoryCalled = new AtomicBoolean();
    ResourceScope scope = new ResourceScope();

    scope.close();

    assertThrows(
            IllegalStateException.class,
            () -> scope.acquire(() -> {
                factoryCalled.set(true);
                return () -> { };
            }));

    assertFalse(factoryCalled.get());
}
~~~

These tests use JUnit 5. Place them in the module's test source set and replace the mock resources with appropriate adapters if you need to verify timeouts or real library behavior.

## 11. Limitations and Design Decisions

ResourceScope is an in-process lifecycle management tool. It does not replace transactions or compensation mechanisms for external side effects.

For example, if startup has already sent a message to a broker and the next step fails, closing the producer does not retract the message already accepted by the broker. If data has already been committed to a database, closing the connection does not roll back a committed transaction. Those cases require transactions, idempotency keys, or business-level compensation actions.

Several limitations should be noted explicitly:

- **Thread confinement:** the sample scope is not thread-safe. Only the owning thread may allocate from and close the scope.
- **Factory cleans up incomplete work itself:** the scope only takes ownership of a resource after the factory returns successfully.
- **Cleanup can fail:** the scope attempts to close every resource and reports a composite error; it cannot guarantee that every external resource has been reclaimed.
- **Close has no global timeout:** individual resources must have timeouts or appropriate close mechanisms if close can block.
- **Do not reuse scopes:** after rollback or close, create a new scope for the next startup attempt.
- **Do not manually close resources handed to the scope:** if ownership needs to be transferred, add an explicit transfer/release API with a clear contract rather than silently removing resources from the stack.

If a resource needs a timeout when closing, that resource's adapter must implement that policy. For example, an executor needs to stop accepting new tasks, wait for running tasks up to a deadline, then request cancellation of remaining tasks and record if they still have not finished.

## 12. Observing and Investigating Rollbacks

In an operational environment, you need to know which step startup failed at and what cleanup attempted.

Structured logs can be emitted for the following events:

| Event | Fields to Log |
|---|---|
| Resource acquired | startup attempt ID, resource type, phase, elapsed time |
| Allocation failed | phase, exception type, elapsed time, retry count |
| Rollback started | attempt ID, number of registered resources |
| Resource close failed | resource type, exception type, close duration |
| Rollback completed | total duration, successful/failed cleanup counts |
| Startup ready | total startup duration, per-phase durations |

Do not include passwords, tokens, connection strings with credentials, or personal data in logs. Use resource type names and phases with bounded sets of values for metrics. Do not use attempt IDs or exception messages as high-cardinality metric labels.

Some metrics to monitor:

- `startup_resource_acquisitions_total`: count of successful allocations by resource type.
- `startup_allocation_failures_total`: count of allocation failures by phase.
- `startup_rollbacks_total`: count of rollbacks.
- `startup_rollback_duration_seconds`: rollback duration.
- `startup_cleanup_failures_total`: count of cleanup failures by resource type.

When a rollback takes too long, identify which resource is blocking in close, which dependencies are still active, and whether a close timeout is configured. When cleanup fails repeatedly, inspect the resource adapter and the closing conditions of the underlying library.

## 13. Procedure for Applying to a Module

When adding ResourceScope to a resource-management module:

1. List all resources created during startup or a multi-step operation.
2. Map dependency relationships to determine allocation and cleanup order.
3. Identify which factories may partially allocate and add internal cleanup.
4. Implement `ResourceScope` with `acquire()`, LIFO, idempotent close, and suppressed exception handling.
5. Choose a single owner for the scope during each lifecycle phase.
6. Use `try-with-resources` for short-lived scopes; transfer ownership to the runtime for long-lived scopes.
7. Test failures at each allocation point and verify rollback order.
8. Test cases where one or more close operations fail.
9. Record startup duration, rollback duration, and resource types with cleanup failures.
10. Ensure the scope is not reused after it has been closed.

When an allocation step fails, ResourceScope should make the state of remaining resources predictable: already-handed-off resources are attempted to be closed in reverse order, the allocation failure is preserved as the primary cause, and all cleanup failures remain traceable. That is the foundation for safe startup failure and for graceful shutdown to share the same lifecycle contract.
