# Sending Requests After the Channel Is Ready

When building a TCP client with Netty, the question "**When is it safe to send the first request?**" has different answers depending on the protocol. Calling `Bootstrap.connect(...)` only **starts** the asynchronous connection process. A successful connect `ChannelFuture` tells you the transport-layer connection is established; `channelActive` tells you the Channel is active. However, if TLS is used, the client must still wait for the **TLS handshake**. Even after TLS completes, a custom protocol may require exchanging `HELLO`/`READY`, authenticating, or negotiating a version before sending business requests.

Therefore, "the Channel is ready" must mean **reaching the exact readiness level required by the request**, not merely `channel.isActive() == true`. A well-built client models these steps explicitly, sends requests once preconditions are satisfied, detects failures and timeouts, cleans up resources on close, and never blocks the `EventLoop`.

This lesson belongs to the **TCP client** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. The module focuses on building asynchronous network clients/servers with Netty; understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing ByteBuf/reference counting, backpressure, TLS, EmbeddedChannel testing; and avoiding blocking the event loop. This lesson focuses on **sending requests after the Channel is ready**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Bootstrap.connect`, `ChannelFuture`, `channelActive`, `SslHandler.handshakeFuture()`, and **application protocol** readiness.
2. Explain why `channel.isActive()` does not prove the client is authenticated, version-negotiated, or that the server is ready.
3. Assemble a client pipeline with framing, decoder, encoder, and stateful business handler in the right order.
4. Send a negotiation message `HELLO` after transport/TLS readiness, and only send the `PING` request once the server replies `READY`.
5. Use `ChannelFutureListener`, `CompletableFuture`, and timeouts without calling `sync()/await()` inside the EventLoop.
6. Handle connect failure, TLS handshake failure, early server close, protocol mismatch, write failure, response timeout, and cleanup.
7. Design a bounded pending queue or fail-fast policy when requests arrive before application readiness.
8. Understand that `Channel.isWritable()` is a **backpressure** signal, not an authentication/application readiness signal.
9. Avoid duplicate requests on reconnect, and design idempotency and correlation IDs.
10. Test **never sending PING before READY**, outbound ordering, success/failure/close using `EmbeddedChannel`.

**Prerequisites:** Java, TCP, `Bootstrap`, `EventLoopGroup`, `ChannelPipeline`, `ByteBuf`, `ChannelFuture`, and Netty 4.x codecs. Illustrative code uses Java 11+, Netty 4.1, and JUnit 5.

## 2. "Ready" Consists of Multiple Milestones

A TCP client can pass through the following sequence:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> CONNECTING: Bootstrap.connect
    CONNECTING --> TRANSPORT_CONNECTED: connectFuture success / channelActive
    CONNECTING --> FAILED: connect failed or timed out
    TRANSPORT_CONNECTED --> TLS_HANDSHAKING: TLS enabled
    TRANSPORT_CONNECTED --> APP_NEGOTIATING: plaintext transport
    TLS_HANDSHAKING --> APP_NEGOTIATING: handshakeFuture success
    TLS_HANDSHAKING --> FAILED: handshake failed
    APP_NEGOTIATING --> APPLICATION_READY: READY received and validated
    APP_NEGOTIATING --> FAILED: protocol error / timeout
    APPLICATION_READY --> REQUEST_IN_FLIGHT: send request
    REQUEST_IN_FLIGHT --> COMPLETED: valid response
    REQUEST_IN_FLIGHT --> FAILED: write error / timeout / connection lost
    COMPLETED --> CLOSED: close or reuse
    FAILED --> CLOSED: cleanup
~~~

| Milestone | Netty Signal | Can Assert | **Cannot** Assert Yet |
| --- | --- | --- | --- |
| Start connect | `Bootstrap.connect(...)` returns `ChannelFuture` | An asynchronous connect operation was created | TCP is connected |
| TCP connect succeeded | Connect future `isSuccess()` | Socket/transport connect succeeded | TLS/application is ready |
| Channel active | `channelActive`, `Channel.isActive()` | Channel is active at the transport layer | Server sent a greeting or finished auth |
| TLS ready | `SslHandler.handshakeFuture().isSuccess()` | TLS handshake completed | Application protocol has been negotiated |
| Application ready | Valid `READY` received or equivalent protocol signal | Allowed to send requests valid in current state | Request will definitely succeed |
| Writable per outbound watermarks | `Channel.isWritable()` | Outbound buffer is below Netty's writable threshold | Protocol is ready or peer has read the data |

**An active connection is not necessarily "ready to send requests".** Depending on the protocol, requests may be permitted right after TCP connect, right after TLS handshake, after authentication, or after a server `READY` message. This lesson chooses the last one to clearly demonstrate blocking premature sends.

### 2.1. Connect Future and channelActive Have Distinct Roles

~~~java
ChannelFuture connectFuture = bootstrap.connect(host, port);

connectFuture.addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        // TCP/transport layer connected.
        // DO NOT infer application READY.
    } else {
        Throwable cause = future.cause();
        // Record connect failure, retry per policy if appropriate.
    }
});
~~~

`channelActive` is usually where the handler initiates the conversation once transport becomes active; the application handler manages handshake/readiness itself. Never write the same request in both the connect listener and `channelActive`, as that can cause a **duplicate send** and ordering issues.

### 2.2. channelActive Does Not Mean TLS Is Active

When `SslHandler` is present, TCP transport is active while the TLS handshake still needs to run. A TLS client needs to:

- Succeed at TCP connect.
- Verify the certificate/trust chain and **hostname** as required.
- Wait for `handshakeFuture` to succeed.
- Only then run application negotiation if the protocol requires it.

Never disable certificate/hostname verification just to make an example "connect easily". If the TLS handshake fails, the client must report an error and close the Channel—never silently fall back to plaintext requests.

## 3. Example Protocol: HELLO → READY → PING → PONG

We define a line protocol (UTF-8, each record terminated by `CRLF` or `LF`; this lesson uses `CRLF` when sending):

~~~text
Client TCP connect
Client -> Server: HELLO 1\r\n
Server -> Client: READY\r\n
Client -> Server: PING\r\n
Server -> Client: PONG\r\n
Client closes (one-shot demo)
~~~

**Precondition for sending business request `PING`:** only after the client receives the exact `READY` frame while in state `WAIT_READY`. `HELLO 1` is an application negotiation message, **not a business request gated by the readiness check**.

~~~mermaid
sequenceDiagram
    participant App as Client application
    participant N as Netty Client Handler
    participant S as TCP Server
    App->>N: Bootstrap.connect()
    N->>S: TCP SYN / connect
    S-->>N: TCP connected
    Note over N: channelActive != application READY
    N->>S: HELLO 1
    S-->>N: READY
    Note over N: Application readiness reached
    N->>S: PING
    S-->>N: PONG
    N-->>App: CompletableFuture complete("PONG")
    N->>S: close
~~~

### 3.1. Wire Format and Framing

Each message is a line of at most 1024 bytes. TCP can split one line across multiple reads or coalesce multiple lines into one read; therefore the client needs `LineBasedFrameDecoder` **before** `StringDecoder`.

~~~text
Inbound:
Socket bytes -> LineBasedFrameDecoder -> StringDecoder -> ReadyGatedClientHandler

Outbound:
ReadyGatedClientHandler -> StringEncoder -> Socket bytes
~~~

Netty outbound events flow **backward** through the pipeline. For `ctx.writeAndFlush("PING\r\n")` from `ReadyGatedClientHandler` to pass through `StringEncoder`, place the encoder **before the handler** in the pipeline.

## 4. Configuring Bootstrap for the TCP Client

`Bootstrap` is for a client connecting to one remote address, unlike `ServerBootstrap`, which binds a listener and uses `childHandler`.

~~~java
EventLoopGroup group = new NioEventLoopGroup(1);

Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
    .option(ChannelOption.TCP_NODELAY, true)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                .addLast("frame",
                    new LineBasedFrameDecoder(1024, true, true))
                .addLast("decode",
                    new StringDecoder(StandardCharsets.UTF_8))
                .addLast("encode",
                    new StringEncoder(StandardCharsets.UTF_8))
                .addLast("readyClient",
                    new ReadyGatedClientHandler(result));
        }
    });

ChannelFuture connectFuture =
    bootstrap.connect("127.0.0.1", 9000);
~~~

Here `result` is a caller-created `CompletableFuture<String>` to receive the response. This snippet is a configuration excerpt, not a complete class; Section 6 shows the full class.

### 4.1. Options That Do Not Solve Readiness Automatically

| Configuration | Solves | Does NOT Solve |
| --- | --- | --- |
| `CONNECT_TIMEOUT_MILLIS` | TCP connect timeout | TLS/app negotiation timeouts |
| `TCP_NODELAY` | Tunes TCP Nagle behavior | Whether requests match protocol state |
| `SO_KEEPALIVE` | OS-supported TCP keepalive | Application handshake/heartbeat |
| `WriteBufferWaterMark` | Writable backpressure | Whether server is READY |
| `AUTO_READ` | Channel read strategy | Whether requests can be sent before auth |
| `LineBasedFrameDecoder` | Line boundaries, size cap | Protocol meaning of READY/PONG |

**Connect timeout, TLS timeout, READY timeout, and response timeout are separate deadlines.** Using a single timeout for all phases frequently causes misdiagnosis or holds resources too long.

## 5. Designing a State Machine for a Single-Request Client

The illustrative handler processes exactly one `PING` and one `PONG` per connection. States:

| State | What Has Happened | What Is Permitted |
| --- | --- | --- |
| `NEW` | Handler has not received `channelActive` | No requests sent |
| `WAIT_TLS` | Channel active, TLS may still be handshaking | Proceed only on handshake success |
| `WAIT_READY` | Sent `HELLO 1`, awaiting `READY` | Do not send `PING` yet |
| `WAIT_PONG` | Received `READY` and enqueued `PING` | Awaiting `PONG` response |
| `DONE` | Valid response received | Complete future, close one-shot Channel |
| `FAILED` | Connect/handshake/protocol/write/timeout/close error | Complete exceptionally, clean up |

**Invariants to uphold:**

1. `PING` is written only on the valid `READY` transition path.
2. Each Channel issues at most **one** `PING` in the one-shot demo.
3. All errors complete the future exceptionally; never leave the caller hanging forever.
4. Timers are cancelled on phase changes or Channel inactive.
5. All internal state updates run on the Channel's EventLoop.
6. Never call `Future.get()`/`ChannelFuture.sync()` inside inbound handlers.
7. Inbound Strings are consumed by `SimpleChannelInboundHandler<String>`; ByteBufs created by the encoder are managed by the outbound pipeline.

## 6. Complete Client Code: Send PING Only After READY

This Netty 4.x Java example uses plaintext by default for easy inspection. If TLS is added, the handler detects `SslHandler` and waits for `handshakeFuture` before sending `HELLO`; trust/certificate configuration is covered in Section 9.

### 6.1. ReadyGatedClientHandler.java

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.ssl.SslHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.io.IOException;
import java.nio.channels.ClosedChannelException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class ReadyGatedClientHandler
        extends SimpleChannelInboundHandler<String> {

    private enum Phase {
        NEW, WAIT_TLS, WAIT_READY, WAIT_PONG, DONE, FAILED
    }

    private final CompletableFuture<String> result;
    private Phase phase = Phase.NEW;

    private ScheduledFuture<?> readyTimeout;
    private ScheduledFuture<?> replyTimeout;

    public ReadyGatedClientHandler(
            CompletableFuture<String> result) {
        this.result = result;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        phase = Phase.WAIT_TLS;

        SslHandler ssl = ctx.pipeline().get(SslHandler.class);
        if (ssl == null) {
            // Plaintext: transport active suffices to send HELLO,
            // but NOT yet enough to send business request PING.
            startHello(ctx);
        } else {
            // TLS: wait for handshake; do not send app HELLO early.
            ssl.handshakeFuture().addListener(future -> {
                if (!future.isSuccess()) {
                    fail(ctx, future.cause());
                    return;
                }

                Runnable sendHello = () -> startHello(ctx);
                if (ctx.executor().inEventLoop()) {
                    sendHello.run();
                } else {
                    ctx.executor().execute(sendHello);
                }
            });
        }

        ctx.fireChannelActive();
    }

    private void startHello(ChannelHandlerContext ctx) {
        if (!ctx.channel().isActive()
                || phase != Phase.WAIT_TLS
                || result.isDone()) {
            return;
        }

        phase = Phase.WAIT_READY;
        readyTimeout = ctx.executor().schedule(
            () -> fail(ctx, new IOException(
                "Application READY timeout")),
            5, TimeUnit.SECONDS);

        ctx.writeAndFlush("HELLO 1\r\n")
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    fail(ctx, future.cause());
                }
            });
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {

        switch (phase) {
            case WAIT_READY:
                if (!"READY".equals(line)) {
                    fail(ctx, new IOException(
                        "Expected READY, got: "
                            + safeProtocolToken(line)));
                    return;
                }

                cancel(readyTimeout);
                readyTimeout = null;

                phase = Phase.WAIT_PONG;
                replyTimeout = ctx.executor().schedule(
                    () -> fail(ctx, new IOException(
                        "PING response timeout")),
                    5, TimeUnit.SECONDS);

                // Send request ONLY after valid READY.
                ctx.writeAndFlush("PING\r\n")
                    .addListener((ChannelFutureListener) future -> {
                        if (!future.isSuccess()) {
                            fail(ctx, future.cause());
                        }
                    });
                return;

            case WAIT_PONG:
                if (!"PONG".equals(line)) {
                    fail(ctx, new IOException(
                        "Unexpected PING response: "
                            + safeProtocolToken(line)));
                    return;
                }

                cancel(replyTimeout);
                replyTimeout = null;

                phase = Phase.DONE;
                result.complete("PONG");
                ctx.close();
                return;

            default:
                // Reject messages arriving in invalid states.
                fail(ctx, new IOException(
                    "Message received in phase " + phase));
        }
    }

    private static String safeProtocolToken(String input) {
        // Never write raw payloads or sensitive data to logs.
        return input.length() <= 32
            ? input.replaceAll("[^A-Za-z0-9_-]", "?")
            : "(too long)";
    }

    private static void cancel(ScheduledFuture<?> future) {
        if (future != null) {
            future.cancel(false);
        }
    }

    private void cancelTimers() {
        cancel(readyTimeout);
        cancel(replyTimeout);
        readyTimeout = null;
        replyTimeout = null;
    }

    private void fail(
            ChannelHandlerContext ctx, Throwable cause) {
        if (phase == Phase.DONE || phase == Phase.FAILED) {
            return;
        }

        phase = Phase.FAILED;
        cancelTimers();

        result.completeExceptionally(
            cause == null ? new IOException("Unknown client failure") : cause);

        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelTimers();

        if (!result.isDone()) {
            phase = Phase.FAILED;
            result.completeExceptionally(
                new ClosedChannelException());
        }

        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        fail(ctx, cause);
    }
}
~~~

**Why doesn't this handler use `connectFuture` to send PING?** Because `connectFuture` only reflects TCP connect. The handler defines application readiness as receiving `READY` after `HELLO 1`, so sending the request happens directly at the `WAIT_READY → WAIT_PONG` transition.

### 6.2. ReadyTcpClient.java

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class ReadyTcpClient {

    public static void main(String[] args) throws Exception {
        EventLoopGroup group = new NioEventLoopGroup(1);

        try {
            CompletableFuture<String> response =
                new CompletableFuture<>();

            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .option(ChannelOption.TCP_NODELAY, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(
                                    1024, true, true))
                            .addLast("decode",
                                new StringDecoder(
                                    StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(
                                    StandardCharsets.UTF_8))
                            .addLast("request",
                                new ReadyGatedClientHandler(response));
                    }
                });

            ChannelFuture connecting =
                bootstrap.connect("127.0.0.1", 9000);

            connecting.addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    response.completeExceptionally(future.cause());
                }
                // Connect success DOES NOT send PING.
                // Handler sends request after receiving READY.
            });

            try {
                // Wait only on MAIN THREAD, never on EventLoop.
                System.out.println(
                    "Result: " + response.get(
                        12, TimeUnit.SECONDS));
            } catch (TimeoutException timeout) {
                // Enforce overall deadline covering connect/TLS/app.
                connecting.channel().close();
                throw timeout;
            } finally {
                connecting.channel().close();
            }
        } finally {
            // Wait only on main thread; do not block EventLoop.
            group.shutdownGracefully().sync();
        }
    }
}
~~~

### 6.3. Diagram of Asynchronous Calls

~~~mermaid
sequenceDiagram
    participant Main as Main thread
    participant Loop as Netty EventLoop
    participant Server as Server
    Main->>Loop: bootstrap.connect()
    Main->>Main: response.get(timeout) (outside EventLoop)
    Loop->>Server: TCP connect
    Server-->>Loop: connected
    Note over Loop: channelActive -> start HELLO
    Loop->>Server: HELLO 1
    Server-->>Loop: READY
    Loop->>Server: PING
    Server-->>Loop: PONG
    Loop-->>Main: complete response future
    Loop->>Server: close()
    Main->>Loop: shutdownGracefully()
~~~

### 6.4. Limitations of the Example

- Sends only **one request on one connection**; does not manage multiple concurrent in-flight requests.
- `System.out.println` and `response.get` sit on **main**, outside the EventLoop. When building an async library, return a `CompletionStage` to callers instead of forcing callers to block.
- `response.complete(...)` can run previously registered `thenApply` callbacks **directly on the EventLoop**; those callbacks must be lightweight or use `thenApplyAsync(..., executor)` with bounded capacity for heavy work.
- Individual READY and PONG deadlines are 5 seconds; overall deadline on main is 12 seconds. Tune per real load and environment.
- No automatic reconnect/retry. Section 11 explains issues to address before adding it.
- Does not handle authentication, message IDs, compression, or multi-request backpressure.
- TLS is not enabled; the handler includes a wait path if a properly configured `SslHandler` is added to the pipeline.

## 7. Minimal Server to Test the Protocol

The sample client needs a server implementing `HELLO 1 → READY` then `PING → PONG`. You can use a Netty server with the same line-based pipeline:

### 7.1. ReadyTcpServer.java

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
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ReadyTcpServer {

    private static final class ServerProtocolHandler
            extends SimpleChannelInboundHandler<String> {

        private boolean ready;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {

            if (!ready) {
                if (!"HELLO 1".equals(line)) {
                    ctx.writeAndFlush("ERR PROTOCOL\r\n")
                        .addListener(ChannelFutureListener.CLOSE);
                    return;
                }

                ready = true;
                ctx.writeAndFlush("READY\r\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                return;
            }

            if ("PING".equals(line)) {
                ctx.writeAndFlush("PONG\r\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            } else {
                ctx.writeAndFlush("ERR COMMAND\r\n")
                    .addListener(ChannelFutureListener.CLOSE);
            }
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(
                                    1024, true, true))
                            .addLast("decode",
                                new StringDecoder(
                                    StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(
                                    StandardCharsets.UTF_8))
                            .addLast("protocol",
                                new ServerProtocolHandler());
                    }
                });

            Channel listener = bootstrap
                .bind("127.0.0.1", 9000)
                .sync() // Main thread, not EventLoop.
                .channel();

            System.out.println(
                "Ready server listening on 127.0.0.1:9000");
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 7.2. Manual Testing

Run the server and client in two processes. A valid session produces:

~~~text
CLIENT OUT: HELLO 1
SERVER OUT: READY
CLIENT OUT: PING
SERVER OUT: PONG
CLIENT:     Result: PONG
~~~

If the server sends `READY` before the client sends `HELLO 1`, or returns `PONG` without a request, the client handler treats it as a protocol violation because a message arrived in an unexpected state.

**Note:** Java line protocols are easy to observe, but do not automatically handle authentication, rate limiting, complex version negotiation, or binary framing. Production needs a protocol spec, size limits, strict decoding where required, and clear state transitions.

## 8. Sending Requests From Outside the Handler: A Dedicated Readiness Future

The handler won't always send `PING` itself. In a multi-request client library, the application layer may call `client.send(request)`. That requires an **`applicationReady`** signal distinct from `connectFuture`.

Conceptual model:

~~~java
CompletableFuture<Channel> applicationReady =
    new CompletableFuture<>();

// Business handler completes this future on valid READY.
// ConnectFuture listener completes exceptionally only on TCP connect failure.

applicationReady.thenAccept(channel -> {
    // CompletableFuture callbacks can run on any thread.
    // Dispatch the write back to EventLoop to preserve state ordering.
    channel.eventLoop().execute(() -> {
        if (channel.isActive()) {
            channel.writeAndFlush("PING\r\n")
                .addListener(future -> {
                    if (!future.isSuccess()) {
                        // Fail caller future / clean up per request.
                    }
                });
        }
    });
});
~~~

This is a **pattern**, not a runnable class: `applicationReady` must be completed in the handler upon the application READY transition, and response futures plus timeouts are still needed. Never complete `applicationReady` merely because `connectFuture.isSuccess()` is true.

### 8.1. Where to Complete the Ready Future?

Inside the inbound handler:

~~~java
if (phase == Phase.WAIT_READY && "READY".equals(line)) {
    phase = Phase.READY;
    applicationReady.complete(ctx.channel());
}
~~~

From that point on, requests permitted by the protocol may be sent. Note that `CompletableFuture.complete` may execute dependent callbacks inline, so callbacks must not block the EventLoop. Use `whenCompleteAsync` with an appropriate executor for heavy work, while keeping Channel write operations ordered via the EventLoop.

### 8.2. The Readiness Future Must Fail on Every Error Path

If connect fails, TLS handshake fails, the server sends a bad greeting, a timeout fires, or the Channel closes before READY, call `completeExceptionally`. A future that never completes leaks memory in callers and hangs request queues.

## 9. TLS Client: Handshake Before Application Handshake

When TLS is needed, the start of the pipeline changes:

~~~text
Inbound:
socket ciphertext
 -> SslHandler
 -> LineBasedFrameDecoder
 -> StringDecoder
 -> ReadyGatedClientHandler

Outbound:
ReadyGatedClientHandler
 -> StringEncoder
 -> SslHandler
 -> socket ciphertext
~~~

### 9.1. Initializing SslHandler with Identity Verification

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import javax.net.ssl.SSLParameters;

// Create SslContext once at client startup.
// Default trust manager uses runtime trust anchors,
// or configure an environment-appropriate trust store.
SslContext sslContext = SslContextBuilder.forClient().build();

// Inside initChannel(SocketChannel ch):
SslHandler ssl = sslContext.newHandler(
    ch.alloc(), remoteHost, remotePort);

// Example using HTTPS-style endpoint identification.
// For other protocols, define the exact DNS/certificate
// identity verification policy per security requirements.
SSLParameters params = ssl.engine().getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
ssl.engine().setSSLParameters(params);

ssl.setHandshakeTimeoutMillis(5_000);

ch.pipeline().addLast("tls", ssl);
// Then add framing, string decoder/encoder, and business handler.
~~~

`remoteHost`/`remotePort` are the server hostname/port used in the client bootstrap. Pass the right hostname matching the certificate and SNI; never disable certificate verification or use a trust-all manager in production.

### 9.2. Coordinating Deadlines

| Stage | Completion Signal | Example Timeout |
| --- | --- | --- |
| TCP connect | Connect future | 3 s |
| TLS handshake | `SslHandler.handshakeFuture` | 5 s |
| App handshake | `READY` message | 5 s |
| Business request | `PONG` response | 5 s |
| Total operation | Caller deadline | Per SLA |

Timeouts may be sequential or overlapping; do not blindly sum them when computing SLAs if overlap exists. An **overall deadline** also guards against a stage failing to emit any signal due to a bug.

### 9.3. When the Server Protocol Allows Sending Early

Not every protocol uses `READY`. Some protocols allow sending requests immediately after TCP connect or TLS handshake. In those cases, gate only up to the corresponding milestone. **Do not invent an arbitrary READY step** if the server doesn't support it; this lesson uses a custom protocol to illustrate that readiness is governed by application rules.

## 10. Timeouts: Never Use sleep on the EventLoop

Four errors to distinguish:

~~~text
Connect timeout:
    TCP socket not yet established

Handshake timeout:
    TCP active, TLS not yet completed

Application READY timeout:
    TLS/transport ready, server has not sent a valid READY

Response timeout:
    request sent, no response received on time
~~~

Use `EventLoop.schedule` to enforce deadlines without blocking:

~~~java
ScheduledFuture<?> deadline =
    ctx.executor().schedule(() -> {
        if (!applicationReady) {
            ctx.close();
            // Fail readiness future with TimeoutException.
        }
    }, 5, TimeUnit.SECONDS);
~~~

Here `applicationReady` is an illustrative boolean/state; when READY arrives, cancel the deadline via `deadline.cancel(false)`. Place timeouts and cancel timers cleanly in `channelInactive`/`handlerRemoved` whenever state can terminate there.

### 10.1. Why ReadTimeoutHandler Is Not Enough

`ReadTimeoutHandler` detects the absence of inbound reads. However, if the peer trickles bytes without ever completing a `READY` frame, reads remain active and read timeout never triggers. For protocol negotiation, enforce an **absolute phase deadline**, not just an idle timeout.

### 10.2. Never Block the EventLoop Waiting for Connect/Ready

~~~java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    // WRONG: blocks the EventLoop.
    responseFuture.get();
    connectFuture.sync();
}
~~~

This can deadlock: the very same EventLoop is needed to process inbound `READY`/`PONG` for the future to complete. Use callbacks, state machines, timeouts, or offload legitimate blocking work onto another thread.

## 11. Reconnect and Retry: Do Not Send Duplicate Requests

Networks can reset, DNS can change, and servers can restart. When a connection fails, the client may reconnect; however, **reconnecting does not mean old requests can be safely retried**.

### 11.1. Separate Connection Attempts from Request Attempts

~~~text
connect attempt #1
    -> TCP connected
    -> application READY
    -> request ID=42 sent
    -> connection lost before response

The client cannot tell for sure whether:
  request ID=42 never reached the server?
  the server received it but hasn't processed it?
  the server already committed it and the response was lost?
~~~

Retrying requests with side effects—like payments, database writes, or state mutations—can cause duplicate execution. You need **idempotency keys**, request IDs, and server-side deduplication/transaction policies. For simple `PING`, retrying is usually safer, though still requires bounds.

### 11.2. Backoff and Jitter

A retry policy may use exponential backoff with jitter:

~~~text
retry #1: 200ms ± jitter
retry #2: 400ms ± jitter
retry #3: 800ms ± jitter
retry #4: 1600ms ± jitter
...
maxDelay = 5s, maxAttempts = 5
~~~

Never run `while(true) { bootstrap.connect(...); }` on the EventLoop. Use a scheduler, cap retry attempts, reset the state machine for each **new Channel**, and ensure caller futures are never completed twice.

### 11.3. Reconnecting After TLS or READY Failure

Do not retry only TCP connection refusals. TLS certificate errors or server version mismatches are usually configuration/protocol issues—**infinite retries will not fix them**. Classify errors:
- Transient: connection reset, server overload, network unavailable → consider retrying.
- Likely non-transient: bad certificate, unsupported version, authentication failure → fail fast and alert.
- Timeout: retry depending on SLA/idempotency and whether the server may have already processed the request.

## 12. Requests Arriving Before Readiness: Reject or Queue?

A client API is frequently called from multiple threads, even before connect finishes:

~~~java
client.send("GET ...");  // Channel is still CONNECTING
~~~

There are three main policies:

| Policy | Pros | Risks |
| --- | --- | --- |
| **Fail fast / reject** | Simple API, does not retain data long | Callers must retry when ready |
| **Bounded pending queue** | Client can accept early requests | Needs size limits, deadlines, cleanup, and ordering |
| **Return readiness future** | Callers explicitly compose futures | Callers may forget timeouts and error handling |

### 12.1. Bounded Pending Queue Pattern

~~~text
State CONNECTING / WAIT_READY:
   send(request)
      |
      +---- queue has space -> enqueue + deadline
      |
      +---- queue full -> fail request (backpressure)

On READY:
   dequeue in order
   write while Channel is active and writable
   maintain correlation ID per response

On FAILED / channelInactive:
   fail all pending futures
   release owned buffers
   cancel scheduled deadlines
~~~

Bound **message count**, **total pending bytes**, and **in-flight requests**; capping only item count does not protect against a single massive payload. Do not retain reference-counted ByteBufs across callbacks unless properly `retain`ed/copied with clear ownership; on reject/timeout/cancel, release the queue's owned reference.

### 12.2. Channel.isWritable Is Not Enough to Flush the Queue

`Channel.isWritable()` reflects outbound buffering, **not** protocol readiness. When the channel becomes non-writable, throttle producers and resume after `channelWritabilityChanged`, while still bounding the backlog. A protocol-ready client can still be **non-writable** due to a slow-reading peer.

### 12.3. With Multiple Concurrent Requests

If the protocol supports pipelining/multiplexing, the design needs:

- Message IDs or correlation keys.
- A bounded `requestId → CompletableFuture<Response>` map.
- Per-request timeouts, cancellation, and cleanup.
- Response ordering: sequential vs. out-of-order per protocol rules.
- Write queue rules when Channel is non-writable.
- Channel close handling: fail all remaining pending futures.
- Retry policies aligned with idempotency.

Never assume **one `channelRead` corresponds to one response**; TCP can fragment or coalesce bytes, so codecs need framing.

## 13. ByteBuf Ownership When Sending Requests

The `PING` example uses Strings, so `StringEncoder` creates the ByteBuf and Netty's outbound pipeline manages the handed-off message. For binary protocols, application code itself may allocate `ByteBuf`:

~~~java
ByteBuf request = ctx.alloc().buffer(8);
request.writeInt(4);
request.writeInt(1234);

// Once writeAndFlush accepts the request,
// ownership transfers to the outbound pipeline.
ctx.writeAndFlush(request)
    .addListener((ChannelFutureListener) future -> {
        if (!future.isSuccess()) {
            // Observe failure; DO NOT re-release the same buffer
            // already accepted and handled by the pipeline per contract.
        }
    });
~~~

### 13.1. When a Request Is Not Ready to Write Yet

If storing a ByteBuf in a pending queue, **the queue becomes the owner**. When flushing the queue, ownership transfers to outbound. If the queue rejects/cancels/closes before transfer, the queue must release it.

~~~text
allocate ByteBuf -> pending queue owns reference
                         |
                         +---- ready/write -> outbound owns reference
                         |
                         +---- timeout/cancel/fail -> queue releases
~~~

Do not call `release()` right after `channel.writeAndFlush(buffer)` once ownership has been handed off, or double-release/use-after-release bugs can occur. Never lose track of allocated ByteBufs sitting unwritten while waiting in `WAIT_READY`.

### 13.2. Never Reuse One ByteBuf Across Retries Without a New Owner

Once a ByteBuf is passed to the outbound pipeline, you cannot simply reuse it on the next reconnect attempt. To retry, reconstruct a fresh message from a snapshot/canonical representation or manage retained duplicates/copies with exact lifetimes. For large payloads, this consumes memory; measure and cap total in-flight bytes.

## 14. Testing with EmbeddedChannel

`EmbeddedChannel` lets you trigger lifecycle events and inspect outbound/inbound data without real sockets. The tests below use the exact handler from Section 6 without requiring a running server.

### 14.1. Test Class and Outbound Reader Helper

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ReadyGatedClientHandlerTest {

    private static String takeOutbound(EmbeddedChannel channel) {
        ByteBuf encoded = channel.readOutbound();
        assertNotNull(encoded);
        try {
            return encoded.toString(StandardCharsets.UTF_8);
        } finally {
            encoded.release();
        }
    }

    private static EmbeddedChannel makeChannel(
            CompletableFuture<String> result) {
        return new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new ReadyGatedClientHandler(result));
    }

    @Test
    void channelActiveSendsHelloButNotPing() {
        CompletableFuture<String> result = new CompletableFuture<>();
        EmbeddedChannel ch = makeChannel(result);
        try {
            assertEquals("HELLO 1\r\n", takeOutbound(ch));
            assertNull(ch.readOutbound()); // PING not sent yet.
            assertFalse(result.isDone());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void onlyReadyAllowsBusinessRequestToBeSent() {
        CompletableFuture<String> result = new CompletableFuture<>();
        EmbeddedChannel ch = makeChannel(result);
        try {
            assertEquals("HELLO 1\r\n", takeOutbound(ch));

            // Handler consumes inbound String, so no message
            // remains in EmbeddedChannel's inbound queue.
            assertFalse(ch.writeInbound("READY"));
            assertEquals("PING\r\n", takeOutbound(ch));
            assertNull(ch.readOutbound());
            assertFalse(result.isDone());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void pongCompletesFutureAndClosesOneShotChannel() {
        CompletableFuture<String> result = new CompletableFuture<>();
        EmbeddedChannel ch = makeChannel(result);
        try {
            assertEquals("HELLO 1\r\n", takeOutbound(ch));
            assertFalse(ch.writeInbound("READY"));
            assertEquals("PING\r\n", takeOutbound(ch));

            assertFalse(ch.writeInbound("PONG"));
            assertEquals("PONG", result.join());
            assertFalse(ch.isActive());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void unexpectedGreetingFailsBeforeSendingPing() {
        CompletableFuture<String> result = new CompletableFuture<>();
        EmbeddedChannel ch = makeChannel(result);
        try {
            assertEquals("HELLO 1\r\n", takeOutbound(ch));

            assertFalse(ch.writeInbound("PONG"));
            assertTrue(result.isCompletedExceptionally());
            assertFalse(ch.isActive());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void closeBeforeReadyFailsFuture() {
        CompletableFuture<String> result = new CompletableFuture<>();
        EmbeddedChannel ch = makeChannel(result);
        try {
            assertEquals("HELLO 1\r\n", takeOutbound(ch));
            ch.close();
            assertTrue(result.isCompletedExceptionally());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

**Explanation:**

- `EmbeddedChannel` triggers `channelActive` on creation; the handler enqueues `HELLO 1`.
- Before inbound `READY` arrives, the outbound queue contains **no `PING`**.
- After `READY`, the business request is enqueued exactly once.
- `PONG` completes the caller future and closes the Channel.
- Protocol mismatch or closing before READY completes the caller future exceptionally.
- ByteBufs pulled from `readOutbound` are released by the test; `finishAndReleaseAll` cleans up any remaining queued messages.

### 14.2. Testing Multiple Independent Connections

~~~java
@Test
void eachConnectionNegotiatesReadinessIndependently() {
    CompletableFuture<String> firstResult = new CompletableFuture<>();
    CompletableFuture<String> secondResult = new CompletableFuture<>();

    EmbeddedChannel first = makeChannel(firstResult);
    EmbeddedChannel second = makeChannel(secondResult);

    try {
        assertEquals("HELLO 1\r\n", takeOutbound(first));
        assertEquals("HELLO 1\r\n", takeOutbound(second));

        // Only the first Channel receives READY.
        assertFalse(first.writeInbound("READY"));
        assertEquals("PING\r\n", takeOutbound(first));

        // The second Channel is not ready yet.
        assertNull(second.readOutbound());
        assertFalse(secondResult.isDone());
    } finally {
        first.finishAndReleaseAll();
        second.finishAndReleaseAll();
    }
}
~~~

Place this test **inside the same test class from Section 14.1**, since it uses `makeChannel`/`takeOutbound`. Each client Channel needs its own handler instance or Channel-keyed state; never store a shared `ready` field inside one handler shared across all clients.

### 14.3. Testing Timeouts Without Thread.sleep

`EmbeddedChannel` provides APIs to run scheduled tasks, such as `runScheduledPendingTasks()`. Depending on the Netty version, use EmbeddedChannel's clock controls or test timers separately with a test scheduler/clock. Avoid unit tests relying on `Thread.sleep(5000)` hoping tasks execute in order; they are slow and flaky.

Timeout tests should verify:
- `result.isCompletedExceptionally()` when READY fails to arrive on time.
- The Channel was closed.
- The timer cannot trigger a second completion after a successful response.
- ByteBufs belonging to pending requests are released on timeout.

### 14.4. What EmbeddedChannel Does Not Prove

| What EmbeddedChannel Tests | Needs Integration Test / Real Socket |
| --- | --- |
| HELLO before PING, sending only after READY | Real connect timeouts, DNS errors |
| Protocol state transitions | TLS certificate validation and handshakes |
| Unexpected message/close handling | TCP packet fragmentation on a specific OS |
| Outbound ByteBuf ownership | Client/server interaction over NIC |
| Local future completion | Whether peer actually received and processed the message |
| Request rejection/queueing logic | Load balancers, reconnects, failovers |

## 15. Common Error Analysis

| Symptom | Cause | Fix |
| --- | --- | --- |
| Request sent but server rejects it | Waited only for `connectFuture`; server not ready | Wait for application READY/negotiation |
| Plaintext request sent before TLS | Relied solely on `channelActive` | Wait for `handshakeFuture` success |
| Client hangs indefinitely | Ready/response future has no timeout | Phase deadlines + failure completion |
| PING sent twice | Both connect listener and `channelActive` write | Single state-machine owner for requests |
| Outbound String not encoded | `StringEncoder` placed after writing handler | Place `StringEncoder` before handler |
| `isWritable() == true` yet server rejects request | Confused backpressure with app readiness | Separate readiness flag |
| EventLoop deadlock | `sync/get/await` inside Netty callback | Async listeners/callbacks |
| App callback causes EventLoop lag | Heavy future callback ran inline | Bounded async offload |
| Retries duplicate transactions | Missing idempotency key | Request ID + dedup/transaction policy |
| Reconnect reuses stale buffer | Buffer already handed to outbound/released | Snapshot or create fresh message |
| Out of RAM while server not READY | Unbounded pending queue | Bounded queue and deadlines |
| Channel closed yet caller still waits | Failed to fail pending futures in `channelInactive` | Clean up and `completeExceptionally` |
| Split READY frame unreadable | Missing framing decoder | Length/delimiter framing |
| Server sends garbage before READY | Protocol state not validated | Fail protocol and close Channel |
| TLS certificate error retried endlessly | Security error treated as transient | Fail fast and fix configuration |
| Client misinterprets write completion | Treated `writeFuture` success as server ACK | Wait for business response/ACK |

## 16. Production Client Policies

A real-world client additionally needs:

### 16.1. Observable Readiness and Errors

- Use explicit state enums: `CONNECTING`, `TLS_HANDSHAKE`, `APP_NEGOTIATING`, `READY`, `DRAINING`, `CLOSED`.
- Record timeouts per phase instead of one generic `client_failed` metric.
- Log non-sensitive metadata: remote endpoint, Channel ID, phase, error category.
- Never log passwords, tokens, or raw request bodies.
- For call-site tracing, maintain request IDs/trace IDs with clear lifecycles.

### 16.2. Multi-Connection Pools

With a connection pool, do not put a Channel into the **ready pool** immediately upon TCP connect success if the application handshake has not finished. Unready Channels must remain in a connecting/negotiating pool and must not be leased for business requests. When TLS/sessions expire or Channels go inactive, remove them from the pool and fail pending requests.

### 16.3. Heartbeats and Stale Connections

`Channel.isActive()` is a local transport signal, not proof that the server application is still responsive. Long-lived connections may need `PING/PONG` heartbeats, idle timeouts, and request deadlines. Only send heartbeats in protocol states that allow them; do not confuse heartbeats with identically named business requests if the protocol separates them.

### 16.4. TLS and Identity

TLS handshake success must still accompany proper trust/hostname validation. Some protocols also require an authentication token or challenge-response before READY. When application handshake fails, close the Channel and fail caller futures. Never fall back to plaintext if TLS fails.

### 16.5. Backpressure and Overload

- Bounded pending queue prior to readiness.
- Cap in-flight requests after readiness.
- Bound frame lengths and total payload bytes.
- Monitor `Channel.isWritable()` and `channelWritabilityChanged`.
- Fail fast or shed load when queues fill up.
- Cancel timers and release buffers on close/reconnect.
- Never block the EventLoop waiting for writability or readiness.

## 17. Hands-on Exercises

**Exercise A — Distinguish readiness types.** Draw the state transitions of a plaintext client and a TLS client. When can `connectFuture.isSuccess()` be true while `applicationReady` is still false?

**Exercise B — Protocol.** Replace `HELLO 1` with `HELLO version=2 capabilities=...`. The server may reject the version. Design failure responses and reconnect policies.

**Exercise C — EmbeddedChannel.** Write a test proving PING is never sent before READY, even when `channelActive` has fired and `Channel.isWritable() == true`.

**Exercise D — Timeout.** Add a 3-second READY deadline. Without using `Thread.sleep`, test failure, Channel close, timer cancellation, and future completion.

**Exercise E — TLS.** Configure `SslHandler`, verify certificate and hostname, and only send HELLO after `handshakeFuture`. Test that a handshake failure closes the Channel without enqueueing application requests.

**Exercise F — Request queue.** Design a pending queue capped at 100 requests and 1 MiB bytes before readiness. When full, fail new requests. When the Channel closes, release all ByteBufs remaining in the queue.

**Exercise G — Reconnect.** Suppose a DB-write request was sent, then the connection reset before receiving a response. Why shouldn't you retry blindly? Design idempotency keys/sequence numbers and server deduplication.

**Exercise H — Response correlation.** Upgrade the client from one-shot PING to multiple concurrent requests. Add request IDs, a future map, and independent deadlines; handle out-of-order responses.

**Exercise I — Backpressure.** The Channel is READY but not writable. Compare three policies: bounded queue, fail-fast, and pausing the producer. Why is growing the queue endlessly not a solution?

**Exercise J — Lifecycle.** The server closes the connection right after `HELLO` before READY. Ensure the caller future fails, no PING is sent, and no retained ByteBufs or timers remain after close.

## 18. Review Checklist for Sending Requests After Channel Ready

- [ ] Readiness is defined by protocol rules, not inferred from variable names.
- [ ] TCP connect, Channel active, TLS handshake, and application ready are distinguished.
- [ ] Connect success does not send requests if the app handshake is incomplete.
- [ ] Only one owner sends requests, avoiding duplicate writes from multiple callbacks.
- [ ] Framing decoders handle TCP splits/coalescing and cap max frame size.
- [ ] StringEncoder/binary encoders sit in the right outbound order.
- [ ] Never call `sync/await/get/sleep` on the EventLoop.
- [ ] Connect/TLS/READY/response timeouts exist as required.
- [ ] All errors and Channel inactive paths complete caller futures and clean up timers.
- [ ] TLS enforces trust/hostname verification per policy.
- [ ] Protocol mismatches fail explicitly without blind fallback.
- [ ] Pending requests before READY use a bounded queue or fail-fast policy.
- [ ] `Channel.isWritable` signals backpressure, not application READY.
- [ ] Reconnects create new Channels/state without misusing reference-counted messages across ownership boundaries.
- [ ] Retried requests have idempotency or classified side effects.
- [ ] Multi-request clients use correlation IDs and bounded in-flight maps.
- [ ] Tests verify no PING before READY, proper READY handling, PONG success, and close/error paths.
- [ ] Tests verify multiple Channels maintain independent state.
- [ ] Integration tests exist for TCP connect failures and TLS handshakes.
- [ ] Write future success is never mistaken for peer request processing.

## 19. References

- [Netty Bootstrap API](https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html) — creating client Channels and `connect()`.
- [Netty Channel API](https://netty.io/4.1/api/io/netty/channel/Channel.html) — `isActive`, `isWritable`, `writeAndFlush`, and lifecycle.
- [Netty ChannelFuture API](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html) — completion/failure of connects and I/O.
- [Netty ChannelFutureListener API](https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html) — asynchronous callbacks.
- [Netty ChannelHandlerContext API](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html) — context writes, executor, and events.
- [Netty ChannelPipeline API](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html) — inbound/outbound ordering.
- [Netty SslHandler API](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — TLS `handshakeFuture` and timeouts.
- [Netty SslContextBuilder API](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html) — configuring TLS clients.
- [Netty LineBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html) — bounding and splitting lines.
- [Netty StringDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/string/StringDecoder.html) — converting ByteBuf to String.
- [Netty StringEncoder API](https://netty.io/4.1/api/io/netty/handler/codec/string/StringEncoder.html) — converting String to ByteBuf.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — testing pipelines and events.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — managing ByteBuf ownership.
- [Java CompletableFuture API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — composing async results and error handling.

**Conclusion:** Sending requests at the right moment in Netty requires identifying **protocol readiness milestones**, rather than merely checking `Channel.isActive()` or connect future success. In the illustrative protocol, TCP connect → (TLS handshake if enabled) → `HELLO 1` → `READY` → only then send `PING`. State machines, asynchronous futures, timeouts, framing, ownership, and bounded queues ensure requests are never sent prematurely, never hang indefinitely, and never stall the EventLoop. Examples use Netty 4.x; specialist Content QA and real integration testing belong to subsequent workflow steps.
