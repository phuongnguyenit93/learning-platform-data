# TCP Sockets, Channels, and Connection Lifecycle

TCP is the data transport foundation for many application protocols such as HTTP/1.1, HTTP/2, and custom binary protocols. In Java 27, you can work with TCP connections using **`Socket` / `ServerSocket`** in `java.net`, or **`SocketChannel` / `ServerSocketChannel` / `Selector`** in Java NIO. Each option has its own model for reading, writing, waiting for data, and lifecycle management, yet both must respect the nature of a **TCP byte stream**.

This lesson belongs to the **Networking and HTTP** chapter, module **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge**. The content uses APIs supported in Java SE 27, prioritizing modern design with `try-with-resources`, virtual threads where appropriate, timeout control, connection closing, and resource limits. Core examples do not use preview APIs or deprecated techniques.

## 1. Objectives and Mental Model

After this lesson, you will be able to:

1. Clearly describe the states **listen → connect → byte exchange → half-close → close**.
2. Distinguish a client-side socket from a server-side *listening socket* and an `accept()`ed socket.
3. Understand why one `write` call does not correspond to one `read` call and why you must design **message framing**.
4. Read/write safely using `InputStream`/`OutputStream`, or `ByteBuffer` with `SocketChannel`.
5. Compare **blocking I/O with virtual threads** and **non-blocking I/O with Selector**.
6. Handle EOF, partial I/O, timeouts, network errors, task cancellation, and data size limits.
7. Choose the right API for raw TCP, TLS, and HTTP/HTTPS instead of reimplementing protocols unnecessarily.

Overview diagram:

```mermaid
sequenceDiagram
    participant S as ServerSocket / ServerSocketChannel
    participant C as Client Socket / SocketChannel
    participant A as Accepted connection
    S->>S: bind(address, port), listen
    C->>S: connect
    S->>A: accept
    C->>A: Byte stream: send request
    A->>C: Byte stream: send response
    C->>A: shutdownOutput (protocol-dependent)
    A->>C: EOF in direction C → A
    A->>A: close
    C->>C: close
```

**`ServerSocket` is not an application connection to a specific client.** It listens and returns a **new `Socket`** after each accept. Similarly, `ServerSocketChannel.accept()` returns a dedicated `SocketChannel` for the established connection; the listening channel continues serving other connections.

## 2. TCP Is a Byte Stream, Not a Message Queue

With TCP, the sender produces **an ordered sequence of bytes**. TCP preserves byte order when successfully delivered to the receiving application, but it **does not preserve boundaries between `write` calls**.

For example, the client writes two segments:

```java
output.write("HELLO".getBytes(java.nio.charset.StandardCharsets.UTF_8));
output.write("WORLD".getBytes(java.nio.charset.StandardCharsets.UTF_8));
```

The server might read `"HELLOWORLD"` in a single call, or `"HE"` then `"LLOW"` then `"ORLD"`, or other splits. Two write calls **do not create two application message packets**.

Rules to remember:

- **`read(...)` may receive fewer bytes than requested**, even if the sender called `write` with a large buffer.
- A single read may contain **part of a message or multiple messages** when messages were written consecutively.
- Calling `flush()` **does not** create message boundaries in TCP, and does not guarantee the peer has processed the data.
- TCP is a **full-duplex** stream: sending and receiving directions exist relatively independently.
- If a connection drops after a write, you cannot infer from a successful `write` alone that the receiving application processed the data exactly once.

Therefore, the **application protocol** must define how to recognize a complete message.

## 3. Choosing Message Framing Appropriate to the Protocol

Common strategies:

| Strategy | How Boundaries Are Identified | Risks to Manage |
|---|---|---|
| **Length-prefix** | Write length first, then write exact payload byte count | Size limits, negative/oversized length values, truncated frames |
| **Delimiter** | E.g., terminated by a newline character | Escaping/encoding when data contains the delimiter, line length limits |
| **Fixed-size record** | Each record is exactly N bytes | Format versioning, byte order, and padding management |
| **Connection-close framing** | EOF marks end of data in one direction | Cannot reuse the same connection direction for multiple messages |
| **Existing protocol format** | HTTP, gRPC, or a library protocol | Adhere fully to that protocol's framing/semantics |

**Length-prefix** example: the first 4 bytes describe the payload byte count, followed by that exact number of UTF-8 bytes. Both sides must agree on **byte order**. `DataOutputStream.writeInt` and `DataInputStream.readInt` both use **big-endian**:

```text
+-------------------------+-----------------------------+
| 4 byte length (big-end) | N byte payload (UTF-8)      |
+-------------------------+-----------------------------+
| 00 00 00 05             | 48 65 6C 6C 6F ("Hello")   |
+-------------------------+-----------------------------+
```

**Bound the length before allocating:** if you read a client-supplied length and immediately allocate `new byte[length]` without validation, a connection can cause severe memory pressure or crash the application. Always define size limits and policies for rejecting invalid data.

### 3.1. Helper for Reading/Writing a Frame

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

static final int MAX_FRAME_BYTES = 4 * 1024;

static void sendFrame(DataOutputStream out, String message)
        throws IOException {
    byte[] body = message.getBytes(StandardCharsets.UTF_8);
    if (body.length > MAX_FRAME_BYTES) {
        throw new IOException("Frame too large");
    }
    out.writeInt(body.length);
    out.write(body);
    out.flush();
}

static String receiveFrame(DataInputStream in) throws IOException {
    int length = in.readInt();
    if (length < 0 || length > MAX_FRAME_BYTES) {
        throw new IOException("Invalid frame length: " + length);
    }
    byte[] body = new byte[length];
    in.readFully(body);
    return new String(body, StandardCharsets.UTF_8);
}
```

`readFully(body)` waits until the exact byte count is read or throws `EOFException` if the stream ends prematurely; it does not assume a single `read` always returns enough bytes. In this example, `new String(..., UTF_8)` uses replacement policy for malformed bytes; if the protocol must **reject** invalid UTF-8, use `CharsetDecoder` with `CodingErrorAction.REPORT`.

## 4. TCP Lifecycle Seen from Java

A TCP connection moves through primary stages:

```mermaid
flowchart TD
    A["Client: create Socket / SocketChannel"] --> B["Connecting"]
    B --> C["Connected"]
    L["Server: bind & listen"] --> D["accept"]
    D --> C
    C --> E["Bidirectional byte read / write"]
    E --> F["One-way half-close (protocol-dependent)"]
    E --> G["close"]
    F --> G
    G --> H["Resource closed; do not reuse Socket"]
```

This is an **application-level model**, not an enumeration of OS TCP state machine states such as `SYN_SENT`, `ESTABLISHED`, `FIN_WAIT`, or `TIME_WAIT`. OS-level states also depend on closing order and network conditions.

In Java, distinguish between:

- **Bound:** a server socket attached to a local address/port to listen; a client also has a local address/port when connected.
- **Connected:** the TCP connection is established and can exchange bytes.
- **Half-closed:** one transmission direction has been shut down; the other direction can continue operating.
- **Closed:** the Java-side socket resource is closed; the same instance cannot be reused to reconnect.

`Socket.isConnected()` indicates whether it **has ever connected successfully**, not a reliable check that the peer is **still alive**. Per the API, a socket that connected and then `close()`d may still return `true` from `isConnected()`. Rely on I/O, timeouts, and protocol heartbeats when monitoring connection health.

## 5. ServerSocket: bind, listen, and accept

Simple TCP server example on the loopback address:

```java
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;

try (ServerSocket listener =
        new ServerSocket(0, 16, InetAddress.getLoopbackAddress())) {

    int port = listener.getLocalPort();
    System.out.println("Listening on port " + port);

    try (Socket client = listener.accept()) {
        System.out.println("Peer: " + client.getRemoteSocketAddress());
        // Read/write protocol within the scope of this accepted Socket.
    }
}
```

In the example, `port = 0` asks the OS to pick an available local port. Use `getLocalPort()` to obtain the actual port. `InetAddress.getLoopbackAddress()` restricts listening to the local machine, suitable for testing; avoid accidentally exposing a service to a public network.

The `16` parameter is the **requested backlog**—a hint for the pending accept queue that the system may adjust. It **does not** mean the server can only serve 16 clients over its lifetime.

A blocking `accept()` on `ServerSocket` waits until a connection arrives or an error/timeout/socket close occurs. After each successful accept, create a separate handling session for the accepted `Socket`; do not close the listening socket just because one client disconnected if the server must keep serving.

### 5.1. Managing the Listening Socket Lifecycle

- `try-with-resources` ensures both the listening socket and accepted socket are closed in the proper scope.
- When a thread is blocked in `accept()`, closing the listening socket may cause the waiting call to throw `SocketException`—this is often a valid **stop signal** during shutdown.
- For long-running servers, provide a stop signal, a plan to close the listening socket, and await in-flight requests; do not write a `while(true)` loop with no cancellation mechanism.
- An accepted socket is **distinct** from the listening socket. Closing one client socket does not close the listener.

## 6. Client Socket: connect, read, write, and Timeout

A client-side `Socket` is often created first, followed by `connect(endpoint, timeoutMillis)`:

```java
import java.net.InetSocketAddress;
import java.net.Socket;

try (Socket socket = new Socket()) {
    socket.connect(new InetSocketAddress("127.0.0.1", 8080), 3_000);
    socket.setSoTimeout(5_000);

    // TCP connection is established.
    // Use socket.getInputStream()/getOutputStream() for the protocol.
}
```

This is an **illustrative snippet**, which succeeds only if a matching server is listening on port 8080. The complete runnable example in section 10 creates its own loopback server and has no external dependency.

At least three kinds of time limits must be distinguished:

| Limit | Mechanism | Effect |
|---|---|---|
| **Connect timeout** | `socket.connect(endpoint, millis)` | Limits wait time for establishing a connection per API contract |
| **Read timeout** | `socket.setSoTimeout(millis)` | Limits a single blocking read operation via the Socket's `InputStream` |
| **Whole-request deadline** | Application policy | Covers DNS/connect/send/read/process; total time must be orchestrated by code |

`setSoTimeout(0)` means no read timeout is configured; it does not mean “timeout immediately.” If a read exceeds the read timeout, `SocketTimeoutException` may be thrown, yet **the socket is not necessarily closed**. The caller must decide whether to retry, cancel, close the socket, or fail the request.

A `Socket`'s read timeout **does not** automatically impose an overall deadline across multiple frame reads. For example, a peer that trickle-sends a few bytes before each read timeout expires can stretch total processing time indefinitely. In real systems, combine per-operation timeouts with an **end-to-end deadline** and size limits.

### 6.1. Two Streams on One Socket

`socket.getInputStream()` and `socket.getOutputStream()` represent **two data directions**. Closing a stream obtained from a socket also closes the underlying socket, not just the read or write direction. If you need to end **one direction** while still using the other, choose `shutdownOutput()` or `shutdownInput()`, rather than calling `close()` on the stream.

Raw TCP **does not encrypt data**. For real-world communication over untrusted networks, use TLS, such as `SSLSocket` at the socket level or `java.net.http.HttpClient` for HTTP/HTTPS. Never invent custom “TCP encryption” in place of proven TLS.

## 7. Half-Close: Closing the Write Direction While Still Reading the Response

A TCP socket is **full-duplex**. `shutdownOutput()` signals that the application **will write no more bytes in the send direction**, while signaling end-of-stream in that direction to the peer (under normal close conditions); the socket's receive direction can remain active.

A simple EOF-based protocol:

```text
Client                                  Server
  | ---- request data -------------------> |
  | ---- shutdownOutput / FIN ----------> |
  |                                      | read() -> -1 once all bytes consumed
  | <--------------- response ---------- |
  | <--------------- close / EOF ------- |
  | ---- close ------------------------>   |
```

In Java:

```java
// After the client has sent all data:
socket.shutdownOutput();

// The receive direction can still read the reply:
int firstResponseByte = socket.getInputStream().read();
```

Distinguish clearly:

- **EOF**: for `InputStream.read()`, `-1` means no more bytes remain in the stream; for `SocketChannel.read(buffer)`, `-1` also signals end-of-stream.
- **No data temporarily**: in non-blocking `SocketChannel`, `read` may return `0`; **do not** treat this as EOF.
- **Remote reset/network error**: may throw `IOException` or `SocketException` instead of returning normal EOF.
- **Half-close is not a full close**: after `shutdownOutput()`, the socket is not closed and must still be `close()`d to release resources.

Do not use half-close if the protocol requires multiple round-trips in both directions on the same connection; once output is shut down, no further messages can be sent in that direction.

## 8. Partial Reads/Writes and How to Handle Them

With a TCP byte stream, there is no guarantee that one read yields the full payload. With streaming APIs, `DataInputStream.readFully(...)` or a loop checking byte counts is how you read a known-size frame properly. With NIO, loop using `ByteBuffer.hasRemaining()`.

Conceptual example for a **connected blocking SocketChannel**:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;

static void readExactly(SocketChannel channel, ByteBuffer dst)
        throws IOException {
    while (dst.hasRemaining()) {
        int n = channel.read(dst);
        if (n < 0) {
            throw new EOFException("Peer closed before sufficient data arrived");
        }
        if (n == 0) {
            // For a blocking channel, this could happen if dst has no room left;
            // hasRemaining at the top of the loop already guards against that.
            throw new IOException("No progress made while reading");
        }
    }
}

static void writeExactly(SocketChannel channel, ByteBuffer src)
        throws IOException {
    while (src.hasRemaining()) {
        int n = channel.write(src);
        if (n == 0) {
            throw new IOException("No progress made while writing");
        }
    }
}
```

These helpers are for a **blocking channel**, assuming the buffer has room and the link progresses normally. In non-blocking mode, `0` is a permitted return value when no data is ready or nothing can be written yet; **do not** treat `0` as an error as shown above. Instead, keep the buffer state and wait for the next readiness event from `Selector`.

For large transfers, blocking **until N bytes arrive** still requires size limits and timeouts/deadlines. Otherwise, a client sending a few bytes and stalling can hold a thread indefinitely.

## 9. Handling Connections with Virtual Threads

Java 27 supports virtual threads as a standard API. A clean server design for **blocking I/O** is one virtual thread per connection:

```java
// Structural example; serveClient and isRunning must be implemented by the app:
try (ServerSocket server = new ServerSocket(8080)) {
    while (isRunning()) {
        Socket client = server.accept();
        Thread.ofVirtual().start(() -> {
            try (client) {
                serveClient(client);
            } catch (java.io.IOException ex) {
                // Log error / close session; do not let one client failure
                // stop the server from serving all other clients.
            }
        });
    }
}
```

This example is **only a structural skeleton**, not a standalone runnable program. A production server must manage **task lifecycle**: when stopping the listener, wait for or cancel active virtual threads, ensure resources are closed, and enforce overload policies.

Key points:

- Virtual threads make waiting on blocking I/O far more efficient in thread overhead than platform threads in many scenarios.
- Virtual threads **do not** automatically make a socket or protocol safe against untrusted data.
- Do not spawn unbounded requests/tasks just because threads are lightweight: file descriptors, buffer memory, database connections, and downstream resources **remain finite**.
- Use a `Semaphore`, active-connection caps, quotas, and timeouts to control load.
- Do not assume virtual threads make an individual blocking SocketChannel or Socket operation faster over the network; they change how I/O waiting is scheduled, not physical data transmission speed.

For common HTTP/HTTPS tasks, `HttpClient` is usually preferable to building your own TCP protocol layer.

## 10. Complete Runnable Example: Length-Prefixed TCP on Loopback

The following example combines:

1. `ServerSocket` listening for **one** connection on an OS-selected port.
2. The server handling the accepted `Socket` in a **virtual thread**.
3. The client connecting over loopback with connect timeout and read timeout.
4. The client sending a bounded UTF-8 frame and calling `shutdownOutput()` to signal end of send data.
5. The server verifying EOF after the frame and returning a response frame.
6. Both sides closing sockets via `try-with-resources`, with main `join()`ing the worker before exiting.

Save to a separate file named `TcpLifecycleDemo.java` to practice:

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

public class TcpLifecycleDemo {
    private static final int MAX_FRAME_BYTES = 4 * 1024;
    private static final int TIMEOUT_MS = 5_000;

    static void sendFrame(DataOutputStream output, String message)
            throws IOException {
        byte[] payload = message.getBytes(StandardCharsets.UTF_8);
        if (payload.length > MAX_FRAME_BYTES) {
            throw new IOException("Frame exceeds limit");
        }
        output.writeInt(payload.length);
        output.write(payload);
        output.flush();
    }

    static String receiveFrame(DataInputStream input) throws IOException {
        int length = input.readInt();
        if (length < 0 || length > MAX_FRAME_BYTES) {
            throw new IOException("Invalid frame length");
        }
        byte[] payload = new byte[length];
        input.readFully(payload);
        return new String(payload, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getLoopbackAddress();
        AtomicReference<IOException> serverError = new AtomicReference<>();

        try (ServerSocket listener = new ServerSocket(0, 16, loopback)) {
            Thread worker = Thread.ofVirtual().start(() -> {
                try (Socket peer = listener.accept()) {
                    peer.setSoTimeout(TIMEOUT_MS);
                    DataInputStream input =
                            new DataInputStream(peer.getInputStream());
                    DataOutputStream output =
                            new DataOutputStream(peer.getOutputStream());

                    String request = receiveFrame(input);
                    if (input.read() != -1) {
                        throw new IOException("Client sent extra bytes after frame");
                    }
                    sendFrame(output, "ACK: " + request);
                } catch (IOException ex) {
                    serverError.set(ex);
                }
            });

            try {
                try (Socket client = new Socket()) {
                    client.connect(
                            new InetSocketAddress(
                                    loopback, listener.getLocalPort()),
                            TIMEOUT_MS);
                    client.setSoTimeout(TIMEOUT_MS);

                    DataInputStream input =
                            new DataInputStream(client.getInputStream());
                    DataOutputStream output =
                            new DataOutputStream(client.getOutputStream());

                    sendFrame(output, "Xin chào Java 27");
                    client.shutdownOutput();

                    System.out.println(receiveFrame(input));
                    System.out.println("EOF from server: " + (input.read() == -1));
                }
            } finally {
                listener.close(); // Unblock accept if client fails.
                worker.join();    // Reclaim server task lifecycle.
            }

            if (serverError.get() != null) {
                throw new UncheckedIOException(serverError.get());
            }
        }
    }
}
```

Run directly with JDK 27:

```bash
java --version
java TcpLifecycleDemo.java
```

Expected output:

```text
ACK: Xin chào Java 27
EOF from server: true
```

The example listens only on loopback, so it requires no Internet or external service, though it **does open local TCP sockets** when run. On systems that block loopback connections via security policy, bind/connect may fail and throw an I/O error.

In this demo version, the server accepts exactly **one** connection and exits. A long-running server requires an accept loop with a stop signal, resource limits, stateful protocol handling, and dedicated error monitoring. `AtomicReference<IOException>` passes I/O errors from the virtual thread back to main after `join()`; it is not an automatic retry mechanism.

## 11. What Are SocketChannel and ServerSocketChannel?

Java NIO supports *selectable channels* for TCP connections:

| API | Role | I/O Mode |
|---|---|---|
| `ServerSocket` | Listens for TCP using the classic stream model | Blocking accept |
| `Socket` | TCP connection using InputStream/OutputStream | Blocking stream I/O |
| `ServerSocketChannel` | Listens, returns `SocketChannel` on accept | Blocking or non-blocking |
| `SocketChannel` | TCP connection, reads/writes via `ByteBuffer` | Blocking or non-blocking |
| `Selector` | Monitors readiness of multiple selectable channels | Multiplexing many connections |

Creating and binding a listening channel:

```java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;

try (ServerSocketChannel server = ServerSocketChannel.open()) {
    server.bind(new InetSocketAddress(
            InetAddress.getLoopbackAddress(), 0));
    System.out.println("Bound: " + server.getLocalAddress());

    // Wait for a connection. Runs only if an actual client connects to this port.
    try (SocketChannel accepted = server.accept()) {
        System.out.println("Connected: " + accepted.getRemoteAddress());
    }
}
```

This illustrative snippet uses a blocking `accept()`, so without a client it will **wait**; it is not a self-contained test that runs to completion on its own. With `ServerSocketChannel.configureBlocking(false)`, `accept()` may return `null` if no connection is ready yet.

`SocketChannel.open()` creates an unconnected channel; you must call `connect(...)` before reading/writing. Read/write operations on an unconnected channel can throw `NotYetConnectedException`.

**Do not confuse `FileChannel` with `SocketChannel`:** FileChannel has an overload `read(buffer, filePosition)` to access a file at an offset; SocketChannel is a TCP stream and **has no way** to read “bytes at a connection offset” like a file. TCP is a sequential stream over time.

## 12. ByteBuffer in SocketChannel: flip, compact, and Partial I/O

`SocketChannel.read(dst)` transfers bytes from the connection into the buffer from its current `position` up to `limit`. `SocketChannel.write(src)` takes bytes from the remaining region of the buffer to send; both update **buffer position** by the actual number of bytes transferred.

```java
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;

// Assumes channel is connected and in blocking mode.
static void sendText(SocketChannel channel, String text)
        throws java.io.IOException {
    ByteBuffer src = StandardCharsets.UTF_8.encode(text);
    while (src.hasRemaining()) {
        int written = channel.write(src);
        if (written == 0) {
            throw new java.io.IOException("No progress made while writing");
        }
    }
}
```

For receiving data in chunks:

```java
// Assumes channel is connected; illustrative byte reception.
ByteBuffer buffer = ByteBuffer.allocate(8 * 1024);

while (true) {
    int read = channel.read(buffer);
    if (read < 0) {
        // Peer ended send stream; handle any incomplete frame and exit.
        break;
    }
    if (read == 0) {
        // In non-blocking mode, wait for readiness; do not busy-spin.
        continue;
    }
    buffer.flip();
    while (buffer.hasRemaining()) {
        byte value = buffer.get();
        // Feed each byte into the protocol parser.
    }
    buffer.clear();
}
```

This receive loop illustrates the buffer lifecycle, not a complete length-prefix parser. When protocol data is split across reads, preserve parser state across `read` calls. If the decoder consumed only **part** of the buffer, use `compact()` to retain unprocessed bytes, not `clear()`, which discards them.

### 12.1. Results of `read`/`write`

| Result | Meaning |
|---|---|
| `read(...) > 0` | Bytes received; buffer position advances |
| `read(...) == 0` | No bytes transferred on this call; may be normal in non-blocking mode |
| `read(...) == -1` | End-of-stream on the read direction |
| `write(...) > 0` | Some bytes moved from buffer to send layer; does not mean peer processed them |
| `write(...) == 0` | Cannot send more bytes right now (typical in non-blocking mode) |
| `IOException` | I/O failure, abrupt close, reset, interruption, or other issue per exception type |

Framing close conditions are not directly tied to `buffer.position() == 0`. `ByteBuffer.flip()` switches from **receiving into the buffer** to **reading received bytes**, while `ByteBuffer.clear()` prepares for the next receive and **does not physically erase** existing data.

## 13. Blocking vs. Non-Blocking: What Really Differs

**Blocking I/O:** the thread calling `accept`, `connect`, `read`, or `write` may wait until the operation can complete or an error occurs. Code follows a sequential control flow and pairs easily with virtual threads.

**Non-blocking I/O:** `configureBlocking(false)` allows operations to return when not yet ready. The application must manage incomplete steps and register for **readiness** to resume at the right moment.

Example initializing a non-blocking channel:

```java
import java.net.InetSocketAddress;
import java.nio.channels.SocketChannel;

try (SocketChannel channel = SocketChannel.open()) {
    channel.configureBlocking(false);
    boolean connected = channel.connect(new InetSocketAddress(
            "127.0.0.1", 8080));

    if (!connected) {
        // Not connected yet: must wait for OP_CONNECT and call finishConnect().
        // Do not read/write while connection is still pending.
    }
}
```

This snippet illustrates connecting to a hypothetical server on port 8080, not a standalone program. In non-blocking mode:

- `connect(...)` may return `true` if the connection completes immediately.
- If it returns `false`, the channel is connecting; monitor **`OP_CONNECT`** and call `finishConnect()`.
- `finishConnect()` may continue returning `false` if still incomplete; move to reading/writing only once it returns `true`.
- If the connection fails, a corresponding exception will be thrown. Do not treat `isConnectionPending()` as confirmation of a successful connection.

**Note:** `Socket.setSoTimeout(...)` primarily applies to reads via `Socket.getInputStream()`; it is not a general timer for `SocketChannel.read()`. With non-blocking channels, manage **deadlines** alongside the Selector/event loop. Calling stream adapters on a channel in non-blocking mode may throw `IllegalBlockingModeException`.

## 14. Selector: Coordinating Readiness for Many Connections

`Selector` monitors multiple selectable channels on one or more event-loop threads. It accepts **interest operations** through `SelectionKey`:

| Key Operation | Typically Used For | How to Handle |
|---|---|---|
| `OP_ACCEPT` | `ServerSocketChannel` | Call `accept()`, register the new channel |
| `OP_CONNECT` | Connecting `SocketChannel` | Call `finishConnect()` |
| `OP_READ` | Connected `SocketChannel` | Call `read(...)`, handle 0/EOF/partial frames |
| `OP_WRITE` | `SocketChannel` with pending outbound data | Call `write(...)`, keep remainder if incomplete |

Before registering with a Selector, the channel must be in **non-blocking mode**:

```java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;

try (Selector selector = Selector.open();
     ServerSocketChannel server = ServerSocketChannel.open()) {
    server.bind(new InetSocketAddress(
            InetAddress.getLoopbackAddress(), 0));
    server.configureBlocking(false);
    server.register(selector, SelectionKey.OP_ACCEPT);
    // The application event loop will process the selected keys.
}
```

An event loop skeleton typically looks like this:

```java
// Algorithm skeleton — not a standalone program:
while (running) {
    selector.select(1_000); // Wait for readiness; may time out.

    var iterator = selector.selectedKeys().iterator();
    while (iterator.hasNext()) {
        var key = iterator.next();
        iterator.remove(); // Avoid reprocessing the old key in the next iteration.

        if (!key.isValid()) continue;

        if (key.isAcceptable()) {
            // accept client; configure non-blocking; register OP_READ.
        }
        if (key.isConnectable()) {
            // finishConnect(); on success, change interest to OP_READ.
        }
        if (key.isReadable()) {
            // read; assemble frame across reads; -1 => close/cleanup.
        }
        if (key.isWritable()) {
            // write from output queue; if incomplete, keep remaining buffer.
        }
    }
}
```

Processing diagram:

```mermaid
flowchart TD
    A["Selector.select()"] --> B["Receive selected keys"]
    B --> C{"Readiness type?"}
    C -->|OP_ACCEPT| D["Accept + register client"]
    C -->|OP_CONNECT| E["finishConnect()"]
    C -->|OP_READ| F["read + parse frame"]
    C -->|OP_WRITE| G["Flush pending buffers"]
    D --> H["Update interest ops"]
    E --> H
    F --> H
    G --> H
    H --> A
```

**Readiness is not a guarantee that all data can be transferred.** Between when Selector reports a key ready and when the application invokes I/O, conditions can change. A read or write may still return `0` or transfer fewer bytes than desired.

### 14.1. Avoiding Busy Loops Caused by `OP_WRITE`

A TCP socket is **writable** most of the time. If `OP_WRITE` stays in the interest set even when there are no bytes to send, Selector may repeatedly report writable and burn CPU in the event loop.

Appropriate strategy:

1. When the output queue is empty, **do not** register `OP_WRITE`.
2. When there are bytes to send, attempt to write or add `OP_WRITE` to the interest set.
3. If the write is incomplete, retain the buffer with its updated `position` and keep waiting for writable.
4. Once the output queue is drained, **remove `OP_WRITE`**.

For a non-blocking server, each connection needs its own state (input buffer, parser, output queue, deadline, half-close state). Do not share a single mutable `ByteBuffer` across multiple connections without proper data partitioning and synchronization.

### 14.2. `Selector.select(timeout)` Is Not a Request Deadline

The timeout parameter bounds **one wait call of the Selector**; it does not track the lifetime of a connection from start to response. Store a deadline per connection, compare against a monotonic clock such as `System.nanoTime()`, and close/cancel expired connections.

If the event loop is blocked in `select()` while another thread changes interest ops or registers new work, coordinate with `selector.wakeup()` and a properly synchronized task queue; avoid mutating per-connection state arbitrarily from multiple threads.

## 15. Resource Pressure Management and Backpressure

A TCP server can become overloaded even when every I/O call is valid. Typical risks:

- **Too many open files:** too many connections exhausting file descriptors.
- **Slow client / slow receiver:** peer does not read fast enough; output queue balloons.
- **Slow sender:** client opens a connection and drips a few bytes very slowly.
- **Unbounded frames:** header declares an enormous size.
- **CPU-bound work on the event loop:** stalls all other connections.
- **Incomplete shutdown:** sockets and worker tasks remain alive after the listener stops.

Appropriate defenses:

1. Limit concurrent connections and queued tasks.
2. Enforce limits on frame size, header length, and buffered bytes per connection.
3. Apply connect/read/idle timeouts alongside per-protocol whole-request deadlines.
4. Manage **backpressure**: if sending falls behind, pause reading or reject rather than buffering an unbounded output queue.
5. Offload heavy CPU work off the event loop, while still bounding task queues and response ordering.
6. Close sockets and cancel keys/workers via an explicit shutdown procedure.
7. Track metrics on connection counts, wait times, byte volumes, error rates, and queue sizes.

Virtual threads simplify blocking logic per connection, **they do not eliminate** file descriptor, memory, or network bandwidth limits.

## 16. Important Socket Options

Common TCP options:

| Option | Example API | Meaning and Notes |
|---|---|---|
| `TCP_NODELAY` | `socket.setTcpNoDelay(true)` | Disables Nagle's algorithm; not automatically faster for every workload |
| `SO_KEEPALIVE` | `socket.setKeepAlive(true)` | Requests TCP-level keepalive; does not replace application heartbeats |
| `SO_RCVBUF` | `socket.setReceiveBufferSize(size)` | Receive buffer size hint; the OS may adjust it |
| `SO_SNDBUF` | `socket.setSendBufferSize(size)` | Send buffer size hint |
| `SO_REUSEADDR` | `server.setReuseAddress(true)` before bind | Enables platform-dependent address reuse policy; not a way to steal a port held by another process |
| `SO_TIMEOUT` | `socket.setSoTimeout(millis)` | Read timeout for blocking InputStream; on `ServerSocket`, accept timeout |

With NIO, configure options via `SocketChannel.setOption(StandardSocketOptions.TCP_NODELAY, true)` or options supported by the channel:

```java
import java.net.StandardSocketOptions;
import java.nio.channels.SocketChannel;

try (SocketChannel channel = SocketChannel.open()) {
    channel.setOption(StandardSocketOptions.TCP_NODELAY, true);
    channel.setOption(StandardSocketOptions.SO_KEEPALIVE, true);
    // Must connect(...) before it can be used as a TCP connection.
}
```

Do not enable every option as a “default optimization pack.” `TCP_NODELAY` affects coalescing of small segments; `SO_KEEPALIVE` has OS-dependent behavior and intervals. Latency, throughput, packet rate, and memory footprint metrics should guide configuration.

## 17. Connection Errors, EOF, and Retry Strategy

| Situation | Common Symptom | Handling Approach |
|---|---|---|
| No server on target port | `ConnectException` or `IOException` on connect | Check endpoint, service discovery, listener status |
| Connect exceeds limit | `SocketTimeoutException` in `Socket.connect(..., timeout)` | Use bounded retries, backoff, overall deadline |
| Read takes too long | `SocketTimeoutException` when `SO_TIMEOUT` is set | Cancel/close or retry per protocol |
| Peer closes write direction normally | `InputStream.read() == -1` or `SocketChannel.read() == -1` | Verify frame completeness, clean up |
| Peer reset or network error | `IOException`/`SocketException` | Classify error, close connection, evaluate retry |
| Non-blocking channel has no data yet | `read() == 0` | Wait for `OP_READ`; do not treat as EOF |
| Non-blocking channel cannot write yet | `write() == 0` | Keep pending buffer, wait for `OP_WRITE` |
| Frame declares invalid length | Application-defined protocol error | Reject and close connection per policy |
| Socket closed yet `isConnected() == true` | `isConnected` only remembers ever having connected | Check closed state and I/O results; do not use as heartbeat |

**Retrying is not always safe.** A write may have been partially received or even processed by the peer before the client observes an error. If the application automatically retries a “debit funds” command without a request ID and idempotency mechanism, the action may execute twice. Separate **transport errors** from **business processing state**.

Do not print entire sensitive request payloads into logs when a protocol error occurs. Enforce log limits and data-protection policies.

## 18. TCP, TLS, and HTTP: Choosing the Right Layer

| Need | Suitable Java 27 API | Notes |
|---|---|---|
| Client calling REST/HTTP or HTTPS | `java.net.http.HttpClient` | Supports HTTP/1.1, HTTP/2, async requests, TLS over HTTPS |
| Raw TCP connection with simple custom protocol | `Socket` + stream I/O | Easy to pair with virtual threads; requires manual framing |
| TCP with event loop/selectable channels | `SocketChannel` + `Selector` | Controls readiness, buffers, and multi-connection state |
| Custom TCP requiring transport security | `SSLSocket` / `SSLServerSocket` or trusted TLS framework | Never implement TLS handshake/ciphers manually |
| Production HTTP server | Standards-compliant HTTP server/framework | Do not write an HTTP parser via ad-hoc `Socket.read` calls |

TCP only transports bytes; **HTTP** also defines methods, URLs/URIs, headers, body framing, status codes, connection reuse, and more. Use `HttpClient` for HTTP instead of assembling request text over TCP—especially when HTTP/2, TLS, redirects, proxies, and timeouts are involved.

Standard HTTP client example:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

try (HttpClient client = HttpClient.newHttpClient()) {
    HttpRequest request = HttpRequest.newBuilder(
                    URI.create("https://example.com"))
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();
    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
    System.out.println(response.statusCode());
}
```

The HTTP example above **requires network access** if executed and is not part of the loopback demo in section 10. In real programs, configure `HttpClient`'s connect timeout, request timeout, redirect policy, and contextual error handling; do not reimplement HTTP framing to replace built-in APIs.

## 19. Comparison Table: Blocking Sockets vs. NIO Selector

| Criterion | `Socket` + Virtual Threads | `SocketChannel` + `Selector` |
|---|---|---|
| Model | One sequential control flow per connection/task | One event loop handling readiness across many connections |
| Read/write | `InputStream`/`OutputStream` | `ByteBuffer`, and `read/write` may return 0 |
| Connect | `connect(address, timeout)` | `connect`/`finishConnect` in non-blocking mode |
| Maintaining parser state | Can be written sequentially and readably | Usually requires a per-connection state machine |
| Partial I/O management | `readFully`/read loops | Buffer position, `flip/compact`, and output queues |
| Practical limits | FDs, buffers, CPU, downstream services | Same; plus state/event-loop management overhead |
| When to consider | I/O-bound services with clear request logic | Integrating with an event loop, many connections, or fine-grained readiness control |

Do not assume one model is **always faster** than the other. Java 27 provides virtual threads so many blocking I/O programs stay structurally simple while serving numerous connections. Non-blocking NIO remains valuable when an event loop with finely managed state and buffers is needed. Evaluate using real workload, connection count, latency, allocations, and operational cost.

## 20. Practice Exercises

**Exercise 1 — Reading full frames.** Using `TcpLifecycleDemo`, change the payload from `"A"` to a long UTF-8 string under 4 KiB. Explain why `DataInputStream.readFully` remains correct if the payload arrives split across multiple reads.

**Exercise 2 — Input limits.** Modify the client to send a header claiming `length = 1_000_000` without sending a body. The server must reject **before allocating** a large buffer and without hanging in `readFully`. Verify the exception and cleanup.

**Exercise 3 — Half-close.** Remove `client.shutdownOutput()` from the demo while keeping `server.input.read()` waiting for EOF before responding. Explain why mutual waiting (deadlock) can occur, then restore the proper protocol.

**Exercise 4 — Readiness.** For a non-blocking `SocketChannel`, list the action when `connect` returns `false`, `read` returns `0`, `read` returns `-1`, and `write` sends only 10 of 100 bytes. Why must you not clear the output buffer after the first write?

**Exercise 5 — Protocol choice.** Design an API for an application making HTTPS calls to an external service. Compare `HttpClient` with creating `SSLSocket` directly. Point out requirements for framing, authentication, redirects, HTTP/2, and error handling.

**Exercise 6 — Backpressure.** Suppose a client sends requests faster than the server can respond. Define limits for queued frames, maximum memory per connection, read-pausing rules, and timeout closing policy.

## 21. Safe TCP Connection Design Checklist

1. **Protocol:** Is message framing length-prefix, delimiter, or a standard protocol? What is the byte limit per frame?
2. **Address:** Are you accidentally binding `0.0.0.0`/all interfaces when loopback is sufficient?
3. **Lifecycle:** Who creates, owns, and closes the listener, accepted sockets, client sockets, Selector, and each buffer?
4. **Partial I/O:** Do all read/write operations check actual bytes transferred, EOF, and zero-read/zero-write?
5. **Timeouts:** Are connect timeout, read/idle timeout, whole-request deadline, and cancellation rules clearly defined?
6. **Half-close:** Does the protocol use `shutdownOutput()`? Can both sides wait indefinitely on each other?
7. **Non-blocking:** Are `connect()/finishConnect()` and `OP_CONNECT/READ/WRITE` states handled properly?
8. **Selector:** Are processed selected keys removed, `OP_WRITE` cleared when no outbound data remains, and busy-spinning prevented?
9. **Resources:** Are concurrent connections, output queues, memory buffers, and task concurrency bounded?
10. **Security:** Does sensitive communication use TLS and proper authentication/authorization?
11. **Retries:** Do operations have idempotency or request IDs sufficient to prevent duplicate execution?
12. **Observability:** Are safe logs, metrics, timeout/error classification, and graceful shutdown in place?
13. **API choice:** If the target is HTTP/HTTPS, is there any valid reason not to use `HttpClient` or a standard framework?

**Conclusion:** Both `Socket` and `SocketChannel` are current TCP approaches in Java 27. What matters most is not picking whichever API sounds “newer,” but understanding **message-boundary-free byte streams, partial I/O, connect/accept, EOF/half-close, timeouts, and resource ownership**. When the protocol and lifecycle are designed explicitly, either blocking I/O with virtual threads or non-blocking I/O with Selector can be the right choice depending on the workload.

## 22. Official References

- [Java SE 27 — `Socket`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/Socket.html): connect timeout, `setSoTimeout`, read/write streams, half-close, and socket options.
- [Java SE 27 — `ServerSocket`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/ServerSocket.html): bind, backlog, accept, close, and timeouts.
- [Java SE 27 — `SocketChannel`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/channels/SocketChannel.html): `connect`/`finishConnect`, blocking mode, `ByteBuffer`, EOF, and shutdown.
- [Java SE 27 — `ServerSocketChannel`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/channels/ServerSocketChannel.html): listening and accepting connections in NIO.
- [Java SE 27 — `Selector`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/channels/Selector.html): multiplexing, selected-key set, and readiness selection.
- [Java SE 27 — `SelectionKey`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/channels/SelectionKey.html): `OP_ACCEPT`, `OP_CONNECT`, `OP_READ`, `OP_WRITE`, and interest operations.
- [Java SE 27 — `ByteBuffer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/ByteBuffer.html): `position`, `limit`, `flip`, `clear`, and `compact`.
- [Java SE 27 — `Thread`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): lifecycle and virtual threads.
- [Java SE 27 — `HttpClient`](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpClient.html): high-level choice for HTTP/HTTPS.
- [Java SE 27 — `SSLSocket`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/net/ssl/SSLSocket.html): socket communication using TLS.
