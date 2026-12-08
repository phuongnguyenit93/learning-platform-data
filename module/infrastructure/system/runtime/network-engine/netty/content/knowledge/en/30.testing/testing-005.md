# Testing Malformed Data, Oversized Lengths, and Invalid Protocol States

In a Netty application, incoming data passes through the pipeline before reaching business logic. A frame can be split across multiple TCP reads, multiple frames can arrive in a single read, and a remote peer can send truncated data, malformed data, or intentionally abnormal length declarations. A handler may also receive a syntactically valid message that is invalid at the current point in the session—such as sending data before authentication.

This lesson focuses on testing those three error categories at the decoder and handler boundaries: malformed data, oversized lengths, and invalid protocol state transitions. The examples use Java, Netty, and JUnit 5. Types such as **ProtocolMessage** and **MessageType** are illustrative application types; replace them with the actual types of the protocol you are building.

## 1. Testing objectives and principles

A good test suite must prove the following behaviors:

- Malformed data is rejected deterministically; the decoder never produces a business message from an invalid frame.
- Lengths are validated before allocating memory, copying payloads, or casting numbers in ways that could overflow.
- Incomplete frames are retained to be joined with subsequent TCP reads; when the connection closes with a frame still incomplete, the application identifies it as truncated data.
- Syntactically valid messages sent out of order are rejected according to the session state machine.
- Errors do not leak **ByteBuf** instances, leave the channel in a half-valid state, or block the EventLoop.
- Valid messages right at boundary limits are still processed properly, avoiding overly strict checks that discard valid data.

Before writing tests, establish the protocol contract: header structure, length representation, maximum sizes, message types, which states permit each message type, and the error-handling policy. Tests must verify the chosen contract rather than inventing arbitrary expectations per test.

## 2. Classifying invalid inputs and expected outcomes

| Error category | Example | Behavior to verify |
|---|---|---|
| Invalid header | Missing header bytes, wrong magic number, unsupported version | Emit no message; report error or close channel per policy |
| Invalid length | Negative length for signed field, length above limit, overflow when adding header | Reject before allocating or reading payload |
| Incomplete frame | Header declares 100 bytes, but peer sends 20 bytes and closes | Do not emit a complete frame; detect truncated frame at stream end |
| Invalid payload | Unknown enum, invalid UTF-8 string, missing required field, bad checksum | Do not pass corrupted data to the business layer |
| Invalid state | Sending DATA before AUTH, duplicate AUTH, message after CLOSE | Reject transition and apply close or message-rejection policy |
| Excessive business size | Frame within transport limit, but username, list, or metadata field is too large | Reject according to field-specific business limits |

Separate frame limits from per-field limits. For example, a 64 KiB maximum frame does not mean a username field is allowed to be 64 KiB long. Each field may need a smaller limit suited to its purpose.

## 3. Safe length validation in decoders

### 3.1. Validate before allocating

Suppose a TCP protocol uses an unsigned 4-byte header representing the payload byte count. The decoder must check for enough header bytes, read the length, compare it against the limit, and only then cast the length to **int** or slice the payload.

~~~java
final class StrictFrameDecoder extends ByteToMessageDecoder {
    private static final int HEADER_BYTES = Integer.BYTES;

    private final int maxPayloadLength;

    StrictFrameDecoder(int maxPayloadLength) {
        if (maxPayloadLength < 0) {
            throw new IllegalArgumentException("maxPayloadLength must be >= 0");
        }
        this.maxPayloadLength = maxPayloadLength;
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        in.markReaderIndex();
        long payloadLength = in.readUnsignedInt();

        if (payloadLength > maxPayloadLength) {
            throw new TooLongFrameException("Payload exceeds configured limit");
        }

        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex();
            return;
        }

        // Only cast after proving the value fits within int limits.
        out.add(in.readRetainedSlice((int) payloadLength));
    }

    @Override
    protected void decodeLast(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        // When the stream ends, decode any remaining complete frames.
        while (in.isReadable()) {
            int readerIndexBeforeDecode = in.readerIndex();
            decode(ctx, in, out);

            if (in.readerIndex() == readerIndexBeforeDecode) {
                break;
            }
        }

        // Unconsumed bytes indicate a truncated header or payload at EOF.
        if (in.isReadable()) {
            throw new CorruptedFrameException("Connection ended with an incomplete frame");
        }
    }
}
~~~

The example assumes a 32-bit unsigned length field and a payload limit not exceeding **Integer.MAX_VALUE**. If the protocol specifies a signed field, read with **readInt()** and reject negative values. If the protocol uses a 64-bit length, check limits on **long** before any addition, allocation, or cast.

Avoid writing code like:

~~~java
int length = in.readInt();
ByteBuf payload = ctx.alloc().buffer(length);
~~~

This snippet allocates before validating the length. Negative values can cause allocation failures; huge values can consume unexpected amounts of memory. Calculations such as **headerLength + payloadLength** must also be checked for overflow before being used as a frame size.

### 3.2. Using Netty's built-in decoder

For protocols with standard length fields, **LengthFieldBasedFrameDecoder** is often more appropriate than a custom decoder. For example, if a 4-byte field at offset 0 represents the payload byte count and maximum payload is 1,024 bytes:

~~~java
int maxPayloadLength = 1024;
int maxFrameLength = Integer.BYTES + maxPayloadLength;

pipeline.addLast(new LengthFieldBasedFrameDecoder(
        maxFrameLength,
        0,
        Integer.BYTES,
        0,
        Integer.BYTES,
        true
));
~~~

**maxFrameLength** includes the header. Passing **true** as the last argument instructs the decoder to fail fast as soon as it detects a frame exceeding the limit. Built-in decoders handle length-based framing; the application must still validate field values, encodings, permissions, and protocol state in downstream handlers.

**ByteToMessageDecoder** maintains per-channel cumulation buffers, so never annotate such decoder classes as **@Sharable** and never share one instance across multiple channels.

## 4. Testing decoders with EmbeddedChannel

**EmbeddedChannel** lets you run a pipeline in memory without opening sockets. It is the right approach for testing decoders, encoders, and handlers message by message. Tests still traverse Netty's handler invocation mechanism, allowing observation of emitted messages, exceptions, and channel state.

### 4.1. Creating the decoder and releasing resources

~~~java
class StrictFrameDecoderTest {
    private static final int MAX_PAYLOAD = 1024;

    @Test
    void rejectsPayloadAboveLimit() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new StrictFrameDecoder(MAX_PAYLOAD));

        try {
            ByteBuf input = Unpooled.buffer(Integer.BYTES)
                    .writeInt(MAX_PAYLOAD + 1);

            assertThrows(
                    TooLongFrameException.class,
                    () -> channel.writeInbound(input)
            );
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test proves that the decoder rejects an oversized length immediately upon reading the header. It does not need to send a huge payload; sending only the header is enough to verify the decoder does not wait or allocate based on an invalid length.

If the length field is signed, add tests for negative values. If the field is unsigned, test the maximum representable values in the protocol and ensure they are rejected before casting to **int**.

### 4.2. Testing frames split across multiple reads

TCP is a byte stream and does not preserve message boundaries. A single read may contain only part of a header or payload. The decoder must retain incomplete data and resume when subsequent bytes arrive.

~~~java
@Test
void waitsForRemainingPayloadBeforeEmittingFrame() {
    EmbeddedChannel channel =
            new EmbeddedChannel(new StrictFrameDecoder(1024));

    try {
        // Header declares a 3-byte payload, but the first read only has 1 byte.
        boolean firstProducedMessage = channel.writeInbound(
                Unpooled.buffer()
                        .writeInt(3)
                        .writeByte(0x61)
        );

        assertFalse(firstProducedMessage);
        assertNull(channel.readInbound());

        // The remaining two bytes complete the frame.
        boolean secondProducedMessage = channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0x62, 0x63})
        );

        assertTrue(secondProducedMessage);

        ByteBuf payload = channel.readInbound();
        try {
            assertEquals("abc", payload.toString(StandardCharsets.UTF_8));
        } finally {
            payload.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

The test verifies two facts: the decoder emits no message when the payload is incomplete, and emits the exact payload once enough bytes arrive. You can extend tests by splitting the header byte-by-byte, splitting the payload at multiple offsets, or sending multiple consecutive frames in a single write.

### 4.3. Testing multiple frames in a single read

A single TCP read can also contain multiple consecutive frames. Feed two encoded frames in the same **ByteBuf**, then verify the decoder emits two messages in the right order. This test catches decoders that process only one frame and drop the rest or mishandle reader indices.

### 4.4. Testing truncated frames on connection close

An incomplete frame while the connection is open is normal; it can be completed in a later read. However, if the channel closes while the header or payload is still incomplete, that data is a truncated frame.

The **decodeLast** method in the decoder example actively rejects remaining bytes when the stream ends. Test this scenario by writing a partial frame and then closing the channel, verifying that the pipeline reports an error per the chosen policy. When testing exceptions during **finish()**, still ensure messages and buffers remaining in the channel are released.

## 5. Testing malformed payloads and fields

After the decoder identifies frame boundaries, higher-level handlers or codecs must validate content. Common checks include:

- Whether the message type belongs to the set of protocol-supported values.
- Whether the version, magic number, reserved bits, and flags follow the specification.
- Whether required fields are present and optional fields obey limits.
- Whether numeric values are in valid ranges and sums, products, or casts avoid overflow.
- Whether strings have valid encoding and lengths are measured in bytes or characters per specification.
- Whether checksums or signatures are valid if required by the protocol.

For UTF-8, **new String(bytes, StandardCharsets.UTF_8)** may substitute malformed byte sequences with replacement characters. If the protocol requires rejecting invalid UTF-8, use **CharsetDecoder** with **CodingErrorAction.REPORT**, and write tests for missing continuation bytes, invalid continuation bytes, and overlong sequences.

A malformed-payload test should verify both outcomes and side effects: no business message is emitted, session state is unchanged, and the channel is closed or the message rejected per contract. Avoid asserting only that an exception occurred; an exception might be caught and logged in the pipeline while the invalid message still propagates to a downstream handler.

## 6. Testing protocol state

### 6.1. Defining the state machine before writing tests

Example protocol requiring an authentication handshake before exchanging data:

| Current state | Message received | Outcome |
|---|---|---|
| WAIT_AUTH | Valid AUTH | Transition to READY |
| WAIT_AUTH | Disallowed DATA or CLOSE | Reject and close channel |
| READY | Valid DATA | Process data, remain in READY |
| READY | Duplicate AUTH | Reject per protocol |
| READY | Valid CLOSE | Close channel |
| READY | Unsupported message | Reject per protocol |

This table serves as the contract for testing. For a real protocol, add states like HANDSHAKING, AUTHENTICATING, CLOSING, or FAILED if they carry distinct meaning. Each state transition should specify the input message, validity conditions, new state, and failure behavior.

### 6.2. Handler validating message ordering

The example below assumes **ProtocolMessage** has a **getType()** method and **MessageType** has values **AUTH**, **DATA**, and **CLOSE**.

~~~java
final class SessionStateHandler
        extends SimpleChannelInboundHandler<ProtocolMessage> {

    private enum State {
        WAIT_AUTH,
        READY
    }

    private State state = State.WAIT_AUTH;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            ProtocolMessage message) {

        if (state == State.WAIT_AUTH) {
            if (message.getType() != MessageType.AUTH) {
                throw new CorruptedFrameException(
                        "Message received before authentication"
                );
            }

            // Transition state only after AUTH is fully validated.
            state = State.READY;
            return;
        }

        if (message.getType() == MessageType.AUTH) {
            throw new CorruptedFrameException("Duplicate AUTH message");
        }

        if (message.getType() == MessageType.DATA) {
            // Process DATA after validating business fields.
            return;
        }

        if (message.getType() == MessageType.CLOSE) {
            ctx.close();
            return;
        }

        throw new CorruptedFrameException("Unsupported message for current state");
    }
}

final class CloseOnProtocolError extends ChannelInboundHandlerAdapter {
    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx,
            Throwable cause) {

        // Application can log safely before closing the channel.
        ctx.close();
    }
}
~~~

Place the error-handling handler after the state-checking handler in the inbound pipeline so exceptions are forwarded to **CloseOnProtocolError**. In a real application, log only the metadata needed for diagnosis; do not log tokens, passwords, or full sensitive payloads.

### 6.3. Testing out-of-order messages

~~~java
@Test
void closesChannelWhenDataArrivesBeforeAuthentication() {
    EmbeddedChannel channel = new EmbeddedChannel(
            new SessionStateHandler(),
            new CloseOnProtocolError()
    );

    try {
        channel.writeInbound(new ProtocolMessage(MessageType.DATA));
        channel.runPendingTasks();

        assertFalse(channel.isActive());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Add tests for valid AUTH followed by valid DATA, duplicate AUTH while READY, valid CLOSE, and unsupported messages. Testing valid paths is crucial: it ensures the handler does not mistakenly close the channel when messages arrive in the right order.

For handlers with multiple state transitions, test every edge of the state machine. Pay special attention to exceptions occurring between validation and state update: the state must not transition to READY if authentication fails.

## 7. Testing TCP and UDP according to transport characteristics

TCP provides a byte stream. Therefore, TCP tests must cover split headers, split payloads, coalesced frames in a single read, and incomplete frames on channel close. **ByteToMessageDecoder** fits this framing model.

UDP preserves datagram boundaries at the application layer. For UDP, each datagram must be validated independently: datagram size, header, internal length, and payload must be consistent within that datagram itself. You can test with a handler receiving **DatagramPacket**; do not merge missing bytes from one datagram into the next as a TCP stream decoder accumulates bytes. Oversized or malformed datagrams must be dropped per protocol policy.

**EmbeddedChannel** is very helpful for pipeline logic, but it does not fully simulate sockets, IP fragmentation, UDP packet loss, network timeouts, TCP resets, or kernel backpressure. When these transport properties affect product behavior, add integration tests using real sockets and controlled network conditions in the test environment.

## 8. Managing ByteBuf and avoiding leaks in tests

Netty uses reference counting to manage buffer lifecycles. Tests must follow the same ownership rules as production code:

- When passing a **ByteBuf** into the pipeline, treat ownership as transferred to the pipeline or receiving handler per the handler's contract.
- If a test reads a **ByteBuf** from the inbound queue, the test must release that buffer after assertions.
- **readRetainedSlice** increments the reference count; the recipient of the slice must release it once.
- **SimpleChannelInboundHandler** automatically releases the received message after the callback by default. If you need to keep the message past the callback, call **retain()** and assume responsibility for releasing it later.
- Call **finishAndReleaseAll()** during cleanup to free messages still sitting in inbound or outbound queues.

You can enable Netty's Resource Leak Detector at a strict level in test configurations to find missing release paths. The leak detector helps spot buffer lifecycle bugs, but it does not replace clearly tracking who owns and must release each message.

Do not use **Thread.sleep()** to wait for handlers in `EmbeddedChannel` tests. Execute pending tasks using **runPendingTasks()** when needed, assert results directly, and use a clock abstraction when testing timeouts. Tests running on an EventLoop must avoid calling blocking APIs or performing synchronous I/O.

## 9. Recommended boundary test matrix

| Target | Value or scenario | What to assert |
|---|---|---|
| Payload length | 0 | Accepted or rejected per specification |
| Payload length | 1 and minimum valid value | Emits exact payload |
| Payload length | Exact maximum limit | Accepted without truncating data |
| Payload length | Maximum limit + 1 | Rejected before allocation |
| Length field | Negative if signed | Rejected |
| Length field | Maximum value of wire type | Safely rejected if over limit |
| Header | Missing part of header | Waits for more bytes while TCP remains open |
| Payload | Missing part of payload | Does not emit frame early |
| Stream end | Header or payload incomplete | Reports truncated frame |
| Payload | Invalid encoding or enum | Does not reach business layer |
| State | DATA before AUTH | Rejected per policy |
| State | Duplicate AUTH | Rejected per policy |
| State | DATA after valid AUTH | Continues processing |
| Multiple frames | Multiple frames in one read | Emits all frames in order |
| TCP fragmentation | One frame across multiple reads | Reassembles exactly one frame |

For every limit, test one below, equal to, and one above the limit. When adding header and payload lengths, test values near numeric type bounds to catch integer overflow. For protocols with multiple message types, enforce type-specific limits rather than a single global number.

## 10. When are integration tests or fuzz tests needed?

Unit tests with **EmbeddedChannel** are ideal for deterministic cases and fast bug reproduction. Add other test layers when protocol risks warrant them:

- Integration tests confirm that real clients and servers agree on framing, timeouts, connection close, and socket error handling.
- Fuzz tests feed random or mutated byte sequences into the decoder to uncover crashes, infinite loops without progress, abnormal allocations, and reader index bugs.
- Property-based tests verify invariants such as: encoding then decoding preserves valid messages; decoders emit nothing on incomplete frames; oversized lengths are always rejected.
- Load tests verify that high volumes of invalid messages do not block the EventLoop, cause unbounded memory growth, or saturate logs.

When a fuzz test finds a bug, save the smallest reproducing input and turn it into a permanent regression test. Whenever you modify the decoder or state handler, the regression test must continue proving the old bug does not return.

## 11. Completion criteria

Testing for malformed data can be considered sufficient when the test suite proves that:

1. The decoder rejects invalid headers and lengths before creating payloads or allocating based on untrusted sizes.
2. The decoder correctly handles fragmented frames and coalesced frames over TCP.
3. Closing a connection mid-frame is recognized as truncated data.
4. Payloads with invalid encoding, enums, or business fields never reach the processing layer.
5. The state machine rejects out-of-order messages while still accepting valid message sequences.
6. Every **ByteBuf** is released according to ownership rules; tests leave no messages lingering in queues.
7. Checks do not block the EventLoop or rely on arbitrary wait durations.

These tests form a protective barrier at the network boundary of a Netty application. The decoder bounds input structure and size; the handler ensures messages fit the session state; resource tests guarantee that error paths remain safe when peers send untrusted data.
