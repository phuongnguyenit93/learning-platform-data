# Netty as the Transport Layer Beneath a High-Level Library

A high-level networking library typically aims to provide applications with meaningful operations such as `connect`, `sendRequest`, `subscribe`, `publish`, or `close`. Users of the library should not have to manually create sockets, assemble bytes into frames, or manage individual data reads. Netty can take over the I/O underneath those APIs: opening connections, dispatching events, moving bytes through the pipeline, and managing network resources.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, the goal of this integration choice is to place Netty in the right spot in the architecture. Netty provides high-performance networking primitives; the high-level library remains responsible for the protocol, request/response model, retry policies, application-level authentication, and the API developers use. A clear boundary makes it possible to swap transports, test protocols, and upgrade Netty with minimal impact on library users.

## 1. Defining the Boundary Between Netty and the Library

Imagine an RPC library. The application calls `client.call(request)` and receives an asynchronous result. Underneath, the library encodes the request into a frame, sends the frame over TCP, receives response bytes, decodes them, and correlates the response with the pending request. Netty handles connection lifecycle and I/O; the RPC library handles message semantics.

| Component | Primary Responsibility | Example |
|---|---|---|
| Netty transport | Asynchronous I/O, `Channel`, `EventLoop`, pipeline, buffer management, and connection events | Bind a port, connect to a server, read and write bytes |
| Library adapter | Translate internal APIs into Netty operations and map Netty events to the internal model | `connect`, `writeFrame`, channel-closed notification |
| Protocol layer | Framing, encode/decode, protocol versioning, correlation IDs, and request/response matching | Read length prefix, look up pending request by ID |
| Application layer | Policies and behaviors observable by library users | Conditional retry, request timeout, subscriptions, callbacks |
| Application using the library | Configure and invoke the public API | Initialize client, send request, close client |

A `ChannelHandler` should not decide business logic such as whether to retry a transaction or which request counts as successful. Conversely, the protocol layer should not spawn its own thread for every socket read. Those decisions belong to different layers and should be connected through a deliberate API contract.

A well-defined boundary typically has the following characteristics:

- The public API describes business or message operations and does not expose `ChannelHandlerContext`, `ByteBuf`, or `EventLoop` unless users need them.
- The adapter is the only place that knows Netty details such as `Bootstrap`, `ChannelFuture`, `ChannelOption`, and handler ordering.
- Data crossing the boundary has a clear format and ownership rules. The receiver knows whether it is borrowing data, taking ownership, or must make a copy.
- The library clearly specifies which thread invokes callbacks, who owns the `EventLoopGroup`, and who is responsible for closing resources.

## 2. Choosing the Right Integration Style

Not every library needs the same level of abstraction. You can choose one of the following styles depending on goals and user scope.

| Integration Style | When Appropriate | Trade-offs |
|---|---|---|
| Use Netty directly throughout the library | Small or internal libraries, or libraries designed specifically around Netty | Simple implementation, fewer translation layers; protocol code easily becomes deeply coupled to Netty |
| Internal transport adapter | Most client/server libraries needing a stable public API | Clean separation between transport and protocol; requires careful contract design and ownership management |
| SPI for multiple transports | Libraries needing to support multiple environments or different transports | Can replace Netty with another transport; increases SPI, testing, and compatibility matrix complexity |
| Accept `EventLoopGroup` externally | Applications embedding multiple clients/servers that want to share I/O resources | Reduces thread count and lets applications manage resources centrally; lifecycle contract must be very clear |

For libraries distributed across many applications, an internal adapter is usually a balanced starting point. Only create a public SPI when there is a real need for multiple implementations. An interface with only a single implementation and no replacement requirement can increase class count without commensurate benefit.

### 2.1. Defining a Small Transport Contract

The following example illustrates an internal contract for a frame-exchanging library. This is a sketch API; actual types and methods must match the library's asynchronous model.

```java
public interface FrameTransport extends AutoCloseable {
    CompletionStage<Connection> connect(Endpoint endpoint);

    @Override
    void close();
}

public interface Connection {
    CompletionStage<Void> send(byte[] frame);

    void onFrame(Consumer<byte[]> receiver);

    CompletionStage<Void> closeAsync();
}
```

`FrameTransport` does not expose Netty classes. The protocol layer only needs to know that it can open a connection, send frames, and receive frames. The Netty implementation translates those operations into `Bootstrap.connect`, `Channel.writeAndFlush`, and inbound events in the pipeline.

This contract needs to be refined for real-world requirements: `Endpoint` must represent host, port, and security configuration; the connect result must report errors; callbacks must have thread rules; `send` must specify whether data is copied or ownership is transferred; `closeAsync` must have deterministic behavior when the connection is already closed. If the library needs streams or multiple subscriptions, choose an appropriate data-stream model instead of adding scattered callbacks.

### 2.2. Keeping Netty Details in the Adapter

The adapter is typically responsible for:

1. Creating `Bootstrap` or `ServerBootstrap` with the appropriate `EventLoopGroup` and channel class.
2. Configuring `ChannelOption`, timeouts, socket options, and the pipeline.
3. Converting library bytes/frames into outbound messages.
4. Translating inbound, exception, close, and writability events into transport contract events.
5. Tracking active channels and closing them according to the library's lifecycle.

The protocol layer should not call `channel.pipeline().addLast(...)` in multiple scattered places. When pipeline configuration is centralized in the adapter, the ordering of codecs, TLS handlers, and business handlers is much easier to verify.

## 3. Building a TCP Pipeline for the Library

TCP is a continuous byte stream. A single `read` does not correspond to a single message: a frame may arrive across multiple reads, or multiple frames may appear in the same read. Therefore, the library must define framing before passing data to the protocol layer.

For example, the protocol uses a 4-byte length field at the start of the frame. The pipeline has a decoder to split frames and an encoder to prepend the length field when sending:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.ChannelFuture;
import io.netty.channel.Channel;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.util.function.Consumer;

final class ApplicationFrameHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    private final Consumer<byte[]> receiver;

    ApplicationFrameHandler(Consumer<byte[]> receiver) {
        this.receiver = receiver;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
        byte[] copy = new byte[frame.readableBytes()];
        frame.readBytes(copy);
        receiver.accept(copy);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Simplified version: a real implementation forwards cause to the adapter before closing.
        ctx.close();
    }
}

final class TcpServerFactory {
    static ChannelFuture bind(
            int port,
            EventLoopGroup bossGroup,
            EventLoopGroup workerGroup,
            Consumer<byte[]> receiver) {

        ServerBootstrap bootstrap = new ServerBootstrap();
        bootstrap.group(bossGroup, workerGroup)
            .channel(NioServerSocketChannel.class)
            .childHandler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel channel) {
                    ChannelPipeline pipeline = channel.pipeline();
                    // Limit total maximum frame to about 1 MiB payload + 4-byte header.
                    pipeline.addLast(new LengthFieldBasedFrameDecoder(
                        1_048_580, 0, 4, 0, 4));
                    pipeline.addLast(new LengthFieldPrepender(4));
                    pipeline.addLast(new ApplicationFrameHandler(receiver));
                }
            });

        return bootstrap.bind(port);
    }
}
```

On the sending side, the adapter can create a buffer from the library's frame and write it through the channel:

```java
static ChannelFuture send(Channel channel, byte[] frame) {
    ByteBuf outbound = channel.alloc().buffer(frame.length);
    outbound.writeBytes(frame); // Copy bytes into a Netty-allocated buffer.
    return channel.writeAndFlush(outbound); // The pipeline takes ownership of the buffer.
}
```

The caller needs to monitor the `ChannelFuture` to know whether the write succeeded or failed. After calling `writeAndFlush`, do not continue reading or releasing `outbound` as if the adapter still owned it.

In the example, the decoder strips the length field before forwarding the frame to the handler. `LengthFieldPrepender` adds the length field on outbound writes. Pipeline ordering matters: inbound flows from the head of the pipeline toward the tail, while outbound flows in the opposite direction. Therefore, when calling `writeAndFlush` from the end of the pipeline, the message passes through the encoder before reaching the transport.

`SimpleChannelInboundHandler` automatically releases the inbound message after `channelRead0` finishes. The example copies the data into a `byte[]` so the callback can use the data after the handler returns. This approach is easy to understand and ownership-safe, at the cost of allocation and copying. For heavy loads, you can design an API using buffers or slices with managed lifecycles, but that contract must clearly state when the data becomes invalid and who calls `release()`.

The bind example returns a `ChannelFuture` so the caller decides how to observe the result. A listener can be attached to handle it asynchronously; if calling `sync()` in a demo program, call it on an application management thread, not on an EventLoop processing I/O.

## 4. Managing `ByteBuf` and Reference Counting Across the Boundary

`ByteBuf` can use heap or direct memory and is managed by Netty using reference counting. A handler receiving a buffer is responsible for understanding who holds references and when the buffer is released. Ownership bugs commonly manifest as memory leaks, `IllegalReferenceCountException`, or data accessed after being released.

Key rules:

- With `SimpleChannelInboundHandler`, the framework releases the message after the callback by default. Do not keep a reference to the `ByteBuf` after the callback without calling `retain()` or copying the data.
- With `ChannelInboundHandlerAdapter`, the handler must usually release messages it consumes. If forwarding the message to the next handler via `ctx.fireChannelRead(msg)`, ownership is transferred; do not release it again in the current handler.
- When you need to keep a buffer after the callback, call `retain()` before storing it or passing it to an asynchronous task, and ensure exactly one `release()` occurs for each retained reference.
- On outbound writes, `write`/`writeAndFlush` transfers message management to the pipeline. Do not continue using or releasing the buffer as if you still owned it, unless you retained an additional reference following the rules.
- With decoders extending `ByteToMessageDecoder`, the framework manages the cumulative input buffer. When adding a created message to the `out` list, ownership of that message transfers to the pipeline; do not release it immediately after adding.

If the library wants its public API to stay independent of Netty, transfer data via neutral types like `byte[]` or `ByteBuffer` with clear copying rules. If performance requires exposing `ByteBuf` externally, document ownership, lifetime, concurrent access rules, and release operations precisely. Users should never have to guess.

## 5. Keeping the EventLoop Unblocked

Netty binds each channel to an `EventLoop`. The EventLoop handles I/O events and handlers for the channels assigned to it. This model eliminates the need to create a thread per connection, but it also means a slow handler can delay many channels sharing the same EventLoop.

Inside handlers, avoid work that may wait for a long time:

- Synchronous database queries or blocking HTTP calls.
- Large synchronous file reads/writes.
- Waiting on `Future.get()`, `CountDownLatch.await()`, or calling `sync()` on Netty operations.
- Heavy CPU computations, compression, or decryption without bounds.
- Invoking user callbacks without a clear contract when the callback might run blocking code.

If a blocking step is unavoidable, offload it to an executor with a bounded queue and thread count. After processing finishes, dispatch results back to the right channel via `channel.eventLoop().execute(...)` if channel-bound operations are needed. An unbounded executor can turn an EventLoop bottleneck into a memory exhaustion issue due to an unboundedly growing queue.

Callbacks are part of the API. The library should clearly state whether callbacks run on the EventLoop or on a separate executor. If callbacks are invoked directly from a handler, an application accidentally performing blocking work can stall I/O progress. A safer option is to allow configuring an executor or dispatching callbacks through a bounded default executor.

Only annotate a handler with `@Sharable` when the instance is truly safe to share across multiple pipelines: it has no per-channel state, or its state is properly synchronized and managed. If a handler stores pending requests, authentication state, or per-connection counters, create a separate instance for each channel.

## 6. Managing EventLoopGroup Lifecycle and Ownership

An `EventLoopGroup` typically outlives an individual channel and can serve many connections. The library must define who creates, who shares, and who shuts down the group.

| Management Approach | Correct Behavior |
|---|---|
| Library creates the group itself | The library retains ownership, closes its channels, and calls `shutdownGracefully()` when the client/server closes |
| Application passes the group in | The application retains ownership; the library only closes channels and resources it created itself, and does not shut down the shared group |
| Multiple clients share a group | Lifecycle must be coordinated so individual clients can close without disrupting still-active clients |

The typical shutdown sequence is to stop accepting new connections, stop accepting new work, close or drain active channels according to policy, wait for necessary operations to complete within a time limit, and only then shut down library-owned groups. Waiting for completion must happen on a management thread, not on an EventLoop.

For a high-level library, provide an asynchronous close method or a lifecycle API that can be awaited externally. Constructors should not bind/connect and block until completion. If closing the library while requests are still pending, there must be a clear rule: whether those requests are completed, canceled, or failed with an error.

## 7. Choosing TCP, UDP, and TLS Based on the Protocol

Netty supports many channel types, but transport selection must be driven by protocol characteristics and application requirements.

| Choice | Characteristics | When to Use |
|---|---|---|
| TCP (`NioSocketChannel`) | Reliable, ordered byte stream; requires framing at the application layer | RPC, standard client/server, protocols requiring complete, ordered data delivery |
| UDP (`NioDatagramChannel`) | Datagram preserves packet boundaries; no delivery, ordering, or deduplication guarantees | Discovery, telemetry, or real-time protocols that handle packet loss and ordering themselves |
| TCP + TLS | Secures TCP stream via encryption and peer authentication | Communication over untrusted networks or when server identity protection is needed |
| Local channel | In-process channel communication without going through network sockets | Internal connections or integration testing of Netty components |

With TCP, never assume one read equals one frame. With UDP, each datagram already has its own boundary so length-field framing is not used the way TCP streams use it; however, you must still cap payload sizes and design behavior for lost or out-of-order packets. Do not choose UDP merely because it seems faster than TCP if the protocol lacks mechanisms for packet loss handling, retries, deduplication, and protection against oversized datagrams.

### 7.1. Adding TLS to the Pipeline

With TCP + TLS, `SslHandler` is typically placed before protocol decoders/encoders. Inbound data passes through TLS for decryption before reaching the frame decoder; outbound frames are encoded first and then pass through TLS for encryption before being sent to the socket.

```java
ChannelPipeline pipeline = channel.pipeline();
pipeline.addLast(sslContext.newHandler(
    channel.alloc(), remoteHost, remotePort));
pipeline.addLast(new LengthFieldBasedFrameDecoder(
    1_048_580, 0, 4, 0, 4));
pipeline.addLast(new LengthFieldPrepender(4));
pipeline.addLast(protocolHandler);
```

This is an illustrative order; how `SslHandler` and `SslContext` are constructed must match the client/server role and the application's certificate configuration. Clients need to verify the certificate chain and hostname according to security policy. Do not disable certificate verification to work around environment issues. If the protocol uses ALPN, agree on the negotiated protocol before exchanging application data. The library must also handle handshake failures or timeouts as observable connection errors.

### 7.2. Choosing Native Transports When There Is a Measurable Reason

NIO is the broadly portable choice and usually works well as the default. Netty also provides OS-specific native transports, such as epoll on Linux or kqueue on BSD/macOS, depending on supported versions and artifacts. Native transports can improve performance or expose specific socket options, but they increase the packaging matrix across operating systems, architectures, and deployment environments.

Only enable native transports after benchmarks on realistic workloads demonstrate a benefit. Keep NIO as a fallback when the library must run across multiple environments. Netty artifacts must use the same version; if adding a native classifier, verify the target platform and retain a fallback path when the native library is unavailable.

## 8. Designing Backpressure and Queue Limits

A library may receive data from the application faster than the network or the peer can consume it. If it keeps queuing every message, memory can grow unboundedly even while Netty continues operating normally.

On the outbound side, monitor `channel.isWritable()` and the `channelWritabilityChanged` event. You can configure `WriteBufferWaterMark` with low/high thresholds so Netty marks the channel as non-writable when pending write bytes exceed the threshold. When a channel is not writable, the library should pause emitting more data, bound per-connection queues, and resume when writability is restored.

On the inbound side, the library can disable `AUTO_READ` and explicitly call `read()` when ready to process more. Manual reading requires a reliable resume mechanism on all success and error branches; forgetting to trigger the next read can stall the channel permanently. Whether using auto-read or manual-read, decoders must still cap maximum frame size and the application layer must cap the number of pending messages.

A complete backpressure policy needs to answer:

- What is the maximum outbound queue size in bytes or messages per channel?
- When the queue is full, does `send` reject, wait, drop by policy, or throttle the producer?
- Is there a global limit across the entire client/server to prevent many channels together from exhausting memory?
- When a peer is slow or a channel closes, with what result are pending promises completed?
- When inbound processing callbacks are slow, how does the library slow down reads?

Do not treat `channel.isWritable()` as the entire solution. It is a signal about Netty's outbound buffer; queues created by the library itself still need separate limits and measurement. With UDP, there is no TCP-equivalent flow control for applications; the protocol must govern send rates, packet dropping, and overload responses itself.

## 9. Error Handling, Timeouts, and Reconnection

The adapter should translate Netty errors into the library's consistent error model. For example, DNS or connect failures, TLS handshake failures, decode errors, write failures, peer disconnects, and timeouts are distinct situations. Do not collapse all of them into one generic error that prevents the application from deciding how to react.

Connect timeouts, TLS handshake timeouts, idle timeouts, and request timeouts have different meanings. Request timeouts typically belong to the protocol/application layer because they are tied to request IDs and expected responses; idle timeouts or connect timeouts can be configured at the transport layer. When a channel closes, the library needs to complete pending requests on that channel, release state, and emit the close event exactly once.

Reconnection is a policy of the high-level library. Exponential backoff with jitter and retry limits can be used, but only retry operations when you know it is safe. If a connection drops after a request was sent but before a response was received, the client does not know whether the server executed the request. Retrying a non-idempotent operation can cause duplicate effects. Correlation IDs, idempotency keys, or protocol-level retry rules are needed to handle that case.

## 10. Testing the Adapter and Protocol

`EmbeddedChannel` is useful for testing pipelines without opening real sockets. You can feed inbound bytes, read decoded frames, write outbound messages, and inspect encoded bytes. It helps catch framing bugs, handler ordering issues, partial data handling, and ownership bugs in the pipeline.

Example testing a decoder:

```java
EmbeddedChannel channel = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(1_048_580, 0, 4, 0, 4));

ByteBuf wireFrame = Unpooled.buffer();
wireFrame.writeInt(3);
wireFrame.writeBytes(new byte[] { 10, 20, 30 });

channel.writeInbound(wireFrame);
ByteBuf decoded = channel.readInbound();
try {
    assert decoded.readableBytes() == 3;
    assert decoded.readByte() == 10;
} finally {
    ReferenceCountUtil.release(decoded);
    channel.finishAndReleaseAll();
}
```

Tests must release buffers that the test itself read out of the channel. `finishAndReleaseAll()` cleans up messages remaining inside the `EmbeddedChannel`; it does not replace releasing a buffer that the test has already read out and kept separately.

However, `EmbeddedChannel` does not fully simulate kernel sockets, TCP fragmentation, DNS, firewalls, UDP packet loss, real TLS, or network behavior under load. The test suite should also include:

- Integration tests with loopback sockets to verify bind/connect, connection closing, and real data exchange.
- Tests sending frames split across multiple writes and multiple frames combined in a single write.
- Tests for malformed frames, oversized frames, mid-stream peer disconnects, and timeouts.
- TLS tests with valid certificates, untrusted certificates, hostname mismatches, and handshake timeouts.
- Load tests to observe queue limits, writability, backpressure, and shutdown behavior with in-flight requests.
- UDP tests for packet loss, large datagrams, and packet ordering if the protocol relies on those behaviors.

## 11. Dependencies and Compatibility

When a library uses multiple Netty modules, lock them to the same version, preferably via a BOM or an equivalent dependency management mechanism in the build system. Mixing `netty-buffer`, `netty-transport`, `netty-codec`, and `netty-handler` at different versions can cause hard-to-diagnose runtime errors.

Declare only the modules required by the implementation and avoid leaking Netty classes into the public API if the library wants to control upgrades. If Netty types must be exposed publicly, users will have to care about version compatibility and application dependency conflicts. Shading/relocation can reduce conflicts in some distributed artifacts, but it complicates debugging, service loading, and native compatibility; only do it when there is a specific reason.

When upgrading Netty, review release notes, API changes, transport behavior changes, transitive dependencies, and security patches. If using native transports, test both native paths and the NIO fallback on supported platforms.

## 12. Observability at the Transport Boundary

The adapter is a good place to collect connection and I/O metrics without leaking Netty details into the public API. Useful metrics include active channel count, connect failures, handshake duration, bytes read/written, frame sizes, decode errors, write failures, non-writable channel count, application queue length, and reconnect counts.

Logs should focus on state transitions and actionable errors. Avoid logging full payloads because payloads may contain sensitive data and per-frame logging can degrade performance. You can attach a connection ID or correlation ID to link transport logs with protocol-layer requests, but do not use addresses or sensitive tokens as high-cardinality metric labels.

If latency rises while CPU remains low, check blocking callbacks, executor queues, and blocked EventLoops. If memory grows, check unreleased buffers, unbounded outbound/inbound queues, and messages retained after callbacks. If connections grow without dropping, check lifecycle management, channel closing, and reconnect loops.

## 13. Selection and Integration Workflow

When placing Netty underneath a new high-level library, you can follow this sequence:

1. Determine whether the protocol needs TCP streams, UDP datagrams, or TCP + TLS; document framing and message size limits.
2. Define the library's public API and which parts belong to transport, protocol, and application.
3. Choose an internal adapter or an SPI based on whether there is a genuine need to swap transports.
4. Finalize contracts for callback threads, buffer ownership, errors, timeouts, backpressure, and lifecycle.
5. Build the pipeline centrally inside the adapter; verify inbound/outbound directions and TLS/codec ordering.
6. Specify who owns `EventLoopGroup`, how channels are closed, and how pending requests are completed.
7. Test the pipeline with `EmbeddedChannel`, then test real sockets, TLS, UDP, and load with appropriate integration tests.
8. Measure performance on realistic workloads before choosing native transports or zero-copy optimizations.

## 14. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Exposing `Channel` and `ByteBuf` in the public API without reason | Users become coupled to Netty and must understand internal ownership | Use an adapter with neutral data types; only widen the API when real performance or customization needs justify it |
| Treating one TCP read as one message | Frames get truncated or merged incorrectly | Use a stateful decoder and enforce frame limits |
| Blocking inside a handler | Multiple channels on the same EventLoop stall | Offload blocking work to a bounded executor |
| Holding onto `ByteBuf` after a callback without retaining | Use-after-release or reference count errors | Copy the data or design explicit ownership |
| Creating unbounded queues when a channel is non-writable | Memory grows until the process runs out of resources | Use watermarks, queue bounds, and rejection/producer-throttling policies |
| Shutting down an application-supplied group | Other clients get disconnected | Clearly distinguish library-owned groups from injected groups |
| Retrying every request on connection failure | Non-idempotent transactions may execute multiple times | Decide retries at the protocol/application layer with clear semantics |
| Choosing native transport before measuring | Increases packaging and operational complexity | Start with NIO, benchmark, and only then enable native transport |

## 15. Criteria for a Solid Integration

A library using Netty as its transport layer is high quality when users can use the high-level API without managing socket details; the protocol layer does not depend on buffer lifecycles outside the contract; handlers never block the EventLoop; queues are bounded; errors and timeouts are translated into clear states; and the lifecycle never accidentally closes shared resources.

When reviewing an integration, try answering these questions: Who creates and closes `EventLoopGroup`? On which thread do callbacks run? Where are frames split? Who owns `ByteBuf` after each step? What will queues do when a peer is slow? How are TLS handshakes verified and timed out? How are pending requests handled when a channel closes? Are there tests verifying both the pipeline and real sockets? If these answers are baked into the design and verified, Netty will serve as a replaceable, operable transport layer rather than an implementation detail leaking throughout the library.
