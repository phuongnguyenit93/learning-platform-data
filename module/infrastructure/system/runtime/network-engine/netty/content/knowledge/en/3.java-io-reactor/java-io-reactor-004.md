# Partial Read, Partial Write, and State Tracking Responsibility

## 1. Why Might a Single Read or Write Not Finish?

In Java I/O, especially when building servers using the **Reactor** pattern with `Selector` and `SocketChannel` in non-blocking mode, read/write operations often complete only **part** of the desired work. This holds true even when the network is completely healthy.

For example, an application needs to send a **12-byte** frame over TCP. One possible sequence of outcomes is:

```text
Application has 12 bytes to send
  write(buffer) -> 5     7 bytes remaining
  write(buffer) -> 0     no additional bytes sent yet
  [socket becomes writable at a later time]
  write(buffer) -> 7     no application bytes left to write

On the receiving side, those same 12 bytes may arrive as:
  read(buffer) -> 2
  read(buffer) -> 8
  read(buffer) -> 2
```

The number of bytes completed by one `write()` on the sender **does not have to** equal the number of bytes retrieved by one `read()` on the receiver. TCP provides an **ordered byte stream**, preserving neither send-call boundaries nor message boundaries. The operating system may allow only a partial write because little room remains in the send buffer; the receiver may read when only part of the data has arrived.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, understanding both kinds of partial progress helps design asynchronous clients/servers, use `EventLoop` and `Channel` properly, organize pipelines/codecs over TCP, manage `ByteBuf` and backpressure, and avoid stalling the event loop. This knowledge also explains why Netty must manage outbound write queues and decoders must accumulate incomplete data.

**Lesson objectives:** distinguish partial read and partial write; understand Java NIO return values; identify state that must be retained across multiple events; handle `OP_READ`/`OP_WRITE` in Reactor; recognize what Netty handles for you versus what the application remains responsible for.

## 2. The Nature of Partial Read

### 2.1. What Does One Read Return?

`SocketChannel.read(ByteBuffer dst)` reads some bytes from the socket into the remaining space of the buffer and returns an integer:

| Return value | Meaning | How to handle |
| --- | --- | --- |
| `n > 0` | Exactly `n` bytes were placed into the buffer; `position` advances accordingly | Parse the received bytes; retain any incomplete remainder of a frame |
| `n == 0` | This call transferred no additional bytes | On a non-blocking channel, stop the current read loop and wait for a new event; **do not infer EOF** |
| `n == -1` | The peer ended this socket's input stream (end-of-stream) | Execute EOF/half-close policy, handle truncated frames, and clean up resources per protocol |

The read result is also bounded by `dst.remaining()`: if the buffer only has room for 3 bytes, a single `read(dst)` cannot place 10 bytes into it.

Suppose the protocol specifies `[4-byte length][payload]`. One read returns only the first 2 bytes of the header. Returning that result **does not mean** the message is 2 bytes long. The application must keep those 2 bytes, wait until all 4 header bytes arrive, and then continue receiving the exact number of payload bytes.

### 2.2. Partial Read Has Two Levels

- **Socket/buffer level:** a single `read` does not fill the desired `ByteBuffer`. The buffer still lacks bytes even though the socket may be working fine.
- **Protocol level:** the bytes read may contain less than one complete frame, exactly one frame, or multiple frames plus the beginning of the next frame.

For instance, `read() -> 50` tells nothing about how many messages are present. If three messages have lengths 10, 20, and 20 bytes, 50 bytes could form three messages; if the next message is 100 bytes long, 50 bytes are just its beginning.

**Rule:** execute business processing only when a frame is determined to be complete under the **framing rules**. Never use the count of `read()` calls or the `channelReadComplete` callback as a message boundary.

### 2.3. ByteBuffer: Read/Write Positions Must Be Transitioned Properly

`ByteBuffer` uses three key properties: `capacity` (total capacity), `limit` (boundary of the accessible region), and `position` (current index). Typical NIO processing cycle:

```java
int n = channel.read(buffer); // Write received bytes from position to limit
if (n > 0) {
    buffer.flip();             // Switch to reading newly received bytes
    parseAvailableBytes(buffer);
    buffer.compact();          // Keep unconsumed bytes, prepare to receive more
} else if (n == -1) {
    handleEndOfStream(channel);
}
// n == 0: let Reactor wait for the next read event.
```

This is an **illustrative skeleton**, depending on how `parseAvailableBytes` manages incomplete parts:

- `flip()` sets `limit` to the write position and resets `position` to 0.
- The parser may only consume bytes belonging to complete messages; when bytes are missing, it must keep the incomplete portion or store equivalent state.
- `compact()` shifts unread bytes to the start of the buffer and returns it to write mode **without erasing the incomplete bytes**.
- Calling `clear()` right after incomplete parsing discards unfinished data. Failing to `flip()`/`compact()` properly also easily causes reading garbage or skipping bytes.

For frames that may exceed a fixed buffer size, the application needs an accumulator or state machine; it cannot rely on one `ByteBuffer.allocate(1024)` to hold arbitrary frames.

## 3. The Nature of Partial Write

### 3.1. One Write May Transfer Fewer Bytes Than Needed

For `SocketChannel.write(ByteBuffer src)`, the returned count indicates **how many bytes the channel accepted in that write call**:

| Result | Interpretation | Action needed |
| --- | --- | --- |
| `n > 0` and `src.hasRemaining() == true` | Only part of the buffer was written | **Keep the exact same buffer and its position**, wait to write the rest |
| `n == 0` | Cannot write more right now, usually due to lack of space in the non-blocking send path | Keep pending data; register `OP_WRITE` interest and yield control back to Reactor |
| `src.hasRemaining() == false` | All bytes in this buffer have passed through the write call | Pop the next buffer from the queue if present |
| I/O error occurs | Connection or resource encountered an error | Cancel/fail pending operations per policy, close or report error |

After `channel.write(buffer)` writes partially, `ByteBuffer.position()` **has already advanced**. Calling again later with **the same buffer** resumes at the remaining bytes. If the application recreates the buffer from scratch on each call, data may be sent twice. If it prematurely discards the buffer when `write()` returns positive but incomplete, data is lost.

Concrete example:

```text
ByteBuffer contains ABCDEFGHI
position = 0, limit = 9

write -> 4
position = 4, remaining = 5
Bytes left to write: EFGHI

write -> 0
position = 4, remaining = 5
Do not discard the buffer, do not recreate "ABCDEFGHI".

write -> 5
position = 9, remaining = 0
May remove the buffer from the write queue.
```

**Finishing local writes** is not proof that the client has decoded or processed the data. TCP has a kernel send buffer, and data must still travel across the network. If business logic requires confirmation, define an ACK at the application layer.

### 3.2. Why You Should Not Write in an Unbounded Loop

Code like the following is a common mistake in non-blocking mode:

```java
// WRONG: can spin the CPU if write() keeps returning 0.
while (buffer.hasRemaining()) {
    socketChannel.write(buffer);
}
```

If the socket is not currently accepting more bytes, `write()` may return 0 repeatedly. The loop will burn CPU and block I/O handling for other connections on the same Reactor.

The right approach is **save progress and yield control**: the queue holds buffers with remaining bytes, the Selector is configured to watch writability, and the handler resumes when the appropriate event fires.

## 4. Reactor Manages Progress with a State Machine

The Reactor model typically uses one `Selector` watching multiple `SelectableChannel`s. When a channel reports readable, the Reactor invokes the corresponding handler. When outbound data exists and the socket is writable, the Reactor invokes the write handler.

```mermaid
flowchart TB
    S["Selector.select()"]
    E{"Selected key"}
    R["OP_READ<br/>read available bytes"]
    RA{"Frame complete?"}
    B["Keep parser state<br/>wait for next OP_READ"]
    H["Process complete frame<br/>create response"]
    Q["Put response ByteBuffer<br/>into outbound queue"]
    W["Enable OP_WRITE<br/>when bytes pending"]
    WR["OP_WRITE: write head buffer"]
    WW{"Pending bytes left?"}
    K["Keep position/queue<br/>wait for next OP_WRITE"]
    X["Clear OP_WRITE when queue empty"]
    S --> E
    E -->|readable| R
    R --> RA
    RA -->|not enough| B
    RA -->|complete| H
    H --> Q
    Q --> W
    E -->|writable| WR
    WR --> WW
    WW -->|yes| K
    WW -->|empty| X
    B --> S
    W --> S
    K --> S
    X --> S
```

A channel maintains **state across multiple callbacks**. You cannot put all state into local variables of one `isReadable()` call and expect it to survive to the next invocation.

### Connection State Table

| State to keep | Meaning | When it changes |
| --- | --- | --- |
| `headerBuffer` / header read index | How many frame-header bytes have arrived | On each partial header read |
| `payloadBuffer` / remaining payload bytes | Which message is being received, how many bytes arrived | After header completes and during payload reads |
| `outboundQueue` | Buffers containing bytes not yet fully written to the channel | When producing responses, partial writes, or complete writes |
| `ByteBuffer.position()/limit()` | Address of the next byte for read/write | After `read/write` results and `flip/compact` |
| `SelectionKey.interestOps()` | When the Reactor cares about read/write | When write queue transitions between empty and non-empty |
| Close state, EOF, timeout | Whether connection is still valid or has a truncated message | On peer close, I/O error, expiry, or active close |

State can be attached via `SelectionKey.attach(connectionState)`, or stored in another connection-management structure. In a single-threaded Reactor, read and write handlers for the same channel typically run sequentially on **one selector thread**; if state is passed to another thread pool, proper synchronization and thread-safe updates to `interestOps`/queues are required.

## 5. Using OP_READ and OP_WRITE Properly

### 5.1. `OP_READ`: One Event Does Not Guarantee One Message

A `SelectionKey` with `isReadable() == true` indicates the channel is readable or has a condition to handle, not that an application frame is complete. The handler should read available bytes and feed them into the stateful parser. If `read()` returns 0, or enough work has been done for this turn, yield control back to the Reactor.

### 5.2. `OP_WRITE`: Register Only When Pending Data Truly Exists

A TCP socket's writability is usually available most of the time. Keeping `SelectionKey.OP_WRITE` in the interest set while the write queue is empty causes `Selector.select()` to wake up continuously and waste CPU in spin loops.

Proper management rules:

1. Initially watch mainly `OP_READ`; `OP_WRITE` is unnecessary when no data awaits sending.
2. When adding a buffer to the write queue, enable `OP_WRITE` to get a chance to send.
3. In `isWritable()`, write from the **head of the queue**, keeping `position` after partial writes.
4. If pending bytes remain, keep `OP_WRITE` interest; if the queue is empty, clear `OP_WRITE` from the interest set.
5. If one callback processes too much data, cap the number of operations so other channels get a chance to run.

**Note:** `OP_WRITE` is a readiness notification, not a notification that "the entire application queue has finished sending." The handler must still inspect the `write()` result.

## 6. Java NIO Example: Single State for Both Read and Write

The example below illustrates the I/O core of a `Selector`-based Reactor. The protocol is TCP with `[4-byte big-endian length][payload]` frames, disallowing empty payloads and capping payload size at 4096 bytes. The server echoes the payload back in the same frame format.

**Idea:** receive headers incrementally, receive payloads incrementally, emit a response only on complete frames; maintain a queue of `ByteBuffer`s waiting to be written until every buffer has zero remaining bytes.

```java
import java.io.IOException;
import java.net.SocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.SocketChannel;
import java.util.ArrayDeque;
import java.util.Deque;

public final class FramedNioHandler {
    private static final int MAX_PAYLOAD = 4096;
    private static final int MAX_PENDING_RESPONSES = 64;
    private static final int MAX_FRAMES_PER_READ_EVENT = 64;
    private static final int MAX_BUFFERS_PER_WRITE_EVENT = 64;

    static final class ConnectionState {
        final ByteBuffer header = ByteBuffer.allocate(4);
        ByteBuffer payload; // null means currently reading header.
        final Deque<ByteBuffer> pendingWrites = new ArrayDeque<>();
    }

    // After accept: ensure non-blocking channel, attach per-connection state.
    public static void registerClient(
            SocketChannel client, Selector selector) throws IOException {
        client.configureBlocking(false);
        client.register(
            selector,
            SelectionKey.OP_READ,
            new ConnectionState()
        );
    }

    // Call only when key.isReadable(), on the Reactor thread managing the key.
    public static void onReadable(SelectionKey key) throws IOException {
        SocketChannel ch = (SocketChannel) key.channel();
        ConnectionState state = (ConnectionState) key.attachment();
        int frames = 0;

        while (frames < MAX_FRAMES_PER_READ_EVENT) {
            ByteBuffer target =
                state.payload == null ? state.header : state.payload;

            int n = ch.read(target);

            if (n == -1) {
                // This example closes the whole connection on EOF.
                close(key);
                return;
            }
            if (n == 0) {
                // No more available data now; wait for future OP_READ.
                return;
            }
            if (target.hasRemaining()) {
                continue; // Header or payload still incomplete.
            }

            if (state.payload == null) {
                state.header.flip();
                int payloadLength = state.header.getInt();
                state.header.clear();

                if (payloadLength <= 0 || payloadLength > MAX_PAYLOAD) {
                    close(key); // Reject invalid frame.
                    return;
                }

                state.payload = ByteBuffer.allocate(payloadLength);
                continue;
            }

            // Full payload received, ready to process frame.
            state.payload.flip();
            int length = state.payload.remaining();
            ByteBuffer response = ByteBuffer.allocate(4 + length);
            response.putInt(length);
            response.put(state.payload);
            response.flip();
            state.payload = null; // Start receiving next header.

            if (state.pendingWrites.size() >= MAX_PENDING_RESPONSES) {
                close(key); // Illustrative policy: close overloaded client.
                return;
            }
            state.pendingWrites.addLast(response);
            key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
            frames++;
        }
        // Cap frames per tick so one client does not monopolize the Reactor.
    }

    // Call only when key.isWritable(), on the same Reactor thread.
    public static void onWritable(SelectionKey key) throws IOException {
        SocketChannel ch = (SocketChannel) key.channel();
        ConnectionState state = (ConnectionState) key.attachment();
        int completedBuffers = 0;

        while (!state.pendingWrites.isEmpty()
                && completedBuffers < MAX_BUFFERS_PER_WRITE_EVENT) {
            ByteBuffer head = state.pendingWrites.peekFirst();
            ch.write(head); // May write partially or return 0.

            if (head.hasRemaining()) {
                break; // Preserve ByteBuffer.position() for next pass.
            }

            state.pendingWrites.removeFirst();
            completedBuffers++;
        }

        if (state.pendingWrites.isEmpty()) {
            // Do not leave OP_WRITE enabled when no data is pending.
            key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
        }
    }

    public static void close(SelectionKey key) throws IOException {
        key.cancel();
        key.channel().close();
    }

    private FramedNioHandler() { }
}
```

These methods are **Reactor building blocks**, not a complete server program with an `accept/select` loop. A Reactor can integrate them as follows:

```java
selector.select();
for (SelectionKey key : selector.selectedKeys()) {
    if (!key.isValid()) continue;
    // Abbreviated event routing; production needs exception handling,
    // closing failed keys, and removing processed keys from selected-key set.
    if (key.isReadable()) {
        FramedNioHandler.onReadable(key);
    }
    if (key.isValid() && key.isWritable()) {
        FramedNioHandler.onWritable(key);
    }
}
// In a real loop, use Iterator.remove() when iterating
// selectedKeys, and handle OP_ACCEPT on the server channel.
```

Understand the example's scope clearly:

- `ConnectionState` is **per-socket** state, not shared across multiple clients.
- `header` and `payload` retain `position` on incomplete reads, so the next `read()` continues at the exact missing offset.
- `pendingWrites` preserves response buffers and write positions. Partial writes neither drop nor resend already written bytes.
- `MAX_PENDING_RESPONSES` is a minimal queue-bounding policy to avoid retaining unbounded responses; real applications should also account for **pending byte count**, memory quotas, and overload responses.
- `MAX_FRAMES_PER_READ_EVENT` and `MAX_BUFFERS_PER_WRITE_EVENT` cap work per callback. Tune for real load and ensure the Reactor continues processing events when work remains.
- This pattern closes the connection on `read() == -1` and **does not attempt to finish sending pending responses**. If the protocol requires TCP half-close support or queue draining before close, design a matching close state.
- Updating `interestOps` is assumed to occur on **the Selector thread itself**. If another thread enqueues data, a safe handoff mechanism to the Reactor thread, `selector.wakeup()` when appropriate, and explicit concurrency control are required.

### What Is Most Error-Prone in the Example?

The biggest mistakes are usually clearing `state.payload` before enough data arrives, calling `ByteBuffer.clear()` on a partially written buffer, or leaving `OP_WRITE` permanently enabled. Under light load, code with these bugs may still appear to work; with many clients, uneven read/write byte counts trigger data loss or CPU spikes.

## 7. How Does Netty Manage Partial Read and Partial Write?

Plain Java NIO requires developers to manually organize the `Selector` loop, buffer progress, and pending write lists. Netty abstracts much of that into `Channel`, `EventLoop`, and `ChannelPipeline`.

| Concern | Plain Java NIO | Netty |
| --- | --- | --- |
| Monitoring I/O readiness | Manually manage `Selector` and `SelectionKey` | `EventLoop`/transport manages registration and dispatch |
| Inbound data less than one frame | Manually keep buffers and parser state | `ByteToMessageDecoder` and framing decoders accumulate bytes |
| Inbound data with multiple frames | Manually loop parser over available bytes | Decoder can emit multiple messages down the pipeline |
| Incomplete write | Manually retain `ByteBuffer` and toggle `OP_WRITE` | Netty manages pending outbound buffer and write completion |
| Observing write success/failure | Manually track queue and I/O exceptions | `ChannelFuture`/`ChannelPromise` and listeners |
| Slow receiver | Manually cap queue and generation rate | `isWritable()`, write buffer watermarks, and application throttling |
| Memory ownership | ByteBuffer/GC and native memory depending on type | `ByteBuf`, allocator, ownership-based reference counting |

**Important note:** Netty handles partial writes at the transport layer, but **does not enforce business limits automatically**. If the application keeps generating responses faster than the receiver can consume them, queues can still grow; a backpressure strategy is required.

### 7.1. Netty Inbound: A Decoder Is a State Machine

Example of a framed protocol with 4-byte length and payload:

```java
pipeline.addLast(
    new LengthFieldBasedFrameDecoder(
        4100, // Max frame: 4-byte header + up to 4096-byte payload.
        0,    // Offset of length field.
        4,    // Size of length field.
        0,    // Length is the payload length.
        4     // Strip 4-byte header before passing frame to next handler.
    ),
    new BusinessHandler()
);
```

If the header arrives across two reads of `2 + 2` bytes, the decoder keeps the first part. If a 100-byte payload arrives as `30 + 70` bytes, the decoder waits until all 100 bytes arrive before emitting the frame. If one read contains two frames, the decoder can emit both. `BusinessHandler` receives **complete message units** per protocol, rather than treating "each read as a message."

When writing a custom `ByteToMessageDecoder`, ensure incomplete reads preserve full state, never consume the header prematurely, validate lengths, and never buffer unbounded data. Decoders holding accumulating state are normally **one instance per channel**, not arbitrarily marked shareable.

### 7.2. Netty Outbound: Writing Is a Promise of Future Completion

Example of a server receiving a payload and echoing it back in the same format. `LengthFieldPrepender` automatically prepends the length field to outbound data:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.LengthFieldPrepender;

public final class EchoFrameHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
        // This inbound handler auto-releases 'frame' when callback exits.
        // Need to hold a reference for the asynchronous response.
        ByteBuf response = frame.retainedDuplicate();

        ChannelFuture writeFuture = ctx.writeAndFlush(response);
        writeFuture.addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}

// When assembling the pipeline, LengthFieldPrepender sits BEFORE EchoFrameHandler:
// pipeline.addLast(
//     new LengthFieldBasedFrameDecoder(4100, 0, 4, 0, 4),
//     new LengthFieldPrepender(4),
//     new EchoFrameHandler()
// );
```

In this example, the handler does not repeatedly call `SocketChannel.write()` or manually toggle `OP_WRITE`. Netty retains and continues writing unsent bytes in its pending outbound buffer until the write succeeds or fails. `ChannelFuture` lets you observe the outcome **on the local channel side**.

Using `retainedDuplicate()` is deliberate: `SimpleChannelInboundHandler<ByteBuf>` releases the inbound message after the callback. The response is retained so it stays alive while Netty writes it, and will be released upon completion according to outbound ownership rules.

**Distinctions:**
- `write(msg)` puts data into the outbound path without requesting an immediate flush unless `flush()` is called.
- `writeAndFlush(msg)` sends a write event and requests a flush.
- Both operate asynchronously; `ChannelFuture` is **not** a receipt that the receiving application has processed the data.
- Never call `future.sync()` or `future.await()` inside an event-loop callback, as it can stall or deadlock the loop.

## 8. Backpressure: Managing Unsent Data Volume

Partial writes are not only about byte-level correctness. They also signal an operational condition: **the client is reading slower than the server is producing data**.

```text
Response producer -> Application queue -> Netty pending outbound buffer
                                                 |
                                         isWritable / watermarks
                                                 |
                                            Socket send buffer
                                                 |
                                             Network / client
```

Without control, pending bytes can grow even when every `writeAndFlush()` call succeeds in scheduling.

Netty provides `Channel.isWritable()` and the `channelWritabilityChanged()` event. The writability signal is governed by Netty's pending write thresholds (and compatible configuration). A common application policy is:

1. When `isWritable() == false`, **pause generating additional responses**, or place them in a bounded queue with an explicit rejection/overload policy.
2. When `channelWritabilityChanged()` fires and the channel becomes writable again, resume production at a controlled pace.
3. Bound message counts, pending bytes, queue dwell time, and connection counts; do not rely solely on a single watermark threshold.
4. For inbound sources driving downstream pressure, consider read-control mechanisms such as `AUTO_READ`, while evaluating impacts on protocol behavior and kernel buffers.

Configuration example:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

When pending write bytes exceed the high watermark, `isWritable()` can become false; when they drop below the low watermark, it can return to true. **Watermarks do not automatically stop a business producer from emitting data.** That remains the responsibility of the application handler or data-producing system.

**Do not confuse** Netty's outbound buffer with the kernel TCP socket's `SO_SNDBUF`. One layer holds bytes on the library side, while the other is managed by the kernel; no single number describes every pending byte along the entire path.

## 9. EOF, Timeouts, and Closing States

Partial read/write easily leads to edge states that must be explicitly designed:

| Situation | Decision required |
| --- | --- |
| EOF while reading a partial header | Does the protocol allow truncated frames? Usually report incomplete frame error and close |
| EOF when payload is only partially received | Should missing byte count be logged? Release resources and do not invoke business logic with an invalid frame |
| Peer half-closes send stream while still receiving responses | Need to support response draining and half-close, or close the entire socket? |
| Error occurs mid-write | Report failure for the associated request; handle retry/idempotency at the business layer |
| Oversized frame / invalid length | Reject early, never allocate based on unvalidated length |
| Client sends one byte very slowly | Apply frame-read timeout, memory bounds, and disconnect policy |
| Channel closes with pending writes remaining | Decide whether to flush/drain before closing; never assume data was definitely delivered |

TCP supports **half-close** at the protocol level: a sender can close its write direction while continuing to receive data. Java NIO has APIs for corresponding directional shutdowns; Netty requires choosing appropriate configuration and handlers if you want to support this behavior. In simple servers, closing the entire socket upon EOF is a pragmatic choice; clearly document its impact on pending responses.

## 10. Impact of TLS, UDP, and the Thread Model

### TCP with TLS

When TLS is enabled via `SslHandler`, ciphertext received from the socket may arrive in fragments; the TLS engine must assemble a full TLS record before decrypting. However, **a TLS record is not an application message**. After decryption, the TCP framing layer still needs to delineate business messages.

Similarly, one application write may be encrypted by the TLS engine into different records; ultimately Netty/the socket still has to handle partial writes if they occur. Never treat boundaries between `writeAndFlush()` calls as byte boundaries received by the server.

### UDP

UDP preserves datagram boundaries, so it does not have the same kind of **byte-stream** partial read as TCP. However, `DatagramPacket` has size limits; datagrams can be lost, duplicated, reordered, or truncated when the receiving buffer/API lacks space depending on the OS. Business logic using UDP must handle those constraints per protocol design.

### Event Loop and Thread Pool

One event loop can coordinate many channels. Therefore, application code must never loop `read/write` waiting for "enough bytes" inside a callback, nor use `Thread.sleep()` or blocking I/O to wait for send completion.

If synchronous database queries, heavy CPU processing, or slow service calls are needed, offload them to an appropriate executor or asynchronous mechanism; dispatch results back to the pipeline properly. That way, while one connection waits for the rest of a frame or socket writability, other connections still have the opportunity to make progress.

## 11. Testing Progress and Edge Cases

When testing, **intentionally** put the system through partial read/write scenarios. On loopback, `write()` often transfers all bytes very quickly, so manual test runs alone may fail to expose bugs.

### Test Matrix

| Input / Scenario | Expected outcome |
| --- | --- |
| 4-byte header arrives in two passes `1 + 3` | Do not emit message on first pass; after full header, wait/read payload |
| 100-byte payload arrives as `10 + 20 + 70` | Emit single message only once all 100 bytes arrive |
| Two frames in the same read pass | Emit two messages in order |
| Complete frame + partial header of next frame | Emit first frame; retain partial header |
| Writer returns 5, then 0, then 7 on a 12-byte buffer | Send exact 12 bytes, no omissions or duplicates |
| Writer finishes one buffer with a second still queued | Send in queue order and keep `OP_WRITE` while pending |
| Queue empty yet `OP_WRITE` stays enabled | Tests/monitoring must catch excessive wakeup loops |
| Read returns 0 | Do not close connection; do not mark frame complete |
| Read returns -1 mid-payload | Handle EOF per policy; do not emit incomplete frame |
| Client stops reading responses | Pending bytes/queue do not exceed quota or are throttled per policy |

### Example Testing a Netty Decoder with EmbeddedChannel

`EmbeddedChannel` feeds bytes directly into the pipeline without sockets. The test below splits a frame's header and payload across two `writeInbound()` calls (and a third for the remaining bytes).

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PartialReadDecoderTest {
    @Test
    void waitsForCompleteFrame() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(4100, 0, 4, 0, 4)
        );

        try {
            // Header "length = 3" has only 2 bytes so far.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0})
            ));
            // Header complete and payload has only byte 'c'.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 3, 0x63})
            ));
            // Complete payload "cat".
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0x61, 0x74})
            ));

            ByteBuf frame = channel.readInbound();
            try {
                assertNotNull(frame);
                assertEquals("cat", frame.toString(StandardCharsets.UTF_8));
                assertNull(channel.readInbound());
            } finally {
                if (frame != null) frame.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

This test verifies **partial read + framing** behavior; `EmbeddedChannel` does not create kernel send buffers or force `SocketChannel.write()` to return 0. To verify partial writes of a custom NIO Reactor, **extract a writer interface that can simulate write counts** (5, 0, 7 bytes) or use integration sockets with queue bounds; assert exact `ByteBuffer` positions, bytes sent, and `OP_WRITE` state after each step.

With Netty, also test `ChannelFuture` success/failure, closing a channel while pending, `ByteBuf` retain/release, and application behavior when `isWritable()` changes state. Integration tests over real TCP and measuring event-loop latency under load remain necessary.

## 12. Real-World Bugs and How to Diagnose Them

**Bug 1: Sending incomplete data.** The application discards `ByteBuffer` immediately after `write()` returns a positive number. Check `remaining()` after writing, keep the buffer in a queue, and continue until finished.

**Bug 2: Sending duplicate data.** The application recreates the same `ByteBuffer.wrap(payload)` after each partial write. Preserve the advanced `position` or an equivalent offset.

**Bug 3: Losing the start of a frame.** The parser reads the header, then calls `clear()` on the buffer when the payload is incomplete without saving state. Use a parser state machine or standard framing decoder.

**Bug 4: High CPU, very little throughput.** The handler keeps `OP_WRITE` enabled with an empty queue, or calls `write()` in a loop when it returns 0. Disable `OP_WRITE` when pending data is gone and wait for readiness signals.

**Bug 5: OutOfMemory with slow clients.** Messages are generated faster than they can be written; `pendingWrites` or Netty's outbound queue grows unbounded. Limit byte/message counts, apply backpressure, and enforce close/reject policies.

**Bug 6: Netty handler throws `IllegalReferenceCountException`.** The application holds onto a `ByteBuf` after the handler released it without retaining, or releases too early. Clearly define ownership of inbound and outbound buffers and balance `retain()/release()`.

**Bug 7: `ChannelFuture` write succeeds yet business operation still fails.** Local write success does not mean the peer processed it. Add request IDs, application ACKs, timeouts, and idempotent retries if required.

When investigating, log with connection ID, remaining frame bytes needed, `ByteBuffer.position()/remaining()` or `ByteBuf.readerIndex()/readableBytes()`, pending outbound byte count, `isWritable()` state, and how long handlers occupy the event loop. Avoid logging sensitive payloads unnecessarily.

## 13. Thought and Practice Exercises

1. A frame has a 4-byte length and a 500-byte payload. The first read gets 3 bytes, the second gets 40 bytes, and the third gets 461 bytes. What state must the decoder retain after each read, and when can business processing run?
2. A `ByteBuffer` has `position=4`, `limit=12`. `write()` returns 3, then 0. What are `position/remaining` after each call? Can the buffer be removed from the queue yet?
3. Why is `SelectionKey.isWritable()` often true when the application has no data to write? Why does keeping `OP_WRITE` enabled waste CPU?
4. A connection hits EOF while its write queue still holds two responses. Propose policies for a chat server and for an RPC server requiring complete responses.
5. In Netty, what are the differences among `ctx.write(msg)`, `ctx.flush()`, `ctx.writeAndFlush(msg)`, and `ChannelFuture`? Which operations only deal with local I/O?
6. Why might `ByteToMessageDecoder` need to retain data from multiple `channelRead()` calls, while Netty's outbound transport needs to retain bytes from multiple partial writes?
7. Suppose `isWritable()` switches to false due to large pending writes; if a producer keeps emitting 10,000 messages/second, what issues can the system hit and at which layers should limits be enforced?

**Hands-on exercise:** implement an NIO Reactor with `ConnectionState` as in the example, create a writer interface to simulate scripted writes `5 → 0 → 7`, then verify output bytes byte-for-byte and count `OP_WRITE` toggles. In Netty, build an `EmbeddedChannel` with a length-prefix decoder and echo handler, feed a frame in fragments; add tests for oversized frames and `ByteBuf` leaks.

## 14. Key Takeaways

**Partial read** requires keeping decoding progress across multiple byte arrivals; **partial write** requires keeping sending progress across multiple socket acceptances. In Java NIO, the application manually manages buffers, per-connection state, pending write queues, and `OP_WRITE`. In Netty, `EventLoop`, decoders, `ChannelOutboundBuffer`, and `ChannelFuture` reduce low-level boilerplate, but the application remains responsible for framing, queue bounds, `ByteBuf` ownership, backpressure, timeouts, and business correctness. Whenever I/O cannot proceed immediately, **save state and return control to the Reactor** instead of blocking the event loop to wait.
