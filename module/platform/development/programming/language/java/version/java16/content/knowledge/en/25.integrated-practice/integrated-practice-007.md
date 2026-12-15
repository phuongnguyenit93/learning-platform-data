# Building a Local IPC Service Passing Messages Over Unix-Domain Sockets

**Module:** JAVA_VERSION_JAVA16  
**Chapter:** Integrated Practice  
**Applies to:** Java 16 and later. Unix-domain socket channels were standardized in Java 16 via JEP 380; this API continues to work in modern JDKs.

In this practice, you will build a local IPC (inter-process communication) service in Java. A server process listens on a Unix-domain socket; a client process connects, sends a message, and receives a response. Both processes run independently while exchanging data via a socket file on the same machine.

This exercise combines the NIO APIs introduced in Java 16:

- `UnixDomainSocketAddress` represents a Unix-domain socket address from a `Path`.
- `StandardProtocolFamily.UNIX` selects the Unix-domain protocol family.
- `ServerSocketChannel` listens for local connections.
- `SocketChannel` accepts connections and transfers bidirectional data.

These APIs are standard features requiring no preview flags or external libraries. Run on an operating system and JDK that support Unix-domain sockets; if the provider does not support them, opening a channel may throw `UnsupportedOperationException`.

## 1. Practice Architecture

We build a small server providing three commands:

| Request | Response |
| --- | --- |
| `PING` | `PONG` |
| `ECHO hello Java` | `hello Java` |
| `UPPER hello Java` | `HELLO JAVA` |

Each client opens a connection, sends one request, reads one response, and closes the connection. The server accepts multiple clients and processes them using a worker pool with a bounded queue.

Processing flow:

```text
Process A: LocalIpcClient                 Process B: LocalIpcServer
        |                                          |
        | SocketChannel.open(UNIX)                 |
        |----------------------------------------->|
        | connect(socketPath)                      | ServerSocketChannel
        |                                          | bind(socketPath)
        |  4-byte length + UTF-8 request           |
        |=========================================>|
        |                                          | read frame
        |                                          | dispatch command
        |  4-byte length + UTF-8 response          |
        |<=========================================|
        | decode response                          |
        | close                                    | close client channel
```

A Unix-domain socket is an IPC channel on the same machine. It is not a TCP socket listening on an IP address and does not require choosing a port. Both processes must use the same socket path.

## 2. Choosing the Message Protocol

Sockets are byte streams. A single `write()` call on the client is not guaranteed to correspond to a single `read()` call on the server. One frame may be read in multiple chunks; multiple writes may also be received in a single read.

Therefore, this exercise uses a **length-prefixed** protocol:

```text
+----------------------+------------------------------+
| 4 bytes              | N bytes                      |
+----------------------+------------------------------+
| Payload length       | UTF-8 payload                |
| signed int, big-endian| N <= 64 KiB                 |
+----------------------+------------------------------+
```

Conventions:

1. The header is a 32-bit big-endian integer representing the byte length of the payload.
2. The payload is a UTF-8 string.
3. The payload does not exceed 64 KiB.
4. Each connection in the lab carries exactly one request and one response.
5. The client closes the connection after receiving the response.

The length must be measured in UTF-8 bytes, not Java character count. For example, an accented Vietnamese character may occupy multiple bytes.

Length prefixing allows payloads to contain spaces or newlines without losing message boundaries. Frame size limits prevent a client from sending a huge length that causes the server to allocate unexpected memory.

## 3. Creating the FrameProtocol Class

This class encapsulates reading and writing a single frame. It handles partial reads and writes by looping until the buffer is filled or completely sent.

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;

final class FrameProtocol {
    static final int MAX_FRAME_BYTES = 64 * 1024;

    private FrameProtocol() {}

    static byte[] readFrame(SocketChannel channel) throws IOException {
        ByteBuffer header = ByteBuffer.allocate(Integer.BYTES);

        int firstRead = channel.read(header);
        if (firstRead == -1) {
            return null; // Peer closed connection before sending a frame.
        }

        readFully(channel, header, "header");
        header.flip();

        int length = header.getInt();
        if (length < 0 || length > MAX_FRAME_BYTES) {
            throw new IOException("Invalid frame length: " + length);
        }

        ByteBuffer payload = ByteBuffer.allocate(length);
        readFully(channel, payload, "payload");
        return payload.array();
    }

    static void writeFrame(SocketChannel channel, byte[] payload)
            throws IOException {
        if (payload.length > MAX_FRAME_BYTES) {
            throw new IOException("Payload exceeds 64 KiB limit");
        }

        ByteBuffer header = ByteBuffer.allocate(Integer.BYTES);
        header.putInt(payload.length);
        header.flip();

        writeFully(channel, header);
        writeFully(channel, ByteBuffer.wrap(payload));
    }

    private static void readFully(
            SocketChannel channel,
            ByteBuffer buffer,
            String part
    ) throws IOException {
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count == -1) {
                throw new EOFException("Peer closed mid-frame " + part);
            }
        }
    }

    private static void writeFully(
            SocketChannel channel,
            ByteBuffer buffer
    ) throws IOException {
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }
}
```

The channels are opened in default blocking mode. Loops are still required because `SocketChannel.write()` may write fewer bytes than remain in the buffer; the protocol must never assume a single write sends all data.

`readFrame()` returns `null` if the peer closes the connection before any header bytes arrive. If the peer closes after starting the header or payload, the method throws `EOFException` because the frame is incomplete.

## 4. Building the Server with ServerSocketChannel

The server binds to a socket path, accepts clients, and hands each connection off to a worker pool. The queue is bounded so pending connections cannot grow indefinitely.

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.AsynchronousCloseException;
import java.nio.channels.Channel;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class LocalIpcServer {
    private LocalIpcServer() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println(
                "Usage: java LocalIpcServer <socket-path>"
            );
            return;
        }

        Path socketPath = Path.of(args[0]).toAbsolutePath().normalize();
        Path parent = socketPath.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        // Do not delete a socket that may be in use by another server.
        if (Files.exists(socketPath, LinkOption.NOFOLLOW_LINKS)) {
            throw new FileAlreadyExistsException(
                "Socket path already exists: " + socketPath
            );
        }

        Set<SocketChannel> activeClients =
            ConcurrentHashMap.newKeySet();

        try (ServerSocketChannel server =
                ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
            server.bind(UnixDomainSocketAddress.of(socketPath));

            try {
                try {
                    Files.setPosixFilePermissions(
                        socketPath,
                        PosixFilePermissions.fromString("rw-------")
                    );
                } catch (UnsupportedOperationException ignored) {
                    // File system does not provide POSIX permissions.
                    // Use OS ACLs/permissions instead.
                }

                Thread shutdownHook = new Thread(() -> {
                    closeQuietly(server);
                    for (SocketChannel client : activeClients) {
                        closeQuietly(client);
                    }
                    try {
                        Files.deleteIfExists(socketPath);
                    } catch (IOException ignored) {
                        // Main thread also attempts to delete the socket on exit.
                    }
                }, "local-ipc-shutdown");
                Runtime.getRuntime().addShutdownHook(shutdownHook);

                ThreadPoolExecutor workers = new ThreadPoolExecutor(
                    4,
                    4,
                    0L,
                    TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(32),
                    new ThreadPoolExecutor.AbortPolicy()
                );

                try {
                    System.out.println("IPC server listening at " + socketPath);

                    while (true) {
                        SocketChannel client = server.accept();
                        activeClients.add(client);

                        try {
                            workers.execute(() -> {
                                try {
                                    serve(client);
                                } finally {
                                    activeClients.remove(client);
                                }
                            });
                        } catch (RejectedExecutionException overloaded) {
                            activeClients.remove(client);
                            closeQuietly(client);
                            System.err.println(
                                "Server overloaded; rejected a connection."
                            );
                        }
                    }
                } catch (AsynchronousCloseException stopping) {
                    // Shutdown hook closed server channel to exit accept().
                    System.out.println("IPC server stopping.");
                } finally {
                    for (SocketChannel client : activeClients) {
                        closeQuietly(client);
                    }

                    workers.shutdown();
                    try {
                        if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                            workers.shutdownNow();
                        }
                    } catch (InterruptedException interrupted) {
                        workers.shutdownNow();
                        Thread.currentThread().interrupt();
                    }
                }
            } finally {
                Files.deleteIfExists(socketPath);
            }
        }
    }

    private static void serve(SocketChannel client) {
        try (client) {
            byte[] requestBytes = FrameProtocol.readFrame(client);
            if (requestBytes == null) {
                return;
            }

            String request = new String(
                requestBytes,
                StandardCharsets.UTF_8
            );
            String response = dispatch(request);

            FrameProtocol.writeFrame(
                client,
                response.getBytes(StandardCharsets.UTF_8)
            );
        } catch (IOException failure) {
            System.err.println("IPC client error: " + failure.getMessage());
        }
    }

    private static String dispatch(String request) {
        if ("PING".equals(request)) {
            return "PONG";
        }
        if (request.startsWith("ECHO ")) {
            return request.substring("ECHO ".length());
        }
        if (request.startsWith("UPPER ")) {
            return request.substring("UPPER ".length())
                .toUpperCase(Locale.ROOT);
        }
        return "ERROR unsupported command";
    }

    private static void closeQuietly(Channel channel) {
        try {
            channel.close();
        } catch (IOException ignored) {
            // Cleaning up during server shutdown.
        }
    }
}
```

Key points to note:

- `ServerSocketChannel.open(StandardProtocolFamily.UNIX)` creates a server channel for Unix-domain sockets.
- `bind(UnixDomainSocketAddress.of(socketPath))` binds the server to the socket path.
- `accept()` waits for a new connection and returns a `SocketChannel`.
- The worker pool handles multiple clients without letting one client block the accept loop.
- The queue is bounded to 32 waiting connections; when full, the server closes incoming connections instead of holding unbounded work.
- The server does not delete an existing path at startup because that path might belong to an active server.

The server processes one frame per connection in this lab. A production service might keep connections open longer and loop reading multiple frames, which requires designing frame limits, timeouts, backpressure, and connection lifecycle management.

## 5. Building the Client with SocketChannel

The client opens a channel with the same protocol family, connects to the same socket path, sends a frame, and reads the response:

```java
import java.io.EOFException;
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Arrays;

public final class LocalIpcClient {
    private LocalIpcClient() {}

    public static void main(String[] args) throws IOException {
        if (args.length < 2) {
            System.err.println(
                "Usage: java LocalIpcClient <socket-path> <command...>"
            );
            return;
        }

        Path socketPath = Path.of(args[0]).toAbsolutePath().normalize();
        String request = String.join(
            " ",
            Arrays.copyOfRange(args, 1, args.length)
        );

        try (SocketChannel channel =
                SocketChannel.open(StandardProtocolFamily.UNIX)) {
            channel.connect(UnixDomainSocketAddress.of(socketPath));

            FrameProtocol.writeFrame(
                channel,
                request.getBytes(StandardCharsets.UTF_8)
            );

            byte[] response = FrameProtocol.readFrame(channel);
            if (response == null) {
                throw new EOFException(
                    "Server closed connection before sending response"
                );
            }

            System.out.println(
                new String(response, StandardCharsets.UTF_8)
            );
        }
    }
}
```

The client uses try-with-resources so the channel is always closed on success or failure. The path passed to the client must match the path bound by the server.

## 6. Compiling and Running Two Processes

Place all three Java files in the same directory:

```text
ipc-lab/
  FrameProtocol.java
  LocalIpcServer.java
  LocalIpcClient.java
```

Compile with JDK 16 or newer:

```sh
javac --release 16 FrameProtocol.java LocalIpcServer.java LocalIpcClient.java
```

Open the first terminal and start the server:

```sh
java LocalIpcServer /tmp/acme-ipc.sock
```

The server displays the path it is listening on. Open a second terminal and send requests:

```sh
java LocalIpcClient /tmp/acme-ipc.sock PING
java LocalIpcClient /tmp/acme-ipc.sock ECHO xin chao Java
java LocalIpcClient /tmp/acme-ipc.sock UPPER java 16
```

Expected output:

```text
PONG
xin chao Java
JAVA 16
```

Stop the server with Ctrl+C. The server closes active clients and deletes the socket path it created.

The commands above use POSIX-style paths. On other operating systems, choose a valid path on that machine's file system and verify that the JDK/provider supports Unix-domain socket channels.

## 7. Testing Payloads with Spaces, Unicode, and Frame Limits

Try sending Vietnamese text:

```sh
java LocalIpcClient /tmp/acme-ipc.sock ECHO Xin chào từ Java 16
```

UTF-8 allows client and server to exchange accented text. The length prefix is calculated in UTF-8 bytes so it remains accurate when payloads contain multi-byte characters.

Try sending a payload exceeding 64 KiB by adjusting the client or creating a test harness. The server must reject frames with a negative length or a length greater than `MAX_FRAME_BYTES` before allocating the payload buffer.

In production, frame limits should be chosen based on business needs and memory budget. Never accept an arbitrary length from a peer and pass it directly to `ByteBuffer.allocate(length)` without validation.

## 8. Why Handle Partial Reads and Partial Writes?

Socket channels transmit byte streams. API call boundaries are not message boundaries:

```text
Client writes:
  [HEADER + PAYLOAD] -------------------->

Server may read:
  read 1: [first 2 bytes of header]
  read 2: [remaining 2 bytes + part of payload]
  read 3: [remaining part of payload]
```

If code calls `channel.read(buffer)` only once and assumes the buffer is full, it may decode the wrong length or process an incomplete payload.

The two helpers in `FrameProtocol` solve this:

- `readFully()` loops until the buffer is full; EOF mid-frame is a protocol error.
- `writeFully()` loops until the entire buffer has been sent.

These helpers fit blocking channels in this lab. If switching to non-blocking mode, an operation can return 0 when no progress is possible; in that case, use a selector and state machine to resume later rather than spin-looping for data.

## 9. Managing the Socket Path and Access Permissions

A Unix-domain socket uses a file-system path so two processes can locate the endpoint. This path is a resource that must be managed:

- Create the socket in a private directory belonging to the user/service.
- Restrict parent directory permissions; on POSIX, mode `rwx------` can be used.
- The server sets socket permissions to `rw-------` when the file system supports POSIX permissions.
- On normal shutdown, remove the socket path created by the server.
- If the server is killed abruptly and leaves a stale path behind, check running processes before deleting the old socket file.
- Keep paths short because Unix socket path length limits depend on the operating system.

Example preparing a private directory on Linux/macOS:

```sh
mkdir -p "$HOME/.acme-ipc"
chmod 700 "$HOME/.acme-ipc"
java LocalIpcServer "$HOME/.acme-ipc/service.sock"
```

Run the client with the exact path:

```sh
java LocalIpcClient "$HOME/.acme-ipc/service.sock" PING
```

File and directory permissions are part of access control on POSIX-supporting operating systems. On platforms using ACLs or other mechanisms, configure the corresponding OS permissions; do not assume `setPosixFilePermissions()` works on every provider.

Unix-domain sockets restrict communication to the local machine, but they do not automatically authenticate the client's business identity. Restrict path permissions, enforce authentication/authorization if needed, and validate every message as untrusted input.

## 10. Lifecycle and Error Handling

An IPC service needs clear rules when connections fail:

| Scenario | Possible Cause | Resolution |
| --- | --- | --- |
| `UnsupportedOperationException` opening channel | JDK/provider or OS lacks Unix-domain socket support | Verify platform and provider; do not fall back to preview APIs |
| `ConnectException` or connect failure | Server not running, wrong path, or socket has no listener | Check server status and use the exact same socket path |
| `FileAlreadyExistsException` at server bind | Path already exists, possibly another server or stale socket | Verify which process holds the socket before cleaning the path |
| `AccessDeniedException` | Directory or socket permissions forbid access | Check owner, permissions, and ACLs |
| `EOFException` mid-frame | Peer closed connection before sending full header/payload | Treat as incomplete request and close connection |
| Invalid frame length | Client sent malformed protocol data or attempted memory pressure | Reject frame and close connection |
| Server rejects connections under load | Worker pool and queue are full | Tune capacity based on load and memory budget; apply backpressure |

The server must not let a faulty request crash the accept loop. The example scopes read/write failures to each client's worker; the accept loop only stops when the server channel closes or a server-level error occurs.

## 11. Testing Multiple Concurrent Clients

Open multiple client terminals and send commands simultaneously. The server accepts each connection and dispatches it to the worker pool. The lab uses four workers and a 32-element queue to bound pending work.

This configuration is illustrative. In a real design:

- Size worker counts based on CPU, latency, and request processing time.
- Bound active connections and queued requests.
- Do not keep idle connections open indefinitely.
- Enforce application-level timeouts/lifecycle policies if clients send incomplete frames slowly.
- Monitor rejected connection counts and processing durations.

Unix-domain sockets do not eliminate the need for backpressure. A local client can still trickle data slowly, open many connections, or send invalid frames.

## 12. Comparing Unix-Domain Sockets with TCP Sockets

| Criterion | Unix-Domain Socket | TCP Socket |
| --- | --- | --- |
| Scope | IPC on the same machine | Communication over IP, local or networked |
| Addressing | File-system path (`UnixDomainSocketAddress`) | IP address and port |
| Protocol family | `StandardProtocolFamily.UNIX` | `StandardProtocolFamily.INET` or `INET6` |
| Server endpoint setup | `ServerSocketChannel.open(UNIX)` and bind path | `ServerSocketChannel.open()` and bind IP/port |
| Access control | Path/directory permissions and OS mechanisms | Firewalls, network policies, and application auth |
| When to use | Local services, agents, local databases, daemons | Networked client/server or cross-host communication |

Unix-domain sockets can avoid some IP stack overhead and offer file-system-based access control on supporting platforms. However, do not claim they are always faster than TCP for every workload; benchmark on the target system.

## 13. Extending the Protocol for Production Applications

Once the lab works, the protocol can be extended as needed:

1. Add a version field so client and server detect protocol mismatches.
2. Add a request ID to correlate responses with requests when a connection carries multiple messages.
3. Add status codes and structured error payloads.
4. Add limits on frame count and total bytes per connection.
5. Add timeouts and policies for closing slow-sending clients.
6. Add authentication/authorization suited to the local machine's threat model.
7. Use structured payloads such as JSON/CBOR/Protocol Buffers if a schema is needed; keep the outer length prefix for framing.
8. Switch to non-blocking channels and `Selector` if concurrent connection counts are high, though a per-connection state machine will be needed.

Keep framing independent of payload format. When replacing UTF-8 text with JSON or binary payloads, the server still reads the length prefix first before decoding the body.

## 14. Self-Check Questions

1. Why does `UnixDomainSocketAddress` take a `Path` instead of a host and port?
2. Which channels are opened with `StandardProtocolFamily.UNIX` on the server and client sides?
3. Why does a single `SocketChannel.read()` call not guarantee receiving an entire frame?
4. Why does a length prefix need a maximum limit before allocating a buffer?
5. Why must UTF-8 payload length be measured in bytes rather than character count?
6. Is a `URL` or TCP port needed for a Unix-domain socket?
7. When should the server delete the socket path, and why should it not delete an arbitrary existing path at startup?
8. How does a bounded worker pool queue protect resources?
9. Why are parent directory permissions important for a socket file?
10. When should you choose a Unix-domain socket instead of TCP?

## 15. Lab Completion Checklist

- [ ] Compiled all three files with JDK 16 or newer.
- [ ] Server binds to a Unix-domain socket path.
- [ ] Client connects using `SocketChannel` with protocol family `UNIX`.
- [ ] Client sends a length-prefixed request with UTF-8 payload.
- [ ] Server reads the complete header and payload, even when data arrives in multiple chunks.
- [ ] Server rejects negative lengths or lengths exceeding 64 KiB.
- [ ] `PING`, `ECHO`, and `UPPER` return the expected responses.
- [ ] Multiple clients can connect concurrently.
- [ ] A full queue does not crash the accept loop.
- [ ] Server closes client channels and removes the socket path on shutdown.
- [ ] Socket directory has permissions appropriate for the user/service.
- [ ] Tested wrong path, server not running, and access-denied scenarios.

**Key Takeaways:** Java 16 provides standard Unix-domain socket channels via JEP 380. Use `ServerSocketChannel` to bind and accept, `SocketChannel` to exchange bytes, and `UnixDomainSocketAddress` to locate endpoints. Because sockets are byte streams, define your own framing, handle partial reads/writes, and bound payload sizes. Manage socket paths, permissions, worker queues, and shutdown lifecycles as real service resources.

## Official Documentation

- [JEP 380 — Unix-Domain Socket Channels](https://openjdk.org/jeps/380).
- [Java SE 26 API — `UnixDomainSocketAddress`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/UnixDomainSocketAddress.html).
- [Java SE 26 API — `StandardProtocolFamily`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardProtocolFamily.html).
- [Java SE 26 API — `SocketChannel`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html).
- [Java SE 26 API — `ServerSocketChannel`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html).
