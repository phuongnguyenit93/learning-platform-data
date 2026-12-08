# open, registered, active, and writable States

In the **Channel and Lifecycle** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, `Channel` represents an asynchronous I/O channel: a TCP connection, a TCP listening socket, or a UDP endpoint. To write clients/servers correctly, it is necessary to distinguish four important checks: `isOpen()`, `isRegistered()`, `isActive()`, and `isWritable()`. They answer **four different questions** and cannot substitute for one another.

An open connection is not necessarily registered with an EventLoop; a registered one is not necessarily connected successfully; an active one is not necessarily safe with respect to buffering when writing more data immediately. In particular, **`isWritable()` reflects the capacity to accept outbound data under Netty's mechanism**, not a guarantee that the peer is reading fast, the socket can send immediately, or all data has reached its destination.

The goal of this lesson is to understand how states change during a Channel's lifecycle, read the corresponding callbacks, handle asynchronous results with `ChannelFuture`, design sensible backpressure, and test at the appropriate layer. This knowledge connects directly to EventLoop, ChannelPipeline, codecs, ByteBuf/reference counting, TCP/UDP, TLS, and avoiding blocking the EventLoop.

## 1. Four States Answer Four Questions

| API | Question the API answers | Should not infer |
| --- | --- | --- |
| `channel.isOpen()` | Is the Channel still in an open state in its lifecycle? | Does not prove TCP is connected or the peer is alive |
| `channel.isRegistered()` | Is the Channel currently registered with an `EventLoop`? | Does not prove the Channel is active or has data |
| `channel.isActive()` | Is the Channel active according to the **Channel/transport type** definition? | Does not prove there are requests, TLS handshake is complete, or the peer is reading |
| `channel.isWritable()` | Is the Channel currently considered by Netty able to accept more outbound data under the writability mechanism? | Does not prove there is no backpressure, no network error, or that writes have reached the peer |

A way to remember:

- **Open** is the lifecycle status of the Channel.
- **Registered** is the relationship between the Channel and an EventLoop.
- **Active** is the I/O operational state at the Channel level, with meaning depending on socket type.
- **Writable** is Netty's **outbound write** throttling signal.

The four properties are queried by separate methods because they reflect different state axes. There is no invariant condition chain "open -> registered -> active -> writable" that every Channel at every point in time must follow.

```java
Channel ch = ctx.channel();

boolean open       = ch.isOpen();
boolean registered = ch.isRegistered();
boolean active     = ch.isActive();
boolean writable   = ch.isWritable();
```

The snippet above can be placed inside a handler for observation. `ctx` is the handler's `ChannelHandlerContext`, not a global socket. Recorded values are a **snapshot at the moment of the call**; states may change in subsequent processing steps.

## 2. `isOpen()` — Channel Has Not Been Closed

`isOpen()` indicates whether the Channel is still open in Netty's lifecycle model. For a TCP socket, a newly created Channel can be **open but not yet connected**. Conversely, once close completes, the Channel is no longer open and cannot be used as a live connection.

Client example:

```java
SocketChannel channel = new NioSocketChannel();
System.out.println(channel.isOpen());   // Typically true.
System.out.println(channel.isActive()); // Not connected yet: false.
```

This is an illustrative example; in practice, do not create and abandon a Channel without registering or closing it. When using `Bootstrap.connect(...)`, Netty handles creation/registration/connection, and appropriate close/group-shutdown logic must be present.

**Open does not guarantee the remote side is alive.** The peer might have just lost connectivity, error detection might not have finished, or TCP might be waiting for a timeout. Therefore, the application still needs to handle `channelInactive()`, `exceptionCaught()`, idle/read deadlines, heartbeats, or application-level acknowledgments depending on the protocol.

### 2.1. When Closing: `close()` and `closeFuture()`

`Channel.close()` initiates an asynchronous close operation and returns a `ChannelFuture`. When you need to perform work **after closing finishes**, use a listener or observe `closeFuture()`:

```java
Channel channel = ctx.channel();

channel.close().addListener(future -> {
    if (!future.isSuccess()) {
        System.err.println("Close error: " + future.cause());
    }
});

channel.closeFuture().addListener(future -> {
    // Record that the Channel has finished closing.
    System.out.println("Channel closed: " + channel.id());
});
```

Do not call `sync()` or `await()` inside an EventLoop handler to wait on an operation that the same EventLoop needs to process. In demonstration apps, `server.closeFuture().sync()` can be used **on the main thread**, outside I/O callbacks.

## 3. `isRegistered()` — Channel Belongs to an EventLoop

`isRegistered()` indicates whether the Channel has been registered with an EventLoop. After registration, `channel.eventLoop()` identifies the EventLoop managing I/O and tasks for that Channel. One EventLoop normally serves **multiple Channels**; do not spawn a dedicated thread per connection.

```mermaid
flowchart TB
    GROUP["EventLoopGroup"] --> LOOP1["EventLoop A"]
    GROUP --> LOOP2["EventLoop B"]
    LOOP1 --> CH1["Channel 1: registered"]
    LOOP1 --> CH2["Channel 2: registered"]
    LOOP2 --> CH3["Channel 3: registered"]
    CH1 --> PIPE1["Pipeline 1"]
    CH2 --> PIPE2["Pipeline 2"]
    CH3 --> PIPE3["Pipeline 3"]
```

When a Channel registers successfully, Netty emits the inbound `channelRegistered(...)` event. When it is deregistered, `channelUnregistered(...)` may appear. These two callbacks speak to **registration**, not directly to TCP connect/disconnect.

A Channel that is **registered but not yet active** is a normal situation, for example a client in the middle of connecting or a socket registered before binding. Furthermore, an OS-accepted TCP child Channel can appear socket-active before registration onto the worker EventLoop completes. Thus, registered and active must not be treated as flags that are always equal.

### 3.1. Do Not Blindly Access the EventLoop of an Unregistered Channel

`channel.eventLoop()` should only be used when the Channel has a valid EventLoop. In code building a bootstrap or manually creating a Channel, registration may not be complete yet. Typically, configuration inside `ChannelInitializer` and appropriate pipeline callbacks provide the EventLoop context; check lifecycle state before accessing executor-bound data.

```java
@Override
public void channelRegistered(ChannelHandlerContext ctx) {
    System.out.println("Registered on: "
        + ctx.channel().eventLoop());
    ctx.fireChannelRegistered();
}
```

If a handler handles the event itself, forward it using `ctx.fireChannelRegistered()` when downstream handlers in the pipeline still need to receive it. Swallowing lifecycle events can prevent other handlers from seeing expected callbacks.

### 3.2. Registered Does Not Mean Only One Thread Accesses the Channel

Default pipeline callbacks typically run on the registered EventLoop, but application code may call `channel.writeAndFlush(...)` from another thread. Moreover, a handler assigned a `DefaultEventExecutorGroup` may execute callbacks on an executor different from `channel.eventLoop()`. Mutable state owned by the application still needs thread confinement or appropriate synchronization.

## 4. `isActive()` — Operational Status Depends on Channel Type

The meaning of active depends on the transport and Channel implementation:

| Channel Type | When is it typically active? | What to distinguish |
| --- | --- | --- |
| **TCP client** (`NioSocketChannel`) | TCP connection is established successfully | Before connect completes, it may be open/registered but not active |
| **Accepted TCP child** (`NioSocketChannel`) | Socket is connected to the client and remains active | May be active at the socket level before registration finishes |
| **TCP server** (`NioServerSocketChannel`) | Server socket is bound and listening | Active here **does not mean** any client or request is present |
| **UDP** (`NioDatagramChannel`) | Datagram socket is bound per Channel definition | Active **does not mean** a TCP connection exists; UDP can receive datagrams from multiple senders |

Netty fires the `channelActive(...)` event when a Channel transitions to the active state in its lifecycle. `channelInactive(...)` reports that the Channel is no longer active. **Do not equate these two events with a request arriving/finishing**: over TCP keep-alive, one connection can serve many requests within a single active span.

### 4.1. TCP Active Does Not Mean TLS Handshake Succeeded

With a TLS server, `channelActive()` can arrive when the TCP socket is already active while the TLS handshake has not yet completed. Monitor the separate TLS event (for example `SslHandshakeCompletionEvent` from `SslHandler`) before allowing business steps that require a cryptographically authenticated connection.

Similarly, TCP active does not prove a user is logged in, application data is valid, or the peer has read a single byte. Those states belong to higher-level protocol/application layers.

### 4.2. Accounting for Half-Closure

In TCP, one side can close its send direction while still receiving on the other direction depending on half-closure configuration and socket behavior. Callbacks such as `ChannelInputShutdownEvent` may be involved when half-closure is enabled. Therefore, do not use `isActive()` alone as "both directions are transmitting normally" across all protocols. Application design must clearly specify policies for handling EOF, peer shutdown, timeouts, and full closing.

## 5. `isWritable()` — Outbound Acceptance Capacity and Backpressure

`Channel.isWritable()` is a **writability signal at the Netty Channel level**. In Netty 4.x, the write buffer mechanism and writability bits used by the framework/handlers can transition it from `true` to `false` and back to `true`. This is an important signal to avoid pushing more data into a connection whose receiver is processing too slowly.

**Writability is not a check that the OS socket is always ready to write immediately.** A Channel can be active while `isWritable() == false` because the outbound buffer has exceeded its threshold; conversely, `isWritable() == true` does not prove all data has been sent or processed by the peer.

### 5.1. High/Low Watermarks and Hysteresis

For the outbound write buffer, there are two common thresholds:

- **High watermark:** when pending bytes rise above the high threshold, the Channel can become *unwritable*.
- **Low watermark:** when pending bytes drop below the low threshold, the Channel can return to *writable*.
- **Deadband in between:** using two distinct thresholds prevents writable state from oscillating rapidly around a single threshold.

```text
Pending outbound bytes
   ^
   |          exceeds HIGH ──> isWritable() = false
   |              _________
   |             /         \
HIGH ------------+---------\-----------------
   |                        \
   |                         \   continues dropping
LOW  --------------------------+--------------
   |                            drops below LOW
   |                      isWritable() = true
   +-----------------------------------------> time
```

This is a conceptual diagram. Exact byte values, pending byte accounting, threshold transition conditions, and other writability causes depend on implementation/configuration. Depending on the mechanism, a Channel can also change state via **user-defined writability**, so do not reduce every `channelWritabilityChanged()` event to a single byte threshold.

Example configuration per TCP child in `ServerBootstrap`:

```java
.childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(8 * 1024, 16 * 1024))
```

`WriteBufferWaterMark` takes `low` then `high`. This is an illustrative configuration making it easy to observe in a test environment; it is **not** a recommended optimal setting for every production workload. Real sizing/budgets must also consider message length, allocator, write frequency, connection count, and peer capacity.

### 5.2. The `channelWritabilityChanged()` Callback

When Netty changes writability, the pipeline can receive an inbound event:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();
    System.out.println("writable=" + writable);
    ctx.fireChannelWritabilityChanged();
}
```

Do not treat this callback as an "ACK" from the peer. It is primarily useful for **throttling the rate of data generation/sending** in the application.

You can additionally observe:

```java
long bytesBeforeUnwritable = channel.bytesBeforeUnwritable();
long bytesBeforeWritable   = channel.bytesBeforeWritable();
```

These two APIs return information related to the Channel's writability thresholds, not the total bytes TCP-acknowledged at the remote side. Do not use them as the sole measure of network speed or actual data delivered to the peer.

### 5.3. Writability and Readability Are Two Separate Axes

`isWritable()` concerns **outbound**; `channel.config().isAutoRead()`/`setAutoRead(...)` concerns whether the application lets Netty **automatically read inbound**.

Under outbound pressure, a simple strategy may pause reading input to avoid continuing to generate more responses. However, disabling auto-read **does not free** the write buffer on its own, does not guarantee the remote stops sending immediately, and does not replace application-wide queue/buffer limits. There must be a path to **re-enable** reading when capacity recovers, or to close the connection per policy when recovery is impossible.

If multiple components control auto-read (e.g., request quota, TLS flow control, rate limiting), one handler unilaterally calling `setAutoRead(true)` can break another handler's policy. When production has multiple pause reasons, a centralized pause-reason coordinator or clear ownership mechanism is needed.

## 6. Typical Lifecycle: TCP Client/Server

The four flags should not be seen as four mutually exclusive states. A Channel can simultaneously be open, registered, active, and writable; writable can toggle on and off multiple times while the Channel remains active.

```mermaid
flowchart TD
    NEW["Created<br/>usually open=true, registered=false, active=false"] --> REG["Registered with EventLoop<br/>registered=true"]
    REG --> ACT["Bind/connect complete<br/>active=true"]
    ACT --> WRITE["Transferring data<br/>writable true/false under pressure"]
    WRITE --> WRITE
    WRITE --> INACT["Connection stops being active<br/>channelInactive"]
    INACT --> UNREG["Deregistered<br/>channelUnregistered"]
    UNREG --> CLOSE["Close complete<br/>isOpen=false"]
```

The diagram shows a **common path**, not a mandatory sequence for every Channel type. For an accepted TCP child, the socket can be active before being registered by a worker. When closing, the internal order between marking open, inactive, and deregistering depends on the implementation; there can be a brief moment when the Channel is no longer open while still finishing deregistration. What matters is reading the **appropriate callbacks and Futures**, rather than assuming a strict execution order across all threads.

### 6.1. Table of Example Value Combinations

| Situation | Open | Registered | Active | Writable |
| --- | --- | --- | --- | --- |
| Newly created client socket, not connected | Typically true | Typically false | False | Do not use to conclude ready to send |
| TCP client registered, connect not yet succeeded | True | True | False | Not a signal that connect succeeded |
| TCP client connected, outbound not overloaded | True | True | True | Typically true |
| TCP connection active, write buffer overloaded | True | True | True | False |
| TCP server bound/listening, no clients yet | True | True | True | Says nothing about child request capacity |
| Accepted TCP child before worker registration completes | May be true | May be false | May be true | Do not use instead of checking registration |
| Channel completely closed | False | Typically false | False | No longer meaningful for deciding to send new messages |

The table lists only **common valid cases**, not every intermediate state observable across threads. `isWritable` is intentionally left unfixed in several rows because it should not substitute for `isActive`/`connectFuture`.

### 6.2. Which Callback Corresponds to Which Change?

| Change | Callback / observation point | Typical handling |
| --- | --- | --- |
| Channel is registered | `channelRegistered()` | Record EventLoop, set up lifecycle-scoped state if needed |
| Channel becomes active | `channelActive()` | Start session, timers, notify session ready at TCP layer |
| Channel has inbound data | `channelRead()` / `channelReadComplete()` | Decode frames, process, manage ByteBuf ownership |
| Writability changes | `channelWritabilityChanged()` | Throttle/resume outbound production, handle backpressure |
| Channel is no longer active | `channelInactive()` | Cancel timers, mark session closed, fail/release pending work |
| Channel is no longer registered | `channelUnregistered()` | Clean up registration-scoped state if needed |
| Bind/connect/write/close finishes | `ChannelFuture.addListener(...)` | Handle success/failure of the specific operation |

`channelReadComplete()` does not mean an application request is complete; that depends on framing/codecs. `writeAndFlush(...)` returns a Future reporting the write result at the Netty layer, **not** that the peer has successfully processed the data.

## 7. Netty Practice Example: Observing the Four States

The following example uses **Netty 4.x with Java NIO**, opening a TCP server at `127.0.0.1:9092` and echoing each line of text. It prints the four flags in lifecycle callbacks and the writability callback. When pending outbound data grows too high, the handler demonstrates how to **pause its own auto-read** and re-enable it upon recovery.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ChannelStateServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(8 * 1024, 16 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("framing",
                                new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("state", new StateHandler());
                    }
                })
                .bind("127.0.0.1", 9092)
                .sync() // Wait only on the main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9092");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class StateHandler
            extends SimpleChannelInboundHandler<String> {
        private boolean pausedByWritability;

        @Override
        public void channelRegistered(ChannelHandlerContext ctx) {
            trace("REGISTERED", ctx);
            ctx.fireChannelRegistered();
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            trace("ACTIVE", ctx);
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {
            trace("READ", ctx);
            ctx.writeAndFlush("echo: " + message + "\n")
                .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
        }

        @Override
        public void channelWritabilityChanged(ChannelHandlerContext ctx) {
            Channel ch = ctx.channel();

            // This handler owns pausing reads in this isolated
            // example, without coordinating multiple pause reasons.
            if (!ch.isWritable() && !pausedByWritability
                    && ch.config().isAutoRead()) {
                pausedByWritability = true;
                ch.config().setAutoRead(false);
            } else if (ch.isWritable() && pausedByWritability) {
                pausedByWritability = false;
                ch.config().setAutoRead(true);
            }

            trace("WRITABILITY", ctx);
            ctx.fireChannelWritabilityChanged();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            trace("INACTIVE", ctx);
            ctx.fireChannelInactive();
        }

        @Override
        public void channelUnregistered(ChannelHandlerContext ctx) {
            trace("UNREGISTERED", ctx);
            ctx.fireChannelUnregistered();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Connection error: " + cause);
            ctx.close();
        }

        private static void trace(
                String label, ChannelHandlerContext ctx) {
            Channel ch = ctx.channel();
            System.out.printf(
                "%-13s id=%s open=%s registered=%s active=%s "
                    + "writable=%s thread=%s%n",
                label,
                ch.id().asShortText(),
                ch.isOpen(),
                ch.isRegistered(),
                ch.isActive(),
                ch.isWritable(),
                Thread.currentThread().getName());
        }
    }
}
```

### 7.1. Running and Understanding the Output

If the environment has `nc`:

```bash
nc 127.0.0.1 9092
hello
second line
```

The client receives:

```text
echo: hello
echo: second line
```

In the server logs, a sequence that **may** be seen is `REGISTERED` -> `ACTIVE` -> `READ` -> `INACTIVE` -> `UNREGISTERED`. Results must be read per Channel ID because different connections may be interleaved across multiple worker EventLoops. Do not expect all callbacks to always follow the exact same log sequence regardless of close cause and transport.

**Why might the `WRITABILITY` callback not appear yet?** With a fast-reading client and tiny echo lines, pending outbound bytes may never exceed the watermark. `isWritable()` usually stays `true` throughout a normal session. To observe backpressure, use a **controlled test** with a very slow-reading peer and sufficient outbound volume, while imposing a load limit to avoid overflowing memory.

**Note on demo code:** `System.out.printf` is used for observation in the lesson; excessive synchronous logging on the EventLoop can also cause slowdowns. In production, use appropriate logging/metrics and avoid logging every byte/callback at high throughput.

### 7.2. Why Is `autoRead` Only Part of the Solution?

When a handler turns off `autoRead`, the Channel stops automatically requesting inbound reads, but the peer can still send into TCP/kernel buffers until network-level flow control takes effect. A production application also needs limits on in-flight requests, queues, byte buffers, send rates, and deadlines. If other handlers also need to pause reads, pause reasons should be managed centrally.

## 8. Writing Data When Active/Writable: The Right Understanding

A seemingly intuitive piece of code:

```java
if (channel.isOpen()
        && channel.isRegistered()
        && channel.isActive()
        && channel.isWritable()) {
    channel.writeAndFlush(message);
}
```

However, this is **not an absolute guarantee that the write will succeed**:

- State values can change between the check and the operation.
- `isWritable() == false` does not necessarily mean every `write(...)` is rejected; Netty may still accept more writes, increasing buffer accumulation and latency risk. The application should **throttle the producer** instead of queueing indefinitely.
- `isWritable() == true` does not guarantee the peer received it, the socket has no error, or the outbound buffer will not grow rapidly immediately afterward.
- After `writeAndFlush`, you must observe the `ChannelFuture` for the Netty-layer result, or design a separate acknowledgment if business confirmation is required.

```java
ChannelFuture future = ctx.writeAndFlush("payload\n");
future.addListener(result -> {
    if (!result.isSuccess()) {
        System.err.println("Write failed: " + result.cause());
        result.channel().close();
    }
});
```

`ChannelFuture` is an asynchronous completion mechanism, whereas `isWritable()` is a **flow control** signal. The two concepts serve different purposes.

### 8.1. `write` Differs from `flush`

`channel.write(message)` generally puts the message into the pending outbound path; `flush()` requests pushing already-written data through the pipeline/transport as current capacity allows. `writeAndFlush(message)` combines both steps for that message. **Flush does not mean the remote application has read and processed it.**

Holding data too long in the queue without flushing, continuously generating large frames, or sending many messages while a peer reads slowly can all increase pending bytes. Thus, choose a controlled batching/flush policy alongside writability handling rather than naively calling `flush()` after every byte.

## 9. Interactions with ByteBuf, TLS, and EventLoop

### 9.1. ByteBuf Ownership Is Independent of Channel State

If a handler receives a `ByteBuf` via `SimpleChannelInboundHandler<ByteBuf>`, the inbound buffer may be automatically released after `channelRead0`. If the data must be kept for asynchronous processing, copy it or retain an extra reference with `retain()`/`retainedDuplicate()` and then `release()` the right number of times across completion/error/cancellation paths.

Do not use `channel.isActive() == true` as an excuse to continue accessing an already-released `ByteBuf`, and do not conclude that closing a channel automatically releases every buffer the application retains outside the pipeline. Message ownership and lifecycle must be designed explicitly.

### 9.2. TLS State Sits on Top of the TCP Channel

A TCP `Channel` can be active while the TLS handshake has not finished, or TLS may fail after the TCP connection was previously active. When using `SslHandler`, monitor `SslHandshakeCompletionEvent` and related errors to determine transport security status instead of substituting the four Channel flags.

### 9.3. Do Not Block the EventLoop Waiting for State Changes

Strictly avoid patterns like:

```java
// WRONG inside channelRead/channelActive on the EventLoop:
while (!ctx.channel().isWritable()) {
    Thread.sleep(10);
}
```

If the EventLoop is blocked by a wait loop, it may be unable to run the write/timer events needed to drain the buffer and restore writability. Instead, use `channelWritabilityChanged()`, producer throttling, queue management, and asynchronous callbacks.

The same applies to `future.sync()`/`await()`, blocking JDBC, and long CPU processing on the EventLoop.

## 10. Testing and Observing States at the Right Layer

### 10.1. What Is `EmbeddedChannel` Used to Test?

`EmbeddedChannel` lets you simulate a pipeline, push inbound/outbound messages, and test handler logic without opening a real OS socket:

```java
import io.netty.channel.embedded.EmbeddedChannel;

EmbeddedChannel channel = new EmbeddedChannel(
    new MyInboundHandler()
);

try {
    // channel.writeInbound(...) to trigger the handler,
    // channel.readOutbound() to inspect messages,
    // channel.runPendingTasks() when scheduled tasks exist.
} finally {
    channel.finishAndReleaseAll();
}
```

This is a **test guidance snippet**; you must define `MyInboundHandler`, messages, assertions, and reference-counting handling to make a standalone test.

`EmbeddedChannel` is useful for verifying that a handler reacts to `channelInactive`, cancels timers, or reduces sending when receiving simulated writability events. However, it **does not replace** a real TCP socket for proving connect/EOF, kernel send buffers, network consumption rates, TLS handshakes with a peer, or native OS transports.

### 10.2. Integration Testing with Real TCP

An integration test should use `ServerBootstrap` and `Bootstrap`/Java sockets on loopback; to avoid port conflicts during automated tests, bind port `0` and retrieve the server's actual address. Test scenarios:

1. **Newly created/registered:** record open/registered/active values before and after connect, comparing with callbacks.
2. **Successful connection:** `connectFuture.isSuccess()` and active state of child/client.
3. **Proactive close:** call `close()`, await the close future outside the EventLoop, and observe `channelInactive` and `channelUnregistered`.
4. **Abnormal peer close:** close from the client side and verify the server receives inactive/exception appropriately.
5. **Slow-reading peer:** create outbound pressure within safe bounds, record `channelWritabilityChanged` and recovery.
6. **TLS:** verify `SslHandshakeCompletionEvent` success/failure separately from `channelActive`.
7. **ByteBuf leaks:** enable appropriate leak detection in the test environment and verify cancellation/error paths release buffers.

**Note:** do not write a test asserting that `channel.isWritable()` always becomes `false` after exactly N bytes sent over a socket, because OS send buffers, flush scheduling, message size, and write watermarks determine the outcome. To precisely test handler backpressure logic, simulate writability signals at the unit level and separate integration tests for real behavior.

### 10.3. Troubleshooting via the Four Flags

| Symptom | States to inspect | Next investigation |
| --- | --- | --- |
| TCP client cannot send requests | `isOpen`, `isRegistered`, `isActive`, connect future | DNS/address, firewall, timeout, connect failure, early close |
| Server is listening but not handling clients | Parent active, child registered/active, child pipeline | Accept, worker registration, handler/codec, exception logs |
| Outbound data accumulates | `isWritable`, write buffer, Future failures | Slow-reading peer, quota, flush policy, memory pressure |
| Handler receives no read events | `isActive`, `isRegistered`, `isAutoRead` | autoRead turned off and not re-enabled, codec waiting for full frame |
| TLS unusable despite TCP active | TCP active and TLS handshake result | Cert/trust/hostname/protocol, SslHandler ordering |
| Memory leak after Channel closes | Channel close future and buffer ownership | Pending tasks, retained ByteBufs, queues, close/cancel cleanup |
| Task fails after Channel closes | `closeFuture` and executor lifecycle | Task cancellation, active checks, rejected execution handling |

## 11. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`isOpen()` means the TCP connection is established" | A socket can be open before connect/bind |
| "`isRegistered()` means the client has sent a request" | Only indicates the Channel-EventLoop relationship |
| "`isActive()` means the peer is healthy and TLS handshake succeeded" | Only indicates active at the Channel layer; liveness/TLS need separate checks |
| "`isWritable()` means the OS socket can send everything immediately" | Reports writability under Netty's outbound mechanism |
| "When `isWritable()` is false you can never call write" | It is a signal to throttle; further writes may accumulate buffers, requiring clear policy |
| "`AUTO_READ=false` makes the peer stop sending immediately" | Only controls Netty automatic reads; TCP/kernel still has buffers |
| "Every Channel must be registered before becoming active" | An accepted child may be socket-active before registration finishes |
| "`writeAndFlush()` succeeding means the peer application processed the message" | The Future only reports the Netty-layer I/O operation result |
| "Closing a Channel cancels all timers and ByteBufs held by the app" | The application must manage tasks, buffer ownership, and cleanup |
| "Using sleep to wait for writable is a backpressure solution" | Blocking the EventLoop can delay recovery itself |
| "`channelInactive` and `channelUnregistered` are the same event" | One refers to active state, the other to registration |

## 12. Practice Exercises

**Exercise 1 — Trace State Logs.** Run `ChannelStateServer`. Open a TCP client, send two lines, and close the connection. Record `open/registered/active/writable` in each callback for the same Channel ID. Why does the active state of the parent ServerChannel not require any client?

**Exercise 2 — Connect Failure.** Write a Netty client connecting to a port with no listening server. Use `ChannelFuture.addListener` to report errors. Observe states before connect and after connect failure, without assuming a rigid callback sequence across every OS.

**Exercise 3 — Backpressure.** In a loopback test, make the peer read slowly and send many responses within a safe cap. Record `isWritable()`, `bytesBeforeWritable()`, and `channelWritabilityChanged()` occurrences. Why are these values not the number of TCP bytes acknowledged by the peer?

**Exercise 4 — Avoid autoRead Conflicts.** Add a pause mechanism due to request quota. Design a list of read-pause reasons so that writability recovery does not automatically enable autoRead while the quota is still exhausted. This exercise is important when multiple handlers manage flow control together.

**Exercise 5 — TLS.** Add `SslHandler` to the accepted child Channel pipeline. Log `channelActive` and `SslHandshakeCompletionEvent`. Explain why the two events do not necessarily occur at the same time.

**Exercise 6 — Cancel Work.** Schedule a heartbeat with `ctx.executor().scheduleAtFixedRate` and cancel the Future on `channelInactive`. Measure heartbeats after the Channel closes and handle error/cancellation paths.

**Exercise 7 — Buffer Lifecycle.** Write a handler that retains a `ByteBuf` across a later-running task. Compare `copy()` with `retain()`/`release()`; use `EmbeddedChannel.finishAndReleaseAll()` and leak detection to verify there are no leaks/double-releases.

### Self-Check Questions

1. When can a Channel with `open=true, registered=true, active=false` exist?
2. Why can an accepted TCP child be active before being registered?
3. When a server `NioServerSocketChannel` is active, can you conclude a new client is already present?
4. How does `isWritable()` differ from the peer's real-time capacity to receive data?
5. Why should watermarks have both high and low thresholds?
6. Why should you not use `while (!isWritable()) sleep(...)` inside an EventLoop?
7. Does `channelInactive()` replace `channelUnregistered()`?
8. Which event must be monitored to confirm a successful TLS handshake?
9. Why is the `ChannelFuture` of `writeAndFlush` not equivalent to an application ACK?
10. Who is responsible for releasing a buffer held inside a scheduled task when the Channel closes?

Key takeaway: **open speaks to lifecycle**, **registered speaks to EventLoop**, **active speaks to Channel state per transport**, and **writable speaks to outbound flow control in Netty**. Clearly distinguishing these four axes lets you handle lifecycles, TCP/UDP connections, TLS, backpressure, and cleanup without relying on false assumptions.

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 API — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html)
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html)
- [Netty 4.1 API — ChannelOption](https://netty.io/4.1/api/io/netty/channel/ChannelOption.html)
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
