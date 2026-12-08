# Outbound Operation Flow from Tail to Head of the Pipeline

> **Chapter: Pipeline**  
> In module `RUNTIME_NETWORK_ENGINE_NETTY`, this lesson explains how Netty propagates an outbound operation through `ChannelPipeline`, how to choose the starting point with `Channel` or `ChannelHandlerContext`, the ordering of codecs/framing/TLS, and how to manage `ChannelFuture`, `ByteBuf`, backpressure, and `EmbeddedChannel` testing. This knowledge applies when building asynchronous TCP clients/servers and also serves as the foundation for other transports.

## 1. Definition: Inbound and Outbound Are Two Different Event Flows

`ChannelPipeline` is an ordered list of `ChannelHandler` instances from **head** to **tail**. Netty traverses the pipeline in two logical directions:

- **Inbound** consists of events going from the I/O system into the application, such as `channelRegistered`, `channelActive`, `channelRead`, and `channelInactive`. When handlers forward events using `ctx.fireChannelRead(msg)` or the corresponding `fire...` methods, the flow travels **head → tail** through handlers that support inbound.
- **Outbound** consists of operations the application asks the Channel to perform, such as `write`, `flush`, `connect`, `close`, and even `read` (a request to read, not read data). The flow travels **tail → head** through handlers that support outbound, finally reaching the transport implementation.

Going from tail to head **does not mean TCP bytes are sent backward**. This is the order of processors inside the JVM. Bytes still travel from the application out to the socket.

### 1.1. Illustrating the Bidirectional Pipeline

~~~mermaid
flowchart LR
    HEAD["HEAD / transport"] --> TLS["TLS handler"]
    TLS --> FRAME["Frame decoder / prepender"]
    FRAME --> CODEC["String decoder / encoder"]
    CODEC --> APP["Business handler"]
    APP --> TAIL["TAIL"]
~~~

~~~text
Inbound (network → application):
HEAD → TLS.decrypt → FrameDecoder → StringDecoder → Business → TAIL

Outbound (application → network):
TAIL → Business → StringEncoder → LengthFieldPrepender → TLS.encrypt → HEAD
~~~

The diagram above depicts the outbound path **when initiated at the tail**. When the business handler calls `ctx.writeAndFlush(...)`, the starting point is **on the head side of that context**; as a result, outbound handlers placed **after business** can be skipped.

### 1.2. Not Every Handler Participates in Both Directions

| Handler type | Inbound | Outbound | Example |
|---|---|---|---|
| `ChannelInboundHandler` | Yes | No | `channelRead`, `channelActive` |
| `ChannelOutboundHandler` | No | Yes | `write`, `flush` |
| `ChannelDuplexHandler` | Yes | Yes | Bidirectional observation |
| `ChannelInboundHandlerAdapter` | Yes | No | Inbound business processing |
| `ChannelOutboundHandlerAdapter` | No | Yes | Outbound audit |
| `MessageToMessageDecoder` | Yes | No | Decode inbound messages |
| `MessageToMessageEncoder` | No | Yes | `StringEncoder`, `LengthFieldPrepender` |
| `SslHandler` | Yes | Yes | TLS decrypt/encrypt |

When traversing outbound, Netty **skips handlers that do not process outbound**. For example, a `StringDecoder` sitting between two encoders is not invoked when writing a response. Conversely, `StringEncoder` does not receive `channelRead` events.

## 2. Outbound Starting Point: Channel vs. ChannelHandlerContext

This is the most important distinction in this lesson.

| API | Starting point | Handlers considered |
|---|---|---|
| `channel.write(msg)` | Tail | Entire outbound chain toward head |
| `channel.writeAndFlush(msg)` | Tail | Write then flush across the full outbound chain |
| `channel.pipeline().writeAndFlush(msg)` | Tail | Same as calling via Channel |
| `ctx.write(msg)` | Before current context | Only outbound handlers located **toward the head** of the context |
| `ctx.writeAndFlush(msg)` | Before current context | Write + flush without passing through the pipeline after the context |
| `ctx.flush()` | Before current context | Propagates flush toward head only |

Given a handler C:

~~~text
HEAD ← [A: outbound audit] ← [B: encoder] ← [C: business]
     ← [D: outbound logger] ← TAIL
~~~

If C calls:

~~~java
ctx.writeAndFlush(response);
~~~

then:

~~~text
C.ctx → B → A → HEAD       (D is not invoked)
~~~

If using:

~~~java
ctx.channel().writeAndFlush(response);
~~~

then:

~~~text
TAIL → D → C (if C has outbound callbacks) → B → A → HEAD
~~~

**Why does the context API exist?** When an outbound handler is processing `write`, it needs to forward to the next outbound handler toward the head. Calling `ctx.write(msg, promise)` continues the journey from the handler before it; if every handler started at the tail again, the same handler could be invoked unnecessarily or trigger a loop.

**Practical rule:** encoders, framing, and TLS that must run with `ctx.writeAndFlush(...)` should be placed **before the business handler**. When calling from code outside the pipeline, `channel.writeAndFlush(...)` is usually convenient because it always starts at the tail.

## 3. Outbound Is Not Just Write

The methods of `ChannelOutboundHandler` include:

| Operation | Effect | Things to remember |
|---|---|---|
| `bind(ctx, local, promise)` | Requests bind | Different from inbound `channelActive` |
| `connect(ctx, remote, local, promise)` | Requests connection | Result is usually asynchronous |
| `disconnect(ctx, promise)` | Requests disconnect | Semantics depend on transport |
| `close(ctx, promise)` | Requests closing Channel | Does not automatically replace business cleanup |
| `deregister(ctx, promise)` | Unregisters from EventLoop | Different from `channelUnregistered` |
| `read(ctx)` | Requests performing a read | Outbound *operation*, not `channelRead` |
| `write(ctx, msg, promise)` | Submits message to write path | Does not necessarily flush |
| `flush(ctx)` | Requests flushing prior writes | Does not prove the peer received data |

`read()` is an **outbound operation** because the application is asking the transport to read from the socket. When bytes arrive and are passed through the pipeline, `channelRead(...)` is the **inbound event**. Do not classify operations based solely on the words “read” or “write” in their names.

### 3.1. Handler Observing Write and Flush

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

public final class WriteAuditHandler
        extends ChannelOutboundHandlerAdapter {

    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) throws Exception {
        // Compute simple metrics; do not log payloads or block the EventLoop.
        recordAttempt();
        ctx.write(msg, promise); // Forward toward HEAD.
    }

    @Override
    public void flush(ChannelHandlerContext ctx) throws Exception {
        ctx.flush(); // Forward flush.
    }

    private void recordAttempt() {
        // Application can update counters.
    }
}
~~~

If you override `write` without forwarding the message, releasing the dropped message, or completing the promise, the write can “hang” and cause a leak. A handler that intentionally rejects a message must handle both **buffer ownership** and the **ChannelPromise**.

## 4. Encoder Ordering: Designing in Reverse of Registration Order

Suppose a TCP protocol has the format:

~~~text
[4-byte payload length, big-endian][UTF-8 payload]
~~~

The business handler sends the String `"pong"`. Outbound must perform:

~~~text
String → ByteBuf containing UTF-8 → prepend 4-byte length prefix → TCP
~~~

Because the outbound path runs from tail to head, we configure:

~~~java
channel.pipeline()
    .addLast("frameIn",
        new LengthFieldBasedFrameDecoder(
            64 * 1024 + 4, 0, 4, 0, 4))
    .addLast("frameOut",
        new LengthFieldPrepender(4))
    .addLast("textIn",
        new StringDecoder(StandardCharsets.UTF_8))
    .addLast("textOut",
        new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business",
        new RequestHandler());
~~~

`RequestHandler` is an application class to implement. When receiving a TCP frame and generating a String response:

**Inbound:**

~~~text
HEAD → frameIn: strips length-prefix into payload ByteBuf
     → textIn: ByteBuf → String
     → business: processes request
~~~

**Outbound from the business context:**

~~~text
business.ctx → textOut: String → ByteBuf
             → frameOut: adds length-prefix
             → HEAD: sends out to socket
~~~

If business calls `ctx.writeAndFlush("pong")`, the logical bytes sent over TCP are:

~~~text
00 00 00 04 70 6F 6E 67
| length=4 | p  o  n  g |
~~~

Note that Netty may produce **two separate outbound `ByteBuf`s** for the header and payload. TCP may split or coalesce transmissions; never assume one write corresponds to one TCP packet.

### 4.1. Subtle Ordering Bugs

If you swap the two encoders:

~~~java
// WRONG for ctx.writeAndFlush(String) from business:
.addLast("textOut", new StringEncoder(StandardCharsets.UTF_8))
.addLast("frameOut", new LengthFieldPrepender(4))
.addLast("business", new RequestHandler());
~~~

Outbound starts at business and hits `LengthFieldPrepender` first. The prepender expects a `ByteBuf` and therefore may skip the `String`; afterward `StringEncoder` turns the String into a ByteBuf, but there is no longer a prepender toward the head to add the header. The client receives a payload without a length-prefix; often the pipeline does not throw an obvious exception.

**Conclusion:** to process outbound in the order `StringEncoder → LengthFieldPrepender`, register `LengthFieldPrepender` **before** `StringEncoder`.

### 4.2. Difference Between Outbound Encoder and Inbound Decoder

Do not place `LengthFieldBasedFrameDecoder` on outbound to add headers: it is an **inbound** decoder. Common pairs are:

| Inbound | Outbound |
|---|---|
| `LengthFieldBasedFrameDecoder` | `LengthFieldPrepender` |
| `StringDecoder` | `StringEncoder` |
| Protocol object decoder | Protocol object encoder |

A codec can both decode and encode if implemented bidirectionally, but the traversal mechanism remains unchanged: inbound goes head→tail, outbound goes tail→head.

## 5. Write and Flush Are Two Separate Operations

In Netty:

~~~java
ctx.write(first);
ctx.write(second);
ctx.flush();
~~~

differs from:

~~~java
ctx.writeAndFlush(first);
ctx.writeAndFlush(second);
~~~

`write(...)` passes a message through outbound handlers and into the write buffer; `flush()` requests pushing pending data through the transport. `writeAndFlush(...)` is convenient when both are wanted.

A traversal through two outbound handlers can be illustrated as:

~~~text
channel.write(msg):
TAIL → B.write → A.write → HEAD.write

channel.flush():
TAIL → B.flush → A.flush → HEAD.flush
~~~

### 5.1. Why Can Batching Be Beneficial?

A TCP server returning many small messages can do:

~~~java
for (String response : responses) {
    ctx.write(response);
}
ctx.flush();
~~~

By reducing the number of flushes, batching **can** reduce overhead, but it also has drawbacks: responses may stay buffered too long without a flush deadline, and queues can grow when clients read slowly.

A practical policy should define **maximum responses/bytes per batch**, a flush deadline, per-connection quotas, and overload behavior. Do not queue unbounded data via `write(...)` solely to reduce flush calls.

### 5.2. Flush Does Not Mean the Remote Application Has Received It

~~~text
Application response
    ↓ write
Outbound encoders
    ↓
Channel outbound buffer
    ↓ flush
Kernel send buffer / network
    ↓
Peer socket
    ↓
Peer application
~~~

A `ChannelFuture` completing successfully satisfies Netty/transport write semantics, **not** proof that the remote application parsed or persisted the message. If the protocol requires processing confirmation, you must build separate message IDs, ACKs, timeouts, and retries.

### 5.3. Do Not Use sync on the I/O EventLoop

Wrong:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String msg)
        throws Exception {
    ctx.writeAndFlush("OK").sync(); // Wrong inside an EventLoop callback.
}
~~~

Synchronously waiting on a future that depends on the same event loop can deadlock or be rejected by Netty. Use a listener:

~~~java
ctx.writeAndFlush("OK")
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

In startup threads like `main`, `bind(...).sync()` can be reasonable because it is not an I/O callback on that same loop.

## 6. ChannelFuture and ChannelPromise

When calling `writeAndFlush`, the application receives a `ChannelFuture` to observe the outcome:

~~~java
ChannelFuture writeFuture = channel.writeAndFlush(response);

writeFuture.addListener((ChannelFuture future) -> {
    if (!future.isSuccess()) {
        recordFailure(future.cause());
        future.channel().close();
    }
});
~~~

`recordFailure` is an application-defined method. Do not conclude success simply because `writeAndFlush(...)` did not throw an immediate exception.

**`ChannelPromise`** is the completable future passed down the outbound handler chain. Signature:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) throws Exception {
    ctx.write(msg, promise); // Forward the same promise; do not mark success early.
}
~~~

If a handler intentionally rejects:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) throws Exception {

    if (reject(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(new IllegalStateException("Rejected"));
        return;
    }

    ctx.write(msg, promise);
}
~~~

`reject(...)` is an application policy; `ReferenceCountUtil.release(...)` comes from `io.netty.util`. When **dropping** a message without forwarding, you must release owned resources and fail the promise. When **already forwarded**, do not unconditionally release again because ownership has been transferred.

Do not call `promise.setSuccess()` right after `ctx.write(...)`: the transport may not have completed the write yet and must be able to report errors accurately.

## 7. Example: TCP Echo Server with Properly Ordered Outbound Pipeline

The Netty 4.1.x example below illustrates both inbound decoding and outbound encoding. The server listens on loopback `127.0.0.1:9000`, reads length-prefixed frames, and sends `"echo: " + request` in the same format.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class OutboundEchoServer {
    private static final int PORT = 9000;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            .addLast("frameIn",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_PAYLOAD_BYTES + 4, 0, 4, 0, 4))
                            .addLast("frameOut",
                                new LengthFieldPrepender(4))
                            .addLast("textIn",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("textOut",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business",
                                new SimpleChannelInboundHandler<String>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            String request) {
                                        // EventLoop: keep work short, no blocking JDBC.
                                        ctx.writeAndFlush("echo: " + request)
                                           .addListener(
                                               ChannelFutureListener
                                                   .CLOSE_ON_FAILURE);
                                    }

                                    @Override
                                    public void exceptionCaught(
                                            ChannelHandlerContext ctx,
                                            Throwable cause) {
                                        // Production: record metrics and controlled logging.
                                        ctx.close();
                                    }
                                });
                    }
                });

            Channel listening = server.bind("127.0.0.1", PORT)
                .sync().channel();

            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 7.1. Tracing the Response

Client sends `"ping"`:

~~~text
00 00 00 04 70 69 6E 67
|length=4 | p  i  n  g
~~~

The server receives `String "ping"` and produces `String "echo: ping"`. The response payload consists of 10 ASCII bytes:

~~~text
00 00 00 0A 65 63 68 6F 3A 20 70 69 6E 67
|length=10|  e  c  h  o  :     p  i  n  g
~~~

Outbound path in order:

1. `business.ctx.writeAndFlush("echo: ping")` starts before the business context.
2. `textOut` converts the String to a UTF-8 `ByteBuf`.
3. `frameOut` prepends the 4-byte length.
4. Transport receives the bytes and performs asynchronous TCP write/flush.

Do not assume the response resides in a single TCP packet or a single `ByteBuf`; the header and payload components may be transmitted in separate chunks.

### 7.2. Why Place Business After Outbound Handlers?

`ctx.writeAndFlush(...)` only looks for outbound handlers **toward the head of the context**. Placing `textOut` or `frameOut` after business causes them to be skipped. With `channel.writeAndFlush(...)` from outside the pipeline, outbound starts at the tail and can reach handlers after business; thus the same pipeline can behave differently depending on the call site.

### 7.3. Limitations of the Illustrative Server

The example is meant to teach pipeline ordering and does not implement TLS, authentication, total connection limits, outbound queue quotas, idle timeouts, memory metrics, or graceful draining of child channels. Production systems must add protections appropriate to real-world workloads.

## 8. Adding TLS Without Inverting Outbound Order

`SslHandler` is normally placed **near the head**, before application protocol decoders and encoders:

~~~java
child.pipeline()
    .addLast("tls", sslContext.newHandler(child.alloc()))
    .addLast("frameIn",
        new LengthFieldBasedFrameDecoder(64 * 1024 + 4, 0, 4, 0, 4))
    .addLast("frameOut", new LengthFieldPrepender(4))
    .addLast("textIn", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("textOut", new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new MyBusinessHandler());
~~~

`sslContext` and `MyBusinessHandler` are created by the application; certificates, trust, and TLS policies must be configured properly.

Outbound from the business context:

~~~text
business.ctx
 → StringEncoder: response String into plaintext bytes
 → LengthFieldPrepender: adds application header
 → SslHandler: encrypts plaintext bytes into TLS records
 → HEAD: transmits TLS records over TCP
~~~

Inbound in reverse:

~~~text
TCP → SslHandler decrypts TLS → FrameDecoder
    → StringDecoder → business
~~~

Placing `SslHandler` after business can cause `ctx.writeAndFlush(...)` to **bypass TLS**, leading to protocol errors or unencrypted data going onto the wire. Likewise, TCP `channelActive` does not mean the TLS handshake has succeeded; monitor `SslHandler.handshakeFuture()` or the corresponding handshake event before accepting sensitive data.

## 9. ByteBuf Ownership When Writing Outbound

Netty uses `ByteBuf` and pooled/direct memory regions that can be managed via **reference counting**. Rules when calling write:

1. If the application allocates a `ByteBuf` and hands it over to `ctx.writeAndFlush(buf)` or `channel.writeAndFlush(buf)`, Netty takes responsibility for handling that outbound message.
2. **Do not** call `buf.release()` right after write returns a future; Netty may still need the buffer.
3. If a handler **drops** a message without forwarding, it must properly release resources and complete the promise.
4. If you need to use the buffer after handing it over, create a separate reference via `retain()`/`retainedDuplicate()` or make an appropriate copy, then release the reference you own.

Wrong example:

~~~java
ByteBuf bytes = ctx.alloc().buffer();
bytes.writeBytes(payload);

ctx.writeAndFlush(bytes);
bytes.release(); // Wrong: Netty may not have finished using bytes.
~~~

Correct example when you do not need to keep the buffer:

~~~java
ByteBuf bytes = ctx.alloc().buffer(payload.length);
bytes.writeBytes(payload);

ctx.writeAndFlush(bytes)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

// Do not manually release a buffer that has been handed off.
~~~

Example keeping a separate reference:

~~~java
ByteBuf bytes = ctx.alloc().buffer();
bytes.writeBytes(payload);

ByteBuf view = bytes.retainedDuplicate();

ctx.writeAndFlush(bytes).addListener(future -> {
    try {
        // Read view only while the reference remains valid.
        recordCompletion(future.isSuccess(), view.readableBytes());
    } finally {
        view.release();
    }
});
~~~

`retainedDuplicate()` shares backing memory with the original buffer; it is **not** an independent copy. `recordCompletion(...)` is an illustrative application function. If you want immutable data independent of the old memory lifecycle, use a bounded `copy()` and manage the copy's reference.

### 9.1. Encoders Have Their Own Release Contracts

Classes such as `MessageToMessageEncoder` and `MessageToByteEncoder` manage input messages according to their contracts; do not call `release` again inside `encode(...)` if the superclass already handles releasing. When writing a custom encoder with `ByteBuf`, slices, or outbound lists, verify clearly which reference is passed to the next handler and which you retain.

With `SimpleChannelInboundHandler<ByteBuf>`, the input message is normally auto-released when the callback ends; if using it outside the callback, `retain()` or copy at the right time. This inbound rule is closely tied to creating outbound responses from newly received data.

## 10. Backpressure and Flushing When Clients Read Slowly

When a producer generates responses faster than the client consumes them, data can accumulate in the Channel's outbound buffer or in application queues. Netty provides:

- `Channel.isWritable()` to check capacity for accepting more writes based on configured thresholds;
- `channelWritabilityChanged(...)` to react when writability state changes;
- `ChannelOption.WRITE_BUFFER_WATER_MARK` to tune high/low watermarks;
- `setAutoRead(false)`/`setAutoRead(true)` or `read()` for protocols requiring controlled read throttling.

Example:

~~~java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
~~~

These numbers are **illustrative thresholds**: low 32 KiB, high 64 KiB. They do not apply to arbitrary business queues or kernel buffers, nor do they cap the server's total direct memory.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();

    // Application must provide its own producer pause/resume policy.
    updateProducerPermission(ctx.channel(), writable);

    ctx.fireChannelWritabilityChanged();
}
~~~

`updateProducerPermission` is an application function, not a Netty API. Do not keep producing unbounded responses when the channel is not writable expecting Netty to block callers. If pausing inbound reads, know **when to re-enable them**; some protocols can deadlock if messages needed for forward progress are blocked.

### 10.1. Three Scopes of Limits to Measure

| Scope | What to control |
|---|---|
| Per Channel | Pending outbound bytes, queues, slow-reading clients |
| Per EventLoop | Handler duration, blocking, pending task count |
| Server-wide | Connection count, heap/direct memory, TLS, CPU, downstream |

Native epoll/kqueue does not eliminate these limits. Changing the transport does not fix reference-counting bugs or unbounded queues.

## 11. EmbeddedChannel: Proving Outbound Goes from Tail to Head

`EmbeddedChannel` runs handlers and places outbound messages into a test queue without opening TCP sockets. This is the easiest way to observe handler traversal order.

### 11.1. Testing Three Outbound Handlers

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class OutboundOrderTest {
    private static final class Trace extends ChannelOutboundHandlerAdapter {
        private final String name;
        private final List<String> visits;

        Trace(String name, List<String> visits) {
            this.name = name;
            this.visits = visits;
        }

        @Override
        public void write(
                ChannelHandlerContext ctx,
                Object msg,
                ChannelPromise promise) {
            visits.add(name);
            ctx.write(msg, promise);
        }
    }

    @Test
    void outboundFromTailVisitsCThenBThenA() {
        List<String> visits = new ArrayList<>();
        EmbeddedChannel channel = new EmbeddedChannel(
            new Trace("A", visits),
            new Trace("B", visits),
            new Trace("C", visits)
        );

        try {
            assertTrue(channel.writeOutbound(
                Unpooled.wrappedBuffer(new byte[] {1, 2, 3})
            ));

            assertEquals(List.of("C", "B", "A"), visits);

            ByteBuf actual = channel.readOutbound();
            try {
                assertEquals(3, actual.readableBytes());
            } finally {
                actual.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Even though the pipeline registers A, B, C, when calling `writeOutbound(...)` from the tail, the outbound handlers record the order **C, B, A**. `readOutbound()` transfers buffer ownership to the test, so `release()` is required in `finally`.

### 11.2. Testing the Order of StringEncoder and LengthFieldPrepender

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class LengthPrefixOutboundTest {
    @Test
    void stringIsEncodedBeforeLengthIsPrepended() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldPrepender(4),
            new StringEncoder(StandardCharsets.UTF_8)
        );

        try {
            assertTrue(channel.writeOutbound("netty"));

            // Netty 4.1.x may emit the prefix and payload
            // as two separate outbound ByteBufs.
            ByteBuf header = channel.readOutbound();
            ByteBuf payload = channel.readOutbound();

            try {
                assertEquals(5, header.readInt());
                assertEquals(
                    "netty",
                    payload.toString(StandardCharsets.UTF_8)
                );
            } finally {
                header.release();
                payload.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The test verifies that the String becomes a 5-byte payload and the 4-byte header carries length 5. Do not assert that header and payload must reside in **one ByteBuf** or **one TCP packet**; framing is a **logical byte-stream** convention.

### 11.3. Context Call-Site Test Exercise

Create the pipeline:

~~~text
HEAD → A(outbound) → B(outbound) → BUSINESS(inbound) → C(outbound) → TAIL
~~~

If BUSINESS calls `ctx.writeAndFlush(msg)`, A/B are visited and C is skipped. If it calls `ctx.channel().writeAndFlush(msg)`, traversal from tail visits C, B, A (and BUSINESS if it also supports outbound). Extend the test in Section 11.1 with an inbound handler at the BUSINESS position to verify this; pay attention to message ownership when crossing from inbound to outbound.

## 12. Diagnosing Common Errors

| Symptom | Possible design error | Fix |
|---|---|---|
| Client receives payload without length-prefix | Prepender on the wrong side relative to StringEncoder | Place prepender closer to head than StringEncoder |
| Outbound handler is never invoked | Handler sits after the context creating the write | Check `ctx.write` vs. `channel.write` |
| Message type rejected by transport | Missing appropriate encoder or encoder skipped | Trace String/POJO → ByteBuf |
| Write future never completes | Handler intercepts `write` without forwarding/failing promise | Forward or complete explicitly |
| Client does not see response immediately | `write` missing `flush` | Flush per batch/deadline |
| ByteBuf released too early | Releasing buffer after handing it off | Manage ownership and retain properly |
| Direct memory grows | Leak, pending writes, or unbounded queues | Check releases, quotas, watermarks |
| TLS does not work properly | `SslHandler` bypassed by context write | Place TLS near head, test handshake |
| Future succeeds but client did not confirm | Confusing write completion with business ACK | Add application-level ACK |
| EventLoop lag | Encoder, logger, or handler uses blocking I/O | Offload, reduce logs, measure callback duration |
| EmbeddedChannel passes but socket fails | Transport/TLS and real environment not tested | Add integration tests |

When debugging, prioritize identifying: **outbound call site**, pipeline order, handler types, message types at each encoder, future results, and actual wire bytes. Do not add synchronous logging of every payload on the EventLoop to investigate because logging itself can become the cause of slowdowns.

### 12.1. Modifying the Pipeline at Runtime

`ChannelPipeline.addFirst/addLast/addBefore/addAfter/remove` can change handler order. However, inserting an encoder after business when business calls `ctx.writeAndFlush(...)` may prevent that encoder from participating in the outbound path. Also, a stateful handler should not be reused across channels unless `@Sharable`/thread-safety is explicitly designed. Configure the pipeline properly in `ChannelInitializer` and test the outbound path before opening real traffic.

## 13. Practice Exercises

### Exercise 1 — Tracing Two Call Paths

Pipeline:

~~~text
HEAD → A(outbound) → B(inbound) → C(outbound)
     → D(duplex) → E(inbound business) → TAIL
~~~

List the outbound handlers invoked when (a) `channel.writeAndFlush(msg)` is called from outside the pipeline and (b) `ctx.writeAndFlush(msg)` is called from E. Explain why B is skipped, and the difference if D is placed after E.

### Exercise 2 — Fixing Misordered Encoders

Given:

~~~java
p.addLast(new StringEncoder(StandardCharsets.UTF_8));
p.addLast(new LengthFieldPrepender(4));
p.addLast(new MyBusinessHandler());
~~~

The business handler writes a String using `ctx.writeAndFlush`. Predict which frame component is missing, fix the registration order, and write an `EmbeddedChannel` test for payload `"hello"`.

### Exercise 3 — Comparing Flush Strategies

A gateway sends 100 small responses. Compare calling `writeAndFlush` 100 times versus calling `write` 100 times followed by one `flush`. State latency, throughput, and pending-byte trade-offs; propose a batching policy bounded by message count, bytes, and deadline.

### Exercise 4 — Ownership

A handler allocates a `ByteBuf`, calls `ctx.writeAndFlush(buf)`, and then calls `buf.release()`. Explain why that is wrong and fix it by (a) transferring ownership, and (b) keeping a separate reference with `retainedDuplicate()` and releasing at the right time. Mention how to handle future failure.

### Exercise 5 — TLS Protection

A pipeline places `SslHandler` after business while business calls `ctx.writeAndFlush("secret")`. Trace the event and propose the right positions for TLS, framing, encoder, and decoder. Write test criteria for the handshake and the secret-data write path.

### Exercise 6 — Socket Integration Test

Starting from `OutboundEchoServer`, write a TCP client that sends length-prefixed frames `"a"` and `"b"`, optionally splitting headers across multiple writes. The client must re-parse the length-prefix and not assume each read equals one message. Run with normal connections, oversized frames, and a slow-reading client; properly close Channels, EventLoopGroups, and buffers after the test.

## 14. Checklist and Conclusion

- [ ] Understand that outbound consists of operations `write/flush/connect/close/read` and travels from **tail to head**.
- [ ] Distinguish the starting point of `Channel.writeAndFlush` and `ChannelHandlerContext.writeAndFlush`.
- [ ] Place required encoders **before business** if business calls `ctx.writeAndFlush`.
- [ ] Follow the proper order: application → encoder → framing → TLS → transport.
- [ ] Outbound handlers forward `write/flush` or implement full promise/ownership completion policies.
- [ ] Understand that write differs from flush and future success differs from an application ACK.
- [ ] Never synchronously wait on a future on the I/O EventLoop.
- [ ] Do not release a `ByteBuf` after handing it off to Netty; have a clear contract for retained buffers.
- [ ] Have backpressure, watermarks, queue limits, and slow-client policies.
- [ ] Test handler ordering with `EmbeddedChannel` and test real TCP/TLS when needed.

**Conclusion:** **Outbound travels from tail to head**, while calls through **`ChannelHandlerContext` travel toward head starting before the current context**. These two rules determine which encoders run and the order of data transformations. Combining them with `write/flush`, `ChannelFuture`, `ByteBuf` ownership, backpressure, and TLS enables Netty applications to send protocol-compliant responses, avoid buffer errors, and keep the `EventLoop` unblocked.
