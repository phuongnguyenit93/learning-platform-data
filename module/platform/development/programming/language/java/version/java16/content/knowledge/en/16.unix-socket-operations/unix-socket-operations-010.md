# Graceful Shutdown and Closing Resources When a Process Receives a Stop Signal

A server using Unix-domain sockets must shut down in order so it stops accepting new connections, gives in-flight requests a chance to complete, and safely closes channels along with the socket path. In Java, the portable way to react when the JVM begins shutting down is to register `Runtime.addShutdownHook()`. The hook coordinates stopping the server; it does not replace managing connection lifecycles within the application.

For `ServerSocketChannel` and `SocketChannel` using `StandardProtocolFamily.UNIX`, a graceful shutdown procedure typically consists of: marking the server as stopping, closing the server channel to unblock `accept()`, stopping submission of new tasks, waiting for workers to finish within a finite duration, and then closing still-active clients and releasing resources. The socket path is deleted only if the process bound and owns that path.

This lesson belongs to the **Socket Operations** chapter of the **JAVA_VERSION_JAVA16** module. Unix-domain socket channels have been an official API since Java 16 and continue to apply in modern Java. The content uses standard JVM shutdown hooks, executors, and NIO channels; it does not rely on internal signal handlers or experimental APIs.

## 1. What is graceful shutdown?

Graceful shutdown is the controlled termination of a service. The server stops accepting new work, finishes or drains in-progress work within a time limit, and then closes resources.

For a Unix-domain socket server, the main steps are:

1. Transition state to `stopping` so the accept loop stops taking new connections.
2. Close `ServerSocketChannel`; this operation causes a blocking `accept()` to terminate.
3. Stop accepting new tasks in `ExecutorService`.
4. Wait for in-flight connections to finish during the grace period.
5. If time expires, close open client channels and request workers to stop.
6. Delete the socket path created by this process's bind after the server channel has closed.

Diagram:

```mermaid
flowchart TD
    A["JVM receives shutdown request"] --> B["Shutdown hook runs"]
    B --> C["Set stopping = true"]
    C --> D["Close ServerSocketChannel"]
    D --> E["Stop accepting new tasks"]
    E --> F["Wait for workers during grace period"]
    F --> G{"Workers finished?"}
    G -->|Yes| H["Close remaining channels"]
    G -->|No| I["Close client channels"]
    I --> J["shutdownNow and bounded wait"]
    J --> H
    H --> K["Delete socket path owned by process"]
    K --> L["Shutdown complete"]
```

Graceful shutdown does not guarantee every request succeeds. It provides a finite window to complete work and a controlled termination path if a peer or worker is unresponsive.

## 2. JVM shutdown hooks and stop signals

Register a hook using the standard API:

```java
Thread hook = new Thread(() -> {
    System.out.println("JVM is shutting down");
}, "application-shutdown");

Runtime.getRuntime().addShutdownHook(hook);
```

The JVM runs shutdown hooks when beginning a normal shutdown sequence, such as when the process receives a termination request like `SIGTERM`, a user presses Ctrl+C in a terminal, or the application calls `System.exit()`.

Limitations to understand:

- `SIGKILL` cannot be caught or handled by a shutdown hook.
- `Runtime.halt()` bypasses shutdown hooks.
- JVM crashes, power loss, or sudden OS halts do not guarantee hooks run.
- Multiple shutdown hooks can run concurrently; do not rely on ordering between hooks.
- Hooks should have a finite wait duration and never wait indefinitely on an external service.

Do not use `sun.misc.Signal` or internal APIs to install custom signal handlers for `SIGTERM`. Those are not portable interfaces guaranteed by Java SE. Let the JVM handle OS shutdown requests and use `Runtime.addShutdownHook()` to clean up resources.

## 3. Why close ServerSocketChannel on shutdown?

A server typically waits for new connections at:

```java
try (SocketChannel client = server.accept()) {
    handle(client);
}
```

In blocking mode, `accept()` can wait indefinitely if no new client arrives. Merely setting a `running = false` flag does not wake the thread waiting inside `accept()`.

Closing `ServerSocketChannel` from the shutdown hook terminates the blocking I/O operation on that channel with a channel-closed exception. The server must recognize this case as normal shutdown to exit the loop, rather than logging it as a service failure.

Handling pattern:

```java
while (!stopping.get()) {
    try {
        SocketChannel client = server.accept();
        // Dispatch client for processing if server is not stopping.
    } catch (ClosedChannelException e) {
        if (stopping.get()) {
            break;
        }
        throw e;
    }
}
```

`ClosedChannelException` while the server is stopping is the expected exit path. If the channel closes when the server is not in the stopping state, the error should be handled as an I/O failure.

## 4. Server pattern with a shutdown hook and worker pool

The following example uses a blocking Unix-domain socket server, a fixed worker pool, and a set of active client channels. The workers demonstrate a simple echo protocol; in a real application, replace the byte-handling logic with your service's parser/frame protocol.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.ClosedChannelException;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class UnixSocketServer {
    private final Path socketPath;
    private final ServerSocketChannel server;
    private final ExecutorService workers =
            Executors.newFixedThreadPool(8);
    private final Set<SocketChannel> clients =
            ConcurrentHashMap.newKeySet();
    private final AtomicBoolean stopping = new AtomicBoolean(false);
    private volatile boolean bound;

    private UnixSocketServer(Path socketPath,
                             ServerSocketChannel server) {
        this.socketPath = socketPath;
        this.server = server;
    }

    public static void main(String[] args) throws IOException {
        Path socketPath = Path.of("/tmp/orders.sock");
        ServerSocketChannel server =
                ServerSocketChannel.open(StandardProtocolFamily.UNIX);
        UnixSocketServer app = new UnixSocketServer(socketPath, server);

        try {
            server.bind(UnixDomainSocketAddress.of(socketPath));
            app.bound = true;

            Runtime.getRuntime().addShutdownHook(
                    new Thread(app::shutdown, "unix-socket-shutdown"));

            app.serve();
        } finally {
            // Also clean up resources if serve exits due to an error.
            app.shutdown();
        }
    }

    private void serve() throws IOException {
        while (!stopping.get()) {
            final SocketChannel client;
            try {
                client = server.accept();
            } catch (ClosedChannelException e) {
                if (stopping.get()) {
                    break;
                }
                throw e;
            }

            // Shutdown may begin immediately after accept returns.
            if (stopping.get()) {
                client.close();
                break;
            }

            clients.add(client);
            try {
                workers.execute(() -> handleClient(client));
            } catch (RejectedExecutionException e) {
                clients.remove(client);
                client.close();
                if (!stopping.get()) {
                    throw e;
                }
            }
        }
    }

    private void handleClient(SocketChannel client) {
        try (client) {
            echoUntilEof(client);
        } catch (IOException e) {
            if (!stopping.get()) {
                System.err.println("Client I/O failed: " + e.getMessage());
            }
        } finally {
            clients.remove(client);
        }
    }

    private static void echoUntilEof(SocketChannel client)
            throws IOException {
        ByteBuffer buffer = ByteBuffer.allocate(8192);
        while (true) {
            int count = client.read(buffer);
            if (count == -1) {
                return;
            }
            if (count == 0) {
                continue;
            }

            buffer.flip();
            while (buffer.hasRemaining()) {
                client.write(buffer);
            }
            buffer.clear();
        }
    }

    private void shutdown() {
        if (!stopping.compareAndSet(false, true)) {
            return; // Idempotent: hook and finally may both invoke this.
        }

        closeQuietly(server); // Wake up blocking accept().
        workers.shutdown();   // Do not accept new tasks.

        boolean interrupted = false;
        try {
            if (!workers.awaitTermination(10, TimeUnit.SECONDS)) {
                closeClients();
                workers.shutdownNow();
                if (!workers.awaitTermination(2, TimeUnit.SECONDS)) {
                    System.err.println("Some workers did not terminate");
                }
            }
        } catch (InterruptedException e) {
            interrupted = true;
            closeClients();
            workers.shutdownNow();
        } finally {
            closeClients();
            cleanupSocketPath();
            if (interrupted) {
                Thread.currentThread().interrupt();
            }
        }
    }

    private void closeClients() {
        for (SocketChannel client : clients) {
            closeQuietly(client);
        }
    }

    private static void closeQuietly(
            java.nio.channels.Channel channel) {
        try {
            channel.close();
        } catch (IOException e) {
            System.err.println("Error closing channel: " + e.getMessage());
        }
    }

    private void cleanupSocketPath() {
        if (!bound) {
            return;
        }
        try {
            Files.deleteIfExists(socketPath);
            bound = false;
        } catch (IOException e) {
            System.err.println(
                    "Could not remove socket path: " + e.getMessage());
        }
    }
}
```

Key points in the example:

- `stopping` is a shared flag updated atomically, making shutdown idempotent.
- Closing the server channel first unblocks the thread waiting on `accept()`.
- `workers.shutdown()` prevents submitting new tasks while giving already-accepted tasks a chance to complete.
- `awaitTermination()` bounds the time spent draining workers.
- If the grace period expires, closing client channels unblocks workers waiting on I/O, followed by calling `shutdownNow()`.
- `clients` is a concurrent set because the accept thread, workers, and shutdown hook all access it.
- `bound` is set only after bind succeeds; only then is the socket path deleted.

## 5. Why is a finite grace period needed?

If you only call `workers.shutdown()` and wait indefinitely, a client that never sends EOF or a stuck handler can keep the process alive forever. A grace period sets a limit for completing in-flight requests.

Example using two milestones:

| Phase | Example duration | Action |
| --- | ---: | --- |
| Normal drain | 10 seconds | Wait for active workers to finish |
| Controlled forced stop | 2 seconds | Close client channels, call `shutdownNow()`, and wait briefly |

These numbers are only examples. Choose durations aligned with SLAs, request processing times, and the service manager's shutdown timeout. If the service manager gives the process only a few seconds before sending `SIGKILL`, the application's grace period must be shorter than that deadline.

Closing active client channels is a clear signal to terminate blocked I/O operations. `shutdownNow()` sends interrupts to workers; however, handler code must still respond properly to interrupts and channel-closed exceptions.

`shutdownNow()` only requests threads to stop via interrupt; Java does not forcibly terminate a running thread. Handlers must respect interrupts, set timeouts on operations to databases or external services, and close resources in `finally`. If `awaitTermination()` still returns `false`, log it so operations knows workers did not terminate; the service manager may then enforce its final stop timeout.

## 6. Prevent new task submissions and handle race conditions

Shutdown can begin at the exact moment the server accepts a client. Checking the flag once before `accept()` is not enough:

1. The server thread calls `accept()`.
2. A client connects and `accept()` returns the channel.
3. The shutdown hook sets `stopping = true` and shuts down the executor.
4. The server thread tries to submit the client to the already-shut-down executor.

The example handles this race with two layers of protection:

- Check `stopping` right after `accept()`; if stopping, close the newly accepted client.
- Catch `RejectedExecutionException` on submit; remove the client from the set and close the channel.

Do not leave a client orphaned when the executor rejects a task. Failing to close the channel in this branch can leak file descriptors even after the server has stopped accepting connections.

## 7. Distinguish server close, client close, and shutdown output

These operations have different scopes:

| Operation | Effect |
| --- | --- |
| `ServerSocketChannel.close()` | Stops accepting new connections and releases the server channel |
| `SocketChannel.close()` | Closes the client channel and both I/O directions of that connection |
| `SocketChannel.shutdownOutput()` | Ends the sending direction of the channel while still allowing responses to be read |
| `SocketChannel.shutdownInput()` | Stops receiving data on the input direction |

During a server graceful shutdown, you normally close the server channel first and then let in-flight client channels finish. Do not close all clients immediately if you want to drain requests. Once the grace period expires, close remaining open clients to ensure the process does not wait forever.

If a protocol requires the client to signal it has finished sending the request while still awaiting a response, the client can call `shutdownOutput()` and keep reading. The server should not interpret EOF on the request-receiving direction as an instruction to immediately close the response-sending direction.

## 8. Deleting the Unix socket path safely

When binding a server to a pathname address, the operating system creates a socket entry in the filesystem. After the server closes, the application must manage this entry according to its deployment lifecycle. Only delete the path if this process bound successfully and knows it owns that path.

Do not do this at startup:

```java
Files.deleteIfExists(socketPath); // Do not blindly delete path before binding.
server.bind(UnixDomainSocketAddress.of(socketPath));
```

The path might belong to another instance or even be a regular file. If binding fails because the path already exists, verify whether an old server is still running and apply a controlled recovery procedure.

Place the socket in a dedicated directory with appropriate access permissions instead of directly inside a broadly shared directory such as `/tmp`. If using a temporary directory, create a service-specific subdirectory and restrict access permissions. This reduces the risk of other processes replacing or deleting the socket path.

If the process receives `SIGKILL` or crashes, shutdown hooks do not run and the socket path may remain. On restart, handle the stale socket path as a separate recovery step; do not assume any file with the same name can be deleted.

## 9. Handling shutdown hooks properly

A shutdown hook should perform only the actions needed to release resources and have a bounded duration. Avoid the following behaviors:

- Calling `System.exit()` inside a shutdown hook.
- Waiting indefinitely on a client, thread, or external service.
- Starting new background tasks while the executor is already stopping.
- Depending on execution order between multiple shutdown hooks.
- Holding a lock that another thread needs to finish shutting down.
- Persisting critical data for the first time inside a hook without a periodic saving mechanism.

Register the hook after core resources have been created and bound successfully, before entering the long-running serve loop. Also call the same shutdown method in `finally` to handle cases where the server exits due to an exception or normal control flow. An atomic flag keeps the two call paths from cleaning up twice.

## 10. Testing graceful shutdown

Do not just check that the process exited. Verify behavior during shutdown:

1. Start the server and verify the socket path is created.
2. Connect one or more clients.
3. Keep a client actively sending a request or waiting for a response.
4. Send a normal stop request, such as `SIGTERM`.
5. Verify the server stops accepting new clients.
6. Verify in-flight requests complete within the grace period when possible.
7. Verify lingering connections are closed after the timeout expires.
8. Verify the worker pool terminates and the server-owned socket path is cleaned up.
9. Restart the server and verify it can bind the path again.

On Linux, you can send the signal with:

```bash
kill -TERM <pid>
```

Do not use `kill -9` to test shutdown hooks: `SIGKILL` is designed to terminate a process without running cleanup code.

Additional test cases:

| Case | Expected outcome |
| --- | --- |
| Stop with no clients | `accept()` is unblocked, server exits cleanly |
| Stop with an idle client | Workers are awaited during the grace period, then the channel is closed on timeout |
| Stop with an in-flight request | Request has an opportunity to finish before the deadline |
| Two shutdown invocations concurrently | Cleanup runs only once |
| Bind fails | Path not owned by the process is not deleted |
| Forcibly killed | Hook is not expected to run; startup must handle stale path safely |

## 11. Operational checklist

- [ ] Register a standard shutdown hook with `Runtime.addShutdownHook()`.
- [ ] Use an atomic flag to represent the stopping state.
- [ ] Close `ServerSocketChannel` to unblock a blocking `accept()`.
- [ ] Prevent submitting new tasks and handle `RejectedExecutionException`.
- [ ] Give active workers a finite grace period.
- [ ] Close still-active client channels if the timeout expires.
- [ ] Call `shutdownNow()` after requesting a soft stop.
- [ ] Close channels with `try-with-resources` and idempotent cleanup.
- [ ] Delete the socket path only if binding succeeded and the process owns the path.
- [ ] Do not rely on shutdown hooks for `SIGKILL`, crashes, or power loss.
- [ ] Test shutdown with no clients, idle clients, and in-flight requests.

## Key takeaway

**Graceful shutdown of a Unix-domain socket server begins by stopping new connections, closing the server channel to wake `accept()`, and draining workers for a finite duration.** If workers do not finish, close open client channels and stop the executor; use a standard JVM shutdown hook to react to normal termination requests, while invoking the same logic in `finally`. Only delete the socket path owned by the process's successful bind. Shutdown hooks do not run on `SIGKILL`, JVM crashes, or machine power loss.

## References

- [Oracle Java SE 26 — Runtime.addShutdownHook](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html#addShutdownHook(java.lang.Thread))
- [Oracle Java SE 26 — ServerSocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html)
- [Oracle Java SE 26 — SocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [Oracle Java SE 26 — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [JEP 380 — Unix-Domain Socket Channels](https://openjdk.org/jeps/380)
