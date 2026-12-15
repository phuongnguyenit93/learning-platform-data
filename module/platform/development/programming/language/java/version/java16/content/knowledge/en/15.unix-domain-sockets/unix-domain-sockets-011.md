# Detecting EOF, Closing Connections, and Handling Mid-Stream Peer Disconnects

With Unix-domain stream sockets in Java, applications must read until EOF, close channels promptly, and distinguish a normally terminated connection from a message cut off mid-transmission. The `SocketChannel` and `ServerSocketChannel` APIs using `StandardProtocolFamily.UNIX` provide bidirectional communication between processes on the same host without requiring an IP address or TCP port.

The critical detail is that a Unix-domain stream socket transmits a continuous byte stream. A single `read()` does not correspond to a complete message; data can arrive in multiple parts. If a peer closes the connection when the application has received only part of a header or payload, `read()` eventually returns `-1`, yet the application must recognize that the current frame was truncated and treat it as a protocol error.

This lesson belongs to the **Unix-domain sockets** chapter of module **JAVA_VERSION_JAVA16**. Unix-domain socket channels were officially introduced in Java 16 and remain usable in modern Java. The content focuses on stream channels, EOF, half-close, read/write loops, and connection cleanup; no experimental APIs or deprecated techniques are used.

## 1. What Does EOF Mean in a Stream Socket?

When reading from a `SocketChannel`:

| Return value | Meaning |
| --- | --- |
| Positive number | Read that many bytes into `ByteBuffer` |
| `0` | No bytes read right now; common with non-blocking channels, or buffer has no remaining space |
| `-1` | End-of-stream reached on the receive side; peer ended its send side or closed the socket after remaining data was read |

EOF is not a special byte inside the data. It is a signal from the channel indicating no further bytes exist on the receive side. If the peer sent data and then closed output, the receiver can still read all previously sent bytes; only after those bytes are consumed does `read()` return `-1`.

Nor does EOF necessarily mean the peer closed both directions completely. A peer may call `shutdownOutput()` to signal it will send no more data while continuing to read responses. Therefore, interpret `-1` as the end of the incoming data stream on the current channel, not as a general health check of whether the peer process is still alive.

## 2. Detecting EOF in a Read Loop

With a channel in blocking mode, a basic read loop can be written as follows:

```java
ByteBuffer buffer = ByteBuffer.allocate(4096);

try (SocketChannel peer = server.accept()) {
    while (true) {
        buffer.clear();
        int count = peer.read(buffer);

        if (count == -1) {
            System.out.println("Peer sent EOF");
            break;
        }

        if (count == 0) {
            continue;
        }

        buffer.flip();
        while (buffer.hasRemaining()) {
            byte value = buffer.get();
            // Pass byte into the protocol parser.
        }
    }
}
```

In this example:

- `server.accept()` returns a channel representing an accepted connection.
- `peer.read(buffer)` reads bytes from the peer into the buffer.
- `count == -1` indicates the end of the incoming stream.
- `count > 0` indicates there is data to process.
- `try-with-resources` closes the channel when leaving the block, even if an exception occurs.

The example uses blocking mode. With a non-blocking channel, `read()` can return `0` when no data is available; the application must not treat `0` as EOF and should not busy-loop continuously. Register `OP_READ` with a `Selector` and resume when the channel is ready.

## 3. Clean EOF vs. Mid-Transmission Truncated Messages

An application protocol must define message boundaries. Unix-domain stream sockets do not preserve boundaries between sends. For instance, an application sends a frame consisting of:

```text
+----------------------+---------------------------+
| Header: 4 byte length| Payload: length bytes     |
+----------------------+---------------------------+
```

Suppose the header declares a 100-byte payload. If the peer sends only 40 bytes and closes the connection, the receiver reads the header, reads 40 payload bytes, and then hits EOF. This is not a complete frame.

Distinguish between:

- **EOF between two frames:** the peer finished sending prior frames and closed its send side. This can be a normal protocol termination.
- **EOF mid-header:** fewer than 4 header bytes arrived, so frame length cannot be known. This is a truncated frame.
- **EOF mid-payload:** the header declared a length, yet fewer payload bytes arrived. This is a truncated frame.

If every EOF is treated as a normal termination, the application might silently accept incomplete data. For a length-framed protocol, accept a clean EOF only when zero bytes of the next frame have been read.

## 4. Reading a Complete Frame with ByteBuffer

The function below reads the full number of bytes requested by the buffer. It must be used only on channels in blocking mode:

```java
static boolean readFully(
        SocketChannel channel,
        ByteBuffer destination,
        boolean allowCleanEof) throws IOException {

    if (!channel.isBlocking()) {
        throw new IllegalStateException(
                "readFully requires a blocking channel");
    }

    int startPosition = destination.position();

    while (destination.hasRemaining()) {
        int count = channel.read(destination);

        if (count == -1) {
            boolean noBytesRead =
                    destination.position() == startPosition;

            if (allowCleanEof && noBytesRead) {
                return false;
            }

            throw new EOFException(
                    "Peer closed before the frame was complete");
        }
    }

    return true;
}
```

The `allowCleanEof` parameter permits EOF only if zero bytes have been read into the current buffer. If a partial read occurred before EOF, the function throws `EOFException` to signal a truncated frame.

This function can be used to read a length-prefixed protocol:

```java
private static final int MAX_FRAME_SIZE = 1_048_576;

static void receiveFrames(SocketChannel peer) throws IOException {
    peer.configureBlocking(true);

    while (true) {
        ByteBuffer header = ByteBuffer.allocate(Integer.BYTES);

        // EOF before the first byte of the header: clean termination between frames.
        if (!readFully(peer, header, true)) {
            System.out.println("Peer ended the send stream");
            return;
        }

        header.flip();
        int length = header.getInt();

        if (length < 0 || length > MAX_FRAME_SIZE) {
            throw new IOException("Invalid frame length: " + length);
        }

        ByteBuffer payload = ByteBuffer.allocate(length);

        // EOF when payload is incomplete is always a truncated frame.
        readFully(peer, payload, false);
        payload.flip();
        handleFrame(payload);
    }
}

static void handleFrame(ByteBuffer payload) {
    System.out.println("Received frame with "
            + payload.remaining() + " bytes");
}
```

The `MAX_FRAME_SIZE` limit prevents a peer from declaring an oversized payload that causes the application to allocate memory uncontrollably. In a real application, pick a limit matching the protocol and process resources.

## 5. One Read Does Not Mean All Data Was Received

Avoid writing:

```java
ByteBuffer buffer = ByteBuffer.allocate(1024);
int count = peer.read(buffer);
buffer.flip();
processMessage(buffer);
```

assuming a single read always holds exactly one message. One read may receive part of a header, part of a payload, or more bytes than one message. The right handling is to retain parser state across reads and process a frame only once all bytes required by the framing protocol have arrived.

Common framing strategies:

| Strategy | How boundaries are determined |
| --- | --- |
| Length-prefixed | Header contains the payload byte count |
| Delimiter-based | A delimiter byte sequence terminates the message, e.g., newline |
| Fixed-size | Every message has a fixed size |

With delimiter-based framing, the delimiter itself can also be split across multiple reads. The parser must retain trailing bytes that are not yet sufficient to identify the delimiter. Never assume one `write()` from the peer corresponds to one `read()` on the receiving side.

## 6. Closing Connections with close()

`close()` closes the local channel and releases OS resources associated with it. For an accepted connection, close `SocketChannel` when finished processing the peer's data. For a server, close `ServerSocketChannel` when no longer accepting connections.

Prefer `try-with-resources`:

```java
try (ServerSocketChannel server =
         ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

    server.bind(UnixDomainSocketAddress.of(
            Path.of("/tmp/orders.sock")));

    try (SocketChannel peer = server.accept()) {
        receiveFrames(peer);
    }
}
```

When exiting the block, channels are closed even if `receiveFrames()` throws an exception. In a multi-client server, each accepted channel needs its own lifecycle and cleanup; never let one failing connection leak channels or file descriptors.

If another thread closes a channel while the current thread is blocked in an I/O call, that operation may fail with an exception related to asynchronous channel closure. Design clear shutdown flows and avoid closing channels arbitrarily from multiple places.

## 7. Distinguishing close() from shutdownInput() and shutdownOutput()

`SocketChannel` supports closing a single direction of the connection:

| Operation | Effect |
| --- | --- |
| `close()` | Closes the local channel, terminates both I/O directions, and releases resources |
| `shutdownOutput()` | Stops sending data from the local side; the peer reads remaining sent bytes and then receives EOF |
| `shutdownInput()` | Stops receiving data on the local side; subsequent reads return EOF |

`shutdownOutput()` is useful when the protocol needs to signal "I have finished sending the request" while still waiting for the response. For example, a client sends its request and half-closes the send direction:

```java
try (SocketChannel client =
         SocketChannel.open(StandardProtocolFamily.UNIX)) {

    client.connect(UnixDomainSocketAddress.of(
            Path.of("/tmp/orders.sock")));

    writeFully(client, requestBuffer);
    client.shutdownOutput();

    ByteBuffer response = ByteBuffer.allocate(4096);
    while (true) {
        int count = client.read(response);
        if (count == -1) {
            break;
        }
        if (count > 0) {
            response.flip();
            processResponseBytes(response);
            response.compact();
        }
    }
}
```

After `shutdownOutput()`, the client can still read the response because the receive side was not closed. Do not call `close()` immediately after sending if the protocol still requires receiving a response.

`shutdownInput()` is rarely used in normal flows. Calling it explicitly discards incoming data on the receive side; it is not a way to test whether the peer has closed the connection.

## 8. Writing All Data and Handling Mid-Write Peer Disconnects

`SocketChannel.write()` can also write fewer bytes than remain in the buffer. With a blocking channel, loop until the buffer is consumed:

```java
static void writeFully(
        SocketChannel channel,
        ByteBuffer source) throws IOException {

    if (!channel.isBlocking()) {
        throw new IllegalStateException(
                "writeFully requires a blocking channel");
    }

    while (source.hasRemaining()) {
        channel.write(source);
    }
}
```

If the peer closes its receive side or the connection fails during sending, writing can throw `IOException`. Do not assume the next write will succeed and do not loop endlessly retrying the same buffer. Handle errors at the connection scope, close the channel, and log sufficient details for diagnostics.

A successful write call also does not prove the peer has processed the data. The data may simply have been accepted into the OS send buffer. If the application requires business-level confirmation, the protocol must include an application-layer response or acknowledgement.

## 9. Recognizing Mid-Stream Peer Disconnects

A peer can terminate the connection at several points:

| Time of peer disconnect | Application-side symptom |
| --- | --- |
| Before sending a new frame | EOF right at the start of the header; can be a clean termination |
| While sending header | EOF after a partial header; invalid frame |
| While sending payload | EOF before receiving the declared length; truncated frame |
| While server is sending response | Write may throw IOException; detection timing depends on I/O state |
| After calling shutdownOutput() | Peer sees EOF on request receive side, yet may still read response |

Do not rely solely on `isOpen()` or `isConnected()` to determine whether the peer is still active. Those two methods reflect local channel state; they are not heartbeats and do not verify the remote process is reading or alive.

For protocols that must detect an unresponsive peer within a given period, add application-layer timeouts. You can use non-blocking channels with `Selector` and deadlines; in that case `read()` returning `0` means no data is available at check time, not EOF. Never use busy loops to wait for data.

## 10. Scoping Exceptions to a Single Connection

A server should isolate peer errors so one failing client does not bring down the entire service:

```java
try (SocketChannel peer = server.accept()) {
    try {
        receiveFrames(peer);
    } catch (EOFException e) {
        System.err.println(
                "Peer closed connection mid-frame: " + e.getMessage());
    } catch (IOException e) {
        System.err.println(
                "I/O error with peer: " + e.getMessage());
    }
}
```

In a real server, place this handling block inside the accept loop or a per-client task. When a peer sends an invalid frame or disconnects mid-stream, close that channel, record the error, and continue serving other connections per application policy.

Do not catch all exceptions and ignore them. Ignoring mid-payload EOF can cause the application to treat incomplete data as a valid request. If the error is a protocol violation, record the peer or failed request and terminate only that connection.

## 11. Cleaning Up the Unix Socket File After the Server Closes

When a server binds to a Unix-domain socket path on the filesystem, the socket path may persist after the channel closes. On Linux/macOS, server applications typically delete the socket path they created after closing the server channel:

```java
Path socketPath = Path.of("/tmp/orders.sock");
boolean bound = false;

try (ServerSocketChannel server =
         ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

    server.bind(UnixDomainSocketAddress.of(socketPath));
    bound = true;

    try (SocketChannel peer = server.accept()) {
        receiveFrames(peer);
    }
} finally {
    if (bound) {
        Files.deleteIfExists(socketPath);
    }
}
```

Only delete the path if the process bound successfully and owns that socket path. Do not blindly delete an existing file before binding; the file could belong to another server or be an important regular file. In multi-instance deployments, a unique path selection mechanism and clear socket lifecycle management are required.

The path `/tmp/orders.sock` is an example for Linux/macOS. Choose a location matching the OS, access permissions, and deployment policy. Protect permissions on the socket directory because Unix-domain sockets rely on filesystem permissions to control which processes may connect.

## 12. Blocking vs. Non-Blocking: Never Confuse 0 with EOF

In blocking mode, reads normally wait for data or end of stream. In non-blocking mode, reads can return `0` if no bytes are currently available. Handling patterns differ:

| Blocking channel | Non-blocking channel |
| --- | --- |
| Can loop `read()` until EOF or complete frame | Use `Selector` to wait for `OP_READ` |
| `read()` waits for data while buffer has space | `read()` can return `0` immediately |
| Simple `readFully` helper may fit | Must preserve buffer/parser state across readiness events |
| Should not block a shared event loop | Never spin on `0`; return to selector |

With non-blocking channels, the parser must keep track of the partially read header/payload position. When the selector reports the channel is ready, continue reading into the current buffer; process the frame only when enough bytes have arrived. If `read()` returns `-1`, handle EOF with the same protocol rule as above: mid-frame EOF is truncated data.

## 13. Connection Handling Checklist

- [ ] Use `StandardProtocolFamily.UNIX` and `UnixDomainSocketAddress` for Unix-domain stream channels.
- [ ] Define a framing protocol rather than assuming each read is one message.
- [ ] Distinguish EOF at frame boundaries from EOF mid-header/mid-payload.
- [ ] Use a read-until-complete loop for blocking channels.
- [ ] Handle partial writes using a loop that writes all remaining bytes.
- [ ] Distinguish `close()` from `shutdownOutput()` and `shutdownInput()`.
- [ ] Isolate I/O errors or truncated frames to the scope of that peer connection.
- [ ] Use `try-with-resources` to close channels.
- [ ] Only delete socket paths that the process bound successfully and owns.
- [ ] For non-blocking channels, handle `0` via `Selector` instead of busy-looping.
- [ ] Add application-layer timeouts/acknowledgements if unresponsive peers must be detected.

## Key Takeaways

**In Unix-domain stream sockets, `read()` returns `-1` when the receive side reaches EOF; `0` is not EOF, and one read does not guarantee receiving a complete message.** Define framing, accept clean EOF only between frames, treat EOF mid-header or mid-payload as a truncated frame, and handle `IOException` when a peer disconnects during writes. Use `shutdownOutput()` when signaling end of sent data while still awaiting a response; use `close()` to terminate the channel and release resources. For filesystem socket paths, clean up only paths owned by the process.

## References

- [Oracle Java SE 26 — SocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [Oracle Java SE 26 — ServerSocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html)
- [Oracle Java SE 26 — UnixDomainSocketAddress](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/UnixDomainSocketAddress.html)
- [Oracle Java SE 26 — StandardProtocolFamily](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardProtocolFamily.html)
- [JEP 380 — Unix-Domain Socket Channels](https://openjdk.org/jeps/380)
