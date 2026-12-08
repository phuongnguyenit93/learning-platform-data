# bind, connect, disconnect, and close by Transport

## 1. Goal: Same API, Meaning May Vary by Transport

In the **Channel and Lifecycle** chapter, the four operations `bind()`, `connect()`, `disconnect()`, and `close()` form the foundation for understanding how a `Channel` is created, becomes usable, exchanges data, and terminates. They appear side by side in the Netty API, yet **not every transport gives them the same meaning or supports all operations in the same way**.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, understanding Channel lifecycle helps build asynchronous TCP clients/servers or UDP endpoints, organize `EventLoop` and `ChannelPipeline`, manage `ByteBuf`/reference counting, apply TLS at the right time, regulate backpressure, and test with `EmbeddedChannel`.

Three entities must be distinguished right from the start:

- **TCP listening Channel** (e.g., `NioServerSocketChannel`): the server calls `bind()` to listen; each incoming connection creates **one TCP child Channel**.
- **TCP connected Channel** (e.g., `NioSocketChannel`): the client uses `connect()` to establish a connection; each server-side child is an accepted connection.
- **UDP datagram Channel** (e.g., `NioDatagramChannel`): typically calls `bind()` to receive/send datagrams; `connect()` only associates the socket with a default peer, **performing no handshake to create a reliable connection like TCP**.

Four core points to remember:

1. `bind` = attach the socket to a **local address**.
2. `connect` = establish/identify the **remote address**, though mechanics differ between TCP and UDP.
3. `disconnect` = remove the remote association **if the transport supports it**; for standard TCP it is not a way to reset a socket to be ready to connect again.
4. `close` = close the Channel/socket; a closed Channel **cannot be reused** to open a new connection.

## 2. Lifecycle View: open, registered, active, writable

Do not equate every state with "connected." Netty allows querying each aspect separately:

| API / concept | Question it answers | What must not be inferred |
| --- | --- | --- |
| `channel.isOpen()` | Has the Channel not yet been fully closed? | Open **does not** mean TCP is connected. |
| `channel.isRegistered()` | Is the Channel registered with an `EventLoop`? | Registered does not guarantee the socket is active. |
| `channel.isActive()` | Is the Channel in the operational state defined by its **Channel/transport type**? | Active does not guarantee TLS handshake or business authentication completed. |
| `channel.isWritable()` | Is outbound still marked writable per watermark/flags mechanism? | Does not guarantee the peer can read, nor hard-cap total memory. |
| `channel.localAddress()` | Local address currently bound to the Channel. | Having a local address does not mean a peer exists. |
| `channel.remoteAddress()` | Peer associated with the Channel, if any. | A UDP remote address does not prove the peer is running. |
| `channel.closeFuture()` | Future completed when the Channel is **closed**. | Does not complete merely because a UDP Channel called `disconnect()` while remaining open. |

States can combine: a TCP client can be **open + registered** while still connecting; a UDP socket can be **bound + active** with `remoteAddress()==null` because `connect()` was never called; a TCP channel can be active yet temporarily **non-writable** due to a slow-reading peer.

### 2.1. Common Pipeline Events

`ChannelInboundHandler` can receive these callbacks:

- `channelRegistered(ctx)`: Channel was registered with an EventLoop.
- `channelActive(ctx)`: Channel transitioned to the active state.
- `channelRead(ctx, msg)` and `channelReadComplete(ctx)`: inbound data arrived.
- `channelInactive(ctx)`: Channel is no longer active.
- `channelUnregistered(ctx)`: Channel was deregistered from the EventLoop.
- `exceptionCaught(ctx, cause)`: an error propagated through the pipeline; not every error automatically closes the Channel.
- `userEventTriggered(ctx, event)`: events produced by other handlers, such as idle events or certain input shutdown notices.

**Do not build logic depending on strict callback ordering across all error cases.** On a typical successful connection path, registration happens before active; on close, inactive typically arrives before unregistered. However, which events fire, how states transition, and callback timing depend on Channel type, connect success/failure, close timing, and implementation. Cleanup logic must tolerate late events, errors, or a Channel that never became active.

### 2.2. TCP Conceptual Diagram

```mermaid
flowchart LR
    S["ServerBootstrap"] --> B["Parent bind(local)"]
    B --> L["Listening Channel active"]
    L --> A["accept()"]
    A --> CH["Child TCP Channel active"]
    C["Bootstrap client"] --> X["connect(remote)"]
    X --> CC["Client TCP Channel active"]
    CC <--> CH
    CC --> CL1["close"]
    CH --> CL2["close / peer FIN / reset"]
    L --> CL3["Close listener"]
```

Parent and child are **different** Channels: closing the listening Channel stops accepting new connections; never rely on that action to assert every child immediately closed.

## 3. Comparison Table of bind/connect/disconnect/close by Transport

| Channel / transport | `bind(local)` | `connect(remote)` | `disconnect()` | `close()` |
| --- | --- | --- | --- | --- |
| **TCP server listener** | Primary operation: listen on local address/port. | Not used to "connect to a client." | Not used to stop a child connection; generally unsupported in that sense. | Closes listener, stops accepting new connections. |
| **TCP client SocketChannel** | Can specify local IP/port; normally let OS auto-pick on connect. | Performs TCP connection establishment with the server. | TCP does not support detaching remote and reusing the socket like UDP; calling disconnect on an unsupported Channel typically results in close. | Closes connection/socket, completes close future. |
| **Accepted TCP child Channel** | Local socket already formed from accept; do not re-bind like a listener. | Already connected to the client; cannot connect to another peer. | Not used to "disconnect while keeping child reusable." | Closes that single client's connection. |
| **UDP DatagramChannel** | Binds local port to receive datagrams, or OS may auto-bind in certain operations. | Sets a default peer and applies connected UDP socket semantics. | Can remove peer association; socket may remain bound/open. | Closes UDP endpoint; no further send/receive on this Channel. |

**Version/transport note:** Netty advertises `disconnect()` capability via `channel.metadata().hasDisconnect()`. If a Channel does not support standalone disconnect, Netty may perform close per the API contract. Check capability instead of assuming `disconnect()` reuses every socket type.

### 3.1. Local and Remote Addresses

For example, a TCP server binds `0.0.0.0:8080` to listen on appropriate IPv4 interfaces; clients connect to a specific IP of the server. The listener has a local address and **no remote address for a fixed client**. Each child Channel has both local and remote addresses.

A client can perform `connect(remoteHost, remotePort)` and let the OS choose an ephemeral local port. Explicitly select a local bind only when required by IP/interface selection or network policy, not for arbitrary "speedups." If the local port is occupied or network-restricted, connect may fail.

A UDP server binding `0.0.0.0:9000` can receive packets from multiple senders. When a UDP channel is unconnected, obtain the sender address from `DatagramPacket.sender()`; do not use `channel.remoteAddress()` as the address for every packet.

## 4. TCP Server: bind to Listen, accept Creates Child Channels

### 4.1. What Happens During bind?

In Netty 4.1.x on NIO:

1. Create `NioEventLoopGroup`s for boss and workers.
2. Create `ServerBootstrap`, specifying `NioServerSocketChannel`.
3. Use `option(...)` for the **parent** (e.g., `SO_BACKLOG`) and `childOption(...)` for **accepted children** (e.g., `TCP_NODELAY`).
4. Set `childHandler(...)` to construct a pipeline **per TCP connection**.
5. Call `bind(localPort)`; Netty returns a `ChannelFuture` because bind follows the asynchronous model.
6. When bind succeeds, the parent Channel can accept clients; Netty creates new child Channels and registers them with the worker group.

**`bind().sync()` on the main thread** can be appropriate in demo programs waiting for bind to complete. **Inside an EventLoop handler, do not call `sync()/await()` to wait**; use `addListener(...)` instead.

### 4.2. Line-Based TCP Echo Server: One Listener, Many Children

The snippet below illustrates bind, child creation, message processing, and lifecycle closing. Requires compatible Netty 4.1.x on the classpath.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class LifecycleTcpServer {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listener = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new LineBasedFrameDecoder(4096));
                        ch.pipeline().addLast(
                            new StringDecoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(
                            new StringEncoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                public void channelActive(
                                        ChannelHandlerContext ctx) {
                                    System.out.println(
                                        "accepted: " + ctx.channel().remoteAddress());
                                    ctx.fireChannelActive();
                                }

                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    ctx.writeAndFlush("ECHO: " + line + "\n")
                                       .addListener(
                                           ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void channelInactive(
                                        ChannelHandlerContext ctx) {
                                    System.out.println(
                                        "child inactive: " + ctx.channel().id());
                                    ctx.fireChannelInactive();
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

            listener = server.bind("127.0.0.1", 8080).sync().channel();
            System.out.println("listener active: " + listener.isActive());
            listener.closeFuture().sync(); // Wait only on main thread.
        } finally {
            if (listener != null) {
                listener.close().sync();
            }
            // Demo group shutdown; large apps should track and drain
            // child Channels separately before shutdown.
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

**Lifecycle explanation:**

- `listener.closeFuture()` waits for the **parent listener** to close, not for individual children to finish independently.
- Whenever a client connects successfully, the server creates a separate child Channel; the `channelActive()` callback inside `childHandler` applies only to the **child**.
- `LineBasedFrameDecoder` ensures the handler receives one line at a time, not confusing each TCP read with one message. `StringEncoder` encodes outbound responses.
- Calling `ctx.close()` in `exceptionCaught()` starts closing the child; closing is asynchronous, so calling `sync()` there is neither needed nor allowed.
- The demo logs events for observation; on high-throughput processing paths, excessive synchronous logging can block the EventLoop.
- Production requires TLS, authentication, connection limits, timeouts, admission control, child Channel tracking, and ordered shutdown.

### 4.3. Closing the Listener Differs from Closing All Children

A server can stop accepting new connections by closing the **parent**, yet already-accepted children still require their own policy. For controlled service shutdown:

1. Stop accepting new connections by closing the listener.
2. Stop accepting new business work; notify draining if the protocol supports it.
3. Let in-flight requests finish within a chosen **deadline**; restrict new responses.
4. Close remaining open child channels; they can be tracked using `ChannelGroup`.
5. Wait for close futures and shut down worker executors and EventLoopGroups within a reasonable timeout.

`ChannelGroup` helps retain and close registered Channels; accepted children are usually added at initialization or active time and automatically removed when closed. Do not forget pending futures/exceptions, queued tasks, pending `ByteBuf`s, and hanging connections. **Merely closing the listener and assuming all children have ended is wrong.**

## 5. TCP Client: connect, Optional Local Bind, and close

### 5.1. Connect Does Not Mean a Blocking Call

A TCP client uses `Bootstrap` and `NioSocketChannel`, usually with one `EventLoopGroup`. `connect(remote)` returns a `ChannelFuture`:

```mermaid
sequenceDiagram
    participant App as Client application
    participant EL as Client EventLoop
    participant OS as TCP stack
    participant S as Server
    App->>EL: Bootstrap.connect(remote)
    Note over App: Receives ChannelFuture immediately
    EL->>OS: Initiate non-blocking connect
    OS->>S: TCP SYN / handshake
    S-->>OS: Complete TCP setup (if successful)
    OS-->>EL: Connect completed
    EL-->>App: Future success + channelActive
    App->>EL: writeAndFlush(request)
    EL-->>S: Send bytes when possible
```

The sequence shows conceptual meaning; in reality, listener and callback timing depend on execution scheduling. If connect fails (no server listening, unreachable network, timeout, etc.), the future completes **failed** with a cause; never assume `channelActive()` occurred.

### 5.2. Sample Echo Client

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class LifecycleTcpClient {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap client = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new LineBasedFrameDecoder(4096));
                        ch.pipeline().addLast(
                            new StringDecoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(
                            new StringEncoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                public void channelActive(
                                        ChannelHandlerContext ctx) {
                                    ctx.writeAndFlush("hello Netty\n");
                                    ctx.fireChannelActive();
                                }

                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    System.out.println("reply=" + line);
                                    ctx.close();
                                }

                                @Override
                                public void channelInactive(
                                        ChannelHandlerContext ctx) {
                                    System.out.println("client disconnected");
                                    ctx.fireChannelInactive();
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

            Channel channel = client.connect("127.0.0.1", 8080)
                                    .sync().channel(); // Main thread only.
            channel.closeFuture().sync();              // Wait for end.
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
```

Run the TCP server from Section 4 first, then run the client. The expected reply is `reply=ECHO: hello Netty`. The example uses `connect().sync()` on the **main thread** for simplicity; when building a non-blocking client, use `ChannelFuture.addListener(...)` or async coordination for the connect result.

**When choosing a local source address is needed:** you can configure `Bootstrap.localAddress(...)` or the `connect(remote, local)` overload if the API/transport supports it. This is for selecting a network interface/local port, not a mandatory step before every TCP connect. If the local port is in use or network-constrained, connect can fail.

### 5.3. Connect Timeout, Read Timeout, and Request Timeout Differ

- `ChannelOption.CONNECT_TIMEOUT_MILLIS` limits the time to **establish the TCP connection**.
- `ReadTimeoutHandler` pertains to receiving no inbound data within a configured interval.
- `IdleStateHandler` emits read/write/all idle events (useful for heartbeats).
- **Request deadline** is an end-to-end limit managed by the application, spanning queueing, business work, and response.
- **TLS handshake timeout** is managed by `SslHandler`/TLS flow configuration; it differs from TCP connect timeout.

A fast TCP connection setup **does not guarantee** the request will receive its result on time.

## 6. disconnect and close: Do Not Apply One Meaning to TCP and UDP

### 6.1. TCP: disconnect Typically Terminates the Socket

In traditional TCP, once connected to a peer, that socket **cannot be used like a UDP socket to "disconnect and then connect to another peer."** To close a TCP connection, the clear API is `close()`.

At the Netty level, `Channel.disconnect()` is a generic method across multiple transports. When a Channel **does not support** "disconnecting while staying open," the implementation may execute close. To check:

```java
boolean canDisconnectWithoutClose =
    channel.metadata().hasDisconnect();

if (canDisconnectWithoutClose) {
    // Has dedicated disconnect semantics provided by the Channel type.
    channel.disconnect().addListener(future -> {
        if (!future.isSuccess()) {
            // Log/coordinate error.
        }
    });
} else {
    // Standard TCP: terminate the current Channel.
    channel.close();
}
```

**Do not use `disconnect()` as a way to "reset a TCP connection" and call `connect()` on the same Channel.** After closing, create a **new Channel** via `Bootstrap.connect()` to reconnect.

### 6.2. TCP Half-Close Differs from disconnect

TCP has the concept of **half-close**: one side stops sending (FIN for outbound) while continuing to receive from the peer. This is part of the TCP protocol and supports applications that finish sending their request stream while still reading responses.

In Netty, `io.netty.channel.socket.DuplexChannel` provides operations like `shutdownOutput()`, `shutdownInput()`, and `shutdown()` on Channels supporting half-closure. For compatible TCP SocketChannels, `ChannelOption.ALLOW_HALF_CLOSURE` allows handling a peer closing its input side without immediately closing the entire Channel, and can emit user events related to input shutdown.

```java
import io.netty.channel.ChannelOption;
import io.netty.channel.socket.DuplexChannel;

// When configuring accepted TCP channels:
serverBootstrap.childOption(ChannelOption.ALLOW_HALF_CLOSURE, true);

// In a handler, when the protocol has finished sending all outbound data:
if (ctx.channel() instanceof DuplexChannel) {
    DuplexChannel tcp = (DuplexChannel) ctx.channel();
    tcp.shutdownOutput().addListener(future -> {
        if (!future.isSuccess()) {
            ctx.close();
        }
    });
}
```

The code above only illustrates the API: in practice, ensure required writes have been flushed/completed per contract before shutting down outbound, then manage the final close timing. Do not enable half-closure if the protocol does not need it; wrong EOF/timeout policies can leave Channels unusable while still holding resources.

**Distinguish three operations:**

- `shutdownOutput()`: stops sending on one direction of a TCP duplex socket, if supported.
- `disconnect()`: operation per Channel capability; **not** equivalent to half-close.
- `close()`: terminates the entire Channel and proceeds to release resources.

### 6.3. Asynchronous Close Is Not a Peer Processing Confirmation

`Channel.close()` returns a `ChannelFuture`. When the future succeeds, the local Channel has finished closing per Netty's contract. This **does not prove** the peer has read the entire response, decoded it, processed it, or committed business data.

If the protocol requires guaranteeing a request was processed, use an **application-level ACK**, request IDs, timeouts, and a retry policy mindful of idempotency. Never simply call `writeAndFlush(...); close();` and assume every byte always reaches the destination: depending on timing, buffers, and network conditions, pending writes may fail or never reach the peer.

A common pattern if you want to close after a write:

```java
ctx.writeAndFlush("BYE\n")
   .addListener(io.netty.channel.ChannelFutureListener.CLOSE);
```

This pattern **closes after Netty finishes the write operation**; it does not replace application-level confirmation. If you need protocol shutdown with deadlines, design a dedicated state machine and manage ACKs/closes explicitly.

## 7. UDP: bind, Sending Datagrams, connect, and disconnect

### 7.1. UDP Is Connectionless Yet Has a connect API

UDP provides **datagrams**, with no TCP stream, no TCP handshake, and no delivery or ordering guarantees. A UDP socket can:

- **Bind** to a local port to receive packets from multiple peers.
- **Send packets to arbitrary addresses** while unconnected by wrapping `DatagramPacket(content, recipient)`.
- **Connect** to a default peer: the OS/Netty stores the remote address association, allowing send operations without specifying a recipient per transport rules and generally filtering incoming datagrams from other peers. This is **not** confirmation that the peer is ready to receive.
- **Disconnect** to clear the default peer association, while the socket can remain bound/open and be reused for addressed datagrams.
- **Close** to shut down the UDP endpoint; packets cannot be sent via this Channel after closing.

```mermaid
flowchart TD
    U["Create NioDatagramChannel"] --> B["bind(local): receive packets from many peers"]
    B --> D["Send DatagramPacket(recipient)"]
    B --> C["connect(peer): bind default remote"]
    C --> S["write ByteBuf to default peer"]
    C --> DC["disconnect(): clear bound peer"]
    DC --> D
    B --> CL["close(): close endpoint"]
    C --> CL
    DC --> CL
```

**Caution:** if the channel is already bound/active before `connect()`, there may be **no new `channelActive`** merely because UDP changed its remote association. Do not use `channelActive` as an "authenticated/handshaked with peer" event for UDP.

### 7.2. UDP Endpoint Example Demonstrating All Four Operations

This is a **lifecycle** example, not proof of delivery: if no process is listening on `127.0.0.1:9000`, UDP send calls can still complete without any response.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class LifecycleUdpEndpoint {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup group = new NioEventLoopGroup(1);
        Channel udp = null;

        try {
            Bootstrap endpoint = new Bootstrap()
                .group(group)
                .channel(NioDatagramChannel.class)
                .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx,
                            DatagramPacket packet) {
                        String value = packet.content()
                            .toString(StandardCharsets.UTF_8);
                        System.out.println(
                            packet.sender() + " -> " + value);
                        // Inbound DatagramPacket will auto-release.
                    }
                });

            // Local port 0: OS picks an available UDP port.
            udp = endpoint.bind(0).sync().channel();
            InetSocketAddress peer =
                new InetSocketAddress("127.0.0.1", 9000);

            // Unconnected UDP: recipient must be provided.
            udp.writeAndFlush(new DatagramPacket(
                Unpooled.copiedBuffer("ping1", StandardCharsets.UTF_8),
                peer
            )).sync();

            // UDP connect only sets default peer, no TCP handshake.
            udp.connect(peer).sync();

            // With a default remote, ByteBuf can be sent directly.
            udp.writeAndFlush(
                Unpooled.copiedBuffer("ping2", StandardCharsets.UTF_8)
            ).sync();

            // Clear default peer, yet UDP channel can remain bound/open.
            udp.disconnect().sync();
            System.out.println("udp open after disconnect = " + udp.isOpen());

            // Close endpoint. Never reuse this Channel after close.
            udp.close().sync();
        } finally {
            if (udp != null) {
                udp.close().sync();
            }
            group.shutdownGracefully().sync();
        }
    }
}
```

**Technical points:** `SimpleChannelInboundHandler<DatagramPacket>` normally auto-releases the inbound packet after `channelRead0`. For outbound, the `DatagramPacket`/`ByteBuf` message after writing is managed by the pipeline per contract; do not release the same buffer again right after `writeAndFlush()` accepts it. `sync()` in the demo runs only on the **main thread**. Inside I/O handlers, always use listeners, never wait.

After `disconnect()`, if continuing to send in unconnected UDP mode, explicitly specify the recipient in `DatagramPacket`. For UDP, `closeFuture()` only completes when **close** happens; `disconnect()` does not necessarily close the Channel.

### 7.3. Comparing TCP close and UDP disconnect

| Situation | TCP | UDP |
| --- | --- | --- |
| Client wants to communicate with a new peer | Close old Channel, create and connect a new TCP Channel. | Can disconnect old peer and connect another peer on a compatible UDP Channel. |
| Stop communicating while keeping local socket bound | Half-close has limits and separate semantics, not TCP unconnect. | UDP disconnect can keep the socket bound for addressed send/receive. |
| Peer does not exist | TCP connect typically fails/times out. | UDP connect/send **does not prove the peer exists**. |
| Stop receiving/sending completely | Close Channel. | Close Channel. |
| Guarantee peer processed data | Requires application-level ACK if needed. | Also requires application-level ACK, plus handling loss/reordering/duplicates. |

## 8. ChannelFuture and Proper Asynchronous Handling

The operations `bind`, `connect`, `disconnect`, and `close` all follow an asynchronous result model. When using Netty APIs, distinguish:

- **Future success:** the operation completed at the Channel/Netty level per contract.
- **Future failure:** the operation encountered an error; inspect `cause()` and coordinate close/retry appropriately.
- **Future cancellation:** the operation has not necessarily succeeded and terminal state must be handled per application rules.
- **`closeFuture()`:** a dedicated future for the **Channel close lifecycle**, not proof that all requests finished.

Non-blocking client connect example:

```java
ChannelFuture connecting = clientBootstrap.connect(remoteAddress);
connecting.addListener(future -> {
    if (future.isSuccess()) {
        Channel ch = ((ChannelFuture) future).channel();
        ch.writeAndFlush(initialRequest)
          .addListener(io.netty.channel.ChannelFutureListener.CLOSE_ON_FAILURE);
    } else {
        Throwable cause = future.cause();
        // Log in a controlled way, update state, and schedule retry.
        // Do not start a tight connect() retry loop directly inside callback.
    }
});
```

This is a **snippet**: `clientBootstrap`, `remoteAddress`, and `initialRequest` are appropriately configured variables. Do not hold an auto-released inbound `ByteBuf` as `initialRequest` for another callback without copying/retaining it first.

**Anti-pattern:**

```java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    // Wrong: EventLoop may block or trigger deadlock protection error.
    ctx.writeAndFlush("hello").syncUninterruptibly();
}
```

Use `ctx.writeAndFlush(...).addListener(...)` instead; ensure an encoder for the message type (e.g., `StringEncoder`) sits ahead on the outbound path. Operation completions and callbacks can execute after the application receives a shutdown command, so always check required state.

## 9. Relationship Between Channel Lifecycle and TLS, Pipeline, ByteBuf

### 9.1. Active TCP Is Not Enough to Consider TLS Ready

With TCP + TLS, `channelActive()` typically refers to **TCP transport** being active; the **TLS handshake** must complete separately before exchanging protected application data. `SslHandler` exposes `handshakeFuture()` for asynchronous handling:

```java
SslHandler ssl = ctx.pipeline().get(SslHandler.class);
ssl.handshakeFuture().addListener(future -> {
    if (future.isSuccess()) {
        // TLS handshake finished; can open protocol "ready" state.
    } else {
        ctx.close();
    }
});
```

The snippet assumes `SslHandler` was already added at the right pipeline position and the handler calls this at the right time. For a TLS client, verify certificates and hostnames; for a server, configure valid certificates/private keys and authentication policies. An active Channel whose TLS handshake failed is **not** a secure application connection.

When closing a TLS connection, consider the TLS close protocol (e.g., `close_notify`) along with wait limits and network errors; do not assume a TCP close means all layers finished application exchange.

### 9.2. ByteBuf Ownership Can Cross Close Callbacks

In a TCP pipeline, an inbound `ByteBuf` can be socket data or a decoder-produced frame. `SimpleChannelInboundHandler<ByteBuf>` auto-releases the inbound message after the callback by default. To echo or forward **the same buffer** outbound:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf inbound) {
    // Retain a reference for outbound before inbound auto-release.
    ctx.writeAndFlush(inbound.retain())
       .addListener(io.netty.channel.ChannelFutureListener.CLOSE_ON_FAILURE);
}
```

If retaining a `ByteBuf` for an async task running after `channelRead0`, `copy()` or `retain()` it, release exactly once in the consumer, and handle task rejection branches. When closing a channel while outbound writes are still pending, writes may succeed or fail depending on timing; do not hold extra buffers indefinitely waiting on close.

**There is no 1:1 relationship** between `channelRead()` events and business messages on TCP. Use a framing decoder (length-prefix, delimiter, etc.) before attaching request/response logic or lifecycle timeouts. UDP preserves datagram boundaries, yet does not guarantee delivery.

### 9.3. ChannelGroup and Resource Cleanup

If a server manages thousands of connections, cleanup includes:

- Session/token/attribute data attached to the channel.
- Future listeners and scheduled timeouts; avoid retaining references to closed Channels.
- In-flight requests, pending outbound responses, and unfinished worker tasks.
- Retained/copied `ByteBuf`s held by consumers.
- Channel entries in registries or `ChannelGroup`, and open/close metrics.
- TLS sessions, heartbeat timers, and client-side reconnect logic if any.

`channelInactive` is **typically the right place** to start per-channel state cleanup, but cleanup must be idempotent because a request can still time out or a worker callback can complete after the channel closes. Do not assume `channelInactive` is called if the Channel never became active.

## 10. Backpressure, Timeouts, and Reconnect Around Lifecycle

### 10.1. Writable Does Not Mean Connected or Healthy

`channel.isWritable()` reflects write capability according to outbound state; it is not a peer reachability check. A TCP connection can be active with `isWritable()==false` because pending outbound bytes exceeded the watermark. Conversely, being writable does not confirm the peer received data.

For a TCP server, you can configure:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

When pending outbound exceeds the high watermark, `channelWritabilityChanged()` signals to shed load. That is **not a hard cap** on total heap/direct memory and does not automatically block producers. Combine bounded queues, in-flight request limits, slow-client handling, and timeouts.

### 10.2. Timeouts Must Reflect Connection Stages

| Stage | Example issue | Appropriate mechanism |
| --- | --- | --- |
| TCP connect | Peer does not respond to connection setup. | `CONNECT_TIMEOUT_MILLIS` on client. |
| TLS handshake | Socket is active, yet handshake does not finish. | Handshake future and TLS timeout. |
| Idle connection | Peer stops reading/writing for a long time. | `IdleStateHandler` / appropriate heartbeat. |
| Request response | DB or peer processes too slowly. | Application deadline, request ID, timeout, and cleanup. |
| Shutdown/draining | Requests still running when server stops. | Drain deadline, close future, handling stalled tasks. |

Netty's timers also need the EventLoop to run; **blocking the EventLoop with `Thread.sleep()`, sync JDBC, or `Future.get()` delays timers as well**.

### 10.3. Reconnect Must Use a New Channel

When a TCP client closes due to peer reset or network failure:

1. Identify the **error category** and business state; decide whether to reconnect.
2. Cancel/fail pending requests on the old Channel; do not hold them indefinitely.
3. Create a **new Channel** via `Bootstrap.connect()`, using a live EventLoopGroup.
4. Apply jittered backoff and retry limits to prevent "connection storms" when the server recovers.
5. Perform TLS handshake/authentication/session recovery per the new protocol flow.
6. Retry only safe operations per idempotency and use request IDs when needed.

Never call `connect()` again on an already-closed TCP Channel. Never allocate a fresh `NioEventLoopGroup` on every retry and forget to shut it down; a loop group can live across the client's lifetime and serve successive Channels.

## 11. Testing with EmbeddedChannel and Real Sockets

### 11.1. EmbeddedChannel to Test Callbacks and Ownership

`EmbeddedChannel` can test handler reactions when a Channel closes without opening TCP sockets. JUnit 5 example:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

public class ChannelCloseHandlerTest {
    @Test
    void firesInactiveWhenOpenChannelCloses() {
        AtomicBoolean inactiveCalled = new AtomicBoolean(false);

        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelInactive(ChannelHandlerContext ctx) {
                    inactiveCalled.set(true);
                    ctx.fireChannelInactive();
                }
            }
        );

        assertTrue(channel.isOpen());
        channel.close();
        channel.runPendingTasks();
        assertFalse(channel.isOpen());
        assertTrue(inactiveCalled.get());

        channel.finishAndReleaseAll();
    }
}
```

The test illustrates an active Channel being closed and the handler receiving the inactive event. For more specific tests, verify one-time cleanup, future failure on write after close, timer cancellation, and `ByteBuf` release.

**Important limitation:** `EmbeddedChannel` **does not** create a listening TCP socket, perform a real TCP handshake, or simulate kernel UDP peer associations or real TLS transport. Never use `EmbeddedChannel.bind()/disconnect()` results to conclude socket behavior for `NioSocketChannel` or `NioDatagramChannel`.

### 11.2. TCP bind -> connect -> close Integration Test

The following tests a **real socket lifecycle over loopback**, using local port `0` so the OS chooses, without relying on a fixed free port:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class TcpLifecycleIntegrationTest {
    @Test
    void bindsConnectsAndCloses() throws Exception {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup(1);
        Channel listener = null;
        Channel client = null;
        CountDownLatch accepted = new CountDownLatch(1);

        try {
            listener = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new ChannelInboundHandlerAdapter() {
                            @Override
                            public void channelActive(ChannelHandlerContext ctx) {
                                accepted.countDown();
                                ctx.fireChannelActive();
                            }
                        });
                    }
                })
                .bind("127.0.0.1", 0).sync().channel();

            InetSocketAddress address =
                (InetSocketAddress) listener.localAddress();

            client = new Bootstrap()
                .group(workers)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInboundHandlerAdapter())
                .connect(address).sync().channel();

            assertTrue(accepted.await(5, TimeUnit.SECONDS));
            assertTrue(client.isActive());

            client.close().sync(); // Close the client TCP Channel.
            assertFalse(client.isOpen());
            assertTrue(client.closeFuture().isDone());
        } finally {
            if (client != null) client.close().sync();
            if (listener != null) listener.close().sync();
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

The test requires compatible JUnit 5 and Netty 4.1.x dependencies. Client and accepted child share the worker group in the example merely to minimize thread count in the test; in real separate server/client processes, they have their own event loops and lifecycles.

**Additional tests:** closing the listener while keeping children for a period to verify application policy; client connecting to a port with no listener and handling future failure; closing while writes are still pending; testing TLS handshake success/failure; measuring errors when reconnecting with backoff; and verifying ChannelGroup closes all children on shutdown.

### 11.3. A Meaningful UDP Integration Test Goes Beyond Checking Futures

For UDP, loopback tests should create **two** `NioDatagramChannel`s bound to port 0: one endpoint sends a `DatagramPacket`, and the other receives and verifies `sender()`/payload. Then:

1. Call `connect(peer)` on the sender.
2. Send a `ByteBuf` using the default remote and confirm the packet arrives within a timeout.
3. Call `disconnect()` and verify the Channel stays open/bound per the tested transport.
4. Continue sending datagrams with an explicit recipient.
5. Finally call `close()` and verify `closeFuture()` completes.

This tests lifecycle and API behavior on a specific OS, **not a guarantee of UDP delivery on every network**; use timeouts and avoid assuming callbacks always arrive at an exact millisecond.

## 12. Common Implementation Mistakes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Calling `bind()` and thinking the TCP server has only one Channel | Child connections untracked, closing parent does not clean up sessions. | Separate parent listener from child Channels; manage children separately. |
| Calling TCP `connect()` in a callback and calling `sync()` | EventLoop blocks or Netty throws deadlock protection error. | Use listeners/callbacks; only block on main/test threads. |
| Calling TCP `disconnect()` to "switch peers" | Channel closes / cannot be reused. | Close old Channel, call `Bootstrap.connect()` for a new Channel. |
| Thinking UDP `connect()` confirms the server is alive | Send future succeeds even when peer never receives or is not running. | Define application ACKs/heartbeats/timeouts if needed. |
| Thinking `closeFuture()` waits for request ACKs | Lost responses or duplicate operations on retry. | Application ACKs and idempotency. |
| Using `isActive()` as proof TLS handshake finished | Business data sent before TLS/protocol is ready. | Listen to `SslHandler.handshakeFuture()` and app state. |
| Calling `writeAndFlush()` then releasing the same `ByteBuf` | Use-after-release, crashes, or corrupt buffers. | Transfer ownership cleanly; retain when outbound shares input. |
| Forgetting to release `DatagramPacket` kept for async processing | Direct memory leaks or lifetime errors. | Copy/retain and release accurately, or process inside callback. |
| Connection closes while worker tasks keep running | Responses sent erroneously/fail, stale sessions linger. | Check deadlines/state and use idempotent cleanup. |
| Slow reader yet infinitely generating responses | Pending writes grow, OOM/timeouts. | Bounded queues, watermarks, controlled pause/resume. |
| TCP server uses `SO_BACKLOG` as connection limit | System has more clients than expected or still overloads. | Backlog is an accept queue; add admission control for active connections. |
| Using `EmbeddedChannel` to conclude OS socket semantics | Unit tests pass while real integration fails. | Test real sockets on each target transport/platform. |

## 13. Practice Exercises and Self-Check Questions

### Exercise A — Observing TCP Events

Starting from the server in Section 4 and client in Section 5, add a `ChannelInboundHandlerAdapter` logging `channelRegistered`, `channelActive`, `channelInactive`, and `channelUnregistered` in a controlled manner. Try: successful connection, server closing child, client closing proactively, connecting to a non-listening port, and closing parent before child. Compare event logs against `isOpen/isActive/isRegistered`; never assume every case produces an identical event sequence.

### Exercise B — Connected/Unconnected UDP

Create two UDP endpoints using `Bootstrap.bind(0)`. Send an unconnected datagram with an explicit recipient; then connect on the sender, send a `ByteBuf` without a recipient; disconnect and continue sending `DatagramPacket`s. Observe events/remote address, check if the Channel stays open, and finally close. Add timeouts: not receiving a datagram does not mean `writeAndFlush()` will fail.

### Exercise C — Graceful Shutdown

Manage child TCP Channels with `ChannelGroup`; build a server shutdown procedure in order: close listener, stop accepting new requests, wait for in-flight within a deadline, close children, clean up tasks/timeouts/ByteBufs, and shut down EventLoopGroups. Test closing when a client reads very slowly; measure pending outbound, remaining open Channels, and response completion ratio.

### Exercise D — Connection Lifecycle with TLS

Attach `SslHandler` to the TCP server/client pipeline with valid test certificates. Measure **TCP connect latency** and **TLS handshake latency** separately; verify code does not treat `channelActive` as sufficient to exchange application data. Test handshake failure, timeout, and closing during the handshake stage.

### Self-Check Questions

1. What is the difference between `isOpen()`, `isRegistered()`, `isActive()`, and `isWritable()`?
2. Why does a TCP server have a parent listening Channel and multiple child Channels?
3. Do `bind()` and `connect()` act on the local or remote address?
4. For a TCP client, is it mandatory to call `bind()` manually before `connect()`?
5. Why is `disconnect()` not a TCP reconnection solution?
6. How does half-close via `shutdownOutput()` differ from `close()` and `disconnect()`?
7. Why does UDP `connect()` not confirm that a peer is running?
8. After UDP `disconnect()`, how do you specify the address when sending to an arbitrary peer?
9. Does `closeFuture()` wait for the peer to acknowledge requests or finish business processing?
10. When may `ChannelFuture.sync()` be called, and when must listeners be used?
11. Does `channelActive` guarantee the TLS handshake is finished?
12. If an outbound buffer references the input of `SimpleChannelInboundHandler<ByteBuf>`, how must the reference count be handled?
13. Does closing a TCP listener mean every child closes at the exact same moment?
14. Why must `EmbeddedChannel` be paired with integration tests on real sockets?

**Takeaway:** `bind`, `connect`, `disconnect`, and `close` are lifecycle operations **governed by the semantics of each transport**. In TCP, parent listener and child connections differ; in UDP, a socket can bind and send multiple datagrams without TCP-connect, and connect/disconnect only manage peer associations. Every operation requires checking futures, cleaning up resources, and keeping the EventLoop unblocked so asynchronous network systems operate reliably.
