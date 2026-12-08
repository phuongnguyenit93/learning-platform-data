# Configuring Bootstrap for Clients

In the **`RUNTIME_NETWORK_ENGINE_NETTY`** module, we learn to build asynchronous network clients/servers with Netty, understand `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; and practice managing `ByteBuf`, reference counting, backpressure, TLS, testing with `EmbeddedChannel`, and avoiding blocking the event loop. In the **Application Bootstrap** chapter, `Bootstrap` is the starting point for a **client to create and set up a Channel** with the desired configuration.

A minimal TCP client must answer four questions: **Which EventLoop manages I/O? Which Channel type is used? Through which pipeline is data processed? Which address is connected to?** `Bootstrap` brings those decisions together so Netty can create a new Channel and initiate the asynchronous connection.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Bootstrap` for a client/endpoint from `ServerBootstrap` for a TCP listener.
2. Explain the roles of `group(...)`, `channel(...)`, `handler(...)`, `option(...)`, `attr(...)`, `remoteAddress(...)`, and `localAddress(...)`.
3. Create a TCP client using `NioEventLoopGroup`, `NioSocketChannel`, framing, and a UTF-8 codec.
4. Understand the lifecycle of `connect()`, `ChannelFuture`, `channelActive`, `closeFuture()`, and when to shut down the `EventLoopGroup`.
5. Configure connection timeouts, error handling, load limits, and an appropriate reconnect policy.
6. Distinguish a successful TCP connection from a TLS handshake and from receiving a business response.
7. Recognize the limitations of `SO_KEEPALIVE`, `TCP_NODELAY`, `AUTO_READ`, and write-buffer watermarks.
8. Know how to test with `EmbeddedChannel` and integration tests over real sockets.

## 2. Where Does Bootstrap Fit in Netty's Architecture?

`io.netty.bootstrap.Bootstrap` is the **Channel configuration and initialization** class for applications that use one Channel per initialization, typically a **TCP client** or a **UDP endpoint**. It is neither an already-established network connection nor a handler that executes business logic.

```mermaid
flowchart TB
    App["Client application"]
    Boot["Bootstrap<br/>group + channel + options + handler + remote"]
    EL["EventLoopGroup<br/>NioEventLoopGroup"]
    Ch["Channel<br/>NioSocketChannel"]
    Pipe["ChannelPipeline<br/>TLS / framing / codec / business"]
    OS["Java NIO + TCP socket"]
    Peer["TCP server"]
    App --> Boot
    Boot --> EL
    Boot -->|"connect()"| Ch
    EL -->|"register"| Ch
    Ch --> Pipe
    Ch --> OS --> Peer
```

When `bootstrap.connect(...)` is called, Netty uses the configuration to:

1. Create a **new Channel** of the selected Channel type.
2. Apply `ChannelOption` settings and attributes.
3. Initialize the pipeline via `handler(...)`.
4. Register the Channel with an EventLoop from the configured group.
5. Request the transport to open a connection to the target address.
6. Return a `ChannelFuture` so the application can observe the outcome, instead of forcing the calling thread to wait for all I/O to finish.

The exact order of callbacks depends on the transport and on success/failure state; you should not rely on a specific log ordering across unrelated threads.

### How Do Bootstrap and ServerBootstrap Differ?

| Criterion | `Bootstrap` | `ServerBootstrap` |
|---|---|---|
| Primarily used for | TCP client, UDP endpoint | TCP server listening for new connections |
| EventLoopGroup | Usually one group `group(group)` | Usually `group(bossGroup, workerGroup)` |
| Typical Channel | `NioSocketChannel`, `NioDatagramChannel` | `NioServerSocketChannel` |
| Business pipeline | `handler(...)` | `childHandler(...)` for each accepted child |
| Primary operation | `connect(...)` for TCP client; `bind(...)` depending on transport | `bind(...)` to open the listener |
| Result | One Channel per creation/connection | Listener Channel, from which multiple child Channels are accepted |

Do not use `ServerBootstrap` to create a standard TCP client. Conversely, do not choose `NioServerSocketChannel` as the Channel of a `Bootstrap` when you need to connect to a server.

## 3. Steps to Configure a TCP Client

Minimal configuration skeleton:

```java
EventLoopGroup group = new NioEventLoopGroup(1);

Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new MyClientHandler());
        }
    })
    .remoteAddress("127.0.0.1", 8080);

// MyClientHandler is an application-implemented handler.
ChannelFuture connectFuture = bootstrap.connect();
```

This is a **configuration snippet**; in a complete program you must import the relevant classes, define `MyClientHandler`, handle connection errors, close the Channel, and shut down `group`.

Key components:

| API | Purpose | Important Notes |
|---|---|---|
| `group(EventLoopGroup)` | Selects the I/O and task coordinator group | Must stay alive while the Channel is active; requires controlled shutdown |
| `channel(ChannelClass)` | Selects the transport implementation | `NioSocketChannel` pairs with the NIO group |
| `handler(ChannelHandler)` | Initializes the new Channel's pipeline | Stateful handlers should be created per connection |
| `option(ChannelOption, value)` | Configures parameters on the new Channel | Channel/OS may not support every option |
| `attr(AttributeKey, value)` | Attaches application metadata per Channel | Not a TCP socket option and does not automatically synchronize state |
| `remoteAddress(host, port)` | Sets the default target address | Can be overridden by passing the address directly to `connect(...)` |
| `localAddress(host, port)` | Sets the requested source endpoint | Usually unnecessary; may fail if the local IP/port is invalid |
| `resolver(...)` | Chooses how unresolved addresses are resolved | Must account for DNS/timeouts and execution behavior |
| `connect(...)` | Initiates the connection process | Returns `ChannelFuture`, does not block synchronously by default |

### `group(...)`: Selecting the I/O Dispatcher

With the Java NIO transport:

```java
EventLoopGroup group = new NioEventLoopGroup();
bootstrap.group(group);
```

`NioEventLoopGroup` contains a set of EventLoops that can serve **multiple TCP Channels**. A single EventLoop can handle many connections—you do not need one Java thread per connection. `new NioEventLoopGroup(1)` is a compact choice for demos; real systems choose the EventLoop count based on CPU and workload characteristics, without assuming more threads is always faster.

**Lifecycle ownership:** The EventLoop group typically lives at least as long as the Channels using it. Do not shut down the group immediately after calling `connect()` if the application still needs the connection to remain active.

### `channel(...)`: Matching the Right Transport

```java
bootstrap.channel(NioSocketChannel.class);
```

For an NIO TCP client, `NioSocketChannel` is the appropriate implementation. If switching to native epoll/kqueue, you must switch **both the Channel type and the EventLoopGroup** to the same transport, while ensuring dependencies and environment support are in place. Pairing an NIO EventLoopGroup with a native Channel is a misconfiguration.

### `handler(...)`: Building the Pipeline for Each Connection

`handler(...)` attaches a handler to configure or receive events on the new Channel. The common approach is `ChannelInitializer`:

```java
bootstrap.handler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast(new LineBasedFrameDecoder(1024))
            .addLast(new StringDecoder(StandardCharsets.UTF_8))
            .addLast(new StringEncoder(StandardCharsets.UTF_8))
            .addLast(new ClientBusinessHandler());
    }
});
```

Corresponding imports: `ChannelInitializer`, `SocketChannel`, `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder`, and `StandardCharsets`; `ClientBusinessHandler` is the application handler.

A single `Bootstrap` instance can be used to initiate **multiple connections over time**. Therefore, you should not put a handler with per-connection mutable state into every Channel's pipeline without controlling sharing. Inside `initChannel`, create a **separate handler for each Channel**, or use a `@Sharable` handler only when it is genuinely safe.

## 4. `option` and `attr`: Transport Configuration vs. Business Metadata

`Bootstrap.option(...)` sets options applied to newly created client Channels. Practical options include:

| Option | Purpose | Limitations to Remember |
|---|---|---|
| `CONNECT_TIMEOUT_MILLIS` | Limits how long Netty waits to establish the TCP connection | Not a timeout for server reply or TLS handshake |
| `TCP_NODELAY` | Controls use of Nagle's algorithm on TCP | Does not guarantee fixed latency; only meaningful for TCP |
| `SO_KEEPALIVE` | Enables OS-level TCP keepalive | Probe intervals depend on the OS; does not replace application heartbeat/idle timeout |
| `SO_RCVBUF` | Hints the receive socket buffer size | The OS may adjust or cap the value |
| `SO_SNDBUF` | Hints the send socket buffer size | Distinct from Netty's outbound write buffer |
| `AUTO_READ` | Enables/disables Netty proactively reading inbound data | Disabling requires logic to call `read()` or re-enable; easy to stall the client |
| `WRITE_BUFFER_WATER_MARK` | Configures low/high thresholds for pending outbound writes | A backpressure signal, not a hard memory cap |

Example:

```java
bootstrap
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
    .option(ChannelOption.TCP_NODELAY, true)
    .option(ChannelOption.SO_KEEPALIVE, true)
    .option(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(32 * 1024, 64 * 1024)
    );
```

Options are validated/applied by the Channel and transport implementation; do not assume every option is supported on UDP or on every OS. When diagnosing issues, verify the configured result and Netty logs rather than relying solely on `option(...)` not throwing an error.

### `attr(...)` for Per-Channel State

`AttributeKey<T>` lets you store metadata attached to a Channel, such as a client identifier or logical session configuration:

```java
AttributeKey<String> labelKey =
    AttributeKey.valueOf("application.client.label");

bootstrap.attr(labelKey, "client-demo");

// After the Channel is created:
String label = channel.attr(labelKey).get();
```

`attr` **does not configure the TCP kernel**. Attributes are suited for small data tied to the Channel's lifecycle; do not use them to hold an unbounded queue or share state across multiple threads without ownership rules. Name `AttributeKey` consistently across the application to avoid type mismatches or name collisions.

## 5. Remote Address, Local Address, and DNS

For a TCP client, the most important address is the **remote endpoint**, for example `127.0.0.1:8080`. There are two equivalent ways to express the intent:

```java
// Option 1: Set a default on Bootstrap then call connect().
bootstrap.remoteAddress("127.0.0.1", 8080);
ChannelFuture connectionA = bootstrap.connect();

// Option 2: Pass the address directly to connect().
ChannelFuture connectionB = bootstrap.connect("127.0.0.1", 8080);
```

These two `connect` calls create **two separate connections if both are invoked**; in practice, pick the appropriate approach. An address passed directly to `connect(...)` is used for that call.

`Bootstrap.localAddress(...)` is optional:

```java
bootstrap.localAddress("192.168.1.20", 0);
```

Meaning: requests using a specific local IP and lets the OS pick an ephemeral source port. The address `192.168.1.20` is an **example**; it must actually be valid on the host/network namespace running the client. Most TCP clients do not need to set a local address: routing and the OS will select an appropriate local IP and ephemeral port.

| Concept | TCP Client Side | Server TCP Accepted Child Side |
|---|---|---|
| `localAddress()` | Source endpoint the client uses after connect | Server endpoint that accepted the connection |
| `remoteAddress()` | Server endpoint the client connects to | Client endpoint as seen by the server |
| `parent()` | Usually `null` | Points to the listening server Channel |

If the server sits behind NAT, a proxy, or a load balancer, the two sides may observe translated addresses/ports. `remoteAddress()` reflects the peer of the current socket, not necessarily the end-user's original identity.

### `localhost`, IPv4, IPv6, and Hostname Resolution

- `127.0.0.1` is IPv4 loopback; `::1` is IPv6 loopback. They are usually reachable only within the **same network namespace**, such as the same host or the same container.
- `localhost` may resolve to IPv4 or IPv6 depending on the environment; tests should use an explicit IP family when deterministic behavior is needed.
- `0.0.0.0` or `::` is used mainly as a **wildcard bind address**; it is not a normal destination address for a client to connect to.
- Real hostnames such as `api.example.test` must be resolved to an IP. `CONNECT_TIMEOUT_MILLIS` is not a guaranteed budget covering all DNS, TLS, and request/response steps; applications should design an overall deadline if needed.
- Netty provides resolvers suited to different needs, including asynchronous DNS solutions. When the EventLoop must not be blocked, check `resolver(...)`, caching, timeouts, and behavior on DNS failure.

**A connected TCP Channel points to only one remote endpoint at a time.** If a hostname returns multiple IPs and you need to try multiple addresses, failover, or load balancing, the application must define its own policy (or use a client library with built-in support).

## 6. Understanding the Connect Lifecycle and ChannelFuture Correctly

`bootstrap.connect(...)` initiates connection establishment and **immediately returns a `ChannelFuture`** per Netty's asynchronous model. When the future completes, inspect it:

```java
ChannelFuture future = bootstrap.connect("127.0.0.1", 8080);

future.addListener((ChannelFutureListener) result -> {
    if (result.isSuccess()) {
        Channel ch = result.channel();
        System.out.println("TCP connected: " + ch.remoteAddress());
    } else {
        System.err.println("Connect failed: " + result.cause());
    }
});
```

In this example, `bootstrap` is already configured with `group`, `channel`, and `handler`.

**`isSuccess()` and `cause()`** determine the outcome of the connection attempt; on failure, the application must decide whether to stop, report an error, or retry. Returning from `connect()` does not mean the connection is already active.

### Order and Meaning of Milestones

```mermaid
sequenceDiagram
    participant App as Client app
    participant Boot as Bootstrap
    participant Loop as EventLoop
    participant Sock as TCP transport
    participant Peer as Server
    App->>Boot: connect(remote)
    Boot->>Loop: create & register Channel
    Loop->>Sock: non-blocking connect
    Boot-->>App: ChannelFuture
    Sock->>Peer: TCP handshake
    Peer-->>Sock: connection established
    Sock-->>Loop: connect complete
    Loop-->>App: channelActive / future success
    App->>Loop: writeAndFlush(message)
    Loop->>Sock: flush data when possible
```

This is a **conceptual diagram**, not a guaranteed strict callback order across every transport or failure path. In particular, logic in `channelActive` and a connect future listener both run around the time the connection succeeds; **do not depend on log ordering between callbacks if your protocol does not explicitly define it**.

| Milestone | Proves | Does Not Yet Prove |
|---|---|---|
| `connectFuture.isSuccess()` | TCP connect succeeded at the transport layer | TLS handshake succeeded or server processed business logic |
| `channelActive(...)` | Channel is active at the transport layer | Peer is responsive enough, has data, or is authenticated |
| `writeFuture.isSuccess()` | Netty completed the write operation at the transport layer | Peer read, decoded, or committed the data |
| `channelRead(...)` receives reply | Inbound bytes/message reached the pipeline | Reply is valid if protocol validation hasn't run yet |
| `closeFuture()` completes | Channel has closed | Server received and persisted every message before closing |

### When to Use `sync()`?

`connectFuture.sync()` **blocks the calling thread** until the future completes and rethrows any exception if needed. This is suitable in simple examples when called from **`main` or a dedicated management thread**, never inside an EventLoop callback.

In `channelActive`, `channelRead`, `channelWritabilityChanged`, and callbacks running on an EventLoop, use `addListener(...)` or asynchronous control flow. Calling `sync()`/`await()` on an incomplete future inside its own EventLoop can stall processing or even cause a deadlock.

## 7. Complete Example: Bootstrap TCP Client Sending a Request and Receiving a Reply

The application below uses **Netty 4.1.x** APIs and a simple test protocol: one UTF-8 line terminated by `\n`. The client:

1. Creates a `NioEventLoopGroup` and configures `NioSocketChannel`.
2. Configures connect timeout, `TCP_NODELAY`, `SO_KEEPALIVE`, and watermarks.
3. Initializes `ChannelPipeline` with `LineBasedFrameDecoder`, `StringDecoder`, and `StringEncoder`.
4. Connects to `127.0.0.1:8080`.
5. When the Channel becomes active, sends `ping\n` and waits up to 10 seconds for a response.
6. Upon receiving a response line, prints the data and closes the connection; cleans up `EventLoopGroup` in `finally`.

Save the following code as `BootstrapTcpClientDemo.java` in a project with the Netty dependency:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class BootstrapTcpClientDemo {
    private BootstrapTcpClientDemo() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.SO_KEEPALIVE, true)
                .option(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
                )
                .remoteAddress("127.0.0.1", 8080)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(
                                StandardCharsets.UTF_8
                            ))
                            .addLast(new StringEncoder(
                                StandardCharsets.UTF_8
                            ))
                            .addLast(new ReplyHandler());
                    }
                });

            // Only wait synchronously on the demo's main thread.
            ChannelFuture connect = bootstrap.connect().sync();
            Channel channel = connect.channel();

            System.out.println(
                "Connected: local=" + channel.localAddress() +
                ", remote=" + channel.remoteAddress()
            );

            // Handler closes the Channel upon receiving reply or timeout.
            channel.closeFuture().sync();
        } finally {
            // Do not shut down EventLoopGroup while the Channel still needs to run.
            group.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {

        private ScheduledFuture<?> responseTimeout;

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            // Response timeout, DIFFERENT from connect timeout.
            responseTimeout = ctx.executor().schedule(() -> {
                System.err.println("Timed out waiting for reply");
                ctx.close();
            }, 10, TimeUnit.SECONDS);

            // LineBasedFrameDecoder expects a line delimiter from the peer.
            ctx.writeAndFlush("ping\n")
                .addListener((ChannelFutureListener) future -> {
                    if (!future.isSuccess()) {
                        System.err.println("Write failed: " +
                            future.cause());
                        ctx.close();
                    }
                });

            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String response) {
            System.out.println("Reply: " + response);
            ctx.close(); // Close after one response in the demo.
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (responseTimeout != null) {
                responseTimeout.cancel(false);
                responseTimeout = null;
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Client error: " + cause);
            ctx.close();
        }
    }
}
```

**Key points to note in the code:**

- `connect().sync()` is only placed in `main`; if the connection fails, an exception is thrown and `finally` still shuts down the EventLoop group.
- `ReplyHandler` is newly created in `initChannel`, so `responseTimeout` belongs exclusively to that Channel.
- `channelActive` sends the request as soon as the TCP Channel becomes active. If TLS is added, the send timing must be adjusted according to the handshake and protocol requirements.
- `LineBasedFrameDecoder` reassembles a line even if TCP splits or coalesces byte reads. `StringDecoder` converts the frame to `String`; `StringEncoder` converts outbound strings to bytes.
- `ctx.writeAndFlush("ping\n")` travels backward up the pipeline through `StringEncoder` because the encoder is placed **before** `ReplyHandler`.
- The response timeout uses `ctx.executor().schedule(...)`, not `Thread.sleep(...)` on the EventLoop.
- `SimpleChannelInboundHandler<String>` receives `String` messages; there is no need to manually manage `ByteBuf` in this handler because the decoder already handles the byte layer.
- Watermarks only provide a backpressure signal; this example sends a single small request so it does not yet need a producer with pause/resume logic.

### Self-Contained Test Fixture: Minimal Echo Server

To run the demo without an external service, you can start a small Netty server in a **separate process**. Save as `BootstrapEchoFixture.java`:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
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

public final class BootstrapEchoFixture {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);

        try {
            Channel listener = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(1024))
                            .addLast(new StringDecoder(
                                StandardCharsets.UTF_8
                            ))
                            .addLast(new StringEncoder(
                                StandardCharsets.UTF_8
                            ))
                            .addLast(
                                new SimpleChannelInboundHandler<String>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            String value) {
                                        ctx.writeAndFlush(
                                            "echo: " + value + "\n"
                                        );
                                    }

                                    @Override
                                    public void exceptionCaught(
                                            ChannelHandlerContext ctx,
                                            Throwable error) {
                                        error.printStackTrace();
                                        ctx.close();
                                    }
                                }
                            );
                    }
                })
                .bind("127.0.0.1", 8080)
                .sync()
                .channel();

            System.out.println("Server: " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

Run `BootstrapEchoFixture` first, then run `BootstrapTcpClientDemo`. An **illustrative** output from the client:

```text
Connected: local=/127.0.0.1:53000, remote=/127.0.0.1:8080
Reply: echo: ping
```

Local port `53000` is OS-assigned in the example and may vary on each run. The server keeps listening until stopped. This fixture code is for local loopback learning only; it does not configure TLS, auth, quotas, or graceful shutdown on stop signals.

## 8. Reading Outbound Direction Correctly Relative to Handler Position

In Netty, handlers sit in `ChannelPipeline` in declaration order. For the demo's pipeline:

```text
Inbound (bytes from socket):
HEAD -> LineBasedFrameDecoder -> StringDecoder -> StringEncoder
     -> ReplyHandler -> TAIL

Outbound from ReplyHandler:
ReplyHandler -> StringEncoder -> ... -> HEAD -> socket
```

`StringEncoder` is an outbound handler; it is skipped on the inbound path, whereas `LineBasedFrameDecoder`/`StringDecoder` are inbound handlers.

**`channel.writeAndFlush(msg)`** starts outbound propagation from the **tail of the pipeline**, while **`ctx.writeAndFlush(msg)`** starts from the **calling context**. If you place an encoder **after** the business handler and call `ctx.writeAndFlush(String)`, outbound may bypass the encoder, resulting in a message type error or a send failure.

An easy-to-reason-about layout:

```java
ch.pipeline()
    .addLast(new LineBasedFrameDecoder(1024))
    .addLast(new StringDecoder(StandardCharsets.UTF_8))
    .addLast(new StringEncoder(StandardCharsets.UTF_8))
    .addLast(new ReplyHandler());
```

Do not confuse `write` and `flush`: `write(msg)` puts the message into the outbound pipeline, whereas `flush()` asks the transport to push pending writes as currently possible. `writeAndFlush(msg)` is a convenience combination. A successful write **does not mean** the server has processed the business request; an application-level ACK is required if the business logic needs confirmation.

## 9. Timeouts Must Be Placed Per Stage

A reliable TCP client typically needs several types of time limits:

| Timeout | Starts/Ends on Which Event? | Example Tooling |
|---|---|---|
| DNS resolution | Starts hostname lookup, waits for result | DNS resolver config, overall deadline |
| TCP connect | Starts connect, waits for establishment or error | `CONNECT_TIMEOUT_MILLIS` |
| TLS handshake | TCP connected, waits for TLS authentication/handshake | `SslHandler` handshake future, handshake timeout |
| Response timeout | Request sent, waits for business reply | `schedule(...)`, handler or request tracker |
| Read idle / write idle | No read/write activity for a period | `IdleStateHandler` and event handling policy |
| Overall deadline | End of an entire logical operation | Computing remaining time across DNS/connect/TLS/request |

Stages can overlap depending on the protocol, but **you should not use connect timeout to replace response timeout**. When expired, you must decide to cancel, close the Channel, mark the request failed, and release pending state.

### `SO_KEEPALIVE` Is Not a Business Heartbeat

`SO_KEEPALIVE` enables the OS's TCP keepalive mechanism, which typically has long default intervals and varies across environments. It does not prove the server is still processing requests properly and is not a replacement for application deadlines/heartbeats.

If the application needs to detect an idle connection within 30 seconds, design the timing and behavior at the application layer—for example, using `IdleStateHandler` to emit an `IdleStateEvent` and either closing or sending a ping depending on the protocol.

## 10. Connection Failures, Disconnections, and Reconnect

A connection can fail because the server is not listening, due to a firewall, DNS failure, timeout, or network loss. `ChannelFuture.cause()` reports the cause at the Netty/transport layer at the time of failure.

**Do not turn every error into an infinite reconnect loop.** A sound retry policy must:

- Retry only when the error is likely transient; distinguish configuration errors, invalid TLS certificates, or bad credentials.
- Create a **new Channel for each new connect attempt**; do not try to `connect` again on an already-closed TCP Channel.
- Set a maximum attempt limit or overall deadline, using exponential backoff with jitter to avoid many clients reconnecting simultaneously.
- Have at most **one scheduled reconnect** per logical client; cancel it when the application shuts down.
- Not buffer pending requests unboundedly while offline. Define queue size, TTL, idempotency, and how errors are reported to callers.
- When reconnect succeeds, re-establish session/auth/subscriptions per protocol; a new TCP connection does not mean the old session is still valid.

Illustrative pseudocode:

```text
attempt = 0

connect():
    if application is stopping: return
    bootstrap.connect().addListener(future -> {
        if future.success:
            attempt = 0
            register close listener according to policy
        else:
            attempt++
            if attempt <= MAX_RETRIES:
                delay = min(BASE * 2^(attempt-1), MAX_DELAY) + jitter
                schedule one retry on a live executor
            else:
                report terminal failure
    })

shutdown():
    mark stopping
    cancel scheduled retry
    close all active channels
    shutdown EventLoopGroup gracefully
```

This is **pseudocode**, not complete Java. In real implementations, also handle races between reconnect, timeout, channel close, late callbacks, and EventLoopGroup shutdown. Never call `Thread.sleep()` directly inside an EventLoop to delay a retry.

## 11. TLS Client: TCP Connected Does Not Mean a Secure Session Is Ready

To use TLS, add `SslHandler` at the proper position in the pipeline (typically **before** framing/codecs and business handlers in the inbound direction). You can build `SslContext` with `SslContextBuilder.forClient()` and create the handler with the appropriate peer hostname/port:

```java
// Illustration inside ChannelInitializer.
// sslContext has been built with SslContextBuilder.forClient().
// host is the server's real hostname, port is the TLS port.
SslHandler ssl = sslContext.newHandler(ch.alloc(), host, port);

ch.pipeline()
    .addLast("tls", ssl)
    .addLast("frameDecoder", new LineBasedFrameDecoder(1024))
    .addLast("stringDecoder",
        new StringDecoder(StandardCharsets.UTF_8))
    .addLast("stringEncoder",
        new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new ClientBusinessHandler());
```

This is a **snippet**; you must import `SslHandler` and related types and define `sslContext`, `host`, `port`, and `ClientBusinessHandler`. In real TLS deployments, configure **certificate chain validation, hostname verification (endpoint identification), trust roots, SNI, protocols, and ciphers** per security policy; do not use a trust manager that skips validation in production.

Important:

- `connectFuture.isSuccess()` indicates **TCP connect succeeded**, not that the TLS handshake succeeded.
- To send business requests only when TLS is ready, listen on `ssl.handshakeFuture()` or the appropriate handshake event. Handle handshake failures/timeouts and close the channel.
- If the application needs to bound total time from start until TLS and the request finish, enforce an **overall deadline** rather than relying solely on `CONNECT_TIMEOUT_MILLIS`.
- `SslHandler` and codecs may maintain internal buffers; consider backpressure, frame size limits, and per-connection memory.

You cannot switch to TLS merely by enabling a `ChannelOption`: TLS is a protocol and pipeline handler paired with certificate/hostname verification policies.

## 12. ByteBuf and Ownership When Sending/Receiving Client Data

The demo uses `StringDecoder`/`StringEncoder` to avoid direct buffer management in the business handler. However, many real clients use `ByteBuf` because they handle binary protocols:

```java
ByteBuf payload = channel.alloc().buffer();
payload.writeInt(12345);

channel.writeAndFlush(payload).addListener(
    ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
);

// After writeAndFlush, do not release payload here yourself:
// ownership has normally transferred to the outbound pipeline.
```

When working with `ByteBuf`:

- After passing a message to `write`/`writeAndFlush`, **do not release it again yourself** under the same ownership.
- If you need to keep data for retry or sending elsewhere, make a copy or call `retain()` at the right time, and balance it with `release()` when no longer needed. Never reuse a `ByteBuf` that has already been released.
- `SimpleChannelInboundHandler<ByteBuf>` by default releases the inbound message it handles after `channelRead0`; to pass a buffer to an async task, copy or retain it before the callback returns.
- `ChannelInboundHandlerAdapter` does not auto-release messages; the handler must forward it, transfer ownership, or release it once consumed.
- Do not hold thousands of `ByteBuf`s in an unbounded queue while disconnected or when the remote is slow. Correct reference counting still will not stop an application from consuming excessive RAM.

## 13. Backpressure: Clients Can Also Send Faster Than the Network

A client streaming large data can write faster than the server reads or faster than the link allows. If the producer keeps calling `writeAndFlush(...)` continuously, outbound pending data can grow.

Netty provides:

```java
boolean writable = channel.isWritable();

long bytesUntilUnwritable = channel.bytesBeforeUnwritable();
long bytesUntilWritable = channel.bytesBeforeWritable();
```

To observe changes:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        resumeProducing();
    } else {
        pauseProducing();
    }
    ctx.fireChannelWritabilityChanged();
}
```

`resumeProducing()` and `pauseProducing()` in the example are **application-defined methods**, not built-in Netty APIs.

**`isWritable() == false` does not automatically block `write`.** The application must pause the source or slow down message generation and limit pending bytes/requests; when writable again, resume in small batches. `WRITE_BUFFER_WATER_MARK` only tracks part of pending outbound data inside Netty, not all buffers in TLS, application queues, or the kernel socket.

On the inbound side, `ChannelOption.AUTO_READ=false` pauses Netty's proactive reads, which can help control accepted request volume. However, if enabled without logic to call `channel.read()` or re-enable auto-read, the client may stop processing responses and wait forever.

## 14. Can Bootstrap Be Used for a UDP Client?

Yes. `Bootstrap` is not limited to TCP. For UDP, you can configure `NioDatagramChannel`:

```java
EventLoopGroup group = new NioEventLoopGroup(1);

Bootstrap udp = new Bootstrap()
    .group(group)
    .channel(NioDatagramChannel.class)
    .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    DatagramPacket packet) {
            System.out.println("From: " + packet.sender());
            System.out.println("Bytes: " +
                packet.content().readableBytes());
        }
    });

// Example: bind a local UDP endpoint to get a port for receiving datagrams.
Channel datagramChannel =
    udp.bind("127.0.0.1", 0).sync().channel();

// Example: send to a specific UDP peer:
ByteBuf bytes = datagramChannel.alloc().buffer(1);
bytes.writeByte(42);
datagramChannel.writeAndFlush(
    new DatagramPacket(bytes,
        new InetSocketAddress("127.0.0.1", 9999))
);

// Close the Channel and group when stopping the application.
```

This is a **snippet**, requiring imports for `Bootstrap`, `EventLoopGroup`, `NioEventLoopGroup`, `NioDatagramChannel`, `SimpleChannelInboundHandler`, `DatagramPacket`, `ByteBuf`, `Channel`, `ChannelHandlerContext`, `InetSocketAddress`, plus error handling and resource cleanup. `sync()` is in the startup thread, not inside handlers.

Major differences:

- UDP is **datagram-based**, not a byte stream; each packet has `sender()`/`recipient()`.
- A single UDP Channel can receive data from multiple peers; there is no accepted child Channel per peer like a TCP server.
- `udp.connect(remote)` selects a default peer under UDP semantics; it **does not** perform a TCP handshake and does not prove the remote received data.
- TCP's `CONNECT_TIMEOUT_MILLIS` **must not be used as a guarantee of finding a UDP peer**.
- UDP has no TCP receive window, automatic retransmission, or ordering guarantee; the application must define reliability/rate limiting if needed.

Always choose the `Channel` type and operation (`bind`/`connect`) according to the actual transport before placing business handlers in the pipeline.

## 15. Using Bootstrap for Multiple Client Connections

`Bootstrap` holds the **configuration for creating new Channels**, not a singleton connection. An application can reuse a Bootstrap configuration across multiple `connect(...)` calls, such as connecting to multiple endpoints or creating independent sessions.

```java
// A Bootstrap already configured with group/channel/handler.
ChannelFuture first = bootstrap.connect("127.0.0.1", 8080);
ChannelFuture second = bootstrap.connect("127.0.0.1", 8081);

// Each connect creates a separate Channel with its own pipeline and state.
```

Things to manage:

- **Do not arbitrarily mutate Bootstrap configuration while multiple threads share the same object**; it is best to finish configuration first and then reuse it to create connections.
- `ChannelInitializer` must create handlers with per-Channel state; `@Sharable` handlers must genuinely be designed for sharing.
- Manage max connections, total pending requests, timeouts, DNS, TLS, `ByteBuf` resources, and queue limits.
- If multiple endpoints need different configurations, you can call `bootstrap.clone()` and adjust the copy before connecting.
- The client management layer (connection manager) must own the lifecycle of the Channels and `EventLoopGroup`; shutting down a shared group when a single connection closes will break other connections.

A single TCP `Channel` can send multiple sequential requests, or multiplex if the protocol supports it; `Bootstrap` only creates connections and pipelines—it **does not automatically provide a connection pool or request multiplexing**.

## 16. Testing Bootstrap: What Requires Real Sockets?

### Unit Testing Handlers with EmbeddedChannel

`EmbeddedChannel` lets you test framing, codecs, and handlers without **opening a real TCP connection**:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.buffer.Unpooled;

import java.nio.charset.StandardCharsets;

public final class ClientDecoderCheck {
    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "first\nsecond\n", StandardCharsets.UTF_8
            ));

            String first = ch.readInbound();
            String second = ch.readInbound();

            if (!"first".equals(first) || !"second".equals(second)) {
                throw new AssertionError("Incorrect line framing");
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test verifies **decoder framing**; it does not test DNS, `connectFuture`, socket options, TCP retransmission, or real TLS handshakes.

### Integration Testing Bootstrap Over Real TCP

The client/server demo can be extended with these scenarios:

1. **Happy path:** Echo server running, client receives a line and closes cleanly.
2. **No server:** Stop the fixture and run the client, verifying the connect future fails and the group shuts down.
3. **Silent server:** Start a server that accepts without replying, verifying the response timeout closes the connection.
4. **Abrupt server close:** Verify `channelInactive`, write failure, and pending request cleanup.
5. **Oversized response:** Test a frame exceeding `LineBasedFrameDecoder`'s limit, verifying the pipeline raises an error and closes the connection per policy.
6. **Multiple connections:** Invoke `bootstrap.connect(...)` multiple times, ensuring isolated handlers/state and no leaked Channels on shutdown.
7. **TLS:** Test valid and invalid hostnames/certificates, handshake timeout, and failed connection handling.
8. **Fast client / slow server:** Observe writability and queue limits so the producer does not queue unboundedly.

When testing, bind the test server to port `0` to avoid port collisions and read the actual bound listener address rather than assuming a fixed port. Because TCP timing, DNS, and scheduler behavior depend on the OS, avoid assertions on cross-thread log order or exact millisecond completion times.

## 17. Common Client Configuration Pitfalls

| Symptom or Mistake | Root Cause to Check | Fix |
|---|---|---|
| `IllegalStateException` when calling `connect` | Incomplete `group`, `channel`, or `handler` configuration | Verify Bootstrap configuration before connecting |
| Choosing `NioServerSocketChannel` for a TCP client | Confusing listener with connected Channel | Use `NioSocketChannel` |
| Using `EpollSocketChannel` with `NioEventLoopGroup` | Incompatible transport pairing | Match the EventLoopGroup/Channel pair |
| `Connection refused` | TCP server is not listening at the chosen endpoint | Check server, address, and port |
| `ConnectTimeoutException` or very slow connect | Routing, firewall, DNS, network environment | Check DNS, connect timeout, and overall deadline |
| Connect succeeds but client gets no reply | Missing framing, peer not responding, `AUTO_READ` disabled, or wrong pipeline | Check codec, read path, and response timeout |
| `writeAndFlush(String)` reports message type error | `StringEncoder` missing or misplaced in outbound path | Inspect pipeline and use the right write context |
| `sync()`/`await()` inside a handler | Blocks EventLoop and other Channels | Use `ChannelFutureListener` or callbacks |
| Client keeps sending while server reads slowly | Producer ignores writability and queue limits | Pause/resume, batch, and limit in-flight items |
| TCP active but TLS not ready | Confusing connect future with TLS handshake | Observe handshake future and verify hostname/cert |
| Reconnect leaks resources | Failing to close old Channel, retry tasks, pending buffers | Keep one scheduled retry, clean up, and shut down cleanly |
| Client retains sent `ByteBuf` and resends it | Ownership transferred to the outbound pipeline | Copy/retain/release properly before reuse |
| Works on host but fails in container | Wrong loopback, DNS, network namespace, port mapping | Check address/route from within the client's environment |

## 18. Practice Exercises

**Exercise 1 — Identify each role.** From the `BootstrapTcpClientDemo`, identify the lines selecting the EventLoopGroup, transport Channel, TCP remote address, connect timeout, pipeline, and logic handler. Then explain why `Bootstrap` is only the connection-creation configuration while `Channel` is the active I/O connection.

**Exercise 2 — Don't block the EventLoop.** Rewrite `connect().sync()` in `main` using `connect().addListener(...)` to handle success/failure asynchronously. Ensure `EventLoopGroup` is shut down when the application actually finishes, including when connect fails.

**Exercise 3 — Distinguish three timeout types.** A service experiences slow DNS, a closed TCP server, or a connected server that never replies. Specify which timeout/deadline handles each scenario and what error details should be logged.

**Exercise 4 — Manage multiple connections.** Use a single fully configured Bootstrap to open two Channels to the same Echo server. Attach a distinct label to each Channel via attribute or handler state. Verify the two Channels have separate `id()`, `localAddress()`, pipeline, and lifecycle.

**Exercise 5 — Position codecs properly.** Try placing `StringEncoder` after the business handler while still calling `ctx.writeAndFlush(String)`. Explain why outbound may bypass the encoder. Restore the proper pipeline order and verify the response.

**Exercise 6 — Slow client or slow server.** Replace `ping` with a producer generating many large messages, capping in-flight count and pausing when `channel.isWritable() == false`. Set a low watermark to observe writability events without spinning in a loop on the EventLoop.

**Exercise 7 — From TCP to TLS.** Describe the changes needed to connect to a TLS server: `SslContext`, `SslHandler`, certificate/hostname verification, handshake future, and when to send business messages. Explain why increasing `CONNECT_TIMEOUT_MILLIS` does not replace a TLS timeout.

**Quick check:** (a) Does `Bootstrap.group(...)` automatically create a new thread per connection? **No.** (b) Does a successful connect `ChannelFuture` guarantee a reply has arrived? **No.** (c) Is `SO_KEEPALIVE` a response timeout? **No.** (d) Is `ServerBootstrap` needed for a UDP client? **No, usually `Bootstrap` with `NioDatagramChannel` is used.** (e) Does `isWritable() == false` automatically forbid all writes? **No, the producer must throttle itself.**

## 19. Key Takeaways for Using Bootstrap in Netty Applications

**`Bootstrap` describes how to create a client Channel** through its EventLoop group, transport type, pipeline, options, metadata, and target address. `connect(...)` starts asynchronous connection setup and returns a `ChannelFuture` so the application can decide the next step.

When building real clients, ensure five things: **choose the matching transport, initialize the pipeline/codecs for the protocol, distinguish connect from TLS and business responses, handle timeouts/errors/resource cleanup thoroughly, and never block the EventLoop**. For high-volume streams, add backpressure and accurate `ByteBuf` ownership; for multiple connections, manage lifecycle and quotas at the application layer. These principles enable you to build scalable asynchronous network clients in Netty while keeping correctness and resource usage under control.
