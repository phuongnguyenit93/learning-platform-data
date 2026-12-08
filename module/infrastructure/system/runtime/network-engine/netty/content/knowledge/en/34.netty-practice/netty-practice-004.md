# Writing a Codec with Fragmentation and Coalescing Tests

In Netty, a single read from a socket does not correspond to a single application message. TCP provides a continuous byte stream: one frame may arrive across multiple reads, and multiple frames may appear together in a single read. The codec must restore exact message boundaries before handing data to handlers.

This practice builds a binary codec with a header containing the payload length, then uses **EmbeddedChannel** to test two critical scenarios: a single frame split into multiple chunks and multiple frames coalesced into the same input stream. The example belongs to the **RUNTIME_NETWORK_ENGINE_NETTY** module, focusing on building asynchronous clients/servers with Netty, handling Channel pipelines, and safely managing ByteBuf.

## Objectives

After this lesson, you can:

- Explain why TCP does not preserve message boundaries.
- Design a frame format with a length field and size limits.
- Write a decoder using ByteToMessageDecoder to accumulate bytes, wait for incomplete data, and emit multiple messages when needed.
- Write an encoder using MessageToByteEncoder.
- Test codecs independently of real sockets using EmbeddedChannel.
- Manage ByteBuf ownership and avoid blocking the EventLoop during decoding.

## 1. The Problem of Fragmentation and Coalescing

Suppose an application sends the message `HELLO` over TCP. The sender may call write once, but the receiver can observe the data in any of the following ways:

- **Fragmentation:** the header arrives first, the payload arrives later; or a single frame is split across multiple reads.
- **Coalescing:** a single read contains all of frame A and part or all of frame B.
- **Combination of both:** one read ends in the middle of frame A, and the next read contains the remainder of A along with frames B and C.

TCP only guarantees byte ordering. It does not guarantee that each write corresponds to one read. Therefore, logic like "each channelRead is one message" breaks when network load, packet sizes, or execution scheduling changes.

The codec must turn the byte stream into a sequence of complete messages:

1. Accumulate received bytes.
2. Check if enough bytes exist for the header.
3. Read the payload length from the header.
4. If the payload is incomplete, preserve the data and wait for the next read.
5. Once a full frame is available, emit a message.
6. Continue processing if the buffer contains another frame.

Netty already supports this accumulation mechanism in ByteToMessageDecoder. We only need to implement how to recognize a single frame.

## 2. Designing the Frame Format

We use an illustrative protocol with an 8-byte header:

| Offset | Size | Field | Meaning |
|---:|---:|---|---|
| 0 | 2 bytes | Magic | Fixed value `0xCAFE`, used to detect malformed data |
| 2 | 1 byte | Version | Protocol version, e.g., `1` |
| 3 | 1 byte | Type | Message type |
| 4 | 4 bytes | Payload length | Number of payload bytes, unsigned integer, big-endian |
| 8 | N bytes | Payload | Message content |

In this example, the maximum payload is 1 MiB. Total frame length equals `8 + payload length`.

Conventions agreed between encoder and decoder:

- Multi-byte integers use big-endian. ByteBuf's `writeShort`, `writeInt`, `readUnsignedShort`, and `readUnsignedInt` methods use this byte order by default.
- The length field counts only the payload, excluding the 8-byte header.
- The decoder rejects invalid magic or version values.
- The decoder rejects payloads larger than the limit before waiting for or slicing the payload.
- Type is an unsigned byte; the application can validate supported types at the message-handling layer.

The size limit is part of the protocol. Without a limit, a malformed or malicious header could force the decoder to buffer an excessive amount of data.

## 3. Message Model

The message holds the payload inside a ByteBuf. We extend DefaultByteBufHolder so the message object also carries a reference count and follows the buffer's lifecycle.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.DefaultByteBufHolder;

public final class WireMessage extends DefaultByteBufHolder {
    private final int version;
    private final int type;

    public WireMessage(int version, int type, ByteBuf content) {
        super(content);
        this.version = version;
        this.type = type;
    }

    public int version() {
        return version;
    }

    public int type() {
        return type;
    }
}
~~~

The payload passed to the constructor is a resource owned by WireMessage. When the message is released, the underlying ByteBuf has its reference count decremented accordingly.

This representation avoids copying the payload to a byte array on every decode. In return, anywhere holding onto the message after the callback must follow Netty's retain/release rules.

## 4. Writing a Decoder to Handle Incomplete Data

ByteToMessageDecoder manages the cumulation buffer: bytes from multiple reads are accumulated so the decoder can see a complete frame. The decoder does not need to maintain its own list of TCP chunks.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

import java.util.List;

public final class WireMessageDecoder extends ByteToMessageDecoder {
    static final int MAGIC = 0xCAFE;
    static final int VERSION = 1;
    static final int HEADER_LENGTH = 8;
    static final int MAX_PAYLOAD = 1024 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        // Header not yet complete: preserve readerIndex and wait for more bytes.
        if (in.readableBytes() < HEADER_LENGTH) {
            return;
        }

        in.markReaderIndex();

        int magic = in.readUnsignedShort();
        int version = in.readUnsignedByte();
        int type = in.readUnsignedByte();
        long payloadLength = in.readUnsignedInt();

        if (magic != MAGIC) {
            throw new CorruptedFrameException(
                    "Invalid magic: " + Integer.toHexString(magic));
        }

        if (version != VERSION) {
            throw new CorruptedFrameException(
                    "Unsupported protocol version: " + version);
        }

        // Read length as long because the wire field is uint32.
        // Check bounds before casting to int.
        if (payloadLength > MAX_PAYLOAD) {
            throw new TooLongFrameException(
                    "Payload exceeds limit: " + payloadLength);
        }

        // Header has been read, but payload has not fully arrived.
        // Reset to the beginning of the frame so the next decode re-reads the header.
        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex();
            return;
        }

        // Retained slice: the new message owns a reference to the payload.
        ByteBuf payload = in.readRetainedSlice((int) payloadLength);
        out.add(new WireMessage(version, type, payload));
    }
}
~~~

Three things determine the correctness of the decoder:

**Check for a full header before reading.** If fewer than 8 bytes are available, the decoder returns without altering readerIndex. When new data arrives, Netty invokes decode again on the cumulation buffer.

**Mark and reset readerIndex when the payload is incomplete.** The decoder needs to read the length field to know how many bytes to wait for. If the payload is not complete, `resetReaderIndex()` rewinds the buffer to the start of the frame. Without resetting, the next decode would treat payload bytes as magic or version and corrupt the entire stream.

**Only emit a message once the entire payload is present.** `readRetainedSlice` creates a view over the existing memory and increments the reference count. The message holds ownership of that reference. The decoder avoids copying the payload, but consumers of the message must release it at the right time.

After emitting a message, ByteToMessageDecoder continues invoking decode if bytes remain in the buffer. Thus, a single read containing two or more frames still yields all corresponding messages.

## 5. Writing the Frame-Generating Encoder

The encoder writes the header and payload in the exact defined order. It only reads the available byte range of the payload without modifying the source buffer's readerIndex.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToByteEncoder;
import io.netty.handler.codec.TooLongFrameException;

public final class WireMessageEncoder
        extends MessageToByteEncoder<WireMessage> {

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            WireMessage msg,
            ByteBuf out) {

        if (msg.version() != WireMessageDecoder.VERSION) {
            throw new EncoderException(
                    "Unsupported protocol version: " + msg.version());
        }

        if (msg.type() < 0 || msg.type() > 255) {
            throw new EncoderException("Type must fit in one unsigned byte");
        }

        ByteBuf payload = msg.content();
        int payloadLength = payload.readableBytes();

        if (payloadLength > WireMessageDecoder.MAX_PAYLOAD) {
            throw new TooLongFrameException(
                    "Payload exceeds limit: " + payloadLength);
        }

        out.writeShort(WireMessageDecoder.MAGIC);
        out.writeByte(msg.version());
        out.writeByte(msg.type());
        out.writeInt(payloadLength);
        out.writeBytes(payload, payload.readerIndex(), payloadLength);
    }
}
~~~

MessageToByteEncoder manages the input message using Netty's reference counting mechanism and releases the message after encoding succeeds or fails. Therefore, when passing a message into the outbound pipeline, the caller must treat it as an ownership transfer per pipeline convention; do not release the same reference again after transferring it.

## 6. Installing the Codec in the Channel Pipeline

The decoder handles inbound data; the encoder handles outbound messages. They can be registered in ChannelInitializer as follows:

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;

public final class ClientChannelInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel channel) {
        channel.pipeline()
                .addLast("decoder", new WireMessageDecoder())
                .addLast("encoder", new WireMessageEncoder())
                .addLast("application", new MessageHandler());
    }
}
~~~

MessageHandler is the business handler receiving WireMessage. If the handler extends SimpleChannelInboundHandler<WireMessage>, Netty automatically releases the message after the `channelRead0` callback finishes. If you need to pass the message to an asynchronous task running after the callback, retain it before handing it off and release it in a `finally` block inside that task.

Do not perform database queries, synchronous HTTP calls, long lock waits, or heavy CPU processing inside the decoder. Decoding runs on the Channel's EventLoop; a blocking operation can slow down all other Channels sharing that EventLoop. The decoder should focus on header validation, size limiting, and payload slicing.

Each Channel needs its own decoder instance. ByteToMessageDecoder holds cumulation state and must not be annotated `@Sharable` or shared across multiple Channels.

## 7. Testing Fragmentation and Coalescing with EmbeddedChannel

EmbeddedChannel runs a Netty pipeline directly inside the test process. We can feed controlled ByteBuf chunks into the pipeline to simulate how TCP splits or merges bytes without opening a socket.

The examples below use JUnit 5. Create a helper class to generate a frame in the exact designed format:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

final class WireCodecTestSupport {
    private WireCodecTestSupport() {
    }

    static byte[] frame(int type, byte[] payload) {
        ByteBuf buffer = Unpooled.buffer(8 + payload.length);
        try {
            buffer.writeShort(0xCAFE);
            buffer.writeByte(1);
            buffer.writeByte(type);
            buffer.writeInt(payload.length);
            buffer.writeBytes(payload);

            byte[] result = new byte[buffer.readableBytes()];
            buffer.readBytes(result);
            return result;
        } finally {
            buffer.release();
        }
    }
}
~~~

### 7.1. A Single Frame Arriving Across Multiple Reads

We split the frame into three consecutive writes. The first chunk contains 5 bytes so the header is incomplete; the second chunk completes the header but adds only 2 payload bytes; the final chunk completes the payload. This split exercises both waiting branches of the decoder.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class WireMessageDecoderFragmentationTest {

    @Test
    void decodesFrameSplitAcrossReads() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new WireMessageDecoder());

        byte[] payload = "xin chao".getBytes(StandardCharsets.UTF_8);
        byte[] wire = WireCodecTestSupport.frame(7, payload);
        int headerSplitAt = 5;
        int payloadSplitAt = WireMessageDecoder.HEADER_LENGTH + 2;

        try {
            boolean producedAfterPartialHeader = channel.writeInbound(
                    Unpooled.wrappedBuffer(
                            Arrays.copyOfRange(wire, 0, headerSplitAt)));

            assertFalse(producedAfterPartialHeader);
            assertNull(channel.readInbound());

            boolean producedAfterPartialPayload = channel.writeInbound(
                    Unpooled.wrappedBuffer(
                            Arrays.copyOfRange(
                                    wire, headerSplitAt, payloadSplitAt)));

            assertFalse(producedAfterPartialPayload);
            assertNull(channel.readInbound());

            boolean producedAfterFinalPart = channel.writeInbound(
                    Unpooled.wrappedBuffer(
                            Arrays.copyOfRange(
                                    wire, payloadSplitAt, wire.length)));

            assertTrue(producedAfterFinalPart);

            WireMessage decoded = channel.readInbound();
            assertNotNull(decoded);

            try {
                assertEquals(1, decoded.version());
                assertEquals(7, decoded.type());

                byte[] actualPayload =
                        new byte[decoded.content().readableBytes()];
                decoded.content().getBytes(
                        decoded.content().readerIndex(), actualPayload);

                assertArrayEquals(payload, actualPayload);
            } finally {
                decoded.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test confirms that the decoder retains the first chunk when the header is incomplete, then resets readerIndex when the header is complete but the payload is still missing. The first two writes produce no messages; the final write completes the frame and pushes the message onto the inbound queue.

### 7.2. Multiple Frames Arriving in a Single Read

Next, we concatenate the bytes of two frames into one buffer and write it into EmbeddedChannel at once. The decoder must emit two WireMessages in the exact order.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WireMessageDecoderCoalescingTest {

    @Test
    void decodesMultipleFramesFromOneRead() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new WireMessageDecoder());

        byte[] firstPayload = "first".getBytes(StandardCharsets.UTF_8);
        byte[] secondPayload = "second".getBytes(StandardCharsets.UTF_8);
        byte[] firstFrame = WireCodecTestSupport.frame(1, firstPayload);
        byte[] secondFrame = WireCodecTestSupport.frame(2, secondPayload);

        byte[] combined = new byte[firstFrame.length + secondFrame.length];
        System.arraycopy(firstFrame, 0, combined, 0, firstFrame.length);
        System.arraycopy(
                secondFrame, 0, combined,
                firstFrame.length, secondFrame.length);

        WireMessage first = null;
        WireMessage second = null;

        try {
            assertTrue(channel.writeInbound(
                    Unpooled.wrappedBuffer(combined)));

            first = channel.readInbound();
            second = channel.readInbound();

            assertNotNull(first);
            assertNotNull(second);
            assertEquals(1, first.type());
            assertEquals(2, second.type());
            assertNull(channel.readInbound());

            assertPayload(first, firstPayload);
            assertPayload(second, secondPayload);
        } finally {
            if (first != null) {
                first.release();
            }
            if (second != null) {
                second.release();
            }
            channel.finishAndReleaseAll();
        }
    }

    private static void assertPayload(WireMessage message, byte[] expected) {
        byte[] actual = new byte[message.content().readableBytes()];
        message.content().getBytes(message.content().readerIndex(), actual);
        assertArrayEquals(expected, actual);
    }
}
~~~

The key point is that the decoder does not stop after the first message. ByteToMessageDecoder continues invoking decode as long as data remains in the cumulation buffer. Therefore, two consecutive frames are emitted within the same `writeInbound` call.

### 7.3. Verifying the Encoder Writes the Exact Wire Format

Testing the encoder helps catch offset shifts, wrong field ordering, or writing total frame length instead of payload length.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WireMessageEncoderTest {

    @Test
    void writesHeaderAndPayload() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new WireMessageEncoder());

        byte[] payload = "ok".getBytes(StandardCharsets.UTF_8);
        WireMessage message = new WireMessage(
                1, 9, Unpooled.wrappedBuffer(payload));

        try {
            assertTrue(channel.writeOutbound(message));

            ByteBuf encoded = channel.readOutbound();
            assertNotNull(encoded);

            try {
                assertEquals(0xCAFE, encoded.readUnsignedShort());
                assertEquals(1, encoded.readUnsignedByte());
                assertEquals(9, encoded.readUnsignedByte());
                assertEquals((long) payload.length, encoded.readUnsignedInt());

                byte[] actualPayload = new byte[encoded.readableBytes()];
                encoded.readBytes(actualPayload);
                assertArrayEquals(payload, actualPayload);
            } finally {
                encoded.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The three tests above cover the core behaviors: the encoder builds the exact frame, the decoder waits when a frame is incomplete, and the decoder splits multiple frames in a single read. In a real project, add tests for invalid magic, unsupported version, oversized payload, empty payload, and size boundaries such as 1 byte or exactly the maximum limit.

## 8. Using LengthFieldBasedFrameDecoder When Appropriate

For protocols with a simple length field, Netty provides LengthFieldBasedFrameDecoder to handle accumulation and frame splitting. For this lesson's format:

- Header is 8 bytes long.
- Length field starts at offset 4.
- Length field occupies 4 bytes.
- Length value counts only the payload.
- Do not strip any bytes from the frame before the parser reads the header.

The frame decoder can be configured as follows:

~~~java
pipeline.addLast(
        "frameDecoder",
        new LengthFieldBasedFrameDecoder(
                WireMessageDecoder.HEADER_LENGTH
                        + WireMessageDecoder.MAX_PAYLOAD,
                4,
                4,
                0,
                0));
pipeline.addLast("messageParser", new WireMessageFrameParser());
~~~

WireMessageFrameParser in this setup is a MessageToMessageDecoder<ByteBuf> that reads an already complete frame, verifies magic/version, and constructs a WireMessage. Do not place WireMessageDecoder after LengthFieldBasedFrameDecoder because both handle accumulation and frame boundary detection. Choose one of the two approaches:

- Use a custom WireMessageDecoder when you want full control over reading the header, validating length, and slicing the payload in a single class.
- Use LengthFieldBasedFrameDecoder when the protocol fits length-field configuration, followed by a parser dedicated to reading the frame's contents.

Whichever approach you choose, magic, version, type, and payload limits must still be validated at the appropriate layer.

## 9. Common Bugs and How to Handle Them

| Bug | Consequence | Fix |
|---|---|---|
| Assuming one read equals one message | Lost or mis-merged message boundaries | Use ByteToMessageDecoder or an appropriate frame decoder |
| Reading header when bytes are insufficient | Under-reading data or index errors | Check `readableBytes()` before reading |
| Not resetting readerIndex when payload is incomplete | Subsequent decode starts in the middle of a frame | Mark before reading header and reset if waiting is needed |
| Using signed int for uint32 without checking | Large length values can turn negative | Read with `readUnsignedInt()` into long, check bounds, then cast |
| Not bounding payload size | Cumulation buffer can grow excessively large | Set MAX_PAYLOAD and reject frames exceeding the limit |
| Using `readSlice()` and keeping payload after callback | Payload may be freed with the parent buffer | Use `readRetainedSlice()` or copy intentionally |
| Forgetting to release message in standard handler | Reference memory leak | Transfer ownership explicitly, pair retain/release properly |
| Releasing message twice after encoder already received it | Reference count may drop below 0 | Follow outbound pipeline ownership transfer conventions |
| Blocking EventLoop inside decode | Other Channels using that EventLoop slow down | Keep parsing fast in decoder; offload blocking work to a suitable executor |

When a message is emitted from the decoder, ownership of the payload reference transfers into WireMessage. If the handler uses SimpleChannelInboundHandler, the message is normally released automatically after the callback. If the handler keeps the message for later processing, retain it before the callback ends and ensure release on every branch, even when the task fails.

For structural errors such as invalid magic or oversized length, this example chooses to fail fast by throwing an exception. The application should decide the Channel-level policy: log bounded details, close invalid connections, and avoid logging entire sensitive payloads. If the protocol requires re-synchronizing after garbage bytes, a bounded magic-search algorithm must be designed and tested separately; do not silently discard bytes arbitrarily.

## 10. Self-Verification Checklist

Before deploying the codec to a client/server, verify:

- Encoder and decoder use the same byte order, offsets, and length definition.
- Decoder does not emit a message when only a partial header or payload is available.
- Decoder emits all messages when a single buffer contains multiple frames.
- Empty payloads and payloads exactly at the limit are handled consistently.
- Oversized payloads are rejected before creating a retained slice.
- Every message retained outside a callback has balanced retain/release calls.
- Decoder is a separate instance per Channel.
- Work inside the EventLoop executes quickly without waiting on synchronous I/O.

You can extend this practice with the following tasks:

1. Write a test sending a frame byte by byte, rather than just splitting it into two parts.
2. Write a test sending three consecutive frames where the first read ends in the middle of the second frame.
3. Add a checksum at the end of the payload and only emit the message after the checksum validates.
4. Add concrete types for login and heartbeat messages, then test unsupported types.
5. Implement the same protocol using LengthFieldBasedFrameDecoder and compare parser complexity.

Once the fragmentation, coalescing, and ByteBuf lifecycle tests pass, the codec has a reliable foundation for integration into a Netty pipeline.
