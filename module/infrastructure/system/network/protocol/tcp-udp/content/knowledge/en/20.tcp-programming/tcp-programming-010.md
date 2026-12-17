# Socket, ServerSocket, and SocketChannel in Java

## Lesson Objectives

After this lesson, you can:

- Distinguish the roles of `Socket`, `ServerSocket`, `SocketChannel`, and `ServerSocketChannel` in Java.
- Build a basic TCP client/server using `java.net`.
- Read and write data using the byte stream model while properly handling EOF, timeouts, and connection closure.
- Design application-layer framing to determine message boundaries over TCP.
- Use `ByteBuffer` and `SocketChannel` to read/write data in Java NIO.
- Explain blocking I/O, non-blocking I/O, and the role of `Selector`.
- Avoid common mistakes such as assuming one `read()` receives all data, ignoring partial writes, or spawning too many threads.
- Diagnose sockets using Java, OS tools, and Wireshark.

## 1. Map of TCP APIs in Java

Java provides two common API families for TCP programming:

- **Classic I/O (`java.net`):** `Socket` represents a client-side TCP endpoint or an accepted server connection; `ServerSocket` listens for and accepts incoming connections. Data is read/written via `InputStream` and `OutputStream`.
- **NIO (`java.nio.channels`):** `SocketChannel` reads/writes bytes via `ByteBuffer`; `ServerSocketChannel` listens for and accepts connections; `Selector` enables one thread to monitor multiple non-blocking channels.

| Class | Role | Common usage |
|---|---|---|
| `Socket` | A connected TCP endpoint | Client calls `connect()`; server obtains this object from `ServerSocket.accept()`. |
| `ServerSocket` | TCP listening socket | `bind()` to address/port, then call `accept()`. |
| `SocketChannel` | TCP channel, blocking or non-blocking | `read()`/`write()` with `ByteBuffer`; can register with `Selector`. |
| `ServerSocketChannel` | TCP listening channel | `bind()`, `accept()`, can register `OP_ACCEPT`. |
| `Selector` | Event multiplexer for non-blocking channels | Monitors `OP_ACCEPT`, `OP_CONNECT`, `OP_READ`, `OP_WRITE`. |

All of these APIs use TCP. Choosing `Socket` or `SocketChannel` does not turn TCP into a different protocol; the differences lie primarily in the I/O model, concurrency organization, and buffer management.

~~~mermaid
flowchart TD
    A[Java application] --> B{I/O model}
    B --> C[Classic I/O: java.net]
    B --> D[NIO: java.nio.channels]
    C --> E[ServerSocket / Socket]
    E --> F[InputStream / OutputStream]
    D --> G[ServerSocketChannel / SocketChannel]
    G --> H[ByteBuffer]
    G --> I[Selector when non-blocking]
    F --> J[TCP byte stream]
    H --> J
    I --> J
~~~

## 2. TCP Server with `ServerSocket`

A TCP server typically follows these steps:

1. Create a `ServerSocket`.
2. Bind to a local address and port.
3. Call `accept()` to wait for a new connection.
4. Receive a `Socket` representing the accepted connection.
5. Read/write data via the socket's streams.
6. Close the connected socket when done; close `ServerSocket` when stopping the server.

The example below is an echo server using a length-prefix protocol: the client sends a 4-byte length followed by the payload. The server reads the complete frame and echoes back the same structure.

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.net.ServerSocket;
import java.net.Socket;

public class EchoServer {
    private static final int PORT = 8080;
    private static final int MAX_FRAME = 1024 * 1024;

    public static void main(String[] args) throws IOException {
        try (ServerSocket server = new ServerSocket(PORT)) {
            System.out.println("Listening on " + server.getLocalSocketAddress());

            while (true) {
                try (Socket client = server.accept()) {
                    client.setSoTimeout(10_000);
                    System.out.println("Accepted " + client.getRemoteSocketAddress());

                    DataInputStream in = new DataInputStream(client.getInputStream());
                    DataOutputStream out = new DataOutputStream(client.getOutputStream());

                    while (true) {
                        // EOF before the first header byte means a clean end;
                        // EOF while reading the remaining bytes is a truncated header.
                        int firstByte = in.read();
                        if (firstByte == -1) {
                            break;
                        }
                        int length = (firstByte << 24)
                            | (in.readUnsignedByte() << 16)
                            | (in.readUnsignedByte() << 8)
                            | in.readUnsignedByte();

                        if (length < 0 || length > MAX_FRAME) {
                            throw new IOException("Invalid frame length: " + length);
                        }

                        byte[] payload = new byte[length];
                        in.readFully(payload);

                        out.writeInt(payload.length);
                        out.write(payload);
                        out.flush();
                    }
                } catch (IOException clientError) {
                    System.err.println("Client session failed: " + clientError);
                }
            }
        }
    }
}
~~~

This illustrative server handles clients sequentially: while serving one client, the loop does not call `accept()` to serve the next client. Production servers typically hand each `Socket` to a bounded worker or executor so multiple clients can be handled concurrently. Never spawn unbounded threads per connection without resource limits.

`ServerSocket.accept()` in blocking mode waits until a connection arrives or an error/configured timeout occurs. `ServerSocket` can bind to a specific address or wildcard; address selection must match the machine's interfaces and network policy.

## 3. TCP Client with `Socket`

The client creates a `Socket`, connects to the server, and uses streams to exchange data. You can specify a connection timeout with `connect(SocketAddress, timeoutMillis)`. `setSoTimeout()` sets the timeout for reads from `InputStream`.

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class EchoClient {
    public static void main(String[] args) throws IOException {
        byte[] payload = "Xin chao TCP".getBytes(StandardCharsets.UTF_8);

        try (Socket socket = new Socket()) {
            socket.connect(new InetSocketAddress("127.0.0.1", 8080), 3_000);
            socket.setSoTimeout(5_000);

            DataOutputStream out = new DataOutputStream(socket.getOutputStream());
            DataInputStream in = new DataInputStream(socket.getInputStream());

            out.writeInt(payload.length);
            out.write(payload);
            out.flush();

            int responseLength = in.readInt();
            if (responseLength < 0 || responseLength > 1024 * 1024) {
                throw new IOException("Invalid response length: " + responseLength);
            }

            byte[] response = new byte[responseLength];
            in.readFully(response);
            System.out.println(new String(response, StandardCharsets.UTF_8));
        }
    }
}
~~~

`127.0.0.1` is loopback, so the example client connects to a server running on the same machine. Over a network, replace the address with a reachable hostname/IP. Both sides must agree on framing, encoding, and frame size limits.

## 4. TCP Is a Byte Stream: Framing Must Be Defined

TCP does not preserve the boundary of each `write()` call. If a client calls `write()` three times, the server may receive the data in one read, multiple reads, or chunks of varying sizes. Conversely, a single `read()` call can also return fewer bytes than requested.

Therefore, the application must agree on how to delimit messages (framing). Common approaches:

| Framing type | How it works | Notes |
|---|---|---|
| Fixed-length | Every frame has a fixed length | Simple, but can waste space or be hard to extend. |
| Length-prefix | Header states how many payload bytes follow | Must validate length and memory limits before allocating. |
| Delimiter | Frame ends with a delimiter character/sequence | Must escape delimiter if it can appear in data. |
| Close-delimited | EOF/send closure marks end of data | Unsuitable when multiple messages share one connection. |

In the example above, `writeInt(length)` sends a 4-byte integer in big-endian, followed by that exact number of payload bytes. `readInt()` reads all 4 bytes or reports EOF; `readFully()` keeps reading until the full payload arrives or the stream ends abnormally.

Never use `InputStream.available()` to determine total message size. That value is only the number of bytes readable right now without blocking, not the frame length or total remaining bytes on the connection.

### Frame Size Limits

Do not trust lengths sent by peers. Before creating an array or allocating a buffer, verify:

- Length is non-negative.
- Length does not exceed the protocol limit.
- Total size of header + payload does not overflow during calculation.
- A timeout or policy exists if the peer sends a header without sending the full payload.

Frame limits prevent excessive memory allocations or holding sockets indefinitely when peers send incomplete data.

## 5. Reading and Writing with `InputStream` and `OutputStream`

With classic I/O:

- `InputStream.read()` returns the read byte or `-1` when the peer has closed its send side and no data remains.
- `InputStream.read(byte[])` may return fewer bytes than the array length; the application must loop if reading a complete structure.
- `OutputStream.write(byte[])` writes data into the outbound stream; `flush()` requests pushing stream-layer buffered data downward, though it is not a peer ACK.
- Closing `Socket` releases the connection and associated resources.

When decoding text, always specify an explicit charset such as `StandardCharsets.UTF_8`. Never rely on the machine's default charset because client and server may run on different operating systems or locales.

`setSoTimeout(timeoutMillis)` on `Socket` causes `InputStream` reads to throw `SocketTimeoutException` if no data arrives within the timeout. It does not set a timeout on `OutputStream.write()`, nor does it replace connect timeout. `ServerSocket.setSoTimeout()` can bound the wait time of `accept()`.

## 6. Closing Connections and Half-Close

Closing `Socket` releases both transmission directions of the connection. If an application wants to signal it will send no more data while still reading responses, it can call `shutdownOutput()`.

- `shutdownOutput()` closes the socket's send direction; TCP sends FIN after queued data according to stack rules. The peer reads EOF in that direction once pre-FIN bytes are delivered.
- `shutdownInput()` stops receiving data on the socket's inbound direction; subsequent arriving data may be discarded per socket behavior.
- `close()` closes the socket and frees resources; this terminates the socket locally, not a mechanism to wait for peer business processing.

For example: a client sends a request of unknown length, calls `shutdownOutput()` to mark the end of the request, and keeps reading the response until EOF. The server reads the request until EOF, processes it, and sends the response. Both sides must agree on the protocol; if both wait to read with neither closing its send direction or sending more data, the application can deadlock at the protocol layer.

Closing a socket also does not prove the remote application persisted data durably. TCP ACK confirms data at the TCP layer, not business transaction commitment.

## 7. `SocketChannel` and Java NIO

`SocketChannel` is a TCP channel that can operate in blocking or non-blocking mode. Data is read/written through `ByteBuffer` instead of `InputStream`/`OutputStream`.

Opening a channel and connecting in blocking mode:

~~~java
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;

public class ChannelClient {
    public static void main(String[] args) throws Exception {
        try (SocketChannel channel = SocketChannel.open()) {
            channel.connect(new InetSocketAddress("127.0.0.1", 8080));

            ByteBuffer outgoing = ByteBuffer.wrap(
                "hello from channel".getBytes(StandardCharsets.UTF_8)
            );
            while (outgoing.hasRemaining()) {
                channel.write(outgoing);
            }

            ByteBuffer incoming = ByteBuffer.allocate(1024);
            int count = channel.read(incoming);
            if (count == -1) {
                System.out.println("Peer closed its output");
            } else if (count > 0) {
                incoming.flip();
                byte[] bytes = new byte[incoming.remaining()];
                incoming.get(bytes);
                System.out.println(new String(bytes, StandardCharsets.UTF_8));
            }
        }
    }
}
~~~

This example demonstrates a blocking channel and a single read of up to 1024 bytes. One `read()` does not guarantee receiving a complete response; real protocols still need framing and read loops just like classic I/O. The `write()` loop is necessary because a single channel write may write only part of the buffer.

`SocketChannel.open()` creates a channel in blocking mode by default. Call `configureBlocking(false)` to switch to non-blocking mode; non-blocking channels are typically registered with a `Selector`.

## 8. `ByteBuffer`: `flip`, `compact`, and Buffer State

`ByteBuffer` has three critical properties:

- **capacity:** maximum capacity of the buffer.
- **position:** current read/write index.
- **limit:** boundary up to which reads/writes are permitted.

When writing bytes into the buffer, `position` advances. Before reading what was just written, call `flip()` to set `limit` to the current position and reset `position` to 0. After consuming all data, call `clear()` to reuse the buffer. To keep unprocessed trailing bytes and shift them to the front of the buffer, use `compact()`.

~~~mermaid
flowchart LR
    A[write into ByteBuffer] --> B[position advances]
    B --> C[flip]
    C --> D[Read from start to limit]
    D --> E{Unprocessed bytes left?}
    E -->|No| F[clear for next write]
    E -->|Yes| G[compact to keep remainder]
    G --> A
~~~

Example:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);

// Channel or application writes bytes into the buffer.
buffer.put(new byte[] { 10, 20, 30 });

buffer.flip();
while (buffer.hasRemaining()) {
    byte value = buffer.get();
    System.out.println(value);
}

buffer.clear();
~~~

The default byte order of `ByteBuffer` is big-endian, matching network byte order for multi-byte numeric fields. If you change `order()`, both sides must agree on the encoding. `ByteBuffer` does not frame messages automatically; it only manages a byte region.

## 9. Partial Reads and Partial Writes in NIO

With `SocketChannel`:

- `read(buffer)` may read fewer bytes than remaining space in the buffer.
- `read(buffer)` returns `-1` when the peer has closed its send side and the channel has no remaining data.
- In non-blocking mode, `read()` can return `0` if no bytes are currently available.
- `write(buffer)` may write fewer bytes than remaining in the buffer.
- In non-blocking mode, `write()` can return `0` if the channel cannot accept more bytes right now.

Therefore, never assume a single `read()`/`write()` finishes the entire task. For blocking writes, loop until the buffer has no remaining bytes; for non-blocking writes, keep remaining bytes in a buffer and continue when the channel becomes writable.

A complete blocking write pattern:

~~~java
ByteBuffer buffer = ByteBuffer.wrap(payload);
while (buffer.hasRemaining()) {
    int written = channel.write(buffer);
    if (written < 0) {
        throw new IOException("Channel closed while writing");
    }
}
~~~

With a non-blocking channel, that loop would spin continuously when `write()` returns 0. Instead, keep the pending buffer, register `OP_WRITE`, and resume when the selector reports the channel is writable. Once the buffer is drained, clear `OP_WRITE` to prevent the selector from repeatedly waking the thread while the socket remains writable.

## 10. `ServerSocketChannel` and `Selector`

`ServerSocketChannel` is the channel counterpart of a server listener. In blocking mode, `accept()` waits for a connection and returns a `SocketChannel`. In non-blocking mode, `accept()` can return `null` if no new connection is pending.

`Selector` lets one thread monitor multiple non-blocking channels. Common interest ops:

| Operation | Meaning |
|---|---|
| `OP_ACCEPT` | Server channel has a new connection ready to accept. |
| `OP_CONNECT` | Client channel can finish non-blocking connect. |
| `OP_READ` | Channel has data to read or its send direction closed. |
| `OP_WRITE` | Channel can write more data. |

Basic NIO server sequence:

1. Open `Selector` and `ServerSocketChannel`.
2. Call `configureBlocking(false)` on the server channel.
3. Bind address/port and register `OP_ACCEPT`.
4. Call `selector.select()` to wait for events.
5. For acceptable keys, call `accept()`; the new channel must be set to non-blocking before registering.
6. Register `OP_READ` and attach per-client state/buffers.
7. When readable, read data into buffer, parse frames, and handle EOF.
8. When data needs to be written, enqueue it in a write queue and register `OP_WRITE`; handle partial writes until the queue empties.
9. Close keys/channels on peer close or unrecoverable errors.

~~~java
try (Selector selector = Selector.open();
     ServerSocketChannel server = ServerSocketChannel.open()) {

    server.configureBlocking(false);
    server.bind(new InetSocketAddress(8080));
    server.register(selector, SelectionKey.OP_ACCEPT);

    while (true) {
        selector.select();
        var iterator = selector.selectedKeys().iterator();

        while (iterator.hasNext()) {
            SelectionKey key = iterator.next();
            iterator.remove();

            if (!key.isValid()) continue;

            if (key.isAcceptable()) {
                SocketChannel client = server.accept();
                if (client != null) {
                    client.configureBlocking(false);
                    client.register(selector, SelectionKey.OP_READ,
                                    ByteBuffer.allocate(8192));
                }
            } else if (key.isReadable()) {
                SocketChannel client = (SocketChannel) key.channel();
                ByteBuffer buffer = (ByteBuffer) key.attachment();
                int count = client.read(buffer);

                if (count == -1) {
                    key.cancel();
                    client.close();
                } else if (count > 0) {
                    buffer.flip();
                    // Parse/consume bytes; production code must preserve
                    // incomplete frames and queue any response for OP_WRITE.
                    buffer.compact();
                }
            }
        }
    }
}
~~~

This is an illustrative skeleton covering accept/read, not a complete echo server. Production code must parse framing, handle full buffers containing incomplete frames, manage write queues, register/clear `OP_WRITE`, handle `CancelledKeyException`, bound memory, and close resources on errors. Do not run heavy business logic directly on the selector thread because one slow client can stall all other channels.

For non-blocking clients, `connect()` can return `false`; in that case register `OP_CONNECT`, wait for the event, and call `finishConnect()` to complete. Never treat `connect()` returning `false` as a connection error.

## 11. Blocking, Non-Blocking, and Concurrency Models

| Model | Advantages | Costs/limits |
|---|---|---|
| Blocking `Socket` + one thread/connection | Sequential code, easy to understand and debug | Thread count grows with connections; requires executors and load limits. |
| Blocking I/O + thread pool | Easy to integrate business logic; bounds concurrency via pool | Threads can be held waiting on I/O; requires queue and timeout management. |
| Non-blocking `SocketChannel` + `Selector` | One or few threads monitor many connections | Complex state machines; manual handling of partial reads/writes and buffers. |
| Async framework | Can provide event loops, backpressure, and higher-level APIs | Requires understanding the framework's thread model, buffers, and lifecycle. |

No model is universally best. Servers with moderate connection counts and simple workloads can use blocking I/O with a bounded thread pool. Servers with very high concurrency spent mostly waiting on I/O can consider NIO or async frameworks.

Regardless of the model, always bound:

- Concurrent connection counts.
- Worker counts and work queues.
- Frame and per-connection buffer sizes.
- Connect/read/write wait times and business processing deadlines.
- Read/write rates so backpressure propagates to sockets instead of growing unbounded queues.

## 12. Timeouts, Keepalive, and Detecting Broken Connections

Timeouts in Java have distinct scopes:

| Configuration/API | Scope |
|---|---|
| `Socket.connect(address, timeout)` | Limits TCP connection establishment time. |
| `Socket.setSoTimeout(ms)` | Limits wait time for a single read operation on `InputStream`. |
| `ServerSocket.setSoTimeout(ms)` | Limits wait time for `accept()`. |
| `Socket.setKeepAlive(true)` | Requests TCP keepalive per OS policy; not a short business timeout, and probe intervals depend on system configuration. |

With non-blocking `SocketChannel`, applications typically manage deadlines using selector timeouts and connection state tracking. `Socket.setSoTimeout()` is defined for `Socket`'s input stream; do not assume it applies read timeouts to `SocketChannel.read()`.

TCP keepalive can help detect an unresponsive peer or path after long idle periods, but it does not replace application-layer heartbeats if fast failure detection or application responsiveness checks are needed.

## 13. Closing Resources and Error Handling

Sockets and channels hold file descriptors/handles along with kernel buffers. Always close resources using try-with-resources or `finally` to prevent leaks on exceptions.

Errors to handle intentionally:

- `ConnectException`: connection refused or unreachable; check server listener, firewall, and target address.
- `SocketTimeoutException`: read or connect exceeded the configured timeout; a timeout alone does not prove the peer is dead.
- `EOFException`/`read() == -1`: peer closed its send direction or the stream ended; handle per framing and protocol.
- `BindException`: address/port cannot be bound, typically due to port conflict, unavailable local address, or policy.
- `IOException`: general I/O error; log endpoint, connection state, and root cause without logging sensitive payloads.

Never swallow exceptions and continue using a socket as if nothing happened. On severe I/O errors, the connection may no longer be in a safe state to continue; close it and create a new connection per the application's retry/backoff policy.

## 14. Diagnosing Java Sockets

When a client cannot connect or data stalls, inspect from application down to OS and packets:

1. Log local/remote endpoints using `getLocalSocketAddress()` and `getRemoteSocketAddress()` or equivalent `getsockname()`.
2. Verify the server bound the right address/port and is calling `accept()`.
3. Check timeouts, thread pools, queues, and worker states.
4. Check framing: is the length prefix valid, is the parser awaiting the full payload, and do both ends use the same byte order/charset?
5. With NIO, check buffer position/limit, partial writes, `OP_WRITE`, and selected key cancellation.
6. Use `ss` or OS tools to inspect socket states and endpoints.
7. Use Wireshark to identify handshakes, retransmissions, FIN/RST, RTT, and which direction stalled.

On Linux:

~~~bash
ss -ltnp
ss -tnp
~~~

`ss -ltnp` shows TCP listeners; `ss -tnp` shows TCP connections and owning processes given sufficient privileges. On Windows PowerShell:

~~~powershell
Get-NetTCPConnection
Get-NetTCPConnection -State Listen
~~~

In Wireshark, useful display filters:

| Filter | Purpose |
|---|---|
| `tcp.flags.syn == 1` | Track SYN and SYN-ACK in handshakes. |
| `tcp.flags.fin == 1` | Find FIN segments when one connection direction closes. |
| `tcp.flags.reset == 1` | Find RSTs and investigate abnormal resets. |
| `tcp.analysis.retransmission` | Find retransmissions flagged by Wireshark. |
| `tcp.stream == 0` | Restrict analysis to a single TCP stream. |

Packet captures show network behavior, but do not directly reveal which Java thread is blocked. Correlate packet timestamps with application logs, thread dumps, queue depths, and metrics to pinpoint root causes.

## 15. Common Misconceptions

- **"`ServerSocket` is the socket for each client."** `ServerSocket` listens; each `accept()` returns a separate `Socket` for the accepted connection.
- **"`SocketChannel` is UDP because it is in NIO."** `SocketChannel` is a TCP stream channel; NIO UDP uses `DatagramChannel`.
- **"One `read()` receives a full message."** TCP is a byte stream; `read()` can return fewer bytes and applications must parse framing.
- **"One `write()` always sends the entire buffer."** `SocketChannel.write()` can write partially; check `hasRemaining()` and continue properly.
- **"`flush()` is a TCP ACK."** Flush pushes stream-layer buffers downward; it does not prove the peer received or processed data.
- **"UDP `connect()` and TCP `connect()` are the same."** UDP connect only sets a default peer; TCP connect performs connection establishment.
- **"`setSoTimeout()` sets timeouts for all socket operations."** It applies to reading `Socket`'s `InputStream`; connect timeouts and NIO deadlines are managed separately.
- **"Non-blocking writes can loop until the buffer drains immediately."** If `write()` returns 0, wait for `OP_WRITE` instead of busy-looping.
- **"TCP ACK means business processing finished."** ACK confirms bytes at the TCP layer; applications need separate responses/acknowledgments for business transactions.

## Key Takeaways

`ServerSocket` listens and `accept()` returns a `Socket` per connection; clients use `Socket.connect()` and read/write via streams. TCP is a byte stream, so Java applications must define framing and always handle partial reads, EOF, timeouts, and resource cleanup. `SocketChannel`/`ServerSocketChannel` provide NIO with `ByteBuffer`; `Selector` monitors many non-blocking channels but requires careful management of state, partial reads/writes, and buffers. Choose blocking I/O with a bounded executor for simpler code, or NIO/async for large numbers of I/O-bound connections; in every case, bound queues, buffers, and timeouts. When diagnosing issues, combine endpoints/socket states, application logs, thread/queue metrics, and packet captures.
