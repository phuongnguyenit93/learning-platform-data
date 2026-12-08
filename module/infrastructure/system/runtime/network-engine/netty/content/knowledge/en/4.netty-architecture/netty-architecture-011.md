# Responsibility Boundaries Between Netty and Application Code

When building asynchronous client/server systems, **Netty provides the I/O execution engine and configurable protocol-handling building blocks; application code decides the protocol, business logic, data safety, and how the system responds to load or errors**. This boundary is crucial: if policy decisions are pushed onto the framework, the application may lack input validation, leave queues unbounded, or block the `EventLoop`; if the infrastructure is reimplemented from scratch, the codebase becomes complex and hard to maintain.

This lesson belongs to the **Netty Architecture** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. It ties together `EventLoop`, `Channel`, `ChannelPipeline`, handlers, codecs, `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` to clarify **which component provides the mechanism** and **which layer owns defining the policy**.

## 1. Distinguishing Three Layers of Responsibility

A system can be divided into three logical layers:

1. **Transport and I/O events:** opening connections, registering sockets, monitoring read/write readiness, transferring bytes, firing callbacks, closing channels, scheduling tasks.
2. **Application protocol:** splitting byte streams into messages, decoding fields, checking versions and bounds, distinguishing requests/responses, mapping errors into protocol messages.
3. **Business and operations:** authentication/authorization, invoking services, accessing data, deciding timeouts, retries, enforcing quotas, monitoring, audit tracing, and releasing application-created resources.

~~~text
                      NETTY CLIENT / SERVER
┌────────────────────────────────────────────────────────┐
│ APPLICATION CODE                                       │
│ Protocol, schema, permissions, business behavior       │
│ Quotas, timeouts, backpressure policy, error handling  │
├────────────────────────────────────────────────────────┤
│ APPLICATION-CONFIGURED PIPELINE                        │
│ SslHandler? → Frame Decoder → Codec → Business Handler │
│           ← Frame Encoder ← Codec ← Response          │
├────────────────────────────────────────────────────────┤
│ NETTY INFRASTRUCTURE                                   │
│ Bootstrap, Channel, EventLoop, futures, buffers, I/O   │
├────────────────────────────────────────────────────────┤
│ OPERATING SYSTEM / NETWORK                             │
│ Sockets, TCP/UDP, kernel send/receive buffers          │
└────────────────────────────────────────────────────────┘
~~~

Layer boundaries **do not necessarily coincide with library boundaries**. For example, `LengthFieldBasedFrameDecoder` is a Netty handler, yet **the application** must decide how many bytes the header takes and the maximum payload size. `SslHandler` implements TLS mechanics, yet **the application** must choose certificates and peer-verification policies. Application-written handlers may also call Netty APIs to control data flow.

## 2. Responsibility Matrix: What Netty Does vs. What the Application Does

| Aspect | Netty Provides | Application Code Must Decide |
| --- | --- | --- |
| Connection setup | `Bootstrap`, `ServerBootstrap`, `Channel`, TCP/UDP transports | Endpoints, port config, connect timeout, connection limits, retry policy |
| Reactor and I/O readiness | `EventLoopGroup`, `EventLoop`, socket registration/dispatch | Appropriate loop counts, non-blocking callbacks, where heavy work runs |
| Send/receive | `channelRead`, `write`/`flush`, outbound buffer, `ChannelFuture` | When to send, message contents, `flush` strategy, business replies |
| Message framing | `ByteToMessageDecoder`, `LengthFieldBasedFrameDecoder`, delimiter decoders | Framing rules, byte order, frame limits, invalid-data handling |
| Codecs | Decoders/encoders and ordered pipelines | Schema, field formats, protocol versions, upgrade compatibility |
| Buffers | `ByteBuf`, allocators, pooled/direct buffers, reference counting | Ownership when keeping/transferring buffers, limits on buffered memory |
| Asynchrony | `ChannelFuture`, `ChannelPromise`, listeners, scheduling | Correlation IDs, business timeouts, cancellation, retry/idempotency |
| TLS | `SslContext`, `SslHandler`, TLS handshake/events | Cert/trust config, client hostname verification, mTLS, user auth |
| Write pressure | `isWritable()`, write-buffer watermarks, writability change events | Producer pause/resume, quotas, drop/reject, recovery mechanisms |
| Demand-driven reads | `AUTO_READ`, `read()` | Where to pause, when to resume reading, safe in-flight volume |
| Timeout/idle | `IdleStateHandler`, configurable timeout handlers | Acceptable timeouts, heartbeats, idle actions and closing connections |
| Lifecycle | `channelActive`, `channelInactive`, `closeFuture()` | Graceful shutdown, request draining, closing business resources |
| Testing | `EmbeddedChannel`, composable independent handlers | Valid/invalid scenarios, real-network tests, load tests, correctness checks |
| Observability | Event hooks, futures, status inspection APIs | Metrics to collect, tracing, alerts, what may be safely logged |

**How to read this table:** Netty provides APIs and limited defaults; it does not automatically satisfy every requirement of a production service. For instance, `IdleStateHandler` can **emit idle events**, yet the application must handle the event to send heartbeats or close connections.

## 3. Boundaries Across a Connection's Lifecycle

### 3.1. Channel Creation, Registration, and Termination

In a TCP server, `ServerBootstrap` configures the listening channel and uses worker `EventLoop` instances to manage accepted connections. Netty handles registering channels with the transport, activating pipelines, and firing events. Application code must:

- Choose the proper transport (NIO or native transport where supported) and socket option values.
- Declare the pipeline for **each child channel**, such as codecs, authentication handlers, and business handlers.
- Set connection limits and system capacity bounds, managing startup configuration.
- Decide when to close connections on idle state, decode errors, protocol violations, disconnects, or server shutdown.

`channelActive()` means the channel is active at the transport level; it **does not prove** that the TLS handshake, authentication, or application handshake finished. If a protocol requires authentication first, store session state and permit business requests only after that step succeeds.

When a client disconnects, Netty fires `channelInactive()` and completes `closeFuture()`; however, the application must cancel related tasks, remove the connection from registries or subscriptions, settle in-flight requests, and close application-owned resources. Netty does not know whether a user may reconnect or what rules govern session recovery.

### 3.2. I/O Outcomes Are Not Business Outcomes

~~~text
Application      Netty Channel          TCP peer        Business service
     |                 |                    |                  |
     | writeAndFlush() |                    |                  |
     |---------------->|                    |                  |
     | ChannelFuture   |                    |                  |
     |<----------------|                    |                  |
     |                 |---- network I/O -->|                  |
     |                 |                    |--- process ----->|
     |                 |                    |<-- response -----|
     |<------------- application response ---------------------|
~~~

A succeeded `ChannelFuture` tells you **Netty completed the asynchronous operation within its own scope**; it does not prove the peer decoded it, saved to a database, or executed business work. If the system requires confirmation that "the command was applied," the **protocol** must include a dedicated ACK/response, typically carrying a request ID for correlation.

Similarly, Netty **does not automatically retry** business commands when a connection drops. Retrying without an idempotency key can execute an operation twice even when the sender never saw the first response.

## 4. Boundaries in the Pipeline: Framing, Codecs, and Business Logic

TCP provides only a **continuous byte stream**, so applications need framing rules. Netty supplies built-in decoders; the application must select, position, and configure them according to the **wire protocol contract** shared by both client and server.

Example frame specification:

~~~text
+-----------------------+-----------------------------+
| 4-byte payload length | N-byte UTF-8 payload        |
| big-endian            | 0 <= N <= 64 KiB            |
+-----------------------+-----------------------------+

Frame "PING":
00 00 00 04 50 49 4E 47
|-- length --| |-- PING --|
~~~

At this boundary:

- **Netty:** `LengthFieldBasedFrameDecoder` accumulates bytes until a frame completes, strips headers if configured, and emits one `ByteBuf` per payload; `LengthFieldPrepender` prepends the header on writes.
- **Application:** specifies 4-byte big-endian, length covering payload only, 64 KiB payload cap, UTF-8 encoding, allowed commands, and responses for invalid commands.
- **Netty:** `ChannelPipeline` forwards events through handlers in order.
- **Application:** chooses handler ordering, business logic, and payload validation prior to execution.

Illustrative pipeline:

~~~text
Inbound (from socket toward handler):
TCP bytes → [LengthFieldBasedFrameDecoder] → [StringDecoder] → [CommandHandler]

Outbound (from handler toward socket):
CommandHandler → [StringEncoder] → [LengthFieldPrepender] → TCP bytes
~~~

Notice that **outbound runs backward** from `ctx.writeAndFlush()` at the current handler position toward the head of the pipeline. When configuring, place `LengthFieldPrepender` **before** `StringEncoder` in `addLast()` order so outbound data traverses `StringEncoder` first, and then `LengthFieldPrepender` receives the `ByteBuf`.

### 4.1. Concrete Pipeline Setup in Netty 4.x

The snippet below is an initializer for a TCP connection. It can be passed to `ServerBootstrap.childHandler(...)` after configuring worker groups and channel transport:

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ProtocolChannelInitializer
        extends ChannelInitializer<SocketChannel> {

    private static final int LENGTH_BYTES = 4;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        // Inbound: TCP stream -> byte payload -> String.
        p.addLast("frameDecoder", new LengthFieldBasedFrameDecoder(
                MAX_PAYLOAD_BYTES + LENGTH_BYTES,
                0,              // lengthFieldOffset
                LENGTH_BYTES,   // lengthFieldLength
                0,              // lengthAdjustment
                LENGTH_BYTES)); // initialBytesToStrip

        p.addLast("stringDecoder",
                new StringDecoder(StandardCharsets.UTF_8));

        // Outbound walks backward from CommandHandler:
        // StringEncoder -> LengthFieldPrepender -> socket.
        p.addLast("lengthEncoder",
                new LengthFieldPrepender(LENGTH_BYTES));
        p.addLast("stringEncoder",
                new StringEncoder(StandardCharsets.UTF_8));

        p.addLast("commandHandler", new CommandHandler());
    }
}
~~~

Netty supplies byte accumulation, frame decoders, and encoders. Yet **if both sides of a connection do not share the same length-field convention**, results will still break even when every handler is a Netty class. The application needs a protocol specification and client/server compatibility tests.

### 4.2. Business Handler Processes Only Decoded Messages

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class CommandHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String command) {

        // Application protocol policy.
        String response;
        if ("PING".equals(command)) {
            response = "PONG";
        } else {
            response = "ERR:UNSUPPORTED_COMMAND";
        }

        // Netty encodes via pipeline and sends asynchronously.
        ctx.writeAndFlush(response).addListener(
                (ChannelFutureListener) future -> {
                    if (!future.isSuccess()) {
                        ctx.close();
                    }
                });
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Real applications log with proper context without exposing sensitive data.
        ctx.close();
    }
}
~~~

The handler neither creates a `Selector`, reads sockets directly, nor buffers incomplete TCP fragments. Yet it **decides** which commands are valid, what responses are permitted, and how to close on errors. The snippet handles small strings without blocking; real applications must also enforce authentication, rate limits, schema/encoding validation, and asynchronous business calls.

**Clean separation of responsibilities** keeps protocol handlers focused on mapping into explicit request objects, business services executing use cases, and handlers/codecs serializing results into responses. Never cram socket reading, synchronous database calls, and global session state into a single handler.

## 5. Who Owns ByteBuf and Bears Memory Responsibility?

`ByteBuf` is Netty's binary data abstraction supporting reader/writer indices, slicing, direct buffers, and pooling when configured. Because many `ByteBuf` types use **reference counting**, ownership bugs are one of the most frequently misunderstood boundaries.

| Situation | Specific Responsibility |
| --- | --- |
| Netty delivers `ByteBuf` into `SimpleChannelInboundHandler<ByteBuf>` | Handler auto-releases after `channelRead0()` by default unless ownership is transferred elsewhere |
| `ChannelInboundHandlerAdapter.channelRead(ctx, msg)` keeps message without forwarding | Application must release if taking ownership |
| Handler calls `ctx.fireChannelRead(msg)` | Ownership transfers to the next handler; do not also release locally |
| Application must retain `ByteBuf` past callback (async) | `retain()` as needed and balance with `release()`, or copy into data with an independent lifecycle |
| Application passes `ByteBuf` to `writeAndFlush(buf)` with successful ownership transfer | Netty manages outbound buffer lifecycle; do not manually release right after writing |
| `EmbeddedChannel.readOutbound()` returns `ByteBuf` | Test takes ownership of the retrieved buffer and must release after assertions |

Example when consuming a buffer directly in an adapter:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class ConsumeBytesHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            ByteBuf bytes = (ByteBuf) msg;
            // Process synchronously inside callback, do not retain buffer.
            inspect(bytes);
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }

    private void inspect(ByteBuf bytes) {
        // Inspect message-type byte at current readerIndex.
        if (!bytes.isReadable()) {
            return;
        }
        int messageType = bytes.getUnsignedByte(bytes.readerIndex());
        if (messageType != 1) {
            throw new IllegalArgumentException("Unsupported message type");
        }
    }
}
~~~

Here, `finally` ensures release even when processing throws an exception. To forward the message to downstream handlers instead, replace consumption with `ctx.fireChannelRead(msg)` and **do not** release in this handler. The application must follow ownership contracts at every boundary; Netty cannot guess that you kept a buffer for a future callback.

With data already converted by `StringDecoder` into `String` in the earlier pipeline example, the business handler works with Java strings and does not manage `ByteBuf` reference counts directly. The decoder handles input buffers per its contract.

## 6. Asynchronous Processing Boundaries and the EventLoop

A `Channel` is bound to an `EventLoop` for I/O. Normal handler callbacks run sequentially on that channel's event loop, **unless** the pipeline specifies another executor. This reduces locking needs for per-connection state, but does not automatically make state shared across multiple connections thread-safe.

Example dispatch model:

~~~text
                 EventLoop thread
                        |
             fast decode + validate
                        |
                    hand off work
                        v
              business executor
                  |          |
              database     CPU task
                  |          |
                  +-----+----+
                        |
                asynchronous completion
                        |
                  EventLoop.execute()
                        |
              verify Channel still active
                        |
                 writeAndFlush()
~~~

Netty handles **scheduling and returning transport-level async results**, while the application must design:

- **Heavy work:** never run synchronous JDBC queries, blocking HTTP calls, `Thread.sleep()`, or `Future.sync()` inside `channelRead()`. Use asynchronous APIs or an appropriately bounded executor.
- **Concurrency limits:** cap in-flight requests and worker queues; otherwise moving work off the EventLoop only relocates the bottleneck.
- **Response ordering:** request A arrives before B, yet B's async task finishes first; Netty does not automatically preserve business response order. Use correlation IDs or ordering queues if the protocol requires it.
- **Session state:** track active requests, timeouts/cancellation; once a channel closes, never send replies onto a dead connection.
- **Failure handling:** handle executor task rejections and all exceptional completions, avoiding swallowed errors.

Calling `ctx.executor().execute(...)` routes channel-state updates back to the EventLoop when callbacks finish on other threads. Even then, applications must watch queued task volume and avoid monopolizing the EventLoop.

## 7. Backpressure and Resource Limits: Mechanism vs. Policy

Netty provides flow-control signals, yet **does not know** when your SLAs or business capacity require rejecting requests.

| Signal / Tool | Netty Handles | Application Must Do |
| --- | --- | --- |
| `Channel.isWritable()` | Reports writability relative to outbound buffer watermarks and internal conditions | Decide when to pause/resume producers when non-writable |
| `WriteBufferWaterMark` | Emits state transitions when pending bytes cross configured thresholds | Pick thresholds, cap upstream queues, react when non-writable |
| `channelWritabilityChanged()` | Fires event upon writability transitions | Implement pause/resume policies, throttling, or aborting requests if needed |
| `AUTO_READ` / `ChannelConfig.setAutoRead(false)` | Controls whether Netty automatically reads more from the channel | Decide when to call `read()` or re-enable auto-read, avoiding protocol deadlocks |
| Bounded frame decoders | Reports errors or rejects oversized frames | Configure max frame size and appropriate error policy |
| `IdleStateHandler` | Emits idle events per configured intervals | Decide heartbeats, request cancellation, or connection closure |
| `SslHandler` | Executes configured TLS mechanics | Choose trust/identity, enforce handshakes, define rejection policies |

A writability transition does not mean the peer **finished processing** messages; it only shows whether Netty permits or throttles queueing more outbound data under its mechanism. Setting `AUTO_READ = false` does not stop the kernel from receiving bytes off the wire; OS buffers and in-flight data may still exist.

Minimal backpressure reaction example:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {

    if (ctx.channel().isWritable()) {
        // Application may resume producer within defined limits.
        resumeProducer(ctx.channel());
    } else {
        // Application must stop or slow generating outbound messages.
        pauseProducer(ctx.channel());
    }

    super.channelWritabilityChanged(ctx);
}
~~~

`pauseProducer` and `resumeProducer` are **application-implemented functions**. No Netty call in this snippet can automatically stop an upstream message producer reading from a Kafka consumer, database cursor, or custom queue. Any extra application-layer buffering must fit within memory budgets rather than growing unbounded.

## 8. TLS, Authentication, and Protocol Safety

Using Netty does not enable encryption automatically. To run TLS, the application must create an `SslContext`, add `SslHandler` at the right place in the pipeline, configure keys/trust, and monitor handshake outcomes. For custom protocols over TCP, the typical layout is:

~~~text
Inbound: socket bytes -> SslHandler -> frame decoder -> codec -> auth -> handler
Outbound: handler -> codec -> frame encoder -> SslHandler -> socket bytes
~~~

`SslHandler` consumes and produces TLS records, yet the application owns **which certificates to trust**, whether mTLS is required, client hostname verification, and mapping TLS identity to user/device permissions. TLS only protects data in transit; inner payloads still require schema validation, size limits, and authorization.

Security also extends beyond TLS. The application must define how to handle:

- Forged length headers, oversized frames, or malformed input.
- Slow-loris senders, idle connection hoarders, or connection floods.
- Unauthenticated requests, unauthorized commands, payloads containing sensitive data.
- Logs leaking passwords/tokens/PII, verbose internal errors, or log flooding.

Netty supplies the handler/callback hooks to build defenses, yet **does not understand your service's trust model**.

## 9. Testing Responsibilities with EmbeddedChannel

A good way to validate boundaries is testing **each contract** rather than only testing live sockets. Using `EmbeddedChannel`, feed TCP fragments into the defined pipeline and assert exact wire-format responses, even when frames split across multiple reads.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class CommandProtocolTest {
    @Test
    void splitsFragmentedFrameAndRepliesInWireFormat() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        64 * 1024 + 4, 0, 4, 0, 4),
                new StringDecoder(StandardCharsets.UTF_8),
                new LengthFieldPrepender(4),
                new StringEncoder(StandardCharsets.UTF_8),
                new CommandHandler());

        try {
            // PING frame = 00 00 00 04 50 49 4E 47
            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 0}));
            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 4, 'P'}));

            assertNull(channel.readOutbound()); // Frame not complete yet.

            channel.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {'I', 'N', 'G'}));

            ByteBuf response = channel.readOutbound();
            assertNotNull(response);
            try {
                assertEquals(4, response.readInt());
                assertEquals("PONG",
                        response.toString(StandardCharsets.UTF_8));
            } finally {
                response.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies **two contracts simultaneously**: Netty's decoder emits no payload until sufficient bytes arrive, and the application handler returns the right command through the outbound encoders. It **does not prove** real network transmission, socket options, TLS handshakes, or multi-connection load behavior. Those require real client/server integration tests, fault injection, performance testing, and resource monitoring.

Tests should be structured by responsibility:

| Test Category | Purpose |
| --- | --- |
| Pure business unit tests | Commands, permissions, rules, idempotency, and validation |
| `EmbeddedChannel` | Framing, codecs, pipeline order, ownership, events, and responses |
| Real-socket integration tests | Bind/connect, disconnects, TCP half-close, timeouts, TLS, transports |
| Load/soak tests | Latency, throughput, heap/direct memory, event-loop blocking, backpressure |
| Failure tests | Oversized frames, invalid payloads, slow readers, write failures, mid-flight shutdowns |

## 10. Design Scenario: Device Control Server

A service receives telemetry from 10,000 IoT devices over TCP. Each message has a 4-byte length prefix up to 32 KiB; devices must authenticate and persist events asynchronously to storage.

**Responsibilities assignable to Netty:** `ServerBootstrap` creates and manages sockets, worker `EventLoop` instances perform non-blocking reads/writes, `LengthFieldBasedFrameDecoder` splits frames, codecs build objects, `ChannelFuture` reports write outcomes, and writability events assist reacting to outbound congestion.

**Responsibilities the application must design:** identifying devices via authenticated identity, capping connections and in-flight requests, handling schemas/versions, defining when ACKs may be sent, dispatching persistence to a bounded async executor/API, pausing intake when storage slows down, enforcing timeouts, and cleaning up device state in `channelInactive`.

A classic failure scenario: Netty reports `writeAndFlush(ACK)` succeeded, yet database persistence failed. If the application sends `ACK` before persistence finishes while the protocol states "ACK means durably stored," that is an **application logic bug**, not a Netty bug. Define ACK timing, retry rules, and idempotency explicitly.

### Self-Check Questions

1. **Does Netty guarantee one `channelRead` equals one TCP message?** No. TCP is a byte stream; valid framing and frame limits are required.
2. **Does `ChannelFuture.isSuccess()` prove the peer processed the business logic?** No. An application-layer ACK/response is needed if confirmation is required.
3. **Is adding `SslHandler` enough to authenticate users?** No. It provides TLS; the application still defines identity, trust, and authorization.
4. **Why not run synchronous JDBC inside `channelRead0`?** Because the handler can block an `EventLoop` serving multiple connections.
5. **Who releases a `ByteBuf` retained by a handler for async processing?** The application, per reference counting and ownership contracts.
6. **When `isWritable()` becomes false, does Netty automatically pause business producers?** No. The application must coordinate pause/resume or cap new messages.

**Remember:** Netty supplies **I/O mechanics, channel lifecycles, event flows, pipelines, buffers, codecs, and asynchronous APIs**. Application code owns **protocol contracts, data policies, security, business rules, load bounds, timeouts, retries, and end-to-end correctness**. When designing a handler, explicitly ask *who owns the data, who decides behavior, and which event truly confirms success*.
