# Feeding Inbound Data and Verifying Decoded Messages

When testing a Netty pipeline, you need to verify that raw bytes pass through the right handlers and produce the exact messages expected by the application layer. A single TCP read may contain only part of a frame, or it may contain multiple consecutive frames. Therefore, testing only with a buffer containing a single complete message is not enough to prove that a decoder works properly.

This lesson uses `EmbeddedChannel` to feed inbound data directly into an in-memory pipeline. The example builds a simple protocol with a 4-byte length field at the start of each frame, then decodes the UTF-8 payload into a `Command` object. The tests verify complete frames, fragmented frames, and multiple frames coalesced into the same buffer.

## 1. How does inbound data flow through the pipeline?

On a TCP connection, the application receives a stream of bytes. TCP does not preserve application-layer message boundaries. Even if the sender writes a message in one call, the receiver may still read it in multiple chunks. Conversely, multiple writes on the sender side may be coalesced into a single read on the receiver side.

Netty handles this with the pipeline. Inbound handlers receive events in the order they were added to the pipeline, from head to tail:

```text
writeInbound(ByteBuf)
        |
        v
LengthFieldBasedFrameDecoder
        |
        v
CommandDecoder
        |
        v
inbound message queue
        |
        v
readInbound() -> Command
```

In the example:

- The first four bytes of the frame represent the payload length in big-endian byte order.
- The payload is a UTF-8 string, such as `PING:42`.
- `LengthFieldBasedFrameDecoder` waits for enough bytes, extracts the frame, and strips the length field.
- `CommandDecoder` converts the remaining payload into a `Command` object.

A single `writeInbound()` call might produce no messages yet if the decoder has only received part of a frame. Another call might cause the decoder to produce one or more messages.

## 2. Using EmbeddedChannel for inbound testing

`EmbeddedChannel` creates an in-memory channel with a real Netty pipeline. It lets you test handlers and codecs without opening a socket or starting a server.

Common operations:

| API | Purpose |
|---|---|
| `new EmbeddedChannel(handler...)` | Creates a channel and installs handlers in inbound order |
| `writeInbound(message...)` | Feeds messages into the head of the inbound pipeline |
| `readInbound()` | Retrieves messages forwarded by the pipeline to the inbound queue |
| `finish()` | Marks the channel finished and processes close events |
| `finishAndReleaseAll()` | Marks the channel finished and releases messages remaining in queues |
| `checkException()` | Checks for unhandled exceptions recorded by the channel |
| `runPendingTasks()` | Runs pending tasks in the channel's event loop |
| `runScheduledPendingTasks()` | Runs scheduled tasks that have become due |

`writeInbound()` returns `true` when at least one message has been forwarded to the `EmbeddedChannel` inbound queue; returning `false` typically means the pipeline has not yet produced a readable message. This return value is useful for checking whether a decoder is waiting for more data, though tests must still read the message and assert its actual contents.

If a business handler at the end of the pipeline consumes the message, the inbound queue may have no message left to read. In that case, assert the observable outcome of the handler, such as a list of received messages, collaborator calls, or business state.

## 3. Building a sample pipeline

The example below uses a protocol with the structure:

```text
+----------------------+--------------------------+
| Length (4 bytes)     | Payload (Length bytes)   |
+----------------------+--------------------------+
| 00 00 00 07          | P I N G : 4 2             |
+----------------------+--------------------------+
```

The length value is the payload byte count, excluding the four-byte length field. For the payload `PING:42`, the length is 7.

Configuring `LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4)` means:

- `maxFrameLength = 1024`: maximum total frame length, including the length field.
- `lengthFieldOffset = 0`: the length field begins at the first byte.
- `lengthFieldLength = 4`: the length field occupies four bytes.
- `lengthAdjustment = 0`: no extra adjustment is needed for the length value.
- `initialBytesToStrip = 4`: strips the four header bytes before passing the frame to the next handler.

The second handler converts the payload into a domain object:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

final class Command {
    private final String operation;
    private final String requestId;

    Command(String operation, String requestId) {
        this.operation = operation;
        this.requestId = requestId;
    }

    String operation() {
        return operation;
    }

    String requestId() {
        return requestId;
    }
}

final class CommandDecoder extends MessageToMessageDecoder<ByteBuf> {
    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf frame,
            List<Object> out) {

        String body = frame.toString(StandardCharsets.UTF_8);
        int separator = body.indexOf(':');

        if (separator <= 0 || separator == body.length() - 1) {
            throw new CorruptedFrameException(
                    "Command payload must contain an operation and request id");
        }

        String operation = body.substring(0, separator);
        String requestId = body.substring(separator + 1);
        out.add(new Command(operation, requestId));
    }
}
```

`MessageToMessageDecoder` is suitable when one input message is converted into one or more output messages. With this decoder type, Netty automatically releases the input message after `decode()` completes. The output `Command` object is a plain POJO, so it is not reference-counted.

In a real application, place the two handlers in the right order: frame decoder first, message decoder second. If you reverse the order, `CommandDecoder` will receive the length header as well and may misinterpret the payload.

## 4. Writing tests with JUnit 5

The following tests can live in the test source set. The two sample handlers can reside in the same test file for illustration; in an application, place them in an appropriate production package.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class CommandDecoderTest {

    private static EmbeddedChannel newChannel() {
        return new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4),
                new CommandDecoder()
        );
    }

    private static ByteBuf frame(String body) {
        ByteBuf buffer = Unpooled.buffer();
        appendFrame(buffer, body);
        return buffer;
    }

    private static void appendFrame(ByteBuf target, String body) {
        byte[] payload = body.getBytes(StandardCharsets.UTF_8);
        target.writeInt(payload.length);
        target.writeBytes(payload);
    }

    @Test
    void decodesOneCompleteFrame() {
        EmbeddedChannel channel = newChannel();

        try {
            assertTrue(channel.writeInbound(frame("PING:42")));

            Command command = channel.readInbound();
            assertNotNull(command);
            assertEquals("PING", command.operation());
            assertEquals("42", command.requestId());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void waitsUntilFragmentedFrameIsComplete() {
        EmbeddedChannel channel = newChannel();

        try {
            // Header declares a 7-byte payload, but only "PI" has arrived so far.
            ByteBuf firstPart = Unpooled.buffer();
            firstPart.writeInt(7);
            firstPart.writeBytes("PI".getBytes(StandardCharsets.UTF_8));

            assertFalse(channel.writeInbound(firstPart));
            assertNull(channel.readInbound());

            // Remaining bytes complete the "PING:42" payload.
            ByteBuf secondPart = Unpooled.wrappedBuffer(
                    "NG:42".getBytes(StandardCharsets.UTF_8)
            );

            assertTrue(channel.writeInbound(secondPart));

            Command command = channel.readInbound();
            assertNotNull(command);
            assertEquals("PING", command.operation());
            assertEquals("42", command.requestId());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void decodesMultipleFramesFromOneInboundBuffer() {
        EmbeddedChannel channel = newChannel();

        try {
            ByteBuf combined = Unpooled.buffer();
            appendFrame(combined, "PING:1");
            appendFrame(combined, "PONG:2");

            assertTrue(channel.writeInbound(combined));

            Command first = channel.readInbound();
            Command second = channel.readInbound();

            assertNotNull(first);
            assertNotNull(second);
            assertEquals("PING", first.operation());
            assertEquals("1", first.requestId());
            assertEquals("PONG", second.operation());
            assertEquals("2", second.requestId());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

The three tests above verify three important behaviors:

1. **Complete frame:** the pipeline emits exactly one `Command` with accurate fields.
2. **Fragmented frame:** the decoder retains incomplete data without emitting early; when the remaining bytes arrive, it emits `Command`.
3. **Multiple frames in one buffer:** the decoder splits each frame and emits two messages in the right order.

In the fragmentation test, the payload is seven bytes long. The first part contains the header and the two bytes `PI`; the second part contains the remaining five bytes `NG:42`. This simulates TCP read boundaries not aligning with protocol frame boundaries.

## 5. Expanding the test cases

A reliable decoder test suite should cover protocol edge cases. You can add the following cases to the same pipeline:

| Case | Input data | What to assert |
|---|---|---|
| Fragmented header | Send parts of the four-byte length field sequentially | Decoder does not read the length until the header is complete |
| Fragmented payload | Complete header, payload arrives in multiple parts | No message emitted before the full payload arrives |
| Two consecutive frames | One buffer containing two complete frames | Both messages received in the correct order |
| Oversized frame | Length field exceeds configured limit | Decoder rejects the frame, typically with `TooLongFrameException` |
| Malformed payload | Valid frame, but payload lacks separator or has invalid structure | Decoder emits the appropriate protocol error |
| Empty frame | Payload length is 0 | Behavior follows the defined protocol convention |
| Trailing partial data | One complete frame followed by part of another frame | Emits the complete frame and keeps the remainder waiting |
| Channel close with partial data | Feed part of a frame then finish the channel | Close behavior is well-defined and does not leak buffers |

For oversized frames, check limits at the framing layer before allocating or accumulating large payloads. For malformed payloads, separate framing structure errors from application content errors: the frame decoder is responsible for boundaries and lengths; the message decoder is responsible for message syntax.

If a handler implements `exceptionCaught()`, test the error path as well. A handler might record the error and swallow the exception; in that case, the test should verify the error state exposed by the handler. If the exception is unhandled, use `assertThrows` around `writeInbound()` or call `checkException()` to verify the error recorded by `EmbeddedChannel`.

## 6. Verifying that business handlers receive the right message

When a pipeline has a business handler at the end, that handler usually consumes the message so it no longer appears in `readInbound()`. Attach an observer handler in tests to collect received messages:

```java
import io.netty.channel.ChannelHandlerContext;

final class RecordingCommandHandler
        extends io.netty.channel.SimpleChannelInboundHandler<Command> {

    private final java.util.List<Command> received =
            new java.util.ArrayList<>();

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            Command command) {
        received.add(command);
    }

    java.util.List<Command> received() {
        return received;
    }
}
```

Create the channel in order: `LengthFieldBasedFrameDecoder`, `CommandDecoder`, then `RecordingCommandHandler`. After calling `writeInbound(frame("PING:42"))`, assert that `received()` contains one element and its fields are accurate. This tests the entire path from raw input bytes to the business handler.

The recording handler in the example is for testing only. Do not share a stateful handler instance across multiple channels in an application unless it is explicitly designed to be shared. Each channel should have its own state or intentionally use stateless handlers.

## 7. Managing ByteBuf and the EmbeddedChannel lifecycle

Pipeline tests must also follow Netty's message ownership rules.

- When passing a `ByteBuf` to `writeInbound()`, treat ownership as transferred to the pipeline. Do not call `release()` again on the same buffer after feeding it to the channel.
- `ByteToMessageDecoder` manages the cumulation buffer when receiving fragmented data. Do not manually release the input buffer inside a subclass decoder unless the API contract explicitly requires it.
- `MessageToMessageDecoder` releases the input message after decoding. Messages added to the output list are forwarded to the next handler.
- If `readInbound()` returns a `ByteBuf` or a reference-counted object, ownership of that message transfers to the test code. Release it with `ReferenceCountUtil.release(message)` in a `finally` block.
- `finishAndReleaseAll()` releases messages remaining in the channel's queues. It cannot release a message that the test already pulled via `readInbound()` and is still holding.

The examples above read non-reference-counted `Command` objects, yet still call `finishAndReleaseAll()` in `finally` to clean up the channel and any leftover messages if an assertion fails.

Avoid testing by inspecting `refCnt()` on every internal decoder buffer. Verify ownership at boundaries your code controls: buffers passed into the channel, messages read out, and resources released when the test finishes. Only assert reference counts when it is an explicit part of the contract that a handler must uphold.

## 8. Event loop tasks and limitations of EmbeddedChannel

`EmbeddedChannel` is well-suited for synchronous handler and codec logic. If a handler schedules work on the event loop, call `runPendingTasks()` after feeding data to execute queued tasks. For scheduled tasks, use `runScheduledPendingTasks()` once their execution time has arrived on the `EmbeddedChannel` clock. Avoid using `Thread.sleep()` to wait in tests; it makes tests slow and flaky.

`EmbeddedChannel` does not open real TCP/UDP connections, nor does it fully simulate OS behavior, socket write pressure, TLS handshakes, or contention between multiple event loops. These tests prove pipeline and codec logic against the supplied sequence of messages. Add socket-based integration tests when you need to validate transport interaction, TLS, or real operational behavior.

For UDP, inbound messages are typically `DatagramPacket` instances carrying discrete datagrams with their own boundaries. Feed the exact message type expected by your UDP handler into `EmbeddedChannel`; do not apply TCP byte-stream fragmentation assumptions to datagram boundaries.

## 9. Troubleshooting guide when a test fails

When an assertion fails, check in order:

1. **No message after `writeInbound()`:** verify whether the data has a complete header and payload; check whether the length value counts the right number of bytes.
2. **Message exists but content is wrong:** check handler order, number of stripped header bytes, charset, and payload parsing logic.
3. **Fewer or more messages than expected:** check multiple frames in one buffer, partial trailing frames, and whether a downstream handler consumed the message.
4. **`TooLongFrameException` or `CorruptedFrameException` thrown:** check frame limits and payload format contracts.
5. **`IllegalReferenceCountException` thrown:** audit ownership transfers, `release()` sites, and messages read from the inbound queue.
6. **Tests depend on order or timing:** check whether pending tasks were executed via `runPendingTasks()`; avoid sleeping or sharing stateful handlers across tests.

A solid inbound test always proves two things: the pipeline emits a message only when enough protocol bytes have arrived, and the emitted message contains the exact data required by the application layer. Combining complete frames, fragmented frames, coalesced frames, malformed inputs, and buffer lifecycle checks catches most common bugs when building Netty codecs and handlers.
