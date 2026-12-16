# Opening, Sharing, and Closing Files, Sockets, Thread Pools, or Connections

Every test run can open files, create sockets, borrow database connections, or start thread pools. These are finite resources with state external to the test's memory. If tests open them without closing, share them improperly, or close them while another component is still using them, the suite can gradually slow down, hang, suffer data conflicts, or yield unstable results.

Fixtures and resource management define who owns a resource, how long it lives, who can share it, and when it must be released. A good fixture does not merely prepare test data; it also guarantees every opened resource is properly closed even when assertions fail, tests time out, or initialization only partially completes.

In test operations, file handles, sockets, thread pools, database connections, browser sessions, temporary directories, and auxiliary services must all be managed consistently. Each type closes differently, yet all require clear ownership, an appropriate lifecycle scope, safe cleanup, and diagnostic evidence on failure.

## 1. Lifecycle of a Resource

A resource typically passes through the following steps:

1. **Acquire:** open or obtain the resource from the OS, pool, or service.
2. **Initialize:** configure initial state, timeouts, permissions, or settings.
3. **Use:** perform the test operations.
4. **Quiesce:** stop accepting new work and wait for in-flight operations to finish if needed.
5. **Release:** close, return to pool, destroy, or free the resource.
6. **Verify:** confirm the resource has been closed or returned to the desired state.

Not all resources use the same termination operation. File handles are closed; sockets are closed to terminate connections; pooled connections are returned to the pool; thread pools must stop accepting tasks, wait for tasks to finish, and shut down; servers or containers may need to be stopped and then removed.

Distinguish between:

- **Close:** release a handle or object that owns a resource.
- **Shutdown:** stop a service or executor, usually with a waiting phase.
- **Dispose:** release resources managed by an object, commonly seen in .NET.
- **Return to pool:** give a borrowed resource back to its manager for reuse.
- **Rollback/reset:** return data state to an initial point; does not replace closing connections or files.

Closing resources at the right time prevents locked files, occupied socket ports, exhausted connection pools, threads running past the test, and data left in an undesirable state.

## 2. Defining Ownership and Sharing Scope

Before opening a resource, answer three questions:

- Which component creates or acquires the resource?
- Which component is responsible for closing or returning the resource?
- Which tests or workers are allowed to use that resource?

The default rule is that **the creator or ownership receiver is responsible for releasing it**. If a fixture creates a socket server, that fixture must close the server. If a test borrows a connection from a pool, the test must return the connection to the pool. If the application owns a shared pool, a test must not close the entire pool after each test.

| Scope | Appropriate lifecycle | Example |
|---|---|---|
| Test case | Opened and closed within one test | Temporary file, client socket, dedicated connection |
| Test class | Shared across tests in the class | Mock server or shared container if isolated |
| Test module/package | Shared within a group of tests | Immutable baseline dataset or service fixture |
| Test session/suite | Used across the entire run | Managed shared thread pool or database container |
| Process/application | Lives alongside the process | Connection pool, shared HTTP client, telemetry exporter |

Broader scopes yield higher reuse benefits, but carry greater risks of shared state and conflicts. Broaden scope only when a resource is safe to share, has a clear owner, and has a reliable termination mechanism.

Do not use global variables or singletons to hold temporary resources without a lifecycle manager. If a test runner executes multiple classes in parallel, a global resource could be closed by one test while another test is still using it.

## 3. Opening Resources Safely

Acquisition should occur close to where the resource is used and handle initialization failures. Avoid opening multiple resources and only placing a cleanup block at the end, because if the third initialization step fails, the first two resources may be left behind.

Core principles:

- Open resources right before they are needed.
- Set timeouts on operations that may wait.
- Verify configuration and state immediately after opening.
- If initializing multiple resources, register cleanup right after each successful acquisition.
- Use the language or framework's built-in lifecycle management APIs.
- Do not swallow errors when opening resources; clearly report which resource is unavailable.
- Do not store handles in places whose lifetime exceeds the resource itself.

In Java, `try-with-resources` guarantees `AutoCloseable` objects are closed when exiting the block, even if an exception occurs:

~~~java
try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String firstLine = reader.readLine();
    assertNotNull(firstLine);
}
~~~

In Python, context managers with `with` provide a similar mechanism:

~~~python
from pathlib import Path

with Path("input.txt").open(encoding="utf-8") as stream:
    first_line = stream.readline()
    assert first_line
~~~

Do not manually manage `close()` across multiple `if` branches if the language already offers scope-based cleanup. These mechanisms reduce the chance of forgetting to close resources when a test fails early.

## 4. Managing File Handles and Temporary Directories

File handles can hold locks on files, unflushed buffers, or OS descriptors. If left unclosed, other tests may fail to read, write, rename, or delete files; OS file descriptor limits can also be exhausted over multiple runs.

Appropriate practices:

- Use temporary paths dedicated to the test or worker.
- Open only in the required mode: read, write, append, or binary.
- Specify encoding explicitly, usually UTF-8 for text.
- Use context managers or `try-with-resources`.
- Flush when needed to ensure data leaves buffers before a dependent operation; closing the file remains mandatory.
- Do not let multiple tests write to the same file without synchronization.
- Clean up temporary directories according to the test run's owner and scope.
- Avoid overwriting shared configuration files or fixtures.

Example of writing a temporary file in Java:

~~~java
Path file = Files.createTempFile("test-result-", ".txt");

try {
    try (var writer = Files.newBufferedWriter(
            file, StandardCharsets.UTF_8)) {
        writer.write("test evidence");
    }

    try (var reader = Files.newBufferedReader(
            file, StandardCharsets.UTF_8)) {
        assertEquals("test evidence", reader.readLine());
    }
} finally {
    Files.deleteIfExists(file);
}
~~~

The file is closed before deletion, preventing file-locking errors on certain operating systems. If a file needs to be kept on test failure for investigation, use an explicit policy: upload the artifact, mark it preserved, and assign an expiration; do not leave temporary files behind indefinitely.

pytest provides `tmp_path` so each test receives an isolated temporary directory:

~~~python
def test_write_result(tmp_path):
    result_file = tmp_path / "result.txt"
    result_file.write_text("test evidence", encoding="utf-8")

    assert result_file.read_text(encoding="utf-8") == "test evidence"
~~~

The framework manages the temporary directory lifecycle according to its configuration. If the test needs to preserve evidence after finishing, copy or upload it to an artifact store before the temporary directory is reclaimed.

## 5. Opening, Using, and Closing Sockets

A socket represents a network communication endpoint. A client socket holds a connection to a service; a server socket occupies a port and listens for requests. If tests do not close sockets, subsequent tests can hit bind port errors, connection leaks, or processes hanging indefinitely.

Principles:

- Use the loopback address for local mock servers when appropriate.
- Bind port `0` so the OS assigns an available port, then read the actual port from the socket.
- Set connect timeouts and read timeouts.
- Close sockets on every exit branch.
- Close the server listener once it stops accepting requests.
- Do not use fixed ports in parallel suites without coordination.
- Do not assume a socket is closed simply because the test client exited; the server, accepted sockets, and server-handling executors may still be alive.

Java example opening a client socket with timeouts:

~~~java
try (var socket = new Socket()) {
    socket.connect(
        new InetSocketAddress("127.0.0.1", port),
        2_000
    );
    socket.setSoTimeout(2_000);

    var output = socket.getOutputStream();
    var input = socket.getInputStream();
    output.write("ping\n".getBytes(StandardCharsets.UTF_8));
    output.flush();

    byte[] response = input.readNBytes(4);
    assertEquals("pong", new String(response, StandardCharsets.UTF_8));
}
~~~

This example assumes the server responds with exactly four bytes (`pong`). In practice, define protocol framing and read complete data according to the contract; a single read is not guaranteed to return the entire message.

### 5.1. Mock Server for Integration Tests

A test server should bind to a dynamic port and set a timeout to prevent hanging the suite:

~~~java
try (var server = new ServerSocket()) {
    server.bind(new InetSocketAddress(
        InetAddress.getLoopbackAddress(), 0
    ));
    server.setSoTimeout(2_000);

    int port = server.getLocalPort();

    try (var client = new Socket(
            InetAddress.getLoopbackAddress(), port);
         var accepted = server.accept()) {
        assertTrue(client.isConnected());
        assertTrue(accepted.isConnected());
    }
}
~~~

This example illustrates dynamic port allocation and socket closing. For tests exchanging data, design the `accept`/`read`/`write` order to avoid deadlocks. If the server runs on a separate thread, that thread must also be stopped and awaited before the fixture completes.

## 6. Managing Database Connections and Connection Pools

Connections are finite resources. If tests borrow connections without returning them, the pool can be exhausted and subsequent tests will time out even though the database is healthy.

Distinguish two entities:

- **Borrowed connection:** acquired from a pool by a test or repository and must be closed/returned after use.
- **Connection pool:** the component owning physical connections; usually lives at application, suite, or container scope and is closed by the owner that created the pool.

In JDBC, closing a connection obtained from a standard pool typically returns the proxy connection to the pool rather than closing the physical connection. Do not close the pool after each test if the pool is shared across the suite.

Example:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             "SELECT status FROM orders WHERE id = ?")) {

    statement.setLong(1, orderId);

    try (ResultSet result = statement.executeQuery()) {
        assertTrue(result.next());
        assertEquals("READY", result.getString("status"));
    }
}
~~~

`Connection`, `PreparedStatement`, and `ResultSet` are closed in reverse order of opening. For pooled connections, closing the connection returns it to the pool according to the `DataSource` contract.

### 6.1. Transactions and Rollback

Tests that write data must define who manages transactions. You can use test framework transactions, per-test transactions, or data isolated by Run ID. Rollback does not replace closing the connection.

If a test calls multiple services or writes through a queue, a single connection's transaction cannot automatically undo all external effects. In that case, use cleanup based on resource inventory, dedicated fixtures, or test-specific reset APIs.

Do not share an open mid-transaction connection across multiple tests running in parallel. Connections often carry session state such as transactions, isolation levels, schemas, temporary tables, and session variables. Use a separate connection per test or per worker, unless the driver and usage model explicitly guarantee otherwise.

### 6.2. Pool Monitoring and Limits

Pools should bound connection counts, borrow wait times, idle timeouts, and lifetimes according to environment characteristics. Monitor these metrics:

- Active connections.
- Idle connections.
- Pending borrowers.
- Connection acquisition latency.
- Timeouts and validation failures.
- Discarded or recreated connections.

If a suite runs many workers in parallel, total connections can exceed database quotas even if each individual pool has reasonable limits. Account for the aggregate load across all processes and jobs.

## 7. Managing Thread Pools and Asynchronous Tasks

Thread pools reuse threads to execute tasks, reducing the overhead of creating threads repeatedly. However, a thread pool is a long-lived resource that can prevent the JVM or process from exiting if not shut down.

Distinguish between:

- **Task:** work submitted to the pool.
- **Executor/thread pool:** the component scheduling and managing threads.
- **Owner:** the fixture or service responsible for shutting down the pool.
- **Caller:** the test submitting tasks and receiving results; not necessarily the pool owner.

On shutdown, you should:

1. Stop accepting new tasks.
2. Wait for submitted tasks to finish within a deadline.
3. If the deadline expires, issue cancellation or interruption according to supported mechanisms.
4. Wait an additional bounded period.
5. Log any tasks still running or unresponsive.
6. Preserve the thread's interrupt status if interrupted while waiting.

Java example:

~~~java
final class ManagedExecutor implements AutoCloseable {
    private final ExecutorService delegate = Executors.newFixedThreadPool(4);

    ExecutorService executor() {
        return delegate;
    }

    @Override
    public void close() throws InterruptedException {
        delegate.shutdown();
        try {
            if (!delegate.awaitTermination(5, TimeUnit.SECONDS)) {
                delegate.shutdownNow();
                if (!delegate.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Executor did not terminate"
                    );
                }
            }
        } catch (InterruptedException interrupted) {
            delegate.shutdownNow();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }
}

class ExecutorFixtureTest {
    @Test
    void runsTask() throws Exception {
        try (var managed = new ManagedExecutor()) {
            Future<Integer> result = managed.executor().submit(() -> 2 + 3);
            assertEquals(5, result.get(2, TimeUnit.SECONDS));
        }
    }
}
~~~

`shutdownNow()` only attempts to interrupt running tasks and returns tasks that have not started; it cannot force a task that ignores interrupts to stop. Tasks should check for interrupts or use cancellable APIs. If a task blocks on I/O, set timeouts at the socket or client level rather than relying solely on interrupts.

Do not create a new thread pool for every assertion or every request. Nor should you share a global pool unless an owner is responsible for shutting it down when the suite finishes.

## 8. Sharing Resources Across Tests

Sharing resources reduces setup time, but you must verify whether a resource is thread-safe and whether it holds mutable state.

| Resource | Safe to share when | Avoid |
|---|---|---|
| Immutable config | Read-only, contains no mutable secrets | Modifying config while another test reads it |
| HTTP client | Thread-safe client holding no unintended shared session | Sharing cookies/sessions across multiple users |
| Connection pool | Pool is designed to be thread-safe and load-bounded | Sharing a single active connection |
| Read-only fixture file | Immutable contents | Writing back to the source file |
| Output file | Each test has its own file or synchronization | Multiple workers writing to the same file |
| Socket server | Designed for multiple clients and synchronized cleanup | One test closing the listener while another still uses it |
| Thread pool | Clear scoped owner and managed tasks | One test shutting down the pool while another still submits tasks |
| Database schema | Namespaced or holds immutable data | Multiple tests updating the same record |

When sharing, prefer immutable resources or services with thread-safe contracts. For mutable state, use per-test isolation or narrowly scoped locks. Locks should not mask poor shared-data design, as they can slow down the suite and introduce order dependencies.

A test must not close a resource it only borrowed. For example, if a `dataSource` is provided by a session-scoped fixture, the test only closes the `Connection` it acquired; it does not call `dataSource.close()` unless the test itself owns the `dataSource`.

## 9. Fixture Scope in Test Frameworks

Fixtures need a scope matching the resource's lifespan and desired isolation level.

In pytest, scopes typically include `function`, `class`, `module`, `package`, and `session`. Broadly scoped fixtures are created fewer times but can leak state between tests. Use `yield` to place teardown after the test finishes:

~~~python
import pytest

@pytest.fixture
def output_file(tmp_path):
    path = tmp_path / "result.txt"
    path.write_text("", encoding="utf-8")
    yield path
    # tmp_path is managed by pytest; handle external resources separately.

def test_write_output(output_file):
    output_file.write_text("done", encoding="utf-8")
    assert output_file.read_text(encoding="utf-8") == "done"
~~~

Fixtures can depend on other fixtures. pytest initializes dependencies first and tears them down in reverse order. If a fixture needs to open multiple resources and a setup step fails partway through, ensure previously opened resources are closed. Context managers or `contextlib.ExitStack` can be used.

Example of a session-scoped connection pool fixture and a function-scoped connection fixture:

~~~python
import pytest

@pytest.fixture(scope="session")
def db_pool():
    pool = create_pool()
    try:
        yield pool
    finally:
        pool.closeall()

@pytest.fixture
def db_connection(db_pool):
    connection = db_pool.getconn()
    try:
        yield connection
    finally:
        try:
            connection.rollback()
        except Exception:
            db_pool.discard(connection)  # Illustrative API: discard unsafe connection.
            raise
        else:
            db_pool.putconn(connection)
~~~

`create_pool`, `getconn`, `putconn`, `discard`, and `closeall` represent the corresponding pool APIs; `discard` is an abstract operation for dropping a broken connection and must be mapped to the actual API. If rollback fails, do not return a connection in an unknown state to the pool. In a real project, errors while discarding the connection must also be recorded without masking the original test error; the pool should validate that a connection is reusable before returning it.

In JUnit 5, `@BeforeEach` and `@AfterEach` suit per-test resources; `@BeforeAll` and `@AfterAll` suit per-class resources. If a resource is needed only inside a single test, prefer `try-with-resources` directly within the method because scope and ownership are explicit.

## 10. Initialization and Teardown Order by Dependency

Resources often depend on one another. For instance, tests need a database, the application needs the database, the test runner needs the application, and a socket server needs an executor to handle requests.

If A needs B to function, B must be created before A, and A must usually be cleaned up before B. Dependencies can be represented as a directed graph:

~~~text
Database
   |
   v
Application
   |
   v
HTTP Client / Test
~~~

Another example:

~~~text
Executor
   |
   v
Socket Server
   |
   v
Client Connection
~~~

During teardown, close the client first, stop the socket server, and then shut down the executor. With a database and application, stop the application before closing the database. Closing a foundational dependency too early can cause cleanup of higher-level components to fail or hang.

Declare dependency order in fixtures rather than relying on file order or test order. When managing multiple dependencies, use a fixture manager or `ExitStack` to register cleanup in acquisition order.

## 11. Handling Errors in Setup and Teardown

Setup can fail midway. For example, a test opens a file successfully, creates a socket successfully, but fails to acquire a connection. If there is only a single teardown block at the end, ensure the first two resources are still released.

Principles:

- Register cleanup immediately after a successful acquisition.
- Teardown must run even when assertions or setup fail.
- Clean up multiple resources in reverse order.
- Record all cleanup errors; never ignore them silently.
- Preserve the primary test error and attach cleanup errors rather than letting cleanup errors mask the original cause.
- If cleanup is unsafe to proceed, stop that operation and report a partial state for follow-up handling.

In Java, `try-with-resources` automatically closes resources and preserves closing errors as suppressed exceptions when the block body has already thrown a primary exception. In Python, context managers also ensure `__exit__` is called upon exiting the block, though implementations must avoid accidentally swallowing exceptions.

When managing multiple dynamic resources in Python, `ExitStack` helps register cleanup in order:

~~~python
from contextlib import ExitStack

def run_test_setup():
    with ExitStack() as stack:
        file_handle = stack.enter_context(open("input.txt", encoding="utf-8"))
        socket = stack.enter_context(create_socket_context())
        connection = stack.enter_context(create_connection_context())

        # Use resources here.
        # Upon exiting the block, they are closed in reverse order.
~~~

`create_socket_context` and `create_connection_context` must return valid context managers. If an API does not support context managers, call `stack.callback(resource.close)` immediately after creating the resource.

## 12. Timeouts, Cancellation, and Lingering Tasks

A wait operation without a timeout can hold fixtures and resources indefinitely. Every operation type needs an appropriate timeout:

- File locks or filesystem operations in shared environments.
- Socket connects and socket reads.
- Borrowing connections from a pool.
- Database queries and transactions.
- Awaiting a `Future` or task in an executor.
- Waiting for server readiness or process termination.

Timeouts should reflect expected system behavior, not merely be set aggressively low to make the suite run faster. Reporting should distinguish test timeouts, dependency timeouts, and cleanup timeouts.

When a test is cancelled:

1. Stop submitting new work.
2. Cancel the `Future` or request if supported by the API.
3. Close sockets and connections according to ownership.
4. Wait for threads or processes to stop within a bounded limit.
5. Collect logs and the state of any still-running tasks.
6. Flag unreleased resources if verification cannot be completed.

Do not assume an interrupt or cancellation token will automatically halt every task. Background code must cooperate by checking cancellation signals and applying I/O timeouts.

## 13. Managing Processes, Containers, and Out-of-Process Resources

A fixture may launch child processes, containers, browser drivers, or mock services. These resources do not vanish simply because a test method ends.

Record the process ID, container ID, port, log path, and Run ID immediately upon creation. During teardown:

- Stop accepting new requests.
- Send a graceful shutdown signal.
- Wait for the process to terminate within a timeout.
- Collect final logs.
- Send force termination if policy permits and graceful shutdown times out.
- Verify the process/container is no longer running.
- Remove volumes, networks, or temporary directories belonging to the fixture.
- Preserve required artifacts before deletion.

Never kill by generic process name if it could affect processes from another test run. Only terminate processes whose recorded PID or container ID has verified ownership.

Browser sessions must also be closed at the right scope. If each test creates a browser context, close the context after the test; if the driver is created per test, call `quit`/`close` per the API to terminate the entire browser process. Closing a single tab does not necessarily terminate the entire driver.

## 14. Detecting Resource Leaks

A resource leak occurs when a resource is opened or borrowed but not properly released. Symptoms may appear several tests later rather than in the leaking test itself.

Common symptoms:

- Rising file descriptor or handle counts.
- Exhausted connection pools or rising connection acquisition times.
- Occupied TCP ports or growing counts of sockets in wait states.
- Thread counts increasing across suites.
- JVM or process failing to exit after tests complete.
- Temporary files, directories, or containers remaining after a Run ID finishes.
- Open database sessions or transactions.
- Tests passing in isolation but timing out when run as a full suite.

Metrics and evidence to monitor:

| Resource | Metrics or evidence |
|---|---|
| File | Open handle count, temp directory inventory |
| Socket | Active connections, listener ports, TIME_WAIT or established counts |
| Thread pool | Active threads, queued tasks, completed tasks, termination state |
| Database | Active/idle connections, waiters, open transactions, idle-in-transaction |
| Process/container | PID, container ID, state, and uptime |
| Browser | Session count, open driver processes and contexts |

Establish a baseline before running the suite and compare after cleanup. Do not rely on a single snapshot; tracking trends over multiple runs helps uncover gradual leaks.

## 15. Common Design Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Opening resources in setup without running teardown on failure | Handles or processes are left behind | Use context managers, `try-with-resources`, or `yield` fixtures |
| A test closes a shared resource | Other tests fail randomly | Define ownership and separate borrowed resources from the owner |
| Sharing one connection across multiple tests | Transaction and session states conflict | Borrow dedicated connections from the pool |
| No timeouts on sockets or `Future`s | Tests hang and tie up workers | Apply per-operation timeouts |
| Shutting down an executor before tasks finish | Tasks are interrupted or abandoned | Stop accepting tasks, wait for completion, then force shutdown |
| Using fixed ports | Parallel tests contend for ports | Bind port `0` and read the assigned port |
| Writing to a shared output file | Content is overwritten or interleaved | Dedicated files per Run ID/test ID |
| Cleanup runs only on PASS | Resource leaks after FAIL/CANCELLED | Run teardown across all outcomes |
| Swallowing exceptions in cleanup | Leftover resources go unnoticed | Record cleanup failures and preserve primary error |
| Sharing mutable fixtures at session scope | Tests depend on execution order | Use immutable data or per-test fixtures |
| Closing the pool after every test even though it belongs to the suite | Subsequent tests cannot acquire connections | Close borrowed connections; owner closes pool at end of scope |

## 16. Example: Socket Server Fixture for Integration Tests

Suppose a test needs a local TCP server to verify a client sends a request and receives a response. The fixture owns the listener; each test creates its own client; the accepted socket is closed inside the test; the listener is closed when the fixture ends.

~~~java
final class LocalEchoServer implements AutoCloseable {
    private final ServerSocket server;

    LocalEchoServer() throws IOException {
        ServerSocket candidate = new ServerSocket();

        try {
            candidate.bind(new InetSocketAddress(
                InetAddress.getLoopbackAddress(), 0
            ));
            candidate.setSoTimeout(2_000);
            this.server = candidate;
        } catch (IOException failure) {
            try {
                candidate.close();
            } catch (IOException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    int port() {
        return server.getLocalPort();
    }

    Socket accept() throws IOException {
        return server.accept();
    }

    @Override
    public void close() throws IOException {
        server.close();
    }
}
~~~

Test using the fixture:

~~~java
@Test
void connectsToLocalServer() throws Exception {
    try (var fixture = new LocalEchoServer();
         var client = new Socket()) {

        client.connect(
            new InetSocketAddress(
                InetAddress.getLoopbackAddress(),
                fixture.port()
            ),
            2_000
        );

        try (var accepted = fixture.accept()) {
            assertTrue(client.isConnected());
            assertTrue(accepted.isConnected());
        }
    }
}
~~~

This example focuses on ownership and closing the listener, client, and accepted socket. If the server needs to handle multiple requests or run on its own thread, the fixture must also manage the executor, tasks, timeouts, and shutdown in dependency order.

## 17. Fixture and Resource Management Checklist

~~~markdown
# Fixture and resource lifecycle checklist

## Ownership and scope
- [ ] Every resource has a clear owner
- [ ] Fixture scope matches usage lifecycle
- [ ] Shared resources have a thread-safe contract
- [ ] Tests only close resources they own or borrowed

## Acquisition and usage
- [ ] Resources are opened just before needed
- [ ] Timeouts and configuration are explicitly set
- [ ] Cleanup is registered immediately after acquisition
- [ ] Files, sockets, connections, and executors have appropriate IDs or traceability logs

## Teardown
- [ ] Teardown runs on PASS, FAIL, setup failure, and CANCELLED
- [ ] Resources are closed in reverse dependency order
- [ ] Connections are returned to the pool
- [ ] Thread pools stop accepting tasks and terminate within deadlines
- [ ] Processes, sockets, and temporary files are verified released

## Parallelism and diagnostics
- [ ] Mutable state is not shared unintentionally
- [ ] Data and files are isolated per test/run/worker
- [ ] Wait operations have timeouts and cancellation
- [ ] Resource leaks are tracked via metrics or inventory
- [ ] Cleanup failures are recorded, never swallowed
~~~

The checklist should be adapted to the language, framework, and resource types. For framework-managed resources, understand at which scope the framework closes them to avoid double-closing or closing under the wrong owner.

## 18. Maintaining Resource Management Quality in CI/CD

Resource lifecycles should be checked periodically in CI, especially when suites run in parallel or rely on multiple integration services.

Track:

- Number of resources opened, closed, and remaining after each Run ID.
- Teardown duration and cleanup success rate.
- Connection pool exhaustion and connection wait times.
- Thread counts before and after the suite.
- Sockets and processes remaining after the pipeline ends.
- Orphaned temporary files or containers.
- Number of tests timing out during teardown.
- Number of errors caused by prematurely closed resources or improper scope sharing.

When adding a new fixture, review both setup and teardown. When changing scope from `function` to `session`, re-evaluate thread safety, mutable state, and failure handling. When adding parallel workers, verify shared resources can handle the load and are not closed before the last worker finishes.

A suite should only be considered cleanly torn down when scoped resources have been released or retained under a policy with an owner and expiration. Test results and cleanup results should be reported separately so operators know whether a failure stems from product behavior or test resource lifecycles.

## 19. Principles to Maintain

Managing files, sockets, thread pools, and connections centers on ownership, scope, and lifecycle order. Wherever a resource is created, an owner must release it there; resources borrowed from a pool must be returned; shared resources should be shared only with a thread-safe contract and controlled state.

Fixtures should register cleanup immediately after acquisition, rely on the language's automatic lifecycle mechanisms, set timeouts on waiting operations, and handle setup failures, assertion failures, and cancellations alike. With multiple dependencies, initialize from foundational layers upward and tear down in reverse order. Cleanup must record errors rather than ignoring them silently.

The chain of control must be maintained from **fixture setup → acquire resource → initialize → use → quiesce → close/return/shutdown → verify → report**. When this chain is explicit and consistently applied, the test suite suffers fewer resource leaks, runs more reliably in parallel, and becomes easier to investigate when a test fails.
