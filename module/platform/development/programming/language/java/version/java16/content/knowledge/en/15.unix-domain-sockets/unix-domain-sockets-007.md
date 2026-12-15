# Binding an Address and Accepting Connections with accept

> **Chapter:** Unix-domain sockets  
> **Module:** `JAVA_VERSION_JAVA16` — exploring improvements from Java 16 that remain useful in modern Java, especially Unix-domain sockets in NIO. This lesson focuses on two server-side operations: binding a socket path with `ServerSocketChannel.bind` and accepting incoming connections with `accept`.

## Learning Objectives

After this lesson, you can:

- Open `ServerSocketChannel` with `StandardProtocolFamily.UNIX`.
- Create a `UnixDomainSocketAddress` from a socket path and bind the server to that address.
- Understand the role of backlog when binding.
- Distinguish the server channel from channels representing individual clients.
- Explain the blocking and non-blocking behavior of `accept()`.
- Build a server that accepts one or multiple connections.
- Safely manage channel and socket path lifecycles.
- Handle common errors when binding and accepting.

## 1. The Role of bind and accept

A Unix-domain socket server must perform two main steps before exchanging data:

1. **Bind:** attaches `ServerSocketChannel` to a UDS address, typically represented by a socket path.
2. **Accept:** waits for a client to connect and receives a dedicated `SocketChannel` for that connection.

The server channel is the listening endpoint. It does not directly carry application data for individual clients. Each successful `accept()` returns a new connected channel for reading and writing data with the corresponding client.

```mermaid
flowchart TD
    A["Open ServerSocketChannel (UNIX)"] --> B["Create UnixDomainSocketAddress"]
    B --> C["bind(socket path)"]
    C --> D["Server listening"]
    D --> E["accept()"]
    E --> F["SocketChannel for client A"]
    D --> G["Next accept()"]
    G --> H["SocketChannel for client B"]
```

The server keeps `ServerSocketChannel` open to continue accepting connections. Closing a client's channel does not automatically close the server channel.

## 2. Opening a Server Channel for the UNIX Protocol Family

Java 16 finalized Unix-domain socket support in NIO via JEP 380. Open a server channel using the overload that accepts a `ProtocolFamily`:

```java
import java.net.StandardProtocolFamily;
import java.nio.channels.ServerSocketChannel;

ServerSocketChannel server =
        ServerSocketChannel.open(StandardProtocolFamily.UNIX);
```

`StandardProtocolFamily.UNIX` asks the provider to create a server channel for Unix-domain sockets. This is a standard API, not a preview feature.

If the provider or environment does not support the requested operation, opening the channel may fail. Therefore, applications deploying UDS should verify support on the target JDK and operating system.

After opening the channel, the server is not yet listening at a specific endpoint. You must bind the channel to an address before calling `accept()`.

## 3. Creating an Address from a Socket Path

UDS uses `UnixDomainSocketAddress` to represent addresses. The address is created from a `Path`:

```java
import java.net.UnixDomainSocketAddress;
import java.nio.file.Path;

Path socketPath = Path.of("/run/report-service/report.sock")
        .toAbsolutePath()
        .normalize();

UnixDomainSocketAddress address =
        UnixDomainSocketAddress.of(socketPath);
```

Some rules when choosing a path:

- Use an absolute path to avoid depending on the working directory.
- Ensure the parent directory already exists before binding.
- Use a runtime directory with appropriate access permissions.
- Pick a distinct name per service or instance.
- Keep the path short because length limits depend on the OS.
- Avoid directories where untrusted users can replace the endpoint.

`UnixDomainSocketAddress.of` only creates an address object. Creating the socket endpoint on the OS takes place when `bind` is called.

## 4. Binding the Server to an Address

Basic bind method:

```java
server.bind(address);
```

After binding succeeds, the server channel is attached to the socket path and can accept connections. You can inspect the bound local address:

```java
System.out.println(server.getLocalAddress());
```

A server channel can be bound only once in its lifecycle. Calling bind again on an already-bound channel fails with `AlreadyBoundException`.

Complete open-and-bind example:

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.file.Path;

public class BindUnixSocket {

    public static void main(String[] args) throws IOException {
        Path socketPath = Path.of("/run/report-service/report.sock")
                .toAbsolutePath()
                .normalize();

        UnixDomainSocketAddress address =
                UnixDomainSocketAddress.of(socketPath);

        try (ServerSocketChannel server =
                     ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

            server.bind(address);

            System.out.println("Bound to: " + server.getLocalAddress());

            // Server is bound; can call accept() to receive connections.
        }
    }
}
```

The `/run/report-service` directory must be prepared beforehand with appropriate permissions. Closing the channel terminates the listening endpoint, though the socket path may remain in the filesystem and must be cleaned up per application policy.

## 5. Binding with a Backlog

`ServerSocketChannel` provides two bind forms:

```java
server.bind(address);
server.bind(address, 64);
```

The `backlog` parameter is the maximum number of incoming connections waiting to be accepted that the OS is requested to maintain. It applies to the pending connection queue, not the number of clients currently being processed concurrently by the server.

Example:

```java
server.bind(address, 64);
```

Proper understanding of its meaning:

- Backlog is a request/hint passed to the OS implementation.
- The actual number may be capped or adjusted by the operating system.
- A backlog value does not create 64 workers and does not mean the server handles 64 requests in parallel.
- If the backlog is small, connections arriving while the server cannot accept fast enough may be delayed or fail depending on the OS.
- A value less than or equal to 0 asks the implementation to use the system default.

The overload without backlog:

```java
server.bind(address);
```

is equivalent to letting the implementation choose the default backlog. Do not pick a huge number merely to make the server look higher-capacity. Measure incoming connection rates, accept speed, processing time, and OS limits in the actual environment.

## 6. Prerequisites Before Binding

Binding can fail even when the address object was created successfully. Before binding, check endpoint prerequisites:

| Condition | Why it is needed |
| --- | --- |
| Parent directory exists | The OS needs to create the socket path in that directory |
| Process has proper permissions | Binding may be denied if permissions are lacking |
| Socket path is not occupied by another endpoint | An active path cannot be arbitrarily reused |
| Path is within platform limits | The OS may limit pathname length |
| Runtime supports the UNIX family | The provider must implement the corresponding server channel |
| Directory is protected | Prevents untrusted users from replacing the socket path |

Do not automatically delete the path before binding. An existing path may belong to another still-active server. Verify ownership and old process status before cleaning up a stale socket.

## 7. Accepting Connections with accept()

After binding, the server calls:

```java
SocketChannel client = server.accept();
```

`accept()` waits for an incoming connection and returns a new `SocketChannel` representing the accepted connection. The client uses its own channel to exchange data with this channel.

In default blocking mode:

- If no connection is pending, `accept()` blocks.
- When a client connects, the call returns the corresponding channel.
- The server can read/write data through the new channel.
- The server channel remains open to continue accepting other connections.

Example:

```java
try (SocketChannel client = server.accept()) {
    System.out.println("Accepted a client");

    // Read/write data via client.
}
```

This snippet processes one client and then closes the client's channel. The server channel can keep calling `accept()` as long as it has not been closed.

In blocking mode, `accept()` does not return `null` while waiting; it waits until a connection arrives or an I/O error occurs.

## 8. The Server Channel and Accepted Channel Are Two Distinct Resources

After a successful accept, the application holds two channel types with distinct roles:

| Channel | Role | Effect of closing the channel? |
| --- | --- | --- |
| `ServerSocketChannel` | Listens for new connections on the socket path | Stops accepting new connections |
| Accepted `SocketChannel` | Exchanges data with one specific client | Closes the connection with that client |

Do not use the server channel to read payloads. Data is transferred through the `SocketChannel` returned by `accept()`.

A server can keep the server channel open long-term while individual accepted channels are opened and closed per request or session lifecycle.

## 9. Example Server Binding and Accepting One Connection

The example below binds to a socket path, accepts one client, reads a newline-terminated line, and sends a response. The runtime directory must exist before running.

```java
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class OneClientUnixServer {

    private static final int MAX_LINE_BYTES = 4096;

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: OneClientUnixServer <socket-path>"
            );
        }

        Path socketPath = Path.of(args[0]).toAbsolutePath().normalize();
        boolean bound = false;

        try (ServerSocketChannel server =
                     ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

            server.bind(UnixDomainSocketAddress.of(socketPath), 32);
            bound = true;

            System.out.println("Listening at " + server.getLocalAddress());

            try (SocketChannel client = server.accept()) {
                String request = readLine(client);
                System.out.println("Request: " + request);

                ByteBuffer response = ByteBuffer.wrap(
                        "accepted\n".getBytes(StandardCharsets.UTF_8)
                );

                while (response.hasRemaining()) {
                    client.write(response);
                }
            }
        } finally {
            // Only clean up the socket path if this run bound successfully.
            if (bound) {
                Files.deleteIfExists(socketPath);
            }
        }
    }

    private static String readLine(SocketChannel client) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        ByteBuffer buffer = ByteBuffer.allocate(256);

        while (true) {
            int count = client.read(buffer);

            if (count == -1) {
                throw new EOFException("Client closed before newline");
            }

            if (count == 0) {
                continue;
            }

            buffer.flip();

            while (buffer.hasRemaining()) {
                byte value = buffer.get();

                if (value == (byte) '\n') {
                    return bytes.toString(StandardCharsets.UTF_8);
                }

                if (bytes.size() >= MAX_LINE_BYTES) {
                    throw new IOException("Request line is too long");
                }

                bytes.write(value);
            }

            buffer.clear();
        }
    }
}
```

Key points:

- Binding completes before the server calls accept.
- A backlog of 32 is a request for the pending queue, not a limit on total clients.
- The accepted channel is closed via try-with-resources after handling the client.
- The read loop searches for a newline because one read does not necessarily receive a full message.
- The path is cleaned up only if this run bound successfully.

The example handles only one client to illustrate the lifecycle. Real servers typically accept in a loop.

## 10. Accepting Multiple Connections Sequentially

To serve multiple clients, the server calls `accept()` repeatedly:

```java
try (ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

    server.bind(address, 64);

    while (true) {
        SocketChannel client = server.accept();

        try (client) {
            handleClient(client);
        }
    }
}
```

Each accept creates a distinct channel. In the sequential example, the server finishes handling the current client before accepting the next client.

This approach is easy to understand and fits services with few connections or short handlers. If a handler waits long for a client to send data, the server cannot accept new connections during that time, causing the pending queue to grow.

When concurrent processing is needed, you can hand accepted channels off to an executor or event loop. Bound the number of workers, manage work queues, and close the channel if handoff fails.

## 11. Accepting Connections in a Multi-Worker Model

The example below illustrates handing each accepted channel to a worker pool. The handler must close the client's channel itself and handle I/O errors.

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;

public class WorkerUnixServer {

    public static void main(String[] args) throws IOException {
        Path socketPath = Path.of(args[0]).toAbsolutePath().normalize();
        ExecutorService workers = Executors.newFixedThreadPool(4);
        boolean bound = false;

        try (ServerSocketChannel server =
                     ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

            server.bind(
                    java.net.UnixDomainSocketAddress.of(socketPath),
                    64
            );
            bound = true;

            while (true) {
                SocketChannel client = server.accept();

                try {
                    workers.execute(() -> handleAndClose(client));
                } catch (RejectedExecutionException ex) {
                    client.close();
                    throw ex;
                }
            }
        } finally {
            workers.shutdownNow();

            if (bound) {
                java.nio.file.Files.deleteIfExists(socketPath);
            }
        }
    }

    private static void handleAndClose(SocketChannel client) {
        try (client) {
            // Read requests and write responses for this client.
        } catch (IOException ex) {
            System.err.println("Client I/O failed: " + ex.getMessage());
        }
    }
}
```

This is a skeleton illustrating the worker model, not a complete server with a protocol. In real applications:

- Handlers must bound request sizes and processing times.
- Do not let a single client hold a worker indefinitely.
- On shutdown, stop accepting new clients and then close or finish active clients per policy.
- If the executor rejects a task, the accepted channel must be closed to avoid leaking resources.
- Use bounded pools to prevent uncontrolled thread creation under rising load.

The blocking loop in the example stops when the server channel closes or encounters an error. Merely setting the interrupt flag on a thread blocked in `accept()` is not guaranteed to wake that call. The lifecycle controller should hold a reference to the server channel and close it on shutdown; the waiting `accept()` will then terminate with a channel-closed error. The application can recognize the expected shutdown signal, wait for workers to finish within a deadline, and close remaining active clients.

## 12. Behavior of accept in Non-Blocking Mode

`ServerSocketChannel` can be switched to non-blocking mode:

```java
server.configureBlocking(false);
```

In non-blocking mode, `accept()` does not wait for a connection. If no connection is currently pending, the method returns `null`.

Example:

```java
SocketChannel client = server.accept();

if (client == null) {
    // No new connection yet; continue with other work.
} else {
    // Accepted a client.
}
```

This differs from blocking mode:

| Mode | When no connection is pending |
| --- | --- |
| Blocking | `accept()` blocks |
| Non-blocking | `accept()` returns `null` |

Non-blocking mode fits when a server uses a `Selector` to monitor multiple channels. Do not write a tight loop continuously calling accept without a selector or waiting mechanism, as it can spike CPU even when no clients exist.

## 13. Combining accept with Selector

With non-blocking NIO, a server can register `OP_ACCEPT` so the selector notifies it when connections are pending.

Skeleton handler:

```java
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;
import java.util.Iterator;

Path socketPath = Path.of("/run/report-service/report.sock");

try (ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.UNIX);
     Selector selector = Selector.open()) {

    server.bind(UnixDomainSocketAddress.of(socketPath), 64);
    server.configureBlocking(false);
    server.register(selector, SelectionKey.OP_ACCEPT);

    while (true) {
        selector.select();

        Iterator<SelectionKey> iterator =
                selector.selectedKeys().iterator();

        while (iterator.hasNext()) {
            SelectionKey key = iterator.next();
            iterator.remove();

            if (key.isAcceptable()) {
                SocketChannel client = server.accept();

                if (client != null) {
                    client.configureBlocking(false);
                    // Register client with OP_READ and manage its own buffer.
                }
            }
        }
    }
}
```

Points to remember:

- The server channel must be in non-blocking mode when registered with a selector.
- `OP_ACCEPT` indicates the server can accept a connection.
- After receiving readiness, you still need to call `accept()`; in some situations the method may return `null`.
- A newly accepted `SocketChannel` starts in blocking mode, even when the server channel is non-blocking. If using a selector for the client channel, switch it to non-blocking before registering.
- After accept, the application must also register `OP_READ`, manage buffers, and handle `OP_WRITE` when needed.

This example is an accept loop skeleton. Non-blocking read/write requires its own state machine so it does not assume one read or write completes an entire message.

## 14. Managing Shutdown and the Socket Path

The server must close channels and clean up the socket path according to ownership.

Typical sequence:

1. Stop accepting new connections.
2. Close `ServerSocketChannel` to release the listening endpoint.
3. Complete or close active accepted channels per policy.
4. Delete the socket path bound by this specific instance.
5. Release the worker pool and related resources.

If another thread closes the server channel while a thread is waiting in `accept()`, the blocking call may end with an asynchronous close exception. Applications should distinguish expected shutdown conditions from unexpected I/O errors.

Do not delete the socket path before confirming the current instance owns the path. If binding failed because the path belonged to another server, deleting the path in `finally` can disrupt that server's endpoint.

Example using a simple flag variable:

```java
boolean bound = false;

try (ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

    server.bind(address);
    bound = true;

    // Accept and handle clients.
} finally {
    if (bound) {
        Files.deleteIfExists(socketPath);
    }
}
```

In production code, preserve the primary exception if cleanup also fails, log path cleanup errors, and use a runtime directory with restricted permissions to avoid races with other processes.

## 15. Common Errors When Binding and Accepting

| Error or situation | Possible cause | Resolution |
| --- | --- | --- |
| `UnsupportedOperationException` when opening channel | Provider does not support the UNIX protocol family | Check target JDK and OS |
| Bind fails because path already exists | Stale socket or another server is using the endpoint | Verify ownership before cleaning up |
| Bind fails due to permissions | Process lacks access to parent directory or socket path | Check owner, group, ACL, and runtime directory |
| `AlreadyBoundException` | Calling bind on an already-bound channel | Bind only once per server channel |
| `accept()` blocks for a long time | Blocking mode and no pending client | Normal behavior; use selector if non-blocking is needed |
| `accept()` returns `null` | Server channel is in non-blocking mode and no connection is ready | Wait for readiness via selector or proceed with other work |
| `AsynchronousCloseException` | Channel closed while thread was waiting in accept | Check whether this is an expected shutdown signal |
| Client connects yet no data arrives | Server has not read accepted channel or framing mismatches | Process data via accepted channel and align protocol |
| Socket path remains after shutdown | Process terminated abruptly or cleanup did not run | Use a stale-path procedure with clear ownership |

Do not catch every exception and keep looping accept as if no error occurred. Classify recoverable errors, configuration errors, and shutdown signals to avoid tight error loops.

## 16. Testing bind and accept

Integration tests should use a separate temporary directory per run and verify both the endpoint and the accepted channel.

Useful test cases:

- Binding succeeds to a new socket path.
- Cannot bind when the path is already in use.
- Client connects and server accepts successfully.
- Server accepts multiple sequential connections.
- Accepted channel exchanges data independently of the server channel.
- Non-blocking accept returns null when no connection exists.
- Closing the server channel while accept is waiting ends the wait cleanly per application handling.
- Socket path is cleaned up after normal shutdown.
- Client handling errors do not leak the accepted channel.

Small test example for bind state and local address:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class UnixServerBindTest {

    @TempDir
    Path directory;

    @Test
    void bindsToConfiguredSocketPath() throws Exception {
        Path socketPath = directory.resolve("server.sock");
        UnixDomainSocketAddress address =
                UnixDomainSocketAddress.of(socketPath);

        try (ServerSocketChannel server =
                     ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

            server.bind(address);

            assertTrue(server.isOpen());
            assertEquals(address, server.getLocalAddress());
            assertTrue(Files.exists(socketPath));
        } finally {
            Files.deleteIfExists(socketPath);
        }
    }
}
```

This test verifies binding to the right address. Integration tests for `accept` should run server and client on separate channels, synchronizing connect/accept timing with a latch or executor instead of relying on fixed sleep durations.

UDS may not be supported on some target runtimes. Run integration tests on each OS/JDK supported by the product and only skip with justification on platforms outside the supported scope.

## 17. Self-Practice Exercises

### Exercise 1: Creating an Address and Binding

Write code to open a server channel for UNIX and bind to `/run/report/report.sock`.

**Reference answer:**

```java
Path path = Path.of("/run/report/report.sock");

ServerSocketChannel server =
        ServerSocketChannel.open(StandardProtocolFamily.UNIX);

server.bind(UnixDomainSocketAddress.of(path));
```

In a real application, place the channel in try-with-resources and prepare the runtime directory with appropriate permissions.

### Exercise 2: Role of Backlog

Does binding a server with backlog 100 mean the server processes at most 100 clients concurrently?

**Answer:** No. Backlog applies to the queue of connections waiting to be accepted. The number of concurrently handled clients depends on how the server processes accepted channels and its worker limits.

### Exercise 3: Distinguishing Server Channel and Client Channel

After calling `SocketChannel client = server.accept()`, which channel is used to read the request?

**Answer:** Use `client`, the accepted `SocketChannel`. `ServerSocketChannel` continues listening for new connections.

### Exercise 4: Blocking and Non-Blocking

The server channel is in non-blocking mode and no connection is pending. What does `accept()` return?

**Answer:** It returns `null`. In blocking mode, accept waits until a connection arrives or an error occurs.

### Exercise 5: Cleaning Up the Socket Path

Binding failed because the socket path already existed. Should that path be deleted in `finally`?

**Answer:** No. Only delete the path if the current instance bound successfully and owns the endpoint. If binding failed, the path may belong to another active server.

## Key Takeaways

A UDS server opens `ServerSocketChannel` with `StandardProtocolFamily.UNIX`, creates a `UnixDomainSocketAddress`, and binds to a socket path. Backlog tunes the pending connection queue as applied by the OS implementation; it does not determine the worker count. `accept()` returns a dedicated `SocketChannel` for each client. Blocking accept waits for a connection, whereas non-blocking accept returns `null` if no connection is pending. Close accepted channels independently, manage shutdown, and clean up the socket path only when the instance has bound successfully. When multiple clients are needed, choose sequential handling, a worker pool, or a Selector depending on the application's load and I/O model.

## References

- [Java API — ServerSocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html).
- [Java API — SocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html).
- [Java API — UnixDomainSocketAddress](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/UnixDomainSocketAddress.html).
- [Java API — StandardProtocolFamily](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardProtocolFamily.html).
- [Java API — Selector and SelectionKey](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/Selector.html).
- [JEP 380 — Unix-Domain Socket Channels](https://openjdk.org/jeps/380).
