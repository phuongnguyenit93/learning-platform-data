# Http2FrameCodec and the Frame Processing Model

## 1. Why Is HTTP/2 Processing Different from HTTP/1.1?

In HTTP/1.1, a request over TCP is typically represented by a request-line, headers, body, and message-boundary rules. HTTP/2 instead uses a **framed binary protocol**: a single TCP/TLS connection can carry multiple concurrent **streams**; each stream represents an independent HTTP exchange at the protocol layer.

For example, a mobile app sends simultaneous requests to fetch configuration, images, and account details over one HTTP/2 connection. DATA frames from those streams can interleave on the same TCP connection. If a handler assumes "one TCP Channel = one request" or concatenates all DATA into a shared body, data and responses will get mixed.

Netty 4.1 provides `Http2FrameCodec` to represent HTTP/2 frames as `Http2Frame` objects in the pipeline. Combined with `Http2MultiplexHandler`, frames can be routed per stream into separate **child stream Channels** so business code has more isolated state.

The lesson **"Http2FrameCodec and the Frame Processing Model"**, part of the **"HTTP/2 and Extensions"** chapter in **`RUNTIME_NETWORK_ENGINE_NETTY`**, focuses on building asynchronous network clients/servers with Netty; understanding `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP; managing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the EventLoop.

After this lesson, you can:

1. Explain HTTP/2 connection, stream, frame, and how they differ from HTTP/1.1 requests.
2. State the exact responsibilities of `Http2FrameCodec` and `Http2MultiplexHandler`.
3. Distinguish connection-level frames from stream-level frames.
4. Handle `Http2HeadersFrame`, `Http2DataFrame`, `Http2ResetFrame`, and stream close events.
5. Understand `END_STREAM`, `RST_STREAM`, `GOAWAY`, SETTINGS, and flow-control windows.
6. Set up a Netty pipeline using TLS ALPN and handle each stream independently.
7. Manage header/body limits, reference counting, slow streams, and backpressure.
8. Write handler tests with `EmbeddedChannel` and identify what must be integration-tested.

## 2. Three Units to Distinguish: Connection, Stream, and Frame

### 2.1. TCP/TLS Connection

A TCP `SocketChannel` represents **one transport connection** between client and server. If HTTPS is used, `SslHandler` performs TLS encryption/decryption on that connection. HTTP/2 over TLS uses a single HTTP/2 connection carrying streams and connection-level control frames.

An HTTP/2 connection has its own SETTINGS parameters, HPACK state, connection flow-control window, stream ID rules, and lifecycle. Closing the TCP connection affects all streams on the connection, whereas ending one stream does **not** require closing the TCP connection.

### 2.2. HTTP/2 Stream

A stream is a unit of exchange with a **stream identifier** within the connection. Each stream has its own state, headers, DATA, trailers, flow-control state, and termination conditions.

For client-initiated streams in HTTP/2, stream IDs are normally **odd**; server-initiated streams use **even** numbers per protocol rules (server push is rarely used today and requires capability/policy). Do not assume stream IDs are globally unique across the service; they are meaningful **within the scope of one connection**.

### 2.3. Frame

An HTTP/2 frame consists of a 9-byte binary header plus a payload whose length is indicated in the frame header. The frame type determines payload semantics: HEADERS, DATA, SETTINGS, PING, WINDOW_UPDATE, RST_STREAM, GOAWAY, PRIORITY, and protocol-defined extensions.

```mermaid
flowchart TD
    A["One TCP/TLS Channel"] --> B["HTTP/2 connection"]
    B --> C["Stream 1: request A"]
    B --> D["Stream 3: request B"]
    B --> E["Stream 5: request C"]
    C --> C1["HEADERS"]
    C --> C2["DATA"]
    C --> C3["END_STREAM"]
    D --> D1["HEADERS + END_STREAM"]
    E --> E1["HEADERS"]
    E --> E2["Multiple DATA frames"]
    E --> E3["RST_STREAM or END_STREAM"]
    B --> F["SETTINGS, PING, GOAWAY, WINDOW_UPDATE"]
```

**One frame does not equal one HTTP request.** A request may consist solely of HEADERS ending the stream, or HEADERS + many DATA frames + trailers. Conversely, a single TCP read may contain part of a frame or multiple frames; `Http2FrameCodec` handles binary parsing/framing.

### 2.4. Interleaving: Data from Streams Interleaves

```text
Frame order on the same TCP connection:

HEADERS stream=1  END_STREAM=false
HEADERS stream=3  END_STREAM=true
DATA    stream=1  "part-1"  END_STREAM=false
HEADERS stream=5  END_STREAM=false
DATA    stream=5  "part-A"  END_STREAM=false
DATA    stream=1  "part-2"  END_STREAM=true
DATA    stream=5  "part-B"  END_STREAM=true
```

This is a logical structural example; on the wire it uses binary frame headers and HPACK-encoded headers. Ending stream 1 does not close stream 5. An HTTP/2 client can also send new streams on the same connection unless GOAWAY/draining or limits forbid it.

### 2.5. HTTP/2 Still Runs on a TCP Byte Stream

HTTP/2 multiplexing removes the application's need to finish all of request/response A before sending request B on the same connection. However, because TCP delivers bytes in order, **TCP packet loss can still cause transport-layer head-of-line blocking** across the entire connection. Do not confuse HTTP/2 multiplexing with HTTP/3's QUIC stream transport.

## 3. What Does Http2FrameCodec Do and Not Do?

### 3.1. Codec Responsibilities

`Http2FrameCodec` is a connection-level Netty handler that converts **transport bytes** into frame objects and encodes outbound frame objects into valid HTTP/2 bytes. It integrates with the HTTP/2 connection encoder/decoder, enforcing protocol framing, connection settings, stream state, and flow control per Netty's logic.

In the connection-level pipeline:

```text
Inbound: TCP bytes → TLS decrypt → Http2FrameCodec → Http2Frame objects
Outbound: Http2Frame objects → Http2FrameCodec → TLS encrypt → TCP bytes
```

Object types visible through the frame API include:

| Interface / class | Meaning |
| --- | --- |
| `Http2Frame` | General abstraction for a frame/frame event. |
| `Http2StreamFrame` | Frame bound to a stream. |
| `Http2HeadersFrame` | HTTP headers or trailers on a stream, with `isEndStream()`. |
| `Http2DataFrame` | DATA with `ByteBuf content()`, `isEndStream()`, and padding info. |
| `Http2ResetFrame` | RST_STREAM: cancels or reports an error for a stream. |
| `Http2SettingsFrame` | SETTINGS on the connection. |
| `Http2PingFrame` | Connection-level PING. |
| `Http2GoAwayFrame` | GOAWAY: connection transitions to draining/stops new streams per policy. |
| `Http2WindowUpdateFrame` | Reports flow-control window updates. |
| `Http2FrameStream` | Stream identifier/state abstraction to attach frames to a stream. |

These are **groups of objects usable in the frame API**, not a guarantee that every control frame reaches the business handler: some ACKs and housekeeping are handled internally by the codec/handlers; specifics can vary by Netty version and pipeline.

### 3.2. What the Codec Does Not Solve Automatically

`Http2FrameCodec` does **not** automatically perform:

- Application routing by `:path` or HTTP method.
- Authentication/authorization and schema validation.
- *Total* per-request body limits at the business layer.
- Converting each stream into a Java `FullHttpRequest`.
- Buffering all DATA into one complete body.
- Retries, idempotency, circuit breaking, or end-to-end request deadlines.
- Isolating state per tenant, session, or upload object.
- Providing a separate `Channel` per stream if no multiplexer is installed.

If you are accustomed to HTTP/1.1's `HttpServerCodec` + `HttpObjectAggregator`, you cannot simply swap in `Http2FrameCodec` and expect `FullHttpRequest` directly. The frame API and streaming semantics are a different model.

### 3.3. Building the Codec

```java
import io.netty.handler.codec.http2.Http2FrameCodec;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;

Http2FrameCodec codec =
    Http2FrameCodecBuilder.forServer().build();
```

Use `forClient()` when building the client-side codec. Server and client have different roles regarding preface, stream IDs, stream initiation direction, and SETTINGS; do not use the wrong mode.

**Version note:** examples target Netty 4.1.x. Exact API overloads/behaviors should be checked against your project's pinned version, especially for codec builders, settings, and multiplexing.

## 4. Connection Foundations: Preface, SETTINGS, and TLS ALPN

### 4.1. Connection Preface Is Not an HTTP Request

HTTP/2 has a startup step (connection preface), SETTINGS exchange, and protocol state establishment. With cleartext prior-knowledge HTTP/2, the client sends the HTTP/2 wire connection preface; with HTTPS, both sides typically negotiate HTTP/2 via **ALPN** during the TLS handshake.

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant T as TLS / ALPN
    participant S as Netty server
    C->>T: TLS ClientHello (ALPN h2)
    T->>S: TLS handshake / select h2
    S-->>C: Handshake completed
    C->>S: HTTP/2 preface + SETTINGS
    S->>C: SETTINGS
    S-->>C: SETTINGS ACK per protocol
    C->>S: HEADERS stream 1
    C->>S: DATA stream 1 (if any)
    S-->>C: HEADERS/DATA response stream 1
```

This is a conceptual diagram and does not show every exact ordering detail of preface and SETTINGS ACK. Netty `Http2FrameCodec` handles the connection-level protocol so the application should not parse it manually from `ByteBuf`.

### 4.2. HTTP/2 Over TLS Requires Correct ALPN

ALPN distinguishes `h2` from `http/1.1`. The server must not feed HTTP/1.1 bytes into `Http2FrameCodec` or vice versa. An HTTPS pipeline may configure:

```text
SslHandler
ApplicationProtocolNegotiationHandler
  ↳ if ALPN = h2: Http2FrameCodec + Http2MultiplexHandler
  ↳ if ALPN = http/1.1: HttpServerCodec + HTTP/1.1 handlers
```

For TLS, `SslContext` must be configured to advertise the appropriate ALPN protocols. An `SslHandler` must be created **separately per TCP Channel**. Proper ALPN alone does not prove authorization: certificate validation, client identity, and application permissions still need their own policies.

### 4.3. h2c Prior Knowledge and HTTP/1.1 Upgrade

Do not conflate these cases:

| Connection method | Starting point | Notes |
| --- | --- | --- |
| HTTPS + ALPN `h2` | TLS handshake selects h2 | Standard for HTTP/2 clients/servers. |
| Cleartext HTTP/2 prior knowledge | Client sends HTTP/2 preface directly | Use only on listeners/configs explicitly supporting h2c. |
| HTTP/1.1 Upgrade `h2c` | Starts as HTTP/1.1 then switches protocol | Requires upgrade pipeline and valid HTTP2-Settings, more complex. |

`Http2FrameCodec` **does not automatically detect all HTTP/1.1 upgrade styles** just by being added to a pipeline. If h2c upgrade is required, build an explicit upgrade flow with the corresponding Netty handlers rather than trying to parse an HTTP/1.1 request with the H2 frame decoder.

## 5. Stream Identity and Lifecycle

### 5.1. Do Not Mix Stream-Level and Connection-Level

Some frames bind to **a stream**, such as HEADERS and DATA; others affect the **connection**, such as SETTINGS, PING, or GOAWAY. WINDOW_UPDATE can pertain to either the connection or a stream depending on its wire stream ID.

```mermaid
flowchart TD
    A["Frame from Http2FrameCodec"] --> B{"Stream-level frame?"}
    B -->|Yes| C["Get Http2FrameStream / stream ID"]
    C --> D["Route to stream state"]
    D --> E["HEADERS / DATA / RST_STREAM"]
    B -->|No| F["Connection control"]
    F --> G["SETTINGS / PING / GOAWAY / flow control"]
    E --> H["End stream, clean up state"]
    G --> I["Update connection policy"]
```

Do not use a `currentRequest` field on the parent Channel to hold a body: frames from streams 1 and 3 can interleave. If handling directly on the parent, you need a dispatcher with **per-stream** state and thorough cleanup.

### 5.2. END_STREAM Differs from END_HEADERS

`END_HEADERS` is a wire flag marking the end of a header block (which may span CONTINUATION frames). `END_STREAM` marks that the sender has finished sending data on that stream. Two distinct meanings:

- HEADERS with `END_STREAM=true` can be a bodyless GET request.
- HEADERS with `END_STREAM=false` means DATA or trailers may follow.
- DATA with `END_STREAM=true` means the sender finishes the body in that frame.
- Final HEADERS carrying trailers can also end the stream.

The codec handles header-block/CONTINUATION fragmentation and HPACK so business code receives `Http2HeadersFrame` at the logical frame level. Do not reassemble CONTINUATION using a string parser inside a business handler.

### 5.3. Stream States

In the HTTP/2 model, a stream transitions through states such as `idle`, `open`, `half-closed (local)`, `half-closed (remote)`, and `closed`. The server receiving request HEADERS followed by END_STREAM from the client does not mean the server must close immediately: the server can still send response HEADERS/DATA from the local side.

RST_STREAM terminates a stream with error/cancel semantics; it does not mean the entire TCP connection failed. Severe connection-level protocol violations can lead to GOAWAY or closing the Channel.

### 5.4. GOAWAY and Draining

GOAWAY announces that one end of the connection will no longer accept new streams per GOAWAY rules, accompanied by the relevant **last stream ID**. It supports closing/draining the connection rather than abruptly cutting all streams.

Upon receiving or sending GOAWAY, client/server must manage in-flight streams, streams accepted prior to GOAWAY, deadlines, and retry safety. **Do not** retry a side-effecting operation solely upon receiving GOAWAY without verifying whether the server processed it.

## 6. Pseudo-Headers, HPACK, and HTTP Semantics

### 6.1. HTTP/2 Headers Have No HTTP/1.1 Request-Line

An HTTP/2 request uses pseudo-headers like:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /health
accept: application/json
```

This is a logical decoded representation, **not** HTTP/2 wire text. For responses, `:status` carries the status code, e.g. `:status: 200`.

Pseudo-headers have strict rules: they must be present/valid for the request type and precede regular header fields in the HTTP/2 header block. Requests such as CONNECT have special rules. `connection` and HTTP/1.1 connection-specific headers are disallowed in HTTP/1.1 form, while `TE` has special constraints.

Let the Netty HTTP/2 decoder validate protocol-level header rules, then have the application validate method, authority, content type, route, authentication, and business schema.

### 6.2. HPACK Is Connection-Scoped Header Compression

HTTP/2 uses **HPACK** to represent header fields more efficiently; the encoder/decoder manages dynamic tables and state per connection. A header block on the wire can be much smaller than the decompressed header list.

This means:

- Limiting *frame size* does not automatically limit the decoded header list.
- You must enforce `maxHeaderListSize` and HPACK decoder/table resources per Netty/settings policy.
- Do not use the compressed header block byte length as an upper bound for JSON/business memory.
- Do not reuse connection A's HPACK decoder state for connection B.
- Logging raw headers can expose Authorization/Cookie; use redaction.

### 6.3. Content-Length Must Still Be Consistent If Present

HTTP/2 delimits bodies using DATA frames and END_STREAM, **not** `Transfer-Encoding: chunked` as in HTTP/1.1. An HTTP/2 request may include `content-length`, which must match actual DATA payload bytes per the protocol. If the application needs to cap body size, it must **accumulate decoded DATA bytes**, not blindly trust the length header.

Do not use HTTP/1.1 `HttpObjectAggregator` by default when the pipeline emits `Http2HeadersFrame`/`Http2DataFrame`. To convert HTTP/2 streams to the HTTP object model, use a properly designed and memory-bounded adapter/converter.

## 7. Two Architectures for Processing Frames in Netty

### 7.1. Approach A: One Parent Handler Routing by Http2FrameStream

A connection-level pipeline might look like:

```java
ChannelPipeline p = ch.pipeline();
p.addLast("h2FrameCodec",
    Http2FrameCodecBuilder.forServer().build());
p.addLast("connectionFrameHandler",
    new PerConnectionFrameDispatcher());
```

In this model, `PerConnectionFrameDispatcher` is an application-implemented class. The handler must:

- Read `frame.stream()` of each `Http2StreamFrame`.
- Create/remove state maps **per stream**, not per "current request."
- Validate pseudo-headers and per-stream body limits.
- Coordinate HEADERS/DATA/trailers ordering, END_STREAM, and resets.
- Handle RST_STREAM, GOAWAY, connection close, and cancel pending tasks.
- Release reference-counted DATA frames according to ownership.
- Send response frames attached to the proper stream.

`Http2FrameCodec` does not automatically make downstream code stream-isolated. If all streams run in one handler sharing a single `ByteBuf` accumulation or `pendingResponse` field, interleaving frames will break it.

### 7.2. Approach B: Http2MultiplexHandler Creates Child Channels per Stream

```mermaid
flowchart TD
    A["TCP SocketChannel (parent)"] --> B["SslHandler / h2"]
    B --> C["Http2FrameCodec"]
    C --> D["Http2MultiplexHandler"]
    D --> S1["Http2StreamChannel 1"]
    D --> S3["Http2StreamChannel 3"]
    D --> S5["Http2StreamChannel 5"]
    S1 --> P1["Stream pipeline A"]
    S3 --> P3["Stream pipeline B"]
    S5 --> P5["Stream pipeline C"]
    P1 --> H1["Request handler A"]
    P3 --> H3["Request handler B"]
    P5 --> H5["Request handler C"]
```

When the multiplexer is installed, it routes `Http2StreamFrame`s to their respective `Http2StreamChannel`s. Each child stream Channel has its own `ChannelPipeline` and handler state; the parent TCP Channel remains **one connection**.

This lets a handler process a stream like a stateful independent request/response flow, without turning HTTP/2 streams into TCP sockets. Streams still share the TCP connection, TLS session, connection flow-control window, and process resources.

### 7.3. Comparison: When to Use Which

| Criterion | Parent frame handler | Multiplex stream child |
| --- | --- | --- |
| Objects seen by handler | Frames of multiple streams on parent | Frames of that specific stream |
| Per-stream state | Manually build map/dispatcher | Can hold in per-child handler instance |
| Lifecycle cleanup | By stream ID/frame state map | Also leverages child stream Channel lifecycle |
| Common bug | Mixing DATA between streams | Confusing child stream close with parent close |
| Best suited for | Gateways, low-level frame inspection, custom scheduling | Per-request HTTP services, stream-isolated business logic |
| Trade-off | Centralized control but complex state machine | Allocates child channels/handlers, still needs per-stream resource limits |

You can place a connection-level monitoring handler between the codec and multiplexer to measure connection frames; if the monitor only observes, it must forward messages via `ctx.fireChannelRead(msg)` and not release objects handed downstream.

## 8. Practical Server Pipeline: HTTPS + ALPN + HTTP/2 Multiplex

### 8.1. TCP Listener and TLS Context

An NIO server uses `ServerBootstrap` with a child initializer. An initialization structure might be:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.ssl.SslContext;

// Server SslContext configured for ALPN h2 in security initialization.
SslContext sslContext = createConfiguredAlpnSslContext();

EventLoopGroup boss = new NioEventLoopGroup(1);
EventLoopGroup workers = new NioEventLoopGroup();
try {
    ChannelFuture bound = new ServerBootstrap()
        .group(boss, workers)
        .channel(NioServerSocketChannel.class)
        .childHandler(new H2TlsInitializer(sslContext))
        .bind(8443).sync(); // Main thread only, not inside EventLoop.

    bound.channel().closeFuture().sync();
} finally {
    boss.shutdownGracefully();
    workers.shutdownGracefully();
}
```

`createConfiguredAlpnSslContext()` is a deployment-supplied helper setting up certificate/private key, trust policy, TLS protocol, and ALPN; **it is not a built-in Netty API**. The example uses this placeholder to focus on the frame/stream model and discourages creating TLS servers with hardcoded certificates.

### 8.2. Initializing the Pipeline After ALPN

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http2.*;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.ApplicationProtocolNegotiationHandler;
import io.netty.handler.ssl.SslContext;

public final class H2TlsInitializer extends ChannelInitializer<SocketChannel> {
    private final SslContext sslContext;

    public H2TlsInitializer(SslContext sslContext) {
        this.sslContext = sslContext;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();
        p.addLast("tls", sslContext.newHandler(ch.alloc()));

        p.addLast("alpn", new ApplicationProtocolNegotiationHandler(
                ApplicationProtocolNames.HTTP_1_1) {
            @Override
            protected void configurePipeline(
                    ChannelHandlerContext ctx, String protocol) {
                if (!ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                    // This example listener permits HTTP/2 only.
                    ctx.close();
                    return;
                }

                Http2Settings initialSettings = new Http2Settings()
                    .maxConcurrentStreams(100L)
                    .maxHeaderListSize(16 * 1024L)
                    .initialWindowSize(65_535);

                ctx.pipeline().addLast("h2-frame-codec",
                    Http2FrameCodecBuilder.forServer()
                        .initialSettings(initialSettings)
                        .build());

                ctx.pipeline().addLast("h2-multiplex",
                    new Http2MultiplexHandler(
                        new ChannelInitializer<Channel>() {
                            @Override
                            protected void initChannel(Channel streamChannel) {
                                streamChannel.pipeline().addLast(
                                    "streamHandler",
                                    new HealthStreamHandler());
                            }
                        }));
            }
        });
    }
}
```

Key takeaways from this initializer:

- `SslHandler` precedes the HTTP/2 decoder to strip TLS before parsing H2.
- `ApplicationProtocolNegotiationHandler` adds the frame codec only when ALPN confirms `h2`. The example closes the connection if h2 is not selected; services supporting HTTP/1.1 can add a separate HTTP/1.1 pipeline instead of closing.
- `Http2FrameCodecBuilder.forServer()` creates the connection-level codec.
- `Http2MultiplexHandler` is added **after** the frame codec.
- `new HealthStreamHandler()` is instantiated per stream Channel; do not share a handler with mutable request state.
- `Http2Settings.maxConcurrentStreams` and `maxHeaderListSize` are HTTP/2 parameters **advertised to the peer**; enforcing resource budgets, request quotas, and per-request limits still requires policy and testing against your Netty version.
- `initialWindowSize` is the HTTP/2 flow-control initial window, not max body size.
- `SslContext` may be shared per Netty's contract; a new `SslHandler` is created for each TCP connection.

### 8.3. No h2c Upgrade Needed for This ALPN Example

This is an **HTTPS ALPN-negotiated h2** pipeline. To run h2c prior knowledge or HTTP/1.1 Upgrade, configure a different listener/pipeline with appropriate preface/upgrade handlers. Do not copy this ALPN initializer, remove `SslHandler`, and expect h2c and HTTP/1.1 clients to all work together.

## 9. Handler Example: HEADERS → Response HEADERS + DATA

### 9.1. A Stream Accepting Only GET /health

The following example accepts only bodyless requests: `GET /health` with HEADERS `endStream=true`. Every child stream gets its own handler instance. Other routes return 404. Requests with unsupported bodies receive RST_STREAM illustrating endpoint policy.

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.*;

import java.nio.charset.StandardCharsets;

public final class HealthStreamHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    private boolean finished;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Http2StreamFrame frame) {

        if (finished) {
            return; // Ignore further business requests on this stream.
        }

        if (frame instanceof Http2HeadersFrame) {
            Http2HeadersFrame request = (Http2HeadersFrame) frame;
            Http2Headers headers = request.headers();

            if (!request.isEndStream()) {
                finished = true;
                ctx.writeAndFlush(new DefaultHttp2ResetFrame(
                    Http2Error.PROTOCOL_ERROR));
                return;
            }

            String method = String.valueOf(headers.method());
            String path = String.valueOf(headers.path());
            finished = true;

            if (!"GET".equals(method) || !"/health".equals(path)) {
                Http2Headers notFound =
                    new DefaultHttp2Headers().status("404");
                ctx.writeAndFlush(
                    new DefaultHttp2HeadersFrame(notFound, true));
                return;
            }

            Http2Headers ok = new DefaultHttp2Headers()
                .status("200")
                .add("content-type", "text/plain; charset=utf-8");

            // Inbound already had END_STREAM from client, yet server still
            // sends HEADERS then DATA to complete the local side.
            ctx.write(new DefaultHttp2HeadersFrame(ok, false));
            ctx.writeAndFlush(new DefaultHttp2DataFrame(
                Unpooled.copiedBuffer("OK", StandardCharsets.UTF_8),
                true)); // Final DATA: END_STREAM=true.
            return;
        }

        if (frame instanceof Http2DataFrame) {
            // Endpoint accepts only bodyless GET.
            finished = true;
            ctx.writeAndFlush(new DefaultHttp2ResetFrame(
                Http2Error.PROTOCOL_ERROR));
        }
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Illustrative policy: error on this stream -> close child stream,
        // do not proactively close parent TCP connection.
        ctx.close();
    }
}
```

**Why doesn't the example manually attach the stream to outbound frames?** When the handler is attached inside an `Http2StreamChannel` created by `Http2MultiplexHandler`, the stream-child outbound path binds messages to the child's stream. In a model processing frames **directly on the parent**, you must assign the proper `Http2FrameStream` when writing stream frames, e.g., `new DefaultHttp2HeadersFrame(...).stream(stream)` or `new DefaultHttp2DataFrame(...).stream(stream)` per the API.

**Do not** reuse the same `HealthStreamHandler` across all child streams because `finished` is mutable per-stream state. `Http2MultiplexHandler` routes stream frames to children automatically; business handlers need no static global map of "current stream."

### 9.2. Headers and DATA in the Response

In the example:

1. Client sends HEADERS with `END_STREAM=true`, meaning the client's part of the stream is finished.
2. Server sends HEADERS `:status=200` with `END_STREAM=false`, because DATA follows.
3. Server sends DATA containing "OK" with `END_STREAM=true`.
4. The stream can finish once both directions are done and lifecycle cleanup runs.

If the response has **no body**, you can send HEADERS with `END_STREAM=true` and send no DATA. Do not send an unnecessary DATA frame just to close the stream.

### 9.3. What Happens If the Client Sends Trailers?

In this example endpoint that rejects request bodies, an initial HEADERS without END_STREAM is reset, so trailers are not supported. For upload/streaming endpoints, you must distinguish **initial HEADERS** from **trailing HEADERS**, validate trailers, accumulate DATA, and finish when END_STREAM appears on DATA or trailing HEADERS.

A handler that sets `responseComplete=true` on the first HEADERS will drop the body. A handler that checks only DATA with END_STREAM while ignoring trailer HEADERS with END_STREAM can hang the request.

### 9.4. RST_STREAM Is Not HTTP 4xx

`RST_STREAM` is a control frame ending the stream at the HTTP/2 layer, with HTTP/2 error codes like `PROTOCOL_ERROR`, `CANCEL`, or `REFUSED_STREAM`. It is **not** HTTP response status `400` or `404`. If a request is valid but the route does not exist, normally return HEADERS response status 404. If framing/stream protocol is invalid, resetting the stream may be appropriate.

The client must distinguish "bad HTTP response status" from "stream produced no response because it was reset" when deciding on retries.

## 10. Handling HEADERS, DATA, and Bodies per Stream

### 10.1. Stateful Upload Handler

For POST, each child stream handler maintains state such as `requestHeadersSeen`, `receivedBytes`, `maxAllowedBytes`, deadline, and application sink. Each DATA frame has a `ByteBuf`, and limits must be checked **before adding** to prevent overflow:

```java
private long receivedBytes;
private final long maxBodyBytes = 1024 * 1024;

private boolean reserveBodyBytes(int n) {
    if (n < 0 || receivedBytes > maxBodyBytes
            || n > maxBodyBytes - receivedBytes) {
        return false;
    }
    receivedBytes += n;
    return true;
}
```

When receiving `Http2DataFrame`:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, Http2StreamFrame frame) {
    if (frame instanceof Http2DataFrame) {
        Http2DataFrame data = (Http2DataFrame) frame;
        int n = data.content().readableBytes();

        if (!reserveBodyBytes(n)) {
            ctx.writeAndFlush(
                new DefaultHttp2ResetFrame(Http2Error.CANCEL));
            return;
        }

        // Process/copy chunk immediately inside callback.
        // SimpleChannelInboundHandler auto-releases DATA by default.
        if (data.isEndStream()) {
            finishUploadAndReply(ctx);
        }
    }
}
```

These two snippets are **fragments of an upload handler**, not a complete class: a real implementation must also handle initial HEADERS, trailers, `content-length` consistency, authentication, deadlines, sink failures, and cleanup. `reserveBodyBytes` and `finishUploadAndReply` are application-implemented methods.

### 10.2. Total Body Can Span Many DATA Frames

`maxFrameSize` on an HTTP/2 connection is not `maxBodyBytes`. For instance, a protocol max DATA payload/frame of 16 KiB with a 100 MiB request body uses thousands of frames; without per-stream cumulative counting, it can still exhaust memory/CPU.

A service may enforce:

- Max request body bytes per stream.
- Max concurrent active streams per connection.
- Max concurrent requests and body buffers server-wide.
- Max header list bytes, HPACK dynamic table policy.
- Request/body receive deadlines and minimum rates if the threat model warrants it.
- Per-tenant quotas, worker queues, and disk/DB throughput control.

### 10.3. Avoid Shared Mutable State Across Streams

```java
// WRONG if handler instance is shared across all streams:
private ByteBuf currentBody;
private String currentUser;
private long currentLength;

// RIGHT in child stream model:
new StreamUploadHandler(); // One instance per child stream.
// Or if handling on parent, map state by stream identity.
```

Completing one stream does not permit clearing another stream's body or promise. Multiple child stream Channels share the parent's EventLoop, yet state isolation remains the responsibility of handler design.

### 10.4. DATA Does Not Mean Every Frame Is a Complete Application Payload

One DATA frame may be a small slice of a JSON document, protobuf message, or file. Do not attempt to parse whole JSON on every DATA frame assuming each frame is a full application record unless the application protocol explicitly defines that. For streaming parsers, keep parser state per stream and enforce appropriate bounds on bytes, depth, fields, CPU, and recursion.

## 11. Flow Control, Backpressure, and Resource Limits

### 11.1. Two Flow-Control Window Levels

HTTP/2 DATA uses flow control at least at two scopes:

1. **Connection window:** limits DATA bytes in flight for the entire HTTP/2 connection.
2. **Stream window:** limits DATA bytes in flight individually for each stream.

The receiver advertises additional quota via `WINDOW_UPDATE`. The `INITIAL_WINDOW_SIZE` setting adjusts initial stream-level windows and does **not** automatically bound whole bodies or total application memory.

```mermaid
flowchart TD
    A["Sender wants to send DATA"] --> B{"Connection window available?"}
    B -->|No| C["Wait for connection WINDOW_UPDATE"]
    B -->|Yes| D{"Stream window available?"}
    D -->|No| E["Wait for stream WINDOW_UPDATE"]
    D -->|Yes| F["Http2FrameCodec encodes DATA accordingly"]
    F --> G["TCP outbound queue"]
    G --> H["Peer receives and consumes DATA"]
    H --> I["WINDOW_UPDATE per flow-control policy"]
    I --> B
```

**Important:** Frame/connection flow control does not replace bounding application tasks. A handler can receive DATA and push every `ByteBuf` into an unbounded global queue, growing memory even as wire-level windows are replenished.

### 11.2. Child Stream and Parent Writability

`Channel.isWritable()` on a child/parent stream reflects write/backpressure state per the Netty implementation, yet does not prove the peer received the response or finished processing the stream. HTTP/2 flow-control windows and TCP outbound buffers/writability are related but distinct mechanisms.

Do not wait using `Future.sync()`, `Thread.sleep()`, or `while (!ch.isWritable())` loops in the EventLoop. Coordinate `channelWritabilityChanged`, listeners, and bounded queues; resume producers only when capacity returns. If using `AUTO_READ=false`, ensure a path to re-enable reads and test its effect on flow control.

### 11.3. Avoiding Stream Starvation

Stream A uploading continuously can consume CPU, disk, memory, and the connection window, starving stream B even though frame-level interleaving is allowed. Design per-stream quotas, deadlines, and fair scheduling; monitor resources both **per-connection** and **globally**.

`maxConcurrentStreams` exchanged in SETTINGS does not mean "every stream will always get enough CPU." A long-lived active stream can overload a service if body/duration/rate limits are absent.

### 11.4. Frame and ByteBuf Ownership

`Http2DataFrame` holds a `ByteBuf` and is reference-counted. With a handler:

```java
public final class DataObserver
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Http2StreamFrame frame) {
        if (frame instanceof Http2DataFrame) {
            Http2DataFrame data = (Http2DataFrame) frame;
            ByteBuf bytes = data.content();

            // Use bytes immediately in callback.
            recordBytes(bytes.readableBytes());
        }
    }
}
```

In `SimpleChannelInboundHandler` by default, accepted inbound frames are auto-released after the callback. If you need to store/forward DATA to an async worker, **copy** or `retain()` before the callback ends, then release each reference exactly once when the operation finishes, cancels, times out, or the Channel closes.

If using `ChannelInboundHandlerAdapter`, you must forward with `ctx.fireChannelRead(frame)` or consume and release the message according to ownership. Do not both forward a frame and release it (unless a new reference was retained with clear ownership).

**Do not emit unlimited `WINDOW_UPDATE` frames to "open the valve"** while the application queue is full. Returning flow-control credit should match how Netty manages DATA consumption and event processing; only write a custom flow controller if you thoroughly understand the codec/transport contract for your version.

## 12. HTTP/2 Client: Creating New Streams on a Ready Connection

### 12.1. One Connection, Multiple Logical Operations

A client can maintain one parent TCP/TLS Channel, finish ALPN, HTTP/2 preface/SETTINGS, and have `Http2FrameCodec` + `Http2MultiplexHandler` installed. Each logical operation opens a new `Http2StreamChannel` on **the same parent connection** instead of calling `Bootstrap.connect()` per request.

Concurrent stream count must still obey peer SETTINGS, flow-control windows, client-side concurrency caps, and overall memory budgets. A connection that has received GOAWAY/closed can no longer accept new streams as a healthy connection.

### 12.2. Http2StreamChannelBootstrap

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.handler.codec.http2.*;

public final class H2ClientStreams {
    public static void openHealthStream(Channel connectionChannel) {
        Http2StreamChannelBootstrap bootstrap =
            new Http2StreamChannelBootstrap(connectionChannel);

        bootstrap.handler(new ChannelInitializer<Channel>() {
            @Override
            protected void initChannel(Channel streamChannel) {
                streamChannel.pipeline().addLast(
                    new ClientStreamResponseHandler());
            }
        });

        bootstrap.open().addListener(opened -> {
            if (!opened.isSuccess()) {
                reportOpenFailure(opened.cause());
                return;
            }

            Channel stream = (Channel) opened.getNow();
            Http2Headers request = new DefaultHttp2Headers()
                .method("GET")
                .scheme("https")
                .authority("api.example.test")
                .path("/health");

            stream.writeAndFlush(
                new DefaultHttp2HeadersFrame(request, true)
            ).addListener((ChannelFutureListener) written -> {
                if (!written.isSuccess()) {
                    stream.close();
                    reportWriteFailure(written.cause());
                }
            });
        });
    }

    // ClientStreamResponseHandler and report... methods
    // are application components, not built into Netty.
}
```

This is an **illustrative snippet**, not a complete standalone runnable client. The parent must already have negotiated h2 and installed the multiplexer. The client handler must receive response `:status`, accumulate DATA, END_STREAM/trailers; if the stream resets or times out, fail the promise and clean up state.

`open()` is asynchronous. Never call `sync()` or `Future.get()` inside the EventLoop to wait for a stream. If the server sent GOAWAY or max concurrent streams was reached, the operation may fail; the application must handle it rather than retrying infinitely in a tight loop.

### 12.3. POST with Body and Trailers

A bodyless GET can send a single HEADERS frame with `END_STREAM=true`. A POST with body typically sends HEADERS `END_STREAM=false`, DATA frames, then a final DATA frame with `END_STREAM=true` or trailing HEADERS ending the stream.

Do not send `END_STREAM=true` on the initial HEADERS if you still intend to send DATA. Do not use `Transfer-Encoding: chunked` like HTTP/1.1: HTTP/2 body boundaries are defined by frames and END_STREAM.

### 12.4. Correlation and Client Request Deadlines

In the stream-child model, Netty routes response frames back to the right stream Channel; the application must still maintain **a separate promise, deadline, and cancellation policy for each stream**. If using a parent-only frame handler, correlate by `Http2FrameStream`/stream ID.

Retrying a reset stream requires considering idempotency. A stream ID is only a connection-scoped routing identifier, not proof the backend did not execute side effects.

## 13. Converting Stream Frames to the HTTP Object Model When Needed

### 13.1. Adapter for the Child Stream Pipeline

Some applications want to reuse handlers expecting `HttpRequest`/`HttpContent`/`FullHttpRequest` as in HTTP/1.1. Netty provides `Http2StreamFrameToHttpObjectCodec` to convert between **stream frames** and HTTP objects when placed properly inside the child stream pipeline.

```java
// Inside Http2MultiplexHandler's ChannelInitializer:
streamChannel.pipeline()
    .addLast("h2-to-http-object",
        new Http2StreamFrameToHttpObjectCodec(true))
    .addLast("aggregator",
        new HttpObjectAggregator(64 * 1024))
    .addLast("business",
        new SmallFullRequestHandler());
```

`HttpObjectAggregator` works on `HttpObject` emitted by the adapter. Do **not** place the aggregator directly after `Http2FrameCodec` on the parent expecting it to accept `Http2DataFrame`.

### 13.2. Adapter Limitations

- `SmallFullRequestHandler` is an application class you must implement, not a Netty API.
- Mapping `:authority`, `:status`, trailers, and non-HTTP/1.1 headers may need custom validation.
- The aggregator buffers bodies in memory, so `maxContentLength` must be weighed against max concurrent streams and server-wide budgets.
- For large uploads, prefer processing individual DATA/HttpContent chunks with backpressure.
- Do not reintroduce HTTP/1.1 hop-by-hop headers or `Transfer-Encoding: chunked` onto the HTTP/2 wire just because the application uses HTTP object APIs.
- The codec adapter does not replace authentication, route validation, or `content-length` consistency checks.

### 13.3. When to Use the Frame API Directly?

The frame API is useful when you need control over streaming, trailers, stream resets/GOAWAY, flow-control behavior, and custom protocols; the adapter is convenient for migrating from HTTP/1.1 or small services. Choose based on correctness, memory budget, and testability, rather than assuming "every stream must aggregate."

## 14. Testing Frame Handlers with EmbeddedChannel

### 14.1. Distinguish Stream-Handler Tests from Wire-Codec Tests

At the stream handler level, you can use `EmbeddedChannel(new HealthStreamHandler())` and feed Java `Http2HeadersFrame`/`Http2DataFrame` directly. This kind of test verifies request routing, response END_STREAM, state, and ownership.

At the connection codec level, real inbound data is **binary HTTP/2 bytes**, preface/SETTINGS, and HPACK; you cannot prove the codec works by feeding a Java `Http2HeadersFrame` into the inbound side of `Http2FrameCodec` and treating it as a wire frame. That requires a codec-level harness or loopback integration.

### 14.2. JUnit 5: HEADERS → HEADERS + DATA

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.*;
import io.netty.util.ReferenceCountUtil;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class HealthStreamHandlerTest {
    private static Http2HeadersFrame request(String path) {
        return new DefaultHttp2HeadersFrame(
            new DefaultHttp2Headers()
                .method("GET")
                .scheme("https")
                .authority("api.example.test")
                .path(path),
            true);
    }

    @Test
    void healthRespondsWithHeadersAndFinalData() {
        EmbeddedChannel ch = new EmbeddedChannel(new HealthStreamHandler());
        try {
            ch.writeInbound(request("/health"));
            Http2HeadersFrame headers = ch.readOutbound();
            Http2DataFrame data = ch.readOutbound();
            assertNotNull(headers);
            assertNotNull(data);
            try {
                assertEquals("200", headers.headers().status().toString());
                assertFalse(headers.isEndStream());
                assertEquals("OK",
                    data.content().toString(StandardCharsets.UTF_8));
                assertTrue(data.isEndStream());
            } finally {
                ReferenceCountUtil.release(headers);
                ReferenceCountUtil.release(data);
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void unknownPathReturnsHeadersOnly404() {
        EmbeddedChannel ch = new EmbeddedChannel(new HealthStreamHandler());
        try {
            ch.writeInbound(request("/unknown"));
            Http2HeadersFrame headers = ch.readOutbound();
            assertNotNull(headers);
            try {
                assertEquals("404", headers.headers().status().toString());
                assertTrue(headers.isEndStream());
            } finally {
                ReferenceCountUtil.release(headers);
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void unsupportedRequestBodyResetsStream() {
        EmbeddedChannel ch = new EmbeddedChannel(new HealthStreamHandler());
        try {
            ch.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers()
                    .method("GET")
                    .scheme("https")
                    .authority("api.example.test")
                    .path("/health"),
                false));

            Http2ResetFrame reset = ch.readOutbound();
            assertNotNull(reset);
            try {
                assertEquals(Http2Error.PROTOCOL_ERROR.code(),
                    reset.errorCode());
            } finally {
                ReferenceCountUtil.release(reset);
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

In the test, one `EmbeddedChannel` represents the handler pipeline of **one stream**, not a TCP socket/HTTP2 connection with negotiated ALPN. Outbound frames pulled via `readOutbound` must be released if they are reference-counted.

### 14.3. JUnit 5: DATA Auto-Release When Consumed by Handler

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.*;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class Http2DataOwnershipTest {
    @Test
    void consumedDataFrameIsReleased() {
        EmbeddedChannel ch = new EmbeddedChannel(new HealthStreamHandler());
        Http2DataFrame inbound = new DefaultHttp2DataFrame(
            Unpooled.wrappedBuffer(new byte[] {1, 2, 3}), true);

        try {
            // DATA appears before request HEADERS: protocol error.
            ch.writeInbound(inbound);
            assertEquals(0, inbound.refCnt());

            Http2ResetFrame reset = ch.readOutbound();
            assertNotNull(reset);
            try {
                assertEquals(Http2Error.PROTOCOL_ERROR.code(),
                    reset.errorCode());
            } finally {
                ReferenceCountUtil.release(reset);
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

`SimpleChannelInboundHandler<Http2StreamFrame>` auto-releases accepted frames after the callback by default. If passing `data.content()` to an async worker, copy or retain before the callback finishes and release at the right time. A `DefaultHttp2DataFrame` pulled from the outbound queue also needs releasing after the test finishes using it.

### 14.4. State Isolation of Two Streams

```java
EmbeddedChannel a = new EmbeddedChannel(new HealthStreamHandler());
EmbeddedChannel b = new EmbeddedChannel(new HealthStreamHandler());
try {
    assertNotSame(
        a.pipeline().get(HealthStreamHandler.class),
        b.pipeline().get(HealthStreamHandler.class));
} finally {
    a.finishAndReleaseAll();
    b.finishAndReleaseAll();
}
```

This test proves separate handler instances, **not** that `Http2MultiplexHandler` actually routes by stream IDs. You need an integration test with real parent `Http2FrameCodec`/`Http2MultiplexHandler` to verify routing, preface, and connection-level control frames.

### 14.5. Integration Test Matrix

| Scenario | What must be proven |
| --- | --- |
| TLS ALPN `h2` | H2 decoder selected only when protocol matches. |
| HTTP/1.1 fallback | HTTP/1.1 bytes never fed into frame codec. |
| h2c prior knowledge | Verify preface/SETTINGS match cleartext model. |
| Two parallel streams | Interleaved DATA without mixing body/status. |
| Bodyless GET request | HEADERS END_STREAM, correct response. |
| Streaming upload/trailers | DATA chunks + trailers, cumulative byte cap. |
| RST_STREAM one stream | Does not lose another stream's response. |
| GOAWAY | Draining, no invalid new streams sent per policy. |
| Large headers | Header-list/HPACK limits and memory cap. |
| Max concurrent streams | Admission/rejection and no leaks. |
| Flow-control slow consumer | Does not emit unbounded DATA when peer/window is slow. |
| Disconnect mid-frame | Clean up timers, DATA buffers, and promises. |
| TLS handshake failure | No business requests run before readiness. |
## 15. Diagnosing Errors by Connection, Frame, and Stream

### 15.1. Common Symptoms

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| Server closes immediately on first bytes | Wrong ALPN, h2/h2c mismatch, preface/SETTINGS error. | Check TLS negotiated protocol and H2 codec mode. |
| HTTP/1.1 request enters frame codec | Missing protocol branching. | Explicit HTTPS ALPN or h2c upgrade/prior-knowledge. |
| `FullHttpRequest` never received | `Http2FrameCodec` emits frame objects, not HTTP objects. | Use child adapter or stream handler. |
| Response A goes to stream B | Shared mutable state or wrong stream assigned on parent. | Check child handler instances and `frame.stream()`. |
| HEADERS seen, body missing | Not handling DATA, END_STREAM/trailers. | Test stream state machine. |
| Client END_STREAM stops server from responding | Confusing remote half-close with full-close. | Track bidirectional lifecycle. |
| One stream error kills all requests | Closing parent TCP instead of resetting stream. | Use stream-local error policy when possible. |
| DATA write waits very long | Exhausted stream or connection flow-control window. | Measure WINDOW_UPDATE, data consumption, writability. |
| Memory grows with stream count | Unbounded DATA retention, headers, pending tasks. | Body limits + stream/global quotas + reference counting. |
| Short wire headers decode huge | HPACK/header-list expansion. | Cap decoded headers and HPACK resources. |
| `IllegalReferenceCountException` | Handler holds DATA ByteBuf after auto-release. | Copy/retain, release on right lifecycle path. |
| HTTP/2 header violation | Invalid pseudo-header or HTTP/1.1 hop-by-hop header. | Validate protocol metadata, update library. |
| Cannot open new stream | GOAWAY, max concurrent streams, or connection closed. | Check settings and close reason. |
| EventLoop lag | Blocking business work inside stream handler. | Bounded async offload, EventLoop latency. |
| Unit tests pass but real client fails | Wire-level preface/SETTINGS/TLS/codec untested. | Loopback HTTP/2 integration. |

### 15.2. Debug at the Right Layer

1. **TCP/TLS:** connected, handshake, and ALPN `h2` succeeded?
2. **HTTP/2 connection:** preface/SETTINGS valid; server/client codec mode accurate?
3. **Frame:** HEADERS/DATA/CONTINUATION, flags, stream ID valid?
4. **Stream lifecycle:** request END_STREAM, response END_STREAM, reset/GOAWAY?
5. **Flow control:** connection window, stream window, outbound queue, peer consumption?
6. **Application:** authentication, route, body cap, deadline, response completion?
7. **Resources:** HPACK/header decode CPU, retained ByteBuf, worker queue, EventLoop lag?

Do not call every stream timeout a network error: missing END_STREAM handling, exhausted flow control, or a blocked EventLoop can all stall a stream while TCP remains open.

## 16. Security, Resource Limits, and Shutdown

### 16.1. Multi-Layered Limits

An HTTP/2 connection can be abused via rapid stream creations/resets, HEADERS, HPACK expansion, CONTINUATION sequences, SETTINGS/PING floods, huge body payloads, or slow streams. Every limit has its own scope:

| Layer | Example limit | What not to confuse it with |
| --- | --- | --- |
| TCP/TLS | Max connections/handshake deadline | Does not limit open stream count. |
| Framing | Max frame size/protocol validation | Max frame is not max body. |
| Headers | Header-list and HPACK dynamic table bounds | Compressed bytes are not decoded bytes. |
| Streams | Concurrent stream cap/admission | SETTINGS alone does not protect total heap. |
| Flow control | Stream/connection windows | Does not replace queue/memory quotas. |
| Payload | Per-stream cumulative bytes + schema | A small DATA frame can still belong to a massive body. |
| Time | Header/body/stream deadlines | Read idle timeout differs from overall deadline. |
| Executor | Bounded tasks and cancellation | Do not block the EventLoop. |
| Outbound | Write watermarks, queue budget | Do not write infinitely when peer is slow. |
| Global | User/tenant/IP quotas, circuit breakers | One connection can carry many operations. |

`SETTINGS_MAX_CONCURRENT_STREAMS` and `maxHeaderListSize` are protocol settings/limits whose semantics depend on direction and version; verify that the decoder enforces hard caps and application quotas. If the server already holds body buffers for hundreds of streams, lowering SETTINGS does not automatically free that memory.

### 16.2. HPACK Does Not Provide Security

HPACK compresses headers; **it does not encrypt them**. When transport confidentiality is required, use TLS with proper certificate validation/trust policy. Redact `authorization`, `cookie`, `set-cookie`, and headers containing secrets in logs. The `:authority` pseudo-header does not prove user/tenant identity.

### 16.3. Stream Reset Floods and CPU Amplification

A client can open and reset streams repeatedly; active stream count stays low while the server still spends work decoding headers, creating child handlers, scheduling tasks, and cleaning up. Hence you must measure **stream creation/reset rate** in addition to concurrent streams, and apply appropriate per-connection/per-origin rate controls.

Keep Netty/gateways on security-patched versions; never replace the HTTP/2 parser with ad-hoc raw ByteBuf slicing lacking frame validation.

### 16.4. Retries Must Follow Business Semantics

An `RST_STREAM`/`GOAWAY` or TCP close **does not prove** the server has not executed a side-effecting request. For writes/transactions, use idempotency keys, conditional updates, or result lookups. For idempotent reads, retries must still obey an overall deadline, jittered backoff, and rate budgets.

### 16.5. Graceful Shutdown

An HTTP/2 service can:

1. Stop accepting new logical operations or enter draining mode.
2. Emit GOAWAY using the HTTP/2/Netty mechanism appropriate to connection state.
3. Let already-accepted streams complete within a bounded grace period.
4. Fail/cancel operations past the deadline; release buffers, promises, and timers.
5. Close parent TCP connections and shut down EventLoopGroups after cleanup.

GOAWAY is a protocol signal; **it does not automatically drain business worker queues**. Do not supply a hardcoded `last-stream-ID` that fails to reflect stream state. Closing a child stream differs from closing a parent TCP Channel carrying many streams.

### 16.6. Essential Metrics

- HTTP/2 TCP connections, ALPN negotiation failures, connection close reasons.
- Active/new/completed streams and stream creations/resets per second.
- Request latency p50/p95/p99; resets by error code; GOAWAY reasons.
- DATA bytes/body size per stream; decoded header list sizes and HPACK failures.
- Flow-control stalls, WINDOW_UPDATE behavior, writable transitions.
- Queued outbound bytes, allocator heap/direct usage, RSS, and cgroup memory.
- Bounded worker queue depth, cancellation/deadline counts, EventLoop lag.

Avoid metric labels with raw user-controlled `:path`, stream IDs, or Authorization headers, as cardinality will explode uncontrollably.

## 17. Lab Exercises

### 17.1. Lab A — HEADERS, DATA, and END_STREAM

Send a bodyless GET (HEADERS END_STREAM=true), a POST with HEADERS + multiple DATA frames, and a request ending with trailer HEADERS END_STREAM=true. Write a state machine that completes the operation only on the proper end marker, never on initial HEADERS.

### 17.2. Lab B — Two Concurrent Streams

Use an h2-capable client to send two requests on the same TCP connection. Have the server interleave response frames; verify bodies, statuses, and pending futures do not mix. Try a parent-frame handler using a per-stream map, then compare with child stream handlers via the multiplexer.

### 17.3. Lab C — Body Cap and Flow Control

Set a 1 MiB per-stream limit with multiple 16 KiB DATA frames. Have one stream exceed the cap and get reset or receive an HTTP error per policy; the remaining stream keeps working. Measure connection-wide resource quotas and EventLoop latency with a slow-reading peer.

### 17.4. Lab D — TLS ALPN and h2c

Stand up a TLS/ALPN h2 listener, verifying the codec is installed only when h2 is selected. Separate an h2c prior-knowledge listener to observe how its preface differs from HTTP/1.1 upgrade. Never feed raw HTTP/1.1 bytes into the H2 decoder.

### 17.5. Lab E — Reset/GOAWAY/Retry

Simulate RST_STREAM and GOAWAY while requests are in flight. For read-only requests, test bounded retries; for side-effecting writes, require idempotency keys or result verification before retrying.

### 17.6. Lab F — Adapter to HTTP Objects

Try `Http2StreamFrameToHttpObjectCodec` and `HttpObjectAggregator` inside the child stream pipeline, then compare against an `Http2StreamFrame` handler: body retention, trailers, status mapping, code complexity, and time-to-first-byte.

## 18. Self-Check Questions

1. How does an HTTP/2 frame differ from an HTTP request/response?
2. How many streams does one HTTP/2 TCP connection carry, and what limits apply?
3. How many bytes long is an HTTP/2 frame header on the wire?
4. Why does a single TCP read not equal one complete frame?
5. What uniqueness scope does a stream ID have? Do client-initiated streams normally carry odd or even IDs?
6. How do `Http2FrameCodecBuilder.forServer()` and `forClient()` differ?
7. How does `Http2FrameCodec` process inbound/outbound bytes and frames?
8. Why does `Http2FrameCodec` not automatically produce `FullHttpRequest`?
9. How does `Http2MultiplexHandler` help isolate business handlers?
10. Is a child stream Channel a separate TCP socket?
11. Without the multiplexer, what object must you map state by?
12. How do HEADERS/DATA and SETTINGS/GOAWAY differ in scope?
13. Does `END_STREAM` mean the same thing as `END_HEADERS`?
14. Which request can HEADERS with `END_STREAM=true` represent?
15. Why can a server still send a response after client END_STREAM?
16. Can trailers end a stream?
17. Does RST_STREAM necessarily close the entire connection?
18. How does GOAWAY change the policy for opening new streams?
19. Which pseudo-headers replace the HTTP/1.1 request-line?
20. Can HPACK increase CPU/memory cost even when wire bytes are small?
21. Does `:authority` by itself guarantee authorization/tenant isolation?
22. Is max frame size a body size cap?
23. If `content-length` is present in HTTP/2, what must be checked?
24. How do flow-control stream window and connection window differ?
25. Why should you not blindly emit infinite WINDOW_UPDATEs?
26. Where do `SslHandler` and ALPN sit relative to the frame codec?
27. How do HTTP/2 over TLS, h2c prior knowledge, and HTTP/1.1 Upgrade differ?
28. When should `Http2StreamFrameToHttpObjectCodec` be used?
29. Under what condition is `Http2DataFrame` auto-released?
30. How must you copy/retain/release DATA when processing asynchronously?
31. Why must you not wait on `Future.sync()` inside the EventLoop?
32. Is a request timeout always a TCP error?
33. Is retrying after GOAWAY automatically safe for payments/transactions?
34. Does an EmbeddedChannel stream handler test verify preface/SETTINGS?
35. Why is limiting concurrent streams insufficient to stop a rapid-reset flood?
36. Which metrics should be watched when HTTP/2 slows down under heavy load?

**Conclusion:** `Http2FrameCodec` manages binary HTTP/2 frames at **the connection level**, translating bytes into `Http2Frame` and back. `Http2MultiplexHandler` separates stream-specific frames into individual `Http2StreamChannel`s for per-stream state/cleanup; all still share TCP/TLS, connection SETTINGS, and flow control. Sound design requires understanding HEADERS, DATA, END_STREAM, RST_STREAM, GOAWAY, pseudo-headers/HPACK, ALPN, body limits, `ByteBuf` ownership, and bounded async work; verify with both `EmbeddedChannel` and real HTTP/2 integration tests.
