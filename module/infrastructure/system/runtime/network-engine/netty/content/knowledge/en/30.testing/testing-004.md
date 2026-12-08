# Testing Byte-by-Byte, Split Frames, and Coalesced Frames

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, servers and clients use Netty to read and write data asynchronously over TCP/UDP, processing events with `Channel`, `EventLoop`, pipeline handlers, and codecs. A framing bug can cause a server to misparse a request, merge two messages into one, or wait forever on an incomplete frame. Because TCP provides a **byte stream**, the boundary of a single `channelRead` call is not the boundary of an application message.

This lesson focuses on how to test codecs and pipelines when data arrives in different patterns: **one byte at a time**, **a single frame split into multiple chunks**, **multiple frames coalesced into a single read**, and **a complete frame accompanied by the start of the next frame**. The primary tool is `EmbeddedChannel` paired with precisely controlled `ByteBuf` inputs.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain why TCP does not preserve message boundaries and why a single `channelRead` can contain less than, equal to, or more than one frame.
- Design framing based on length fields, delimiters, or fixed-length protocol structures.
- Write tests for headers/bodies split at arbitrary positions, byte-by-byte delivery, coalesced frames, and incomplete trailing remainders.
- Use `EmbeddedChannel` to test `ByteToMessageDecoder`, `LengthFieldBasedFrameDecoder`, and handlers without opening a real socket.
- Manage `ByteBuf` ownership and reference counting in tests; distinguish input buffers, decoder-emitted buffers, and buffers remaining in the pipeline.
- Add tests for malformed frames, size limits, mid-frame EOF, ordering, backpressure, and integration tests on real transports.

## 2. TCP is a byte stream, not a message stream

Suppose an application sends two frames:

~~~text
Frame A: [length=3][cat]
Frame B: [length=4][bird]
Wire:    [length=3][cat][length=4][bird]
~~~

TCP guarantees byte order within a reliable connection, but it does not promise that each write on the sender maps to one read on the receiver. The OS, buffering, packetization, and scheduler timing can all change how bytes are delivered to the application.

~~~mermaid
flowchart TD
    A[Sender writes Frame A] --> W[TCP byte stream]
    B[Sender writes Frame B] --> W
    W --> X{How bytes arrive at receiver}
    X --> Y[Read 1: half header]
    X --> Z[Read 1: A + B together]
    X --> Q[Read 1: single byte]
    Y --> R[Decoder accumulates until full frame]
    Z --> S[Decoder splits two frames]
    Q --> R
~~~

Cases that must be supported:

| Data arriving at `channelRead` | Example | What a correct decoder must do |
| --- | --- | --- |
| Incomplete header | 1 byte of a 2-byte length field | Retain bytes, emit no frame yet |
| Complete header, incomplete body | Header declares 10 bytes, only 4 body bytes arrived | Retain bytes, wait for more |
| Exactly one frame | Complete header + body | Emit exactly one message |
| Multiple consecutive frames | Frame A + Frame B | Emit A and B separately in order |
| Complete frame + start of next frame | A + part of B | Emit A, keep partial B waiting |
| Frame split at arbitrary points | Header and body split into arbitrary chunks | Decode result is independent of chunking |
| Malformed frame | Negative/invalid/oversized length per protocol | Reject per policy without unbounded allocation |

**Rule:** a codec must produce the exact same sequence of decoded messages for every valid segmentation of the same byte stream. This property is far more important than testing only a few "clean" reads.

UDP has different semantics: each datagram preserves message boundaries at the transport layer. IP fragmentation is handled beneath UDP; the Netty application receives datagrams, not individual IP fragments like TCP reads. Do not mechanically apply TCP byte-stream tests to UDP. However, UDP still requires testing oversized datagrams, packet loss, duplicates, out-of-order delivery, and invalid payloads.

## 3. Example length-prefixed protocol

We use an illustrative protocol:

- Header is 2 bytes, unsigned big-endian integer.
- Header value is the payload byte count, excluding the 2-byte header.
- Payload may contain any bytes; no delimiter is used to find the end.
- Maximum total frame size is 1,024 bytes, so maximum payload is 1,022 bytes.
- Each complete frame corresponds to one application message.

Example:

~~~text
Payload "cat" = 63 61 74 (hex)
Length        = 00 03
Frame         = 00 03 63 61 74

Payload "bird" = 62 69 72 64 (hex)
Length         = 00 04
Frame          = 00 04 62 69 72 64
~~~

With Netty, you can use `LengthFieldBasedFrameDecoder`:

~~~java
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

static LengthFieldBasedFrameDecoder newFrameDecoder() {
    int maxFrameLength = 1024; // includes 2-byte length field
    int lengthFieldOffset = 0;
    int lengthFieldLength = 2;
    int lengthAdjustment = 0;
    int initialBytesToStrip = 2; // strip header, emit payload only
    return new LengthFieldBasedFrameDecoder(
        maxFrameLength,
        lengthFieldOffset,
        lengthFieldLength,
        lengthAdjustment,
        initialBytesToStrip
    );
}
~~~

Parameter meanings:

| Parameter | Value | Explanation |
| --- | ---: | --- |
| `maxFrameLength` | 1,024 | Maximum total bytes of a frame, including the length field |
| `lengthFieldOffset` | 0 | Header starts at the beginning of the frame |
| `lengthFieldLength` | 2 | Header occupies 2 bytes |
| `lengthAdjustment` | 0 | Length value counts payload only, no adjustment needed |
| `initialBytesToStrip` | 2 | Strip header before emitting the frame to downstream handlers |

If the protocol requires downstream handlers to receive the header as well, set `initialBytesToStrip` to 0 and test the output format accordingly. Parameters must reflect the exact wire protocol contract; confusing "length includes header" with "length is payload only" is a common cause of framing misalignment.

## 4. Custom decoder: consume only when a full frame has arrived

For custom framing, `ByteToMessageDecoder` provides cumulation to accumulate bytes across multiple reads. A simple decoder for a 2-byte header can be written as:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.TooLongFrameException;
import java.util.List;

public final class TwoByteLengthDecoder extends ByteToMessageDecoder {
    private static final int MAX_PAYLOAD = 1022;

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {
        if (in.readableBytes() < 2) {
            return; // Incomplete header
        }

        in.markReaderIndex();
        int length = in.readUnsignedShort();

        if (length > MAX_PAYLOAD) {
            throw new TooLongFrameException(
                "Payload exceeds limit: " + length);
        }

        if (in.readableBytes() < length) {
            in.resetReaderIndex(); // Incomplete body, preserve header as well
            return;
        }

        // Create a retained slice so the output message has independent ownership.
        out.add(in.readRetainedSlice(length));
    }
}
~~~

Three points to control:

1. Incomplete header: consume zero bytes.
2. Header read, but incomplete body: reset reader index back before the header and wait for remaining bytes.
3. Full frame: emit exactly one payload; `readRetainedSlice` keeps a reference count so the output message stays valid while the decoder manages cumulation.

`ByteToMessageDecoder` calls `decode` repeatedly as long as progress is made, so a single read can produce multiple outputs. Never mark this handler `@Sharable`: the decoder holds per-Channel cumulation state. In practice, prefer built-in decoders if they match the protocol; custom decoders need thorough tests for length, overflow, index reset, zero-length, and lifecycle.

## 5. Why use EmbeddedChannel?

`EmbeddedChannel` provides an in-memory Netty pipeline. Tests can proactively push individual `ByteBuf` instances inbound, read decoded messages, push messages outbound, and inspect events without opening a real TCP socket.

| Tool | Used for |
| --- | --- |
| `EmbeddedChannel` | Running pipelines/handlers in synchronous tests with controllable inputs |
| `writeInbound(...)` | Pushing data into the head of the inbound pipeline |
| `readInbound()` | Retrieving messages emitted by handlers/decoders |
| `writeOutbound(...)` / `readOutbound()` | Testing the outbound write path |
| `runPendingTasks()` | Running tasks scheduled on the `EmbeddedEventLoop` |
| `runScheduledPendingTasks()` | Running scheduled tasks due on the embedded clock |
| `finish()` | Signaling channel completion and processing final events |
| `finishAndReleaseAll()` | Finishing the channel and releasing remaining messages in queues |

Basic framing test:

~~~java
EmbeddedChannel channel =
    new EmbeddedChannel(newFrameDecoder());

channel.writeInbound(Unpooled.wrappedBuffer(bytes));
ByteBuf payload = channel.readInbound();

try {
    // Verify payload content
} finally {
    ReferenceCountUtil.release(payload);
    channel.finishAndReleaseAll();
}
~~~

The snippet above illustrates the API only. In real tests, assert nullability and message count, ensure cleanup in `finally`, and never release the same buffer twice. `EmbeddedChannel` does not fully simulate kernel sockets, packet loss, TCP congestion, socket-level TLS handshakes, or real network timing; it is best suited for pipeline and codec logic with deterministic inputs.

## 6. Preparing frame helper methods in tests

Use JUnit 5 and a Netty 4.x version compatible with the project. The helper below creates frames matching the protocol in section 3:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;

static byte[] frame(String text) {
    byte[] payload = text.getBytes(StandardCharsets.UTF_8);
    if (payload.length > 1022) {
        throw new IllegalArgumentException("Payload too large");
    }

    return ByteBuffer.allocate(2 + payload.length)
        .order(ByteOrder.BIG_ENDIAN)
        .putShort((short) payload.length)
        .put(payload)
        .array();
}

static byte[] concat(byte[]... parts) {
    int total = 0;
    for (byte[] part : parts) {
        total += part.length;
    }

    ByteBuffer combined = ByteBuffer.allocate(total);
    for (byte[] part : parts) {
        combined.put(part);
    }
    return combined.array();
}
~~~

The `frame` helper is only for valid test data. When testing malformed frames, construct byte arrays manually so you can express invalid lengths, lengths above max, truncated headers, or incomplete bodies. Do not use a self-validating helper to generate data that the helper itself would reject.

## 7. Testing a frame arriving one byte at a time

This is an extreme yet highly informative scenario: send each byte in its own `ByteBuf`. The decoder must not emit the payload until the very last byte of the frame arrives.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.util.ReferenceCountUtil;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FrameFragmentationTest {
    private static LengthFieldBasedFrameDecoder decoder() {
        return new LengthFieldBasedFrameDecoder(1024, 0, 2, 0, 2);
    }

    @Test
    void decodesOnlyAfterTheLastByteArrives() {
        EmbeddedChannel channel = new EmbeddedChannel(decoder());
        byte[] wire = frame("netty");

        try {
            for (int i = 0; i < wire.length; i++) {
                channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] { wire[i] }));

                if (i < wire.length - 1) {
                    assertNull(channel.readInbound(),
                        "Must not emit frame while bytes are missing");
                }
            }

            ByteBuf decoded = channel.readInbound();
            assertNotNull(decoded);
            try {
                assertEquals("netty",
                    decoded.toString(StandardCharsets.UTF_8));
            } finally {
                ReferenceCountUtil.release(decoded);
            }

            assertNull(channel.readInbound(),
                "A frame must be emitted exactly once");
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test simultaneously exercises splitting the 2-byte header, splitting the body, accumulating multiple fragments in the decoder, and emitting exactly one output when enough data arrives. To ensure tests do not rely on a specific split point, also test every split position in a frame.

### 7.1. Testing every two-chunk split position

For a frame of N bytes, there are N−1 ways to split it into two non-empty chunks. Each time, create a fresh channel, send the first part, and then send the remainder:

~~~java
@Test
void decodesForEveryTwoChunkSplit() {
    byte[] wire = frame("fragmented-payload");

    for (int split = 1; split < wire.length; split++) {
        EmbeddedChannel channel = new EmbeddedChannel(decoder());
        try {
            byte[] first = Arrays.copyOfRange(wire, 0, split);
            byte[] second = Arrays.copyOfRange(wire, split, wire.length);

            channel.writeInbound(Unpooled.wrappedBuffer(first));
            assertNull(channel.readInbound(),
                "Split " + split + " must not emit frame early");

            channel.writeInbound(Unpooled.wrappedBuffer(second));
            ByteBuf decoded = channel.readInbound();
            assertNotNull(decoded, "Split " + split + " must produce a frame");

            try {
                assertEquals("fragmented-payload",
                    decoded.toString(StandardCharsets.UTF_8));
            } finally {
                ReferenceCountUtil.release(decoded);
            }
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test uses `Arrays.copyOfRange`, so import `java.util.Arrays`. The loop only tests two-chunk splits; the byte-by-byte test in the previous section tests splitting into single-byte chunks. You can add random chunk sizes with a fixed seed to reproduce failures, but they should not replace deterministic boundary cases.

## 8. Testing multiple frames coalesced into one read

TCP may deliver a single chunk containing multiple frames. The decoder must emit each frame in order rather than merging payloads into one message.

~~~java
@Test
void decodesSeveralCoalescedFramesInOrder() {
    EmbeddedChannel channel = new EmbeddedChannel(decoder());

    try {
        byte[] wire = concat(frame("one"), frame("two"), frame("three"));
        channel.writeInbound(Unpooled.wrappedBuffer(wire));

        assertFrame(channel, "one");
        assertFrame(channel, "two");
        assertFrame(channel, "three");
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}

private static void assertFrame(EmbeddedChannel channel, String expected) {
    ByteBuf actual = channel.readInbound();
    assertNotNull(actual, "Missing frame: " + expected);
    try {
        assertEquals(expected, actual.toString(StandardCharsets.UTF_8));
    } finally {
        ReferenceCountUtil.release(actual);
    }
}
~~~

A common decoder bug is emitting only one frame and waiting for the next `channelRead`. `ByteToMessageDecoder` can invoke decode multiple times over remaining bytes in cumulation; the decoder must continue processing until insufficient data remains for the next frame.

Do not rely on `channelRead` invocation counts to count requests. Count the number of **decoded messages** at the protocol/application layer.

## 9. Complete frames followed by an incomplete frame

A common real-world scenario: one read contains Frame A, Frame B, and the beginning of Frame C. The decoder must emit A and B, retain the beginning of C, and emit C only when its remaining bytes arrive.

~~~java
@Test
void keepsTrailingPartialFrameForTheNextRead() {
    EmbeddedChannel channel = new EmbeddedChannel(decoder());

    try {
        byte[] third = frame("tail");
        byte[] partialThird = Arrays.copyOfRange(third, 0, 3);
        byte[] firstRead = concat(
            frame("alpha"),
            frame("beta"),
            partialThird
        );

        channel.writeInbound(Unpooled.wrappedBuffer(firstRead));
        assertFrame(channel, "alpha");
        assertFrame(channel, "beta");
        assertNull(channel.readInbound(),
            "Third frame lacks full body so it must not be emitted yet");

        byte[] remainder = Arrays.copyOfRange(third, 3, third.length);
        channel.writeInbound(Unpooled.wrappedBuffer(remainder));
        assertFrame(channel, "tail");
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

This test catches decoders that discard trailing bytes after emitting the first frame, or consume the next frame's header when its body has not fully arrived. It is one of the highest-value tests for a stream decoder.

## 10. Testing malformed inputs, size limits, and EOF

Fragmentation tests are only meaningful when the decoder is also protected against invalid data. At minimum, include these cases:

| Input | What to verify |
| --- | --- |
| Header length = 0 | Allowed or rejected per protocol; if allowed, emits an empty frame exactly once |
| Payload at exact limit | Decodes successfully |
| Payload larger than limit | Emits protocol error / closes channel per policy; does not buffer unboundedly |
| Truncated 1-byte header then channel close | No fake message produced; records truncated frame if protocol requires |
| Complete header, incomplete body then channel close | Partial body is not treated as a valid request |
| Length field bytes forming abnormal values | No integer overflow when computing total frame length |
| Multiple frames with a corrupted middle frame | Reject/close behavior is clear; does not silently continue with a misaligned stream |
| Payload containing `0x00`, delimiters, or multi-byte UTF-8 | Length framing does not confuse boundaries based on content |

`LengthFieldBasedFrameDecoder` enforces `maxFrameLength` and raises an error when a frame exceeds the limit. Configure an exception-handling handler in the pipeline to record the reason, close the connection, or return a protocol error. Do not log arbitrary attacker payloads.

**Mid-frame EOF:** TCP closing while the decoder still holds an incomplete cumulation buffer is a distinct scenario. Do not assume built-in decoders automatically turn every partial frame into an application error matching your contract. Decide whether the protocol allows discarding partial frames or must record `TRUNCATED_FRAME`; if explicit detection is needed, use a stateful decoder/handler and inspect during `channelInactive`/`decodeLast`.

Example application-level policy:

~~~text
onChannelInactive:
    if decoder.hasIncompleteFrame():
        record(TRUNCATED_FRAME)
        failPendingRequestOrCloseSession()
    releaseChannelScopedResources()
~~~

This is pseudocode; the incomplete state should be exposed by a custom decoder or tracked at the framing layer. Never access `ByteToMessageDecoder`'s internal cumulation directly, as that is an implementation detail.

## 11. Testing ownership and reference counting

A codec test can pass content assertions while still leaking `ByteBuf` instances. In Netty, ownership flows along the pipeline:

- `writeInbound(buffer)` transfers the buffer into the pipeline; the caller must not continue using or arbitrarily release it after transferring ownership.
- The decoder may retain data in cumulation while waiting for subsequent bytes.
- When the decoder emits a `ByteBuf` output, the test receives it via `readInbound()` and must release it once the test takes ownership.
- Messages still in `EmbeddedChannel` queues must be freed with `finishAndReleaseAll()`.
- When a handler rejects a message in `ChannelInboundHandlerAdapter`, the handler is responsible for releasing the message if it does not forward it.
- `SimpleChannelInboundHandler` auto-releases the message after the callback; do not release it again unless you called `retain` to keep it.

Cleanup pattern:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(decoder());
try {
    channel.writeInbound(inputBuffer); // Ownership transfers into the pipeline
    ByteBuf output = channel.readInbound();
    if (output != null) {
        try {
            assertExpected(output);
        } finally {
            ReferenceCountUtil.release(output);
        }
    }
} finally {
    channel.finishAndReleaseAll(); // Clean up unread messages and channel
}
~~~

You can enable `ResourceLeakDetector` at an appropriate level in tests or use paranoid mode in a small test suite. Paranoid detection carries significant overhead, so do not enable it globally in production. The leak detector is a supporting tool; explicit reference count and ownership assertions are still necessary.

## 12. Testing multi-handler pipelines

A decoder does not operate in isolation. After framing, there may be authentication, command decoders, business handlers, and outbound encoders. Verify:

1. Split byte streams decode into complete messages.
2. Each message passes through downstream handlers exactly once and in order.
3. A single read containing three frames triggers three handling passes, not one.
4. Handlers do not corrupt reader indices or release buffers owned by other handlers.
5. Decoder exceptions reach `exceptionCaught` and close/reject per protocol.
6. Outbound responses are encoded into exact wire bytes; testable via `writeOutbound` and `readOutbound`.
7. EventLoop tasks or scheduled tasks in handlers run via `runPendingTasks`/`runScheduledPendingTasks` when tests involve scheduling.

Example pipeline:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(1024, 0, 2, 0, 2),
    new CommandDecoder(),
    new BusinessTestHandler()
);
~~~

`CommandDecoder` and `BusinessTestHandler` are application classes. In tests, use an observer handler to count messages and verify received content. If a handler is stateful, create a separate instance per channel or strictly control sharable scope. Never annotate a decoder with cumulation state as `@Sharable`.

## 13. Invariance: the same byte stream must yield the same result

A stronger testing strategy is generating a wire stream with multiple frames and slicing it in different ways. The decoded output must always match the original payload list.

Example with three frames:

~~~text
Wire = F1 || F2 || F3
Expected = [payload(F1), payload(F2), payload(F3)]

Partition A: [F1 || F2 || F3]
Partition B: [1 byte] [1 byte] ... [1 byte]
Partition C: [2 bytes] [7 bytes] [3 bytes] [rest]
Partition D: [F1 + half F2] [remaining half F2 + F3]
~~~

You can write a test generating chunks with a fixed seed:

~~~java
static List<byte[]> splitWithSeed(byte[] wire, Random random) {
    List<byte[]> chunks = new ArrayList<>();
    int offset = 0;

    while (offset < wire.length) {
        int size = 1 + random.nextInt(Math.min(8, wire.length - offset));
        chunks.add(Arrays.copyOfRange(wire, offset, offset + size));
        offset += size;
    }
    return chunks;
}
~~~

Re-run with the same seed on test failure to reproduce the exact segmentation sequence. To assert invariance, for each partition: create a new `EmbeddedChannel`, feed each chunk sequentially, collect all messages, compare against expected, and release each output. Keep the deterministic boundary partitions from sections 7–9 so critical boundaries are always covered; random tests complement rather than replace them.

If using property-based testing, generate payload lists, encode them into wire bytes, choose random partitions, and assert `decode(partition(wire)) == originalPayloads`. Bound sizes and log seeds so tests neither generate oversized inputs nor become irreproducible.

## 14. Where do EmbeddedChannel and integration tests differ?

| Aspect | EmbeddedChannel | Real TCP integration test |
| --- | --- | --- |
| Arbitrary header/body chunking | Precisely controlled, stably repeatable | Possible, but hard to force the kernel to produce exact chunks |
| Multiple coalesced frames | Easy to build one `ByteBuf` with multiple frames | May happen depending on buffering |
| Decoders and pipeline handlers | Very suitable | Suitable for confirming wiring and lifecycle |
| Socket accept/connect, FIN/RST | Not fully simulated | Must be tested on loopback/real sockets |
| TLS handshake, certificates | Does not replace real handshake | Requires integration tests with TLS client/server |
| Backpressure and OS buffers | Tests handler reaction logic at a simulated level | Requires load and slow reader sockets to verify end-to-end |
| Packet loss/reordering | Not part of TCP stream model | Use proxy/network fault injection if needed |

A balanced test suite:

- **Unit/EmbeddedChannel:** every split point, byte-by-byte, coalesced, partial trailing frame, malformed length, output ordering, and ownership.
- **Integration/loopback:** real connections, client closing mid-frame, server shutdown, TLS, timeouts, and multiple requests over the same socket.
- **Load/fault tests:** many connections, slow senders/readers, bursts, backpressure, reconnects, and memory/latency observation.

Do not rely on a client `write()` producing a distinct TCP packet; that is not part of the socket contract. When you need to test receiving different chunk patterns, control them at the byte-stream/decoder test layer; when you need to test network/kernel behavior, use integration tests and observe real traffic.

## 15. Decoder and test suite review checklist

1. The protocol clearly defines length field/delimiter, byte order, whether length counts payload or total frame, and maximum limits.
2. The decoder emits no message on incomplete header/body; preserves insufficient bytes and processes multiple frames in one input.
3. Tests cover byte-by-byte, every split point, coalesced frames, and complete frame + partial next frame.
4. Tests verify ordering, count, contents, and no duplicate emissions or dropped bytes.
5. Tests cover malformed length, zero length, oversized frames, and mid-frame EOF according to protocol policy.
6. Input/output `ByteBuf` ownership is clear; read outputs are released, unread messages are cleaned up.
7. Stateful cumulation decoders are not shared across Channels; sharable handlers hold no per-request mutable state.
8. Integration tests exist for real sockets, TLS, and shutdown; do not treat `EmbeddedChannel` as a kernel emulator.
9. Random partition tests use a fixed seed, bounded data, and log the seed on failure.
10. Cumulation performance, copy count, direct memory, and queue limits are evaluated under load.

**Self-check:** the sender calls `writeAndFlush(frameA)` and then `writeAndFlush(frameB)`. Can the receiver receive both A and B in a single `channelRead`? **Yes.** The receiver could also receive A across multiple reads and B's header separated from its body. Thus, the decoder must accumulate bytes, emit all complete frames in order, and keep incomplete remainders. Byte-by-byte and coalesced tests together validate both sides of this stream contract.
