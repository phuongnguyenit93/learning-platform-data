# How Does I/O Readiness Differ from Business Data Readiness?

In asynchronous network programming, **readiness** means the operating system signals that an I/O operation *can likely make progress without blocking on the socket*. Readiness **does not mean** the application has received a complete request, decoded a message, or produced a business result to return. This is a foundational distinction when working with Java NIO and Netty.

This lesson belongs to the **Networking Fundamentals** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. Understanding readiness properly helps you design asynchronous clients/servers with `EventLoop`, `Channel`, and pipelines; pick codecs for TCP/UDP; manage `ByteBuf`, backpressure, and TLS; write `EmbeddedChannel` tests; and avoid blocking the event loop when application data is still incomplete.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Distinguish **I/O readiness**, **readable bytes**, **a complete frame**, and **a valid business request**.
2. Interpret the meaning of `OP_ACCEPT`, `OP_CONNECT`, `OP_READ`, and `OP_WRITE` in Java NIO, along with each signal's limits.
3. Explain why TCP can deliver one message across multiple reads or merge multiple messages into a single read.
4. Use decoders in a Netty pipeline so only **complete messages** reach business handlers.
5. Distinguish a writable socket, `Channel.isWritable()`, a successful write future, and the peer **having processed** the response.
6. Test partial-data arrival scenarios with `EmbeddedChannel`.

**Prerequisites:** Basic Java, TCP as a byte stream, UDP as datagrams; familiarity with `Selector` and `ByteBuffer` helps. "Readiness" here refers to **readiness to perform I/O**, not a deployment readiness probe or a service's "ready to serve" health status.

## 2. Four Distinct State Layers

A connection can report "readable" even while the application **does not yet have enough data** to perform a business operation.

| Layer | Determined by | Example state | What cannot be concluded yet? |
| --- | --- | --- | --- |
| **I/O readiness** | Kernel, selector, transport | Socket signals readable | Does not tell how many bytes can be read, or whether a full message is present |
| **Bytes buffered** | Socket read, Netty `ByteBuf` | Received 3 bytes of a 9-byte frame | Not enough for one frame yet |
| **Complete application message** | Frame decoder, message decoder | Assembled prefix and payload; UTF-8 decodes cleanly | JSON/protocol may still be invalid or unauthorized |
| **Business-processable / complete** | Validation, authentication, logic, downstream services | Valid request, authorized, dependencies responded | Does not prove the client received and applied the reply |

These conditions are not identical and cannot be deduced from one another. In a sound design, each layer owns its own **completion condition**.

~~~mermaid
flowchart TD
    A["Kernel / transport<br/>socket signals I/O readiness"] --> B["EventLoop reads some bytes"]
    B --> C{"Full frame received?"}
    C -->|"No"| D["Decoder buffers partial bytes<br/>waits for next read event"]
    D --> B
    C -->|"Yes"| E["Decoder emits complete message"]
    E --> F{"Valid and authorized message?"}
    F -->|"No"| G["Return protocol error / close if needed"]
    F -->|"Yes"| H["Business handler processes"]
    H --> I["Encoder + outbound write queue"]
~~~

**An easy analogy:** the mail carrier arriving at your door is *readiness*; holding part of an envelope is *bytes received*; opening and reading the entire letter is a *complete frame*; verifying the signature and executing the instructions in the letter is *business processing*.

## 3. What Does Readiness in Java NIO Actually Notify?

A `Selector` monitors multiple `SelectableChannel`s in non-blocking mode. Calling `select()` returns a set of `SelectionKey`s whose registered operations are ready. That is a **hint to attempt an I/O operation**, not a guarantee that an application protocol exchange is complete.

| Readiness | Typical next operation | What must be handled |
| --- | --- | --- |
| `OP_ACCEPT` | `ServerSocketChannel.accept()` | A new connection may be accepted; `accept()` can still return `null` if state changes |
| `OP_CONNECT` | `SocketChannel.finishConnect()` | Non-blocking connect may succeed or fail; check return value/exceptions |
| `OP_READ` | `SocketChannel.read(ByteBuffer)` | May read partial bytes, hit EOF (`-1`), or read `0` bytes; does not guarantee a full frame |
| `OP_WRITE` | `SocketChannel.write(ByteBuffer)` | Socket send buffer can accept writes, though bytes written may be less than remaining data, or even `0` |

Suppose the selector signals `OP_READ`. A Java read might look like:

~~~java
// Illustration inside Java NIO's key.isReadable() loop.
ByteBuffer scratch = ByteBuffer.allocate(4096);
int n = socketChannel.read(scratch); // SocketChannel is in non-blocking mode.

if (n > 0) {
    scratch.flip();
    // Append the exact n newly received bytes to the protocol's accumulation buffer.
    // Parse requests only once the accumulation buffer holds a full frame.
} else if (n == 0) {
    // No bytes currently available; do not infer an empty request.
} else {
    // n == -1: peer closed the input stream (EOF).
    // Handle any incomplete data and close the connection cleanly.
}
~~~

This snippet **illustrates the logic**, not a complete server: it still needs `SelectionKey` management, cross-read accumulation buffers, I/O error handling, and resource cleanup. A common mistake is putting the parser inside the `n > 0` branch and assuming "bytes were read" means "a complete request arrived."

Readiness also does not guarantee "every operation will succeed." A socket can close, conditions can change, or another consumer can read the data before the call executes. Code must always handle return values and exceptions.

## 4. TCP: Readable Does Not Mean a Whole Message Is Present

TCP transports an **ordered byte stream** without preserving boundaries between application `write()` calls. One sender write may arrive across multiple receiver reads; multiple sender writes may arrive inside one read. There is no 1-to-1 relationship between `channelRead()` and a request.

Consider an example protocol:

~~~text
TCP Frame = [4-byte unsigned length, big-endian] [UTF-8 payload]

Payload: "HELLO" = 5 bytes
Entire frame (9 bytes):
00 00 00 05  48 45 4C 4C 4F
| prefix |  | H  E  L  L  O  |
~~~

The kernel may deliver bytes to the application in chunks:

| Read pass | New bytes | Accumulated bytes | Is frame complete? |
| --- | --- | --- | --- |
| 1 | `00 00` | 2 bytes, prefix incomplete | **No** |
| 2 | `00 05 48` | 5 bytes, know 5 payload bytes needed, only `H` present | **No** |
| 3 | `45 4C 4C 4F` | 9 bytes, full 4-byte prefix + 5-byte payload | **Yes**: emit one `HELLO` message |

Those three passes could equally arrive as **one 9-byte read** or even smaller chunks. The protocol must still produce **exactly one** `HELLO` message. If the sender streams two frames back-to-back, a single read may contain both; the decoder must emit **two** messages.

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant K as Kernel / socket
    participant N as Netty EventLoop
    participant D as Frame decoder
    participant H as Business handler
    C->>K: Send frame [length=5][HELLO]
    K-->>N: Readable; receives 2 bytes
    N->>D: 00 00
    Note over D: Wait for rest of prefix
    K-->>N: Readable; receives 3 bytes
    N->>D: 00 05 H
    Note over D: Length known; 4 bytes still missing
    K-->>N: Readable; receives 4 bytes
    N->>D: E L L O
    D->>H: String "HELLO" (one message)
~~~

**Note:** "Having the prefix" only tells you how many bytes remain. Enforce a maximum size limit before allocating or waiting for the payload; never blindly trust a client-declared length.

### 4.1. Why Might Calling Read Again Still Not Be Enough?

If 4 bytes are still missing, calling `read()` again immediately on the event loop does not guarantee getting those 4 bytes right away. A non-blocking read may return `0`; looping continuously just to "wait for the full request" creates a **busy loop**, burning CPU without progress. Switching to blocking reads or `Thread.sleep()` stalls all other Channels sharing that event loop.

The right pattern is preserving decoding state across reads and **returning control to the EventLoop** to receive the next batch of bytes when available. Netty provides decoders built around this model.

### 4.2. Available Bytes Do Not Mean Valid Data Either

Even with a complete frame, the handler still has to validate:

- **Format:** are UTF-8, JSON, protobuf, version numbers, and required fields valid?
- **Semantics:** is the amount non-negative, the request ID valid, the timestamp unexpired?
- **Security:** has the client authenticated and is it authorized for this operation?
- **Business state:** does the record exist, has the order already been processed, are external dependencies ready?

The decoder determines "enough bytes to decode." The **business handler** decides whether the request can be executed and what response to send. Never put business validation into `ByteBuf.isReadable()`.

## 5. How Does Netty Turn Readiness into Events and Messages?

With the NIO transport, an `EventLoop` manages Channels and performs I/O when appropriate. Netty turns read bytes into `channelRead(...)` events flowing down `ChannelPipeline`. If the first handler receives a raw `ByteBuf`, **each message here is only whatever chunk Netty read in that turn**, not necessarily a complete request. To ensure business handlers receive complete requests, install a **framing decoder** ahead of them.

### 5.1. Pipeline for a Length-Prefixed Protocol

In `ChannelInitializer<SocketChannel>.initChannel(SocketChannel ch)`, you can configure:

~~~java
ch.pipeline()
    // Inbound: wait for full 4-byte length prefix and payload.
    // maxFrameLength=1024 includes the 4-byte prefix.
    .addLast("frameDecoder",
        new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4))
    .addLast("stringDecoder",
        new StringDecoder(StandardCharsets.UTF_8))

    // Outbound (traversed backwards from business handler):
    // String -> ByteBuf -> [length-prefix + bytes].
    .addLast("lengthPrepender", new LengthFieldPrepender(4))
    .addLast("stringEncoder",
        new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new SimpleChannelInboundHandler<String>() {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String request) {
            // Only invoked once a complete frame has been decoded.
            // Validation and business processing start here.
            if (!request.equals("HELLO")) {
                ctx.writeAndFlush("ERROR:unknown-command");
                return;
            }
            ctx.writeAndFlush("ACK:HELLO");
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            // In production: controlled logging and error classification.
            ctx.close();
        }
    });
~~~

The imports come from `io.netty.handler.codec`, `io.netty.handler.codec.string`, `io.netty.channel`, and `java.nio.charset.StandardCharsets`. This is a **pipeline configuration snippet**, omitting `ServerBootstrap` and server startup.

Reading this configuration:

1. `LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4)` reads a `4`-byte length field starting at offset `0`, applies no length adjustment, strips the `4`-byte prefix from output, and enforces a **1,024-byte total frame limit**.
2. `StringDecoder` only receives payload bytes from complete frames and converts them into `String`. If strict UTF-8 validation is needed, apply explicit decoding/validation policies rather than relying solely on having a `String`.
3. `SimpleChannelInboundHandler<String>` handles a complete string. That **does not automatically guarantee** the string is a valid request or that the handler is non-blocking.
4. `ctx.writeAndFlush("ACK:HELLO")` travels **backwards** through the pipeline: through `StringEncoder` to produce bytes, then `LengthFieldPrepender` to prepend the 4-byte length before sending. Outbound handler ordering matters.
5. The sending side must agree on **byte order** (e.g., big-endian) and compute length from **payload byte count**, not `String.length()` (UTF-16 code units).

For line-based protocols, replace the length decoder with `LineBasedFrameDecoder` or `DelimiterBasedFrameDecoder`. For formats without natural delimiters, design framing rules before writing a parser.

### 5.2. Callbacks Commonly Misinterpreted

| API / event | What does it actually say? | What does it **not** prove? |
| --- | --- | --- |
| `channelActive()` | Channel is active in its transport lifecycle | Request arrived; TLS handshake completed; client authenticated |
| `channelRead(ctx, msg)` | One message forwarded by the preceding handler—could be raw `ByteBuf` or decoded object | Every `msg` is a full request |
| `channelReadComplete()` | One Channel read batch finished | End of a frame, request, or application stream |
| `ByteBuf.isReadable()` | `readableBytes() > 0` at call time | Payload is complete or valid |
| `channelInactive()` | Connection is no longer active | Missing bytes/frames will still arrive |
| `SslHandler.handshakeFuture()` succeeds | TLS handshake finished per Netty | Application request arrived or is business-authorized |

**Rule:** the preceding stage may emit a **raw ByteBuf**, a **frame**, or an **application object**; always know the exact type contract of the prior handler. Never deduce completeness from a callback's name alone.

## 6. Write Side: Writable Does Not Mean the Peer Finished Receiving

Readiness also exists on the **write side**. When `OP_WRITE` is ready, the socket can accept **some** new data into the OS send buffer. It does not mean "the client finished reading the reply."

Java NIO example when a `ByteBuffer` holds unsent bytes:

~~~java
// Illustration inside the writable callback of a non-blocking SocketChannel.
int wrote = socketChannel.write(pendingBytes);
// write() advances position by the number of bytes accepted into the socket send buffer.

if (pendingBytes.hasRemaining()) {
    // Bytes remain to be written: keep interest in OP_WRITE.
    key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
} else {
    // No pending data left: clear OP_WRITE to avoid waking up in a tight loop.
    key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
}
~~~

`OP_WRITE` can remain continuously ready whenever the socket has free buffer space; leaving write interest enabled with nothing to write causes a **busy loop**. In Netty, the transport and outbound queue handle most of these mechanics; application code should use Netty's APIs rather than manipulating `SelectionKey` directly.

Three distinct concepts to separate:

| Concept | Meaning |
| --- | --- |
| **Socket write readiness** | OS signals ability to write more into the socket buffer; the write call may still write only a partial chunk |
| **`Channel.isWritable()`** | Netty's writability assessment based on Channel state and outbound queue, governed by `WriteBufferWaterMark` |
| **`ChannelFuture` of `writeAndFlush()` succeeding** | Netty's write operation completed per its contract; **not** business confirmation that the receiver processed the message |

If you must know the peer **processed** a request, design an **application-level ACK** with request IDs, timeouts, and appropriate retry handling. TCP guarantees ordered byte delivery while the connection stays up, but a sender's write future never replaces a business ACK.

### 6.1. Backpressure Connects Three Layers

Suppose an application generates responses faster than the network or client can read them. The outbound queue grows; watching only "is the socket writable" will not fix **output being slower than input**.

In Netty:

- Observe `Channel.isWritable()` and `channelWritabilityChanged()`; when the Channel becomes unwritable, **pause/throttle** message producers and use **bounded** queues.
- Size `WriteBufferWaterMark` to application capacity; high/low thresholds control writability, not total memory accumulated elsewhere in the app.
- You can throttle reads via `AUTO_READ`/`ChannelConfig.setAutoRead(false)` or explicit `read()` calls, provided there is a path to **re-enable reads**; leaving reads off indefinitely stalls the channel.
- Never use `Thread.sleep()`, blocking I/O, `sync()`, or `await()` inside an event loop to "wait for writable" or "wait for a full frame": that blocks every other Channel sharing that EventLoop.

Backpressure is an **application policy controlling work in flight**, while I/O readiness is a transport-layer signal. Both must work together.

## 7. Two Special Cases: TLS and UDP

### TLS: Socket Active, Plaintext Not Ready Yet

On a TLS connection, an established TCP socket is only a prerequisite. `SslHandler` must still perform the handshake and decrypt ciphertext before application handlers see plaintext. When you need to confirm handshake completion, observe `SslHandler.handshakeFuture()` or appropriate TLS events. **TCP's `channelActive()` does not prove the handshake succeeded**; nor does a successful handshake guarantee an application request is complete or authorized.

A clean separation: **TCP transport → TLS handshake/decryption → protocol framing → authentication/authorization → business logic**.

### UDP: Datagram Boundaries Exist, Yet Business Completeness May Not

UDP is not a TCP byte stream. Each `DatagramPacket` is an individually bounded datagram, so you do not need length-prefix framing to "split a TCP stream." Still:

- Datagrams can be lost, duplicated, or reordered; a single datagram might also not hold an entire business transaction when the app chunks messages into parts.
- A socket may be readable because **one** datagram arrived, while a business workflow requires **multiple** datagrams or sequence, checksum, and timeout verification.
- Never equate "one datagram received" with "entire transaction complete." If implementing application-layer fragmentation/reassembly, bound buffer sizes and retention lifetimes.

## 8. Verifying with `EmbeddedChannel`

Tests should reproduce two key scenarios: **one frame arriving in multiple chunks** and **multiple frames arriving in one chunk**. Without opening network ports or guessing how the kernel splits bytes, `EmbeddedChannel` feeds `ByteBuf` chunks through decoders deterministically.

Java example using Netty 4.x and JUnit 5:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FrameReadinessTest {
    private static EmbeddedChannel channel() {
        return new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8)
        );
    }

    @Test
    void onlyPublishesMessageWhenAllBytesHaveArrived() {
        EmbeddedChannel ch = channel();
        try {
            // 4-byte length = 5, payload = "HELLO"
            assertFalse(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{0, 0})));
            assertNull(ch.readInbound());

            assertFalse(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{0, 5, 0x48})));
            assertNull(ch.readInbound());

            assertTrue(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{0x45, 0x4C, 0x4C, 0x4F})));
            assertEquals("HELLO", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void decodesTwoFramesEvenWhenTheyArriveTogether() {
        EmbeddedChannel ch = channel();
        try {
            ByteBuf wire = Unpooled.buffer()
                .writeInt(1).writeByte('A')
                .writeInt(1).writeByte('B');

            assertTrue(ch.writeInbound(wire));
            assertEquals("A", ch.readInbound());
            assertEquals("B", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

The first test proves **receiving bytes across two reads still does not emit a message until complete**; the second proves **one read can yield two messages**. The decoder manages partial bytes between `writeInbound(...)` calls. Call `finishAndReleaseAll()` to clean up resources and leftover messages in the embedded Channel.

**Expanding the test suite:** incomplete prefix followed by close; negative/invalid or over-limit length; empty payload; multiple consecutive frames; multi-byte UTF-8 characters split at read boundaries; slow-reading client; verifying `retain()/release()` when inbound messages are kept past the callback. Do not expect all failure modes to throw the same exception or follow the same close path.

## 9. Common Mistakes and How to Spot Them

| Symptom | Root confusion | Remedy |
| --- | --- | --- |
| JSON parser occasionally fails with missing `}` under load | Each `channelRead()` treated as one request | Put a frame decoder before the JSON parser; test split/coalesce |
| TCP read returns `n == 0`, mistaken for an empty request | Readiness treated as guaranteed data availability | Parse only when required bytes arrive; handle `0` and EOF separately |
| Output merges into `HELLOWORLD` | Two messages coalesced into one read | Add delimiter, length field, or explicit framing rules |
| Client misses response despite write future succeeding | Write future treated as business ACK | Track client-side reply/ACK, timeouts, and request IDs |
| High CPU despite low traffic | `OP_WRITE` left enabled with nothing to write, or spin-waiting for frames | Request writability only when needed; let decoder wait for next read |
| TCP socket connected yet data fails to decode | TLS ciphertext confused with plaintext, or handshake incomplete | Place `SslHandler` properly; check handshake and pipeline order |
| Event loop stalls when database slows down | Blocking read callback to "wait for business data readiness" | Offload blocking ops to an appropriate executor; return via async callback |
| RAM grows when client reads slowly | Watching only readiness without backpressure | Monitor outbound queues, writability, and cap queue sizes |

When debugging, log or emit metrics **at each boundary**: bytes received; frames emitted by decoder; messages parsed cleanly; requests admitted for execution; replies queued/write-failed. Those counts isolate which layer is misbehaving instead of looking only at `channelRead()` count.

## 10. Practice and Self-Check Questions

**Exercise A — Identify state:** For frame `[00 00 00 05][HELLO]`, build an event table when receiving `00`, `00 00`, `05 H E`, and `L L O` sequentially. For each turn, record "socket readable?", "how many bytes accumulated?", "full frame?", and "did business handler run?".

**Exercise B — Avoid assumptions:** Modify the `EmbeddedChannel` test to send part of a header, part of a payload, and then append a second frame inside the final buffer; prove both `String`s are received in order.

**Exercise C — Simulate slowness:** Build a handler producing many replies with a slow-reading client. Observe `Channel.isWritable()`, pending write bytes, and `channelWritabilityChanged()`; design where to pause data generation and resume when allowed.

Answer these yourself before moving deeper:

1. Does `SelectionKey.isReadable()` returning true prove a request has enough bytes? Why?
2. What is the difference between `ByteBuf.readableBytes() > 0` and a decoder emitting a message?
3. Why can't `channelReadComplete()` serve as an "end of TCP request" marker?
4. What different things do `OP_WRITE`, `Channel.isWritable()`, and a `writeAndFlush()` future guarantee?
5. Why is `channelActive()` insufficient to claim a TLS connection is ready for requests?
6. If a reply finished writing yet the client reports not receiving the business outcome, which layers need verification?

**Completion criteria:** you can distinguish the four state layers with concrete examples, build a pipeline with a framing decoder, and write tests for split/coalesced data. From here, `ByteBuf`, backpressure, TLS, and non-blocking `EventLoop` programming become much clearer and less error-prone.

## 11. References

- [Java NIO `SelectionKey` (Java SE API)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/SelectionKey.html): readiness operations.
- [Java NIO `SocketChannel` (Java SE API)](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/SocketChannel.html): non-blocking read/write and connect.
- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): Channel, EventLoop, pipeline, and handlers.
- [`LengthFieldBasedFrameDecoder` API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html): parameters and frame limits.
- [`EmbeddedChannel` API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): inbound/outbound testing.
- [Netty reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): memory management responsibilities when passing `ByteBuf`s.

*Version scope:* Netty examples use 4.x APIs; choose dependencies and behaviors matching your project's target version.
