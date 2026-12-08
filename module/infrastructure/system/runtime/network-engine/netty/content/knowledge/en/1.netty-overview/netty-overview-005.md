# Clients, Servers, and Protocols You Can Build with Netty

## 1. What Kinds of Applications Is Netty Used to Build?

**Netty** is an asynchronous network framework for Java, providing a foundation for implementing **clients** (actively connecting or sending data), **servers** (listening for and processing data from clients), and **application protocols** running over transports such as TCP or UDP. Netty helps manage connections, read/write data, process events, buffers, and pipelines; business rules and message formats remain determined by the application or protocol library.

Within **RUNTIME_NETWORK_ENGINE_NETTY**, the goal is to master assembling `Bootstrap`/`ServerBootstrap`, `EventLoop`, `Channel`, `ChannelPipeline`, handlers, and codecs to build testable and safely operable network systems. The examples below use familiar **Netty 4.1.x** (Java) APIs; when using another version, verify the corresponding documentation and dependencies.

Suitable scenarios include:

- **TCP servers:** chat servers, multiplayer games, device control, internal RPC, gateways, or long-lived connection proxies.
- **TCP clients:** connecting to remote services, data collectors, telemetry-sending agents, custom binary protocol clients.
- **HTTP servers/clients:** API gateways, reverse proxies, web endpoints, or HTTP-exchanging components.
- **WebSocket servers/clients:** live-updating dashboards, real-time notifications, bidirectional interactive sessions.
- **UDP endpoints:** service discovery, DNS, datagram telemetry, real-time games with application-layer packet-loss handling.

Netty does not automatically guarantee protocol correctness, does not automatically persist business data, and does not make a CPU-heavy task or synchronous database call asynchronous simply because it is invoked inside a handler.

## 2. Common Building Blocks Shared by Clients and Servers

| Component | Role | When Used? |
| --- | --- | --- |
| `ServerBootstrap` | Configures a TCP server: connection-accepting group, I/O group, `Channel` type, per-connection pipeline. | TCP server. |
| `Bootstrap` | Configures a single connection or endpoint: transport, `EventLoopGroup`, pipeline, connect/bind. | TCP client, UDP client/server. |
| `EventLoopGroup` / `EventLoop` | Threads executing I/O tasks and callbacks. A `Channel` normally stays bound to one `EventLoop` during its active lifecycle. | Both. |
| `Channel` | Represents a TCP connection or UDP socket; supports reading/writing, configuration, and closing. | Both. |
| `ChannelPipeline` | Chain of handlers to process inbound data, outbound data, and events. | Each `Channel`. |
| `ChannelInboundHandler` / `ChannelOutboundHandler` | Handles read/receive events and write/transform operations in both directions. | Per protocol. |
| `ByteBuf` | Byte buffer with read/write indices, optional direct memory, and reference counting. | When processing binary data. |
| `ChannelFuture` / `ChannelPromise` | Observes asynchronous results of bind, connect, write, and close. | Both. |

The processing flow of a TCP server can be visualized as follows:

```mermaid
flowchart LR
    C[TCP Client] --> S[ServerSocketChannel]
    S --> B[Boss EventLoop: accept]
    B --> W[Worker EventLoop: I/O]
    W --> P[ChannelPipeline]
    P --> D[Framing and decode]
    D --> H[Business handler]
    H --> E[Encode and write]
    E --> C
```

`ServerBootstrap` uses a **boss group** to accept connections and a **worker group** to manage connected channels. A TCP client's `Bootstrap` typically uses a single `EventLoopGroup`. With UDP, there is no `accept` step creating a separate TCP channel per client: a single `DatagramChannel` can receive datagrams from many addresses.

`ChannelPipeline` has important directional semantics:

- **Inbound:** bytes read from the socket flow through framing decoders, data decoders, and then business handlers.
- **Outbound:** `write` calls from business handlers flow backward through outbound handlers (such as encoders) and then to the socket.

Handler ordering and types must match: place framing **before** message decoding; when writing, ensure encoders receive the exact object types produced by business logic.

## 3. Protocols That Can Be Implemented on Netty

Netty supports building many protocols; some have built-in codecs, while others require additional libraries or custom application-designed protocols.

| Transport / Protocol | Exchange Model | Common Netty Components | Example Apps & Key Considerations |
| --- | --- | --- | --- |
| **Raw TCP + custom protocol** | Bidirectional ordered byte stream with TCP-layer retransmission. | `NioSocketChannel`, `NioServerSocketChannel`, framing decoders, custom encoders/decoders. | Chat, game state, binary RPC; **must** define message boundaries yourself. |
| **HTTP/1.1** | Request/response over TCP; persistent connections possible. | `HttpServerCodec`/`HttpClientCodec`, `HttpObjectAggregator` when suitable, HTTP message handlers. | REST APIs, API gateways; control body sizes and keep-alive. |
| **WebSocket** | Long-lived bidirectional connection after HTTP upgrade. | HTTP codec + `WebSocketServerProtocolHandler` or handshake/client handlers. | Chat, notifications, dashboards; limit frame sizes, add heartbeats, and validate origins when needed. |
| **HTTP/2** | Multiple parallel streams over one TCP connection. | `Http2FrameCodec`, `Http2MultiplexHandler`, and stream handlers. | RPC, gateways; requires understanding flow control, stream lifecycles, and protocol/TLS negotiation. |
| **UDP datagram** | Each datagram independent; no delivery or order guarantees. | `NioDatagramChannel`, `DatagramPacket`, `SimpleChannelInboundHandler<DatagramPacket>`. | Discovery, telemetry, games; must design retries, ordering, or auth if required. |
| **DNS** | Mostly query/response over UDP; TCP in some cases. | Netty DNS codec/resolver components. | Resolvers, network infra; needs timeouts, caching, and spec-compliant record handling. |
| **MQTT** | Publish/subscribe with packets and session state. | Netty MQTT codec combined with state machine and broker/client logic. | IoT, message gateways; the codec alone does not replace an entire broker. |
| **gRPC over HTTP/2** | Schema-driven RPC with streaming. | gRPC Java provides a Netty-based transport; normally use the gRPC library rather than assembling HTTP/2 frames manually. | Microservices, service-to-service; protobuf/RPC rules belong to the gRPC library. |
| **QUIC / HTTP/3** | Multiplexed streams over UDP with integrated QUIC-layer TLS. | Requires compatible QUIC stack/library (not Netty's basic TCP/UDP core). | Low-latency connections; you cannot take `NioDatagramChannel` and treat it as QUIC. |

**TLS** is not a standalone server application: `SslHandler` adds an encryption/authentication layer onto an appropriate protocol such as custom TCP, HTTP/1.1, or HTTP/2. Before choosing a protocol, clarify message boundaries, delivery guarantees, latency requirements, client compatibility, and observability.

## 4. Example: TCP Echo Server with Newline-Terminated Messages

The simplest example is a server that receives lines of text and replies with each line prefixed by `ECHO: `. To distinguish **one message** from **one socket read**, the convention is that each message ends with `\n`, with a maximum frame size of 8,192 bytes.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelFuture;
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

public final class TcpEchoServer {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
                        ch.pipeline().addLast(new StringDecoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(new StringEncoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(new SimpleChannelInboundHandler<String>() {
                            @Override
                            protected void channelRead0(
                                    ChannelHandlerContext ctx, String line) {
                                ctx.writeAndFlush("ECHO: " + line + "\n");
                            }

                            @Override
                            public void exceptionCaught(
                                    ChannelHandlerContext ctx, Throwable cause) {
                                cause.printStackTrace();
                                ctx.close();
                            }
                        });
                    }
                });

            ChannelFuture bound = server.bind(8080).sync();
            System.out.println("TCP echo server listening on 8080");
            bound.channel().closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

In this example:

1. `ServerBootstrap` binds port 8080 and creates a new pipeline **for each TCP connection**.
2. `LineBasedFrameDecoder` accumulates received data into individual lines, strips the delimiter, and rejects frames exceeding the configured limit.
3. `StringDecoder` converts a line `ByteBuf` into a `String`; `StringEncoder` performs the reverse when sending data back.
4. `SimpleChannelInboundHandler<String>` processes decoded messages. `sync()` is used only on the **main thread** during startup/shutdown waiting, never inside callbacks running on `EventLoop`.

**Demo limitations:** lacks TLS, authentication, idle timeouts, total connection limits, rate limiting, and production-grade error management. To prevent a client sending an overly long line from exhausting memory, the decoder sets an 8 KiB limit; real applications must pick limits according to protocol requirements.

## 5. Example: Matching TCP Client

A TCP client uses `Bootstrap` and `NioSocketChannel`. Upon connecting, `channelActive` sends a line; upon receiving a reply, the client closes the connection.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class TcpEchoClient {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap client = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new LineBasedFrameDecoder(8192));
                        ch.pipeline().addLast(new StringDecoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(new StringEncoder(StandardCharsets.UTF_8));
                        ch.pipeline().addLast(new SimpleChannelInboundHandler<String>() {
                            @Override
                            public void channelActive(ChannelHandlerContext ctx) {
                                ctx.writeAndFlush("xin chào Netty\n");
                            }

                            @Override
                            protected void channelRead0(
                                    ChannelHandlerContext ctx, String line) {
                                System.out.println("Response: " + line);
                                ctx.close();
                            }

                            @Override
                            public void exceptionCaught(
                                    ChannelHandlerContext ctx, Throwable cause) {
                                cause.printStackTrace();
                                ctx.close();
                            }
                        });
                    }
                });

            Channel channel = client.connect("127.0.0.1", 8080)
                                    .sync().channel();
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
```

If you run the server first and then the client, the expected output at the client is `Response: ECHO: xin chào Netty`. Sending `"a\nb\n"` constitutes **two** messages; sending `"xin "` and `"chào\n"` piecemeal is still **one** message because the decoder waits for the line terminator. This is why every `channelRead` event must not be treated as a complete message.

In real applications, `connect()`, `writeAndFlush()`, and `close()` all return futures to observe results; use listeners/callbacks and restrict `sync()` or `await()` solely to startup or coordination threads outside the event loop.

## 6. Defining a TCP Protocol: Framing, Codec, State

**TCP is a byte stream with no message boundaries.** If two business packets are sent back-to-back, the receiver might read them in one read or across multiple different reads. Therefore, a custom TCP protocol needs at least three decisions:

1. **Framing:** where does a message end? Use a delimiter character, a length header, or fixed-size frames?
2. **Encoding:** is the inner data UTF-8, JSON, protobuf, custom binary, or another format?
3. **Protocol state:** after connecting, are handshakes, authentication, request IDs, timeouts, heartbeats, versioning, or state sequences needed?

Common framing strategies:

| Frame Type | Suggested Netty Handler | Suitable When |
| --- | --- | --- |
| Terminated by `\n` | `LineBasedFrameDecoder` | Simple text protocols; must bound line length. |
| Terminated by custom delimiter | `DelimiterBasedFrameDecoder` | Protocols with explicit markers. |
| Header contains body length | `LengthFieldBasedFrameDecoder` | Variable-sized binary/JSON/protobuf messages. |
| Every frame is exactly N bytes | `FixedLengthFrameDecoder` | Fixed-structure messages. |

Example protocol with the **first 4 bytes as payload length**, in default big-endian byte order:

```java
// Inbound: read up to 1 MiB for the entire frame, including header.
pipeline.addLast(new LengthFieldBasedFrameDecoder(
    1_048_576, // maxFrameLength
    0,         // lengthFieldOffset
    4,         // lengthFieldLength
    0,         // lengthAdjustment
    4          // initialBytesToStrip: strip length header
));

// Outbound: prepend 4-byte header before ByteBuf payload.
pipeline.addLast(new LengthFieldPrepender(4));
```

This illustrative configuration requires placing it in a pipeline with `io.netty.handler.codec.LengthFieldBasedFrameDecoder` and `LengthFieldPrepender` imports. The decoder can return the payload `ByteBuf` for downstream handlers or decoders to process. `LengthFieldPrepender` only writes the **length**; it does not turn a POJO/`String` into a payload by itself; an encoder producing a `ByteBuf` must be positioned so outbound writes pass through that encoder **before** passing through the prepender. Both ends of the connection must also agree on byte order, length limits, protocol version, and the meaning of each field.

For request/response protocols, you should also define `requestId`, response correlation, pending request limits, timeout/retry rules, and disconnect handling. Uncontrolled retries can cause duplicate operations; evaluate the **idempotency** of each command.

## 7. UDP Example: Receiving and Replying to a Datagram

UDP does not create TCP connections and does not automatically retransmit lost packets. In Netty, `DatagramPacket` holds `content()` (`ByteBuf`) and `sender()` (the sender's address). An endpoint can use `Bootstrap.bind()` on `NioDatagramChannel` as follows:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.DatagramPacket;
import io.netty.channel.socket.nio.NioDatagramChannel;

public final class UdpEchoServer {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap endpoint = new Bootstrap()
                .group(group)
                .channel(NioDatagramChannel.class)
                .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx, DatagramPacket packet) {
                        ByteBuf request = packet.content();
                        ByteBuf response = ctx.alloc().buffer(request.readableBytes());
                        response.writeBytes(request,
                            request.readerIndex(), request.readableBytes());
                        ctx.writeAndFlush(new DatagramPacket(response, packet.sender()));
                    }

                    @Override
                    public void exceptionCaught(
                            ChannelHandlerContext ctx, Throwable cause) {
                        cause.printStackTrace();
                        ctx.close();
                    }
                });

            Channel channel = endpoint.bind(9000).sync().channel();
            System.out.println("UDP echo server listening on 9000");
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
```

`SimpleChannelInboundHandler<DatagramPacket>` automatically releases the **inbound** datagram reference after `channelRead0` completes. In the example above, data is **copied** into another `ByteBuf` before sending out because the inbound datagram will be released; `writeAndFlush` takes ownership of the outbound message. When systems use `retain()`/`retainedDuplicate()` to avoid copying, reference ownership must be tracked accurately.

UDP is useful for small messages, yet you must not assume every sent datagram arrives, arrives only once, or arrives in order. Consider **MTU**, fragmentation, source-spoofing mitigation, size limits, and traffic control. If reliable, ordered delivery is needed, TCP is usually the simpler initial choice unless the protocol has specific requirements otherwise.

## 8. How Are HTTP, WebSocket, and HTTP/2 Assembled in a Pipeline?

For HTTP/1.1, Netty provides HTTP decoders/encoders; routing, authentication, API handling, and response generation remain the application's job. A simple server pipeline might follow this order:

```text
TCP Socket
  -> [SslHandler, if running HTTPS]
  -> HttpServerCodec
  -> HttpObjectAggregator (if body aggregation is desired, bounded)
  -> Authentication, routing, and HTTP processing handlers
```

`HttpObjectAggregator` converts a sequence of HTTP content chunks into a full message for programming convenience, but **aggregates the entire body in memory** up to a configured limit. Large uploads should be read as streams/chunks with appropriate size limits and memory policies.

WebSocket starts with an HTTP upgrade; the pipeline can include:

```java
pipeline.addLast(new HttpServerCodec());
pipeline.addLast(new HttpObjectAggregator(65_536));
pipeline.addLast(new WebSocketServerProtocolHandler("/ws"));
pipeline.addLast(new SimpleChannelInboundHandler<TextWebSocketFrame>() {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {
        ctx.writeAndFlush(new TextWebSocketFrame(frame.text()));
    }
});
```

This snippet requires importing the corresponding HTTP, WebSocket, and channel handlers; the outbound frame is a **new frame**, because the inbound frame is auto-released after the callback. Real-world applications must also enforce handshake checks, origin/access policies, authentication, ping/pong, frame limits, and orderly connection closing.

HTTP/2 is not just adding `HttpServerCodec` onto TCP: it requires HTTP/2 codecs, independent stream handling, flow control, HTTP/2 headers, and TLS/ALPN setup or appropriate protocol negotiation. When building gRPC services, it is usually best to let the gRPC library handle framing and RPC state rather than implementing them manually on raw HTTP/2 handlers.

## 9. Things to Ensure in Production Deployments

### Do Not Block `EventLoop`

I/O handlers should finish quickly. If a handler invokes synchronous JDBC, large file reads, `Thread.sleep()`, `Future.sync()`, or heavy CPU calculations directly on `EventLoop`, channels sharing that thread can be slowed down. For potentially blocking work, offload to a managed executor or use asynchronous APIs; control queue sizes, timeouts, and how results are returned to the channel. One way to assign heavy handlers to a dedicated executor is `pipeline.addLast(executorGroup, handler)`, though that does not mean unbounded blocking work will automatically eliminate overload risk.

### Managing `ByteBuf` and Reference Counting

Many `ByteBuf` instances use reference counting. In `SimpleChannelInboundHandler<ByteBuf>`, Netty normally auto-releases the inbound message when the callback finishes; in `ChannelInboundHandlerAdapter`, the application must properly **forward, transfer ownership, or release** the message. If you need to keep a buffer beyond the callback, use `retain()` and ensure a matching `release()`. Never use a buffer after `refCnt()` reaches 0. The UDP snippet above copies data to make memory lifecycle explicit; do not store `packet.content()` into a list or async task after the callback returns without retaining/copying.

### Backpressure and Write Safety

`writeAndFlush()` returns a `ChannelFuture`; it does not guarantee the receiving side has processed the business logic. If a producer sends faster than the socket transmits, data can accumulate on the outbound side. Use `WriteBufferWaterMark` and watch `channel.isWritable()`/`channelWritabilityChanged()` to slow down or pause message generation; handle write errors via future listeners. `isWritable()` is a throttling signal, **not** a hard memory cap; you still need to bound queues and request counts in the application. When disabling `AUTO_READ` to throttle inbound traffic, ensure there is a mechanism to re-enable it to avoid indefinite stalls.

### TLS, Authentication, and Protocol Protection

For TCP/HTTP requiring encryption, build an `SslContext` with valid certificates and private keys; add `SslHandler` **before application codecs** in the pipeline so TLS decrypts before data processing. TLS clients must verify the trust chain and server **hostname**; never use trust-all in production. Enforce limits on frame length, HTTP headers/bodies, connection count, request rate, handshake timeouts, and sensitive-data logging. `SslHandler` does not replace business-layer access checks.

### Observability and Testing

Monitor open connection count, handshake duration, processing latency, outbound queues, decode errors, reconnect counts, timeouts, and memory leaks. `EmbeddedChannel` lets you test decoders/handlers without opening network ports. Example testing TCP framing across two inbound writes:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.buffer.Unpooled;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;

EmbeddedChannel channel = new EmbeddedChannel(
    new LineBasedFrameDecoder(128),
    new StringDecoder(StandardCharsets.UTF_8)
);

channel.writeInbound(Unpooled.copiedBuffer("xin ", StandardCharsets.UTF_8));
channel.writeInbound(Unpooled.copiedBuffer("chào\n", StandardCharsets.UTF_8));
assertEquals("xin chào", channel.readInbound());
channel.finishAndReleaseAll();
```

The test snippet above belongs inside a JUnit 5 test. Other important tests: oversized frames, fragmented messages, two messages coalesced together, mid-stream disconnects, codec errors, slow responses, unread peers, and proper buffer release.

## 10. Choosing Client, Server, and Protocol by Requirement

Ask a few questions before starting the design:

| Requirement | Usually Reasonable Choice | Reason |
| --- | --- | --- |
| Continuous binary command exchange between internal nodes, ordered | Custom TCP + length-prefixed framing | Easy control over format and frame limits; TCP handles retransmission/byte ordering. |
| APIs accessed by browsers or common tool ecosystems | HTTP/1.1 or HTTP/2 | Client, load balancer, observability, and web infrastructure compatibility. |
| Browser needs continuous bidirectional updates | WebSocket over HTTPS/WSS | Single long-lived connection supporting bidirectional send/receive. |
| LAN service discovery, packet loss acceptable | UDP datagram | Low overhead, broadcast/multicast support depending on network setup; needs timeouts/retries. |
| Schema-based microservice RPC with streaming | gRPC (Netty transport when suitable) | Built-in RPC protocol, protobuf, and HTTP/2 libraries. |

**Decision example:** a chat system with web clients and backend services can use **WebSocket** between browsers and the gateway, while the gateway connects to backend workers over **framed TCP** or gRPC. Using Netty on both sides does not mean the communication protocol between them has to be identical: each connection must have explicit message rules, timeouts, authentication, versioning, and backpressure.

## 11. Self-Check

1. **Why do two `channelRead` calls over TCP not equate to two messages?** Because TCP only guarantees byte order; message boundaries are defined by the framing decoder.
2. **When do you use `ServerBootstrap` vs. `Bootstrap`?** `ServerBootstrap` for TCP servers accepting multiple connections; `Bootstrap` for TCP clients and UDP endpoints.
3. **Can `HttpServerCodec` alone process WebSocket frames directly?** You also need an HTTP upgrade step and the appropriate WebSocket protocol/frame handlers.
4. **Why can holding a `ByteBuf` past `channelRead0` cause errors?** `SimpleChannelInboundHandler` may auto-release the message when the callback ends; to keep it, you must retain or copy and manage ownership.
5. **If 10,000 clients all send faster than the server responds, what should be monitored?** EventLoop latency, pending requests, outbound queues, `isWritable()`, memory limits, and producer throttling capability.

**Practice exercise:** extend the TCP echo server into a `requestId | length | payload` protocol; write decoder/encoder handlers and test `EmbeddedChannel` with fragmented and oversized frames; add `IdleStateHandler` to close idle connections; simulate a fast-sending client and measure backpressure effects. Then explain why implementing the same problem over UDP would require designing acknowledgments, timeouts, and out-of-order packet handling.
