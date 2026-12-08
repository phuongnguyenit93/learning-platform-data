# Building a TCP Client and Tracking the Connect Result

## 1. What does a Netty TCP client actually need to know?

Suppose a Java program needs to connect to a TCP service at `127.0.0.1:9000`, send `PING`, and receive `PONG`. With traditional blocking sockets, beginners typically call `Socket.connect(...)` and wait for the method to return. With Netty, the connect operation is initiated with **`Bootstrap.connect(...)`**, which returns a **`ChannelFuture`** to track the result asynchronously.

The most important point of this lesson:

> **The fact that `connect()` returns a `ChannelFuture` does not mean the connection has succeeded.** A Future is an object representing an operation that is in progress or has completed; you must inspect the outcome of that future itself.

A proper TCP client does not merely call `connect()`. It must also be able to answer:

- When does the connection succeed and when can data writing begin?
- When it fails, where do you retrieve the failure cause?
- How long did the connection take; which timeouts apply?
- When the peer closes the socket or reads slowly, how does the client react?
- Is it allowed to call `sync()` or `await()` inside an EventLoop callback?
- After the Channel closes, how are threads, buffers, pending requests, and timers cleaned up?
- If reconnecting is desired, how do you avoid continuous retries that cause overload?

This lesson belongs to the **TCP client** chapter of module **`RUNTIME_NETWORK_ENGINE_NETTY`**. The module aims to build asynchronous network clients/servers with **EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP**, while practicing **ByteBuf management, reference counting, backpressure, TLS, EmbeddedChannel**, and **avoiding blocking the EventLoop**. In this lesson, the focus is on **initializing a TCP client and tracking the connect result**; the remaining topics are referenced at the necessary boundaries.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of `Bootstrap`, `EventLoopGroup`, `NioSocketChannel`, `ChannelPipeline`, and `ChannelFuture`.
2. Create a TCP client using **`Bootstrap.connect(host, port)`** with appropriate handlers.
3. Use `ChannelFutureListener` to handle **connect success, failure, and cancellation** without blocking the EventLoop.
4. Know when `sync()` is allowed in the **main/test thread**, and when blocking must strictly be avoided.
5. Distinguish **connect timeout**, **read timeout**, **idle timeout**, **write completion**, and **TLS/application readiness**.
6. Send requests through a pipeline with proper framing, manage the `Channel`, and perform clean shutdown.
7. Design retry policies, observability, and connect testing with real sockets.

## 2. Components Involved in a Single Connection Attempt

A typical Netty TCP client consists of:

| Component | Responsibility | Notes |
| --- | --- | --- |
| `Bootstrap` | Configures and initiates client connections | Used for clients, different from `ServerBootstrap` |
| `EventLoopGroup` | Provides EventLoops to manage I/O and tasks | Can use `NioEventLoopGroup` |
| `NioSocketChannel` | TCP Channel implementation using Java NIO | Each connect normally creates a new Channel |
| `ChannelInitializer<SocketChannel>` | Installs handlers for a new Channel | Each Channel needs its own stateful decoder |
| `ChannelPipeline` | Processes inbound/outbound events | Handler order determines which codecs run |
| `ChannelFuture` | Result state of an asynchronous operation | The connect result resides in the future returned by `connect()` |
| `ChannelFutureListener` | Callback when the Future completes | Execute quickly, do not block the EventLoop |
| `Channel.closeFuture()` | Signals when the Channel closes | Not the initial connect result |

Main flow:

~~~mermaid
sequenceDiagram
    participant M as Main / Caller
    participant B as Bootstrap
    participant E as EventLoop
    participant N as Network
    participant H as Channel handler
    M->>B: connect(host, port)
    B->>E: Register Channel + initiate connect
    B-->>M: ChannelFuture immediately, possibly still pending
    E->>N: TCP connect
    alt Connection succeeds
        N-->>E: TCP established
        E->>H: channelActive
        E-->>M: ConnectFuture success / listener
        M->>E: writeAndFlush(request)
    else Connection fails
        N-->>E: Refused / timed out / unavailable
        E-->>M: ConnectFuture failure / listener
    end
~~~

The diagram illustrates logical relationships and does not guarantee absolute ordering of timing between the `channelActive` callback and listener callbacks across all transports/configurations. **The source of truth for deciding connect success is the Future of the connect operation**, not elapsed time or assumptions based on logs.

## 3. How does asynchronous TCP connect differ from a blocking `Socket.connect`?

With blocking Java Socket:

~~~java
try (Socket socket = new Socket()) {
    socket.connect(new InetSocketAddress(host, port), 3000);
    // The connect method has returned successfully.
}
~~~

With Netty:

~~~java
ChannelFuture connectFuture = bootstrap.connect(host, port);

connectFuture.addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        Channel channel = future.channel();
        // TCP connection has succeeded at the time of the callback.
    } else {
        Throwable failure = future.cause();
        // Record and handle the error.
    }
});
~~~

Netty initiates the connection and reports the result **later** via `ChannelFuture`. Most I/O work is performed by the EventLoop, allowing a relatively small number of threads to serve many connections.

### A Future is a state, not a default success result

| State | Check Method | Meaning |
| --- | --- | --- |
| Not finished | `!future.isDone()` | Connection is still pending |
| Completed and succeeded | `future.isSuccess()` | Connect operation succeeded |
| Completed and failed | `future.isDone() && !future.isSuccess() && !future.isCancelled()` | Can inspect `future.cause()` |
| Cancelled | `future.isCancelled()` | Future was cancelled; cleanup must be handled |
| Channel still active | `future.channel().isActive()` | Channel state at the time of inspection; may change immediately afterward |

**Do not write**:

~~~java
ChannelFuture f = bootstrap.connect(host, port);
System.out.println("Connected!"); // WRONG: f has not been checked.
f.channel().writeAndFlush(request); // May write before connect completes.
~~~

The fact that Netty might buffer some writes while the Channel is not yet active does not turn this into a safe design pattern. For business clients, you should **only begin exchanging application messages after connect success** and after **TLS/application handshake** if the protocol requires it.

## 4. Configuring Bootstrap for a TCP Client

Basic configuration snippet:

~~~java
EventLoopGroup group = new NioEventLoopGroup(1);

Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
    .option(ChannelOption.TCP_NODELAY, true)
    .option(ChannelOption.SO_KEEPALIVE, true)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ChannelPipeline p = ch.pipeline();
            p.addLast("frame", new LineBasedFrameDecoder(4096));
            p.addLast("stringDecoder",
                new StringDecoder(StandardCharsets.UTF_8));
            p.addLast("stringEncoder",
                new StringEncoder(StandardCharsets.UTF_8));
            p.addLast("business", new ClientMessageHandler());
        }
    });
~~~

The Java classes in the snippet require corresponding imports from Netty. `ClientMessageHandler` is an application-created handler, not a built-in API. A complete implementation appears in the next section.

### Explaining the Configuration Chain

1. `group(group)` specifies the EventLoopGroup managing the client Channel.
2. `channel(NioSocketChannel.class)` selects the TCP transport using Java NIO.
3. `CONNECT_TIMEOUT_MILLIS` sets the timeout threshold for the connect operation.
4. `TCP_NODELAY` asks the socket to limit Nagle's small-packet coalescing mechanism (this does not eliminate Netty or TCP buffering).
5. `SO_KEEPALIVE` enables OS-level TCP keepalive; it does not replace application heartbeats.
6. `handler(...)` declares how to assemble the pipeline for **each** new Channel.

### `Bootstrap` differs from `ServerBootstrap`

| Client | Server |
| --- | --- |
| `new Bootstrap()` | `new ServerBootstrap()` |
| `group(clientEventLoops)` | `group(bossGroup, workerGroup)` |
| `channel(NioSocketChannel.class)` | `channel(NioServerSocketChannel.class)` |
| `handler(...)` | Typically uses `childHandler(...)` |
| `connect(remoteAddress)` | `bind(localAddress)` |
| Connect future | Bind/listening future |

A client **does not call `bind()` to establish a connection to a server**. By default, the OS chooses an appropriate local IP address/port on connect; on multi-homed systems with multiple network interfaces, explicit local address configuration may be considered, provided routing and environmental constraints are understood.

## 5. Why does a TCP client still need codecs/framing?

TCP is a **byte stream**. One `writeAndFlush("PING\n")` call does not deterministically correspond to one `channelRead` on the server. A client can also receive multiple responses in a single raw ByteBuf, or one response split across multiple reads.

Example educational protocol using **LF-terminated lines (`\n`)**:

~~~text
Client sends:   PING\n
Server replies: PONG\n

Inbound raw TCP bytes:
  read #1: P
  read #2: ON
  read #3: G\n

LineBasedFrameDecoder: emits one frame "PONG"
StringDecoder:         converts ByteBuf -> String "PONG"
ClientMessageHandler:  processes one response
~~~

### Handler Ordering

~~~text
HEAD
   |
   v
LineBasedFrameDecoder       inbound raw ByteBuf -> 1 frame
   |
StringDecoder               inbound frame ByteBuf -> String
   |
StringEncoder               outbound String -> ByteBuf
   |
ClientMessageHandler        inbound String -> business result
   |
TAIL
~~~

**StringEncoder** lies on the outbound path when business logic calls `ctx.writeAndFlush(String)` from a handler placed after it. **LineBasedFrameDecoder** and `StringDecoder` are inbound handlers; they do not encode outbound requests.

For length-prefixed or binary protocols, replace line framing with `LengthFieldBasedFrameDecoder` and use `LengthFieldPrepender` or an appropriate encoder. **Never treat one `channelRead` invocation as one message**, even when testing on localhost.

## 6. Complete Example: `TcpPingClient`

The example below uses **Netty 4.1.x** and Java 8+ with standard APIs. The client:

- Initializes `NioEventLoopGroup` and `Bootstrap`.
- Installs a pipeline to decode line-delimited responses.
- Calls `bootstrap.connect(host, port)` asynchronously.
- Registers a listener to observe connect success/failure.
- Sends `PING\n` only after connect succeeds.
- Reads `PONG`, logs it, and closes the Channel.
- Closes on exception or read timeout.
- Waits for close on the **main thread** and shuts down the group cleanly.

**TcpPingClient.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.ReadTimeoutHandler;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public final class TcpPingClient {
    private static final int CONNECT_TIMEOUT_MS = 3000;
    private static final int MAX_LINE_BYTES = 4096;

    static final class ClientMessageHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String message) {
            System.out.println("Response: " + message);
            // Demo handles exactly one response and closes the connection.
            ctx.close();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            System.out.println("Channel inactive");
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Client pipeline error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        String host = args.length > 0 ? args[0] : "127.0.0.1";
        int port = args.length > 1
            ? Integer.parseInt(args[1]) : 9000;

        // One group can manage multiple Channels; this example has one.
        EventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS,
                        CONNECT_TIMEOUT_MS)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.SO_KEEPALIVE, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();
                        p.addLast("readTimeout",
                            new ReadTimeoutHandler(5, TimeUnit.SECONDS));
                        p.addLast("lineFrame",
                            new LineBasedFrameDecoder(MAX_LINE_BYTES));
                        p.addLast("textDecoder",
                            new StringDecoder(StandardCharsets.UTF_8));
                        p.addLast("textEncoder",
                            new StringEncoder(StandardCharsets.UTF_8));
                        p.addLast("responseHandler",
                            new ClientMessageHandler());
                    }
                });

            long startedAtNanos = System.nanoTime();
            ChannelFuture connectFuture = bootstrap.connect(host, port);

            // Register listener; callback does not block the EventLoop.
            connectFuture.addListener((ChannelFutureListener) future -> {
                long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedAtNanos);

                if (future.isCancelled()) {
                    System.err.println("Connect cancelled after "
                        + elapsedMs + " ms");
                    future.channel().close();
                    return;
                }

                if (!future.isSuccess()) {
                    System.err.println("Connect failed after "
                        + elapsedMs + " ms: " + future.cause());
                    future.channel().close();
                    return;
                }

                Channel channel = future.channel();
                System.out.println("TCP connected to "
                    + channel.remoteAddress() + " in "
                    + elapsedMs + " ms");

                // Send request ONLY AFTER connect success result.
                channel.writeAndFlush("PING\n")
                    .addListener((ChannelFutureListener) writeFuture -> {
                        if (!writeFuture.isSuccess()) {
                            System.err.println("Write failed: "
                                + writeFuture.cause());
                            writeFuture.channel().close();
                        }
                    });
            });

            // This is the MAIN thread. Never call sync() from EventLoop!
            connectFuture.channel().closeFuture().sync();
        } finally {
            // Only MAIN thread waits for shutdown; do not leak EventLoop threads.
            group.shutdownGracefully().sync();
        }
    }
}
~~~

### How to Run the Example

First run a TCP server that understands newline-delimited text on localhost port 9000, such as a simple Netty echo server that replies `PONG\n` upon receiving `PING\n`.

Ensure the Java project has consistent Netty 4.1.x dependencies across modules. A common artifact for small demos is **`io.netty:netty-all`** (choose an available 4.1.x version and do not mix different Netty versions). In real Gradle/Maven projects, declare artifacts/versions according to the project's existing dependency management.

When connected and receiving a response:

~~~text
TCP connected to /127.0.0.1:9000 in 6 ms
Response: PONG
Channel inactive
~~~

Timing numbers here are **illustrative only**, not benchmarks or verified execution results. If no process is listening on port 9000, the listener should enter the **connect failure** branch with `future.cause()`; the program still shuts down the group.

### Stepping Through Each Callback

1. Main thread configures Bootstrap and calls `connect()`.
2. Netty creates the Channel, registers it with an EventLoop, and starts the TCP connect.
3. `connect()` immediately returns a `ChannelFuture`; main thread registers a listener.
4. When connect completes, the listener receives **success/cancel/failure**.
5. If successful, the callback calls `channel.writeAndFlush("PING\n")`.
6. `StringEncoder` converts the String into a ByteBuf; the TCP transport writes the bytes.
7. `LineBasedFrameDecoder` buffers incoming data until a newline arrives, then emits one frame.
8. `StringDecoder` produces a String; the business handler receives one message and closes the Channel.
9. `closeFuture` completes; main thread resumes and shuts down the EventLoopGroup.

### Why not call `connectFuture.sync()` directly inside the listener?

The listener is invoked **when the Future completes**, so `sync()` there adds no value. More dangerously, if a listener waits on **another Future that requires the current EventLoop to process**, it can cause a deadlock or increase event-loop lag. Safe rule: **on an EventLoop, only use listeners/callbacks or scheduling; never block**.

## 7. Tracking Connect Outcomes with ChannelFuture

### 7.1. Distinguishing `isDone()` and `isSuccess()`

~~~java
ChannelFuture future = bootstrap.connect(host, port);

future.addListener((ChannelFutureListener) f -> {
    // Here, f has completed.
    if (f.isSuccess()) {
        reportSuccess(f.channel());
    } else if (f.isCancelled()) {
        reportCancelled();
    } else {
        reportFailure(f.cause());
    }
});
~~~

`reportSuccess`, `reportCancelled`, and `reportFailure` are hypothetical application functions illustrating callback structure.

**`isDone()` only states that the operation has finished**; it does not distinguish success, failure, or cancellation. Only use `isSuccess()` to conclude that the connection succeeded.

### 7.2. `cause()` reveals the failure reason

In the failure branch, `future.cause()` typically carries a `Throwable` such as `ConnectException`, `ConnectTimeoutException`, a DNS error, or another transport error depending on the phase and environment.

~~~java
if (!future.isSuccess() && !future.isCancelled()) {
    Throwable cause = future.cause();
    System.err.println("Connect failure: "
        + (cause == null ? "unknown" : cause.toString()));
}
~~~

Do not automatically assume every failed connection means the server is down. Causes may include **DNS, routing, firewalls, connection refused, local resources, socket configuration, or timeouts**.

### 7.3. Attaching Multiple Listeners to the Same Future

Metrics can be separated from business logic:

~~~java
long started = System.nanoTime();
ChannelFuture f = bootstrap.connect(host, port);

f.addListener((ChannelFutureListener) done -> {
    long nanos = System.nanoTime() - started;
    recordConnectLatency(nanos, done.isSuccess());
});

f.addListener((ChannelFutureListener) done -> {
    if (done.isSuccess()) {
        initializeSession(done.channel());
    } else {
        handleConnectFailure(done.cause());
    }
});
~~~

The method names `recordConnectLatency`, `initializeSession`, and `handleConnectFailure` are application-defined APIs. Separating listeners is valid, but **do not rely on an implicit callback order to establish business dependencies**. If step B needs the result of step A, invoke B at the end of A or chain Futures explicitly.

### 7.4. Connect Future vs. Write Future and Close Future

~~~java
ChannelFuture connect = bootstrap.connect(host, port);

connect.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) return;

    Channel ch = f.channel();

    ChannelFuture write = ch.writeAndFlush("PING\n");
    write.addListener((ChannelFutureListener) wf -> {
        if (!wf.isSuccess()) {
            wf.channel().close();
        }
    });

    ch.closeFuture().addListener(
        (ChannelFutureListener) closed ->
            System.out.println("Channel closed"));
});
~~~

These three Futures answer **three different questions**:

| Future | When does it complete? | What does it NOT prove? |
| --- | --- | --- |
| `connectFuture` | TCP connect succeeds or fails/cancels | Does not prove TLS/app handshake or response |
| `writeFuture` | Netty's write operation completes or errors | Does not prove the peer processed the request |
| `closeFuture` | The Channel has closed | Does not say whether the initial connect succeeded |

Even when `writeFuture.isSuccess()` is true, the peer may close the connection before parsing/ACKing; if business confirmation is needed, the client must wait for a **corresponding response** with a request ID and a dedicated timeout.

## 8. Does `channelActive` replace the connect listener?

**`channelActive(ChannelHandlerContext)`** is an inbound callback notifying that the Channel has become active. In a TCP client, it typically fires when the connection is established.

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    System.out.println("Channel active: " + ctx.channel().remoteAddress());
    ctx.fireChannelActive();
}
~~~

This is an appropriate place to initiate behaviors **tied to the Channel lifecycle** if the protocol does not need to wait for another handshake. However, **the result of a specific connect call should still be tracked via the ChannelFuture returned by connect**.

| `connectFuture` listener | `channelActive` |
| --- | --- |
| Observes operation success/failure of `connect(...)` | Observes active lifecycle of the Channel |
| Has a failure branch and `cause()` | Receives no active callback if connect fails |
| Useful for caller, metrics, retry | Useful for handlers and per-Channel operations |
| Does not automatically guarantee protocol readiness | Also does not automatically guarantee TLS/handshake readiness |

**Avoid sending duplicate requests**: if `channelActive()` already sends PING and the connect success listener also sends PING, the server will receive two requests. Choose **a single place** to initiate application traffic, or enforce an explicit state gate/idempotency mechanism.

## 9. Timeouts of a TCP Client

Multiple timeouts serve different phases. You cannot rely solely on `CONNECT_TIMEOUT_MILLIS` to protect an entire request.

| Timeout | Start and End | Typical Implementation |
| --- | --- | --- |
| **DNS resolution** | From hostname resolution start to IP address or error | Dedicated resolver and timeout if needed |
| **TCP connect** | Connect initiation to established or error | `ChannelOption.CONNECT_TIMEOUT_MILLIS` |
| **TLS handshake** | Start of TLS to TLS handshake complete/fail | `SslHandler` and handshake timeout |
| **Application handshake** | HELLO until protocol is ready | Application scheduled task/`Promise` |
| **Read timeout** | No inbound reads within bounded interval | `ReadTimeoutHandler` |
| **Idle timeout** | No inbound/outbound I/O per policy | `IdleStateHandler` |
| **Per-request deadline** | Request sent until matching response/ACK | Timer keyed by request ID |
| **Shutdown grace** | Application shutdown start until resources are clean | Channel and EventLoopGroup management |

### 9.1. CONNECT_TIMEOUT_MILLIS

~~~java
bootstrap.option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000);
~~~

If TCP connect does not complete before the threshold, the Future may fail with `ConnectTimeoutException`. However, **connection refused** usually occurs faster without waiting for the full timeout. This is a timeout for the **connect operation**, which does not mean reads will automatically time out after 3000 ms.

### 9.2. ReadTimeoutHandler

~~~java
pipeline.addLast("readTimeout",
    new ReadTimeoutHandler(5, TimeUnit.SECONDS));
~~~

This handler monitors the duration with **no inbound read activity**. It is useful for detecting a silent connection, but differs from a specific request's deadline.

Suppose a request waits for 10 seconds while the server continuously sends small heartbeats every second. Read timeout may not trigger because inbound data keeps arriving, even though the request itself has already exceeded its deadline. Therefore, **per-request timeouts** should be controlled independently when the protocol has request IDs.

### 9.3. DNS Timeouts

If passing a hostname instead of an IP, the connect operation may include a **DNS resolution** step before obtaining a socket address. DNS resolution does not necessarily share the same time limit as TCP connect, depending on the resolver and API used. Track **DNS latency** and **TCP connect latency** separately when accurate SLOs are required.

### 9.4. Do not use Thread.sleep on the EventLoop as a timeout

Wrong:

~~~java
connectFuture.addListener((ChannelFutureListener) f -> {
    Thread.sleep(3000); // WRONG: may block the EventLoop.
});
~~~

Proper scheduling or listener usage:

~~~java
ScheduledFuture<?> deadline = group.next().schedule(
    () -> onTimeout(),
    3, TimeUnit.SECONDS);
~~~

`onTimeout()` is an application callback; it must inspect current state and cancel/close the operation per policy. **Never schedule a timeout and forget to cancel the timer on success/failure**, because a late timer can mistakenly close a healthy connection.

## 10. From TCP Connect to Application Readiness

In real systems, **`TCP_CONNECTED`** is only one step:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONNECTING: bootstrap.connect()
    CONNECTING --> TCP_CONNECTED: connectFuture success
    CONNECTING --> FAILED: connectFuture failure / cancel
    TCP_CONNECTED --> TLS_HANDSHAKING: TLS enabled
    TCP_CONNECTED --> APP_HANDSHAKING: plaintext protocol
    TLS_HANDSHAKING --> APP_HANDSHAKING: TLS handshake success
    TLS_HANDSHAKING --> FAILED: handshake failure
    APP_HANDSHAKING --> READY: protocol negotiation success
    APP_HANDSHAKING --> FAILED: reject / timeout
    READY --> CLOSED: remote close / local close
    FAILED --> CLOSED: cleanup
~~~

If the protocol does not use TLS or an application handshake, it can transition directly from TCP_CONNECTED to READY per application rules. **Do not send credentials, sensitive application commands, or requests requiring session readiness when only TCP_CONNECTED has been reached**.

### EventLoop and Memory Visibility

I/O callbacks on a Channel typically execute on the EventLoop assigned to that Channel; mutable session state should not be shared unsynchronized across multiple threads. When another worker thread wants to send data:

~~~java
channel.eventLoop().execute(() -> {
    if (channel.isActive() && sessionIsReady()) {
        channel.writeAndFlush(message);
    }
});
~~~

`sessionIsReady()` and `message` are application state/objects. Scheduling onto the EventLoop keeps state management consistent, but **does not eliminate all races**: the Channel can still close right after the check, so you must still monitor **writeFuture**.

When offloading processing to an executor outside the EventLoop, do not pass a `ByteBuf` across thread boundaries without managing its reference count. Where possible, decode into an immutable POJO and pass the POJO to reduce ownership risk.

## 11. Closing Channels, Shutting Down EventLoopGroup, and Handling Lifecycle Errors

### 11.1. Who owns which resource?

| Resource | When created? | Who must clean it up? |
| --- | --- | --- |
| `EventLoopGroup` | When creating the TCP client runtime | Component owning the runtime; calls `shutdownGracefully()` |
| `Bootstrap` | When configuring the client | A configuration object; has no separate `close()` |
| `Channel` | When `connect()` creates a Channel | Close on completion, failure, stop, or timeout per policy |
| Outbound `ByteBuf` | When encoder or caller allocates it | Ownership transfers to Netty on write; do not double-release |
| Retry/request timer | When scheduled | Cancel when no longer needed or on stop |
| Pending request Promise | When sending a request expecting a response | Complete successfully or with failure on close/timeout |
| Session/Authentication state | After TCP/TLS/app handshake | Clean up on Channel inactive |

`shutdownGracefully()` is **asynchronous**: it returns a Future representing the shutdown result. In a CLI demo, you can call `.sync()` on the main thread so the program does not exit while Netty threads remain. In long-lived servers/services, shut down according to the application's lifecycle and await on an appropriate management thread.

### 11.2. Closing a Channel is not shutting down the Group

~~~java
Channel channel = connectFuture.channel();
channel.close();              // Closes one Channel.

group.shutdownGracefully();   // Stops the entire group when no longer needed.
~~~

In connection pools or with multiple outbound TCP connections, **do not shut down the EventLoopGroup after each Channel close**. Use an appropriately shared group, close individual Channels as needed, and shut down the group once when stopping the entire client service.

### 11.3. Do not call `closeFuture().sync()` inside the EventLoop

Wrong:

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    // WRONG: blocks the thread processing I/O for this Channel.
    ctx.channel().closeFuture().syncUninterruptibly();
}
~~~

Right:

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    ctx.channel().closeFuture().addListener(
        (ChannelFutureListener) closed ->
            System.out.println("Closed: " + closed.channel().id()));
    ctx.fireChannelActive();
}
~~~

Note: the close callback is used for **non-blocking** logging and state cleanup. Only a dedicated management thread outside the EventLoop should wait with `.sync()` if the application requires a synchronization point.

### 11.4. Pipeline failures differ from connect failures

A TCP connection that already succeeded can still encounter:

- The peer actively closing the connection.
- Read timeout due to no response.
- Protocol decoder encountering a malformed frame.
- TLS handshake failure.
- Outbound write failure.
- Application request timeout or session expiration.

**Do not record all these errors as `connect_failed`**. Classify the phase in which they occurred and use `channelInactive`, `exceptionCaught`, writeFuture, or request deadlines to record them accurately.

## 12. Connection Retries: When Should and Shouldn't You Retry?

A production client often needs to reconnect if a server restarts or the network drops. However, unbounded retries can cause many clients to hammer an already overloaded server simultaneously.

### 12.1. Classify Errors Before Retrying

| Situation | Should retry? | Explanation |
| --- | --- | --- |
| TCP connection refused due to temporary server stop | Yes, with backoff and cap | Server may come back up |
| Connect timeout or transient routing error | Possibly | Bound total time, avoid retry storms |
| Temporary DNS lookup failure | Possibly | Distinguish transient failures from misconfigured hostnames |
| Wrong hostname/port due to configuration | Should not retry indefinitely | Fix configuration |
| TLS certificate validation failure | Do not downgrade security to retry | Fix trust/identity or configuration |
| Application handshake version rejection | Do not retry identically forever | Client/server incompatibility |
| Authentication rejected | Do not spam retries | Refresh token/credentials per policy |
| Server returns overload/retry-after | Retry per server policy | Respect backoff/retry-after, circuit breaker |

### 12.2. Exponential Backoff with Jitter

A simple policy:

\[
\text{baseDelay}(n)
= \min(\text{maxDelay},\ \text{initialDelay}\times 2^{n-1})
\]

Then choose a random delay within a range around `baseDelay` so multiple clients do not retry at the exact same time.

Example:

| Failure # | Base delay | Example jitter |
| ---: | ---: | --- |
| 1 | 200 ms | 100–200 ms |
| 2 | 400 ms | 200–400 ms |
| 3 | 800 ms | 400–800 ms |
| 4 | 1,600 ms | 800–1,600 ms |
| 5 | 3,200 ms | 1,600–3,200 ms |

These delays **illustrate configuration**, not mandatory values. Production picks them based on SLOs, server load, timeout bounds, and error types. Keep total attempts or total deadline bounded.

### 12.3. A Non-Blocking Retry Implementation

To avoid state races, the example routes all state mutations of the retry controller onto **a single coordinating EventLoop**. `Bootstrap` and `EventLoopGroup` are created externally; the controller does not shut down the group itself if it is a shared resource.

**RetryingConnector.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.EventLoop;
import io.netty.channel.EventLoopGroup;

import java.net.SocketAddress;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;

final class RetryingConnector {
    private static final int MAX_ATTEMPTS = 5;

    private final Bootstrap bootstrap;
    private final EventLoop controlLoop;
    private final SocketAddress remote;
    private final Consumer<Channel> onConnected;
    private final Consumer<Throwable> onFailed;

    // These fields are only read/written on controlLoop.
    private int attempts;
    private boolean stopped;
    private ChannelFuture currentConnect;
    private ScheduledFuture<?> retryTimer;

    RetryingConnector(Bootstrap bootstrap, EventLoopGroup group,
                      SocketAddress remote,
                      Consumer<Channel> onConnected,
                      Consumer<Throwable> onFailed) {
        this.bootstrap = bootstrap;
        this.controlLoop = group.next();
        this.remote = remote;
        this.onConnected = onConnected;
        this.onFailed = onFailed;
    }

    void start() {
        controlLoop.execute(this::attemptConnect);
    }

    void stop() {
        controlLoop.execute(() -> {
            stopped = true;
            if (retryTimer != null) {
                retryTimer.cancel(false);
                retryTimer = null;
            }
            if (currentConnect != null) {
                // Do not use sync(): only initiate async close.
                currentConnect.channel().close();
            }
        });
    }

    private void attemptConnect() {
        if (stopped) return;

        attempts++;
        final int attemptNumber = attempts;
        ChannelFuture f = bootstrap.connect(remote);
        currentConnect = f;

        f.addListener((ChannelFutureListener) done -> {
            // Listener may run on a different EventLoop than controlLoop.
            controlLoop.execute(
                () -> handleResult(done, attemptNumber));
        });
    }

    private void handleResult(ChannelFuture result, int attemptNumber) {
        if (stopped) {
            result.channel().close();
            return;
        }

        if (result.isSuccess()) {
            onConnected.accept(result.channel());
            return;
        }

        Throwable cause = result.cause();
        if (result.isCancelled() || attemptNumber >= MAX_ATTEMPTS) {
            onFailed.accept(cause != null
                ? cause
                : new IllegalStateException("Connect cancelled"));
            return;
        }

        long exponential = 200L << Math.min(attemptNumber - 1, 4);
        long baseDelayMs = Math.min(exponential, 5000L);
        long delayMs = ThreadLocalRandom.current().nextLong(
            baseDelayMs / 2, baseDelayMs + 1);

        retryTimer = controlLoop.schedule(
            this::attemptConnect, delayMs, TimeUnit.MILLISECONDS);
    }
}
~~~

**Usage conditions:** Do not shut down `EventLoopGroup` while the controller still has retry timers; call `stop()` and coordinate stopping the group according to lifecycle. If a `bootstrap.connect(...)` call throws synchronously due to misconfiguration before returning a future, the caller must catch/close and report the error rather than retrying blindly. The callbacks `onConnected`/`onFailed` must be fast, non-blocking, and have an exception-handling policy of their own.

This is **retry when connection has not succeeded yet**, not automatic retry of arbitrary business requests after a connection drops. A request like "transfer funds" may already have been processed by the server while the client lost the response; resending the raw request without an idempotency key can cause duplicate execution.

### 12.4. After a Connection Has Succeeded

The controller above finishes its job once `onConnected` is called. If reconnection is needed when a **Channel was previously active and then closed**, design a separate session management layer to:

1. Monitor `channel.closeFuture()`.
2. Distinguish intentional shutdown from unexpected close.
3. Prevent a Channel from spawning multiple overlapping reconnect timers.
4. Allocate a new Channel on every connect; never try to call `connect()` again on a closed Channel.
5. Create fresh stateful decoders, TLS handlers, and per-connection application state.
6. Avoid resending pending requests without an idempotency/correlation policy.

## 13. Observing Connect: Logs, Metrics, and Tracing

### 13.1. Measuring Latency by Exact Phase

~~~java
long startNanos = System.nanoTime();
ChannelFuture future = bootstrap.connect(host, port);

future.addListener((ChannelFutureListener) result -> {
    long elapsedNanos = System.nanoTime() - startNanos;
    long elapsedMillis =
        TimeUnit.NANOSECONDS.toMillis(elapsedNanos);

    if (result.isSuccess()) {
        System.out.println("connect_success duration_ms=" + elapsedMillis);
    } else if (result.isCancelled()) {
        System.out.println("connect_cancelled duration_ms=" + elapsedMillis);
    } else {
        System.out.println("connect_failed duration_ms=" + elapsedMillis
            + " error_type=" + classify(result.cause()));
    }
});
~~~

`classify(Throwable)` is an application-written helper to group failure causes. Use **`System.nanoTime()`** for measuring elapsed time; do not subtract `System.currentTimeMillis()` directly if you want to avoid effects of system clock adjustments.

### 13.2. Useful Metrics

| Metric | Type | Purpose |
| --- | --- | --- |
| `tcp_connect_attempts_total` | Counter | Number of connect attempts initiated |
| `tcp_connect_success_total` | Counter | Number of successful connects |
| `tcp_connect_failures_total{reason}` | Counter | Breakdown of refused/timeout/DNS/other |
| `tcp_connect_duration_seconds` | Histogram | p50/p95/p99 connect latency |
| `tcp_connections_active` | Gauge | Current number of active Channels |
| `tcp_connects_inflight` | Gauge | Number of unfinished connects |
| `tcp_connection_retries_total` | Counter | Reconnect frequency |
| `tcp_channel_lifetime_seconds` | Histogram | Connection lifetime |
| `tcp_write_failures_total` | Counter | Outbound write errors |
| `tcp_read_timeouts_total` | Counter | Active connections not receiving readable data |
| `eventloop_pending_tasks` | Gauge (if appropriate metric) | EventLoop task backlog |

Tag by **service/cluster/target-group**; avoid attaching ephemeral ports, request IDs, or individual raw IPs as labels if doing so causes **high cardinality**. In logs, you may record Channel IDs and remote addresses per security policy, but avoid logging credentials/tokens or sensitive payloads.

### 13.3. Tracing Connect and Request Separately

~~~text
client.operation
  |
  +-- dns.resolve (if hostname)
  +-- tcp.connect
  +-- tls.handshake (if TLS enabled)
  +-- application.handshake (if needed)
  +-- request.write
  +-- response.wait
  +-- response.decode
~~~

A trace showing "request timeout 30 seconds" that only logs `tcp.connect=5 ms` is insufficient for investigating if the rest stalled due to the server or a queue. Keep separate spans/milestones.

### 13.4. Key Events for Failure Investigation

In listeners and the pipeline, log:

- `connect_start`, `connect_success`, or `connect_failed`.
- Channel ID, target group, attempt number, and latency.
- Exception class and message filtered of sensitive data.
- TLS handshake success/failure separately.
- `channelInactive` and close timestamp.
- Active connect retry policy and reason for stopping retries.
- Number of outstanding requests when the Channel closes.

Do not perform heavy synchronous logging inside the EventLoop; prefer appropriate log levels, sampling, and async appenders under high traffic.

## 14. TLS: TCP Connected Does Not Mean a Secure Channel Is Ready

If the server requires TLS, **TCP connect success only means the socket is connected**. The client must still wait for the TLS handshake to succeed before sending application data requiring confidentiality.

A basic pipeline:

~~~java
SslContext tlsContext = SslContextBuilder.forClient().build();

bootstrap.handler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        SslHandler ssl = tlsContext.newHandler(ch.alloc(), host, port);
        ch.pipeline().addLast("tls", ssl);
        ch.pipeline().addLast("frame",
            new LineBasedFrameDecoder(4096));
        ch.pipeline().addLast("decoder",
            new StringDecoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast("encoder",
            new StringEncoder(StandardCharsets.UTF_8));
        ch.pipeline().addLast("business",
            new ClientMessageHandler());
    }
});
~~~

This requires importing `SslContext`, `SslContextBuilder`, `SslHandler` from `io.netty.handler.ssl.*` plus the codec/channel classes seen earlier. Initialize the TLS context before creating Channels; `SslHandler` is a **per-Channel instance**—never share a stateful SslHandler.

Connect and TLS listeners:

~~~java
ChannelFuture connect = bootstrap.connect(host, port);

connect.addListener((ChannelFutureListener) tcp -> {
    if (!tcp.isSuccess()) {
        reportTcpConnectFailure(tcp.cause());
        return;
    }

    Channel ch = tcp.channel();
    SslHandler ssl = ch.pipeline().get(SslHandler.class);

    ssl.handshakeFuture().addListener(tls -> {
        if (tls.isSuccess()) {
            // If protocol requires application handshake, wait for it too.
            ch.writeAndFlush("PING\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        } else {
            reportTlsHandshakeFailure(tls.cause());
            ch.close();
        }
    });
});
~~~

`reportTcpConnectFailure` and `reportTlsHandshakeFailure` are application functions. **Do not replace the trust manager with a "trust all certificates" implementation in production**. The client must perform **certificate chain validation and hostname verification** according to security requirements; pass the proper hostname when creating the TLS handler and verify endpoint identification configuration. With JDK SSLEngine, `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` can be configured where appropriate; details depend on the deployed `SslProvider`.

### ALPN and Application Handshake

If a server supports multiple protocols on one TLS port, ALPN can select the protocol identifier during the TLS handshake. If the protocol also negotiates versions/capabilities at the application layer, only transition to application READY after both the **TLS handshake** and **application handshake** succeed.

Never reuse `connectFuture.isSuccess()` as a "TLS verified" state.

## 15. Backpressure, ByteBuf, and Writing Data After Connect

### 15.1. Write Success Does Not Mean Server Processed the Request

After connect:

~~~java
channel.writeAndFlush("PING\n")
    .addListener((ChannelFutureListener) write -> {
        if (!write.isSuccess()) {
            System.err.println("Write failed: " + write.cause());
            write.channel().close();
        }
    });
~~~

If `writeFuture` succeeds, Netty's write operation has completed per contract, but the application still needs a **response/ACK** if it wants to know the server received and processed PING.

### 15.2. When the Client Sends Faster Than the Network Drains

A Channel has an **outbound buffer**. If the application pushes messages into the buffer faster than the transport flushes them out, pending bytes can grow.

~~~java
bootstrap.option(ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

Monitor `channel.isWritable()` and `channelWritabilityChanged(...)` to throttle the producer. Watermarks are **not an absolute hard cap on memory**, because a producer can still keep enqueueing indefinitely. You also need limits on outstanding requests/bytes and bounded queues at the application layer.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();
    updateProducerDemand(writable);
    ctx.fireChannelWritabilityChanged();
}
~~~

`updateProducerDemand` is an application function. Do not use a `while (!channel.isWritable())` loop or `Thread.sleep(...)` inside the EventLoop to wait.

### 15.3. Ownership When Sending Your Own ByteBuf

If calling:

~~~java
ByteBuf payload = Unpooled.copiedBuffer(
    "PING\n", StandardCharsets.UTF_8);
channel.writeAndFlush(payload)
    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

ownership of the buffer has been transferred to the outbound pipeline. **Do not call `payload.release()` right after `writeAndFlush`**, and do not release it again in the write listener merely because the write finished. Netty manages the outbound path and releases it per contract.

If ownership has not yet been transferred because an error occurred before `writeAndFlush`, the code that allocated the buffer must clean it up in that branch. If taking a ByteBuf from `EmbeddedChannel.readOutbound()`, **the test receives ownership** and must release it.

### 15.4. Clients Can Also Fall Behind on Inbound

If the client cannot read/decode responses quickly enough, the server may experience backpressure and sender-side buffers can grow. With Netty, `AUTO_READ`, `channel.read()`, and downstream demand can be used as part of a complete policy. Never disable `AUTO_READ` and forget to re-enable it: the connection can stall forever.

## 16. A Small TCP Server to Test Local Connections

This server example is solely for learning **connect and single-request exchange**. Place it in a Java project using the same Netty 4.1.x version.

**TcpPingServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class TcpPingServer {
    static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String request) {
            if ("PING".equals(request)) {
                ctx.writeAndFlush("PONG\n")
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            } else {
                ctx.writeAndFlush("ERR\n")
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Server error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();
                        p.addLast("lineFrame",
                            new LineBasedFrameDecoder(4096));
                        p.addLast("decoder",
                            new StringDecoder(StandardCharsets.UTF_8));
                        p.addLast("encoder",
                            new StringEncoder(StandardCharsets.UTF_8));
                        p.addLast("business", new RequestHandler());
                    }
                });

            Channel listening = bootstrap.bind("127.0.0.1", 9000)
                .sync() // Only main thread waits.
                .channel();
            System.out.println("TCP server listening on 9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### Testing Two Cases

**Case 1 — Server running:** run `TcpPingServer` then run `TcpPingClient`. The client should report connect success, receive `PONG`, and close.

**Case 2 — No server:** stop the server, then rerun the client. The listener should report **connect failure**. On localhost, the error is typically `ConnectException: Connection refused`, though exact exception types/timings depend on the OS and environment.

**Do not use this example verbatim for a public service**: it lacks authentication/TLS, rate limiting, version negotiation, health probes, and production deployment policies.

## 17. Testing: EmbeddedChannel vs. TCP Integration Tests

### 17.1. EmbeddedChannel tests the pipeline, not real TCP connects

`EmbeddedChannel` is an in-memory Channel. It is suitable for verifying `LineBasedFrameDecoder`, `StringDecoder`, handlers, and ownership logic; **it does not prove the result of `Bootstrap.connect(...)` over a real TCP socket**.

Example test for fragmented inbound data:

**TcpClientFramingTest.java**

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class TcpClientFramingTest {
    @Test
    void fragmentedResponseBecomesOneMessage() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(64),
            new StringDecoder(StandardCharsets.UTF_8));

        try {
            channel.writeInbound(
                Unpooled.copiedBuffer("PO", StandardCharsets.UTF_8));
            assertNull(channel.readInbound()); // Missing newline.

            channel.writeInbound(
                Unpooled.copiedBuffer("NG\n", StandardCharsets.UTF_8));
            assertEquals("PONG", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void twoResponsesInOneReadBecomeTwoMessages() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(64),
            new StringDecoder(StandardCharsets.UTF_8));
        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                "PONG\nOK\n", StandardCharsets.UTF_8));

            assertEquals("PONG", channel.readInbound());
            assertEquals("OK", channel.readInbound());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

These tests prove the client decodes **logical responses** properly rather than relying on raw read boundaries.

### 17.2. TCP Integration Test: Creating a Real Listener on an Ephemeral Port

The next test creates a local TCP server on **port 0** so the OS picks an available port. The client connects to the real address, awaits `connectFuture` on the **JUnit test thread**, verifies `isSuccess()`, and closes resources in `finally`.

**TcpConnectIntegrationTest.java**

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class TcpConnectIntegrationTest {
    @Test
    void connectFutureReportsSuccessForListeningServer() throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        EventLoopGroup clients = new NioEventLoopGroup(1);

        Channel listener = null;
        Channel clientChannel = null;
        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        // A separate handler per accepted Channel.
                        child.pipeline().addLast(
                            new ChannelInboundHandlerAdapter());
                    }
                });

            listener = server.bind("127.0.0.1", 0)
                .sync() // JUnit test thread, not EventLoop.
                .channel();

            InetSocketAddress address =
                (InetSocketAddress) listener.localAddress();

            Bootstrap client = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new ChannelInboundHandlerAdapter());
                    }
                });

            ChannelFuture connect = client.connect(address);
            clientChannel = connect.channel();

            assertTrue(connect.await(5, TimeUnit.SECONDS),
                "Connect Future did not finish");
            assertTrue(connect.isSuccess(),
                () -> "Connect failure: " + connect.cause());
            assertTrue(clientChannel.isActive());
        } finally {
            if (clientChannel != null) {
                clientChannel.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clients.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Calling `await`/`sync` in a JUnit test here is acceptable because the JUnit thread is separate from the EventLoop. In **Netty handlers/listeners**, do not copy this waiting habit. This test only verifies TCP connect success when a listener is present; it does not verify codecs, TLS handshakes, or request/response exchanges.

### 17.3. Testing Failure Listeners Without a Socket

To test the **branch logic inspecting `ChannelFuture` failure**, you can use `DefaultChannelPromise` on an `EmbeddedChannel`, set a simulated cause, and verify that the listener observed the error:

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.DefaultChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.net.ConnectException;
import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.jupiter.api.Assertions.*;

class TcpConnectFailureListenerTest {
    @Test
    void failureFutureHasCauseAndDoesNotReportSuccess() {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicBoolean observed = new AtomicBoolean(false);
        try {
            DefaultChannelPromise promise =
                new DefaultChannelPromise(channel);

            promise.addListener((ChannelFutureListener) future -> {
                assertFalse(future.isSuccess());
                assertNotNull(future.cause());
                assertTrue(future.cause() instanceof ConnectException);
                observed.set(true);
            });

            promise.setFailure(new ConnectException("Simulated refused"));
            channel.runPendingTasks();
            assertTrue(observed.get());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Limitation:** this tests **Future/listener logic**, not a real connect failure. To test transport-level connect timeouts, refusals, or DNS failures, use a controlled integration environment. Avoid writing a test that connects to a "port guaranteed to be closed" and assuming it is deterministic on every machine; another process might bind that port and firewalls can alter the actual error.

### 17.4. Recommended Test Matrix

| Scenario | Test Level | Expected Outcome |
| --- | --- | --- |
| Server listening on localhost | TCP integration | ConnectFuture success |
| No listener on target port | Controlled TCP integration | ConnectFuture failure, non-null `cause` |
| Target does not respond to SYN | Controlled network test | Connect timeout and cleanup |
| Unresolvable DNS name | DNS integration | Failure properly classified |
| Response frame split across reads | EmbeddedChannel | One complete String |
| Two responses in one raw ByteBuf | EmbeddedChannel | Two separate Strings |
| Server closes immediately after connect | TCP integration | `channelInactive`, pending requests fail |
| Server replies too slowly | Timeout integration | Request/read deadline applied |
| Invalid TLS certificate | TLS integration | Handshake failure, no sensitive data sent |
| Outbound buffer blocked/slow reader | Load/integration | Backpressure and bounded queue |
| EventLoopGroup shutdown while retry pending | Lifecycle integration | Timer cancelled, no new connects spawned |

## 18. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Calling `bootstrap.connect(...)` and immediately printing "Connected" | False success reporting | Record via `connectFuture` success |
| Checking only `future.isDone()` | Treats failure/cancellation as success | Use `isSuccess`, `isCancelled`, `cause` |
| Calling `connectFuture.sync()` on EventLoop | Can deadlock/block | Listeners and callbacks |
| Sending request in both `channelActive` and connect listener | Duplicate sends | Single point initiating traffic |
| Sending credentials as soon as TCP is connected | TLS/app handshake may not be complete | Gate on protocol readiness |
| Treating each `channelRead` as one response | Lost data, broken parsing | Framing decoder |
| Having only a connect timeout | Connection hangs if server sends no data | Separate read/request deadlines |
| Logging all errors as `connect_failed` | Metrics fail to pinpoint issue | Classify DNS/TCP/TLS/read/write/app |
| Retrying continuously with no delay | Retry storm, CPU/network spike | Bounded exponential backoff + jitter |
| Reusing a closed Channel to reconnect | Broken Channel lifecycle | Create a new Channel per attempt |
| Shutting down the group after each Channel close | Other connections disrupted | Shared group, shut down per service |
| Not shutting down EventLoopGroup | Leaked Netty threads | `shutdownGracefully` per lifecycle |
| Not failing pending requests on `channelInactive` | Promises/timeouts hang | Fail pending requests and clean up |
| Treating `writeFuture` success as server processed | Lost/duplicated transactions | Response/ACK + request ID |
| Releasing ByteBuf right after `writeAndFlush` | Double release/use-after-free | Transfer ownership to outbound pipeline |
| Buffering data unbounded when `!isWritable()` | Direct memory growth | Bounded queue, demand/backpressure |
| Using `SO_KEEPALIVE` instead of heartbeat | OS detects dead peers too slowly | Application heartbeat/read timeout as required |
| Logging payloads/tokens on connect error | Sensitive data exposure | Log safe metadata and error class |

## 19. Production TCP Client Deployment Checklist

Before deploying a Netty client, confirm:

1. **Bootstrap:** transport, group, remote address, and socket options are intentionally configured.
2. **Future:** every connect attempt handles success/failure/cancellation, metrics, and failure causes.
3. **Timeouts:** DNS/TCP connect/TLS/app handshake/request deadlines are distinguished.
4. **Readiness:** business requests are never sent prematurely.
5. **Protocol framing:** inbound decoders handle partial/coalesced bytes.
6. **Threading:** no blocking on EventLoop; offload heavy work to a bounded executor.
7. **Ownership:** ByteBufs are released exactly once according to ownership, without drops/leaks.
8. **Retry:** bounded max attempts or overall deadline, jitter, stopping on non-recoverable errors.
9. **Lifecycle:** Channel close and Group shutdown match ownership levels.
10. **Pending requests:** closed Channels properly fail requests awaiting responses.
11. **Observability:** connect latency, failure reasons, active channels, retries, and event-loop lag.
12. **Security:** TLS trust + hostname validation, auth, and appropriate version negotiation.
13. **Tests:** EmbeddedChannel for decoders, TCP integration for connect, TLS integration if TLS enabled.
14. **Backpressure:** bounded outstanding bytes/requests and policies for slow clients/servers.

## 20. Hands-on Exercises

### Exercise A — Observing the Connect Result

Run `TcpPingServer` and `TcpPingClient`. Print timestamps right before `bootstrap.connect()` and inside `ChannelFutureListener`. Explain why `connect()` can return before the listener runs.

### Exercise B — Identifying the Failure Branch

Stop the server and run the client. Inspect `future.isSuccess`, `future.isDone`, `future.isCancelled`, and `future.cause`. Test a bad address in a safe controlled environment and note the differences among refusal, timeout, and DNS error. Do not assume every environment produces the exact same error type.

### Exercise C — Never Block the EventLoop

A developer writes:

~~~java
connectFuture.addListener((ChannelFutureListener) f -> {
    f.channel().closeFuture().syncUninterruptibly();
});
~~~

Explain the problem. Rewrite it using a `closeFuture` listener or by waiting on a coordinating thread outside the EventLoop.

### Exercise D — Read Timeout vs. Connect Timeout

Modify the server to accept connections without replying to PING. The client should connect successfully and then hit a read/request timeout. Explain why this error must not be reported as `tcp_connect_failed`.

### Exercise E — Bounded Reconnect

Add a maximum of five attempts, exponential backoff, and jitter. Verify:

- No two connect attempts unintentionally overlap.
- Each attempt uses its own Channel.
- After success, the retry timer stops.
- After stop, the timer spawns no new attempts.
- Do not retry endlessly when TLS certificates or application versions are incompatible.

### Exercise F — Framing

Feed inbound `PO`, then `NG\n` into an EmbeddedChannel. Verify only one `PONG` message is emitted. Then feed `PONG\nOK\n` in a single ByteBuf and verify two messages. Explain why this test needs no real TCP socket.

### Exercise G — TLS Readiness

Add `SslHandler` to the client pipeline and only send PING when `handshakeFuture` succeeds. Describe what happens when the TLS certificate is invalid and why certificate validation must never be disabled just to "let the client connect".

### Exercise H — Lost Response After Write Success

Suppose the client sends a non-idempotent command; `writeFuture` succeeds, but the server closes before returning a response. Does the client know whether the server processed the command? Design a request ID, idempotency key, and status lookup mechanism to handle uncertainty.

### Exercise I — Connection Pool and Lifecycle

A process maintains 500 TCP connections to multiple endpoints. Propose an ownership design for `EventLoopGroup` and the Channel pool. Explain why you should not create a new EventLoopGroup and immediately shut it down after every request.

### Exercise J — Observability

Design a dashboard covering connect attempts, success rate, p95/p99 latency, TLS handshake failures, active channels, retry rate, write failures, and request timeouts. Explain why alert thresholds must be based on **actual baselines/SLOs**, rather than picking a fixed number for all systems.

## 21. Self-Assessment Questions

1. How does `Bootstrap` differ from `ServerBootstrap`?
2. What type does `Bootstrap.connect()` return, and when does it succeed?
3. How do `future.isDone()` and `future.isSuccess()` differ?
4. Why is `future.cause()` important when connect fails?
5. If `connectFuture` is cancelled, should it be treated as success?
6. What roles do `NioEventLoopGroup` and `NioSocketChannel` play?
7. When is `ChannelInitializer` invoked?
8. How do `channelActive` and a connect listener differ?
9. Why shouldn't PING be sent in both `channelActive` and the connect listener?
10. Does `CONNECT_TIMEOUT_MILLIS` protect waiting for a response?
11. Why are separate timeouts needed for DNS/TLS/application handshakes?
12. How does `ReadTimeoutHandler` differ from a request deadline?
13. Does `writeFuture.isSuccess()` prove the server processed the request?
14. What event does `closeFuture()` represent?
15. Why is `sync()` allowed on main/test threads but dangerous on an EventLoop?
16. When should `shutdownGracefully()` be called?
17. Why do retries need backoff, jitter, and an attempt limit?
18. Why shouldn't a non-idempotent request be automatically resent after a disconnect?
19. Who releases an outbound ByteBuf after `writeAndFlush`?
20. Does `EmbeddedChannel` test a real TCP connect?
21. Why does a client still need a frame decoder even when expecting only one line `PONG`?
22. Is a TLS handshake failure the same as a TCP connect failure?
23. What should a client do when the outbound buffer is not writable?
24. Which key metrics help diagnose connect instability?

**Completion criteria:** Learners can build a Netty TCP client using **`Bootstrap + NioSocketChannel`**, track actual outcomes via **`ChannelFutureListener`**, handle success/failure/cancellation properly, send requests only when the protocol is ready, safely close Channels and shut down EventLoopGroups, and separately test **codecs with EmbeddedChannel** and **connections over real TCP sockets**.

## 22. References

- **Netty 4.1 — Bootstrap:** https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html — configuring and initiating client connections.
- **Netty 4.1 — ChannelFuture:** https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html — asynchronous I/O outcomes, listeners, sync, and await.
- **Netty 4.1 — ChannelFutureListener:** https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html — callback when a Future completes.
- **Netty 4.1 — Channel:** https://netty.io/4.1/api/io/netty/channel/Channel.html — active, writable, closeFuture, writeAndFlush.
- **Netty 4.1 — ChannelOption:** https://netty.io/4.1/api/io/netty/channel/ChannelOption.html — CONNECT_TIMEOUT_MILLIS, TCP_NODELAY, SO_KEEPALIVE, and write buffer options.
- **Netty 4.1 — NioEventLoopGroup:** https://netty.io/4.1/api/io/netty/channel/nio/NioEventLoopGroup.html — EventLoopGroup using NIO.
- **Netty 4.1 — NioSocketChannel:** https://netty.io/4.1/api/io/netty/channel/socket/nio/NioSocketChannel.html — TCP client Channel.
- **Netty 4.1 — ChannelPipeline:** https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html — inbound/outbound handler ordering.
- **Netty 4.1 — LineBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html — newline-based framing.
- **Netty 4.1 — ReadTimeoutHandler:** https://netty.io/4.1/api/io/netty/handler/timeout/ReadTimeoutHandler.html — inbound read timeout.
- **Netty 4.1 — IdleStateHandler:** https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html — idle events for connection monitoring.
- **Netty 4.1 — SslHandler:** https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html — TLS `handshakeFuture` and TLS events.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — testing pipelines without network sockets.
- **Netty — Reference counted objects:** https://netty.io/wiki/reference-counted-objects.html — retain/release and ownership when handling ByteBuf.
