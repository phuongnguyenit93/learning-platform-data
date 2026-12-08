# Channel Not Receiving Data Due to autoRead, Pipeline, or Decoder

In Netty, an open connection does not guarantee the application is receiving data. Data passes through several stages: the transport brings bytes into the Channel, the Channel's read mechanism pulls bytes from the socket, inbound handlers forward events along the Pipeline, decoders assemble and parse data frames, and finally the business handler processes the message. A fault at any stage can make it look as though the Channel is "not receiving data."

When investigating, determine **whether bytes have entered the Channel**, **whether the decoder has produced a message**, and **whether the business handler accepts the right message type**. These three questions narrow down the cause much faster than simply adding logs at the final handler.

This lesson belongs to the **Troubleshooting** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module. The module teaches building asynchronous network clients/servers with Netty, working with EventLoop, Channel, Pipeline, codecs, and TCP/UDP; it also builds proficiency in managing ByteBuf, reference counting, backpressure, TLS, and EmbeddedChannel testing without blocking the EventLoop.

## 1. Distinguishing Three Frequently Confused States

A Channel can be active yet have received zero bytes. The `channelActive` event only indicates the connection has been established and the Channel is active; it does not prove the peer has sent data. Likewise, the final handler not being invoked does not prove the socket has no data: a decoder may be waiting for the remainder of a frame.

Distinguish three states:

1. **No bytes entering the Pipeline:** check the connection, peer, read configuration, and whether you are inspecting the right Channel.
2. **ByteBuf present but no decoded message:** check framing, decoder, frame size, and handler order.
3. **Message present but business handler does not run:** check message type, handler position, event forwarding, and whether the handler is attached to the right child Channel.

With TCP, this point is especially important. TCP provides an ordered stream of bytes, with no guarantee that one write corresponds to one read. One message may arrive across multiple reads, or multiple messages may be contained in a single read. Message boundaries must be defined by the application protocol and the decoder.

## 2. Checking autoRead and Manual Read Requests

Netty enables `ChannelOption.AUTO_READ` by default. When `autoRead` is enabled, the Channel automatically requests subsequent reads and inbound data is fed into the Pipeline whenever the transport has data.

If the application sets `AUTO_READ=false`, Netty stops requesting reads automatically. The application must explicitly call `read()` when it wants to receive more data. This mechanism is commonly used to apply backpressure: pausing reads when a processing queue is full, then requesting reads again once capacity becomes available.

Example server configuration disabling auto-read for client connections:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.AUTO_READ, false)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast("application", new InboundHandler());
        }
    });
~~~

With this configuration, if the handler fails to call `ctx.read()` or the application never re-enables `autoRead`, the Channel may stop pulling data from the socket. Check the configuration on the **client connection Channel**, not just the server's listening Channel. `childOption` applies to Channels created when the server accepts connections; `option` applies to the listening server Channel.

You can log the actual state directly on the failing Channel:

~~~java
ChannelConfig config = channel.config();

logger.info(
    "channelId={} active={} registered={} autoRead={} pipeline={}",
    channel.id(),
    channel.isActive(),
    channel.isRegistered(),
    config.isAutoRead(),
    channel.pipeline().names()
);
~~~

If `autoRead=false`, locate where it is configured and where read requests are issued. Do not look only at Bootstrap configuration: application code may call `channel.config().setAutoRead(false)` after the connection is already active.

### Controlled Manual Reading

When using manual reads, the application must request the first read and decide when to request the next one. The example below illustrates the basic structure; `hasCapacity()` is an application-defined condition based on queue capacity or current processing availability.

~~~java
final class ManualReadHandler extends SimpleChannelInboundHandler<String> {

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        // Begin requesting data once the Channel is active.
        ctx.read();
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String message) {
        // Process quickly or hand off the message to a bounded queue.
        enqueue(message);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        // Continue reading only when the application still has capacity for more data.
        if (hasCapacity()) {
            ctx.read();
        }
        ctx.fireChannelReadComplete();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        logger.error("Inbound pipeline failed", cause);
        ctx.close();
    }
}
~~~

In practice, set bounds on the queue and clearly define when capacity is freed. If processing messages asynchronously, do not call `read()` unconditionally just because the receive callback finished; resume reading only when downstream tasks actually have room. If offloading heavy work to another executor, manage queue bounds and data ownership before returning control to the EventLoop.

When switching from manual read back to automatic reading, you can re-enable it with `channel.config().setAutoRead(true)`. Avoid mixing multiple read mechanisms without clear rules, because having both `autoRead` enabled and `read()` called in multiple places makes flow throttling unpredictable. An in-flight pending read may still complete after the application changes the setting; `autoRead=false` controls automatic scheduling of subsequent reads, not discarding data that has already arrived.

## 3. Verifying the Pipeline and Inbound Handler Order

Inbound events traverse the Pipeline in the order handlers were added, from the head of the Pipeline toward the tail. Therefore, decoders must precede the business handler expecting the decoded data type.

For example, a text protocol ending each line with a newline character can use `LineBasedFrameDecoder` and `StringDecoder`:

~~~java
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline()
        .addLast("lineFrame", new LineBasedFrameDecoder(8192))
        .addLast("utf8", new StringDecoder(CharsetUtil.UTF_8))
        .addLast("application", new SimpleChannelInboundHandler<String>() {
            @Override
            protected void channelRead0(
                    ChannelHandlerContext ctx, String line) {
                handleCommand(line);
            }
        });
}
~~~

The inbound flow in this example is:

1. `LineBasedFrameDecoder` accumulates bytes and waits for a line delimiter to emit a frame.
2. `StringDecoder` converts the frame's ByteBuf into a UTF-8 String.
3. `SimpleChannelInboundHandler<String>` receives the String and invokes `channelRead0`.

If the peer sends only `PING` without a line terminator, `LineBasedFrameDecoder` will keep holding the data waiting for the rest. The String handler will not be invoked even though bytes have entered the Channel. When testing, send the exact protocol format, such as `PING\n`, and confirm both sides agree on the charset.

On a server, also verify that handlers are registered at the right level. `ServerBootstrap.handler(...)` configures the listening Channel's Pipeline; `ServerBootstrap.childHandler(...)` configures the Pipeline of each accepted client Channel. Placing a decoder or business handler on the listening Channel while expecting data from client sockets is a common configuration mistake.

### Handlers Can Block Event Forwarding

An intermediate inbound handler extending `ChannelInboundHandlerAdapter` must call `ctx.fireChannelRead(msg)` to pass the message to the next handler. If the handler only logs and returns, the event stops there.

Conversely, `SimpleChannelInboundHandler<T>` normally consumes the message when its type matches `T`; `channelRead0` is the handling point for that message. If the type does not match, the message is forwarded. Thus, a handler declared as `SimpleChannelInboundHandler<MyMessage>` will not call `channelRead0` while the Pipeline is still passing a raw `ByteBuf` that has not yet been decoded into `MyMessage`.

A probe placed to observe raw data should forward the message intact:

~~~java
ch.pipeline().addFirst("rawProbe", new ChannelInboundHandlerAdapter() {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf buf = (ByteBuf) msg;
            logger.debug("raw inbound bytes={}", buf.readableBytes());
        }
        ctx.fireChannelRead(msg);
    }
});
~~~

Place the probe before the decoder to check whether bytes have reached the head of the Pipeline. The probe must not release the ByteBuf, alter its reader index, or retain a reference beyond the handler's return without an explicit retain/release strategy. If you must read contents for diagnostics, prefer operations that do not mutate the reader index; also avoid logging sensitive payloads.

## 4. Checking the Decoder and Frame Boundaries

The decoder is often the culprit when a probe sees ByteBufs yet the business handler receives no messages. The decoder must understand the exact format sent by the peer: delimiter, header length, payload length, byte order, charset, and size limits.

With decoders based on `ByteToMessageDecoder`, Netty can accumulate bytes across multiple reads. If a full frame is not yet available, the decoder must wait for more data. In that situation, no message is emitted to downstream handlers. This is normal behavior for an incomplete frame, not necessarily a socket read failure.

Common framing bugs include:

- **Missing delimiter:** a line-based decoder waits for `\n` or `\r\n`, while the peer never sends the terminator.
- **Wrong length calculation:** the length field represents payload length, while the decoder interprets it as total frame length, or vice versa.
- **Wrong offset or header length:** `lengthFieldOffset`, `lengthFieldLength`, `lengthAdjustment`, or `initialBytesToStrip` settings do not match the protocol.
- **Frame limit too small:** valid frames are rejected when exceeding `maxFrameLength`.
- **Wrong charset or byte order:** data may be read yet decoded into corrupted content or raise an exception.
- **Decoder produces no output:** `decode(...)` logic fails to add a message to the output list even when sufficient data is present.

When writing a custom decoder, consume bytes only after confirming a full frame is available. If data is incomplete, keep the reader index unchanged so subsequent reads can resume decoding. Avoid no-progress decode loops: each iteration must either consume bytes or emit output, otherwise the decoder may loop uselessly or trigger an error detected by Netty.

For example, if a protocol uses a 4-byte length header at the start of the frame and the length value represents only the payload byte count, the configuration typically looks like:

~~~java
new LengthFieldBasedFrameDecoder(
    1 << 20, // maxFrameLength
    0,       // lengthFieldOffset
    4,       // lengthFieldLength
    0,       // lengthAdjustment
    4        // initialBytesToStrip
);
~~~

This configuration assumes the length field equals the payload byte count according to the protocol specification. If the length field represents the total frame length including the header, adjust `lengthAdjustment` accordingly. Do not copy a decoder configuration from another protocol without verifying the length formula.

If the Pipeline uses TLS, `SslHandler` must precede protocol decoders inbound so data is TLS-decrypted before the application decoder parses frames. If a probe is placed before `SslHandler`, the observed bytes may be ciphertext; do not use them to conclude that application frames are malformed.

A `ByteToMessageDecoder` holds per-instance accumulation state and must not be marked `@Sharable` or shared across multiple Channels. Each Channel requires its own decoder instance, unless a specific handler class is documented by Netty as safe to share.

## 5. Monitoring Exceptions and the EventLoop

A decoder may throw `DecoderException` or another exception upon receiving malformed frames. Inspect logs in `exceptionCaught` and preserve the root cause. A handler that catches and swallows an exception can leave the connection out of sync with the protocol; the policy to continue, send an error, or close the Channel should depend on the protocol's recoverability.

Inbound callbacks run on the EventLoop attached to the Channel. If a handler executes slow synchronous queries, waits on locks, reads files, or performs long CPU computations, the EventLoop may fall behind on processing subsequent reads. Data can then sit in the socket or be delayed before the handler runs, mimicking data loss.

Keep callbacks on the EventLoop brief. Offload blocking or CPU-intensive work to an appropriate executor, bound queues, and preserve ordering if the protocol requires it. When passing a ByteBuf to another thread, clarify who owns the reference and who is responsible for releasing it; do not retain a ByteBuf past the callback without properly calling `retain`. With `SimpleChannelInboundHandler`, accepted messages are automatically released after `channelRead0`, so passing a ByteBuf to an asynchronous task requires particular care with ownership.

## 6. Diagnostic Procedure by Observation Point

Perform the following steps on the exact failing Channel:

1. **Verify the Channel:** log `channel.id()`, `isActive()`, `isRegistered()`, and handler names in `channel.pipeline().names()`. For a server, confirm you are inspecting the client Channel created by `childHandler`.
2. **Check read mode:** log `channel.config().isAutoRead()`. If `false`, find where subsequent `read()` calls happen and verify the initial read was issued after Channel activation.
3. **Place a probe before the decoder:** if no ByteBuf appears, investigate the peer, connection, selected Channel, and read mechanism. If ByteBufs appear, move on to inspecting framing.
4. **Inspect the decoder:** compare received bytes against the protocol spec; check delimiters, length fields, frame limits, and charset. Determine whether the decoder is waiting for more bytes or has thrown an exception.
5. **Inspect handlers after the decoder:** confirm the decoder emits the exact type expected by the handler, verify Pipeline order, and ensure no intermediate handler swallows events.
6. **Check EventLoop load:** examine callback durations, queues, and blocking calls. If callbacks are blocked, resolve the bottleneck before concluding the transport lost data.

The following table helps select what to inspect based on observed symptoms:

| Symptom | Likely cause | How to verify |
|---|---|---|
| Channel active but no ByteBuf seen | Peer has not sent data, inspecting wrong Channel, or `autoRead=false` without `read()` | Check peer, Channel ID, `isAutoRead()`, and probe at Pipeline head |
| Probe sees ByteBuf but final handler stays silent | Incomplete frame, missing delimiter, or wrong decoder config | Log byte counts, check reader index, and compare against frame format |
| Decoder emits message but handler does not run | Wrong handler type, wrong order, or not attached to child Channel | Log message class after decoder and Pipeline handler list |
| `DecoderException` occurs | Malformed frame, invalid length, or custom decoder bug | Read stack trace and compare bytes with protocol spec |
| Data arrives slowly or intermittently | EventLoop blocked or backpressure holding back reads | Measure callback duration, queue depth, and `read()` timestamps |
| Fails only on server with multiple connections | Sharing stateful decoder or attaching handler on server Channel by mistake | Check handler lifecycle and `childHandler` setup |

Do not draw conclusions from a single log at the business handler. Place observation points in order: before the decoder, after the decoder, and at the final handler. Once you identify the first point where events stop appearing, the investigation scope narrows decisively.

## 7. Example Analysis of a Real Bug

Suppose a client connects successfully to a server. Logs show `channelActive` ran, yet `SimpleChannelInboundHandler<String>.channelRead0()` never appears. The server uses the Pipeline:

~~~java
ch.pipeline()
    .addLast("line", new LineBasedFrameDecoder(4096))
    .addLast("string", new StringDecoder(CharsetUtil.UTF_8))
    .addLast("command", new CommandHandler());
~~~

A probe placed before `line` records 4 bytes. The client sent the four ASCII bytes `PING`, without a newline byte. From this evidence, we can conclude:

- The connection is active.
- Bytes were read and entered the Pipeline.
- `LineBasedFrameDecoder` has not seen a delimiter and therefore has not emitted a frame.
- `StringDecoder` and `CommandHandler` have no message to process yet.

If the protocol specifies each command must end with a newline, fix the client to send `PING\n`. If the protocol does not use a delimiter, replace the decoder with a length-based decoder or one matching the actual framing. Do not modify the final handler to accept raw ByteBufs when the Pipeline contract specifies it receives Strings.

In another scenario, the probe records no ByteBufs, and `channel.config().isAutoRead()` returns `false`. Checking the configuration reveals the server set `childOption(ChannelOption.AUTO_READ, false)` for backpressure control, but the handler never issued the first `ctx.read()`. Once the initial read is added and subsequent reads are requested only when the queue has capacity, data begins flowing into the Pipeline at the controlled pace.

Both scenarios look identical at the final handler yet reside at different stages. A raw-byte probe and a read-configuration check tell them apart.

## 8. Reproducing with EmbeddedChannel Tests

You can test decoders independently of sockets using `EmbeddedChannel`. This helps verify framing and output message types before investigating real connections.

Example with a line-based protocol:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new LineBasedFrameDecoder(128),
    new StringDecoder(CharsetUtil.UTF_8)
);

channel.writeInbound(Unpooled.copiedBuffer("PING", CharsetUtil.UTF_8));

// No newline yet, so the decoder has not emitted a complete String.
Object first = channel.readInbound();
assert first == null;

channel.writeInbound(Unpooled.copiedBuffer("\n", CharsetUtil.UTF_8));

String decoded = channel.readInbound();
assert "PING".equals(decoded);

channel.finishAndReleaseAll();
~~~

This test simulates two writes: the first contains only payload, and the second supplies the delimiter. It verifies the decoder accumulates bytes and emits a message only once the frame is complete. When testing custom decoders, add cases where frames split across every header/payload boundary, multiple frames arrive in one write, frames exceed limits, and data is malformed.

`EmbeddedChannel` cannot verify whether a real peer sends bytes or whether a socket Channel is requesting reads. Use it to isolate codec bugs; use logs on real Channels to verify transport, `autoRead`, Pipeline, and EventLoop behavior.

## 9. What to Document After Fixing

A solid fix should pinpoint the first location where data stopped and provide supporting evidence. After finishing the investigation, record:

- Channel ID and active state at the time of failure.
- Value of `autoRead`, where it is configured, and where subsequent reads are requested.
- List of handlers in inbound order.
- Byte count observed before the decoder and message type after the decoder.
- Relevant framing specification, including delimiter or length-field formula.
- Exceptions, EventLoop processing times, and queue limits if backpressure is used.

After the fix, verify the handler receives the expected messages, no new decoder errors occur, reading continues within backpressure bounds, and ByteBufs are released properly along their lifecycle. For TCP, test both a single frame split across multiple reads and multiple frames arriving in one read. For UDP, check the inbound `DatagramPacket` type and matching decoder; do not apply TCP continuous byte-stream assumptions to individual datagrams.

Once every observation point matches the protocol, the Channel receives data, and the handler processes the right messages, the issue can be considered isolated and resolved at the appropriate layer.
