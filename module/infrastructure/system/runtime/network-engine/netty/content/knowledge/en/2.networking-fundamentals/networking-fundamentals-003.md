# Fragmentation, Coalescing, and Why Reads Do Not Match Writes

## 1. Opening Scenario: Send Twice, Receive Once or Many Times

Suppose a TCP client sends two messages in succession:

```text
Send 1: "HELLO\n"
Send 2: "WORLD\n"
```

Many newcomers to network programming expect the server to call read twice and receive each corresponding string cleanly. **TCP makes no such promise.** The server may observe any of the splitting patterns below:

| How the server reads it | Content of each read | Logical messages to recover |
| --- | --- | --- |
| Matches intuition | `"HELLO\n"`, then `"WORLD\n"` | `HELLO` and `WORLD` |
| Split (fragmented) | `"HE"`, `"LLO\nWOR"`, `"LD\n"` | `HELLO` and `WORLD` |
| Merged (coalesced) | `"HELLO\nWORLD\n"` | `HELLO` and `WORLD` |
| Both split and merged | `"HELLO\nWO"`, `"RLD\n"` | `HELLO` and `WORLD` |

If the connection transmits successfully, **the order of bytes in the TCP stream is preserved**. What is not preserved is the boundary between application send calls. Therefore, a `read()` call or a `channelRead()` event only indicates that **some number of bytes is currently available**, not that a complete business message has arrived.

This phenomenon is often referred to as **TCP packet fragmentation** or **sticky packets** in practical literature. Those terms can be misleading: at the application layer, the core fact is that **a byte stream contains no message boundaries**. This is the intended behavior of TCP, not a bug in Netty or the operating system.

This lesson belongs to the **Networking Fundamentals** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. When writing asynchronous clients/servers, you must solve this issue before implementing codecs, pipeline handlers, `ByteBuf` management, backpressure, TLS, or testing with `EmbeddedChannel`.

## 2. Distinguishing Byte Stream, Writes, TCP Segments, and Reads

### 2.1. Five Units Often Confused

| Concept | Layer | What do boundaries mean? |
| --- | --- | --- |
| **Message** | Application protocol | Meaningful unit such as an order message, chat frame, or `PING` command |
| **Application write call** | Java/Netty | A single send request; may contain multiple messages or only part of one |
| **TCP byte stream** | Transport | Ordered sequence of bytes; carries no `write`/message boundaries |
| **TCP segment** | TCP/IP | Transport unit according to TCP mechanics; may be split/coalesced independently of messages |
| **Application read call / channelRead** | Java/Netty | Bytes provided to the current processing pass; may land mid-message |

```mermaid
flowchart TB
    A["Application sends<br/>write('HELLO\\n') then write('WORLD\\n')"]
    B["Ordered TCP stream<br/>H E L L O \\n W O R L D \\n"]
    C1["read #1: HE"]
    C2["read #2: LLO\\nWOR"]
    C3["read #3: LD\\n"]
    D["Framing decoder<br/>buffers incomplete bytes, splits on \\n"]
    E1["Message: HELLO"]
    E2["Message: WORLD"]
    A --> B
    B --> C1
    B --> C2
    B --> C3
    C1 --> D
    C2 --> D
    C3 --> D
    D --> E1
    D --> E2
```

The diagram illustrates **one** possible reading pattern. Data could just as well arrive in two, three, four, or a single read; when decoded properly, the business result must remain identical.

### 2.2. Why Do Splitting and Coalescing Happen?

Many factors determine how many bytes are available when the program reads:

- How many `write` calls the sending application makes, how many bytes each writes, and when `flush` is called.
- How TCP and the kernel manage send/receive buffers, sendable byte counts, receive windows, and congestion control.
- Network path MTU, latency, packet loss, retransmissions; OS/NIC features such as segmentation/coalescing offload.
- When the OS schedules the receiving thread, the read buffer size, and how the event loop processes read cycles.
- With TLS, TLS records themselves may be read in chunks differing from both `read()` calls and application message boundaries.

**You cannot infer "the client called write twice, so the server will receive twice."** Nor can you count TCP segments in a packet capture to prove how many times application callbacks will fire.

### 2.3. Application-Level TCP Framing vs. IP Fragmentation

These are two distinct concepts:

- **Application data split across multiple TCP reads:** happens even on normal networks with zero IP fragmentation. It only requires the server to read while part of the bytes are available.
- **IP fragmentation:** an IP packet must be split into fragments to traverse a link with a smaller MTU; fragmenting, reassembling, or dropping fragments is the responsibility of the IP stack.

Even without IP fragmentation, TCP remains a byte stream. Therefore, you cannot fix incomplete frame reads simply by tuning MTU.

## 3. Three Invariants to Master in TCP Programming

**Invariant 1 — TCP preserves byte order, not messages.** If bytes `A B C D` are sent successfully on the same stream, the receiver sees them in that exact order. The application protocol must define where one message ends.

**Invariant 2 — A single read may contain 0, part of one, one, or many messages.** With non-blocking APIs, there are moments when no additional bytes can be read yet. In Netty, one `channelRead` event may supply too few bytes for a frame, or enough for several frames.

**Invariant 3 — A successful write does not mean arrived or processed.** `writeAndFlush()` submits data to the asynchronous write path and returns a `ChannelFuture`. When that future succeeds, you must not infer that the receiving application has decoded or processed the message. If proof of processing is needed, the protocol must include an application-level ACK along with timeout/retry rules.

Consequently, the following pattern is **unsafe** if you expect each received `ByteBuf` to be one message:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ByteBuf bytes = (ByteBuf) msg;
    try {
        // Wrong if the protocol does not define boundaries matching
        // each channelRead() invocation.
        processMessage(bytes.toString(StandardCharsets.UTF_8));
    } finally {
        bytes.release();
    }
}
```

If the client sends `"LOGIN\n"` and Netty receives `"LOG"` and `"IN\n"` separately, `processMessage` is invoked with incomplete data. If Netty receives `"LOGIN\nPING\n"` together, the method receives two commands joined together. The solution is **message framing** before decoding and business processing.

## 4. Framing: Turning a Byte Stream into Bounded Messages

The application protocol must define rules so a decoder knows when a complete message has been received and where the next message begins.

| Technique | Rule | Best suited for | Limits to watch |
| --- | --- | --- | --- |
| Fixed length | Every message is exactly `N` bytes | Fixed-structure binary records | Wastes space when data length varies |
| Delimiter | Ends with a delimiter byte/sequence like `\n` | Line commands, simple text protocols | Requires escaping if delimiter can appear in payload; set max length |
| Length prefix | Header holds payload byte count, followed by payload | Binary protocols, variable-length messages | Must agree on endianness, length semantics, and max limit |
| Self-describing protocol structure | Parser based on headers, fields/lengths, chunking, state | HTTP and complex protocols | Parser must handle state, incomplete data, and malformed input |

Enforce framing rules on **both client and server**. If the two sides interpret the `length` field differently, one side will under-read bytes while the other may hang forever or mix multiple messages.

### 4.1. Delimiter Example

Convention: each command is UTF-8 text terminated by an LF byte (`0A`); the delimiter does not appear inside the message body. Wire data:

```text
50 49 4E 47 0A 50 4F 4E 47 0A
 P  I  N  G \n  P  O  N  G \n
```

Regardless of how TCP splits the bytes, the decoder must emit two messages `PING` and `PONG` once the delimiters are present. If `0A` has not appeared yet, it must buffer the partial data. If two `0A` bytes appear in a single read, it must be able to emit two messages.

With Netty:

```java
ch.pipeline().addLast(
    new LineBasedFrameDecoder(8192), // Line splitting with max length limit
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new MyLineHandler()              // Receives a complete single-line String
);
```

`LineBasedFrameDecoder` handles LF or CRLF per its configuration and strips the line ending from the output frame by default. Therefore, when sending a response line, the handler must append `"\n"` before `StringEncoder` encodes it. Framing **before** UTF-8 decoding also prevents mishandling multi-byte characters split across reads.

### 4.2. Length-Prefix Example

Binary convention: **4-byte unsigned/signed big-endian integer representing the number of payload bytes** (in Java applications, use a positive `int` and a length limit), followed by that exact number of payload bytes.

Example with two messages:

```text
Message 1: length = 3, payload = "cat"
00 00 00 03 | 63 61 74

Message 2: length = 2, payload = "OK"
00 00 00 02 | 4F 4B

TCP stream:
00 00 00 03 63 61 74 00 00 00 02 4F 4B
```

The decoder performs:

1. Fewer than 4 header bytes: keep the data as is and wait for the next read.
2. At least 4 bytes: read the payload byte count; validate non-negative/positive per contract and check against the maximum threshold.
3. Fewer than `length` payload bytes available: keep waiting; do not emit a partial message.
4. Full payload available: emit **exactly one** message, then continue parsing remaining bytes for the next message if present.
5. Invalid header or oversized message: reject the frame per error policy; do not allocate unbounded memory.

Note: UTF-8 byte count **differs** from Unicode character count. For example, `"đ"` takes two UTF-8 bytes (`C4 91`), even though Java's `String.length()` reports length in UTF-16 code units. The `length` field must count actual payload bytes.

## 5. Netty Mechanism: Accumulate Bytes First, Emit Frames Later

Netty provides `ByteToMessageDecoder` as the foundation for many framing decoders. Instead of requiring each `channelRead` to contain a complete message, the decoder **accumulates incomplete bytes**, extracts as many complete messages as available, and keeps the remainder for the next event.

```mermaid
sequenceDiagram
    participant C as TCP client
    participant N as Netty inbound ByteBuf
    participant D as Framing decoder
    participant H as Business handler
    C->>N: 00 00
    N->>D: First 2 bytes of header
    Note over D: Fewer than 4 bytes, no message emitted
    C->>N: 00 03 63
    N->>D: Last 2 bytes of header + "c"
    Note over D: Length = 3, payload only has 1 byte
    C->>N: 61 74 00 00 00 02 4F 4B
    N->>D: "at" + entire frame "OK"
    D->>H: Message "cat"
    D->>H: Message "OK"
```

Key point: **the decoder parses over the accumulated byte stream**, not each `ByteBuf` in isolation as an independent message.

### 5.1. Choosing Built-in Decoders

| Netty decoder | Protocol style | Configuration needed |
| --- | --- | --- |
| `FixedLengthFrameDecoder` | Constant-size frames | Fixed length |
| `LineBasedFrameDecoder` | Line-terminated frames | Max frame limit, delimiter stripping policy |
| `DelimiterBasedFrameDecoder` | Frames with one or more delimiters | Delimiter(s) and max frame limit |
| `LengthFieldBasedFrameDecoder` | Header containing a length field | Offset, length field width, length adjustment, bytes to strip, and max frame limit |
| Custom `ByteToMessageDecoder` | Complex or specialized protocols | Stateful parser, input validation, buffer ownership |

Do not write a custom decoder if a built-in decoder already expresses your protocol's framing accurately.

### 5.2. Configuring `LengthFieldBasedFrameDecoder`

With the `[4-byte big-endian length][payload]` convention above:

```java
new LengthFieldBasedFrameDecoder(
    4096, // maxFrameLength: max 4096 bytes, including header
    0,    // lengthFieldOffset: length field starts at byte 0
    4,    // lengthFieldLength: length field is 4 bytes long
    0,    // lengthAdjustment: length already equals exact payload byte count
    4     // initialBytesToStrip: strip 4 header bytes before passing upstream
);
```

With these parameters, the decoder outputs a `ByteBuf` containing only the **payload**, without the 4 header bytes. The 4096-byte limit applies to the **entire frame**; since the header occupies 4 bytes, the maximum payload size is **4092 bytes**.

**Do not misinterpret the length field:** some protocols define length as the size of the whole frame including the header. In that case, adjust `lengthAdjustment` and `initialBytesToStrip` accordingly. Sender and decoder must share the exact same contract; never guess from a field's name.

## 6. Sample Pipeline: Consistent Reading and Writing Under One Protocol

The following example illustrates both directions. Inbound: slice frames using a 4-byte length field, convert UTF-8 payload to `String`, and process. Outbound: encode `String` to a UTF-8 payload, prepend a 4-byte big-endian length, and send.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.MessageToByteEncoder;
import io.netty.handler.codec.string.StringDecoder;

import java.nio.charset.StandardCharsets;

public final class LengthPrefixedPipeline {
    private static final int MAX_FRAME_BYTES = 4096;
    private static final int HEADER_BYTES = 4;
    private static final int MAX_PAYLOAD_BYTES = MAX_FRAME_BYTES - HEADER_BYTES;

    public static ChannelInitializer<SocketChannel> initializer() {
        return new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel channel) {
                channel.pipeline().addLast(
                    new LengthFieldBasedFrameDecoder(
                        MAX_FRAME_BYTES, 0, HEADER_BYTES, 0, HEADER_BYTES
                    ),
                    new StringDecoder(StandardCharsets.UTF_8),
                    new LengthPrefixedStringEncoder(),
                    new SimpleChannelInboundHandler<String>() {
                        @Override
                        protected void channelRead0(
                                ChannelHandlerContext ctx, String message) {
                            // Handler only receives complete messages.
                            ctx.writeAndFlush("ACK:" + message);
                        }

                        @Override
                        public void exceptionCaught(
                                ChannelHandlerContext ctx, Throwable cause) {
                            cause.printStackTrace();
                            ctx.close();
                        }
                    }
                );
            }
        };
    }

    private static final class LengthPrefixedStringEncoder
            extends MessageToByteEncoder<String> {
        @Override
        protected void encode(
                ChannelHandlerContext ctx, String message, ByteBuf out) {
            byte[] payload = message.getBytes(StandardCharsets.UTF_8);
            if (payload.length > MAX_PAYLOAD_BYTES) {
                throw new EncoderException("Payload exceeds limit");
            }
            out.writeInt(payload.length); // 4 bytes big-endian
            out.writeBytes(payload);
        }
    }
}
```

At the server bootstrap layer, you can attach `.childHandler(LengthPrefixedPipeline.initializer())` to a `ServerBootstrap` using `NioServerSocketChannel`. The client must use an encoder and decoder with the same convention, or frame bytes to match.

In the example:

- `LengthFieldBasedFrameDecoder` can hold incomplete bytes across reads and split multiple frames in one read.
- `StringDecoder` only runs **after** framing, once the full payload of a message is available.
- `LengthPrefixedStringEncoder` computes actual UTF-8 bytes and writes the header. It must be present on the outbound path, because `StringDecoder` does not add a length prefix when writing.
- The handler works with `String` instead of manually concatenating `ByteBuf`s. `SimpleChannelInboundHandler<String>` manages the corresponding message lifecycle; when working with `ByteBuf`, pay extra attention to reference counting.

This snippet illustrates the pipeline and must be integrated with bootstrap setup, event loop group lifecycle management, and connection testing in a concrete application.

## 7. Writing a Custom Decoder: Handling Incomplete Data

When built-in decoders do not fit, you can extend `ByteToMessageDecoder`. For a length-prefix protocol, the golden rule is: **if a full frame is not yet available, do not permanently consume the header**, or retain state to continue parsing later.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class FourByteLengthDecoder extends ByteToMessageDecoder {
    private static final int MAX_PAYLOAD_BYTES = 4092;

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {
        if (in.readableBytes() < 4) {
            return; // Header incomplete
        }

        in.markReaderIndex();
        int payloadLength = in.readInt();

        if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
            throw new CorruptedFrameException("Invalid payload length");
        }

        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex(); // Rewind before header to re-read later
            return;
        }

        // Owns a reference to the extracted payload slice.
        // Downstream handlers must release it properly.
        out.add(in.readRetainedSlice(payloadLength));
    }
}
```

Technical notes:

- Never annotate `ByteToMessageDecoder` with `@Sharable`: each channel requires its own decoder with isolated accumulation state.
- `markReaderIndex()`/`resetReaderIndex()` prevents losing the 4 header bytes when the payload is incomplete.
- `readRetainedSlice()` creates a view retaining a reference to the underlying memory; **downstream receivers in the pipeline must manage `release()`**. Switching to `readBytes(...)` or another copying approach changes the memory ownership model.
- Always validate the length before waiting/allocating; in production, also enforce timeouts for clients sending partial frames to avoid holding connections and buffers indefinitely.
- Parse every complete frame available and leave remaining bytes intact. `ByteToMessageDecoder` repeatedly invokes `decode` while more messages can be produced; your decoder must guarantee every progressing step either consumes data or emits a valid result.

## 8. Testing with `EmbeddedChannel`: Intentionally Splitting and Coalescing Bytes

Do not only test the case where the client sends a whole frame in one shot. With Netty, `EmbeddedChannel` lets you feed bytes piecemeal into the pipeline and assert that the decoder emits the exact expected messages.

A JUnit 5 example testing **two frames whose input data is split across three writes**:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class LengthFramingTest {
    @Test
    void decodesPartialAndCoalescedFrames() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(4096, 0, 4, 0, 4)
        );

        try {
            // 4-byte header of frame "cat" split across two writes.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0})
            ));
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 3, 0x63})
            ));

            // Remainder of "cat" and entire frame "OK" in a single write.
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {
                    0x61, 0x74,
                    0, 0, 0, 2, 0x4f, 0x4b
                })
            ));

            ByteBuf first = channel.readInbound();
            ByteBuf second = channel.readInbound();
            try {
                assertNotNull(first);
                assertNotNull(second);
                assertEquals("cat", first.toString(StandardCharsets.UTF_8));
                assertEquals("OK", second.toString(StandardCharsets.UTF_8));
                assertNull(channel.readInbound());
            } finally {
                if (first != null) first.release();
                if (second != null) second.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

**What the test proves:** the number of input byte writes (three) has no direct relationship with the number of output messages (two). The decoder still recovers the exact data regardless of splitting or coalescing.

Cases to add when building real systems:

| Case | Expectation |
| --- | --- |
| Receiving only 1–3 bytes of a 4-byte header | No message emitted; keep bytes waiting |
| Header complete but payload short by one byte | No message emitted; do not lose header |
| Two complete frames in one `writeInbound` | Emit exactly two messages, preserving order |
| One frame ends and the next frame's header is partial | Emit first frame; keep partial header for next write |
| Negative, excessive, or over-limit length | Report error/close connection per policy; no unbounded allocation |
| Multi-byte UTF-8 data split across a read boundary | Decode `String` only after full payload arrives |
| Client sends partial frame then closes connection | Handle incomplete frame; do not invoke business logic with half a message |
| Encoder sends oversized payload | Reject sending invalid frame |
| Pipeline contains a handler retaining `ByteBuf` beyond callback | Ownership and `retain`/`release` must balance |

`EmbeddedChannel` tests decoder logic in the JVM without opening real sockets. It does not prove behavior around network bandwidth, TCP retransmission, MTU, or packet loss; integration tests over real TCP are still needed.

## 9. Common Wrong Fixes

### 9.1. "Call `read()` until the exact number of bytes just sent arrives"

The receiver **does not know the byte count of each sender `write`**, unless the protocol itself provides that information. Waiting based on false assumptions can hang, consume bytes from the next message, or over-read. Read until **one complete frame per the protocol** arrives, not based on write counts.

### 9.2. "Enabling `TCP_NODELAY` eliminates sticky packets"

`TCP_NODELAY` affects Nagle's algorithm and TCP segment sending decisions. It does not turn TCP into a message transport and does not bind `read()` to `write()`. Enable or disable `TCP_NODELAY` based on latency and throughput requirements; **framing is still mandatory**.

Similarly, calling `flush()` more often does not create message boundaries at the receiver.

### 9.3. "Just convert every `ByteBuf` to a String and concatenate when incomplete"

Converting to `String` before knowing byte boundaries risks misdecoding UTF-8 characters split in the middle. Using an unbounded `StringBuilder` that just waits for `\n` allows a malicious client to send gigabytes without a newline. Bound frame sizes, decode only after framing, and close connections when limits are exceeded.

### 9.4. "If no message is ready, call `sync()` or `Thread.sleep()` in the handler"

Handlers run on an `EventLoop`, where one thread can serve many channels. Blocking there stalls other connections, while incoming bytes might only be processed once the event loop gets a chance to run. A framing decoder must **yield control** when bytes are missing and resume on the next read event.

### 9.5. "One `channelReadComplete` equals one finished message"

`channelReadComplete` signals that a channel read batch has completed per Netty's mechanics; it is **not an end-of-message marker**. Only the application-layer codec/framing can decide whether a message is complete.

### 9.6. "Only bounding the bytes of a single read is enough"

A frame can accumulate across many read cycles. Limiting `ByteBuf` size per individual read does not replace a **total frame limit**. You also need timeouts, buffer quotas, connection limits, and backpressure to prevent holding partial bytes indefinitely.

## 10. Comparison with UDP and TLS

### UDP Preserves Datagram Boundaries

Unlike TCP, UDP is **datagram-oriented**. One datagram send corresponds to one datagram unit at the receiver if delivered; two datagrams are never merged into a continuous stream as in TCP. With Netty, `DatagramChannel` receives `DatagramPacket`s containing both content and source/destination addresses.

However, UDP can lose, duplicate, or reorder packets; datagrams may be truncated if the receive buffer is too small depending on the API and OS; and IP fragmentation can cause an entire datagram to be dropped if one fragment is lost. If the application needs large payloads and guaranteed delivery, it must choose an appropriate mechanism.

### TLS Does Not Create Application Message Boundaries

When running Netty TCP over TLS with `SslHandler`, TLS authenticates/protects transport data per configuration and decrypts records into bytes for the application pipeline. **TLS record boundaries do not replace business message boundaries.** A framing decoder must still follow the TLS decryption layer to reconstruct messages properly.

## 11. How to Think When Designing and Troubleshooting

Check in order:

1. **Protocol:** where does a message start/end? Is length in bytes or characters? Does it include the header? Which endianness?
2. **Decoder:** does it accumulate incomplete bytes, split multiple frames in one buffer, reject oversized frames, and handle mid-frame disconnects?
3. **Pipeline:** does framing precede content decoding (UTF-8, JSON, protobuf, etc.)? Does the outbound encoder produce the exact header the inbound decoder expects?
4. **Memory:** which handler receives the `ByteBuf`? Who is responsible for `release()`? Are slices/retained buffers held in unbounded queues?
5. **Asynchrony:** does any handler block the `EventLoop`? When read/write rates mismatch, do you throttle via `isWritable()`, bound pending writes, and limit application queues?
6. **Testing:** have you deliberately split headers, split payloads, coalesced two frames, used multi-byte UTF-8, sent malformed headers, and closed mid-frame?

In practice, logging by `channelId`, accumulated byte count, header-parsed length, decoded frame count, frame errors, and processing latency helps pinpoint which layer is failing. For sensitive data, log sizes, metadata, and error codes rather than dumping raw payloads.

## 12. Applied Questions

1. A client calls `writeAndFlush()` three times, once per message. Can the server receive a single `channelRead` containing all three? Why?
2. A server receives `00 00 00 05 48 45` under a `[4-byte length][payload]` protocol. Is the decoder allowed to emit a message yet? How many bytes are still missing?
3. Why must a length-prefix decoder call `resetReaderIndex()` if it has read the header but the payload is incomplete?
4. When a UTF-8 frame containing emoji is split across multiple TCP reads, should UTF-8 decoding happen before or after framing? Explain.
5. Why can't `TCP_NODELAY` and increasing `SO_RCVBUF` replace framing rules?
6. What is the difference between a TCP segment, an IP fragment, and an application message?
7. A device sends `length = 2_000_000_000` and stops sending. What safeguards should the server have?
8. Can you conclude a client has processed a command as soon as the write `ChannelFuture` succeeds? What mechanism is needed if business logic requires confirmation?

**Hands-on exercise:** build a `[4-byte length][UTF-8 payload]` pipeline and test it with `EmbeddedChannel` across at least six cases: incomplete header, incomplete payload, two coalesced frames, trailing split frame, multi-byte UTF-8, and oversized frame. Then use a real TCP client to send one frame byte by byte across multiple writes and verify the server runs business logic exactly once when the message is complete.

## 13. Key Takeaways

**TCP provides a byte stream, not messages.** The boundaries of `write`, TCP segments, `read`, and `channelRead` can differ completely from application message boundaries. You must design clear **framing** and ensure the decoder buffers incomplete bytes, extracts multiple complete frames when ready, validates sizes, and handles errors. Netty assists with `ByteToMessageDecoder` and built-in decoders; `EmbeddedChannel` lets you test unfavorable split/coalesce patterns without depending on how the network happens to deliver data.
