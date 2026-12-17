# Releasing Connections, Threads, and Files Before JVM Exit

## Lesson Objectives

A Java application may finish its business processing yet leave database connections, sockets, files, or worker threads open. Consequences can include incomplete data writes, unfinished transactions, service ports still bound, a process that fails to exit, or resources held longer than intended.

The JVM provides garbage collection and shutdown mechanisms, but neither replaces application-level resource lifecycle management. Resources must be released by their owner, in an order matching their dependencies, and within a bounded timeframe.

After this lesson, you will be able to:

- Distinguish the lifecycle of Java objects from the lifecycle of files, sockets, connections, and threads.
- Use `try-with-resources` to close resources deterministically.
- Manage transactions, JDBC connections, streams, sockets, and executors.
- Design an ordered shutdown sequence: stop accepting work, finish or cancel in-flight work, then close resources.
- Use shutdown hooks as a fallback mechanism and understand their limitations.
- Investigate processes that fail to exit or exit before work finishes using thread dumps and JDK tools.

## 1. Why Must Resources Be Released Explicitly?

Java objects can be reclaimed by the garbage collector when no longer reachable. However, an object may represent resources residing outside the heap, such as file descriptors, sockets, native buffers, or database sessions. Reclaiming the Java object's memory does not mean the external resource is closed at the right time.

For example, a `FileInputStream` holds an OS-allocated file descriptor. A `Socket` holds network connection resources. A JDBC `Connection` may hold a session or a lease from a connection pool. An `ExecutorService` owns worker threads and a task queue. If you merely drop Java references and wait for GC, the resource closing time is non-deterministic.

| Resource | What must be released | Risk if forgotten |
|---|---|---|
| File input/output streams, readers, writers | File handles and associated buffers | Exhausted file descriptors, unflushed data, locked or incomplete files |
| Sockets and network streams | Socket handles, connections, and buffers | Hung connections, exhausted ports/handles, peer never receives close signal |
| JDBC connections | Connection or pool lease | Pool exhaustion, other requests blocked, open transactions |
| Statements and ResultSets | Cursors and query resources | Held cursors, memory, or database-side resources |
| Executors and schedulers | Worker threads, queues, and periodic tasks | JVM fails to exit, tasks keep running, or queues grow |
| Server sockets / servers | Listening port and acceptor threads | Unable to rebind port or still accepting requests while stopping |

**Rule:** the component creating or taking ownership of a resource must define who is responsible for closing it, when it is closed, and what happens if closing fails.

## 2. Managing Resources with try-with-resources

### 2.1. AutoCloseable and Closeable

Java defines `AutoCloseable` with a `close()` method. Classes implementing this interface can be used in a `try-with-resources` statement. `Closeable` extends `AutoCloseable` and is commonly used for I/O resources; `Closeable.close()` declares `IOException`.

Common classes supporting `AutoCloseable`:

- `InputStream`, `OutputStream`, `Reader`, `Writer`, and their subclasses.
- `Socket` and `ServerSocket`.
- JDBC `Connection`, `Statement`, and `ResultSet`.
- `Scanner` and several other APIs holding closeable resources.

### 2.2. try-with-resources Syntax

Example reading a file:

```java
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReadFile {
    public static void main(String[] args) throws Exception {
        Path path = Path.of("config.txt");

        try (BufferedReader reader = Files.newBufferedReader(path)) {
            String line;
            while ((line = reader.readLine()) != null) {
                System.out.println(line);
            }
        }
    }
}
```

Upon leaving the block, `reader.close()` is invoked automatically, even if the `try` body exits via an exception or `return`. This avoids many common bugs when manually writing `close()` inside `finally`.

Since Java 9, a previously initialized resource variable that is final or effectively final can also be referenced in the resource header:

```java
var reader = Files.newBufferedReader(Path.of("config.txt"));
try (reader) {
    System.out.println(reader.readLine());
}
```

Once `try-with-resources` finishes, the resource is closed. Do not continue using that variable as an open stream.

### 2.3. Closing Multiple Resources in Reverse Order

Multiple resources can be declared in the same statement. Java closes them in reverse order of initialization:

```java
try (var input = Files.newInputStream(Path.of("input.txt"));
     var reader = new java.io.BufferedReader(
             new java.io.InputStreamReader(input))) {
    System.out.println(reader.readLine());
}
```

In this example, `reader` is closed first, followed by `input`. This is the logical order because the reader depends on the underlying stream. When wrapping nested resources, declare the underlying resource first and wrappers/dependents afterward so closing happens in the right order.

If the `try` body throws an exception and `close()` also throws an exception, the exception from the `try` body is kept as the primary exception; exceptions thrown during closing are attached as *suppressed exceptions*. You can read them via `Throwable.getSuppressed()`.

```java
try (var resource = openResource()) {
    performWork(resource);
} catch (Exception e) {
    System.err.println("Operation failed: " + e);
    for (Throwable suppressed : e.getSuppressed()) {
        System.err.println("Close also failed: " + suppressed);
    }
}
```

This matters when diagnosing I/O errors: inspect both the primary cause and any suppressed resource-closing failures.

## 3. Closing Files and Streams Properly

### 3.1. Writers Need to Be Flushed and Closed

Writers may buffer data in memory before writing to a file. `flush()` asks to push buffered data to the underlying layer; `close()` releases resources and typically flushes before closing.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class WriteFile {
    public static void main(String[] args) throws Exception {
        Path path = Path.of("result.txt");

        try (var writer = Files.newBufferedWriter(
                path,
                StandardOpenOption.CREATE,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE)) {
            writer.write("Runtime report");
            writer.newLine();
            writer.write("Completed");
        }
    }
}
```

When the block exits normally, the writer is closed and its buffer is flushed. If storage-level durability is required, flushing at the Java layer does not necessarily mean data has been physically synced to the storage device. Durability requirements must be evaluated against the API, filesystem, and storage protocol.

### 3.2. Do Not Use finalize or GC as a File-Closing Mechanism

Do not rely on `finalize()` or garbage collection to close streams. GC timing is non-deterministic; finalization has been deprecated and may be removed in future releases. `Cleaner` is also not a tool for deterministic resource closure: cleanup actions can run late and are not guaranteed to execute before the process terminates.

Use `try-with-resources` for resources whose lifecycle is tied to an operation or block. For longer-lived resources, assign an explicit lifecycle owner and call `close()` when that owner stops.

## 4. Releasing JDBC Connections and Transactions

### 4.1. Closing ResultSet, Statement, and Connection

JDBC provides classes supporting `AutoCloseable`. When a query finishes, close `ResultSet`, `Statement`, and `Connection` using `try-with-resources`:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public class JdbcReadExample {
    public static void main(String[] args) throws Exception {
        String url = "jdbc:postgresql://localhost:5432/app";
        String sql = "select id, email from customer where active = ?";

        try (Connection connection = DriverManager.getConnection(
                     url, "app_user", "replace-with-secret-from-config");
             PreparedStatement statement = connection.prepareStatement(sql)) {

            statement.setBoolean(1, true);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong("id")
                            + " " + rows.getString("email"));
                }
            }
        }
    }
}
```

Connection details in the example only illustrate parameter positions; real applications should retrieve credentials from a secret manager or secure configuration rather than hardcoding passwords in source code.

`ResultSet` is closed before `PreparedStatement`, and then `Connection`. When using a connection pool, calling `Connection.close()` usually returns the connection to the pool for reuse rather than closing the physical database socket. Therefore, you must still close connections on every execution path to return the lease to the pool.

### 4.2. Transactions Must Have an Explicit Outcome

Closing a connection does not replace committing or rolling back. For application-managed transactions, commit on success and roll back on failure:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        updateAccount(connection, fromId, -amount);
        updateAccount(connection, toId, amount);
        connection.commit();
    } catch (Exception e) {
        try {
            connection.rollback();
        } catch (Exception rollbackError) {
            e.addSuppressed(rollbackError);
        }
        throw e;
    }
}
```

In systems with a transaction manager or framework managing transactions, let that component control commit/rollback. Do not manually alter `autoCommit` or close a connection owned by a transaction manager.

When a connection returns to the pool, transaction and session state must be reset according to the pool/driver contract. Closing in the proper owner lets the pool reuse connections safely and prevents pool exhaustion.

## 5. Closing Sockets and Network Connections

Sockets represent stateful network connections. When communication finishes, end the application-level protocol if applicable, then close streams and sockets.

Example server handling a single connection:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class OneClientServer {
    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(9090)) {
            try (Socket client = server.accept();
                 var reader = new BufferedReader(new InputStreamReader(
                         client.getInputStream(), StandardCharsets.UTF_8))) {
                System.out.println("Received: " + reader.readLine());
            }
        }
    }
}
```

When the client block exits, the reader and socket are closed; then the server socket is closed. Closing a socket generally releases OS-managed network resources and causes related I/O operations to terminate per API semantics.

In protocols that distinguish end-of-send from full close, `shutdownOutput()` can signal that the application will send no more data while continuing to receive responses. Use half-close only when the protocol requires it; the socket must still be closed afterward.

For real servers, do not rely solely on `ServerSocket.close()` to finish all in-flight requests. Stop accepting new connections, decide whether to handle or reject incoming requests, wait for running requests within a time limit, and close client sockets according to shutdown policy. Set appropriate read timeouts or deadlines so workers do not block forever when a peer stops sending data.

## 6. Stopping Threads and Executors in a Controlled Manner

### 6.1. Do Not Leave Workers Running

Non-daemon workers can keep the JVM alive after `main` finishes. If a worker waits on a queue or runs a scheduler forever, the process will not exit on its own. Workers need a stop signal, interrupt handling, and an explicit exit point.

```java
Runnable workerTask = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            Job job = queue.take();
            process(job);
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    } finally {
        releaseWorkerState();
    }
};
```

`BlockingQueue.take()` responds to interrupts with `InterruptedException`. Upon catching the exception, the worker restores its interrupt status and exits the loop. `finally` is where worker-local state is released, while shared resources should be closed by the shared owner after workers terminate.

### 6.2. Two-Phase Executor Shutdown

With `ExecutorService`, the standard pattern is:

1. Call `shutdown()` to reject new tasks and allow accepted tasks to complete.
2. Wait via `awaitTermination(timeout, unit)` for a finite duration.
3. If the timeout expires, call `shutdownNow()` to interrupt running workers and retrieve unstarted tasks.
4. Wait an additional brief period if needed and report tasks that failed to stop.

Example:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopExecutor(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`shutdownNow()` does not forcibly kill Java code. It primarily sends interrupts to workers and returns unstarted tasks. If a task ignores interrupts or is stuck in an unresponsive operation, the executor may not terminate on time. Tasks should enforce I/O timeouts and check interrupts at work boundaries.

On JDK 21, `ExecutorService` can be used in `try-with-resources`; when the block exits, `close()` performs shutdown and waits for tasks to finish per the API contract. If you need application-specific shutdown timeouts, explicit management as shown above lets you configure timeouts and handle non-stopping tasks.

## 7. Application Shutdown Ordering

When components depend on one another, closing order matters. For example, workers need the database to finish requests; closing the database pool first can cause workers to fail mid-request. An orderly shutdown sequence typically follows this flow:

1. Transition the application to a **stopping** state so it stops accepting new work.
2. Stop listeners or server sockets to block new connections.
3. Wait for in-flight requests or running tasks to finish within the allowed window.
4. Cancel or interrupt unfinished work according to policy.
5. Stop schedulers, consumers, and executors.
6. Close clients, connection pools, database sessions, sockets, and shared resources after workers no longer need them.
7. Flush/close writers, log appenders, and files; record final status.
8. Return from the coordinating thread so the JVM completes shutdown.

```mermaid
flowchart TD
    A["Receive shutdown request"] --> B["Mark stopping / reject new requests"]
    B --> C["Stop listeners and accepting connections"]
    C --> D["Drain in-flight requests and tasks"]
    D --> E{"Finished within deadline?"}
    E -->|"No"| F["Cancel tasks / interrupt workers"]
    E -->|"Yes"| G["Stop schedulers and executors"]
    F --> G
    G --> H["Close DB pools, sockets, clients, and shared resources"]
    H --> I["Flush and close files / logs"]
    I --> J["Application exits"]
```

This is a reference sequence, not a rigid order for every application. Base your sequence on the actual dependency graph. For instance, logging must remain active while closing the database to record errors; therefore, log appenders are usually closed last. If a worker needs to send final results to a queue, the queue client must stay open until the worker finishes.

### 7.1. A Simple Shutdown Coordinator

The example below illustrates a component managing an executor. Real applications add servers, database pools, and clients to the same sequence following their dependency order.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class Application implements AutoCloseable {
    private final ExecutorService workers = Executors.newFixedThreadPool(4);
    private volatile boolean stopping;

    public void start() {
        workers.submit(this::runBackgroundWork);
    }

    private void runBackgroundWork() {
        while (!stopping && !Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }
    }

    @Override
    public void close() {
        stopping = true;
        workers.shutdown();
        try {
            if (!workers.awaitTermination(10, TimeUnit.SECONDS)) {
                workers.shutdownNow();
            }
        } catch (InterruptedException e) {
            workers.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    private void doOneUnitOfWork() {
        // Fetch and process one unit of work.
    }
}
```

Usage:

```java
public class Main {
    public static void main(String[] args) {
        try (Application app = new Application()) {
            app.start();
            runApplicationUntilStopRequested();
        }
    }
}
```

When the block exits, `close()` is invoked before `main` returns. In a server application, `runApplicationUntilStopRequested()` typically awaits a stop signal, while `close()` sequentially stops accepting requests, drains work, and closes shared resources.

The `close()` method should be idempotent if it can be called from multiple exit paths. Idempotent means calling it multiple times remains safe and does not corrupt state. When multiple components might trigger closure concurrently, synchronize or use an explicit lifecycle state to prevent duplicate closes and race conditions.

## 8. Shutdown Hooks: A Fallback Mechanism, Not the Primary Manager

The JVM lets you register a shutdown hook via `Runtime.addShutdownHook()`. Hooks run when the JVM starts an orderly shutdown—for example, when all non-daemon threads finish or the application calls `System.exit()`.

```java
public class HookExample {
    public static void main(String[] args) {
        Application app = new Application();
        app.start();

        Runtime.getRuntime().addShutdownHook(
                new Thread(app::close, "application-shutdown")
        );

        runApplicationUntilStopRequested();
        app.close();
    }
}
```

This example shows the hook calling the same `close()` method as the normal exit path. Because `close()` should be idempotent, invoking it from both the main path and the hook does not leave resources in a broken state. In real applications, avoid letting the hook and normal shutdown path contend while closing the same components concurrently.

Limitations to know:

- Multiple shutdown hooks can run concurrently; ordering among them is not guaranteed.
- A hook blocked indefinitely can prevent the JVM from finishing shutdown.
- Hooks do not run when `Runtime.halt()` is called.
- Hooks are not guaranteed to run on forced OS termination, power loss, or immediate container kills.
- Do not rely on hooks to finish long business transactions or replace durable checkpoints.

For services running in containers or process managers, the application typically receives a stop signal such as `SIGTERM` on Unix-like OSes. The runtime or framework can translate that signal into the application's shutdown flow. If the grace period expires before the process stops, the system may send a forced signal like `SIGKILL`, leaving no opportunity for Java cleanup.

## 9. Deadlines and Graceful Shutdown

Shutdown needs an overall deadline. If each component waits 30 seconds on its own, an application with 8 sequential components could take minutes to stop. Define one shared deadline and divide the time budget across stages.

For example, with a 30-second allowed stop window:

| Stage | Reference budget |
|---|---:|
| Stop accepting new requests | 2 seconds |
| Drain in-flight requests | 15 seconds |
| Stop workers and schedulers | 5 seconds |
| Close connection pools, clients, and files | 5 seconds |
| Buffer for logging and completion | 3 seconds |

This is only an illustrative allocation. Systems must pick durations based on SLAs, request processing times, orchestrator limits, and dependency behavior. As the deadline approaches, transition from graceful draining to cancellation/interruption per policy; avoid letting any component wait indefinitely.

Graceful shutdown means the application actively rejects new work, finishes in-flight work within a time limit, and then closes resources. It does not mean every task must finish at all costs. For requests exceeding the deadline, the system must decide to cancel, roll back, or save a checkpoint to resume later.

## 10. Diagnosing Leaked Resources or a JVM That Fails to Exit

### 10.1. JVM Keeps Running After the Application Was Expected to Exit

Common causes:

- Non-daemon worker still alive.
- Executor or scheduled executor not shut down.
- Server accept loop still running.
- A task waiting indefinitely on I/O, a queue, or a lock.
- A shutdown hook blocked or waiting on another component in the wrong order.

Take a thread dump:

```bash
jcmd <pid> Thread.print
```

Look for threads named pool, worker, scheduler, acceptor, or application-assigned names. Read stack traces to see whether they are processing, waiting on a queue, waiting on a socket, or blocked on a monitor. `WAITING` or `TIMED_WAITING` can be normal; identify the task and the thread's owner.

### 10.2. Connection Pool or File Descriptor Exhaustion

If requests start waiting for database connections, check whether connections are closed on every branch, whether transactions are running too long, and whether ResultSets/Statements are being held. For pools, active connection counts, idle counts, and borrow wait times are useful metrics.

If the OS reports file descriptor or socket exhaustion, check open file/socket counts, unclosed streams, connections in waiting states, and server/client lifecycles. A heap dump can help identify Java objects holding references to sockets or streams, alongside OS data and pool metrics.

### 10.3. Using Observability Tools

| Tool | Purpose |
|---|---|
| `jcmd <pid> Thread.print` | Inspect threads, stacks, and states when the JVM does not exit |
| `jcmd <pid> VM.command_line` | Inspect launch command and JVM options |
| `jcmd <pid> GC.heap_info` | Check heap health when object retention is suspected |
| Heap dumps and analyzers | Locate objects retaining references to streams, sockets, or pool components |
| Java Flight Recorder | Observe threads, locks, allocations, I/O, and runtime events over time |
| Connection pool metrics | Detect connections borrowed for too long or never returned |
| OS tools like `lsof` on Linux/macOS | Observe file descriptors and sockets held open by the process |

Choose tools based on symptoms. Thread dumps answer which threads keep the process alive; heap dumps reveal object retention; pool metrics show connection status; OS tools confirm open system resources. No single dump type replaces all others.

## 11. Misconceptions to Avoid

- **"GC will close files and sockets as soon as they are unused."** GC provides no deterministic resource release timing; call `close()`.
- **"`System.exit()` guarantees all data is saved."** It initiates orderly shutdown and runs hooks, but does not guarantee all business work finishes.
- **"Shutdown hooks always run."** Hooks do not run in every termination mode and can hang.
- **"Closing a JDBC connection always closes the physical connection."** With a pool, `close()` usually returns the lease to the pool.
- **"`shutdownNow()` kills workers immediately."** It requests stopping via interrupts; tasks must cooperate.
- **"Closing the server socket is enough to stop a server."** In-flight requests, workers, and client sockets must also be handled.
- **"Flush means data is durable on the storage device."** Java-level flush does not necessarily guarantee storage-level durability.
- **"Daemon threads clean up by themselves before the JVM exits."** The JVM does not wait for daemons to finish cleanup.

## 12. Hands-On Exercise: Controlling Resource Lifecycles

Create a test program using files, an executor, and sockets or a JDBC test database. You can start with files and an executor so no external service is needed.

1. Open a file with `Files.newBufferedReader()` inside `try-with-resources`. Throw an exception inside the block and verify the resource still closes.
2. Write a file with `Files.newBufferedWriter()`. Compare using `try-with-resources` against forgetting `close()` in a test program.
3. Create an `ExecutorService`, submit a worker waiting on a queue, and observe that the JVM does not exit while the non-daemon worker is alive.
4. Call `shutdown()`, wait with `awaitTermination()`, and verify the process exits.
5. Modify the worker to respond to interrupts. Try a short timeout and call `shutdownNow()`; verify whether the task exits.
6. Register a shutdown hook calling the application's same `close()` method. Test the normal exit path and observe log ordering.
7. In a sample server application, stop accepting new requests first, wait for current requests to finish, and only then close the database pool and logs.

Record the duration of each phase, the number of live workers, and open resources. A good shutdown should be explainable: which component receives the stop command, which waits, which resources are closed, and what happens when the deadline expires.

## Key Takeaways

Closing files, sockets, database connections, and executors is an explicit responsibility of the application. Use `try-with-resources` for narrowly scoped resources; use a lifecycle owner for long-lived resources. During shutdown, stop accepting new work, drain or cancel tasks within a deadline, stop workers, and then close dependencies in order. Shutdown hooks are only a fallback layer. GC and daemon threads do not ensure resources are flushed or closed on time. When the JVM does not exit, look for live non-daemon threads and executors; when resources are exhausted, combine thread dumps, heap dumps, pool metrics, and OS data to pinpoint the owner that failed to release them.
