# `option` and `childOption` by Channel Scope

## 1. The Problem: Both Are ChannelOptions, but Which Channel Do They Configure?

When bootstrapping a TCP server in Netty, two calls look almost identical:

```java
serverBootstrap.option(ChannelOption.SO_BACKLOG, 256);
serverBootstrap.childOption(ChannelOption.TCP_NODELAY, true);
```

Why are there two methods? Because a TCP server has **two Channel types with distinct roles**:

- The **Parent Channel** is the listening channel, usually `NioServerSocketChannel`. It binds an address/port and accepts incoming connections.
- A **Child Channel** is an accepted TCP connection, usually `NioSocketChannel`. It reads/writes application data and owns a `ChannelPipeline` serving that individual client.

`ServerBootstrap.option(...)` configures the **parent listening Channel**. `ServerBootstrap.childOption(...)` configures the **child Channels that will be accepted**. Meanwhile, `Bootstrap.option(...)` (without the `child` prefix) configures the **Channel created by Bootstrap**, such as a TCP client or UDP endpoint.

This topic belongs to the **Application Bootstrap** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module: building asynchronous network clients/servers, understanding `EventLoop`, `Channel`, pipelines, codecs, TCP/UDP, managing `ByteBuf`, reference counting, backpressure, TLS, and avoiding blocking the event loop. Picking the right option scope is the first step to ensuring each connection behaves as intended and making performance measurements meaningful.

After this lesson, you should be able to distinguish parent from child, know which options apply to each channel type, understand when configuration takes effect, read configuration back from live channels, and test for scope mismatches.

## 2. Channel Tree of a TCP Server

```mermaid
flowchart TB
    B["ServerBootstrap"] --> O["option(...)"]
    B --> C["childOption(...)"]
    B --> H["handler(...)"]
    B --> CH["childHandler(...)"]
    O --> P["Parent ServerSocketChannel\nbind / listen / accept"]
    H --> P
    P --> A["accept TCP connection A"]
    P --> D["accept TCP connection B"]
    C --> A
    C --> D
    CH --> A
    CH --> D
    A --> PA["Child SocketChannel A\nread / write / Pipeline A"]
    D --> PD["Child SocketChannel B\nread / write / Pipeline B"]
```

**Conceptual execution flow:**

1. The application configures `ServerBootstrap`: parent group, child group, server channel class, options, and handlers.
2. Netty creates the **parent listening Channel** and applies `option(...)` during initialization/bind.
3. When a client arrives, the parent accepts the TCP socket and creates a **child Channel**.
4. Netty applies `childOption(...)` to the child channel, attaches `childHandler(...)`, and registers the child with the worker `EventLoopGroup`.
5. The child receives TCP bytes; decoders, encoders, and application handlers execute inside the child channel's pipeline.

There is not a separate parent per client. **A single listening channel normally manages accepts for many child channels**, and a single worker `EventLoop` can manage many child channels. Each child channel maintains its own socket settings, read/write state, and outbound queue.

### 2.1. Four API Pairs to Place Correctly

| API | Scope | Meaning |
| --- | --- | --- |
| `ServerBootstrap.option(option, value)` | **Parent** listening `ServerSocketChannel` | Sets options when the server channel is created/bound. |
| `ServerBootstrap.childOption(option, value)` | **Child** TCP `SocketChannel` | Initial configuration values for accepted connections. |
| `ServerBootstrap.handler(handler)` | **Parent** pipeline | Handles events related to the listening server channel when needed. |
| `ServerBootstrap.childHandler(handler)` | **Each child** pipeline | Installs framing, codecs, TLS, and business logic for each TCP connection. |

The `handler/childHandler` pair is **pipeline configuration**, whereas `option/childOption` is **ChannelConfig/socket configuration**. Both distinguish parent and child, yet perform different jobs.

## 3. Common Options by Scope

### 3.1. Options for the Parent Listening Channel

| Option | Usually Placed At | Meaning and Limits |
| --- | --- | --- |
| `ChannelOption.SO_BACKLOG` | `ServerBootstrap.option(...)` | Hints length of socket pending-accept queue. The OS may cap the effective value; **not** a limit on total connected clients. |
| `ChannelOption.SO_REUSEADDR` | `ServerBootstrap.option(...)` | Configures address reuse socket semantics per OS; commonly helpful on server restarts, does not automatically let multiple processes bind the same IP/port. |
| `ChannelOption.AUTO_READ` | Applicable to parent when intentionally controlling accept/read on the listening channel | Disabling auto-read on parent can halt accepting new connections until reads are triggered again; requires an explicit accept policy. |
| Parent transport-specific options | Depends on `ServerSocketChannelConfig` and OS | Use only when supported by the API/native transport, and verify the applied result. |

Example:

```java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 256)
    .option(ChannelOption.SO_REUSEADDR, true);
```

**Do not interpret `SO_BACKLOG = 256` as allowing only 256 concurrent connections.** Backlog pertains to the queue during connection establishment/accept, whereas total open channels depend on file descriptors, RAM, business limits, and OS settings. Full-queue behavior also depends on the kernel and TCP mechanisms.

### 3.2. Options for Connected Child SocketChannels

| Option | Usually Placed At | Meaning and Limits |
| --- | --- | --- |
| `ChannelOption.TCP_NODELAY` | `ServerBootstrap.childOption(...)` | Controls Nagle's algorithm on TCP sockets. Can reduce delay for small messages at the cost of packet count/overhead; measure against workload. |
| `ChannelOption.SO_KEEPALIVE` | `childOption(...)` | Enables OS-level TCP keepalive; does not replace heartbeats, request timeouts, or business failure detection. |
| `ChannelOption.SO_SNDBUF` | `childOption(...)` | Hints kernel socket send buffer size; OS may adjust/cap. |
| `ChannelOption.SO_RCVBUF` | `childOption(...)` | Hints kernel socket receive buffer size; not equivalent to the size of a single `ByteBuf` in a handler. |
| `ChannelOption.AUTO_READ` | `childOption(...)` | Controls whether the channel automatically triggers reads; adjustable at runtime via `channel.config().setAutoRead(...)`. |
| `ChannelOption.WRITE_BUFFER_WATER_MARK` | `childOption(...)` | High/low thresholds for pending outbound volume; for backpressure signaling, **not** a hard memory cap. |
| `ChannelOption.ALLOCATOR` | `childOption(...)` when customizing | Chooses the `ByteBufAllocator` for children; keep allocator policy consistent when benchmarking. |
| `ChannelOption.RCVBUF_ALLOCATOR` | `childOption(...)` when needed | Tunes I/O receive buffer sizing strategy, distinct from kernel `SO_RCVBUF`. |

Example:

```java
server.childOption(ChannelOption.TCP_NODELAY, true)
      .childOption(ChannelOption.SO_KEEPALIVE, true)
      .childOption(ChannelOption.AUTO_READ, true)
      .childOption(
          ChannelOption.WRITE_BUFFER_WATER_MARK,
          new WriteBufferWaterMark(64 * 1024, 256 * 1024)
      );
```

Here, the low watermark is **64 KiB** and the high watermark is **256 KiB**. When outbound pending bytes exceed the high threshold, Netty marks the child channel non-writable; when they drop below the low threshold, the channel becomes writable again. This is a **signal for the application to throttle**, not an automatic block on `writeAndFlush()` calls or application-created queues.

### 3.3. Not Every Option Is Meaningful on Every Channel

A `ServerSocketChannel` only accepts connections; it is not a TCP socket sending individual application messages. Consequently, `TCP_NODELAY` from a **child SocketChannel** makes no corresponding sense on the parent listening channel. Likewise, `SO_BACKLOG` relates solely to listening/binding and does not belong on an already-connected child channel.

Some options share common names yet vary in support across NIO, Epoll, and KQueue transports, between stream and datagram sockets, or across Netty/OS versions. For options unsupported by the current `ChannelConfig`, setting them may have no effect and Netty may log a warning depending on initialization path. **Do not rely on code compiling to conclude an option took effect.** Read back the config and test actual runtime behavior.

## 4. Scope Mistakes and How to Fix Them

### Mistake 1: Assuming `option(TCP_NODELAY)` Applies to Accepted Clients

```java
// WRONG scope: setting TCP_NODELAY on the parent listening Channel.
server.option(ChannelOption.TCP_NODELAY, true);
```

This does not guarantee `TCP_NODELAY` on accepted connections; the parent may not even support the option. Correct configuration:

```java
server.childOption(ChannelOption.TCP_NODELAY, true);
```

### Mistake 2: Putting Backlog in `childOption`

```java
// WRONG: an accepted SocketChannel is not a listening Channel.
server.childOption(ChannelOption.SO_BACKLOG, 512);
```

Fix:

```java
server.option(ChannelOption.SO_BACKLOG, 512);
```

### Mistake 3: Setting Watermark on Parent Expecting to Throttle Clients' Outbound

```java
// WRONG target: parent does not directly send application replies over child TCP.
server.option(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Fix:

```java
server.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

A parent channel's `ChannelConfig` may support certain general options, but setting them on the parent **does not automatically propagate values down to children**. Always target the object carrying the traffic you intend to regulate.

### Mistake 4: Thinking `childOption` Configures the Worker EventLoopGroup

```java
server.group(bossGroup, workerGroup)
      .childOption(ChannelOption.TCP_NODELAY, true);
```

`childOption` **does not directly configure** threads, selectors, or event loops; it configures each child `Channel` managed by the worker group. Worker thread count is chosen when creating the `EventLoopGroup`:

```java
NioEventLoopGroup bossGroup = new NioEventLoopGroup(1);
NioEventLoopGroup workerGroup = new NioEventLoopGroup(4);
```

One worker loop can handle many child channels; `TCP_NODELAY` does not spawn extra threads or increase pipeline CPU capacity.

## 5. Complete TCP Server Example with `option` and `childOption`

The program below uses familiar Netty 4.1.x APIs. It has one parent listening channel, accepts multiple TCP clients, uses line-based framing to avoid confusing a TCP read with a message, and prints back each child channel's options upon connection.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class ChannelOptionEchoServer {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup(4);

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)

                // Parent Channel only: bind/listen/accept.
                .option(ChannelOption.SO_BACKLOG, 256)
                .option(ChannelOption.SO_REUSEADDR, true)

                // Child Channels only: accepted TCP connections.
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(ChannelOption.AUTO_READ, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
                        ch.pipeline().addLast(
                            new StringDecoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(
                            new StringEncoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                public void channelActive(ChannelHandlerContext ctx) {
                                    Boolean noDelay = ctx.channel()
                                        .config()
                                        .getOption(ChannelOption.TCP_NODELAY);
                                    Boolean keepAlive = ctx.channel()
                                        .config()
                                        .getOption(ChannelOption.SO_KEEPALIVE);

                                    System.out.printf(
                                        "Child=%s, TCP_NODELAY=%s, SO_KEEPALIVE=%s%n",
                                        ctx.channel().id(), noDelay, keepAlive
                                    );
                                    ctx.fireChannelActive();
                                }

                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    // I/O EventLoop: keep fast, non-blocking.
                                    ctx.writeAndFlush("ECHO: " + line + "\n")
                                       .addListener(
                                           ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                    }
                });

            // Use sync() only on the main thread, never inside handlers.
            Channel listening = server.bind("127.0.0.1", 8080)
                                      .sync().channel();

            Integer configuredBacklog = listening.config()
                .getOption(ChannelOption.SO_BACKLOG);
            System.out.println(
                "Listening on 127.0.0.1:8080; SO_BACKLOG="
                + configuredBacklog
            );

            listening.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

**Manual verification:** start the server, open a TCP client with `nc 127.0.0.1 8080` (where netcat is available), and send a line of text. The server replies `ECHO: <line sent>`. Each client creates a child channel with its own options applied at accept. This demo binds to loopback; serving external networks requires choosing an appropriate bind address alongside security policies.

**Key takeaways from the example:**

1. `SO_BACKLOG` is set via `option(...)` because only the parent binds and listens.
2. `TCP_NODELAY`, `SO_KEEPALIVE`, and watermarks are set via `childOption(...)` because they apply directly to each client's socket and outbound writes.
3. `childHandler(...)` builds a pipeline per child, where `LineBasedFrameDecoder` waits for a line delimiter before decoding. An 8,192-byte frame limit protects against overly long messages.
4. `channelActive()` reads options from **the active accepted Channel itself**, avoiding guesswork based on bootstrap calls.
5. `StringEncoder` sits ahead of the business handler in the pipeline; when the business handler calls `ctx.writeAndFlush(String)`, outbound traverses backward through the encoder to become a `ByteBuf`.
6. `writeAndFlush()` returns a future to observe write errors. Success at the Netty layer **does not mean** the client application finished processing the reply.
7. `sync()` in `main` waits for server startup and shutdown; never make blocking waits on an `EventLoop`.
8. This demo omits TLS, authentication, connection quotas, rate limiting, idle timeouts, and comprehensive overload handling; add those per system goals.

Reading a value via `getOption(...)` confirms the Channel's state/config; for example, `SO_BACKLOG` reported from parent config **does not itself prove** the kernel's actual accept queue size equals that number. Verifying accept capacity requires testing in the deployment environment.

## 6. Comparison with `Bootstrap` for TCP Clients

`Bootstrap` is the standard API for **one TCP client connection**. It has no parent/child distinction because it neither listens nor accepts connections:

```mermaid
flowchart LR
    B["Bootstrap"] --> O["option(...)"]
    B --> H["handler(...)"]
    O --> C["Client NioSocketChannel"]
    H --> C
    C --> N["connect to server"]
    N --> P["TCP read/write pipeline"]
```

Client configuration snippet:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

// clientGroup must be shut down with shutdownGracefully() when the app stops.
NioEventLoopGroup clientGroup = new NioEventLoopGroup(1);

Bootstrap client = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
    .option(ChannelOption.TCP_NODELAY, true)
    .option(ChannelOption.SO_KEEPALIVE, true)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
            ch.pipeline().addLast(
                new StringDecoder(StandardCharsets.UTF_8));
            ch.pipeline().addLast(
                new StringEncoder(StandardCharsets.UTF_8));
            // Add application response handler.
        }
    });

// client.connect("127.0.0.1", 8080) returns a ChannelFuture.
// Use addListener(...) for async handling, never sync() on an EventLoop.
```

`CONNECT_TIMEOUT_MILLIS` is meaningful when an **outbound client channel** actively initiates a connection. Setting it in `ServerBootstrap.childOption(...)` on an accepted TCP channel does not handle slow connecting clients, since that child is already accepted. Client connect timeout is also **different** from request timeout, TCP read timeout, or TLS handshake timeout.

When creating multiple client connections from one `Bootstrap`, every channel created per `connect` receives those options. Each channel still maintains its own config and state.

## 7. Does UDP Have `childOption`?

**UDP endpoints typically use `Bootstrap`**, such as `NioDatagramChannel` with `bind(...)`. There is **no TCP accept step** spawning a new `SocketChannel` for every peer sending packets. One datagram channel can receive many `DatagramPacket`s from distinct addresses.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.ChannelHandlerContext;

NioEventLoopGroup udpGroup = new NioEventLoopGroup(1);

Bootstrap udp = new Bootstrap()
    .group(udpGroup)
    .channel(NioDatagramChannel.class)
    .option(ChannelOption.SO_RCVBUF, 256 * 1024)
    .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, DatagramPacket packet) {
            // Read packet.content() here; if passing async, copy/retain.
            // Inbound DatagramPacket is auto-released by the default handler.
        }
    });

// udp.bind(9000) returns a ChannelFuture.
// Shut down udpGroup after closing the endpoint.
```

`SO_RCVBUF` applies to the kernel socket receive buffer and may be adjusted by the OS; it does not directly cap the total data a handler retains in application memory.

UDP-specific options such as `SO_BROADCAST` only make sense if the app needs broadcast and the network/OS permits it. `SO_BACKLOG` from listening TCP sockets does not apply to UDP, and there is no `childOption` on `Bootstrap` in this model.

| Program Type | Bootstrap | Channel(s) Created | How Options Are Configured |
| --- | --- | --- | --- |
| TCP server | `ServerBootstrap` | Listening parent + multiple child TCPs | `option(...)` for parent; `childOption(...)` for children. |
| TCP client | `Bootstrap` | Client `SocketChannel` | `option(...)` for the client channel. |
| UDP receiver/sender | `Bootstrap` | One or more `DatagramChannel`s per creation | `option(...)` for each created datagram channel. |
| HTTP/WebSocket TCP server | `ServerBootstrap` | Same parent/child TCP model | Socket options via parent/child; HTTP/WebSocket protocol in child pipeline. |

## 8. When Options Take Effect and Dynamic Configuration

### 8.1. Bootstrap Settings Are Initialization Settings

Normally, you configure `ServerBootstrap` **before** calling `bind()`. Parent options are applied when creating/binding the parent channel. Whenever a new connection is accepted, Netty applies child options to that child channel.

This has clear consequences:

- Changing `server.childOption(ChannelOption.TCP_NODELAY, false)` **after the server has bound** will not instantly flip all open connections to `TCP_NODELAY=false`. Existing child Channels keep their own configs.
- Mutating a `Bootstrap` after connections already exist **is not a mechanism for bulk-updating active Channels**.
- Options tied to **bind/listen**, like backlog, generally must be set prior to bind. Changing them on the parent post-bind does not cause the kernel to expand the accept queue automatically.
- To adjust a runtime-mutable property, act on `channel.config()` of **that exact Channel** and verify the effective value.

Example adjusting a live child channel:

```java
// Run from orchestration logic on the child Channel's EventLoop.
Channel channel = ctx.channel();
channel.config().setAutoRead(false);  // Pause automatic reads.
channel.config().setAutoRead(true);   // Must have a condition to re-enable.
```

This is purely an API illustration. In real apps, never put those two lines back-to-back since they cancel each other out; enforce clear gating logic so the channel reliably resumes reading. When multiple components control `AUTO_READ`, ensure one component does not re-enable reads while another still requires pausing.

### 8.2. Reading Back Options on a Live Channel

You can inspect options via:

```java
// Parent:
Integer backlog = listeningChannel.config()
    .getOption(ChannelOption.SO_BACKLOG);

// Child (e.g., inside channelActive):
Boolean noDelay = ctx.channel().config()
    .getOption(ChannelOption.TCP_NODELAY);
WriteBufferWaterMark waterMark = ctx.channel().config()
    .getOption(ChannelOption.WRITE_BUFFER_WATER_MARK);
```

Some options may return `null` if unsupported; others are clamped or adjusted by the OS. When auditing socket policies in production, combine `ChannelConfig` inspection with OS socket/kernel observability tools rather than relying solely on bootstrap logs.

### 8.3. Do Not Assume Options Behave Identically Between NIO and Native Transports

Settings on `NioServerSocketChannel` differ from `EpollServerSocketChannel` or `KQueueServerSocketChannel` on OS-specific features. Common `ChannelOption`s work similarly, but **native-only options must be verified against the deployed transport and version**.

When benchmarking NIO vs. Epoll, keep shared options identical—such as `TCP_NODELAY`, socket buffers, watermarks, worker thread count, payload, codecs, and TLS provider. If one transport enables a native option unavailable on the other, explicitly document that as an **altered variable** rather than attributing every difference solely to the transport swap.

## 9. How Do `option` and `childOption` Relate to Backpressure?

Setting `WRITE_BUFFER_WATER_MARK` properly on the **child channel** is the starting point for handling slow-reading clients. Yet watermark thresholds alone do not throttle application data generation:

```mermaid
flowchart LR
    M["Handler generates response"] --> W["Child Channel outbound queue"]
    W --> S["TCP socket / client reads"]
    W -. "pending bytes exceed high watermark" .-> N["isWritable() = false"]
    N --> P["Slow down / pause responses / bounded queue"]
    P --> M
```

Example observing writability events in a handler:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        // Application must slow/pause the producer for this child channel.
        // Also enforce queue and in-flight request limits.
    } else {
        // Resume cleanly once outbound pressure drops.
    }
    ctx.fireChannelWritabilityChanged();
}
```

**Do not assume `isWritable()==true` allows infinite writes.** A single large message can push pending bytes past the watermark immediately; the application still needs memory caps, pending-request bounds, timeouts, and overload strategies.

`SO_SNDBUF` only tunes the kernel socket buffer, while `WRITE_BUFFER_WATER_MARK` tracks pending outbound data inside Netty. The two mechanisms live at **different layers**. Increasing `SO_SNDBUF` will not fix an unbounded application queue.

In multi-client systems, one slow-reading client can hold outbound `ByteBuf`s alive longer. Transferring buffer ownership to `writeAndFlush()` must be handled accurately: never release early while a write is pending; if retaining data to broadcast across multiple children, track exactly where each reference is released.

## 10. What Cannot Be Configured via ChannelOption Alone

`ChannelOption` mainly controls channel/transport behavior. The following requirements demand other mechanisms:

| Requirement | Suitable Mechanism | Why Not Just an Option? |
| --- | --- | --- |
| **TLS/HTTPS/WSS** | `SslContext` and `SslHandler` in child pipeline | Needs handshake, certificates, encryption, and peer verification. |
| **TCP message framing** | `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder` | TCP is an unframed byte stream without message boundaries. |
| **JSON/protobuf codecs** | Encoders/decoders in `ChannelPipeline` | Transforms messages per application protocol. |
| **Idle timeout/heartbeat** | `IdleStateHandler` and application rules | TCP keepalive cannot tell if business requests are healthy. |
| **HTTP request size** | Bounded HTTP codecs/aggregators and streaming | `SO_RCVBUF` does not bound an application-level HTTP request. |
| **Full backpressure** | Watermarks + bounded queues + admission control | Outbound watermarks do not stop upstream task/buffer producers. |
| **Max connection cap** | Admission control, channel tracking/limits, OS limits | `SO_BACKLOG` does not cap active connections. |
| **Non-blocking EventLoop** | Short handlers, async APIs, bounded business executors | Changing socket options does not turn blocking JDBC into async. |

Example adding TLS to each accepted connection:

```java
@Override
protected void initChannel(SocketChannel ch) {
    // sslContext is created/configured cleanly in the application lifecycle.
    // Production: valid certificate, private key, and trust policy.
    ch.pipeline().addLast(sslContext.newHandler(ch.alloc()));
    ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
    ch.pipeline().addLast(new StringDecoder(StandardCharsets.UTF_8));
    // Other business handlers.
}
```

Here `sslContext` is prebuilt for the server role. TLS encryption/decryption resides in the pipeline; `childOption(SO_KEEPALIVE, true)` cannot substitute for TLS or client authentication.

## 11. Testing Scope Accurately with Real Connections

`EmbeddedChannel` is great for testing pipeline handlers, framing, encoding/decoding, and `ByteBuf` management without opening sockets. However, **it does not create a real `ServerSocketChannel` or perform TCP accept**, so it is **insufficient** to verify the difference between `ServerBootstrap.option` and `ServerBootstrap.childOption`.

To test option scoping, a loopback socket integration test directly inspects parent and accepted child. JUnit 5 + Netty 4.1.x example:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ChildOptionScopeTest {
    @Test
    void parentAndChildReceiveTheirOwnOptions() throws Exception {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup(1);
        CountDownLatch accepted = new CountDownLatch(1);
        AtomicReference<Boolean> childNoDelay = new AtomicReference<>();
        Channel listening = null;

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 64)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new ChannelInboundHandlerAdapter() {
                                @Override
                                public void channelActive(ChannelHandlerContext ctx) {
                                    childNoDelay.set(
                                        ctx.channel().config().getOption(
                                            ChannelOption.TCP_NODELAY
                                        )
                                    );
                                    accepted.countDown();
                                    ctx.fireChannelActive();
                                }
                            }
                        );
                    }
                });

            // Port 0: OS picks an available port.
            listening = bootstrap.bind("127.0.0.1", 0)
                                 .sync().channel();
            assertEquals(Integer.valueOf(64), listening.config()
                         .getOption(ChannelOption.SO_BACKLOG));

            InetSocketAddress address =
                (InetSocketAddress) listening.localAddress();
            try (Socket client = new Socket()) {
                client.connect(address);
                assertTrue(accepted.await(5, TimeUnit.SECONDS));
                assertEquals(Boolean.TRUE, childNoDelay.get());
            }
        } finally {
            if (listening != null) {
                listening.close().sync();
            }
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

**What the test verifies:** parent has the declared backlog setting; accepted child has `TCP_NODELAY=true`. It does **not** prove the kernel's effective backlog is 64 or accept throughput is 64 connections/s. Loopback network tests must run on an OS and Netty version supporting those options; if socket options are adjusted by the OS, interpret results according to platform capabilities.

**Complementing with `EmbeddedChannel` for codecs:** you can independently build a pipeline with `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, and handlers, verifying that inbound data split across two `writeInbound()` calls still forms one message. With reference-counted `ByteBuf`s, release every buffer pulled by the test per ownership rules. That tests **protocol logic**, while option-scope checks belong in real integration tests.

## 12. Measure Performance Before Tuning Socket Options

Changing options introduces trade-offs. Enabling `TCP_NODELAY` often helps latency-sensitive small messages, yet can raise packet counts. Increasing `SO_RCVBUF`/`SO_SNDBUF` can benefit high-RTT networks or specific workloads, yet strains memory when tens of thousands of connections are open. Raising watermarks merely delays backpressure signals if producers stay too fast.

A sound benchmark holds every variable constant except the option under test:

- **Workload:** connection count (idle/active), request/message arrival rate, payload size, request-response ratio.
- **Runtime:** JVM/Netty version, NIO/Epoll/KQueue transport, worker EventLoop count, allocator, TLS provider, CPU/memory quotas.
- **Outcomes:** success throughput, p50/p95/p99 latency, timeout/error rate, connect latency, and connection churn.
- **Resources:** per-core CPU, heap/direct memory, outbound pending bytes, queue depth, OS socket counts, TCP retransmissions.
- **Methodology:** warm-up, change one option at a time, run multiple trials, and report variance.

**Hypothetical** example table, not a measured Netty benchmark:

| Configuration | p50 | p99 | Success RPS | Pending Outbound | Interpretation |
| --- | ---: | ---: | ---: | --- | --- |
| `TCP_NODELAY=false` | 11 ms | 95 ms | 18,000 | Low | Baseline requiring verification. |
| `TCP_NODELAY=true` | 9 ms | 66 ms | 18,000 | Low | May cut latency for small messages. |
| High watermark too large, unthrottled producer | 9 ms | 850 ms | 16,400 | Growing steadily | Buffer bloat; problem is backpressure, not just an option. |

For fair comparison, keep the same load generator and run duration. If a closed-loop client slows down when the server slows, tail latency can be hidden by **coordinated omission**; record both offered load and achieved success load. Never conclude a config is faster if p99 looks nicer while error/timeout rates climbed or the workload changed.

## 13. Quick Diagnostic Table

| Symptom | Check First | Remedy |
| --- | --- | --- |
| `TCP_NODELAY` not behaving as expected on accepted clients | Did you set `option` instead of `childOption`? Inspect `child.config().getOption(...)`. | Move to `childOption(ChannelOption.TCP_NODELAY, ...)`. |
| Backlog configured yet server cannot handle heavy connection bursts | Confused `SO_BACKLOG` with active connections? Kernel/FD/CPU limits? | Measure accept queue, connection count, file descriptors, and load. |
| Active TCP client connect timeout behaves unexpectedly | Where was `CONNECT_TIMEOUT_MILLIS` placed? | Place on client `Bootstrap.option(...)`; add separate request/TLS timeouts. |
| UDP endpoint ignores settings | Used `Bootstrap.option` on `DatagramChannel`? Transport supports option? | Inspect datagram socket's `ChannelConfig`, logs, and OS. |
| Server binds cleanly but children process no data | Codecs/handlers attached to `handler` instead of `childHandler`? | Attach business pipeline inside `childHandler(...)`. |
| `AUTO_READ=false` leaves client "stuck" | Which Channel paused reads, and what re-enables it? | Implement resume policy tied to lifetime and pause reason. |
| Pending writes/heap keep growing despite watermark | Producer ignores `isWritable()` or uses an unbounded queue? | Throttle producer, cap in-flight items and queues. |
| Errors using native transport | Option unsupported or incompatible native library? | Check transport API, availability, and target OS. |
| High p99 despite "optimized" socket options | Blocking on EventLoop, heavy codecs/TLS, slow DB, slow-reading clients? | Profile end-to-end and fix the actual bottleneck. |

## 14. Practice Exercises and Self-Check Questions

### Practice A — Observe Channel Scopes

Use the TCP server from Section 5; run two concurrent clients. Record the parent listening channel ID, the two child IDs, parent `SO_BACKLOG`, and `TCP_NODELAY` plus `SO_KEEPALIVE` on each child. In a test environment, temporarily move `TCP_NODELAY` from `childOption` to `option`: read any unsupported-option logs and inspect child config afterward to see the effect. Then fix it back.

### Practice B — Controlled Runtime Changes

Build a handler monitoring `channelWritabilityChanged()` and `isWritable()`. Simulate a slow-reading client and watch the queue/outbound state. When high water is hit, pause/throttle the producer or toggle `AUTO_READ` with a re-enable condition. Modify only the **child channel** needing throttling; verify other children are unaffected.

### Practice C — Distinguish Options from Protocols

Create two TCP child pipelines: one plain TCP with length-prefixed framing; one with `SslHandler` before framing for TLS. Keep `childOption(TCP_NODELAY, true)` identical. Explain why socket options address only the transport layer while TLS, message boundaries, and business protocols are handled by pipeline handlers/codecs.

### Self-Check Questions

1. Which channels do `ServerBootstrap.option(...)` and `childOption(...)` affect?
2. Why doesn't setting `TCP_NODELAY` on the parent listening channel configure accepted TCP connections?
3. Why doesn't `SO_BACKLOG=256` mean the server only accepts up to 256 connections?
4. When writing a TCP client with `Bootstrap`, do you use `childOption`? Why?
5. With a UDP `NioDatagramChannel`, what difference makes TCP's parent/child model inapplicable?
6. After `bind()` succeeds, does updating `childOption` on the bootstrap automatically update existing child channels?
7. If you need to change read behavior on an active connection, should you adjust the bootstrap or `channel.config()`?
8. How does `WRITE_BUFFER_WATER_MARK` differ from `SO_SNDBUF`?
9. Why doesn't `childOption(SO_KEEPALIVE, true)` replace `IdleStateHandler` and request timeouts?
10. Why can't `EmbeddedChannel` alone prove that `childOption` was applied to accepted sockets?
11. When comparing NIO vs. Epoll, how does changing both worker counts and socket options simultaneously skew conclusions?
12. Why are TLS, codecs, authentication, and `ByteBuf` management still needed in the pipeline even when all socket options are correct?

**Remember:** `option` and `childOption` differ by **Channel scope**, not because one method is "stronger." For a TCP server, treat **parent** as the *listen/accept* socket and **child** as the *per-client read/write* socket. For TCP clients or UDP endpoints using `Bootstrap`, `option` applies to the channel created by bootstrap. After configuring, **read back from live channels and measure behavior** to avoid assumptions that cause bugs or skew performance conclusions.
