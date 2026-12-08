# EmbeddedChannel and Pipeline Testing Without Sockets

## 1. Why test the pipeline without opening a socket?

A **RUNTIME_NETWORK_ENGINE_NETTY** application typically combines multiple components into a processing path: a decoder that splits frames, a codec that converts bytes into messages, a handler that validates the protocol, a business handler that calls services, and an encoder that produces responses. A small bug in handler ordering, event forwarding, or `ByteBuf` management can break every connection.

If every test had to start a real server, open a port, create a client, and wait on the network, tests would be slow, environment-dependent, and hard to drive into edge cases such as split frames or two coalesced frames. Netty provides **`EmbeddedChannel`** to run `ChannelPipeline` in memory, allowing you to test handlers and codecs without a real TCP/UDP socket.

`EmbeddedChannel` is not just a simple mock of the `Channel` interface. It provides a real pipeline and inbound/outbound queues so you can feed messages in, read messages out, trigger pending tasks, and inspect state. As a result, most pipeline-layer logic can be tested quickly and deterministically.

The goal of this lesson in the **Testing** chapter is to know how to set up `EmbeddedChannel`, test inbound/outbound flows, framing, lifecycle, exceptions, scheduled tasks, and `ByteBuf` ownership, while also recognizing what still needs to be verified with real-socket integration tests.

## 2. What does `EmbeddedChannel` simulate?

An `EmbeddedChannel` can run Netty handlers in-process without binding a port or connecting to a network address. Tests can:

- Feed messages into the pipeline as inbound data using `writeInbound(...)`.
- Read messages forwarded by handlers via the inbound queue using `readInbound()`.
- Send messages along the outbound direction using `writeOutbound(...)`.
- Retrieve messages written to the outbound queue using `readOutbound()`.
- Inspect `Channel`, `ChannelPipeline`, `ChannelHandlerContext`, attributes, user events, and exceptions.
- Run enqueued tasks or due scheduled tasks using the embedded event loop API.
- Close the Channel and clean up remaining messages in the queues.

Data flow diagram:

~~~mermaid
flowchart LR
    A[Test code] -->|writeInbound| B[Inbound pipeline]
    B --> C[Decoder / Handler]
    C -->|fireChannelRead| D[Inbound queue]
    D -->|readInbound| A
    A -->|writeOutbound| E[Outbound pipeline]
    E --> F[Encoder / Outbound handler]
    F -->|write| G[Outbound queue]
    G -->|readOutbound| A
~~~

In practice, a pipeline may write outbound data while processing inbound data. In that case, the test calls `writeInbound(...)` and then retrieves the response with `readOutbound()`.

`EmbeddedChannel` does not create TCP packets, does not run kernel sockets, does not test NAT/firewalls, and does not fully simulate a TLS handshake over the network or load balancer behavior. It focuses on testing **handler and pipeline behavior**.

## 3. Event flow direction in ChannelPipeline

Understanding the flow direction is essential for writing meaningful tests:

- **Inbound events** normally flow from the head of the pipeline to the tail: `channelRegistered`, `channelActive`, `channelRead`, `channelReadComplete`, `userEventTriggered`, `exceptionCaught`.
- **Outbound operations** flow in the opposite direction, from the tail of the pipeline to the head: `bind`, `connect`, `write`, `flush`, `close`, `disconnect`.
- `ctx.fireChannelRead(msg)` forwards an inbound event to the next handler.
- `ctx.write(msg)` starts an outbound traversal from the current context toward the head.
- `ctx.channel().write(msg)` starts an outbound traversal from the tail of the pipeline.

Example pipeline:

~~~text
HEAD -> FrameDecoder -> Encoder -> Validator -> BusinessHandler -> TAIL
          inbound ----------------------------------------------->
          <----------------------------------------------- outbound
~~~

A common mistake is testing the right handler placed at the wrong position in the pipeline. For example, if the encoder is not on the outbound traversal path starting from the context that calls `write`, the test will not see encoded bytes. When a test receives no output, check both the handler order and where the outbound write originates.

### Testing handler order with an event log

You can create simple test handlers that record their names when receiving an event:

~~~java
final class RecordingInboundHandler extends ChannelInboundHandlerAdapter {
    private final String name;
    private final List<String> events;

    RecordingInboundHandler(String name, List<String> events) {
        this.name = name;
        this.events = events;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        events.add(name);
        ctx.fireChannelRead(msg);
    }
}
~~~

Then:

~~~java
List<String> events = new ArrayList<>();
EmbeddedChannel channel = new EmbeddedChannel(
    new RecordingInboundHandler("first", events),
    new RecordingInboundHandler("second", events)
);

ByteBuf input = Unpooled.buffer().writeByte(7);
channel.writeInbound(input);

assertEquals(List.of("first", "second"), events);
ByteBuf forwarded = channel.readInbound();
assertNotNull(forwarded);
forwarded.release();
channel.finishAndReleaseAll();
~~~

This example illustrates inbound traversal. In real tests, use `try/finally` so the Channel is always cleaned up, even if an assertion fails. The `ByteBuf` message passed to `writeInbound` is handed over to the pipeline; the test must not arbitrarily release `input` again after transferring ownership.

## 4. First test: a handler receives a message and produces a response

Suppose a protocol receives the string `PING` and returns `PONG`. You can test the handler without opening a socket:

~~~java
final class PingHandler extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String message) {
        if ("PING".equals(message)) {
            ctx.writeAndFlush("PONG");
        } else {
            ctx.fireChannelRead(message);
        }
    }
}
~~~

Test:

~~~java
@Test
void pingProducesPong() {
    EmbeddedChannel channel = new EmbeddedChannel(new PingHandler());
    try {
        channel.writeInbound("PING");

        String response = channel.readOutbound();
        assertEquals("PONG", response);
        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

The test proves that the handler receives the expected message and emits a response of the expected type. It does not prove that the bytes on the wire have the right framing or encoding; to verify the wire format, you must add the encoder/decoder to the pipeline.

Because the handler uses `SimpleChannelInboundHandler<String>`, strings are not reference-counted. If the handler receives a `ByteBuf`, you must explicitly verify who owns and releases the buffer.

## 5. Testing decoders and TCP fragmentation

TCP is a byte stream and does not preserve message boundaries. A decoder must handle both a single frame split across multiple reads and multiple frames arriving in a single read.

Suppose a frame has the following structure:

~~~text
+--------------------+-------------------------+
| length: 4 bytes    | payload: N bytes        |
+--------------------+-------------------------+
length = payload byte count
big-endian
~~~

Using `LengthFieldBasedFrameDecoder`:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(
        1024, // maximum total frame size
        0,    // length field starts at offset 0
        4,    // length field is 4 bytes long
        0,    // lengthAdjustment
        4     // strip the length field from the emitted frame
    )
);
~~~

Testing a split frame:

~~~java
@Test
void decoderWaitsUntilWholeFrameArrives() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4)
    );
    try {
        // Only the first 2 bytes of the length field arrive.
        channel.writeInbound(Unpooled.wrappedBuffer(
            new byte[] { 0, 0 }
        ));
        assertNull(channel.readInbound());

        // Send the rest: length=3 and payload [1,2,3].
        channel.writeInbound(Unpooled.wrappedBuffer(
            new byte[] { 0, 3, 1, 2, 3 }
        ));

        ByteBuf frame = channel.readInbound();
        assertNotNull(frame);
        try {
            assertEquals(3, frame.readableBytes());
            assertEquals(1, frame.readUnsignedByte());
            assertEquals(2, frame.readUnsignedByte());
            assertEquals(3, frame.readUnsignedByte());
        } finally {
            frame.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

`writeInbound` hands over each buffer to the decoder. When a frame is incomplete, the decoder retains the necessary bytes in its cumulation buffer; the test must not release the input buffers again after handing them over. When `readInbound()` returns a `ByteBuf`, the test receives ownership of that message and must release it exactly once.

### Testing multiple frames in a single read

~~~java
@Test
void decoderSplitsCoalescedFrames() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4)
    );
    try {
        ByteBuf input = Unpooled.buffer();
        input.writeInt(2).writeByte(10).writeByte(11);
        input.writeInt(1).writeByte(12);

        channel.writeInbound(input);

        ByteBuf first = channel.readInbound();
        ByteBuf second = channel.readInbound();
        assertNotNull(first);
        assertNotNull(second);
        try {
            assertEquals(2, first.readableBytes());
            assertEquals(10, first.readUnsignedByte());
            assertEquals(11, first.readUnsignedByte());
            assertEquals(1, second.readableBytes());
            assertEquals(12, second.readUnsignedByte());
        } finally {
            first.release();
            second.release();
        }
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

This is an important codec test: two adjacent frames must not be merged into one message, nor may the second frame be dropped.

## 6. Testing encoders and the outbound pipeline

Encoders are usually tested by sending an outbound object and verifying the encoded bytes. For example:

~~~java
final class IntegerEncoder extends MessageToByteEncoder<Integer> {
    @Override
    protected void encode(
            ChannelHandlerContext ctx, Integer value, ByteBuf out) {
        out.writeInt(value);
    }
}
~~~

Test:

~~~java
@Test
void encoderWritesBigEndianInteger() {
    EmbeddedChannel channel = new EmbeddedChannel(new IntegerEncoder());
    try {
        channel.writeOutbound(0x01020304);

        ByteBuf encoded = channel.readOutbound();
        assertNotNull(encoded);
        try {
            assertEquals(4, encoded.readableBytes());
            assertEquals(1, encoded.readUnsignedByte());
            assertEquals(2, encoded.readUnsignedByte());
            assertEquals(3, encoded.readUnsignedByte());
            assertEquals(4, encoded.readUnsignedByte());
        } finally {
            encoded.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

When an encoder produces a `ByteBuf`, the test retrieves the message from `readOutbound()` and releases it if it is a reference-counted object. For immutable outbound objects such as `String` or `Integer`, no release is needed.

When the pipeline has multiple outbound handlers, verify the encoding order and which handler sees which object type at each stage. Do not merely check that `writeOutbound` returns `true`; that value indicates a message was processed/enqueued into the outbound queue, not that a real peer received the bytes.

## 7. Testing frame limits and malformed data

A safe decoder must be tested at its boundaries:

| Case | Expected outcome |
|---|---|
| Minimum valid frame | Decodes exactly one message |
| Frame at the exact limit | Accepted if valid per schema |
| Frame larger than maxFrameLength | Rejected per policy without unbounded allocation |
| Negative or protocol-invalid length field | Rejected or closes Channel |
| Incomplete header | No message emitted yet |
| Truncated payload | Waits for remaining bytes within allowed deadline |
| Unsupported version/type | Emits protocol error or closes |
| Invalid UTF-8 / schema field violation | Explicitly rejected |
| Multiple consecutive frames | Split in the correct order |
| Malformed frame after a valid frame | Does not corrupt processing of the preceding frame |

Example testing an oversized frame with `LengthFieldBasedFrameDecoder`:

~~~java
@Test
void oversizedFrameIsRejected() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LengthFieldBasedFrameDecoder(8, 0, 4, 0, 4)
    );
    try {
        ByteBuf input = Unpooled.buffer();
        input.writeInt(100); // declared payload is 100 bytes, exceeding max frame
        input.writeZero(8);
        assertThrows(
            TooLongFrameException.class,
            () -> channel.writeInbound(input)
        );
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Whether an exception is thrown directly to the test or forwarded to `exceptionCaught` depends on the error-handling handlers and how `EmbeddedChannel` checks unhandled exceptions. If the pipeline has an exception handler that proactively closes the Channel, the test should verify the closed state and recorded error type rather than expecting the exception to always escape to the caller.

Some protocol errors should close the Channel because the stream may no longer be synchronized. Some business errors can return an error response and continue. Tests should reflect the protocol contract rather than forcing a single behavior on every exception.

## 8. Testing exceptions and handler failures

`exceptionCaught` is part of the pipeline and needs its own tests. You can use a handler that records the error type:

~~~java
final class RecordingExceptionHandler extends ChannelInboundHandlerAdapter {
    Throwable captured;

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        captured = cause;
        ctx.close();
    }
}
~~~

A test can place a handler that intentionally throws an exception in front of it:

~~~java
final class FailingHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        throw new IllegalArgumentException("invalid message");
    }
}
~~~

~~~java
@Test
void exceptionIsForwardedAndChannelClosed() {
    RecordingExceptionHandler recorder = new RecordingExceptionHandler();
    EmbeddedChannel channel = new EmbeddedChannel(
        new FailingHandler(),
        recorder
    );
    try {
        channel.writeInbound("bad");
        assertInstanceOf(IllegalArgumentException.class, recorder.captured);
        assertFalse(channel.isActive());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

In real tests, consider the ownership of `msg` when a handler throws an exception. If a handler receives a `ByteBuf` and does not forward or release it properly, make sure the error path also frees the message. You can write tests per handler type (`SimpleChannelInboundHandler`, `ChannelInboundHandlerAdapter`, decoder) because auto-release rules differ.

Avoid comparing exception message strings that contain paths, SQL, or sensitive data; usually checking the exception type, protocol error code, and Channel open/closed behavior is sufficient.

## 9. Testing lifecycle: registered, active, inactive, and close

A Channel has a lifecycle and handlers can receive corresponding callbacks:

- `handlerAdded`: handler is added to the pipeline.
- `channelRegistered`: Channel is registered with an EventLoop.
- `channelActive`: Channel is ready for transport activity.
- `channelInactive`: Channel is no longer active.
- `handlerRemoved`: handler is removed from the pipeline.

`EmbeddedChannel` manages registration/activation based on its constructor and embedded state. When writing tests, do not assume that calling the constructor only adds handlers without triggering lifecycle events; verify the actual callbacks of the Netty version in use.

Example:

~~~java
final class LifecycleRecorder extends ChannelInboundHandlerAdapter {
    final List<String> events = new ArrayList<>();

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        events.add("handlerAdded");
    }

    @Override
    public void channelRegistered(ChannelHandlerContext ctx) {
        events.add("registered");
        ctx.fireChannelRegistered();
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        events.add("active");
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        events.add("inactive");
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        events.add("handlerRemoved");
    }
}
~~~

~~~java
@Test
void closeTriggersInactiveLifecycle() {
    LifecycleRecorder recorder = new LifecycleRecorder();
    EmbeddedChannel channel = new EmbeddedChannel(recorder);
    try {
        assertTrue(channel.isActive());
        channel.close();
        channel.runPendingTasks();

        assertTrue(recorder.events.contains("handlerAdded"));
        assertTrue(recorder.events.contains("active"));
        assertTrue(recorder.events.contains("inactive"));
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Tests should not depend on callback ordering beyond the defined contract or internal details that vary across versions. If order matters for application logic, explicitly assert that order and document why.

For handlers with timers or listeners, test closing the Channel and verifying that `ScheduledFuture` is canceled, late callbacks do not write to the old Channel, and state is not retained.

## 10. Testing user events and IdleStateHandler

`IdleStateHandler` emits `IdleStateEvent` through `userEventTriggered`. You can test how a handler reacts to the event by firing one directly:

~~~java
final class IdleRecorder extends ChannelInboundHandlerAdapter {
    IdleState observed;

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
        if (evt instanceof IdleStateEvent) {
            observed = ((IdleStateEvent) evt).state();
        }
        ctx.fireUserEventTriggered(evt);
    }
}
~~~

~~~java
@Test
void handlesWriterIdleEvent() {
    IdleRecorder recorder = new IdleRecorder();
    EmbeddedChannel channel = new EmbeddedChannel(recorder);
    try {
        channel.pipeline().fireUserEventTriggered(
            IdleStateEvent.WRITER_IDLE_STATE_EVENT
        );
        assertEquals(IdleState.WRITER_IDLE, recorder.observed);
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

The test above verifies that **the handler receives and reacts to the event**. It does not prove that a real timer ran for the right duration. For scheduled tasks, `EmbeddedChannel` provides APIs such as `runPendingTasks()` and `runScheduledPendingTasks()` to execute tasks that are due according to the embedded event loop. They do not always provide an arbitrary virtual clock that you can fast-forward at will.

If you need to test exact deadlines without waiting in real time, separate policy logic from Netty and inject a clock/scheduler abstraction that can be controlled in tests. Unit tests on the scheduler determine when a task becomes due; complementary integration tests verify how Netty wires timers to the EventLoop. Avoid `Thread.sleep(30_000)` in unit tests as it makes the suite slow and flaky.

## 11. Testing `ByteBuf` ownership and reference counting

A good pipeline test must observe buffer lifecycles, not only byte values.

### Inbound ownership

When calling `writeInbound(buf)`, the test transfers the message to the pipeline. If a handler extends `SimpleChannelInboundHandler<ByteBuf>`, by default it auto-releases the message when the callback finishes. If the pipeline forwards the buffer, the next handler receives ownership according to Netty's contract.

When `readInbound()` returns a `ByteBuf`, the test takes the message from the queue and must release it after assertions complete:

~~~java
ByteBuf received = channel.readInbound();
assertNotNull(received);
try {
    assertEquals(42, received.readInt());
} finally {
    received.release();
}
~~~

### Outbound ownership

After `writeOutbound(buf)` or `ctx.writeAndFlush(buf)`, the buffer is transferred to the pipeline/outbound queue. When the test retrieves it via `readOutbound()`, the test is responsible for releasing it if the message is reference-counted:

~~~java
ByteBuf sent = channel.readOutbound();
assertNotNull(sent);
try {
    assertEquals(expectedBytes, sent.readableBytes());
} finally {
    sent.release();
}
~~~

### Useful assertions

- `refCnt()` has the expected value at ownership handoff points.
- No access to the buffer after its reference count reaches 0.
- No double release.
- Buffers are freed across success, exception, timeout, and executor rejection paths.
- `finishAndReleaseAll()` cleans up remaining messages in the `EmbeddedChannel` inbound/outbound queues.

Do not write tests just to assert `refCnt() == 0` after every callback if the code intentionally transfers ownership to the next handler. Identify who owns the buffer at each step, and assert at the exact handoff point.

For leak detection, you can run the test suite with an appropriate detection configuration; however, the leak detector does not replace ownership assertions. It has overhead and may use sampling, so combine it with deterministic tests.

## 12. Testing backpressure and write buffering

A handler may generate responses faster than a client reads data. As the outbound buffer grows, `Channel.isWritable()` can become false based on `WriteBufferWaterMark`.

You can configure small watermarks in a test to easily trigger the unwritable state:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new ChannelOutboundHandlerAdapter()
);
channel.config().setWriteBufferWaterMark(
    new WriteBufferWaterMark(8, 16)
);
~~~

However, merely setting the watermark does not automatically ensure the test has crossed the threshold. You must write enough **unflushed** bytes via `write()` so pending outbound bytes increase, then check `isWritable()` and the `channelWritabilityChanged` callback. Accounting details depend on the transport/embedded outbound buffer and Netty version; verify behavior against the API in use.

When testing backpressure, check:
- The handler pauses or throttles response generation when the Channel is not writable.
- When writability returns, the handler resumes processing per policy.
- Application queues are bounded and reject/time out under overload.
- No messages are lost or duplicated during state transitions.
- Closing the Channel releases pending messages.

`EmbeddedChannel` is useful for testing writability-reaction logic, but real throughput/backpressure also depends on socket send buffers, the kernel, network congestion, and peer read speed; integration/load tests are needed for those aspects.

## 13. Matrix-based codec testing

Do not write only a single "happy path" test. For each codec, build a test matrix:

| Category | Cases to test |
|---|---|
| Size | minimum, normal, at limit, over limit |
| Framing | fragmented header, fragmented payload, multiple frames in one chunk |
| Encoding | valid UTF-8, malformed UTF-8, byte order, signed/unsigned |
| Schema | old/new versions, unknown type, missing field, extra field |
| State | before/after authentication, Channel draining, requests after close |
| Error | exceptions from decoder, handler, and encoder |
| Ownership | release, retain, handler transfer, queue reject, close |
| Output | byte order, length prefix, delimiter, flush, no trailing extra bytes |

An effective technique is controlled round-trip testing:

1. Encode a valid object into bytes.
2. Feed the bytes through the corresponding decoder in another `EmbeddedChannel`.
3. Compare the decoded message with the expected value.
4. Separately test invalid bytes to ensure the decoder rejects them.

Do not rely on round-trip testing alone as full proof: an encoder and decoder sharing a symmetric bug can still pass a round-trip test even though the wire format is incompatible with real clients. Keep **golden byte vectors** or test against an independently specified example.

## 14. Structuring tests to avoid flakiness and resource leaks

A common JUnit test structure:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(handlerA, handlerB);
try {
    // Arrange: create input and initial state.
    // Act: writeInbound/writeOutbound, run required tasks.
    // Assert: check output, state, exceptions, and ownership.
} finally {
    channel.finishAndReleaseAll();
}
~~~

Guidelines:

- Create a separate Channel and handler state per test; never share a mutable handler across multiple Channels unless the handler is designed to be `@Sharable` and thread-safe.
- Always clean up the Channel in `finally` or `@AfterEach`, even when assertions throw.
- Release any `ByteBuf` that the test retrieves from inbound/outbound queues.
- Do not call `readInbound()`/`readOutbound()` excessively without null checks; reading from the queue consumes the message.
- Run `runPendingTasks()` after an operation if the code enqueued tasks that must execute on the embedded event loop.
- Do not rely on wall-clock timing or random thread scheduling; use latches or controllable executors when testing synchronization.
- Do not use real ports in `EmbeddedChannel` unit tests; if you need to test bind/connect, move to integration tests.
- Use test names that describe behavior and failure conditions, not just class names.

A test failing with `IllegalReferenceCountException` usually signals unclear ownership. Do not "fix" it by calling `retain()` everywhere; pinpoint the exact ownership handoff and corresponding release site.

## 15. `EmbeddedChannel` does not replace integration tests

`EmbeddedChannel` tests pipeline logic in memory. It does not fully simulate:

- TCP retransmissions, packet loss, congestion windows, half-open connections, and kernel socket buffers.
- UDP datagram loss/reordering, MTU, IP-layer fragmentation, and network interface behavior.
- Real TLS handshakes, certificate validation, cipher negotiation, ALPN, and interaction with real peers.
- NAT, firewalls, load balancers, proxy idle timeouts, and DNS.
- OS-specific socket options such as `SO_KEEPALIVE`, send/receive buffers, and close behavior.
- Real scheduling/CPU contention across multiple EventLoops and thread pools under load.
- Production-scale throughput/latency performance.

A balanced testing strategy:

| Test layer | Tooling | Objective |
|---|---|---|
| Unit pipeline | `EmbeddedChannel` | Handlers, codecs, state, exceptions, ownership |
| Local integration | Real Netty server/client on loopback | Bind/connect, TLS, socket options, close |
| Protocol compatibility | Independent client/server or golden vectors | Wire format and version compatibility |
| Fault injection | Proxy/network emulator | Delay, drop, reset, half-open, timeout |
| Load/stress | Load generator and metrics | Throughput, p99, memory, EventLoop lag, backpressure |

Do not skip integration tests just because all `EmbeddedChannel` tests pass. Conversely, do not open real sockets just to test an `if` branch in a handler; choosing the right test layer keeps the suite fast and easy to diagnose.

## 16. End-to-end example testing a simple pipeline

Suppose a pipeline consists of a frame decoder, a PING handler, and an outbound encoder. We want to verify that a valid frame produces the expected PONG on the wire.

~~~java
@Test
void pingFrameProducesExpectedWireResponse() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4),
        new LengthFieldPrepender(4),
        new PingResponseEncoder(),
        new PingFrameHandler()
    );
    try {
        ByteBuf request = Unpooled.buffer();
        request.writeInt(2); // body length
        request.writeByte(1); // protocol version
        request.writeByte(1); // PING

        channel.writeInbound(request);

        ByteBuf response = channel.readOutbound();
        assertNotNull(response);
        try {
            assertEquals(6, response.readableBytes());
            assertEquals(2, response.readInt());
            assertEquals(1, response.readUnsignedByte());
            assertEquals(3, response.readUnsignedByte()); // PONG
            assertFalse(response.isReadable());
        } finally {
            response.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

This is an illustrative skeleton; `PingFrameHandler` and `PingResponseEncoder` are application handlers to be defined according to the protocol. Outbound handlers must be placed in the right order: `LengthFieldPrepender` adds a length prefix to the message created by the encoder. If the handler already produces a framed message with a prefix, do not add the prepender again.

This composite test is useful, but it does not replace dedicated tests for:
- Frame decoder under fragmented/coalesced inputs.
- Handler receiving wrong types and trailing payload bytes.
- Encoder with empty/large payloads.
- `ByteBuf` reference counting along each error path.
- Lifecycle when the Channel closes mid-processing.

## 17. Practical workflow for writing a pipeline test

For a new Netty feature, you can follow this workflow:

1. **Define the contract:** are inputs objects or bytes? Which messages are allowed? What are the expected outputs and error behaviors?
2. **Identify pipeline boundaries:** which decoder produces messages, which handler consumes/forwards them, and which encoder creates wire bytes?
3. **Write the happy path first:** use `EmbeddedChannel` to verify valid input and exact output.
4. **Add edge cases:** fragmented/coalesced frames, invalid lengths, unknown types/versions, empty payloads, oversized inputs.
5. **Test lifecycle and exceptions:** Channel active/inactive, close, user events, `exceptionCaught`, timer cleanup.
6. **Verify ownership:** `ByteBuf` is released/transferred properly across success, error, cancellation, and queue rejection paths.
7. **Test flow control:** Channel writability, in-flight limits, bounded queues, and slow consumers.
8. **Add integration tests:** run only behaviors requiring real sockets/TLS/OS/network at this layer.
9. **Observe diagnostics:** tests should clearly pinpoint whether a failure occurred in framing, handling, encoding, ownership, or lifecycle; avoid monolithic tests that obscure root causes.

### Self-check questions

1. Why does a single `channelRead()` not correspond to a single TCP frame? **TCP is a byte stream**, so the decoder must accumulate bytes and split frames according to the protocol.
2. `writeInbound()` handed a `ByteBuf` to the pipeline; should the test release the input again right after that call? **No**, ownership has transferred to the pipeline.
3. `readOutbound()` returns a `ByteBuf`; who releases it? **The test**, after assertions finish.
4. Is `runScheduledPendingTasks()` an API to arbitrarily fast-forward a virtual clock? **No**; it runs scheduled tasks that have become due on the embedded event loop. Use a controllable scheduler/clock when testing deterministic deadlines.
5. Does `EmbeddedChannel` prove `SO_KEEPALIVE` works on Linux/Windows? **No**; you need socket integration tests on the target environment.
6. Does a passing encoder/decoder round-trip prove wire compatibility with other clients? **No**; you need golden vectors or an independent implementation.

## 18. Principles to keep

`EmbeddedChannel` is a fast tool for verifying **`ChannelPipeline` behavior**: inbound/outbound traversal, framing, codecs, lifecycle, exceptions, user events, scheduled tasks, and `ByteBuf` ownership. Write tests against the protocol contract, always clean up Channels and buffers, and test both error paths and boundary frame cases.

Use integration tests for sockets, TLS, OS options, proxy/network behavior, and real load. Combining both layers catches bugs early while still validating behavior when the application runs on a real network. In every test, make clear **which handler a message passes through, who owns the buffer, and what state the Channel is in**; that is the foundation for stable and valuable Netty testing.
