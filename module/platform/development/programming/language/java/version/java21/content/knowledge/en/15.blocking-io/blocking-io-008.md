# Closing streams, sockets, connections, and resources when tasks fail

When a task performs blocking I/O, resources such as streams, sockets, channels, or database connections must be closed even if the task throws an exception, times out, or is canceled. In Java 21, the default approach should be *try-with-resources* with `AutoCloseable`/`Closeable`, paired with clear resource ownership rules. When a task terminates due to an error, try-with-resources invokes `close()` on all successfully opened resources; if closing also fails, the closing exception is preserved as a suppressed exception.

Virtual threads do not replace resource management rules. They help serve many tasks waiting on I/O, yet each task must still release its sockets, streams, connections, and external resources. An application capable of spawning vast numbers of virtual threads without closing resources properly can still exhaust connection pools, file descriptors, or sockets.

## 1. Identifying resource ownership

Before writing `close()`, determine which component is responsible for ending the resource's lifecycle. A simple rule is: the component that creates or receives ownership of a resource is responsible for closing it; a component that merely borrows a resource should not close it unilaterally unless the API contract transfers ownership.

| Situation | Closing responsibility |
|---|---|
| Method opens a file stream and uses it internally | Method closes the stream before returning |
| Task creates a socket to call a service | Task closes the socket on every exit path |
| Method receives a stream from caller and reads only part of it | Caller typically retains ownership; method does not close unless specified by contract |
| Method returns a newly opened stream to caller | Ownership transfers to caller; caller must close |
| Framework manages transactions/connections | Let framework close per transaction lifecycle; do not close resources borrowed from framework |
| Acquiring a JDBC connection from `DataSource` | Code calling `getConnection()` closes the connection via try-with-resources; with pools, `close()` typically returns it to the pool |

Ownership should be reflected in APIs and method documentation. Avoid having two components both believe they are the owner, as premature closing can sever another task's connection. Also avoid leaving no component responsible for closing, as resources will leak when tasks fail.

## 2. Using try-with-resources instead of manual close

A resource can be used in try-with-resources if it implements `AutoCloseable`. `Closeable` extends `AutoCloseable` and is used for many I/O resources.

```java
static String readFirstLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path, UTF_8)) {
        return reader.readLine();
    }
}
```

When the method returns normally, `reader.close()` is called. If `readLine()` throws `IOException`, `close()` is still invoked before the exception propagates outward. If `close()` also throws an exception, the read exception remains the primary exception and the close exception is attached to the suppressed list.

When opening multiple resources, declare them in the same try-with-resources statement:

```java
static void copy(Path source, Path target) throws IOException {
    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(target)) {
        input.transferTo(output);
    }
}
```

Resources are closed in reverse order of declaration: `output` closes first, then `input`. If initializing the second resource fails, the already-opened first resource is still closed. This is why declaring resources in the header is preferred over opening resources individually and nesting multiple `finally` blocks manually.

For an already-initialized, effectively final resource variable, Java also allows referencing it in try-with-resources:

```java
InputStream input = Files.newInputStream(path);

try (input) {
    return input.readAllBytes();
}
```

After this block, `input` is closed and must not be used further. In new code, declaring resources directly in the header usually clarifies ownership scope better.

## 3. Primary exceptions and suppressed exceptions

Try-with-resources distinguishes exceptions from the `try` body from exceptions thrown while closing resources:

- If the `try` body fails, that exception is thrown; errors from `close()` are added to `getSuppressed()`.
- If the `try` body succeeds but `close()` fails, the closing exception is thrown.
- If multiple resources fail when closing, closing exceptions are recorded in closing order.

Example inspecting suppressed exceptions:

```java
try (InputStream input = openInput()) {
    process(input); // May throw IOException
} catch (IOException failure) {
    System.err.println("Primary error: " + failure);

    for (Throwable suppressed : failure.getSuppressed()) {
        System.err.println("Error while closing resource: " + suppressed);
    }

    throw failure;
}
```

Do not casually ignore exceptions from `close()`. For instance, if writing a file fails and flushing/closing also fails, the close error may carry critical details about unwritten data. When logging exceptions, log the full stack trace of the primary exception; standard loggers print suppressed exceptions alongside that stack trace.

Do not manually call `close()` in `finally` when already using try-with-resources. Manually closing in both the `try` body and `finally` can cause double-closing, mask original exceptions, or make it unclear which resources remain valid.

## 4. Closing streams and wrappers properly

Wrappers such as `BufferedInputStream`, `BufferedReader`, `InputStreamReader`, and `DataInputStream` generally own the stream passed into their constructor. Closing the wrapper invokes close on the underlying stream.

```java
static String readText(Path path) throws IOException {
    try (InputStream input = Files.newInputStream(path);
         Reader decoder = new InputStreamReader(input, UTF_8);
         BufferedReader reader = new BufferedReader(decoder)) {
        return reader.lines().collect(Collectors.joining("\n"));
    }
}
```

In this example, resources close in the order `reader`, `decoder`, `input`. Closing the wrapper closes the underlying resource; subsequent closes are redundant closes along the same resource chain. This pattern explicitly shows each wrapper's lifecycle, though in real code you can declare the outermost wrapper as the primary resource if it owns the entire chain.

```java
static String readText(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path, UTF_8)) {
        return reader.lines().collect(Collectors.joining("\n"));
    }
}
```

Avoid closing a stream while another task is still using it. If multiple tasks share reading from a resource, design explicit ownership and synchronization; do not use `close()` in one task to release a resource that another task still considers valid.

## 5. Closing sockets when communication fails

Sockets generally need to be closed when connection fails, reads/writes error, timeouts occur, or tasks are canceled. Closing a `Socket` closes the connection and associated streams; blocked I/O operations waiting on the socket may wake up with an exception.

```java
static String request(String host, int port, String message) throws IOException {
    try (Socket socket = new Socket()) {
        socket.connect(new InetSocketAddress(host, port), 3_000);
        socket.setSoTimeout(5_000);

        BufferedReader reader = new BufferedReader(
                new InputStreamReader(socket.getInputStream(), UTF_8));
        BufferedWriter writer = new BufferedWriter(
                new OutputStreamWriter(socket.getOutputStream(), UTF_8));

        writer.write(message);
        writer.newLine();
        writer.flush();

        return reader.readLine();
    }
}
```

The socket is declared as the owned resource. If `connect`, writing, or reading throws an exception, the try block still closes the socket. Closing the socket also closes its streams and releases the socket descriptor. `setSoTimeout` bounds read wait time; it is not a timeout for all operations such as DNS lookup or connection establishment, so `connect` takes a separate timeout.

If using `SocketChannel`, `ServerSocketChannel`, or `DatagramChannel`, these channels implement `Channel`/`AutoCloseable` and should be closed via try-with-resources. For `InterruptibleChannel`, interrupting a thread waiting on I/O can close the channel and terminate the operation with `ClosedByInterruptException`.

Do not catch `IOException` and continue using the socket as if the connection were still healthy. After an I/O error, protocol state and connection state may be out of sync; closing the socket and creating a new connection is usually safer if business logic permits retries.

## 6. JDBC Connection, Statement, and ResultSet

With JDBC, `Connection`, `Statement`, and `ResultSet` can all be used in try-with-resources. Close `ResultSet` and `Statement` in the narrowest possible scope; close the connection last.

```java
static List<String> findNames(DataSource dataSource) throws SQLException {
    String sql = "select name from customer where active = ?";
    List<String> names = new ArrayList<>();

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setBoolean(1, true);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                names.add(resultSet.getString("name"));
            }
        }
    }

    return names;
}
```

When `ResultSet` or the statement fails, opened resources are still closed. When acquiring connections from a pool, `connection.close()` typically returns the connection to the pool rather than immediately closing the physical socket. This remains a mandatory operation so the pool can reuse the connection and release the lease for other tasks.

If a connection is provided by a transaction-managing framework, do not close it inside a helper method. Follow the framework's contract; closing a connection managed by a transaction manager can break the transaction or deprive other tasks of the resource.

### Rolling back when a transaction fails

Try-with-resources guarantees the connection is closed, but closing a connection does not replace a business rollback decision. For explicit transactions, roll back when work or commit fails:

```java
static void transfer(DataSource dataSource,
                     long fromId, long toId, BigDecimal amount)
        throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            debit(connection, fromId, amount);
            credit(connection, toId, amount);
            connection.commit();
        } catch (SQLException | RuntimeException | Error failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }

            throw failure;
        }
    }
}
```

If rollback fails, the rollback error is added to the original exception so the root cause is not hidden. Afterward, try-with-resources closes the connection. If `close()` also fails, Java automatically adds the close exception to the suppressed list of the thrown exception.

This example illustrates method-owned transactions. In applications using a transaction manager or framework like Spring, let the framework manage commit/rollback and connection lifecycles instead of mixing the two mechanisms.

## 7. Tasks failing, timing out, or getting canceled

A task may terminate because:

- The task body throws an exception.
- An I/O operation times out.
- The caller invokes `Future.cancel(true)` to request interrupting the running task.
- The executor is stopped or the application shuts down.

If a resource is opened inside the task via try-with-resources, when control exits the `try` block due to an exception or interruption, the resource is closed. However, sending an interrupt does not guarantee every I/O API or external library terminates immediately. Both the task and the API in use must have an appropriate cancellation contract.

Example with a virtual thread performing socket I/O:

```java
static String readFromServer(String host, int port)
        throws IOException {
    try (Socket socket = new Socket()) {
        socket.connect(new InetSocketAddress(host, port), 3_000);
        socket.setSoTimeout(10_000);

        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(socket.getInputStream(), UTF_8))) {
            return reader.readLine();
        }
    }
}

static String loadWithTimeout(String host, int port)
        throws InterruptedException, ExecutionException, TimeoutException {

    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        Future<String> result = executor.submit(() -> readFromServer(host, port));

        try {
            return result.get(5, TimeUnit.SECONDS);
        } catch (TimeoutException timeout) {
            result.cancel(true);
            throw timeout;
        }
    }
}
```

In Java 21, a virtual thread interrupted while blocked in `java.net` socket I/O is woken up and the associated socket is closed; the task exits the read operation and try-with-resources completes cleanup. This is supported behavior of the socket APIs with virtual threads, not a promise that any arbitrary `InputStream` or I/O library can be aborted by interrupt.

With `SocketChannel` and `InterruptibleChannel`, interrupts can also close the waiting channel and terminate the operation. For non-interruptible APIs, rely on the API's own timeouts or design a cancellation path authorized to close the resource externally. Closing a socket/channel from another task is safe only when that task holds ownership or a clearly designed cancellation handle.

`Future.cancel(true)` only submits a cancellation request via interrupt; it does not prove that the task has finished and resources are closed by the time the call returns. If you must verify cleanup completes before proceeding, use a separate completion signal or wait until the task actually finishes. Never hold a shared resource and close it from the caller if another task still owns it.

`ExecutorService.close()` performs an orderly shutdown and waits for tasks to finish; it does not automatically close sockets or streams owned by tasks and does not replace cancellation requests. If a task is stuck in an API unresponsive to interrupts, closing the executor may block for a long time. Thus, timeouts and resource-release paths must be designed at the task/I/O level, not solely at the executor level.

## 8. Do not swallow InterruptedException

Many blocking operations throw `InterruptedException` to signal that a task should stop. When catching this exception, typically propagate it to the caller or restore interrupt status if propagation is not possible:

```java
static void waitForWork() {
    try {
        Thread.sleep(1_000);
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        return;
    }
}
```

Do not catch and ignore `InterruptedException` and keep running as if nothing happened. If an interrupt is swallowed, task cancellation mechanisms can lose effectiveness and resources stay held longer than expected. Try-with-resources still closes resources when the method exits; however, if code catches an interrupt and fails to exit, resources remain open.

## 9. Placing timeouts at the right layer

An overall request timeout does not automatically bound every sub-operation. Set appropriate timeouts at each API and enforce an overall deadline:

| Resource/operation | Commonly used bounding mechanism |
|---|---|
| Establishing TCP connection | `Socket.connect(address, timeout)` |
| Reading from `Socket` | `Socket.setSoTimeout(timeout)` |
| HTTP request | `HttpRequest.Builder.timeout(Duration)` |
| Waiting for task result | `Future.get(timeout, unit)` |
| JDBC query | `Statement.setQueryTimeout(seconds)`; exact effect depends on driver |
| Waiting for connection from pool | Connection pool acquisition timeout setting |
| Waiting for lock or semaphore | `tryLock(timeout, unit)` / `tryAcquire(timeout, unit)` APIs |

A timeout at the caller does not necessarily stop the underlying operation. For example, `Future.get(timeout)` throws `TimeoutException` when time expires, yet the task keeps running unless the caller requests cancellation. Even if canceled by interrupt, the task still needs an interrupt-responsive API or a proper resource-closing path.

For JDBC, `Statement.setQueryTimeout` is a request to the driver; verify driver and database behavior. Do not assume canceling a statement immediately rolls back the transaction or closes the connection. The application must still handle rollback and close resources according to ownership.

## 10. Common resource management errors

| Error | Consequence | Resolution |
|---|---|---|
| Opening stream/socket and returning or throwing before close | File descriptor/socket leak | Declare resource in try-with-resources |
| Closing resource only on the success branch | Failed tasks leave resources open | Use one ownership scope covering all exit paths |
| Closing a framework-managed connection | Disrupts transaction or other tasks | Follow the framework's ownership contract |
| Catching exception and ignoring close error | Loses critical write/flush/cleanup failure info | Preserve primary exception and log suppressed exceptions |
| Calling `Future.cancel(true)` alone and assuming task stopped | Resources may stay open if task/API ignores interrupts | Use timeouts, interruptible APIs, and cleanup confirmation signals |
| Using caller timeout without canceling task | Task keeps running and holding resources | Design deadlines, cancellation, and cleanup at the task level |
| Not rolling back transaction on operation failure | Data may remain in an unintended state | Explicitly roll back or let the transaction manager handle it |
| Sharing one stream/socket across tasks without clear ownership | One task may close another task's resource | Give each task its own resource or use a clearly designed sharing mechanism |

## 11. Verification steps when a task fails

When investigating resource leaks or closing errors after a task failure, proceed in order:

1. Identify which task opened the resource and which component is responsible for closing it.
2. Check all exit paths: normal return, exception, timeout, interrupt, and cancellation.
3. Place the resource in try-with-resources as close to creation as possible.
4. Check whether wrapper resources close underlying resources to avoid premature closing or omissions.
5. Inspect the primary exception and `getSuppressed()` to detect errors during closing.
6. For sockets/channels, verify whether the API responds to interrupts or needs explicit close/timeouts.
7. For JDBC, verify statement/result set/connection closure and contract-compliant commit/rollback.
8. Monitor borrowed connections, socket/file descriptors, timeouts, and task completion times under realistic load.

## 12. Principles to apply

- Use try-with-resources for all finite-lifetime resources implementing `AutoCloseable`.
- Close resources at the rightful owner; do not close borrowed resources unless the contract transfers ownership.
- Scope resources as tightly as possible and close them in reverse order of opening.
- Do not ignore suppressed exceptions; they may indicate critical flush or cleanup failures.
- For sockets and channels, combine try-with-resources, timeouts, and API-appropriate cancellation.
- For tasks using virtual threads, do not assume every I/O operation is interruptible; verify specific API behavior.
- For JDBC, close connections back to the pool and roll back failed transactions according to the transaction owner.
- Do not treat `Future.cancel(true)` as proof that cleanup has completed.

## Official references

- [Oracle Java SE 21 — The try-with-resources Statement](https://docs.oracle.com/javase/tutorial/essential/exceptions/tryResourceClose.html)
- [Java SE 21 API — AutoCloseable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/AutoCloseable.html)
- [Java SE 21 API — Socket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/Socket.html)
- [Java SE 21 API — InterruptibleChannel](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/InterruptibleChannel.html)
- [Java SE 21 API — Connection](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html)
- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
