# Handling Partial Reads, Partial Writes, and ByteBuffer in Protocols

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Unix-domain sockets. Java 16 standardized Unix-domain socket channels in NIO, enabling applications to communicate over filesystem socket addresses via `UnixDomainSocketAddress`, `ServerSocketChannel`, and `SocketChannel`. These channels transmit data as a byte stream: one read may receive only part of a header or payload, while one write may send only part of a buffer. This lesson guides building protocol framing, handling partial reads/writes with `ByteBuffer` in blocking and non-blocking modes, detecting mid-frame EOF, and validating data before passing it to the application layer.

## Objectives

After this lesson, you can:

- Open a Unix-domain socket server and client using standard APIs from Java 16.
- Understand why read/write call boundaries are not message boundaries.
- Design a protocol with a length header and frame size limits.
- Use loops to read complete headers/payloads and write complete frames in blocking mode.
- Maintain read state when a non-blocking channel receives only partial data.
- Use `flip()`, `clear()`, and `compact()` properly according to buffer state.
- Manage write queues and `OP_WRITE` so unsent data is not lost.
- Distinguish clean EOF from connections closed mid-header or mid-payload.
- Test fragmentation, frame coalescing, malformed data, and resource limits.

## 1. A Unix-Domain SocketChannel Is a Byte Stream

Java 16 added Unix-domain socket support to NIO stream channels. The server opens a channel with `StandardProtocolFamily.UNIX`, binds to a file-system address, and accepts connections. The client opens a `SocketChannel` of the same protocol family and connects to that address.

Server initialization example:

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.file.Files;
import java.nio.file.Path;

Path directory = Files.createTempDirectory("uds-demo-");
Path socketPath = directory.resolve("orders.sock");

try (ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
    server.bind(UnixDomainSocketAddress.of(socketPath));

    try (SocketChannel connection = server.accept()) {
        // Read and write data via connection.
    }
} finally {
    Files.deleteIfExists(socketPath);
    Files.deleteIfExists(directory);
}
```

Client connecting to the same address:

```java
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;

Path socketPath = Path.of("/path/to/private-directory/orders.sock");

try (SocketChannel channel =
             SocketChannel.open(StandardProtocolFamily.UNIX)) {
    channel.connect(UnixDomainSocketAddress.of(socketPath));
    // Send requests and receive responses.
}
```

These examples use standard Java 16+ APIs. The ability to open Unix-domain sockets depends on the OS and NIO provider; if unsupported by the platform, opening the channel may fail. The address is a socket path on the filesystem, so directory permissions, socket permissions, path length limits, and old socket file cleanup are deployment responsibilities.

Only delete socket paths owned by the application inside a dedicated directory. Never arbitrarily delete an existing path because it may be another process's socket.

### 1.1. Streams Do Not Preserve Message Boundaries

Unix-domain `SocketChannel` has stream semantics like TCP sockets. Suppose an application sends two frames:

```text
[HEADER A][PAYLOAD A][HEADER B][PAYLOAD B]
```

The receiver has no guarantee that one `read()` returns exactly one frame. A single read might receive:

- Only part of a header.
- A full header with only a few bytes of payload.
- The remainder of a payload.
- One full frame and part of the next frame.
- Multiple frames concatenated in a single read.

Likewise, one `write()` may send fewer bytes than remain in the buffer. Thus, the application must define message boundaries and maintain state for unread or unwritten data.

Do not write logic assuming "each read is one request." That may appear to work in some test runs, yet it is not part of a stream channel's contract.

## 2. Defining Framing for the Protocol

A common approach uses length-prefixed frames: a fixed-length header states how many bytes the payload contains.

In this lesson, the protocol uses a 4-byte big-endian header:

```text
+----------------------+---------------------------+
| Length: 4 bytes      | Payload: Length bytes     |
+----------------------+---------------------------+
| Big-endian int       | UTF-8 or binary payload   |
+----------------------+---------------------------+
```

For example, the 5-byte UTF-8 payload `HELLO`:

```text
00 00 00 05 48 45 4C 4C 4F
|-----------| |-----------|
  length=5       payload
```

The header holds the byte length, not character count. In UTF-8, a character can take multiple bytes; never compute length using `String.length()`.

The protocol must clearly specify:

- Header size and byte order.
- Unit of length: bytes or characters.
- Maximum frame size.
- How negative or over-limit lengths are handled.
- Payload encoding if the payload is text.
- Behavior when a peer closes the connection mid-frame.
- Rules for version, message type, or correlation ID if needed by the application.

This example uses a 1 MiB limit for illustration. Applications must pick a limit matching their resources and real protocol.

### 2.1. Validating Length Before Allocation

Never allocate a buffer directly from an unvalidated length sent by a peer. If a header claims several gigabytes, immediate allocation can exhaust the heap.

Minimal rule:

```java
private static final int HEADER_BYTES = Integer.BYTES;
private static final int MAX_FRAME_BYTES = 1024 * 1024;

static void validateLength(int length) throws IOException {
    if (length < 0 || length > MAX_FRAME_BYTES) {
        throw new IOException("Invalid frame length: " + length);
    }
}
```

A protocol can use unsigned lengths or multi-field headers, provided both sides agree on interpretation. This example uses a signed 32-bit integer and rejects negative values.

## 3. Building and Sending a Frame in Blocking Mode

When sending a frame, write the length first and then the payload into the same `ByteBuffer`. Then call `flip()` to switch the buffer from write mode to read mode before sending.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.SocketChannel;

final class BlockingFrameWriter {
    private static final int MAX_FRAME_BYTES = 1024 * 1024;

    static void writeFrame(SocketChannel channel, byte[] payload)
            throws IOException {
        if (!channel.isBlocking()) {
            throw new IllegalArgumentException(
                    "This method requires a blocking channel");
        }
        if (payload.length > MAX_FRAME_BYTES) {
            throw new IOException("Frame is too large");
        }

        ByteBuffer frame = ByteBuffer
                .allocate(Integer.BYTES + payload.length)
                .order(ByteOrder.BIG_ENDIAN);

        frame.putInt(payload.length);
        frame.put(payload);
        frame.flip();

        while (frame.hasRemaining()) {
            channel.write(frame);
        }
    }
}
```

The crucial detail is the `while (frame.hasRemaining())` loop. One `write()` call does not necessarily consume the whole buffer. On each successful write, the buffer's position advances by the number of bytes sent. The loop continues from the new position until the entire frame is sent.

Do not call `clear()` between write calls. `clear()` resets position to 0 and would re-send already-transmitted data. Also do not call `flip()` repeatedly inside the loop, as that alters the remaining byte range to send.

### 3.1. Why Does Blocking Mode Still Have Partial Writes?

Blocking mode means the operation can wait when the channel is not ready. It does not mean one write call always transmits the whole buffer. The socket may accept only part of the data on the current call, so the caller must still check `hasRemaining()` and continue writing.

With a non-empty buffer on a blocking `SocketChannel`, the call normally waits until at least one byte is written or an error occurs. If the channel is configured non-blocking, `write()` can return 0; in that case never use this blocking loop because it can create a busy loop.

## 4. Reading Complete Header and Payload in Blocking Mode

A frame has two parts to read in full: a 4-byte header and the payload according to the length in the header. `readFully` continues reading until the buffer is full or the connection ends.

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.SocketChannel;

final class BlockingFrameReader {
    private static final int MAX_FRAME_BYTES = 1024 * 1024;

    static byte[] readFrame(SocketChannel channel) throws IOException {
        if (!channel.isBlocking()) {
            throw new IllegalArgumentException(
                    "This method requires a blocking channel");
        }

        ByteBuffer header = ByteBuffer
                .allocate(Integer.BYTES)
                .order(ByteOrder.BIG_ENDIAN);

        // EOF before the first byte of the header is a clean end of stream.
        if (!readFully(channel, header, true)) {
            return null;
        }

        header.flip();
        int length = header.getInt();

        if (length < 0 || length > MAX_FRAME_BYTES) {
            throw new IOException("Invalid frame length: " + length);
        }

        ByteBuffer body = ByteBuffer.allocate(length);
        readFully(channel, body, false);

        return body.array();
    }

    private static boolean readFully(
            SocketChannel channel,
            ByteBuffer target,
            boolean allowCleanEof
    ) throws IOException {
        int totalRead = 0;

        while (target.hasRemaining()) {
            int count = channel.read(target);

            if (count == -1) {
                if (allowCleanEof && totalRead == 0) {
                    return false;
                }
                throw new EOFException("Connection closed inside a frame");
            }

            totalRead += count;
        }

        return true;
    }
}
```

`readFully()` does not assume one read returns all bytes. For example, a 4-byte header might arrive across four reads of one byte each. A 100-byte payload may also arrive in multiple chunks.

The method returns `null` only when the peer closes the connection before sending any byte of a new header. If a partial header was received before EOF, or a complete header was received with an incomplete payload before EOF, that is a truncated frame and must fail with an error.

A payload of length 0 is valid in this example: `ByteBuffer.allocate(0)` has no bytes left to read, so the result is an empty array.

### 4.1. Converting Payload to Text

Decode text only after the complete payload is received. A UTF-8 character can be split across two `read()` calls. Decoding fragments independently can leave the trailing byte of the first fragment as the leading byte of a multi-byte character and corrupt it.

```java
import java.nio.charset.StandardCharsets;

byte[] payload = BlockingFrameReader.readFrame(channel);

if (payload != null) {
    String message = new String(payload, StandardCharsets.UTF_8);
}
```

`new String` uses replacement behavior for invalid UTF-8 byte sequences. If the protocol requires rejecting malformed text encoding, use `CharsetDecoder` with `CodingErrorAction.REPORT` instead of silently replacing bad bytes.

## 5. Complete Blocking Flow on the Client Side

A client can use `SocketChannel` in default blocking mode. It sends one frame and reads one response frame:

```java
import java.io.EOFException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

Path socketPath = Path.of("/tmp/orders.sock");

try (SocketChannel channel =
             SocketChannel.open(StandardProtocolFamily.UNIX)) {
    channel.connect(UnixDomainSocketAddress.of(socketPath));

    byte[] request = "CREATE ORDER".getBytes(StandardCharsets.UTF_8);
    BlockingFrameWriter.writeFrame(channel, request);

    byte[] response = BlockingFrameReader.readFrame(channel);
    if (response == null) {
        throw new EOFException("Server closed without a response");
    }

    System.out.println(new String(response, StandardCharsets.UTF_8));
}
```

The server can call `BlockingFrameReader.readFrame()` in a loop to handle multiple frames on the same connection. When the client closes cleanly between two frames, the method returns `null` and the server ends the loop.

If the server calls `read()` just once after `accept()`, it could receive a partial header and process incomplete data. Let the framing logic handle message assembly.

## 6. Non-Blocking: Maintaining State Between Readiness Events

In non-blocking mode, `read()` and `write()` can return 0 when no bytes can currently be transferred. Selector notifies when a channel is readable or writable; it does not guarantee a complete frame is ready.

Each connection must keep its own state:

- Header buffer and received position.
- Length of the current frame.
- Payload buffer and received byte count.
- Queue of frames pending transmission.
- Currently writing buffer and its position.

Do not recreate the header or payload buffer on every `OP_READ`. Doing so discards bytes received in earlier readiness cycles.

### 6.1. State for a Connection

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayDeque;
import java.util.Queue;

final class ConnectionState {
    final ByteBuffer header = ByteBuffer
            .allocate(Integer.BYTES)
            .order(ByteOrder.BIG_ENDIAN);

    ByteBuffer body;

    final Queue<ByteBuffer> outbound = new ArrayDeque<>();
}
```

Header and body are kept in write mode while receiving. Position indicates how many bytes have accumulated; once a buffer is full, call `flip()` to read the length or payload.

### 6.2. Reading Multiple Frames While Retaining Partial Data

The method below is invoked when the selector reports `OP_READ`. It reads until the channel returns 0, dispatches every complete frame, and keeps any incomplete frame in state.

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.SocketChannel;
import java.util.function.Consumer;

final class NonBlockingFrameReader {
    private static final int MAX_FRAME_BYTES = 1024 * 1024;

    static void readAvailable(
            SocketChannel channel,
            SelectionKey key,
            ConnectionState state,
            Consumer<byte[]> onFrame
    ) throws IOException {
        while (true) {
            ByteBuffer target =
                    state.body == null ? state.header : state.body;

            int count = channel.read(target);

            if (count == -1) {
                boolean partialFrame =
                        state.body != null || state.header.position() != 0;

                if (partialFrame) {
                    throw new EOFException(
                            "Connection closed inside a frame");
                }

                key.cancel();
                channel.close();
                return;
            }

            if (count == 0) {
                return; // Wait for the next OP_READ.
            }

            if (state.body == null && !state.header.hasRemaining()) {
                state.header.flip();
                int length = state.header.getInt();
                state.header.clear();

                if (length < 0 || length > MAX_FRAME_BYTES) {
                    throw new IOException("Invalid frame length: " + length);
                }

                if (length == 0) {
                    onFrame.accept(new byte[0]);
                } else {
                    state.body = ByteBuffer.allocate(length);
                }

                continue;
            }

            if (state.body != null && !state.body.hasRemaining()) {
                state.body.flip();

                byte[] payload = new byte[state.body.remaining()];
                state.body.get(payload);
                state.body = null;

                onFrame.accept(payload);
            }
        }
    }
}
```

This method can read a partial header and return when `read()` returns 0. The next `OP_READ` continues writing into that same header buffer. When the header is full, the code reads the length, checks limits, and transitions to the body buffer. When the body is full, the code emits the complete frame and loops back to read the next frame's header.

The loop also handles the case where multiple frames are already waiting in the socket receive buffer: after emitting the first frame, it continues reading the next frame until `read()` returns 0.

If the peer closes the connection while a header or body is incomplete, the code throws `EOFException`. If EOF occurs right between two frames, state holds no partial bytes and the connection closes cleanly.

### 6.3. Selector and Registering OP_READ

When accepting a non-blocking connection, configure the channel before registering with the selector:

```java
channel.configureBlocking(false);

ConnectionState state = new ConnectionState();
SelectionKey key = channel.register(
        selector,
        SelectionKey.OP_READ,
        state
);
```

When a key is readable, retrieve state from the attachment and call `readAvailable`. Never share one `ConnectionState` across multiple connections; each channel has its own header, body, and outbound queue.

If the `onFrame` callback performs lengthy work, consider offloading business work to an executor so the event loop is not blocked. Updates to the key's interest set and queue must follow the thread-ownership model chosen for the selector.

## 7. Non-Blocking Write: Retaining Unsent Buffer Data

With a non-blocking channel, `write()` may send a partial buffer or return 0. After the call, the buffer's position reflects the bytes sent. Do not discard the buffer until `hasRemaining()` returns false.

When enqueuing a frame, create a complete buffer in read mode:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.SelectionKey;

final class NonBlockingFrameWriter {
    private static final int MAX_FRAME_BYTES = 1024 * 1024;

    static void enqueue(
            SelectionKey key,
            ConnectionState state,
            byte[] payload
    ) throws IOException {
        if (payload.length > MAX_FRAME_BYTES) {
            throw new IOException("Frame is too large");
        }

        ByteBuffer frame = ByteBuffer
                .allocate(Integer.BYTES + payload.length)
                .order(ByteOrder.BIG_ENDIAN);

        frame.putInt(payload.length);
        frame.put(payload);
        frame.flip();

        state.outbound.add(frame);
        key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
    }
}
```

When the selector signals `OP_WRITE`, write from the head of the queue:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.SocketChannel;

final class NonBlockingFrameFlusher {
    static void flush(
            SocketChannel channel,
            SelectionKey key,
            ConnectionState state
    ) throws IOException {
        while (!state.outbound.isEmpty()) {
            ByteBuffer current = state.outbound.peek();

            channel.write(current);

            if (current.hasRemaining()) {
                break; // Partial write or write returned 0.
            }

            state.outbound.remove();
        }

        if (state.outbound.isEmpty()) {
            key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
        } else {
            key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
        }
    }
}
```

If the head buffer still has remaining bytes after `write()`, keep it in the queue and wait for the next `OP_WRITE`. If the buffer is drained, remove it and proceed to the next frame.

Only register `OP_WRITE` when there is actually data waiting to be sent. Sockets are almost always writable; keeping `OP_WRITE` enabled continuously can wake up the event loop repeatedly even with nothing to send.

When the queue becomes empty, clear `OP_WRITE` from the interest set. When enqueuing a new frame, enable it again.

### 7.1. Minimal Event Loop

Key handling typically looks like:

```java
if (key.isReadable()) {
    NonBlockingFrameReader.readAvailable(
            channel,
            key,
            state,
            payload -> handleFrame(payload)
    );
}

if (key.isValid() && key.isWritable()) {
    NonBlockingFrameFlusher.flush(channel, key, state);
}
```

`handleFrame` is the application's business processing. If the callback adds a response to the queue, call `NonBlockingFrameWriter.enqueue()` to enable `OP_WRITE`. In multi-threaded applications, do not mutate `interestOps` arbitrarily from other threads; dispatch back to the selector thread or use `wakeup()` per the chosen architecture.

## 8. flip, compact, and an Accumulation Buffer

The state machine examples above use one buffer for the header and one for the payload. An alternative is using a single accumulation buffer for all incoming bytes. In that approach, `flip()` switches to reading, the parser extracts complete frames, and `compact()` retains the incomplete tail.

Cycle:

```text
Read mode (reading data from channel)
        |
        v
flip() -> parse complete frames
        |
        v
Retain bytes of incomplete frame
        |
        v
compact()
        |
        v
Write mode (accepting more bytes)
```

Parser logic example for a flipped buffer:

```java
input.flip();

while (input.remaining() >= Integer.BYTES) {
    input.mark();

    int length = input.getInt();
    validateLength(length);

    if (input.remaining() < length) {
        input.reset(); // Keep the header intact to re-parse next time.
        break;
    }

    byte[] payload = new byte[length];
    input.get(payload);
    handleFrame(payload);
}

input.compact();
```

If fewer than 4 header bytes are present, the loop reads nothing and `compact()` preserves all bytes. If the header is complete but the payload is incomplete, `reset()` restores position before the header; `compact()` retains both header and partial payload for the next parse pass.

The accumulation buffer must be large enough to hold the largest valid frame plus its header. Otherwise, a valid frame exceeding capacity could fill the buffer while the parser still lacks enough data to process it. In that case, controlled buffer growth or the separate header/body state machine shown earlier is needed.

### 8.1. Do Not Call clear When Retaining Partial Data

`clear()` resets position to 0 and limit to capacity. It does not preserve the boundary of unprocessed data. If a parser has received part of a payload and calls `clear()`, those bytes are lost from logical state and the frame cannot be reassembled correctly.

Use `compact()` when remaining bytes must be kept at the front of the buffer to append subsequent data. Use `clear()` only when all current bytes have been processed or intentionally discarded.

## 9. EOF, Timeouts, and Protocol Errors

EOF has different meanings depending on where it occurs:

| EOF timing | Interpretation |
|---|---|
| Before the first byte of a new header | Peer closed the connection between frames; clean termination |
| After a partial header | Frame truncated; incomplete protocol |
| After header but before full payload | Frame truncated; incomplete protocol |
| After a complete payload | Frame fully received; next read may yield clean EOF |

Never wait indefinitely if the protocol requires a response deadline. Blocking channels can hang when a peer stalls between header and payload. Applications need protocol-level timeouts, deadline management, or non-blocking selectors enforcing per-connection/per-frame deadlines.

In non-blocking mode, if a frame has started yet fails to complete within the configured deadline, close the connection or apply the recovery policy defined by the protocol. Never hold incomplete buffers indefinitely because each connection consumes memory.

### 9.1. Handling Invalid Lengths

When a length is negative or exceeds `MAX_FRAME_BYTES`, reject the frame right after reading the header. Do not attempt to allocate the payload, and do not try to interpret subsequent bytes as a new frame because stream synchronization is lost.

Typical choices are closing the connection and logging a protocol error. Never respond by allocating a buffer larger than the limit simply because a peer asked for it.

### 9.2. Distinguishing I/O Errors from Payload Errors

`IOException` can occur when the socket closes, access is denied, or a system error happens. Protocol errors arise from bad headers, invalid lengths, or mid-frame EOF. Decoding errors arise when a payload is not valid UTF-8.

Keeping error classes distinct aids logging and appropriate responses. Do not collapse every error into an empty payload, as that obscures the root cause and can mask protocol violations.

## 10. Deliberately Testing Partial Reads and Writes

Partial I/O depends on socket state and scheduling, so an integration test that sends only a small payload may never reproduce fragmentation. Test the parser and writer with controlled byte chunks, and complement that with integration tests over real sockets.

Cases to cover:

- Header arriving as 1 + 3 bytes.
- Payload arriving across multiple chunks.
- Two frames arriving back-to-back in a single read.
- Complete header yet incomplete payload.
- EOF mid-header.
- EOF mid-payload.
- Negative or over-limit length.
- Write consuming only part of a buffer.
- Non-blocking write returning 0 with the queue retaining the remainder.

### 10.1. Testing the Parser in Chunks

With a state machine, byte-feeding logic can be decoupled from `SocketChannel` for deterministic tests. Each step feeds a byte chunk into state and runs the parser. For example, a framed message with length header 5 and payload `HELLO`:

```text
Step 1: 00
Step 2: 00 00 05 48
Step 3: 45 4C
Step 4: 4C 4F
Result: one HELLO payload after step 4
```

The parser must not emit a frame on step 1, 2, or 3. It emits the frame only after receiving all 4 header bytes and all 5 payload bytes.

With an accumulation buffer, tests must verify `compact()` retains unprocessed bytes properly. With a header/body state machine, tests must verify the respective buffer positions persist across calls.

### 10.2. Testing the Writer with a Simulated Buffer

Frame enqueuing can be separated from channel operations to inspect buffer state. In integration tests, use real socket channels and sufficiently large payloads to give partial writes a chance to occur, without assuming the OS will deterministically produce partial writes on every run.

To deterministically verify that the queue retains remaining data, abstract the write operation behind a small interface or test adapter that caps bytes consumed per call. The test must verify position advances by bytes written and the frame is removed from the queue only when the buffer has no remaining bytes.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating each `read()` as a message | Framing breaks when header/payload split or frames coalesce | Define a header and parser state |
| Calling `write()` once and discarding the buffer | Trailing frame bytes may not be sent | Loop until empty in blocking; keep queue in non-blocking |
| Calling `clear()` after a partial read | Already-received incomplete frame bytes are lost | Use header/body state or `compact()` |
| Calling `flip()` again on every readiness event | Reads wrong byte range or loses state | Only flip when switching from write mode to read mode |
| Allocating from an unvalidated length | Heap can be exhausted | Validate length against protocol limits |
| Decoding UTF-8 chunk by chunk arbitrarily | Multi-byte characters can be corrupted | Decode after full payload or use a stateful decoder |
| Keeping `OP_WRITE` enabled continuously | Selector may busy-wake | Enable only while the outbound queue is non-empty |
| Removing a frame from queue after partial write | Unsent bytes are lost | Retain buffer until `hasRemaining()` is false |
| Not separating clean EOF from mid-frame EOF | Accepts truncated data | Track header/body state |
| Sharing one state across multiple connections | Mixes bytes between clients | Give each channel its own state |
| Assuming blocking mode guarantees a full write | Frames can be sent incomplete | Always loop on `hasRemaining()` |
| Assuming UNIX sockets exist on every OS | App may fail to open channel | Check platform/provider support |

## 12. Protocol Implementation Checklist

Before shipping a Unix-domain socket protocol into an application, verify:

1. Does the target platform support `StandardProtocolFamily.UNIX`?
2. Is the socket path inside a dedicated directory with appropriate permissions?
3. Does the protocol have explicit framing headers and fixed byte order?
4. Is length validated before allocating buffers?
5. Do blocking reads read complete headers and payloads?
6. Do blocking writes continue until buffers are exhausted?
7. Does non-blocking state retain partial buffers across readiness events?
8. Are `flip()`, `compact()`, and `clear()` used properly for each state?
9. Is `OP_WRITE` enabled only while data awaits sending?
10. Is mid-frame EOF detected and handled as an error?
11. Are UTF-8 payloads decoded only after full reassembly?
12. Are fragmentation, coalescing, invalid lengths, and partial writes tested?
13. Are timeouts/deadlines and per-connection memory limits enforced?
14. Is the socket path cleaned up safely when the server stops?

## 13. Practice Exercises

**Exercise 1 — Framing:** Design a frame with a 4-byte big-endian length and UTF-8 payload. Write encode/decode functions and test a payload containing Vietnamese characters.

**Exercise 2 — Blocking I/O:** Implement `readFully()` and `writeFrame()`. Test EOF before header, EOF mid-header, and EOF mid-payload.

**Exercise 3 — Partial reads:** Feed a header across multiple chunks and a payload across multiple chunks. Write a test proving the parser emits a frame only when all data arrives.

**Exercise 4 — Non-blocking write:** Create an outbound queue and simulate writes that send only part of a buffer. Verify the frame remains in the queue until remaining is zero and `OP_WRITE` is cleared when the queue becomes empty.

**Exercise 5 — Coalesced frames:** Send three consecutive frames on the same connection. Ensure the parser emits all three whether they arrive in one read or across multiple reads.

---

## References

- [JEP 380 — Unix-Domain Socket Channels](https://openjdk.org/jeps/380): Unix-domain socket channel support standardized in Java 16.
- [UnixDomainSocketAddress — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/net/UnixDomainSocketAddress.html): represents a Unix-domain socket address via a path.
- [SocketChannel — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/SocketChannel.html): connecting, reading/writing, blocking and non-blocking modes.
- [ByteBuffer — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/ByteBuffer.html): buffer state, flip, compact, and byte operations.
- [SelectionKey — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/SelectionKey.html): `OP_READ`, `OP_WRITE`, and interest sets.
- [SocketChannel — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html): current channel API and read/write semantics.
- [ByteBuffer — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html): current buffer API.

---

**Key Takeaway:** A Unix-domain `SocketChannel` is a byte stream, not a message queue. One frame can arrive across multiple reads, and one read can contain multiple frames. Define framing, validate length, loop until complete in blocking mode, preserve state and outbound queues in non-blocking mode, and use `flip()`/`compact()` at the right times so unprocessed bytes are never lost.
