# Http2MultiplexHandler and Per-Stream Pipelines

> **Chapter:** HTTP/2 and Extensions  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — build asynchronous network clients/servers with Netty; understand EventLoop, Channel, pipeline handlers, codecs, TCP/UDP, ByteBuf management, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoiding blocking the EventLoop.

HTTP/1.1 often leads beginners to imagine one TCP connection corresponds to a sequential series of request/response pairs. HTTP/2 changes that organization: **multiple logically independent HTTP/2 streams can exist simultaneously on the same TCP connection**. HEADERS, DATA, and control frames from different streams can interleave on the wire, while the application still needs to keep request state, timeouts, responses, and cleanup separate for each stream.

In Netty, the pair `Http2FrameCodec` and `Http2MultiplexHandler` pushes multiplexing complexity down into the framework layer. `Http2FrameCodec` handles the protocol at the connection level, while `Http2MultiplexHandler` creates an `Http2StreamChannel` with its **own ChannelPipeline** for each stream. This model lets you reuse `ChannelHandler`, `ChannelFuture`, and pipeline testing patterns, yet a child stream Channel must never be mistaken for an independent TCP socket.

## 1. Learning Objectives

Upon completing this lesson, you can:

1. Distinguish TCP/parent Channel, HTTP/2 connection, HTTP/2 stream, and child `Http2StreamChannel`.
2. Explain the role and ordering of `SslHandler`, ALPN, `Http2FrameCodec`, `Http2MultiplexHandler`, and stream handlers.
3. Configure a `ChannelInitializer` so each inbound stream gets an isolated pipeline and state.
4. Read/write `Http2HeadersFrame` and `Http2DataFrame`; terminate both directions with `END_STREAM`.
5. Manage reference counting on DATA frames and avoid writing raw `ByteBuf` directly to the head of a stream pipeline.
6. Create outbound streams via `Http2StreamChannelBootstrap` and know when stream IDs are assigned.
7. Distinguish stream errors (RST_STREAM) from connection errors (GOAWAY/TCP close).
8. Understand stream-level/connection-level flow control, writability, `AUTO_READ`, and backpressure.
9. Convert a frame-level codec to HTTP object handlers when needed.
10. Test stream state isolation using `EmbeddedChannel`, then test real multiplexing over TLS/ALPN or h2c.

## 2. Two Multiplexing Layers: TCP Connection and HTTP/2 Streams

An HTTP/2 connection runs on a single TCP socket, yet one connection holds many streams. Each stream has its own ID, state, flow-control window, and lifecycle. Each stream does not use a new socket or a new thread.

~~~mermaid
flowchart TB
    CLIENT["HTTP/2 client"] <--> TCP["TCP socket / parent Channel"]
    TCP <--> TLS["SslHandler / ALPN, if HTTPS"]
    TLS <--> CODEC["Http2FrameCodec<br/>parse / encode connection frames"]
    CODEC <--> MUX["Http2MultiplexHandler<br/>route by stream"]
    MUX --> S1["Http2StreamChannel #1<br/>pipeline and state #1"]
    MUX --> S3["Http2StreamChannel #3<br/>pipeline and state #3"]
    MUX --> S5["Http2StreamChannel #5<br/>pipeline and state #5"]
    S1 --> H1["StreamHandler instance 1"]
    S3 --> H3["StreamHandler instance 3"]
    S5 --> H5["StreamHandler instance 5"]
~~~

**Diagram note:** HTTP/2 framing, HPACK header compression, connection SETTINGS, and PING live at the connection layer; HEADERS/DATA of a specific request are routed to its corresponding stream Channel.

| Unit | Scope | Netty representation | When closed |
| --- | --- | --- | --- |
| TCP connection | One network connection with socket/transport I/O | Parent `SocketChannel`, e.g. `NioSocketChannel` | Every stream inside is affected. |
| HTTP/2 connection | HTTP/2 protocol, SETTINGS, GOAWAY, HPACK, connection window | `Http2FrameCodec` on parent | No new streams can be created once stopped; running streams must drain/cancel. |
| HTTP/2 stream | One HTTP request/response exchange with a stream ID | `Http2StreamChannel` | Does not necessarily close the TCP connection or other streams. |
| Stream pipeline | Decoder, auth, business logic, response of that stream | `child.pipeline()` | Clean up state bound to that request/stream. |

A stream can simultaneously carry inbound DATA and outbound DATA; `END_STREAM` in one direction does not by default mean TCP has closed. Netty manages child Channel lifecycle according to HTTP/2 stream state.

### Stream Count Does Not Equal Thread Count

If one TCP connection carries 100 streams, Netty may create 100 logical child Channels, **not 100 TCP sockets or 100 EventLoop threads**. Child Channels execute within the parent's EventLoop system; do not invoke blocking I/O/JDBC or `Future.sync()` in a stream handler just because it is a "child Channel."

## 3. Which Handler Belongs on Which Layer?

An HTTPS/h2 server typically has two pipelines:

~~~text
PARENT TCP ChannelPipeline
  HEAD
   ├─ SslHandler                           (TLS)
   ├─ ApplicationProtocolNegotiationHandler (ALPN: h2)
   ├─ Http2FrameCodec                      (frames + SETTINGS/HPACK/flow)
   ├─ Http2MultiplexHandler                (create/route child Channels)
   └─ ConnectionObserver                   (optional, log/metrics)
  TAIL

EACH HTTP/2 STREAM ChannelPipeline
  HEAD
   ├─ [Http2StreamFrameToHttpObjectCodec]  (optional)
   ├─ [validator / auth / deadline]        (fresh per stream)
   ├─ StreamRequestHandler                 (fresh per stream)
   └─ [stream-specific error handler]
  TAIL
~~~

Do not place `Http2FrameCodec` on **every stream**: the frame codec belongs to the entire connection. Do not place a business handler with mutable request state on the parent assuming "one Channel = one request," because HTTP/2 interleaves multiple requests.

In code, the minimum order on the parent (after TLS/ALPN if present) is:

~~~java
pipeline.addLast("h2-frame",
    Http2FrameCodecBuilder.forServer().build());
pipeline.addLast("h2-multiplex",
    new Http2MultiplexHandler(new PerStreamInitializer()));
~~~

`Http2MultiplexHandler` **must be paired with** `Http2FrameCodec`. In Netty 4.2, this combination is recommended over the deprecated `Http2MultiplexCodecBuilder`/`Http2MultiplexCodec` (see official Javadocs at the end of the lesson).

### Do Not Confuse h2c with HTTPS + ALPN

Three mechanisms can establish HTTP/2:

| Negotiation method | Initial transport | What to configure |
| --- | --- | --- |
| HTTPS + ALPN | TCP → TLS | `SslHandler`, ALPN selects `h2`, then install HTTP/2 handlers. |
| h2c prior knowledge | Plaintext TCP | Peer sends HTTP/2 connection preface directly; both sides must know beforehand. |
| h2c HTTP/1.1 Upgrade | Plaintext TCP, starts as HTTP/1.1 | `HttpServerCodec`, upgrade handler, and switching pipelines at the right moment. |

The main example in this lesson uses **HTTPS + ALPN**. You cannot install `Http2FrameCodec` directly on an HTTPS port expecting it to handle TLS, nor send HTTP/1.1 requests to a listener expecting only an HTTP/2 preface.

## 4. What Is Http2FrameCodec Responsible For?

`Http2FrameCodec` converts HTTP/2 bytes on the parent into `Http2Frame` objects and vice versa; it coordinates connection preface, SETTINGS, HPACK, flow control, and protocol errors per configuration.

Example building a server-side frame codec:

~~~java
Http2Settings settings = new Http2Settings()
    .maxConcurrentStreams(100L)
    .maxHeaderListSize(16 * 1024L);

Http2FrameCodec codec = Http2FrameCodecBuilder.forServer()
    .initialSettings(settings)
    .build();
~~~

`SETTINGS_MAX_CONCURRENT_STREAMS` is the concurrency limit **advertised to the peer** for the connection, not a hard global cap across the entire server. The application still needs admission control, CPU limits, worker queues, memory bounds, and connection limits. `maxHeaderListSize` bounds header lists per HTTP/2 semantics and implementation; it does not replace body limits, request durations, or service-wide stream counts.

On the client side, choose `Http2FrameCodecBuilder.forClient()`. Do not use the server-mode builder for a client, because endpoint role governs stream IDs and protocol rules.

## 5. How Does Http2MultiplexHandler Create Child Channels?

When a HEADERS frame opens a valid inbound stream, Netty creates an `Http2StreamChannel` and attaches the `inboundStreamHandler` passed to its constructor. Usually that is a `ChannelInitializer<Channel>`: each time a child is created, the initializer installs per-stream handlers.

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
// Attached to parent Channel after Http2FrameCodec:
parent.pipeline().addLast("h2-multiplex",
    new Http2MultiplexHandler(new ChannelInitializer<Channel>() {
        @Override
        protected void initChannel(Channel child) {
            child.pipeline().addLast("request", new StreamRequestHandler());
        }
    }));
~~~

`StreamRequestHandler` is the business class shown later. `new StreamRequestHandler()` must be instantiated per stream if the handler holds mutable state (request headers, bytes received, cancel flag). Do not reuse a single mutable handler instance across all streams by slapping `@Sharable` onto it arbitrarily. Section 8 presents a named `PerStreamInitializer` for reuse in a complete server.

**Note:** A child Channel may be marked active upon EventLoop registration before the corresponding HTTP/2 stream is actually active on the wire. For outbound streams, only after HEADERS have been successfully sent or received can the stream be considered validly open. Do not infer "the stream was accepted by the peer" solely from `child.isActive()`.

### Stream ID

Stream IDs are unique **within one HTTP/2 connection**, not globally unique across a service. Client-initiated requests received by a server typically have odd stream IDs; server-created streams follow HTTP/2 ID rules. Read the ID for logging/correlation:

~~~java
Http2StreamChannel stream = (Http2StreamChannel) ctx.channel();
int streamId = stream.stream().id();
Channel parent = stream.parent();
~~~

An outbound stream's ID may not yet be assigned before the first HEADERS frame. Use `Http2CodecUtil.isStreamIdValid(id)` to check whether an ID has been assigned; do not guess the ID from `Channel.id()`, which is Netty's Channel ID, not the HTTP/2 stream ID.

## 6. Which Frames Enter a Stream's Pipeline?

Stream handlers normally work with `Http2StreamFrame`:

| Frame/event | Scope | Typical handling |
| --- | --- | --- |
| `Http2HeadersFrame` | Stream | Read pseudo-headers `:method`, `:path`, `:authority`; check `isEndStream()`. |
| `Http2DataFrame` | Stream | Process `ByteBuf` payload, enforce byte limits, check `isEndStream()`. |
| Final HEADERS (trailers) | Stream | Do not treat as a new request; validate trailers and END_STREAM. |
| `Http2ResetFrame` / reset event | Stream | Cancel request, clean up state; close child as needed. |
| `Http2GoAwayFrame` | Connection, may also notify child | Do not open new streams per drain policy; handle refused streams. |
| `Http2SettingsFrame` | Connection | Observe/control on parent, not payload of one request. |
| `Http2PingFrame` | Connection | Connection liveness; not bound to a specific stream. |
| `Http2WindowUpdateFrame` | Flow control | Do not confuse with business payload. |

`Http2HeadersFrame.headers()` returns decompressed and reassembled headers (CONTINUATION is handled by the codec). Business handlers do not concatenate HPACK bytes or parse raw HTTP/2 frame headers.

### END_STREAM Does Not Close TCP

For example, bodyless GET requests can each be a single HEADERS frame with `END_STREAM=true`:

~~~text
Stream 1: HEADERS  :method=GET :path=/health  END_STREAM
Stream 3: HEADERS  :method=GET :path=/items   END_STREAM

Stream 3: HEADERS  :status=200
Stream 1: HEADERS  :status=200
Stream 1: DATA     "OK"                      END_STREAM
Stream 3: DATA     "[...]"                   END_STREAM
~~~

The two responses can return in a different order and still be valid, because the streams are isolated. `END_STREAM` marks the end of **one direction** of a stream; it does not close the parent TCP socket or block other streams.

## 7. Writing a Stream Handler: Each Stream Keeps Its Own State

The following example handles a simple `GET /health` request. It responds only once the end of the request is observed (HEADERS/DATA with `END_STREAM`), caps body bytes per stream, and sends the response via HEADERS + DATA. Each instance lives on **one** `Http2StreamChannel`, so fields `method`, `path`, and `bodyBytes` never bleed across concurrent streams.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.DefaultHttp2DataFrame;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.handler.codec.http2.Http2StreamChannel;
import io.netty.handler.codec.http2.Http2StreamFrame;
import java.nio.charset.StandardCharsets;

final class StreamRequestHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {
    private static final int MAX_BODY_BYTES = 32 * 1024;

    private boolean receivedHeaders;
    private boolean responded;
    private int bodyBytes;
    private String method;
    private String path;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, Http2StreamFrame frame) {
        if (responded) {
            return;
        }

        if (frame instanceof Http2HeadersFrame) {
            Http2HeadersFrame headersFrame = (Http2HeadersFrame) frame;
            if (!receivedHeaders) {
                receivedHeaders = true;
                Http2Headers headers = headersFrame.headers();
                CharSequence rawMethod = headers.method();
                CharSequence rawPath = headers.path();
                method = rawMethod == null ? "" : rawMethod.toString();
                path = rawPath == null ? "" : rawPath.toString();
            } else if (!headersFrame.isEndStream()) {
                // Demo trailing headers are accepted only at the end of the request.
                ctx.close();
                return;
            }

            if (headersFrame.isEndStream()) {
                respond(ctx);
            }
            return;
        }

        if (frame instanceof Http2DataFrame) {
            Http2DataFrame data = (Http2DataFrame) frame;
            if (!receivedHeaders) {
                ctx.close(); // DATA must not precede request HEADERS.
                return;
            }
            int size = data.content().readableBytes();
            if (size > MAX_BODY_BYTES - bodyBytes) {
                // Per-stream limit; stop/reset stream, do not close parent.
                ctx.close();
                return;
            }
            bodyBytes += size; // Demo discards payload bytes.
            if (data.isEndStream()) {
                respond(ctx);
            }
            return;
        }

        if (frame instanceof Http2ResetFrame) {
            ctx.close(); // Client reset this stream.
        }
    }

    private void respond(ChannelHandlerContext ctx) {
        if (responded) {
            return;
        }
        responded = true;

        boolean ok = "GET".equals(method) && "/health".equals(path);
        String status = ok ? "200" : "404";
        String body = ok ? "ok\n" : "not found\n";
        int id = ctx.channel() instanceof Http2StreamChannel
            ? ((Http2StreamChannel) ctx.channel()).stream().id()
            : -1; // EmbeddedChannel in unit tests has no HTTP/2 stream ID.

        Http2Headers headers = new DefaultHttp2Headers().status(status);
        headers.set("content-type", "text/plain; charset=utf-8");
        headers.set("x-demo-stream", Integer.toString(id));

        // HEADERS does not end the send direction; final DATA finishes response.
        ctx.write(new DefaultHttp2HeadersFrame(headers, false));
        ByteBuf content = ctx.alloc().buffer(body.length());
        try {
            content.writeCharSequence(body, StandardCharsets.UTF_8);
        } catch (RuntimeException | Error error) {
            content.release(); // Error during prepare before handoff.
            ctx.close();
            throw error;
        }
        ctx.writeAndFlush(new DefaultHttp2DataFrame(content, true))
           .addListener(future -> {
               if (!future.isSuccess()) {
                   ctx.close();
               }
               // Do not release content: DATA handed off to outbound pipeline.
           });
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
        if (evt instanceof Http2ResetFrame) {
            ctx.close();
            return;
        }
        ctx.fireUserEventTriggered(evt);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Classify/record metrics for this stream's error; do not close parent blindly.
        ctx.close();
    }
}
~~~

**Purpose of the demo:** illustrates stream isolation, HEADERS/DATA, and `END_STREAM`. It does not implement full routing, request validation, gRPC, streaming uploads, or HTTP caching. The response includes `x-demo-stream` for observing distinct stream IDs; production services should consider whether exposing stream IDs to clients is desirable.

### Responsibility for Inbound DATA

`SimpleChannelInboundHandler<Http2StreamFrame>` calls auto-release after `channelRead0` by default. `Http2DataFrame` is a reference-counted `ByteBufHolder`; the handler must **not** call `data.release()` again in the callback and must **not** retain `data.content()` to read after the callback. If payload must be passed to an async worker, copy or `retain()` first, then ensure the extra reference is released on every completion/cancellation path.

### Header and Trailer State

Initial HEADERS carries request pseudo-headers. Final HEADERS may carry **trailers** with `END_STREAM=true`; do not create a new request when encountering trailers. In the demo, valid trailers simply mark input completion. Real protocol handling must also validate permitted trailer fields and consistency of `content-length`, `:authority`, `:scheme`, `:method`, and `:path` per RFC 9113.

## 8. Per-Stream Pipelines Using ChannelInitializer

An initializer often attaches not just the business handler, but also per-request authentication, tracing, deadlines, and HTTP object adapters.

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;

final class PerStreamInitializer extends ChannelInitializer<Channel> {
    @Override
    protected void initChannel(Channel streamChannel) {
        streamChannel.pipeline()
            // Stateful handlers should be instantiated fresh per stream.
            // .addLast("auth", new StreamAuthHandler())
            // .addLast("deadline", new StreamDeadlineHandler())
            .addLast("business", new StreamRequestHandler());
    }
}
~~~

The commented-out handlers are extension points, not built-in classes. They must bound time/CPU and never block the EventLoop. If access to state shared across multiple streams is needed (such as per-account or per-connection rate limiting), use a thread-safe service or a properly synchronized **parent** attribute; never stuff shared state into static mutable fields of a stream handler.

| Handler | Where should it live? | Reason |
| --- | --- | --- |
| `SslHandler` | Parent | TLS is established once per TCP connection, not per stream. |
| `Http2FrameCodec` | Parent | Framing/SETTINGS/HPACK/connection flow control. |
| `Http2MultiplexHandler` | Parent | Creates/routes child Channels. |
| Connection tracing, SETTINGS observer | Parent | Connection-level attributes and events. |
| Request validation, auth, request timeout | Stream | Each request has its own metadata, deadline, and result. |
| `Http2StreamFrameToHttpObjectCodec` | Stream, if using `HttpObject` API | Converts stream frames into standard HTTP objects. |
| Body limits, routing, gRPC stream handling | Stream | Payloads must not mix across streams. |

**Do not write a raw `ByteBuf` as the final outbound type of a stream pipeline.** Per `Http2MultiplexHandler` Javadocs, writes reaching the head of a child pipeline must be `Http2StreamFrame`. You may pass a `ByteBuf` to an encoder **inside the child pipeline** if that encoder converts it into an `Http2DataFrame` before reaching the head; otherwise, the write will fail.

## 9. Minimal HTTPS/HTTP2 Server Program with ALPN

The following focuses on configuring parent and child pipelines using **Netty 4.2 NIO + Java 17**. For local demonstration, `SelfSignedCertificate` is used; never use unverified self-signed certificates in place of production trust/certificate management.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2Settings;
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.ApplicationProtocolNegotiationHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.util.SelfSignedCertificate;

public final class H2DemoServer {
    static SslContext newTlsContext(SelfSignedCertificate cert)
            throws Exception {
        return SslContextBuilder
            .forServer(cert.certificate(), cert.privateKey())
            .applicationProtocolConfig(new ApplicationProtocolConfig(
                ApplicationProtocolConfig.Protocol.ALPN,
                ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
                ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
                ApplicationProtocolNames.HTTP_2))
            .build();
    }

    static ChannelInitializer<SocketChannel> connectionInitializer(
            SslContext tls) {
        return new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline().addLast("tls", tls.newHandler(ch.alloc()));
                ch.pipeline().addLast("alpn",
                    new ApplicationProtocolNegotiationHandler(
                            ApplicationProtocolNames.HTTP_1_1) {
                        @Override
                        protected void configurePipeline(
                                ChannelHandlerContext ctx, String protocol) {
                            if (!ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                                // This demo does not provide HTTP/1.1 fallback.
                                ctx.close();
                                return;
                            }

                            Http2Settings limits = new Http2Settings()
                                .maxConcurrentStreams(100L)
                                .maxHeaderListSize(16 * 1024L);

                            ctx.pipeline()
                                .addLast("h2-frame",
                                    Http2FrameCodecBuilder.forServer()
                                        .initialSettings(limits)
                                        .build())
                                .addLast("h2-streams",
                                    new Http2MultiplexHandler(
                                        new PerStreamInitializer()));
                        }
                    });
            }
        };
    }

    public static void main(String[] args) throws Exception {
        SelfSignedCertificate cert = new SelfSignedCertificate("localhost");
        EventLoopGroup boss = new MultiThreadIoEventLoopGroup(
            1, NioIoHandler.newFactory());
        EventLoopGroup workers = new MultiThreadIoEventLoopGroup(
            NioIoHandler.newFactory());

        try {
            SslContext tls = newTlsContext(cert);
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childHandler(connectionInitializer(tls));

            Channel listener = server.bind("127.0.0.1", 8443)
                .syncUninterruptibly().channel();
            Runtime.getRuntime().addShutdownHook(
                new Thread(() -> listener.close().syncUninterruptibly()));
            System.out.println("Demo HTTPS/h2 listening on 127.0.0.1:8443");
            listener.closeFuture().syncUninterruptibly();
        } finally {
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
            cert.delete();
        }
    }
}
~~~

Place `H2DemoServer`, `PerStreamInitializer`, and `StreamRequestHandler` in the same package. All Netty dependencies must align on a 4.2 version compatible with the chosen JDK/runtime.

**Key points to understand:**

1. The parent TCP Channel receives `SslHandler` once, performs TLS/ALPN, then installs `Http2FrameCodec` and `Http2MultiplexHandler`.
2. When a new inbound stream arrives, `PerStreamInitializer` installs `new StreamRequestHandler()` for that child Channel; TLS/HPACK decoders are not duplicated per stream.
3. `maxConcurrentStreams(100L)` is exchanged via SETTINGS and does not replace connection-level and application-level admission control.
4. `server.bind()` and `closeFuture().syncUninterruptibly()` may be awaited only on main/lifecycle threads, never in an EventLoop callback.
5. The demo binds loopback and uses a self-signed certificate for local testing. Production requires trusted certificates, hardened TLS config, ALPN monitoring, DoS protections, and graceful GOAWAY/draining.

### Trying It Out

After compiling with Netty 4.2 and starting the server, you can run:

~~~bash
# Use -k only to verify the self-signed certificate of this local demo.
curl --http2 -k -i https://localhost:8443/health
curl --http2 -k -i https://localhost:8443/missing
~~~

Expected result: `/health` returns HTTP/2 200 with body `ok`; other endpoints return 404. The client must support HTTP/2 over ALPN (some curl/libcurl builds lack HTTP/2 support, in which case this command will not work); check the negotiated protocol via verbose output when needed. Never use `-k` against production servers.

## 10. One TCP Connection, Many Streams: Interleaved Request/Response

Suppose a client sends three requests on the same TLS connection:

~~~text
Parent TCP Channel P
  H2 stream #1: GET /slow     HEADERS END_STREAM
  H2 stream #3: GET /health   HEADERS END_STREAM
  H2 stream #5: GET /items    HEADERS END_STREAM

Each child has its own handler state:
  channel stream#1 -> handler#1: calls slow service
  channel stream#3 -> handler#3: fast reply
  channel stream#5 -> handler#5: query

Response order can be:
  #3 HEADERS + DATA END_STREAM
  #5 HEADERS + DATA END_STREAM
  #1 HEADERS + DATA END_STREAM
~~~

Multiplexing does **not** mean business callbacks on a connection run on three parallel threads. If all three children are served by one EventLoop, one blocking handler slows down the other streams on that connection even though the protocol permits interleaving.

### Why Must Request State Be Per-Stream?

If `currentPath`, `currentBody`, `requestId`, and `startNanos` were stored on a single parent handler, HEADERS for stream #3 could overwrite stream #1's HEADERS before stream #1's DATA arrives. Even without a thread-level data race, there is a **logical race between streams**.

The solution is creating one `StreamRequestHandler` per stream, or mapping state by stream ID with explicit lifecycle and limits. Per-stream pipelines are typically easier to read, test, and clean up than a large connection-level map.

## 11. Client: Creating Outbound Streams with Http2StreamChannelBootstrap

On an HTTP/2 client, the parent Channel uses `Http2FrameCodecBuilder.forClient()` and an `Http2MultiplexHandler`. When issuing a new request on a connection that has negotiated HTTP/2, create a stream **asynchronously** via `Http2StreamChannelBootstrap`.

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2StreamChannel;
import io.netty.handler.codec.http2.Http2StreamChannelBootstrap;
import io.netty.util.concurrent.Future;

// parent: TCP/TLS connection with ALPN=h2 and FrameCodec + MultiplexHandler installed.
Http2StreamChannelBootstrap streams =
    new Http2StreamChannelBootstrap(parent)
        .handler(new ChannelInitializer<Channel>() {
            @Override
            protected void initChannel(Channel streamChannel) {
                streamChannel.pipeline()
                    .addLast(new ClientStreamResponseHandler());
            }
        });

Future<Http2StreamChannel> opening = streams.open();
opening.addListener(done -> {
    if (!done.isSuccess()) {
        System.err.println("Cannot open stream: " + done.cause());
        return;
    }
    Http2StreamChannel child = opening.getNow();
    Http2Headers headers = new DefaultHttp2Headers()
        .method("GET")
        .scheme("https")
        .authority("localhost")
        .path("/health");

    // HEADERS carries END_STREAM=true because GET has no request body.
    child.writeAndFlush(new DefaultHttp2HeadersFrame(headers, true))
        .addListener(write -> {
            if (!write.isSuccess()) {
                child.close();
            }
        });
});
~~~

`ClientStreamResponseHandler` is the response handler shown next. The snippet assumes `parent` is already connected and has H2 handlers installed; do not call `open()` before TCP/TLS is ready for h2. `open()` returns `Future<Http2StreamChannel>`, **not** a bind/connect `ChannelFuture`; never block the EventLoop with `sync()` waiting for it.

### Client Response Handler

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2StreamFrame;
import java.nio.charset.StandardCharsets;

final class ClientStreamResponseHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, Http2StreamFrame frame) {
        if (frame instanceof Http2HeadersFrame) {
            Http2HeadersFrame headers = (Http2HeadersFrame) frame;
            System.out.println("Response status: " + headers.headers().status());
            // HEADERS may carry END_STREAM if the response has no body.
        } else if (frame instanceof Http2DataFrame) {
            Http2DataFrame data = (Http2DataFrame) frame;
            String part = data.content().toString(StandardCharsets.UTF_8);
            System.out.println("DATA: " + part);
            // Base class auto-releases frame after callback.
        }
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        ctx.close(); // Only this stream; connection is managed separately.
    }
}
~~~

This handler is illustrative only; production should not print each DATA chunk on the EventLoop or assume one DATA frame is a valid UTF-8 character boundary. To decode UTF-8 text when characters may split across DATA frames, use a streaming charset decoder or bounded accumulation before decoding.

### One Request = One Outbound Child Channel

Each call to `streams.open()` creates a new stream Channel, then sends HEADERS to open the stream. If the application wants 10 concurrent requests on **one connection**, call open/send 10 sets of HEADERS and handle each stream's Future; do not open 10 TCP connections just to avoid writing a stream handler.

Do not manually assign stream IDs when using `Http2StreamChannel`: Netty associates the stream with frames written in the child pipeline. If using `Http2FrameCodec` directly without multiplexing, managing `Http2FrameStream` and IDs via the connection-level API is a different model.

## 12. From Http2StreamFrame to HttpObject

Not every application wants to work directly with raw `Http2HeadersFrame`/`Http2DataFrame`. You can add `Http2StreamFrameToHttpObjectCodec` into the **child stream pipeline** to translate stream frames into ordinary HTTP objects.

~~~java
final class HttpObjectStreamInitializer extends ChannelInitializer<Channel> {
    @Override
    protected void initChannel(Channel child) {
        child.pipeline()
            .addLast("http2-to-http",
                new Http2StreamFrameToHttpObjectCodec(true))
            .addLast("aggregator",
                new HttpObjectAggregator(64 * 1024))
            .addLast("handler",
                new FullRequestHandler());
    }
}
~~~

`FullRequestHandler` is an application business handler processing `FullHttpRequest` (must be implemented yourself). `HttpObjectAggregator` buffers full bodies up to a limit, convenient for small requests but **unsuitable for large uploads/streaming**. For large payloads, process `HttpContent`/DATA chunks sequentially and enforce total byte caps, timeouts, and bounded queues to avoid memory exhaustion.

Commonly needed imports: `ChannelInitializer`, `Channel`, `Http2StreamFrameToHttpObjectCodec`, `HttpObjectAggregator`, and your `FullHttpRequest` handler. Do not add HTTP/1's `HttpServerCodec` into **the same child stream pipeline** as if it were still reading raw HTTP/1 bytes.

### When to Use the Adapter?

| Approach | Benefit | Trade-off |
| --- | --- | --- |
| Native `Http2StreamFrame` | Clear visibility into HEADERS, DATA, END_STREAM; easy flow-control/streaming management. | Business code must understand stream frame semantics. |
| `Http2StreamFrameToHttpObjectCodec` | Reuse handlers written against `HttpObject`. | Requires understanding conversion and HTTP/1 vs HTTP/2 differences. |
| Adapter + `HttpObjectAggregator` | Convenient `FullHttpRequest` delivery to business code. | Higher per-stream memory; unsuitable for large bodies. |
| Custom application framing/codec | Optimizes specific protocols (e.g., gRPC). | Requires deep verification of semantics and resource bounds. |

## 13. END_STREAM, Trailers, and Bidirectional Lifecycle

An HTTP/2 stream has two data transmission halves:

~~~text
Client -> Server:
  HEADERS (END_STREAM=false)
  DATA
  DATA    (END_STREAM=true)   <-- client finishes request

Server -> Client:
  HEADERS (END_STREAM=false)
  DATA
  DATA    (END_STREAM=true)   <-- server finishes response
~~~

If a request is headers-only (e.g. bodyless GET), initial HEADERS can carry `END_STREAM=true`. If a response has no body, the server can write:

~~~java
Http2Headers ok = new DefaultHttp2Headers().status("204");
ctx.writeAndFlush(new DefaultHttp2HeadersFrame(ok, true));
~~~

`END_STREAM` on a final HEADERS frame can also carry trailer fields; trailers never contain new request pseudo-headers. In a stream handler, track `receivedHeaders`, distinguish initial HEADERS from trailers, and never start a second request upon receiving trailers.

**Do not call `ctx.close()` immediately after writing the first HEADERS** if DATA/trailers remain to be sent. Closing the child channel before protocol completion can trigger RST_STREAM instead of a complete response. To clean up at the end, attach a `ChannelFutureListener` to observe the final write, then rely on stream lifecycle and application state.

## 14. Reference Counting of Http2DataFrame

`Http2DataFrame` implements `ByteBufHolder` and `ReferenceCounted` because it holds a `ByteBuf` payload. Multiplexing does not eliminate ownership contracts.

| Case | Correct action |
| --- | --- |
| `SimpleChannelInboundHandler<Http2StreamFrame>` auto-releases input | Read data only inside the callback; do not release again. |
| `ChannelInboundHandlerAdapter` consumes DATA, does not forward | Call `ReferenceCountUtil.release(frame)` after processing. |
| Handler forwards `ctx.fireChannelRead(frame)` | Ownership transferred; do not also release upstream. |
| Offloading DATA to an async worker | `retain()` or copy before callback ends; release extra ref on all exit paths. |
| Creating `new DefaultHttp2DataFrame(buf, true)` and writing | After handoff, outbound pipeline manages the reference. |
| Application queue holds unwritten DATA frame | Application must release on cancel/timeout/stream close. |
| Stream is RST while write is pending | Check write Future; do not double-release a handed-off frame. |

### Common Mistake

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, Http2StreamFrame frame) {
    if (frame instanceof Http2DataFrame) {
        Http2DataFrame data = (Http2DataFrame) frame;
        processLater(data.content()); // WRONG: auto-released after callback!
    }
}
~~~

A safe approach when business logic needs payload off the EventLoop is a bounded byte copy:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, Http2StreamFrame frame) {
    if (frame instanceof Http2DataFrame) {
        Http2DataFrame data = (Http2DataFrame) frame;
        if (data.content().readableBytes() > 8192) {
            ctx.close(); // Example chunk limit, not total body limit.
            return;
        }
        byte[] immutableBytes = new byte[data.content().readableBytes()];
        data.content().getBytes(data.content().readerIndex(), immutableBytes);
        submitBoundedWorker(immutableBytes);
    }
}
~~~

`submitBoundedWorker` is an application API and must have a bounded queue and rejection/cancellation policy. A small chunk does not imply a small total body; add a **per-stream** cumulative byte counter. Copying to the heap also consumes memory, so bound both payload size and concurrent task count.

### Why Not Release Both DATA and Content?

`Http2DataFrame.release()` manages the reference of the content holder. Calling both `data.release()` and `data.content().release()` for the same ownership can double-release. Likewise, once an outbound frame is handed to Netty, do not release it inside a write Future listener.

## 15. Flow Control: Stream Window and Connection Window

HTTP/2 enforces DATA flow control at both **stream** and **connection** levels. Each stream has its own window; the parent connection also has a total window. HEADERS, SETTINGS, PING, and many control frames are not subject to DATA flow control in the same way as DATA payloads.

~~~text
App produces DATA for stream #1 ──┐
                                 ├─> HTTP/2 scheduler/flow control
App produces DATA for stream #3 ──┘        |
                                    stream window #1/#3
                                    connection window
                                           |
                                        TCP send
~~~

The `Http2MultiplexHandler` Javadoc notes that `child.isWritable()` reflects the stream's writable state per its flow-control window, **and does not fully reflect the connection-level window**. If an application ignores writability and continuously emits large amounts of DATA, writes can pile up on the parent.

### True Backpressure

1. Cap DATA chunk size, e.g., a few KiB per chunk or per schema/config.
2. When `child.isWritable()==false`, pause the producer or bounded stream queue.
3. In `channelWritabilityChanged()`, resume only a moderate batch.
4. Track total outbound pending bytes and worker queues across the parent/service.
5. Never block the EventLoop waiting for the HTTP/2 window to grow; use callbacks.

For example, a handler writing chunks in an unbounded loop while the Channel is unwritable is a memory bug even if other streams keep working. Nor should `isWritable()==true` be taken as a guarantee every write will succeed, since the connection could close or the peer could send GOAWAY/RST.

### Inbound Flow Control and AUTO_STREAM_FLOW_CONTROL

Netty 4.2 includes `Http2StreamChannelOption.AUTO_STREAM_FLOW_CONTROL`: when enabled, the framework automatically emits `Http2WindowUpdateFrame` according to the option's semantics as frames are delivered to the pipeline. If disabled, the application must manage `WINDOW_UPDATE` itself matching consumed bytes to avoid deadlocks or letting peers send unbounded data.

**Important:** automatic window updates upon delivering a frame to the pipeline **do not equal** confirmation that async worker business logic has finished. A handler pushing DATA into an unbounded async queue can still OOM. True backpressure requires bounded queues and clear read/window accounting; do not disable auto flow control unless you understand consumption accounting thoroughly.

## 16. RST_STREAM: An Error Affecting Only One Stream

If a request exceeds a body limit or is no longer needed, the server can close the child `Http2StreamChannel`. Netty sends `RST_STREAM` with code `CANCEL` as needed to terminate that stream. Closing a **child** does not by default close the parent TCP connection; other streams can continue.

~~~text
Connection P (stays open)
   Stream #1  -> RST_STREAM(CANCEL) -> closed
   Stream #3  -> HEADERS/DATA ...    -> still active
   Stream #5  -> HEADERS/DATA ...    -> still active
~~~

In `StreamRequestHandler` above, `ctx.close()` on the `MAX_BODY_BYTES` overflow branch closes only the child Channel. To reset with a specific HTTP/2 error code, look at `Http2FrameStreamException` or send an appropriate `Http2ResetFrame` per API; never send `GOAWAY` to report a routine single-request error.

### Scoping Errors Properly

| Event | Desired scope | Action |
| --- | --- | --- |
| Invalid request, body too long | One stream | Return appropriate status while possible or RST_STREAM; clean up stream state. |
| Client cancels request | One stream | Receive reset, cancel that request's worker/timer. |
| Write Future fails on one stream | Usually stream | Classify failure, clean up state, avoid closing parent unnecessarily. |
| Connection protocol error / TLS failure | Parent connection | Close connection per policy; all children are affected. |
| Server shutdown/drain | Connection | Send GOAWAY when appropriate, wait for active streams until deadline, then close parent. |

Netty can deliver `Http2ResetFrame` or `Http2GoAwayFrame` to child pipelines via user events. **Do not assume every reset arrives through `channelRead0()`:** handle both lifecycle callbacks and user events if you retain workers/timers bound to a stream.

### Per-Stream Cleanup

~~~java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    cancelStreamWork();
    releaseUnsentStreamBuffers();
    ctx.fireChannelInactive();
}

@Override
public void handlerRemoved(ChannelHandlerContext ctx) {
    cancelStreamWork();
    releaseUnsentStreamBuffers();
}
~~~

`cancelStreamWork()` and `releaseUnsentStreamBuffers()` are application logic and must be **idempotent**. Only release buffers still owned by the application; DATA frames already handed to `writeAndFlush()` are managed by Netty. A reset stream must neither leak its own queue nor accidentally cancel another stream's work.

## 17. GOAWAY and Connection Lifecycle Management

`GOAWAY` is a connection-level event signaling that an endpoint is stopping acceptance of new streams or encountered an error. It carries `lastStreamId` so the peer can determine which streams might have been processed and which may be retried; HTTP application retry/idempotency rules must be followed.

~~~mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as Netty Server / Parent Channel
    participant A as Stream #1
    participant B as Stream #3
    C->>S: HEADERS stream #1
    C->>S: HEADERS stream #3
    S->>C: GOAWAY(lastStreamId = ...)
    Note over S: Reject new streams per policy
    S->>A: Drain already-started response
    S->>B: Drain or cancel at deadline
    S->>C: Close TCP after drain/timeout
~~~

When receiving GOAWAY on the client:

1. Do not issue new outbound streams on the draining parent connection.
2. Classify pending requests for retry based on stream ID and actual processing state.
3. Automatically retry only when the request is **safe/idempotent by design**, or carries an idempotency key.
4. Track active streams until they finish, time out, or are reset.
5. Open a new HTTP/2 connection if needed to serve subsequent requests.

On the server, closing the parent socket immediately when trying to stop accepting new streams can abort in-flight responses. Graceful shutdown should enforce a GOAWAY policy and deadline before closing the parent. `Http2FrameCodecBuilder.gracefulShutdownTimeoutMillis(...)` is one API to examine, though it does not replace stopping new business intake and awaiting business/worker completion.

## 18. Stream Lifecycle and channelInactive

Typical lifecycle of an inbound stream:

~~~text
HEADERS opens stream
  -> create Http2StreamChannel + per-stream pipeline
  -> channelActive (on child)
  -> HEADERS / DATA / trailers
  -> client END_STREAM
  -> server sends HEADERS / DATA / END_STREAM
  -> child channelInactive / handlerRemoved
  -> clean up state/request/workers
~~~

Exact callback order can vary with timing, resets, errors, half-closed state, and queued inbound reads. `channelInactive()` is the child's lifecycle cleanup signal, not an "ACK that the user received the response."

### Open/Close Principles

- **Closing child Channel:** affects one stream, may emit RST_STREAM if needed.
- **Closing parent TCP Channel:** affects every stream on the connection; avoid doing this for one request's validation error.
- **Each stream has a deadline:** one request's deadline must not automatically time out other connections.
- **Async workers:** when a stream closes, cancel the worker if possible; late results must never be written to an inactive child.
- **Do not retain child Channels indefinitely:** remove registries, timers, references, and metrics when lifecycle ends.
- **Do not block the EventLoop:** even though each stream has its own pipeline, streams on the same parent still share processing resources.

HTTP/2 stream IDs must never be arbitrarily reused on the same connection. When sending a new outbound request, use `Http2StreamChannelBootstrap` rather than trying to "reuse" a closed child Channel.

## 19. Resource Limits for Many Concurrent Streams

One connection can host many streams; DoS attacks or heavy client load can cause excessive RAM/CPU consumption over a single socket.

| Budget/limit | Why is it needed? | Where applied |
| --- | --- | --- |
| `SETTINGS_MAX_CONCURRENT_STREAMS` | Caps active streams advertised to peer. | Connection-level FrameCodec SETTINGS. |
| Header list size / HPACK limits | Prevents oversized headers and decompression CPU exhaustion. | Connection-level HTTP/2 codec/validation. |
| Body bytes per stream | Prevents unbounded uploads/request bodies. | Per-stream handler/decoder. |
| Request/stream deadline | Prevents streams from hanging forever. | Per-stream timer. |
| Outbound queue per stream | Prevents slow readers from accumulating DATA. | Stream producer/backpressure. |
| Total outstanding bytes per connection | Many small streams still add up. | Parent/service quota. |
| Total active connections | Each connection holds TLS/HPACK/flow-control state. | Server admission control. |
| Worker queue / concurrency | Protects CPU/JDBC/external dependencies. | Bounded executor/service semaphore. |

### A Simple Memory Sizing Model

~~~text
Memory used by an HTTP/2 service
  ≈ connection count × fixed connection state (TLS, HPACK, ...)
  + sum of state across all active streams
  + total queued DATA/pending writes
  + decoder cumulation / native buffers / worker payloads
~~~

This is a **sizing mental model**, not a standard Netty formula. Every small stream still has handlers, state, timers, and queues; 1,000 idle/waiting streams can consume significant memory despite low TCP socket count.

### Header Validation and Security

HTTP/2 uses pseudo-headers such as `:method`, `:path`, `:scheme`, and `:authority`. Never assume every frame reaching business logic contains valid values if validation settings were relaxed. Validate method/path, routing, header size, trailer policy, and user permissions. Guard against header injection, inconsistent path normalization between gateway/backend, request smuggling during downgrade/upstream conversion, and HTTP/2 floods via HEADERS/CONTINUATION/RST/PING.

Never share mutable authentication context across streams belonging to different users just because they share a connection (especially in proxies/multi-tenant deployments). The scope of security principals and authorization must match the protocol and system trust architecture.

## 20. When to Use MultiplexHandler vs Not?

| Need | Approach |
| --- | --- |
| HTTP/2 server handling many requests on one TLS connection | `Http2FrameCodec` + `Http2MultiplexHandler` + per-stream handler. |
| HTTP/2 client sending many concurrent requests | Client FrameCodec/Mux + `Http2StreamChannelBootstrap` per request. |
| Converting HTTP/2 to `HttpObject` for legacy business handlers | `Http2StreamFrameToHttpObjectCodec` on child, plus aggregation if bodies are small and bounded. |
| Pure HTTP/1.1 keep-alive | `HttpServerCodec`/HTTP/1 pipeline; no H2 multiplex needed. |
| gRPC over HTTP/2 | Compatible gRPC/HTTP2 codec stack; manage streams/frames and deadlines per gRPC protocol. |
| UDP datagrams | Datagram transport; never use H2 stream multiplexing for datagrams. |
| HTTP/3 | Use QUIC/HTTP3 stack; do not confuse H2 over TCP with H3 over QUIC. |

`Http2MultiplexCodec`/`Http2MultiplexCodecBuilder` are deprecated in Netty 4.2. Mixing old APIs with the FrameCodec + MultiplexHandler combination causes confusion about handler ownership and pipelines; for new code, prefer the APIs recommended in your version's docs.

## 21. EmbeddedChannel: Testing Stream Isolation Logic

`EmbeddedChannel` is very useful for testing individual stream handlers receiving HEADERS/DATA without opening a TCP socket. However, a plain `EmbeddedChannel` is **not** a real `Http2StreamChannel`. `StreamRequestHandler` in section 7 used `instanceof Http2StreamChannel`: in an isolated handler test, the ID falls back to `-1`; on a real child stream, the handler reads the ID from `stream().id()`.

### Testing Two Independent Streams

The test below creates two `EmbeddedChannel`s holding **two distinct handler instances**. Stream A sends HEADERS without END_STREAM, while stream B finishes first:

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.DefaultHttp2DataFrame;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.util.ReferenceCountUtil;
import java.nio.charset.StandardCharsets;

public final class StreamPipelineIsolationTest {
    private static DefaultHttp2HeadersFrame request(
            String path, boolean endStream) {
        return new DefaultHttp2HeadersFrame(
            new DefaultHttp2Headers()
                .method("GET")
                .scheme("https")
                .authority("localhost")
                .path(path),
            endStream
        );
    }

    static void assertResponse(
            EmbeddedChannel ch, String status, String expectedBody) {
        Object h = ch.readOutbound();
        Object d = ch.readOutbound();
        try {
            if (!(h instanceof Http2HeadersFrame)) {
                throw new AssertionError("Missing outbound HEADERS");
            }
            if (!(d instanceof Http2DataFrame)) {
                throw new AssertionError("Missing outbound DATA");
            }
            Http2HeadersFrame headers = (Http2HeadersFrame) h;
            Http2DataFrame data = (Http2DataFrame) d;
            if (!status.contentEquals(headers.headers().status())) {
                throw new AssertionError("Incorrect HTTP status");
            }
            if (!data.isEndStream()) {
                throw new AssertionError("Final DATA must have END_STREAM");
            }
            String actual = data.content().toString(StandardCharsets.UTF_8);
            if (!expectedBody.equals(actual)) {
                throw new AssertionError("Incorrect body: " + actual);
            }
        } finally {
            ReferenceCountUtil.release(h);
            ReferenceCountUtil.release(d);
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel streamA =
            new EmbeddedChannel(new StreamRequestHandler());
        EmbeddedChannel streamB =
            new EmbeddedChannel(new StreamRequestHandler());
        try {
            // A is still waiting for request END_STREAM.
            streamA.writeInbound(request("/health", false));
            if (streamA.readOutbound() != null) {
                throw new AssertionError("A must not respond prematurely");
            }

            // B finishes first, returning 404 immediately.
            streamB.writeInbound(request("/missing", true));
            assertResponse(streamB, "404", "not found\n");

            // A completes only when DATA END_STREAM arrives.
            streamA.writeInbound(new DefaultHttp2DataFrame(true));
            assertResponse(streamA, "200", "ok\n");
        } finally {
            streamA.finishAndReleaseAll();
            streamB.finishAndReleaseAll();
        }
        System.out.println("Stream state isolation: PASS");
    }
}
~~~

**What the test verifies:** handler A's state is not overwritten by B's HEADERS; A does not reply before END_STREAM; B can finish ahead of A; outbound DATA frames are released after the test takes ownership from the outbound queue.

**What the test does not verify:** TLS/ALPN, HTTP/2 preface, HPACK, MAX_CONCURRENT_STREAMS, wire interleaving, real RST_STREAM, or connection-level flow control. Those require integration tests with real parent `Http2FrameCodec` and `Http2MultiplexHandler`.

## 22. Integration Test: Two Streams on the Same Connection

A reliable integration test creates **one** HTTP/2 parent TCP/TLS connection and opens multiple outbound streams. Use `Http2StreamChannelBootstrap` to create two child channels and send two requests:

~~~text
Parent Channel P (TLS/ALPN=h2)
  StreamChannel A -- HEADERS GET /health END_STREAM -->
  StreamChannel B -- HEADERS GET /missing END_STREAM -->

Server:
  PerStreamInitializer -> handler A -> 200
  PerStreamInitializer -> handler B -> 404

Assertions:
  stream A.parent() == stream B.parent() == P
  stream A.stream().id() != stream B.stream().id()
  response A and response B are not mixed
  each stream has its own closeFuture/lifecycle
~~~

### Verification Checklist

1. TLS handshake completes and ALPN negotiates `h2`, not `http/1.1`.
2. Parent has `Http2FrameCodec` and `Http2MultiplexHandler` in proper order.
3. Open at least two outbound streams and send initial HEADERS on each child.
4. Observe valid, distinct stream IDs assigned within the same connection.
5. Make one stream slow (e.g., via simulated async delay) and verify the other finishes first.
6. Reset the slow stream; verify the fast stream's request/worker is not canceled.
7. Close the parent; verify remaining child Channels receive lifecycle close and cleanup.
8. Test small `SETTINGS_MAX_CONCURRENT_STREAMS` to verify configured admission/queuing or failure behavior.
9. Test large DATA / slow-reading peer to observe connection/stream flow control and bounded queues.
10. Put deadlines on integration tests so they do not hang forever if a peer omits END_STREAM.

Note: some HTTP client tools open extra TCP connections for parallel requests. Do not conclude multiplexing succeeded simply because two parallel requests both return 200. Verify **same parent Channel** and **different stream IDs**.

## 23. Common Errors and Fixes

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Client gets immediate protocol error on connect | ALPN/h2 not negotiated, HTTP/1.1 sent to h2 port, or missing preface. | Check TLS, ALPN, h2c, and handler ordering. |
| Stream handler never receives requests | Missing `Http2FrameCodec`, missing `Http2MultiplexHandler`, or wrong order. | Install codec then multiplex on parent. |
| Stream A's request mixes with stream B | Business handler holds mutable request state on parent/shared handler. | Create a fresh stateful handler per stream. |
| Raw `ByteBuf` written on child rejected | Child head requires `Http2StreamFrame`. | Wrap in `DefaultHttp2DataFrame` or install outbound encoder. |
| `IllegalReferenceCountException` | DATA used after auto-release, or double-released. | Copy/retain at right moment; release by proper owner. |
| Stream closes right after writing HEADERS | Child closed early while DATA remains or protocol expects reset. | Send HEADERS/DATA/END_STREAM and listen on final write Future. |
| `child.isActive()==true` yet outbound HEADERS fails | Child registered on EventLoop before stream opened on wire. | Check HEADERS write Future and stream ID. |
| Large stream slows connection / causes OOM | Ignoring stream writability and connection flow control. | Smaller chunks, bounded queues, total connection caps. |
| `maxConcurrentStreams` fails to stop DoS | SETTINGS does not cap total connections, total bytes, or CPU/worker queues. | Combine admission control, per-stream body limits, and timeouts. |
| `GOAWAY` treated as single-request error | GOAWAY is a connection-level signal. | Stop new streams on connection, drain/retry per policy. |
| Resetting one request drops all requests | Closing parent Channel instead of child stream. | Separate stream errors from connection errors. |
| Garbled UTF-8 when reading DATA | Decoding each DATA chunk independently when multi-byte chars split. | Use streaming UTF-8 decoder or bounded aggregation. |
| `HttpObjectAggregator` spikes RAM | Each stream buffers full body before processing. | Lower size cap or switch to streaming handler. |
| Client processes response before body ends | Not checking `isEndStream()`. | Track HEADERS, DATA, and END_STREAM/trailers. |
| Disabling auto flow control stalls stream | Not emitting WINDOW_UPDATE matching consumption. | Disable only with a flow-control design and tests. |
| Expired request leaves worker running | Not canceling task on child close/reset. | Deadlines, cancellation tokens, and cleanup in `channelInactive`. |
| Connection events invisible inside child | SETTINGS/PING are connection-scoped, not request data. | Place observers on parent in the right position. |
| Using `Http2MultiplexCodecBuilder` in new code | Legacy API is deprecated. | Prefer FrameCodecBuilder + MultiplexHandler. |

## 24. Practice Exercises

1. **Draw the pipeline:** diagram a parent Channel with TLS/ALPN, FrameCodec, and MultiplexHandler; draw three child pipelines for three streams on the same TCP connection.
2. **Stream state:** instantiate a fresh handler per stream, adding `requestId` and `startNanos`; verify interleaved HEADERS/DATA do not mix data.
3. **Bodyless GET:** send HEADERS `END_STREAM=true`, reply with HEADERS + DATA `END_STREAM=true`, and explain bidirectional completion.
4. **Streaming POST:** accumulate body bytes per stream with a 64 KiB cap; reply when the final DATA carries END_STREAM.
5. **Trailers:** send initial HEADERS, DATA, and trailing HEADERS `END_STREAM=true`; ensure no second request is started.
6. **HTTP object adapter:** add `Http2StreamFrameToHttpObjectCodec(true)` and handle `FullHttpRequest` behind a bounded aggregator.
7. **Flow control:** write a multi-chunk DATA producer; pause when `isWritable()==false` and resume when writable.
8. **Reset isolation:** reset stream A while B is running; confirm B completes and A's state/worker are cleaned up.
9. **GOAWAY:** simulate server draining; open no new streams, finish in-flight requests within deadline.
10. **Client bootstrap:** open 5 outbound streams via `Http2StreamChannelBootstrap` on one parent; inspect stream IDs after HEADERS.
11. **Reference counting:** read `Http2DataFrame` with `SimpleChannelInboundHandler` and with an adapter handler; compare release responsibilities.
12. **TLS:** verify ALPN h2, try an HTTP/1.1-only client, and confirm the demo server rejects rather than misparsing it.
13. **Memory quotas:** enforce per-stream body cap, max streams, worker queue limit, and total connection pending bytes simultaneously.
14. **EmbeddedChannel:** run `StreamPipelineIsolationTest` and extend it with oversized DATA and cleanup cases.

## 25. Self-Assessment Questions

1. **How many TCP sockets does one HTTP/2 connection have?** In this h2-over-TCP model, one connection binds to one TCP socket while carrying many logical streams.
2. **Where does Http2FrameCodec sit?** On the parent TCP ChannelPipeline.
3. **What is Http2MultiplexHandler's role?** Creating/routing a child `Http2StreamChannel` for each HTTP/2 stream.
4. **Does each stream need its own TLS handler?** No; TLS operates at the parent TCP connection level.
5. **Why is a fresh handler needed per stream?** So request/body/deadline state does not bleed across streams.
6. **Does `Http2StreamChannel.isActive()` prove outbound HEADERS were accepted by the peer?** No.
7. **What type must be written to a child pipeline?** `Http2StreamFrame`, such as `DefaultHttp2HeadersFrame` and `DefaultHttp2DataFrame`.
8. **Does `END_STREAM` close the TCP socket?** No; it closes one direction of a single stream.
9. **Which API do clients use to open an outbound stream?** `Http2StreamChannelBootstrap.open()` on a parent h2 connection.
10. **Must `Http2DataFrame` be released?** Yes, it has reference-counted ownership; whoever consumes it must release it unless an auto-releasing handler already does so.
11. **How does RST_STREAM differ from GOAWAY?** RST_STREAM affects one stream; GOAWAY signals connection-level stop/drain.
12. **Does child `isWritable()` reflect the entire connection window?** No; parent limits and total queue budgets are also needed.
13. **Is disabling `AUTO_STREAM_FLOW_CONTROL` safe by default?** No; the application must manage WINDOW_UPDATE properly.
14. **When is `Http2StreamFrameToHttpObjectCodec` used?** When you want to run `HttpObject`-based handlers on a child stream.
15. **Why is a body aggregator poor for large uploads?** It retains the entire body in memory until the cap or completion.
16. **Does `SETTINGS_MAX_CONCURRENT_STREAMS` replace all rate limiting?** No; it is only one HTTP/2 connection-level constraint.
17. **Does testing two EmbeddedChannels prove wire multiplexing?** No; integration tests with parent codec/mux and two child streams are required.
18. **When a child stream times out, should the parent be closed?** Usually no; close/reset the child per policy unless there is a true connection-level error.

**Completion criteria:** You can diagram and configure a parent H2 pipeline with `Http2FrameCodec + Http2MultiplexHandler`, create per-stream `ChannelInitializer`/handlers, send/receive HEADERS/DATA/END_STREAM with proper ownership, understand RST_STREAM/GOAWAY and flow control, and test stream isolation on the same connection.

## 26. Official References

- [Netty 4.2 — `Http2MultiplexHandler`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html): child stream channels, reference counting, stream writability, reset events.
- [Netty 4.2 — `Http2FrameCodec`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2FrameCodec.html) and [`Http2FrameCodecBuilder`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2FrameCodecBuilder.html): connection frame codec and server/client builder.
- [Netty 4.2 — `Http2StreamChannel`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2StreamChannel.html): logical Channel for a single HTTP/2 stream.
- [Netty 4.2 — `Http2StreamChannelBootstrap`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2StreamChannelBootstrap.html): creating outbound streams and Futures.
- [Netty 4.2 — `Http2StreamFrame`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2StreamFrame.html), [`Http2HeadersFrame`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2HeadersFrame.html), [`Http2DataFrame`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2DataFrame.html): HEADERS, DATA, END_STREAM, and ownership.
- [Netty 4.2 — `DefaultHttp2HeadersFrame`](https://netty.io/4.2/api/io/netty/handler/codec/http2/DefaultHttp2HeadersFrame.html) and [`DefaultHttp2DataFrame`](https://netty.io/4.2/api/io/netty/handler/codec/http2/DefaultHttp2DataFrame.html): constructing outbound stream frames.
- [Netty 4.2 — `Http2StreamFrameToHttpObjectCodec`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2StreamFrameToHttpObjectCodec.html): adapter for `HttpObject`.
- [Netty 4.2 — `Http2Settings`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2Settings.html), [`Http2StreamChannelOption`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2StreamChannelOption.html): SETTINGS and stream flow control.
- [Netty 4.2 — `Http2FrameStreamException`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2FrameStreamException.html): stream-scoped error and reset semantics.
- [Netty 4.2 — `ApplicationProtocolNegotiationHandler`](https://netty.io/4.2/api/io/netty/handler/ssl/ApplicationProtocolNegotiationHandler.html) and [`SslContextBuilder`](https://netty.io/4.2/api/io/netty/handler/ssl/SslContextBuilder.html): TLS/ALPN.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): pipeline unit testing, not a substitute for HTTP/2 wire-level tests.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): stream lifecycle, frames, flow control, settings, and error handling.

> **Remember:** `Http2FrameCodec` handles one HTTP/2 **connection**; `Http2MultiplexHandler` splits out `Http2StreamChannel`s, each with **its own pipeline and state**. HEADERS/DATA/END_STREAM belong to individual streams; SETTINGS/GOAWAY and connection flow control must be managed on the parent. Never block the EventLoop, never ignore backpressure, and never double-release DATA frames.
