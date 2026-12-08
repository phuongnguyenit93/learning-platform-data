# Converting HTTP Objects with the Right Codec Components

## 1. The Problem: Business Handler Understands HTTP Objects, While Transport Is HTTP/2

A Netty application already has a handler processing `FullHttpRequest` and producing `FullHttpResponse`. When adding HTTP/2, developers easily assume they can swap `HttpServerCodec` for an HTTP/2 codec and keep everything else intact. However, in HTTP/2, data on the connection travels as **frames with stream IDs**, whereas `HttpObject` is the message model familiar from Netty HTTP/1.x.

Simple business logic example:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx,
        FullHttpRequest request) {
    String path = request.uri();
    // Validate, process, and create FullHttpResponse.
}
```

This handler **does not directly understand** `Http2HeadersFrame`, `Http2DataFrame`, or HTTP/2 flow control. To reuse it, you need an appropriate conversion layer placed **at the right spot in each stream's pipeline**.

The lesson **"Converting HTTP Objects with the Right Codec Components"** belongs to the **HTTP/2 and Extensions** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. The module covers building asynchronous network clients/servers with Netty, EventLoop, Channel, pipeline handlers and codecs, and TCP/UDP transports, while managing ByteBuf, reference counting, backpressure, TLS, and testing with EmbeddedChannel without blocking the EventLoop.

**Objective:** distinguish wire frames from HTTP objects, pick the right codec/adapter for HTTP/2, configure multiplexed stream Channels, understand header/body/trailer conversion, manage ownership/flow control, handle per-stream errors, and test the pipeline.

## 2. Two Representation Layers: HTTP/2 Frames and Netty HttpObject

HTTP/2 encodes multiple requests/responses onto one connection via **independent streams**. Frames like HEADERS and DATA belong to a stream; SETTINGS, PING, and GOAWAY have connection-level meaning.

Netty offers two perspectives:

| Level | Example API | Purpose |
| --- | --- | --- |
| HTTP/2 connection/frame model | `Http2FrameCodec`, `Http2HeadersFrame`, `Http2DataFrame` | Work close to frames, stream lifecycle, and HTTP/2 semantics |
| HTTP/2 stream channel | `Http2MultiplexHandler`, `Http2StreamChannel` | Split streams into child Channels with separate pipelines |
| HTTP object model | `HttpRequest`, `HttpResponse`, `HttpContent`, `LastHttpContent` | Keep familiar HTTP message-style handlers |
| HTTP object full message | `FullHttpRequest`, `FullHttpResponse` | Combine headers + body of a small message |
| Stream frame ↔ object bridge | `Http2StreamFrameToHttpObjectCodec` | Convert HEADERS/DATA into HttpObjects and vice versa |
| Message aggregator | `HttpObjectAggregator` | Produce FullHttpRequest/FullHttpResponse with a memory limit |

The `Http2StreamFrameToHttpObjectCodec` bridge determines whether the HTTP object handler receives the right message types. `Http2FrameCodec` and `Http2MultiplexHandler` do not automatically turn `Http2HeadersFrame` into `FullHttpRequest`.

### 2.1. Same HTTP Operation, Two Different Representations

Example of a bodyless GET request over HTTP/2:

```text
HTTP/2 stream #3
HEADERS:
  :method = GET
  :scheme = https
  :authority = api.example.test
  :path = /status
  END_STREAM = true
```

The bridge can translate this into a corresponding `FullHttpRequest` for the business handler to see:

```text
FullHttpRequest
  method() = GET
  uri() = /status
  protocolVersion() = HTTP/1.1  // API object representation, NOT wire protocol
  content().readableBytes() = 0
```

The `HTTP/1.1` value in the compatibility-layer object **does not mean the TCP connection switched its protocol to HTTP/1.1**. The transport still sends HTTP/2 frames.

### 2.2. Do Not Confuse a "Byte Decoder" with a "Message Adapter"

- The HTTP/2 frame codec decodes bytes and manages HTTP/2 connection state.
- The multiplexer routes stream frames into the right child Channel.
- The stream-to-object bridge converts frames into HttpObjects.
- The aggregator (if present) combines them into a FullHttpRequest.
- The business handler processes the resulting object.

Changing order or omitting a link can result in handlers never receiving messages, decoder mismatches, memory leaks, or writing the wrong object type into a child Channel.

## 3. Architecture of Parent Channel and Child Stream Channels

One HTTP/2 TCP/TLS connection carries many streams. With Netty multiplexing, the connection layer lives on the **parent Channel**, while request/response processing can live on **child Channels** per stream.

```mermaid
flowchart TB
    T["TCP Channel / TLS + ALPN<br/>HTTP/2 connection"]
    F["Http2FrameCodec<br/>connection frames"]
    M["Http2MultiplexHandler<br/>route stream frames"]
    S1["Child stream Channel #1"]
    S2["Child stream Channel #3"]
    S3["Child stream Channel #5"]
    C1["Http2StreamFrameToHttpObjectCodec"]
    C2["Http2StreamFrameToHttpObjectCodec"]
    C3["Http2StreamFrameToHttpObjectCodec"]
    A1["HttpObjectAggregator + handler A"]
    A2["HttpObjectAggregator + handler B"]
    A3["HttpObjectAggregator + handler C"]
    T --> F --> M
    M --> S1 --> C1 --> A1
    M --> S2 --> C2 --> A2
    M --> S3 --> C3 --> A3
```

**Inbound:**

1. Parent transport receives TLS plaintext bytes after `SslHandler`.
2. `Http2FrameCodec` decodes HTTP/2 connection framing.
3. `Http2MultiplexHandler` feeds stream-specific HEADERS/DATA into the child channel.
4. `Http2StreamFrameToHttpObjectCodec` converts them into request/response objects.
5. `HttpObjectAggregator` (optional) builds the full message.
6. Business handler processes the object.

**Outbound** flows backward from the business handler:

1. `FullHttpResponse`/`HttpResponse`/`HttpContent`.
2. Bridge encodes into HEADERS/DATA frames.
3. Child channel passes frames through the multiplexer.
4. Parent frame codec encodes HTTP/2 wire format.
5. TLS encrypts and socket transmits bytes.

A child channel is not a new TCP socket: multiple child streams share **one** underlying connection, congestion state, and connection-level flow control.

## 4. Choosing Codecs Using a Use-Case Matrix

| Case | Suitable components | What not to do |
| --- | --- | --- |
| Plain HTTP/1.1 | `HttpServerCodec` or `HttpClientCodec`, aggregator if needed | Attach HTTP/2 frame codec to HTTP/1.1 bytes |
| HTTP/2, direct frame handling | `Http2FrameCodecBuilder` + `Http2MultiplexHandler`; handler works with `Http2StreamFrame` | Expect `FullHttpRequest` to appear automatically |
| HTTP/2, reusing HTTP object handlers | Parent frame codec + multiplex; child `Http2StreamFrameToHttpObjectCodec`; optional aggregator | Place bridge arbitrarily on parent merging all streams |
| HTTP/2 client opening new stream | `Http2StreamChannelBootstrap`, child pipeline with codec and response handler | Write `FullHttpRequest` to parent without an appropriate bridge |
| Manual header conversion at a small spot | `HttpConversionUtil` | Treat the utility as a transport/stream lifecycle codec |
| Legacy connection-level adapters | `InboundHttp2ToHttpAdapter`, `HttpToHttp2ConnectionHandler` in specific architectures | Mix blindly with stream multiplexing without understanding state |
| HTTP/2 with large/streaming bodies | Bridge + `HttpContent` or direct HEADERS/DATA frames | Aggregate everything into an unbounded aggregator |
| gRPC / extended CONNECT / custom frames | Specialized protocol handlers or frame-native | Treat every HTTP/2 stream as a REST `FullHttpRequest` |

`Http2MultiplexCodec`/`Http2MultiplexCodecBuilder` are legacy APIs marked deprecated in current Netty 4.1 releases; the replacement is `Http2FrameCodecBuilder` paired with `Http2MultiplexHandler`. Verify your actual dependency version before choosing imports. Examples in this lesson use current Netty 4.1 APIs.

## 5. Exact Responsibilities of Each Handler

### 5.1. Http2FrameCodecBuilder / Http2FrameCodec

`Http2FrameCodecBuilder.forServer().build()` or `forClient().build()` creates the handler managing HTTP/2 frame encoding/decoding, SETTINGS, stream IDs, flow-control state, and connection-level protocol rules.

It does **not** convert `Http2HeadersFrame` into `HttpRequest`; the business layer sees the frame model unless an adapter is installed.

### 5.2. Http2MultiplexHandler

Creates and manages `Http2StreamChannel`s for streams. It must be used alongside `Http2FrameCodec` in the right order on the parent pipeline. Each child channel receives stream-specific frames; servers receive inbound child streams, while clients open outbound streams via `Http2StreamChannelBootstrap`.

A child channel becoming active upon EventLoop registration **does not mean** the HTTP/2 stream is active on the wire; the stream is initiated when appropriate HEADERS are sent/received. `SETTINGS_MAX_CONCURRENT_STREAMS` may cause opening/sending a stream to be rejected or queued depending on configuration.

### 5.3. Http2StreamFrameToHttpObjectCodec

A bidirectional bridge:

```text
INBOUND:
  Http2HeadersFrame → HttpRequest / HttpResponse / FullHttpMessage
  Http2DataFrame    → HttpContent / LastHttpContent

OUTBOUND:
  HttpRequest / HttpResponse → Http2HeadersFrame
  HttpContent              → Http2DataFrame
  LastHttpContent          → END_STREAM or trailers HEADERS
  FullHttpMessage          → HEADERS + DATA/END_STREAM depending on content/trailers
```

Constructors:

```java
new Http2StreamFrameToHttpObjectCodec(true);   // server side
new Http2StreamFrameToHttpObjectCodec(false);  // client side
new Http2StreamFrameToHttpObjectCodec(true, true);
```

The `isServer` parameter specifies server/client side to decide request vs response; `validateHeaders` validates HTTP object headers per configuration. Do not set it to false just to accept malformed input from untrusted peers.

### 5.4. HttpObjectAggregator

The aggregator gathers an `HttpMessage + HttpContent + LastHttpContent` sequence into a `FullHttpMessage`, buffering the body in memory until complete. Normally place it only on the **child stream pipeline** after the bridge if business logic requires `FullHttpRequest`.

```java
new HttpObjectAggregator(64 * 1024);
```

This limit is a **maxContentLength** for the message content accepted by the aggregator, not a limit on total streams, connections, response buffers, or HTTP/2 flow-control windows.

## 6. Never Put an HTTP/1.1 Wire Codec on an HTTP/2 Child Stream

An incorrect setup:

```java
// WRONG: child channel receives Http2StreamFrame, not raw HTTP/1.1 bytes.
stream.pipeline().addLast(
    new HttpServerCodec(),
    new HttpObjectAggregator(64 * 1024),
    businessHandler
);
```

`HttpServerCodec` is a codec for an **HTTP/1.x byte stream**, not `Http2StreamFrame`. Child stream channels from `Http2MultiplexHandler` do not accept arbitrary raw `ByteBuf` written straight to the pipeline head; outbound writes reaching the head must be `Http2StreamFrame`.

The correct pipeline has a **bridge** converting `HttpObject` ↔ `Http2StreamFrame` before frames reach the head.

### 6.1. Putting the Codec on the Parent Is Also Wrong

If you put `Http2StreamFrameToHttpObjectCodec` on the parent and share a single `HttpObjectAggregator` to assemble data from all streams, you risk breaking per-stream isolation. In the recommended multiplex architecture, each child stream keeps its own decoder/aggregator state.

### 6.2. Do Not "Convert HTTP/2 to HTTP/1.1" at the Socket Layer

The conversion in this lesson is **an in-JVM object model conversion**, not a proxy rewriting HTTP/2 into HTTP/1.1 wire format. On the wire, traffic remains HTTP/2 once ALPN/h2c has selected HTTP/2.

## 7. HTTP/2 Headers and HTTP Object Headers

HTTP/2 defines pseudo-headers prefixed with a colon:

| HTTP/2 header | Meaning | Object representation |
| --- | --- | --- |
| `:method` | Request method | `HttpRequest.method()` |
| `:scheme` | URI scheme | Mapping/metadata used during conversion |
| `:authority` | Authority/host and optional port | Equivalent authority info; mapped by bridge |
| `:path` | Path/query (per request semantics) | `HttpRequest.uri()` |
| `:status` | Response status | `HttpResponse.status()` |

Example frame:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /products?page=2
accept: application/json
```

An HttpObject-based business handler can continue reading `request.method()`, `request.uri()`, and `request.headers()`. However, do not assume every pseudo-header maps verbatim into an ordinary HTTP/1.1 header.

### 7.1. What Must Not Be Placed Verbatim on the HTTP/2 Wire

HTTP/1.x hop-by-hop/connection-specific headers such as `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, and `Upgrade` must not be sent HTTP/1.1-style over HTTP/2. HTTP/2 uses END_STREAM, DATA, and flow control instead of chunked transfer coding on the wire.

`TE` in HTTP/2 has very strict rules, notably allowing only `trailers` per the spec. Do not blindly copy arbitrary HTTP/1.1 headers onto HTTP/2 frames while skipping validation.

### 7.2. Header Names, Authority, and Cookies

HTTP/2 requires wire field names to be lowercase per the specification. Mapping `Host`/`:authority` must preserve request and reverse-proxy semantics; do not mix client-supplied authority with trusted routing/tenants without validation.

Cookies, repeated headers, and pseudo-header ordering also have dedicated HTTP/2 rules. Use official codecs/utilities instead of concatenating strings manually.

### 7.3. HttpConversionUtil

`HttpConversionUtil` provides functions such as:

```java
Http2Headers h2 = HttpConversionUtil.toHttp2Headers(
    httpRequest, true);

HttpRequest h1Like = HttpConversionUtil.toHttpRequest(
    streamId, h2Headers, true);

HttpResponse h1LikeResponse = HttpConversionUtil.toHttpResponse(
    streamId, responseHeaders, true);
```

These APIs convert **header/message models**; they do not open connections, multiplex streams, or generate automatic flow-control updates. Use the utility when manual mapping is needed, not as a substitute for the stream codec.

## 8. How Are END_STREAM, Bodies, and Trailers Converted?

An HTTP/2 stream does not always contain a DATA frame. The `END_STREAM` flag indicates the sending half of the stream is complete.

### 8.1. Header-Only Request

```text
Http2HeadersFrame(END_STREAM=true)
    → FullHttpRequest, empty body
```

On the client side, an analogous header-only response can become a `FullHttpResponse`.

### 8.2. Request with Body

```text
Http2HeadersFrame(END_STREAM=false)
    → HttpRequest

Http2DataFrame(bytes="hello", END_STREAM=false)
    → HttpContent

Http2DataFrame(bytes="world", END_STREAM=true)
    → LastHttpContent

HttpObjectAggregator
    → FullHttpRequest(content="helloworld")
```

For large data streams, omitting the aggregator and processing `HttpContent` chunks incrementally saves memory.

### 8.3. Trailing Headers

HTTP/2 can send trailing HEADERS after DATA. The bridge converts them into `LastHttpContent.trailingHeaders()`, depending on direction/message type. Trailers are metadata concluding a message, not a new HTTP request.

```text
Initial HEADERS (END_STREAM=false)
DATA    ...     (END_STREAM=false)
Trailers HEADERS (END_STREAM=true)
    → HttpRequest + HttpContent + LastHttpContent(trailingHeaders)
```

### 8.4. Informational Responses

`100 Continue` or valid 1xx responses have special semantics: an informational response must not be treated as a final response ending the request. The bridge in current Netty 4.1 versions includes special handling for informational HEADERS. Client handlers must still distinguish informational from final responses.

HTTP/1.1's `101 Switching Protocols` is not how WebSockets open over HTTP/2; extended CONNECT uses distinct semantics and must be supported per protocol/implementation.

## 9. Why Might Converted Objects Contain Transfer-Encoding: chunked?

An easily misunderstood detail: `Http2StreamFrameToHttpObjectCodec` documentation notes that converting into an HTTP object may add a `Transfer-Encoding: chunked` header to fit the HTTP/1.x model when content spans multiple frames without a Content-Length.

**This header exists only in the internal compatibility object model**, not because HTTP/2 actually uses HTTP/1.1 chunked transfer encoding on the wire.

```text
HTTP/2 wire: HEADERS + DATA + END_STREAM
     ↓ adapter
Netty HttpMessage (may carry chunked marker in object model)
     ↓ app handler
Netty HttpContent / LastHttpContent
```

When converting back to HTTP/2 HEADERS, the codec enforces HTTP/2 header rules rather than emitting arbitrary hop-by-hop headers on the wire. If you construct HTTP objects manually for writing, still avoid placing disallowed headers in them.

## 10. Is FullHttpRequest/FullHttpResponse Suitable for Every Stream?

No. Aggregation is helpful for small JSON bodies, responses parsed as one unit, or reusing legacy handlers. However, HTTP/2 can serve many concurrent streams over one connection, so memory pressure scales with total active streams.

Example:

```text
100 concurrent streams
× 2 MiB aggregate buffer/stream
= ~200 MiB body buffering
(excluding ByteBuf capacity, headers, queues, allocators)
```

Therefore:

- Configure `HttpObjectAggregator(maxContentLength)` with realistic bounds.
- Limit concurrent active streams and total in-flight bytes.
- For large uploads/downloads, use streaming `HttpContent` or frame-native `Http2DataFrame`.
- Use bounded executors and never block the EventLoop on blocking JSON parsing, databases, or disk I/O.
- When offloading bodies from an auto-releasing handler, copy/retain and release properly.
- Do not confuse HTTP/2 stream count with TCP connection count.

### 10.1. Choosing Frame-Native When Deep Control Is Required

If a system must react to window updates, handle RST_STREAM/GOAWAY, custom HTTP/2 extensions, PRIORITY/PING/SETTINGS, or specific zero-copy optimizations, a frame-native handler may fit better than the HttpObject bridge.

### 10.2. Object Conversion Does Not Turn HTTP/2 Back into HTTP/1.1

Even when the business handler receives `FullHttpRequest`, responses across different streams can still interleave on the same HTTP/2 TCP connection. Never impose HTTP/1.1 global request–response FIFO onto HTTP/2 multiplexing.

## 11. Reference Counting When Converting from Http2DataFrame to HttpContent

Some HTTP/2 stream frames, notably `Http2DataFrame`, hold a `ByteBuf` and participate in reference counting. The stream codec may `retain()` content when creating `HttpContent`; adapters/frameworks follow pipeline rules for releasing inputs.

Safety rules for handlers:

1. With `SimpleChannelInboundHandler<FullHttpRequest>` or `<HttpContent>` using default autoRelease, **do not release again** after the callback.
2. If business logic needs data past the callback, copy bytes into a separate object or retain properly before handing off to a worker.
3. Workers receiving ownership must release in `finally`, including on exceptions/cancellation.
4. Never store long-lived references to `Http2DataFrame.content()` or `FullHttpRequest.content()` without retain/copy.
5. When creating a new outbound `FullHttpResponse` and the write is accepted, the Netty outbound pipeline owns the message; do not release it a second time when the future fails.
6. Use `ResourceLeakDetector` during tests/debugging to catch leaks; never rely on GC to reclaim pooled direct memory.

```java
// Wrong: async task accesses request.content() after callback auto-release.
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, FullHttpRequest request) {
    executor.execute(() -> parse(request.content()));
}

// Right ownership: copy the needed bytes before offloading.
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, FullHttpRequest request) {
    byte[] copy = new byte[request.content().readableBytes()];
    request.content().getBytes(request.content().readerIndex(), copy);
    executor.execute(() -> parse(copy));
}
```

The code assumes a bounded executor and application logic `parse(byte[])`. Production must bound bytes copied/queued so reference-counting bugs are not traded for heap exhaustion.

## 12. Setting Server vs Client via isServer

The constructor `Http2StreamFrameToHttpObjectCodec(boolean isServer)` must be configured accurately for the child stream:

| Side | Value | Expected inbound | Typical outbound |
| --- | --- | --- | --- |
| HTTP/2 server stream | `true` | `HttpRequest`/`FullHttpRequest` | `HttpResponse`/`FullHttpResponse` |
| HTTP/2 client stream | `false` | `HttpResponse`/`FullHttpResponse` | `HttpRequest`/`FullHttpRequest` |

If misconfigured, the decoder can misinterpret pseudo-headers, emit the wrong object type, or fail validation.

Never share one **stateful business** handler instance across multiple child streams without explicit `@Sharable`/thread-safety design. `Http2StreamFrameToHttpObjectCodec` in Netty 4.1 is documented as sharable, yet a sharable bridge does not make `HttpObjectAggregator` or stateful application handlers automatically sharable.

## 13. Production Design Diagram: Compatibility at the Stream Boundary

```mermaid
flowchart TB
    P["Parent Channel"]
    A["SslHandler / ALPN if HTTPS"]
    B["Http2FrameCodec"]
    C["Http2MultiplexHandler"]
    D["Child Channel / stream n"]
    E["Http2StreamFrameToHttpObjectCodec(isServer)"]
    F["HttpObjectAggregator(maxBytes), optional"]
    G["Authorization + size validation"]
    H["Business handler (HttpObject)"]
    I["Async bounded executor"]
    P --> A --> B --> C --> D --> E --> F --> G --> H
    H --> I --> H
```

The parent holds HTTP/2 connection-level logic; the child holds request-specific state. Do not share one aggregator across all streams. If your business handlers natively handle `Http2HeadersFrame` and `Http2DataFrame`, omit the bridge/aggregator and handle stream frames directly.

**Codec selection rule:** perform object conversion at the *per-stream* boundary; do not confuse it with TLS decoding, HTTP/2 connection frame codecs, or HTTP/1.1 byte codecs.

## 14. Configuring Parent HTTP/2 Server and Child Stream Codecs

This sample setup assumes **HTTP/2 has already been selected** after ALPN (HTTPS) or an h2c mechanism handled properly at bootstrap. The code installs only the HTTP/2 pipeline; it does not perform TLS negotiation itself.

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;

public final class Http2ObjectServerInitializer
        extends ChannelInitializer<SocketChannel> {

    private static final int MAX_REQUEST_BYTES = 64 * 1024;

    @Override
    protected void initChannel(SocketChannel connection) {
        connection.pipeline().addLast(
            // Parent: HTTP/2 connection-level codec.
            Http2FrameCodecBuilder.forServer().build(),

            // Parent: each inbound HTTP/2 stream is a child Channel.
            new Http2MultiplexHandler(
                new ChannelInitializer<Channel>() {
                    @Override
                    protected void initChannel(Channel stream) {
                        stream.pipeline().addLast(
                            // Child: HTTP/2 stream frames -> HTTP objects.
                            new Http2StreamFrameToHttpObjectCodec(true),
                            new HttpObjectAggregator(MAX_REQUEST_BYTES),
                            new SmallHttp2GetHandler()
                        );
                    }
                }
            )
        );
    }
}
```

Pipeline diagram:

```text
Parent TCP Channel
  [TLS/ALPN if HTTPS]
  [Http2FrameCodec]
  [Http2MultiplexHandler]
          |
          +-- child stream #1:
          |     [Http2StreamFrameToHttpObjectCodec(true)]
          |     [HttpObjectAggregator(65536)]
          |     [SmallHttp2GetHandler]
          |
          +-- child stream #3:
          |     [codec(true)] -> [aggregator] -> [handler]
          |
          +-- child stream #5:
                [codec(true)] -> [aggregator] -> [handler]
```

**Note:** do not add `HttpServerCodec` to a parent speaking HTTP/2, and do not add `HttpServerCodec` to a child stream. It belongs to HTTP/1.x byte-framing pipelines.

### 14.1. Why Separate Child Channels?

HTTP/2 allows stream #1 to be uploading DATA, stream #3 to be returning a response, and stream #5 to be receiving HEADERS over the same TCP connection. If one `HttpObjectAggregator` received all stream frames without distinguishing streams, request bodies would get mixed.

Per-stream child pipelines establish isolated state regions: each aggregator buffers only its own stream's message. Still, a child Channel has **no** independent TCP congestion control, socket, or network path.

### 14.2. When No Aggregator Is Needed

If a handler wants streaming, replace with:

```java
stream.pipeline().addLast(
    new Http2StreamFrameToHttpObjectCodec(true),
    new StreamingHttpObjectHandler()
);
```

The streaming handler receives `HttpRequest` followed by `HttpContent`s and `LastHttpContent`. It must manage request state and payload lifetime inside **that stream Channel**, never assuming each callback holds the full body.

## 15. Business Handler Using FullHttpRequest on HTTP/2

The goal of the bridge is keeping the business handler close to HTTP/1.x object handling. The example below supports bodyless GET:

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;

import java.nio.charset.StandardCharsets;

public final class SmallHttp2GetHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            FullHttpRequest request) {

        final HttpResponseStatus status;
        final String text;

        if (!request.decoderResult().isSuccess()) {
            status = HttpResponseStatus.BAD_REQUEST;
            text = "Malformed request";
        } else if (!request.method().equals(HttpMethod.GET)
                || request.content().isReadable()) {
            status = HttpResponseStatus.METHOD_NOT_ALLOWED;
            text = "Demo supports GET without body";
        } else if ("/health".equals(request.uri())) {
            status = HttpResponseStatus.OK;
            text = "healthy";
        } else {
            status = HttpResponseStatus.NOT_FOUND;
            text = "Not found";
        }

        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

        // HTTP/1.1 here is the HttpObject version, not the wire protocol.
        FullHttpResponse response = new DefaultFullHttpResponse(
            HttpVersion.HTTP_1_1,
            status,
            Unpooled.wrappedBuffer(bytes));

        response.headers().set(
            HttpHeaderNames.CONTENT_TYPE,
            "text/plain; charset=utf-8");
        HttpUtil.setContentLength(response, bytes.length);

        ctx.writeAndFlush(response)
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // Do not close parent Channel. Bridge encodes HTTP/2 response.
    }
}
```

**Key points to understand:**

- `request.uri()` and `request.method()` come from converting HTTP/2 pseudo-headers.
- `FullHttpRequest` is auto-released after the callback via default `SimpleChannelInboundHandler` behavior.
- The response body is wrapped in a `ByteBuf` whose ownership passes to the outbound pipeline upon write acceptance.
- Returning `FullHttpResponse(HttpVersion.HTTP_1_1,...)` does **not** send an HTTP/1.1 start-line over the socket. The bridge emits HTTP/2 HEADERS/DATA.
- `CLOSE_ON_FAILURE` closes the **child stream Channel** on write failure; it is not used as a policy to tear down the entire TCP connection in every case.
- Never call `ctx.channel().parent().close()` after each response: HTTP/2 must keep the parent alive for sibling streams.

### 15.1. 204 Responses or Bodyless HEAD

A production handler must ensure body semantics match status/method: 204/304 and HEAD responses must not emit a body like a normal 200 response. Do not merely change the status while still writing an arbitrary `ByteBuf` expecting the bridge to fix business semantics.

### 15.2. Asynchronous Applications

If a handler requires database or heavy CPU work, copy the necessary request pieces (URI, valid headers, payload) before callback auto-release, offload to a bounded executor, and schedule response writing back onto the **stream Channel**'s EventLoop.

```java
// Illustrative pattern, not a complete class:
final Channel stream = ctx.channel();
final String path = request.uri();

backend.fetch(path).whenComplete((value, error) -> {
    stream.eventLoop().execute(() -> {
        if (!stream.isActive()) return;
        // Build FullHttpResponse with copied/immutable data.
        // stream.writeAndFlush(response);
    });
});
```

Do not retain references to `FullHttpRequest`/`ByteBuf` after the callback returns unless explicitly retained/copied. Never block the EventLoop with `Future.get()`, `sync()`, or synchronous database calls.

## 16. HTTP/2 Client: Parent for Connection, Child for Each Outbound Request

The client also needs a parent HTTP/2 frame codec and multiplexer:

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;

public final class Http2ClientConnectionSetup {

    public static void configure(Channel connection) {
        connection.pipeline().addLast(
            Http2FrameCodecBuilder.forClient().build(),
            new Http2MultiplexHandler(
                new ChannelInboundHandlerAdapter()
            )
        );
    }

    private Http2ClientConnectionSetup() {}
}
```

In this example, the handler for peer-initiated streams is just a placeholder. Production must handle or reject peer-initiated streams/events per HTTP/2 semantics and avoid leaks; this example does not implement server push.

**Do not** call `writeAndFlush(FullHttpRequest)` directly on the parent Channel after attaching `Http2FrameCodec`, unless the pipeline explicitly has a dedicated conversion layer designed for that. In the multiplex architecture, create a **child stream channel** per request.

### 16.1. Http2StreamChannelBootstrap Opens Outbound Streams

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http2.Http2StreamChannel;
import io.netty.handler.codec.http2.Http2StreamChannelBootstrap;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;

public final class Http2ObjectClientCalls {

    public static void getHealth(Channel parent) {

        Http2StreamChannelBootstrap bootstrap =
            new Http2StreamChannelBootstrap(parent)
                .handler(new ChannelInitializer<Channel>() {
                    @Override
                    protected void initChannel(Channel stream) {
                        stream.pipeline().addLast(
                            new Http2StreamFrameToHttpObjectCodec(false),
                            new HttpObjectAggregator(64 * 1024),
                            new ClientFullResponseHandler()
                        );
                    }
                });

        bootstrap.open().addListener(open -> {
            if (!open.isSuccess()) {
                System.err.println("Cannot open HTTP/2 stream: "
                    + open.cause());
                return;
            }

            Http2StreamChannel stream = open.getNow();

            FullHttpRequest req = new DefaultFullHttpRequest(
                HttpVersion.HTTP_1_1,
                HttpMethod.GET,
                "/health");

            req.headers().set(
                HttpHeaderNames.HOST,
                "api.example.test");

            stream.writeAndFlush(req)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        });
    }

    private Http2ObjectClientCalls() {}
}
```

`bootstrap.open()` returns an asynchronous `Future<Http2StreamChannel>`. The child Channel has the stream-to-object bridge to encode the request into HEADERS (and DATA if there is a body). The code assumes the parent has properly established HTTP/2 via ALPN/h2c and remains active.

With HTTPS, configure TLS SNI/hostname verification accurately along with appropriate scheme/authority. `Host` in the HTTP object can be used by the bridge when mapping to `:authority`; do not arbitrarily inject pseudo-headers into ordinary HTTP/1.x headers.

### 16.2. Handler Receiving FullHttpResponse for One Stream

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpStatusClass;

import java.nio.charset.StandardCharsets;

public final class ClientFullResponseHandler
        extends SimpleChannelInboundHandler<FullHttpResponse> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            FullHttpResponse response) {

        int status = response.status().code();
        if (response.status().codeClass() ==
                HttpStatusClass.INFORMATIONAL) {
            // Do not treat 1xx as final response.
            return;
        }

        String body = response.content()
            .toString(StandardCharsets.UTF_8);

        System.out.println("HTTP/2 status=" + status
            + ", body=" + body);

        // If caller needs the result, copy data then complete Promise
        // for this stream alone; do not use HTTP/1.1 global FIFO.
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Stream failed: " + cause);
        ctx.close();
    }
}
```

The example prints the response for illustration. Production needs single-completion promises, per-stream timeouts/cancellation, body size/UTF-8 checks, and RST_STREAM/GOAWAY event handling, rather than just logging and forgetting the request.

### 16.3. Do Not Use Connection-Wide FIFO to Match Responses

HTTP/2 uses stream IDs, and different streams can finish out of order. Child Channels let the application match each response to its request using **stream context**, avoiding HTTP/1.1 FIFO on the parent Channel.

## 17. When Direct Frame Handling Is Needed, Omit the Bridge

Sometimes a business handler does not want the HTTP object model. For example, a streaming service wanting to inspect HEADERS and DATA separately:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2StreamFrame;

public final class StreamFrameHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            Http2StreamFrame frame) {

        if (frame instanceof Http2HeadersFrame) {
            Http2HeadersFrame headers = (Http2HeadersFrame) frame;
            // headers.headers(), headers.isEndStream()
        } else if (frame instanceof Http2DataFrame) {
            Http2DataFrame data = (Http2DataFrame) frame;
            // data.content() valid only inside callback,
            // or retain/copy before async processing.
        }
    }
}
```

With this approach, **do not install `Http2StreamFrameToHttpObjectCodec`**, because you want stream frames delivered straight to the handler. The handler must manage END_STREAM, trailers, flow control, resets, message sizes, and ByteBuf ownership.

An `Http2DataFrame` holds a reference-counted `ByteBuf`; when the handler uses `SimpleChannelInboundHandler` autoRelease, do not double-release. If forwarding downstream, retain when required.

### 17.1. Which Frames Do Not Convert to Ordinary HTTP Objects?

`Http2StreamFrameToHttpObjectCodec` primarily converts `Http2HeadersFrame` and `Http2DataFrame`. Do not expect:

- `RST_STREAM`
- `GOAWAY`
- `SETTINGS`
- `PING`
- `WINDOW_UPDATE`
- Extension/unknown frames

to become `FullHttpRequest`/`FullHttpResponse`. Those frames/events must be handled at the appropriate HTTP/2 connection/stream layer.

## 18. Legacy Adapters: Why Not Mix Them Arbitrarily?

Netty also has connection-level conversion APIs:

- `InboundHttp2ToHttpAdapter`: converts inbound HTTP/2 headers/bodies into HTTP/1.x-like objects based on connection state.
- `HttpToHttp2ConnectionHandler`: encodes HTTP object writes into HTTP/2 wire frames in another architecture.
- `InboundHttpToHttp2Adapter`: used in certain flows converting HTTP/1.x objects to HTTP/2 frame listeners.
- Corresponding builders such as `InboundHttp2ToHttpAdapterBuilder` or `HttpToHttp2ConnectionHandlerBuilder`.

These are **not** 1:1 drop-in replacements for `Http2StreamFrameToHttpObjectCodec` placed behind `Http2MultiplexHandler`.

| Difference | Stream-to-object bridge | Legacy adapters/connection handlers |
| --- | --- | --- |
| Typical placement | Child stream pipeline | Connection-level handler/decoder |
| Isolation | Each stream has its own Channel/pipeline | May manage multiple streams via adapter's internal state |
| Input/output | `Http2StreamFrame` ↔ `HttpObject` | Http2Connection decoder/encoder and contract adapters |
| Migration | Reusing HTTP object handlers on child streams | Integrating legacy-architecture handlers |
| Risks | Wrong `isServer`, missing stream isolation, aggregation OOM | Complex stream ID mapping, adapter buffers, and lifecycle |

If a project already uses a legacy adapter stably, it can remain on supported versions, yet when evolving the architecture you should choose **one** clear model. Never accidentally stack both conversion pipelines, causing double-aggregation, broken ownership, or duplicate messages.

## 19. TLS ALPN, h2, and h2c: Codecs Do Not Negotiate Protocols Automatically

Before receiving HTTP/2 bytes, client and server must agree on the protocol:

- **HTTPS + ALPN:** TLS negotiation chooses `h2` or `http/1.1`.
- **h2c prior knowledge:** both ends agree in advance to speak cleartext HTTP/2.
- **h2c Upgrade:** begins with an HTTP/1.1 Upgrade flow and transitions protocols per standard.

Adding `Http2FrameCodec` does not perform ALPN or h2c Upgrade automatically.

### 19.1. Choosing the Pipeline After ALPN

```text
TLS handshake
  → negotiated application protocol = h2
       → Http2FrameCodec
       → Http2MultiplexHandler
       → child Http2StreamFrameToHttpObjectCodec

  → negotiated application protocol = http/1.1
       → HttpServerCodec / HttpClientCodec
       → HttpObjectAggregator (optional)
       → HTTP/1.1 business handler
```

In Netty, `ApplicationProtocolNegotiationHandler` is commonly used to pick the pipeline after handshake. Server TLS contexts must advertise matching ALPN protocols; clients must configure SNI and hostname verification.

### 19.2. HTTP/1.1 Fallback Does Not Use the HTTP/2 Child Codec

The HTTP/1.1 branch has its own codec. Do not send an HTTP/2 connection preface to an HTTP/1.1 server, and do not decode HTTP/2 frames with `HttpServerCodec`.

### 19.3. Distinguish Transport Failure, TLS Failure, and Stream Failure

One reset HTTP/2 stream does not necessarily kill the TCP connection; by contrast, a TLS handshake failure renders the entire connection unusable. Logging and retry policies must distinguish these scopes.

## 20. Flow Control and Backpressure in HTTP/2

HTTP/2 has flow-control windows at both the **stream level** and **connection level** for DATA frames. Converting frames to HTTP objects **does not remove** these limits.

Factors to understand:

1. The receiver only allows the peer to send DATA within the advertised window.
2. The sender must wait for window credit / peer consumption before sending DATA beyond capacity.
3. Streams share the connection-level window and underlying transport.
4. `Http2MultiplexHandler` provides child-stream writability signals, though Javadocs note the child may **not have full visibility into connection-level flow-control window state**.
5. If a producer ignores writability, data can buffer inside the parent and cause memory pressure.
6. With `HttpObjectAggregator`, a handler does not receive `FullHttpMessage` until the whole body arrives; holding large objects can raise memory usage and affect inbound consumption.

### 20.1. Child Writability Is Not a Remote Application ACK

`channel.isWritable()` reflects the Channel's local write/flow-control view, **not** that the remote application has parsed or committed the HTTP request.

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    if (ctx.channel().isWritable()) {
        resumeProducer(ctx.channel());
    } else {
        pauseProducer(ctx.channel());
    }
    ctx.fireChannelWritabilityChanged();
}
```

`resumeProducer` and `pauseProducer` are application logic. With many streams, add an aggregate quota per parent connection so one stream cannot monopolize outbound buffers.

### 20.2. Do Not Emit WINDOW_UPDATE Indiscriminately

When using frame codec/multiplexer, Netty supplies flow-control machinery per the chosen API. When handling frames directly at the connection level, consumption/WINDOW_UPDATE must obey the codec contract. **Do not** add manual WINDOW_UPDATE tasks in every business handler just for receiving `HttpContent`: doing so can corrupt accounting or break backpressure.

### 20.3. Multi-Layered Memory Limits

- Max concurrent HTTP/2 streams per policy and SETTINGS.
- Max body bytes per stream, not only per connection.
- Max aggregate buffered bodies.
- Max pending outbound bytes.
- Bounded task queues/worker concurrency.
- Timeouts/idle limits/per-stream deadlines.
- Header limits/pseudo-header validation and compression resource bounds.

HTTP/2 multiplexing improves concurrency, yet **does not automatically keep memory bounded**.

## 21. Stream Lifecycle, RST_STREAM, and GOAWAY

An HTTP/2 stream has two send/receive directions; `END_STREAM` closes one direction. When both directions end or the stream is reset, the stream closes under the HTTP/2 state machine.

Distinguish:

- `Http2HeadersFrame(..., END_STREAM=true)`: ends the message-sending side in that direction.
- `Http2DataFrame(..., END_STREAM=true)`: ends after the body.
- `RST_STREAM`: terminates the stream, possibly with an error.
- `GOAWAY`: connection shutdown signal, controlling which stream IDs may have been processed/retried.
- Parent Channel inactive: all active child streams on that connection are affected.

### 21.1. The Bridge Does Not Turn RST_STREAM into FullHttpResponse Status 500

RST_STREAM is not a final HTTP response. The client must fail that stream's promise with an appropriate transport/protocol error. Do not synthesize a 500 response pretending the remote application returned 500.

### 21.2. GOAWAY Affects Retries

A connection receiving GOAWAY must avoid creating new streams beyond allowed limits and evaluate retries using last-processed-stream semantics, application idempotency, and overall deadlines. Do not retry POST/side-effecting calls just because GOAWAY arrived without an idempotency contract.

### 21.3. Stream Timeout Differs from Connection Timeout

A slow stream can exceed its deadline while the connection still serves many healthy streams. Cancel the stream appropriately via reset/close per policy; **do not** close the TCP parent immediately when one child stream times out unless the connection itself is unhealthy or suffered a connection-scoped protocol error.

## 22. Conversion Compatibility Does Not Mean Support for Every HTTP/2 Extension

HTTP/2 has many special cases:

- Request/response trailers.
- Informational headers.
- Extended CONNECT per RFC 8441, including `:protocol` where applicable.
- WebSocket over HTTP/2 requires extended CONNECT support, not simulating HTTP/1.1 Upgrade.
- Server push (PUSH_PROMISE) and support/non-support policies.
- GOAWAY, RST_STREAM, and frames that do not convert into ordinary objects.
- HPACK header compression, custom/unknown extension frames.

An HttpObject bridge helps reuse common handlers; it **does not** guarantee 1:1 representation for every feature or protocol extension.

### 22.1. Extended CONNECT

With extended CONNECT, the `:protocol` pseudo-header creates semantics distinct from an ordinary CONNECT tunnel. Some versions of `HttpConversionUtil` support extension headers to preserve relevant metadata in HttpObjects, yet the application must still **distinguish** handshake, authentication, and handing stream ownership off to the specialized protocol. Never infer WebSocket success from `HttpRequest.method() == CONNECT` alone.

### 22.2. HPACK and Logging

HPACK compresses HTTP/2 header blocks, while business handlers see decoded headers. Excessively logging all headers can leak authorization tokens and cookies. Never dump raw HTTP/2 compressed frames into routine logs; use masked logging.

### 22.3. "H2 Support" Does Not Mean gRPC Support

gRPC uses HTTP/2 but adds semantics for methods, content-type, message framing, compression, trailers/status, and deadlines. Adding `Http2StreamFrameToHttpObjectCodec` plus `HttpObjectAggregator` does not automatically turn a REST business handler into a gRPC server.
## 23. EmbeddedChannel Test: HEADERS END_STREAM to FullHttpRequest

You can test the bridge independently of TCP/TLS. `EmbeddedChannel` checks object conversion inside the pipeline, though it does not spin up a real HTTP/2 connection or test full HPACK/flow control.

### 23.1. Testing a Bodyless Request

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class Http2ObjectBridgeTest {

    @Test
    void endStreamHeadersBecomeFullHttpRequest() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new Http2StreamFrameToHttpObjectCodec(true));

        Http2Headers headers = new DefaultHttp2Headers()
            .method("GET")
            .scheme("https")
            .authority("api.example.test")
            .path("/health");

        try {
            assertTrue(ch.writeInbound(
                new DefaultHttp2HeadersFrame(headers, true)));

            FullHttpRequest request = ch.readInbound();
            assertNotNull(request);

            try {
                assertEquals(HttpMethod.GET, request.method());
                assertEquals("/health", request.uri());
                assertEquals(0, request.content().readableBytes());
            } finally {
                request.release();
            }

            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test uses only the bridge, without a parent `Http2FrameCodec`. A `DefaultHttp2HeadersFrame` lacking a real stream ID still suffices for object-conversion unit tests here; integration tests must check real stream lifecycle.

### 23.2. HEADERS-Only vs Streaming Body

`END_STREAM=true` on initial HEADERS means no body/trailers follow in that direction. The bridge can emit the full object immediately. `END_STREAM=false` means the message is incomplete; wait for subsequent DATA or trailing HEADERS.

## 24. EmbeddedChannel Test: DATA and LastHttpContent

### 24.1. Without Aggregator: Observing Incremental HTTP Objects

Add the method below to the test class:

```java
@Test
void headersAndDataBecomeHttpObjectSequence() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new Http2StreamFrameToHttpObjectCodec(true));

    Http2Headers headers = new DefaultHttp2Headers()
        .method("POST")
        .scheme("https")
        .authority("api.example.test")
        .path("/echo");

    try {
        assertTrue(ch.writeInbound(
            new DefaultHttp2HeadersFrame(headers, false)));

        io.netty.handler.codec.http.HttpRequest req = ch.readInbound();
        assertNotNull(req);
        assertEquals(HttpMethod.POST, req.method());
        assertEquals("/echo", req.uri());

        assertTrue(ch.writeInbound(
            new io.netty.handler.codec.http2.DefaultHttp2DataFrame(
                io.netty.buffer.Unpooled.copiedBuffer(
                    "hello", java.nio.charset.StandardCharsets.UTF_8),
                true)));

        io.netty.handler.codec.http.LastHttpContent last =
            ch.readInbound();
        assertNotNull(last);

        try {
            assertEquals("hello",
                last.content().toString(
                    java.nio.charset.StandardCharsets.UTF_8));
        } finally {
            last.release();
        }

        assertNull(ch.readInbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

Here `HttpRequest` is not a full message, so do not release it like a ByteBuf if it is not `ReferenceCounted`. `LastHttpContent` holds a ByteBuf and must be released by the test after use.

### 24.2. With HttpObjectAggregator: Combining into FullHttpRequest

```java
@Test
void aggregatorCombinesHeadersAndData() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new Http2StreamFrameToHttpObjectCodec(true),
        new io.netty.handler.codec.http.HttpObjectAggregator(8 * 1024));

    Http2Headers headers = new DefaultHttp2Headers()
        .method("POST")
        .scheme("https")
        .authority("api.example.test")
        .path("/echo");

    try {
        assertFalse(ch.writeInbound(
            new DefaultHttp2HeadersFrame(headers, false)));

        assertTrue(ch.writeInbound(
            new io.netty.handler.codec.http2.DefaultHttp2DataFrame(
                io.netty.buffer.Unpooled.copiedBuffer(
                    "hello", java.nio.charset.StandardCharsets.UTF_8),
                true)));

        FullHttpRequest request = ch.readInbound();
        assertNotNull(request);
        try {
            assertEquals("hello",
                request.content().toString(
                    java.nio.charset.StandardCharsets.UTF_8));
        } finally {
            request.release();
        }
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

With an aggregator, only after end-of-message arrives does `FullHttpRequest` appear in the inbound queue. For messages over 8 KiB, the aggregator follows Netty's oversized-content policy; production needs error handling compatible with HTTP/2 streams.

### 24.3. Trailing HEADERS Become trailingHeaders()

An additional test should send:

```text
Initial HEADERS :method=POST ... END_STREAM=false
DATA "payload" END_STREAM=false
Trailers HEADERS x-checksum=abc END_STREAM=true
```

After the bridge, `LastHttpContent.trailingHeaders()` must contain the converted valid headers. If using an aggregator, verify `FullHttpRequest.trailingHeaders()` rather than checking only the body. Do not treat trailing HEADERS as a new `HttpRequest`.

## 25. EmbeddedChannel Test: Outbound FullHttpResponse to HEADERS/DATA

Server business handlers usually write `FullHttpResponse`. Verify the bridge emits frames instead of raw HTTP/1.1 bytes:

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;

import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class Http2OutboundBridgeTest {

    @Test
    void fullResponseBecomesHeadersAndData() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new Http2StreamFrameToHttpObjectCodec(true));

        FullHttpResponse response = new DefaultFullHttpResponse(
            HttpVersion.HTTP_1_1,
            HttpResponseStatus.OK,
            Unpooled.copiedBuffer("OK", StandardCharsets.UTF_8));

        HttpUtil.setContentLength(response, 2);

        try {
            assertTrue(ch.writeOutbound(response));

            Http2HeadersFrame headers = ch.readOutbound();
            Http2DataFrame data = ch.readOutbound();

            assertNotNull(headers);
            assertNotNull(data);

            try {
                assertEquals("200", headers.headers().status().toString());
                assertFalse(headers.isEndStream());
                assertEquals("OK", data.content().toString(
                    StandardCharsets.UTF_8));
                assertTrue(data.isEndStream());
            } finally {
                // HEADERS frame holds no ByteBuf in this example;
                // DATA frame must be released.
                data.release();
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

In a bridge unit test, frames need not already carry stream IDs as in a real HTTP/2 connection. The goal is verifying object conversion rules; `Http2FrameCodec`/multiplexer handle wire encoding and stream state in integration tests.

### 25.1. Empty FullHttpResponse May Need Only HEADERS

When the body is empty and there are no trailing headers, the bridge can emit a single HEADERS frame with `END_STREAM=true` without an empty DATA frame. Tests must not hardcode that every `FullHttpResponse` produces exactly two frames.

### 25.2. Do Not Retain FullHttpResponse After Write

In `writeOutbound(response)`, ownership passes into the codec. The unit test must not also call `response.release()` once the codec processes and releases it. However, the test must release every `Http2DataFrame` pulled from the outbound queue.

## 26. Testing Real Multiplexing Requires Parent + Multiple Streams

Standalone bridge tests do not simulate all of HTTP/2. A trustworthy integration test should:

1. Establish a parent HTTP/2 connection over loopback (h2c prior knowledge in a lab or TLS ALPN).
2. Install `Http2FrameCodecBuilder.forServer()/forClient()` on both sides.
3. Install `Http2MultiplexHandler` creating child channels.
4. Use `Http2StreamChannelBootstrap` on the client to open at least two streams.
5. Send `GET /slow` and `/fast`, having the backend finish them out of order.
6. Verify `/fast`'s response can finish before `/slow` **on its own stream**.
7. Ensure bodies/trailers of the two streams do not mix.
8. Verify one stream resetting or timing out does not by default close the parent TCP Channel.
9. Verify GOAWAY/connection close fails outstanding requests and cleans up.
10. Verify leak detector/metrics show no retained ByteBufs after close.
11. Test max concurrent streams and backpressure.
12. For HTTPS, test ALPN `h2`, SNI/certificate verification, and fallback if supported.

### 26.1. Avoid Claiming HTTP/2 Guarantees Out-of-Order Completion for Every Request

HTTP/2 **allows** independent streams without imposing connection-wide HTTP/1.1 final-response FIFO. It does not promise `/fast` always finishes before `/slow`: network congestion, connection flow control, EventLoop lag, or backend contention can delay both.

### 26.2. Distinguish Netty EmbeddedChannel from Socket Network Tests

- `EmbeddedChannel(bridge, aggregator)` tests object transformation.
- `EmbeddedChannel(frame codec, multiplex...)` can test parts of the protocol if configured properly, yet cannot easily simulate full network behavior.
- Socket loopback integration tests verify HPACK, stream IDs, SETTINGS, multiplexing, and connection/stream lifecycles.
- Fault injection/network tests verify latency/loss/GOAWAY/RST_STREAM/flow-control behavior under load.

## 27. Failure Handling: Decoder Errors, Stream Errors, and Connection Errors

| Failure | Symptom | Handling |
| --- | --- | --- |
| Bad pseudo-headers | Decoder/protocol error on headers | Reject/reset stream or connection per HTTP/2 error scope |
| HTTP object too large | Aggregator reports oversized content | Fail/reject stream, bound memory |
| Invalid UTF-8/application schema | Business validation failure | Valid HTTP error response on stream |
| RST_STREAM | Stream reset | Fail stream promise, clean up |
| GOAWAY | Connection shutting down | Stop creating new streams, evaluate retries |
| Parent Channel inactive | TCP/TLS connection closed | Fail outstanding streams/requests |
| Outbound write failure | Future failure | Release proper ownership, fail request/stream |
| Business timeout | Final response not received in time | Cancel/reset stream per policy, do not close parent by default |
| EventLoop blocked | Timers/I/O delayed abnormally | Offload blocking work, measure event loop lag |

### 27.1. Error Scope Dictates Close Scope

HTTP/2 distinguishes stream errors from connection errors. A malformed stream may require RST_STREAM; a connection-level error can invalidate the entire session. Never turn every exception in a child handler into `ctx.channel().parent().close()`.

### 27.2. Do Not Treat RST_STREAM as HTTP 500

Having no final HTTP response means there is no status to read. RST_STREAM is a protocol signal; the client must map it to a distinct transport/protocol exception/state rather than fabricating status 500 as if the server returned it.

### 27.3. Stream Cancellation and Idempotency

Caller cancellation does not guarantee the server never received or committed the request. If a request has side effects, retries must depend on an idempotency contract/overall deadline; RST_STREAM does not roll back transactions.

## 28. Observability: Measuring Connection, Stream, and Conversion Properly

Recommended metrics:

| Metric | Purpose |
| --- | --- |
| `http2_active_connections` | Number of parent TCP/TLS sessions |
| `http2_active_streams` | Number of active streams |
| `http2_stream_open_failures_total` | Failures opening new streams |
| `http2_stream_resets_total` | RST_STREAM by reason |
| `http2_goaway_total` | Connection shutdown signals |
| `http2_headers_validation_failures_total` | Invalid pseudo-headers or regular headers |
| `http2_object_aggregation_reject_total` | Bodies exceeding limit |
| `http2_request_body_bytes` | Body-size distribution |
| `http2_outbound_pending_bytes` | Outbound buffering |
| `http2_stream_response_duration_seconds` | Per-stream latency |
| `http2_connection_flow_stalls_total` | Connection-level flow-control stalls, if measurable |
| `http2_conversion_errors_total` | Failures in bridge/encoding |
| `event_loop_lag_seconds` | Delayed timers/callbacks |

### 28.1. Logs Distinguish Stream and Connection IDs

Ideally logs include connection instance ID, stream ID (once assigned), request/trace ID, path template, phase, error kind, and duration. Do not use raw URIs containing query tokens or user IDs as metric labels; avoid high cardinality and data leaks.

### 28.2. "Stream Channel Active" Is Not Enough

Per Javadocs, an active child Channel does not mean the outbound HTTP/2 stream has successfully opened on the wire. Track the HEADERS write result and stream state rather than counting `channelActive()` alone.

### 28.3. Flow-Control Stalls Are Not Backend Latency

Distinguish time where the backend finished quickly while response bytes waited for window/writability from actual business processing time. Track server handler duration, pending bytes, and per-stream write completion.

## 29. Common Anti-Patterns

**Mistake 1 — Putting HttpServerCodec on an HTTP/2 stream channel.** It decodes an HTTP/1.x byte stream, not `Http2StreamFrame`.

**Mistake 2 — Using only Http2FrameCodec and expecting FullHttpRequest.** The frame codec does not convert to `HttpObject`.

**Mistake 3 — Installing one shared HttpObjectAggregator for all streams.** Breaks stream isolation.

**Mistake 4 — Flipping `isServer`.** The bridge classifies incoming headers as the wrong message type.

**Mistake 5 — Using global HTTP/1.1 FIFO for HTTP/2 responses.** HTTP/2 stream IDs allow concurrent independent streams.

**Mistake 6 — Writing FullHttpRequest to a parent frame codec without a bridge.** The parent expects the HTTP/2 frame model.

**Mistake 7 — Treating HttpVersion.HTTP_1_1 in objects as the wire protocol.** It is only a compatibility representation.

**Mistake 8 — Emitting `Transfer-Encoding: chunked` on the HTTP/2 wire.** HTTP/2 uses DATA + END_STREAM, not HTTP/1.1 chunked coding.

**Mistake 9 — Forwarding `Connection: keep-alive`/`Upgrade` headers verbatim into HTTP/2.** These are disallowed hop-by-hop headers or have different semantics.

**Mistake 10 — Confusing `END_STREAM` with parent Channel close.** Stream and connection have separate lifecycles.

**Mistake 11 — Treating RST_STREAM as HTTP 500.** Reset is a protocol signal, not a final response.

**Mistake 12 — Assuming a child stream has its own TCP socket.** All streams share the parent connection.

**Mistake 13 — Using an aggregator for unbounded uploads/downloads.** Causes OOM across concurrent streams.

**Mistake 14 — Ignoring ByteBuf auto-release.** Leads to use-after-release or double-release when offloading.

**Mistake 15 — Treating isWritable true as a remote ACK.** Local writability does not confirm business processing.

**Mistake 16 — Emitting WINDOW_UPDATE arbitrarily.** Corrupts flow-control accounting.

**Mistake 17 — Closing the parent when one stream times out.** Destroys all other healthy requests.

**Mistake 18 — Blocking the EventLoop with Future.get()/sync()/sleep.** Stalls many streams.

**Mistake 19 — Attaching the bridge alongside a legacy adapter without clear ownership.** Causes double decoding and duplicate releases.

**Mistake 20 — Assuming the bridge automatically supports gRPC, extended CONNECT, and WebSocket.** Those protocols need dedicated semantics and handlers.

**Mistake 21 — Skipping tests for trailers/1xx/empty bodies.** Easily drops end-of-message and leaks stream state.

**Mistake 22 — Testing only with EmbeddedChannel and claiming HTTP/2/TLS production works.** Requires real socket/ALPN/multiplex integration tests.

## 30. Checklist for Choosing and Wiring HTTP/2 Codecs

1. Has the connection properly negotiated h2 via ALPN or h2c?
2. Does the parent pipeline have `Http2FrameCodec` in the right server/client mode?
3. Is `Http2MultiplexHandler` placed after the frame codec?
4. Does the child stream have `Http2StreamFrameToHttpObjectCodec` if business handlers use `HttpObject`?
5. Is `isServer` set accurately to true/false?
6. Are HTTP/1.x `HttpServerCodec`/`HttpClientCodec` kept out of the stream pipeline?
7. Is the aggregator placed after the bridge and inside **each** child stream?
8. Are `maxContentLength` and total stream/concurrent memory quotas tight enough?
9. For large bodies, has streaming been chosen over `FullHttpRequest`/`FullHttpResponse`?
10. Are HEADERS/DATA/END_STREAM/trailers translated correctly?
11. Have 1xx informational responses and bodyless statuses/methods been verified?
12. Does header mapping strip connection-specific fields and honor `:authority`/`:scheme`?
13. Are TLS SNI/certificate validation and ALPN fallback verified?
14. Are RST_STREAM, GOAWAY, and SETTINGS/events handled at the right layers?
15. On stream reset, are promises/timers/retained buffers cleaned up?
16. On parent close, are outstanding streams failed and cleaned up properly?
17. Are flow-control windows, child writability, and parent outbound quotas monitored?
18. Are EventLoop blocking and unbounded worker queues avoided?
19. Have extended CONNECT/custom frames/gRPC been evaluated if required by the service?
20. Are both EmbeddedChannel conversion tests and real socket multiplex integration tests present?
21. Are HTTP/1.1 model objects distinguished from HTTP/2 wire format in logs/metrics?
22. Have Netty artifacts/versions/APIs and deprecated components been checked?

## 31. Self-Check Questions

1. Why does Http2FrameCodec not automatically produce FullHttpRequest?
2. What construct does Http2MultiplexHandler create for each HTTP/2 stream?
3. Why should HttpServerCodec never be placed in a child stream pipeline?
4. Between which object types does Http2StreamFrameToHttpObjectCodec convert bidirectionally?
5. How does `isServer=true` differ from `false`?
6. What HttpObject type does HEADERS END_STREAM=true produce?
7. What sequence of HttpObjects do HEADERS END_STREAM=false and DATA END_STREAM=true produce?
8. From which frame does `LastHttpContent.trailingHeaders()` obtain its data?
9. When should HttpObjectAggregator be placed after the bridge?
10. Why can aggregating across many streams cause OOM?
11. Does `HttpVersion.HTTP_1_1` in a FullHttpResponse mean the socket is running HTTP/1.1?
12. How does `Transfer-Encoding: chunked` in the HttpObject model differ from HTTP/2 wire semantics?
13. What is `HttpConversionUtil` used for, and why does it not replace the frame codec?
14. What must be watched when mapping HTTP/1.1 `Host` to HTTP/2 `:authority`?
15. Why must HTTP/2 hop-by-hop headers not be carried verbatim?
16. `FullHttpRequest` is auto-released after `channelRead0`; how do you offload it safely?
17. Does an active child Channel mean the stream is open on the wire?
18. Is an HTTP/2 stream reset equivalent to HTTP 500?
19. How should GOAWAY affect opening new streams and retries?
20. Flow control exists at stream and connection levels; why is child `isWritable()` insufficient?
21. When should you pick a frame-native handler over the HttpObject bridge?
22. Can Extended CONNECT / WebSocket over h2 be treated like a normal GET?
23. Why is testing the bridge with EmbeddedChannel insufficient for ALPN/HPACK?
24. Does a business handler using `FullHttpRequest` over h2 still have global HTTP/1.1 response FIFO?
25. List what needs bounding when receiving uploads across hundreds of HTTP/2 streams.

## 32. Practice Exercises

**Exercise A — HEADERS-only:** use `EmbeddedChannel` with `Http2StreamFrameToHttpObjectCodec(true)`. Send HEADERS with `END_STREAM=true`, verify `FullHttpRequest` GET `/health`, empty body, and clean reference-count disposal.

**Exercise B — Streaming:** send HEADERS false, DATA false, DATA true. Inspect the `HttpRequest`, `HttpContent`, `LastHttpContent` sequence without an aggregator; then add an aggregator and compare with `FullHttpRequest`.

**Exercise C — Trailers:** send initial HEADERS, DATA, and trailing HEADERS `END_STREAM`. Verify trailers are preserved and not interpreted as a new request.

**Exercise D — Outbound conversion:** write a 200 OK `FullHttpResponse` with a 2-byte body to the server codec. Verify HEADERS `:status=200`, DATA `"OK"`, `END_STREAM`; release the DATA frame after the test.

**Exercise E — Multi-stream:** set up a loopback HTTP/2 server/client and open two `Http2StreamChannel`s via bootstrap. Complete `/fast` before `/slow`, verifying responses do not mix and resolve the right child promises.

**Exercise F — Lifecycle:** reset one child stream while another is active; confirm the child promise fails while parent/remaining stream continue per policy. Also test GOAWAY and connection close.

**Exercise G — Flow control:** stream a large response on one stream and a small response on another. Simulate a slow-reading client, measure writability, outbound queue, event-loop lag, and enforce quotas.

**Exercise H — ALPN/fallback:** configure TLS ALPN `h2`/`http/1.1`. Verify `h2` gets frame codec + multiplex + object bridge, while `http/1.1` goes through `HttpServerCodec`; never mix them.

**Exercise I — Migration:** take a legacy `FullHttpRequest` handler, add the bridge and aggregator on an HTTP/2 child stream. Document body limits, auth, ownership, timeouts, header conversion, and request types needing frame-native handling.

## 33. References

The APIs in these examples are based on **Netty 4.1**; do not assume identical signatures in Netty 5 or all releases. Verify against your project's actual dependency/version when implementing.

- [Netty 4.1 — Http2StreamFrameToHttpObjectCodec](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamFrameToHttpObjectCodec.html): bridge between HTTP/2 stream frames and HttpObject.
- [Netty 4.1 — Http2MultiplexHandler](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html): child stream channels, lifecycle, and writability.
- [Netty 4.1 — Http2FrameCodecBuilder](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodecBuilder.html): configuring server/client frame codecs.
- [Netty 4.1 — Http2StreamChannelBootstrap](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamChannelBootstrap.html): creating outbound child streams.
- [Netty 4.1 — HttpConversionUtil](https://netty.io/4.1/api/io/netty/handler/codec/http2/HttpConversionUtil.html): utility converting HTTP/2 headers to HTTP objects and vice versa.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): wire protocol, pseudo-headers, frames, and stream state.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441): extended CONNECT and WebSocket over HTTP/2.

## 34. Key Takeaways

**To run Netty HttpObject handlers over HTTP/2, convert at the exact boundary of each stream.** In the standard multiplex architecture, the parent Channel uses `Http2FrameCodecBuilder.forServer()/forClient()` and `Http2MultiplexHandler`; the child stream Channel installs `Http2StreamFrameToHttpObjectCodec(isServer)`, optionally followed by `HttpObjectAggregator` for small messages and the business handler. HEADERS/DATA/END_STREAM/trailers translate to `HttpRequest`/`HttpResponse`/`HttpContent`/`LastHttpContent` and back, while `HttpVersion.HTTP_1_1` on the object does not change the HTTP/2 wire protocol into HTTP/1.1. Never put `HttpServerCodec` on a child stream, never use HTTP/1.1 FIFO for multiplexed responses, and never overlook header validation, reference counting, stream resets/GOAWAY, and connection/stream flow control. When payloads are large or specialized HTTP/2 extensions are used, consider frame-native handlers; always test object conversion with `EmbeddedChannel` and test real parent/child streams over HTTP/2/TLS.
