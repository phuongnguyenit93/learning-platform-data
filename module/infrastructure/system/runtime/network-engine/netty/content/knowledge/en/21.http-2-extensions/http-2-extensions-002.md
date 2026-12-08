# Multiplexing Multiple Streams Over a Single Connection

> **Chapter:** HTTP/2 and Extensions  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — build asynchronous network clients/servers with Netty, master `EventLoop`, `Channel`, pipeline handlers, and codecs over TCP/UDP; manage `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing.  
> **Objective:** Understand how HTTP/2 **multiplexes** multiple logical streams over **a single TCP connection**, why responses can complete out of request order, how streams share resources, and how to organize Netty `Http2FrameCodec` + `Http2MultiplexHandler` to handle each stream independently without confusing it with the physical connection.

## 1. Why Does HTTP/2 Need Multiplexing?

An HTTP client often sends multiple requests to the same origin: HTML, CSS, images, APIs, or parallel backend tasks. With HTTP/1.1, responses on the same connection must be emitted in request order; if the first request is slow, subsequent responses may have to wait. Traditional clients therefore tend to open multiple TCP connections to increase concurrency.

HTTP/2 changes how HTTP messages are packaged:

- Multiple **concurrent** requests/responses can exist on the same connection.
- Each exchange pair belongs to a **stream** with a `stream ID`.
- Parts of different streams are encoded into **frames** and can interleave on the TCP byte stream.
- The receiver uses the stream ID to demultiplex frames into the right stream rather than inferring from queue position.
- A stream has its own lifecycle and flow-control window while sharing the TCP connection, congestion control, and certain connection-level HTTP/2 resources.

Example of two requests:

~~~text
HTTP/1.1 on the same connection:
  Request A ───── slow processing ────> Response A
  Request B ─── fast processing ──┐
                                  └─> Response B must stay ordered after A

HTTP/2 on the same connection:
  Stream 1: Request A ───── slow processing ───────> Response A
  Stream 3: Request B ─ fast processing ─> Response B
                 │                           │
                 └────── same TCP Channel ───┘
~~~

HTTP/2 does not mean multiple TCP sockets; typically **one connection** carries many streams. Each stream can finish independently of the others.

### 1.1. What Does Multiplexing Solve?

| Issue | HTTP/1.1 | HTTP/2 |
|---|---|---|
| Multiple concurrent requests on one TCP connection | Limited pipelining, responses must preserve order | Multiple streams with IDs, interleaved responses |
| Fast request behind a slow request | Head-of-line blocking at response order level | Fast response can be sent first |
| Must each response carry an app-created request ID? | HTTP/1.1 typically matches by request order | HTTP/2 frames carry stream ID at protocol level |
| Multiple TCP connections for the same origin | Common to raise concurrency | A single connection can serve many streams |
| Header compression | No single standard header compression mechanism | Connection-scoped HPACK |
| Per-stream flow control | TCP flow control is mainly connection-wide | HTTP/2 windows at both stream and connection levels |

HTTP/2 does **not** automatically make business logic parallel. If a business handler blocks the EventLoop, other streams on that same EventLoop can still be delayed.

### 1.2. HTTP/2 Does Not Eliminate TCP Head-of-Line Blocking

All HTTP/2 frames still travel inside **a single ordered TCP byte stream**. If a TCP segment is lost, TCP must recover the missing data before delivering subsequent bytes in order, which can stall frames of **many HTTP/2 streams** simultaneously.

Distinguish between:

- **Application/HTTP-level HOL:** HTTP/1.1 response ordering can force a fast request to wait behind a slow request; HTTP/2 multiplexing reduces this constraint.
- **Transport/TCP-level HOL:** segment loss on the connection can delay **all** HTTP/2 streams on that connection; multiplexing does not solve this.

HTTP/3 uses QUIC with different stream and delivery mechanics, so merely enabling HTTP/2 does not grant QUIC's transport characteristics.

## 2. Three Layers to Distinguish: Connection, Stream, Frame

~~~mermaid
flowchart TD
    A["One TCP/TLS Channel"] --> B["HTTP/2 Connection"]
    B --> C["Stream 1: GET /slow"]
    B --> D["Stream 3: GET /fast"]
    B --> E["Stream 5: POST /api"]
    C --> F["HEADERS and DATA frames with streamId=1"]
    D --> G["HEADERS and DATA frames with streamId=3"]
    E --> H["HEADERS and DATA frames with streamId=5"]
    B --> I["SETTINGS / PING / GOAWAY: connection control"]
~~~

### 2.1. Connection

An HTTP/2 connection is a protocol session operating over a TCP connection, optionally behind TLS. It has:

- One parent `Channel` in Netty;
- HTTP/2 connection preface and SETTINGS exchange;
- Stream ID space and active stream table;
- Connection-level flow-control window;
- HPACK encoder/decoder context;
- Control frames such as SETTINGS, PING, GOAWAY.

Closing a connection affects **every** stream running on it.

### 2.2. Stream

A stream is a logical request/response exchange sequence within a connection, with a unique ID for the connection's lifetime. Each stream can have:

- Its own request HEADERS and DATA;
- Its own response HEADERS and DATA;
- State `OPEN`, `HALF_CLOSED`, or `CLOSED`;
- Its own flow-control window;
- Its own business task, timeout, and cancellation;
- Its own data/handler state in a Netty child stream Channel.

Ending a stream does **not** require closing the parent TCP Channel.

### 2.3. Frame

A frame is the encapsulation unit in the HTTP/2 wire protocol. The base frame header is 9 bytes long, containing payload length, frame type, flags, and stream ID (31 effective bits, high bit reserved).

~~~text
+-----------------------------------------------+
| Length (24 bits)        | Type (8 bits)        |
+-----------------------------------------------+
| Flags (8 bits) | R | Stream Identifier (31b) |
+-----------------------------------------------+
| Frame payload ...                             |
+-----------------------------------------------+
~~~

Common frame types:

| Frame | Role | Stream ID |
|---|---|---|
| HEADERS | Carries header block (may continue with CONTINUATION) | A specific stream |
| CONTINUATION | Continues header block of HEADERS/PUSH_PROMISE | Same stream as header block |
| DATA | Carries body bytes | A specific stream |
| RST_STREAM | Terminates/resets an errored/canceled stream | A specific stream |
| WINDOW_UPDATE | Increases flow-control credit | Specific stream or 0 for connection |
| SETTINGS | Negotiates connection parameters | 0 |
| PING | Checks connection liveness/RTT | 0 |
| GOAWAY | Signals stopping new streams and draining | 0 |

**Note:** Not every frame has a non-zero stream ID. `0` is reserved for connection-level frames per protocol rules, **not** a valid request stream.

## 3. Interleaved Frames, Never Mixed Content Between Streams

Suppose two client requests arrive at the server nearly simultaneously:

~~~text
Stream 1:
  HEADERS(1, GET /slow, END_STREAM)
  ...
  HEADERS(1, 200)
  DATA(1, "slow-result", END_STREAM)

Stream 3:
  HEADERS(3, GET /fast, END_STREAM)
  ...
  HEADERS(3, 200)
  DATA(3, "fast-result", END_STREAM)
~~~

Wire order can legitimately be:

~~~text
HEADERS [stream=1, request, END_STREAM]
HEADERS [stream=3, request, END_STREAM]
HEADERS [stream=3, response]
DATA    [stream=3, "fast-result", END_STREAM]
HEADERS [stream=1, response]
DATA    [stream=1, "slow-result", END_STREAM]
~~~

The receiver demultiplexes by stream ID; stream 3's body is **never** appended to stream 1's body just because frames travel on the same TCP socket.

### 3.1. Do Not Use Request FIFO for Response Correlation

In an HTTP/1.1 client pipeline, responses are typically matched to requests in order. With HTTP/2, the response for stream 3 can complete before stream 1. The HTTP/2 stack's correlator uses `stream ID` and stream lifecycle to route frames.

At the application API layer, the client can still use a dedicated future/callback per request; `Http2StreamChannel` lets you attach a dedicated handler per stream rather than building a shared FIFO response queue.

### 3.2. Distinguish END_HEADERS and END_STREAM

The two flags have different meanings:

- **END_HEADERS:** the header block is complete; it may have spanned HEADERS and one or more CONTINUATION frames.
- **END_STREAM:** the sender has finished **its sending side** of the stream; it can appear on a HEADERS or DATA frame.

A HEADERS frame with END_HEADERS does not mean the entire HTTP request/response is finished. A request with a body can continue with DATA frames before setting END_STREAM.

**Interleaving constraint:** An incomplete header block awaiting CONTINUATION must not have arbitrary other frames interleaved mid-sequence. HTTP/2 multiplexing permits interleaving at valid frame boundaries, not breaking a CONTINUATION sequence arbitrarily.

### 3.3. DATA Does Not Necessarily Hold the Entire Body

~~~text
HEADERS(stream=5, POST /upload, endStream=false)
DATA(stream=5, bytes #1, endStream=false)
DATA(stream=3, response bytes #1, endStream=false)
DATA(stream=5, bytes #2, endStream=true)
DATA(stream=3, response bytes #2, endStream=true)
~~~

A business handler must process DATA fragments for **its own stream** and consider the request complete only upon receiving END_STREAM per the protocol. Never combine bodies of multiple streams into a single connection-wide `ByteBuf` cumulation.

## 4. Stream IDs and Stream Lifecycle

In HTTP/2, stream IDs are assigned **monotonically increasing and never reused** within the same connection:

- Stream IDs are positive 31-bit integers;
- Odd IDs normally belong to client-initiated streams (request streams);
- Even IDs are reserved for server-initiated streams under mechanisms like server push; push should not be assumed to be supported by clients by default;
- Stream ID `0` does not represent a request stream;
- When the valid ID space is exhausted, open a new connection instead of reusing old IDs.

Netty manages stream IDs in the protocol stack; applications generally do not pick random numbers for them.

### 4.1. Simplified State Machine

~~~mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> OPEN: HEADERS without END_STREAM
    IDLE --> HALF_CLOSED_LOCAL: Local HEADERS + END_STREAM
    IDLE --> HALF_CLOSED_REMOTE: Remote HEADERS + END_STREAM
    OPEN --> HALF_CLOSED_LOCAL: Local END_STREAM
    OPEN --> HALF_CLOSED_REMOTE: Remote END_STREAM
    HALF_CLOSED_LOCAL --> CLOSED: Remote END_STREAM
    HALF_CLOSED_REMOTE --> CLOSED: Local END_STREAM
    OPEN --> CLOSED: RST_STREAM
    HALF_CLOSED_LOCAL --> CLOSED: RST_STREAM
    HALF_CLOSED_REMOTE --> CLOSED: RST_STREAM
    CLOSED --> [*]
~~~

This is an educational version of the state machine; HTTP/2 also includes reserved states, extension cases, and exact rules about valid frames in each state.

### 4.2. Half-Closed Is Not TCP Half-Close

When a stream receives `END_STREAM` from the client, the **client's request-sending** side is done, yet the server can still send its response. That is half-closed at the **HTTP/2 stream** level, not closing the write half of the TCP socket.

Example of a bodyless GET request:

~~~text
Client -> HEADERS(stream=1, GET /ping, END_STREAM)
Stream #1: client side has finished sending request.
Server -> HEADERS(stream=1, :status=200)
Server -> DATA(stream=1, "pong", END_STREAM)
Stream #1: CLOSED
Parent TCP Channel: still OPEN, streams #3 and #5 can continue.
~~~

### 4.3. RST_STREAM and GOAWAY Differ

| Signal | Scope | Meaning |
|---|---|---|
| `RST_STREAM` | One stream | Resets/cancels a specific stream; other streams can continue |
| `GOAWAY` | Entire HTTP/2 connection | Stops accepting new streams per last-stream-ID/drain semantics |
| TCP Channel close | Entire connection | All remaining streams lose transport |

A business error on stream #7 does not necessarily require closing the entire HTTP/2 connection. If the error can be isolated, return an appropriate response status or reset that stream alone. Conversely, unrecoverable protocol framing/connection state corruption may require GOAWAY/close.

## 5. HTTP Messages Live Inside HEADERS and DATA

HTTP/2 still carries **HTTP semantics**: method, path, status, headers, and body. The primary difference is binary wire framing and compression.

### 5.1. Pseudo-Headers

An HTTP/2 request uses pseudo-headers such as:

~~~text
:method    = GET
:scheme    = https
:authority = example.com
:path      = /products
accept     = application/json
~~~

Response:

~~~text
:status       = 200
content-type  = application/json
content-length = 12
~~~

Pseudo-headers must obey HTTP/2 ordering, validity, and syntax rules. Header field names in HTTP/2 are lowercase; do not manually send an HTTP/1.1 wire start line like `GET /... HTTP/1.1`.

### 5.2. Do Not Arbitrarily Send HTTP/1.1 Connection-Specific Headers

HTTP/2 **forbids** HTTP/1.1 connection-specific header fields such as:

- `Connection`;
- `Keep-Alive`;
- `Proxy-Connection`;
- `Transfer-Encoding`;
- `Upgrade` (in ordinary HTTP/2 messages).

An exception for `TE` is the value `trailers` in permitted contexts. Other standard fields must conform to HTTP/2 rules.

Do not copy an HTTP/1.1 header set verbatim in an HTTP/2 client or reverse proxy. A `Connection: keep-alive` header is not how multiplexing is enabled.

### 5.3. Content-Length Does Not Terminate a Stream

HTTP/2 can include `content-length`, but **the message boundary is at END_STREAM**, not by seeing N bytes and immediately closing the stream. If `content-length` is present, the total DATA payload bytes of the body must match the declared value under HTTP semantics.

HTTP/2 does not use `Transfer-Encoding: chunked` to delimit bodies; DATA frames and END_STREAM handle this.

### 5.4. HPACK Is Connection-Scoped State

HTTP/2 uses HPACK to compress header blocks and can reuse the dynamic table within **a single connection**. Consequently, multiple HTTP requests on the same connection avoid repeating entire header names/values.

- Compression context is managed per connection, not as an independent encoder dictionary per stream;
- A header block still belongs to a specific stream;
- Header validation, header-list limits, and dynamic table size affect CPU/memory;
- Sensitive data should be evaluated for never-index/not entering the dynamic table when appropriate;
- Never pass raw HPACK bytes into an application business handler.

`Http2FrameCodec` and Netty's HTTP/2 codecs handle framing/HPACK details; the business layer should consume decoded headers rather than writing an HPACK parser from scratch.

## 6. Flow-Control Budgets: Stream Window and Connection Window

HTTP/2 has flow control for **DATA frames** to prevent a sender from transmitting too many body bytes when the receiver cannot keep up. Two window levels coexist:

~~~text
HTTP/2 parent TCP connection
  ├─ Connection receive window: e.g. 65,535 bytes initially
  ├─ Stream 1 receive window: e.g. 65,535 bytes initially
  └─ Stream 3 receive window: e.g. 65,535 bytes initially

When sending DATA(stream=1, 16 KiB):
  deduct credit from stream 1
  deduct credit from connection
  do not deduct credit from stream 3
~~~

The sender needs **sufficient credit in both stream and connection windows**. If a stream still has window space but the connection window is exhausted, it cannot continue sending DATA. Only when the receiver consumes data and replenishes credit with WINDOW_UPDATE per policy can the sender resume.

### 6.1. SETTINGS_INITIAL_WINDOW_SIZE Difference

A common initial HTTP/2 flow-control window is **65,535 bytes**. `SETTINGS_INITIAL_WINDOW_SIZE` changes the initial window applied to **streams**, not a simple knob to raise connection-level credit. The connection window is adjusted separately via WINDOW_UPDATE.

`SETTINGS_MAX_CONCURRENT_STREAMS` is a **concurrent stream quota**, not a byte count or TCP connection count.

### 6.2. DATA Is Flow-Controlled, HEADERS Are Not Controlled by the Same Mechanism

HTTP/2 flow control applies to DATA payload, not all header bytes under that same window. Therefore, setting a DATA window alone does not stop oversized-header or stream-flood attacks.

You must add:

- Max concurrent streams;
- Max header-list size and header decoder limits;
- Request-body limits;
- CPU budget for HPACK/header processing;
- Request deadlines and rate limits;
- Bounded business executor queues.

### 6.3. Netty Can Queue Outbound DATA Waiting for Window

When the flow-control window is small, the Netty HTTP/2 stack may not flush all DATA immediately to TCP. Do not generate unbounded `Http2DataFrame` objects or huge `ByteBuf` arrays just because `ctx.writeAndFlush` returns a Future.

Monitor:

- `streamChannel.isWritable()`;
- Parent Channel writability;
- Pending bytes/queued responses per stream and across the connection;
- Timeouts for slow-consumer streams;
- Bounded writes and cancellation.

Never call `sync()`/`await()` inside the EventLoop to wait for window or writable state.

### 6.4. Flow Control Is Not End-to-End Backpressure

HTTP/2 stream/connection windows control DATA sent over the protocol; they do not automatically bound:

- Deserialized/JSON object size;
- Database queries and worker pools;
- Application caches/queues;
- Requests received but not yet processed;
- Total HTTP/2 connections on the server;
- Retained TLS/native memory bytes.

**To prevent DoS:** combine flow control with admission control, max in-flight limits, max body limits, timeouts, and heap/direct memory budgets.

## 7. How Does Netty Represent the Parent Channel and Stream Channels?

Netty has two processing layers to understand clearly:

**Parent TCP/TLS Channel** receives bytes from the socket and hosts the HTTP/2 connection codec. It handles connection preface, SETTINGS, PING, GOAWAY, and dispatches frames.

**HTTP/2 child stream Channels** are created by `Http2MultiplexHandler` to represent streams. Each child stream Channel can have its own pipeline and handler state, but **is not a new TCP socket**.

~~~text
NioSocketChannel (parent, one TCP connection)
    ├── [SslHandler if HTTPS + ALPN h2]
    ├── Http2FrameCodec
    └── Http2MultiplexHandler
          ├── Http2StreamChannel #1
          │      └── GetOnlyStreamHandler
          ├── Http2StreamChannel #3
          │      └── GetOnlyStreamHandler
          └── Http2StreamChannel #5
                 └── GetOnlyStreamHandler
~~~

When a child stream closes/resets, the parent connection can keep running for other streams. Conversely, the parent Channel going inactive affects all child streams.

### 7.1. Two Common API Usage Styles

Netty lets you work with:

1. **Frame-level HTTP/2 handlers:** receive `Http2HeadersFrame`, `Http2DataFrame`, and `Http2ResetFrame`, understanding flags and lifecycle directly.
2. **Stream-to-HTTP-object adapter:** add `Http2StreamFrameToHttpObjectCodec` and, if needed, `HttpObjectAggregator` on the child stream Channel to work with `HttpRequest`/`HttpContent`/`FullHttpRequest`.

Do not mix models without knowing which handler transforms message types. `SimpleChannelInboundHandler<FullHttpRequest>` will not automatically read `Http2HeadersFrame` without the corresponding adapter.

### 7.2. The Parent Is Not Where Per-Stream Business State Belongs

If there is only a single `SimpleChannelInboundHandler<Http2Frame>` on the parent using a mutable `currentRequest` field, interleaved request streams will corrupt state. Keep state per stream or use a map keyed by stream ID with clear lifecycle and quotas.

`Http2MultiplexHandler` helps separate pipelines per stream, reducing the need to manage a large map manually in the application, but it does not absolve you of connection-wide quota responsibility.

## 8. Configuring a Netty Server with HTTP/2 Multiplexing

The example uses Netty 4.1.x and Java 11+, running **h2c prior knowledge on loopback** to focus on multiplexing. This is not an ordinary HTTP/1.1 server: clients must send a valid HTTP/2 connection preface and frames, not raw HTTP/1.1 GETs.

In production HTTPS, you must add `SslHandler` and ALPN, installing the HTTP/2 pipeline only after `h2` is negotiated.

~~~java
// H2MultiplexServer.java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2Settings;

public final class H2MultiplexServer {
    private static final int PORT = 8082;

    public static void main(String[] args)
            throws InterruptedException {

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        Channel listener = null;

        try {
            Http2Settings initialSettings = new Http2Settings()
                .maxConcurrentStreams(100L)
                .maxHeaderListSize(16 * 1024L)
                .initialWindowSize(65_535);

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel parent) {

                        parent.pipeline()
                            .addLast("h2FrameCodec",
                                Http2FrameCodecBuilder.forServer()
                                    .initialSettings(initialSettings)
                                    .build())
                            .addLast("h2Multiplexer",
                                new Http2MultiplexHandler(
                                    new ChannelInitializer<Channel>() {
                                        @Override
                                        protected void initChannel(
                                                Channel streamChannel) {
                                            // A dedicated handler instance
                                            // for each HTTP/2 stream.
                                            streamChannel.pipeline().addLast(
                                                "business",
                                                new GetOnlyStreamHandler());
                                        }
                                    }
                                ));
                    }
                });

            listener = bootstrap.bind("127.0.0.1", PORT)
                .sync().channel();

            System.out.println(
                "h2c prior-knowledge server: "
                    + listener.localAddress());

            // Main may wait; EventLoop callbacks must not sync/await.
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 8.1. Role of Each Handler

- `Http2FrameCodecBuilder.forServer().build()`: connection-level HTTP/2 frame processing, SETTINGS, and stream state per Netty stack.
- `Http2MultiplexHandler`: dispatches each stream's frames to its corresponding stream Channel.
- `GetOnlyStreamHandler`: handles request/response for **one** stream according to the application's chosen protocol.
- `NioEventLoopGroup`: executes asynchronous I/O for multiple TCP connections, not one thread per stream.
- `initialSettings.maxConcurrentStreams(100)`: advertises the server's receive concurrent-streams configuration; the application still needs to enforce quotas and handle actual load.

### 8.2. This Is Not an HTTP/1.1 Keep-Alive Handler

Do not add `HttpServerCodec` into the same pipeline after `Http2FrameCodec` expecting automatic conversion of HTTP/1.1 byte streams. HTTP/2 is a different wire protocol. To serve both HTTP/1.1 and HTTP/2, there must be an explicit negotiation/upgrade step that installs the **matching pipeline** for the outcome.

### 8.3. A Stream Channel Does Not Equal a New Socket

When the server receives HEADERS on streams #1 and #3, Netty creates/dispatches child stream Channels. No additional TCP accept or TLS handshake occurs per stream, though each stream still carries object/handler state and certain quotas.

### 8.4. Example ServerBootstrap Does Not Yet Implement Graceful GOAWAY

The code above only illustrates basic binding/pipeline setup and shutdown. Production should manage parent connections, emit GOAWAY while draining, wait for in-flight streams within a deadline, and then close parent Channels and EventLoopGroups. Do not treat closing the listening Channel as cleaning up all accepted connections.

## 9. Handling an HTTP/2 Stream: Request and Response

The handler below is intentionally simple: it accepts only GET where **request HEADERS already carry END_STREAM** (no body or trailers). GET with a body is possible in HTTP generally, but **not supported by this sample API**; therefore the handler resets such streams per application policy rather than claiming all GETs with a body violate the spec.

Paths:

- `/ping` → `200`, body `pong`;
- `/hello` → `200`, body `Xin chào HTTP/2`;
- `/empty` → `204`, response HEADERS with END_STREAM, no DATA;
- any other path → `404`.

~~~java
// GetOnlyStreamHandler.java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.DefaultHttp2DataFrame;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.DefaultHttp2ResetFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.handler.codec.http2.Http2StreamFrame;

import java.nio.charset.StandardCharsets;

public final class GetOnlyStreamHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    // State dedicated to one HTTP/2 stream Channel.
    private boolean seenHeaders;
    private boolean terminal;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Http2StreamFrame frame) {

        if (frame instanceof Http2HeadersFrame) {
            onHeaders(ctx, (Http2HeadersFrame) frame);
        } else if (frame instanceof Http2DataFrame) {
            // Demo only accepts GET requests without a body.
            reset(ctx);
        } else if (frame instanceof Http2ResetFrame) {
            // Peer canceled stream; clean up async work/leases if any.
            terminal = true;
        }
    }

    private void onHeaders(
            ChannelHandlerContext ctx, Http2HeadersFrame frame) {

        if (terminal || seenHeaders) {
            reset(ctx);
            return;
        }
        seenHeaders = true;

        Http2Headers headers = frame.headers();
        CharSequence method = headers.method();
        CharSequence path = headers.path();

        if (method == null || path == null) {
            reset(ctx);
            return;
        }

        if (!"GET".contentEquals(method) || !frame.isEndStream()) {
            // Sample API does not support request body/trailers.
            reset(ctx);
            return;
        }

        String endpoint = path.toString();

        terminal = true; // Received the complete request for this stream.
        switch (endpoint) {
            case "/ping":
                respond(ctx, "200", "pong");
                break;
            case "/hello":
                respond(ctx, "200", "Xin chào HTTP/2");
                break;
            case "/empty":
                Http2Headers empty = new DefaultHttp2Headers()
                    .status("204");
                ctx.writeAndFlush(
                    new DefaultHttp2HeadersFrame(empty, true))
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                break;
            default:
                respond(ctx, "404", "not-found");
                break;
        }
    }

    private void respond(
            ChannelHandlerContext ctx, String status, String text) {

        ByteBuf body =
            Unpooled.copiedBuffer(text, StandardCharsets.UTF_8);

        Http2Headers responseHeaders = new DefaultHttp2Headers()
            .status(status)
            .add("content-type", "text/plain; charset=utf-8")
            .add("content-length",
                Integer.toString(body.readableBytes()));

        // Response HEADERS without END_STREAM because DATA follows.
        ctx.write(new DefaultHttp2HeadersFrame(
            responseHeaders, false))
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // This DATA ends the server side of the stream.
        ctx.writeAndFlush(new DefaultHttp2DataFrame(body, true))
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // Outbound DATA frame has taken ownership of body.
        // Do not release body after writeAndFlush.
    }

    private void reset(ChannelHandlerContext ctx) {
        if (terminal) {
            return;
        }
        terminal = true;
        ctx.writeAndFlush(
            new DefaultHttp2ResetFrame(Http2Error.CANCEL))
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Production: controlled metrics/logs, clean up stream tasks.
        ctx.close(); // Closes child stream, not parent TCP socket.
    }
}
~~~

### 9.1. Path of a GET /ping Request

~~~text
Parent TCP Channel
  → Http2FrameCodec
      receives request HEADERS with stream ID=1
  → Http2MultiplexHandler
      dispatches into child Http2StreamChannel #1
  → GetOnlyStreamHandler
      HEADERS(method=GET,path=/ping,END_STREAM)
      → response HEADERS(:status=200, END_STREAM=false)
      → response DATA("pong", END_STREAM=true)
  → parent HTTP/2 codec writes frames with stream ID=1 onto TCP
~~~

A `/hello` request on stream #3 has its own handler state and can complete before or after `/ping` without forcing FIFO response ordering between the two streams.

### 9.2. Why Is There No Connection: close?

HTTP/2 uses `END_STREAM` to end a sending direction of a stream and uses `GOAWAY`/parent Channel close for connection lifecycle. Do not use HTTP/1.1-style `Connection: close` or `Connection: keep-alive` in HTTP/2 headers.

### 9.3. Why Can a Response Have Two Frames?

HEADERS carries HTTP metadata (e.g., status, content-type), while DATA carries the body. When the body is empty, HEADERS can carry END_STREAM itself. When the body has data, the final DATA frame needs END_STREAM so the receiver knows the body is complete.

### 9.4. Controlling ByteBuf Ownership

`Http2DataFrame` holds a reference-counted `ByteBuf`. The inbound handler extends `SimpleChannelInboundHandler<Http2StreamFrame>`, so accepted messages of that type are auto-released after the callback.

Outbound `new DefaultHttp2DataFrame(body, true)` takes the buffer handed over to the write pipeline; do not call `body.release()` after the write. If you write logic with an error branch between allocation and handoff, use `try/finally` to clean up an un-handed-off buffer.

### 9.5. The Demo Resets Only One Stream

If a stream sends DATA even though the demo only supports HEADERS+END_STREAM, the handler resets that stream per policy. Other streams can continue unless the parent connection suffers a protocol-level failure. This is a major advantage over a buggy handler closing the entire socket for all active requests.

## 10. HTTP/2 Client: Opening Multiple Streams on the Same Parent Channel

The client side also uses one parent `NioSocketChannel` with the HTTP/2 codec. Rather than sending requests FIFO on the parent Channel, the application opens a separate `Http2StreamChannel` for each request via `Http2StreamChannelBootstrap`.

~~~text
Bootstrap.connect() -> parent TCP Channel
    ├─ Http2FrameCodec.forClient()
    ├─ Http2MultiplexHandler
    └─ Http2StreamChannelBootstrap(parent)
           ├─ open() -> stream A -> GET /ping
           ├─ open() -> stream B -> GET /hello
           └─ open() -> stream C -> GET /empty
~~~

Streams are **multiplexed** onto the same parent connection; `open()` does not perform a TCP connect, TLS handshake, or allocate a new file descriptor per HTTP request.

### 10.1. Handler Receiving a Response for One Client Stream

The response handler below uses `SimpleChannelInboundHandler<Http2StreamFrame>`. It holds content for **one** stream, enforces an 8 KiB byte cap, and completes the Future only upon seeing END_STREAM. To keep the example short, it requires status 200; other statuses produce an exceptional result. Production APIs typically return an object with separate `status`, headers, body, and trailers.

~~~java
// H2ClientStreamReplyHandler.java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.handler.codec.http2.Http2StreamFrame;

import java.io.ByteArrayOutputStream;
import java.nio.channels.ClosedChannelException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;

public final class H2ClientStreamReplyHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    private static final int MAX_REPLY_BYTES = 8192;

    private final CompletableFuture<String> result;
    private final ByteArrayOutputStream body =
        new ByteArrayOutputStream();

    private boolean headersReceived;
    private int bytesReceived;

    public H2ClientStreamReplyHandler(
            CompletableFuture<String> result) {
        this.result = result;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Http2StreamFrame frame) {

        if (result.isDone()) {
            return;
        }

        if (frame instanceof Http2HeadersFrame) {
            Http2HeadersFrame headers =
                (Http2HeadersFrame) frame;

            if (!headersReceived) {
                headersReceived = true;

                CharSequence status = headers.headers().status();
                if (status == null || !"200".contentEquals(status)) {
                    result.completeExceptionally(
                        new IllegalStateException(
                            "Unexpected HTTP status: " + status));
                    ctx.close(); // Child stream only.
                    return;
                }
            }

            // May be trailer HEADERS carrying END_STREAM.
            if (headers.isEndStream()) {
                finish();
            }
            return;
        }

        if (frame instanceof Http2DataFrame) {
            if (!headersReceived) {
                result.completeExceptionally(
                    new IllegalStateException("DATA before headers"));
                ctx.close();
                return;
            }

            Http2DataFrame data = (Http2DataFrame) frame;
            ByteBuf payload = data.content();
            int n = payload.readableBytes();

            if (n > MAX_REPLY_BYTES - bytesReceived) {
                result.completeExceptionally(
                    new IllegalStateException("Response too large"));
                ctx.close();
                return;
            }

            // Copy bytes into bounded buffer because input DATA
            // will be auto-released by SimpleChannelInboundHandler.
            byte[] chunk = new byte[n];
            payload.getBytes(payload.readerIndex(), chunk);
            body.write(chunk, 0, chunk.length);
            bytesReceived += n;

            if (data.isEndStream()) {
                finish();
            }
            return;
        }

        if (frame instanceof Http2ResetFrame) {
            Http2ResetFrame reset = (Http2ResetFrame) frame;
            result.completeExceptionally(
                new IllegalStateException(
                    "RST_STREAM: " + reset.errorCode()));
        }
    }

    private void finish() {
        result.complete(new String(
            body.toByteArray(), StandardCharsets.UTF_8));
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        if (!result.isDone()) {
            result.completeExceptionally(
                new ClosedChannelException());
        }
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        result.completeExceptionally(cause);
        ctx.close();
    }
}
~~~

**Why not complete the Future on the first HEADERS?** Status 200 is only response metadata; the body can arrive across multiple DATA frames. Only upon seeing END_STREAM do we know an HTTP/2 response is complete. For empty response bodies, HEADERS can simultaneously carry END_STREAM.

### 10.2. Client Bootstrap and Two Parallel GET Requests

The following example talks to the **h2c prior knowledge** server in section 8; it will not run directly over HTTPS without TLS/ALPN configured.

~~~java
// H2MultiplexClient.java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamChannel;
import io.netty.handler.codec.http2.Http2StreamChannelBootstrap;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.Future;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class H2MultiplexClient {
    public static void main(String[] args) throws Exception {
        EventLoopGroup group = new NioEventLoopGroup(1);
        Channel parent = null;

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("h2frame",
                                Http2FrameCodecBuilder.forClient()
                                    .build())
                            .addLast("h2mux",
                                new Http2MultiplexHandler(
                                    new ChannelInitializer<Channel>() {
                                        @Override
                                        protected void initChannel(
                                                Channel child) {
                                            // Incoming server-initiated
                                            // streams: unused in demo.
                                            child.pipeline().addLast(
                                                new ChannelInboundHandlerAdapter() {
                                                    @Override
                                                    public void channelRead(
                                                            ChannelHandlerContext ctx,
                                                            Object msg) {
                                                        ReferenceCountUtil.release(msg);
                                                        ctx.close();
                                                    }
                                                });
                                        }
                                    }
                                ));
                    }
                });

            parent = bootstrap.connect("127.0.0.1", 8082)
                .sync().channel();

            // Same parent TCP connection, two separate streams.
            CompletableFuture<String> ping =
                get(parent, "/ping");
            CompletableFuture<String> hello =
                get(parent, "/hello");

            // Wait on main; never join/get inside EventLoop.
            CompletableFuture.allOf(ping, hello)
                .get(5, TimeUnit.SECONDS);

            System.out.println("ping=" + ping.getNow(null));
            System.out.println("hello=" + hello.getNow(null));
        } finally {
            if (parent != null) {
                parent.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static CompletableFuture<String> get(
            Channel parent, String path) {

        CompletableFuture<String> result =
            new CompletableFuture<>();

        Http2StreamChannelBootstrap streams =
            new Http2StreamChannelBootstrap(parent)
                .handler(new H2ClientStreamReplyHandler(result));

        Future<Http2StreamChannel> opened = streams.open();
        opened.addListener(future -> {
            if (!future.isSuccess()) {
                result.completeExceptionally(future.cause());
                return;
            }

            Http2StreamChannel stream =
                (Http2StreamChannel) future.getNow();

            Http2Headers headers = new DefaultHttp2Headers()
                .method("GET")
                .scheme("http")  // h2c prior knowledge in example.
                .authority("127.0.0.1:8082")
                .path(path);

            stream.writeAndFlush(
                new DefaultHttp2HeadersFrame(headers, true))
                .addListener((ChannelFutureListener) write -> {
                    if (!write.isSuccess()) {
                        result.completeExceptionally(write.cause());
                    }
                });
        });

        return result;
    }
}
~~~

### 10.3. Why Doesn't the Client Need a Custom Request ID in This Example?

Each `get(...)` opens an `Http2StreamChannel` with its own response handler/Future. The HTTP/2 codec uses the stream ID to dispatch HEADERS/DATA to the right child Channel. The application layer may add a tracing ID or idempotency key, but does not need to invent a correlation ID just to distinguish two response frame streams on the same connection.

If the server sends stream #3's response before stream #1's, the `CompletableFuture` attached to #3 completes first; #1's Future will not receive the wrong bytes.

### 10.4. A New Stream Does Not Guarantee Server Acceptance

The peer may limit `SETTINGS_MAX_CONCURRENT_STREAMS`, the server may be draining/GOAWAY, or connection flow-control/backpressure may be saturated. `open()`, write, and response Futures need error handling, timeouts, and retry policies. Do not open hundreds of thousands of unbounded stream Channels just because no new TCP socket is created.

In the example, `CompletableFuture.cancel()` **does not automatically emit `RST_STREAM`** or stop receiving DATA on the child stream. Production APIs should tie deadlines/cancellation to the specific `Http2StreamChannel`, schedule close/reset onto the EventLoop, clean up body buffers and application work, and distinguish "the client stopped waiting" from "the server already executed side effects."

### 10.5. Do Not Block the EventLoop via CompletableFuture Callbacks

`result.complete(...)` is called inside the inbound handler on the stream EventLoop. User callbacks registered with non-async `thenApply`/`whenComplete` can execute directly on that thread.

~~~java
get(parent, "/ping").whenCompleteAsync(
    (response, failure) -> {
        // Application callback has its own executor, not blocking Netty I/O.
        handleCompletion(response, failure);
    },
    boundedApplicationExecutor
);
~~~

`handleCompletion` and `boundedApplicationExecutor` represent application logic that must be declared separately. The executor must have a bounded queue and rejection handling; do not replace EventLoop blocking with an unbounded thread pool.

## 11. EmbeddedChannel Testing of a Single Stream Handler

`EmbeddedChannel` can test inbound/outbound `Http2StreamFrame` without opening a real TCP socket. When constructing `EmbeddedChannel(new GetOnlyStreamHandler())`, we are **testing only the business frame handler of one stream**, not fully simulating `Http2FrameCodec`, connection preface, HPACK, or the Netty multiplexer.

### 11.1. Testing HEADERS Request Into HEADERS + DATA Response

~~~java
// GetOnlyStreamHandlerTest.java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class GetOnlyStreamHandlerTest {
    private static Http2HeadersFrame get(String path) {
        Http2Headers request = new DefaultHttp2Headers()
            .method("GET")
            .scheme("http")
            .authority("localhost:8082")
            .path(path);
        return new DefaultHttp2HeadersFrame(request, true);
    }

    @Test
    void getPingWritesHeadersThenEndStreamData() {
        EmbeddedChannel stream =
            new EmbeddedChannel(new GetOnlyStreamHandler());

        try {
            stream.writeInbound(get("/ping"));

            Http2HeadersFrame headers = stream.readOutbound();
            Http2DataFrame data = stream.readOutbound();

            assertNotNull(headers);
            assertNotNull(data);

            try {
                assertEquals("200",
                    headers.headers().status().toString());
                assertFalse(headers.isEndStream());
                assertEquals("4",
                    headers.headers().get("content-length").toString());

                assertTrue(data.isEndStream());
                assertEquals("pong", data.content().toString(
                    StandardCharsets.UTF_8));
            } finally {
                ReferenceCountUtil.release(headers);
                ReferenceCountUtil.release(data);
            }

            assertNull(stream.readOutbound());
        } finally {
            stream.finishAndReleaseAll();
        }
    }

    @Test
    void emptyResponseCanEndOnHeaders() {
        EmbeddedChannel stream =
            new EmbeddedChannel(new GetOnlyStreamHandler());

        try {
            stream.writeInbound(get("/empty"));

            Http2HeadersFrame headers = stream.readOutbound();
            assertNotNull(headers);
            try {
                assertEquals("204",
                    headers.headers().status().toString());
                assertTrue(headers.isEndStream());
            } finally {
                ReferenceCountUtil.release(headers);
            }

            // No DATA frame for this empty response.
            assertNull(stream.readOutbound());
        } finally {
            stream.finishAndReleaseAll();
        }
    }

    @Test
    void unsupportedBodyResetsOnlyThisStream() {
        EmbeddedChannel stream =
            new EmbeddedChannel(new GetOnlyStreamHandler());

        try {
            Http2Headers request = new DefaultHttp2Headers()
                .method("GET").scheme("http")
                .authority("localhost:8082").path("/ping");

            // Without END_STREAM: demo policy rejects requests with body.
            stream.writeInbound(
                new DefaultHttp2HeadersFrame(request, false));

            Http2ResetFrame reset = stream.readOutbound();
            assertNotNull(reset);
            try {
                assertEquals(
                    io.netty.handler.codec.http2.Http2Error.CANCEL.code(),
                    reset.errorCode());
            } finally {
                ReferenceCountUtil.release(reset);
            }
        } finally {
            stream.finishAndReleaseAll();
        }
    }
}
~~~

### 11.2. Testing Two Streams with Independent State

Because `GetOnlyStreamHandler` is a per-stream handler, we build two separate `EmbeddedChannel` instances:

~~~java
@Test
void handlersForDifferentStreamsDoNotShareState() {
    EmbeddedChannel slow =
        new EmbeddedChannel(new GetOnlyStreamHandler());
    EmbeddedChannel fast =
        new EmbeddedChannel(new GetOnlyStreamHandler());

    try {
        fast.writeInbound(get("/ping"));
        slow.writeInbound(get("/hello"));

        Http2HeadersFrame hFast = fast.readOutbound();
        Http2DataFrame dFast = fast.readOutbound();
        Http2HeadersFrame hSlow = slow.readOutbound();
        Http2DataFrame dSlow = slow.readOutbound();

        try {
            assertNotNull(hFast);
            assertNotNull(dFast);
            assertNotNull(hSlow);
            assertNotNull(dSlow);

            assertEquals("pong", dFast.content().toString(
                StandardCharsets.UTF_8));
            assertEquals("Xin chào HTTP/2",
                dSlow.content().toString(StandardCharsets.UTF_8));
        } finally {
            ReferenceCountUtil.release(hFast);
            ReferenceCountUtil.release(dFast);
            ReferenceCountUtil.release(hSlow);
            ReferenceCountUtil.release(dSlow);
        }
    } finally {
        slow.finishAndReleaseAll();
        fast.finishAndReleaseAll();
    }
}
~~~

Place this method **inside the same `GetOnlyStreamHandlerTest` class** to use the `get(...)` helper. It verifies that handler state does not bleed between two stream-like channels. It does **not** prove Netty multiplexes frames on the wire; that requires an integration test with a real parent HTTP/2 connection.

### 11.3. Testing Response Split Across Multiple DATA Frames

~~~java
// Place inside H2ClientStreamReplyHandlerTest
@Test
void clientCompletesOnlyOnEndStream() {
    CompletableFuture<String> result = new CompletableFuture<>();
    EmbeddedChannel stream =
        new EmbeddedChannel(new H2ClientStreamReplyHandler(result));

    try {
        stream.writeInbound(new DefaultHttp2HeadersFrame(
            new DefaultHttp2Headers().status("200"), false));

        stream.writeInbound(new DefaultHttp2DataFrame(
            Unpooled.copiedBuffer("part-", StandardCharsets.UTF_8),
            false));

        assertFalse(result.isDone());

        stream.writeInbound(new DefaultHttp2DataFrame(
            Unpooled.copiedBuffer("two", StandardCharsets.UTF_8),
            true));

        assertEquals("part-two", result.join());
    } finally {
        stream.finishAndReleaseAll();
    }
}
~~~

Required imports for the additional test: `io.netty.buffer.Unpooled`, `io.netty.channel.embedded.EmbeddedChannel`, `io.netty.handler.codec.http2.*`, `java.util.concurrent.CompletableFuture`, `java.nio.charset.StandardCharsets`, and JUnit 5. Do not use `Thread.sleep` to wait for stream completion.

### 11.4. Testing RST_STREAM Fails Only Its Stream Future

~~~java
@Test
void resetFailsOnlyItsOwnFuture() {
    CompletableFuture<String> result = new CompletableFuture<>();
    EmbeddedChannel stream =
        new EmbeddedChannel(new H2ClientStreamReplyHandler(result));

    try {
        stream.writeInbound(new DefaultHttp2ResetFrame(
            Http2Error.CANCEL));

        assertTrue(result.isCompletedExceptionally());
    } finally {
        stream.finishAndReleaseAll();
    }
}
~~~

This test checks the client handler; it does **not** prove the parent Channel remains active because `EmbeddedChannel` has no real parent HTTP/2 codec/multiplexer. Verify reset scope via an integration test on a single TCP connection with multiple open streams.

### 11.5. Testing Oversized Body Rejection Before Unbounded Allocation

~~~java
@Test
void clientRejectsBodyBeyondConfiguredLimit() {
    CompletableFuture<String> result = new CompletableFuture<>();
    EmbeddedChannel stream =
        new EmbeddedChannel(new H2ClientStreamReplyHandler(result));

    try {
        stream.writeInbound(new DefaultHttp2HeadersFrame(
            new DefaultHttp2Headers().status("200"), false));

        stream.writeInbound(new DefaultHttp2DataFrame(
            Unpooled.buffer(8193).writeZero(8193), true));

        assertTrue(result.isCompletedExceptionally());
        assertFalse(stream.isActive());
    } finally {
        stream.finishAndReleaseAll();
    }
}
~~~

Do not check only `Http2DataFrame.isEndStream()`: the client must cap **cumulative bytes** across multiple DATA frames to avoid small individual frames adding up to an unbounded body.

### 11.6. Test Coverage Matrix

| Test | EmbeddedChannel child handler | Parent HTTP/2 integration |
|---|---|---|
| HEADERS/END_STREAM and DATA/END_STREAM | Yes | Yes |
| Body bytes/UTF-8, status, and parser | Yes | Yes |
| Per-stream handler state | Yes (simulated independently) | Yes |
| Two streams on same TCP socket | No | **Required** |
| SETTINGS and stream ID assignment | Incomplete | **Required** |
| HPACK header decoding over wire | No | Yes |
| Flow-control window exhaustion | Incomplete | **Required** |
| RST_STREAM does not close parent | Incomplete | **Required** |
| GOAWAY and retry semantics | No | **Required** |
| TLS/ALPN negotiation | No | **Required** |

## 12. Creating HTTP Requests/Responses Without Raw Frames

If the application prefers working primarily with `HttpRequest`/`FullHttpRequest` and `FullHttpResponse`, Netty provides the `Http2StreamFrameToHttpObjectCodec` adapter. Place the adapter **inside the child stream pipeline**, not directly like an `HttpServerCodec` before the connection multiplexer.

Optional example:

~~~java
new Http2MultiplexHandler(
    new ChannelInitializer<Channel>() {
        @Override
        protected void initChannel(Channel child) {
            child.pipeline()
                .addLast(new Http2StreamFrameToHttpObjectCodec(true))
                .addLast(new HttpObjectAggregator(64 * 1024))
                .addLast(new SimpleChannelInboundHandler<FullHttpRequest>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx,
                            FullHttpRequest req) {
                        // req belongs to ONE stream Channel.
                        // Process/write response per HTTP semantics.
                    }
                });
        }
    }
);
~~~

This snippet illustrates handler order and requires the corresponding Netty imports; the business handler needs completion to produce `FullHttpResponse`, timeouts, max body, and cleanup.

### 12.1. When to Use the Adapter?

- Choose the frame-level API when you need visibility/control over streaming `Http2DataFrame`, END_STREAM, per-stream flow, and resets.
- Choose `Http2StreamFrameToHttpObjectCodec` when reusing handlers written for `HttpObject`.
- Use `HttpObjectAggregator` only for small bodies with an appropriate max; aggregating large bodies across many streams simultaneously can consume excessive heap/direct memory.

An HTTP/2 server typically has many in-flight streams, so a **per-stream** aggregate limit is insufficient without a **per-connection/global** quota.

### 12.2. An HTTP/2 Stream Is Not Equivalent to an Independent HTTP/1.1 Socket

Child stream Channels in Netty have their own pipeline and write events, yet still share the parent TCP Channel. An `Http2StreamChannel` may not have the same socket options or remoteAddress semantics as a `SocketChannel`. Do not configure `SO_KEEPALIVE` on a child stream as though each stream had its own TCP socket.

## 13. Error Table: STREAM_ERROR vs CONNECTION_ERROR

| Scenario | Typically appropriate scope | Behavior |
|---|---|---|
| One stream's request is business-invalid | One stream | HTTP status 4xx/5xx and END_STREAM |
| Client cancels one request | One stream | `RST_STREAM`/cancel stream task |
| One stream exceeds body/quota limit | One stream, if isolatable | Return error/reset stream, keep parent if protocol allows |
| Corrupted HPACK/connection framing | Connection | Protocol/connection error, possibly GOAWAY/close |
| Server wants to stop accepting new streams | Connection | `GOAWAY` + drain |
| TCP socket is reset | Connection | All streams are affected |
| Connection-level flow-control protocol violation | Connection | Handle connection error |
| One request business timeout | One stream | Timeout Future, cancel task/reset if appropriate |
| Invalid stream ID reuse | Connection/protocol | Netty HTTP/2 stack handles violation |

**Key point:** `ctx.close()` on a child stream Channel is not the same as `parentChannel.close()`. When writing exception handlers, classify the error scope before deciding what to close.

### 13.1. Does RST_STREAM Cancel Business Side Effects?

No. An HTTP/2 `RST_STREAM` notifies that one side no longer wishes to continue the stream; it does **not** automatically roll back transactions or stop an already-committed database operation.

You need cancellation tokens/deadlines and idempotency semantics at the business layer. If a POST request has already executed side effects before the response stream is reset, the client cannot assume "the server never processed it."

### 13.2. Return an Error Response or Reset?

If the request has already been decoded and a valid response can still be sent, it is usually better to return an HTTP status (e.g., 400, 413, 500) followed by END_STREAM.

If the stream is in an invalid state, cannot be parsed safely further, or the peer actively canceled, `RST_STREAM` can be appropriate. Do not turn every business validation failure into a protocol reset if the API contract expects an HTTP error status.

## 14. GOAWAY: Draining a Connection While Keeping Running Streams Alive

`GOAWAY` is a connection-level frame announcing that one side will not process additional new streams beyond the declared scope. It carries a **last stream ID** and an error code.

~~~text
Connection currently has:
  Stream 1: finished
  Stream 3: in-flight
  Stream 5: in-flight
  Stream 7: client intends to open next

Server decides to drain:
  GOAWAY(lastStreamId = 5, ...)
      ↓
  Client stops opening new streams on old connection
  Permitted streams continue draining per protocol/policy
  Client creates new connection for new requests
~~~

### 14.1. Last Stream ID Is Not an ACK for Every Business Operation

A GOAWAY last-stream-ID indicates the range of streams the peer **may have processed**. Streams with IDs greater than last-stream-ID are declared **unprocessed** under the peer's GOAWAY semantics, yet the client must still apply proper retry policies, deadlines, and identity.

For stream IDs less than or equal to last-stream-ID without a final response, the outcome may be **uncertain** when the connection closes. Do not retry a non-idempotent payment/transfer solely because GOAWAY arrived.

### 14.2. HTTP/2 Server Shutdown

Sound sequence:

1. Put the server into draining mode and stop accepting new connections.
2. Send GOAWAY on parent connections per HTTP/2 graceful shutdown semantics.
3. Do not admit new streams per policy.
4. Wait for in-flight streams within a finite deadline, applying per-stream cancellation when needed.
5. Close parent Channels after draining or when the deadline expires.
6. Clean up child stream state, timers, `ByteBuf`, and application leases.
7. Shut down EventLoopGroups and business executors.

Netty provides HTTP/2 connection handlers/APIs to help send GOAWAY, though details of sending GOAWAY and choosing last-stream-ID depend on the Netty abstraction in use; do not send a `DefaultHttp2GoAwayFrame` with an arbitrary value and consider that a complete graceful shutdown.

### 14.3. Connection Pools Must React to GOAWAY

When a parent connection receives GOAWAY, the client pool must not continue opening new streams on it. The pool may keep the draining connection for already-accepted streams and close it after they finish. New requests must be routed to another healthy connection.

## 15. TLS, ALPN, and h2c

### 15.1. HTTPS + HTTP/2 via ALPN

With modern HTTPS, client and server use TLS ALPN to negotiate the `h2` protocol. The pipeline should install HTTP/2 codecs only after negotiation succeeds.

~~~text
TCP connection
  → SslHandler (TLS handshake + ALPN)
      ├── selected "h2"
      │     → Http2FrameCodec + Http2MultiplexHandler
      └── selected "http/1.1"
            → HttpServerCodec + HTTP/1.1 handlers
~~~

Netty supports `ApplicationProtocolNegotiationHandler` and `ApplicationProtocolNames.HTTP_2`/`HTTP_1_1`. When `h2` is selected, both client and server must follow HTTP/2 connection preface, SETTINGS, and frame semantics.

Do not create an `SslHandler` inside each child `Http2StreamChannel`; TLS sits on the **parent TCP Channel**, encrypting all streams together.

### 15.2. h2c Is Not HTTPS

`h2c` is HTTP/2 without TLS, started either via prior knowledge or via HTTP/1.1 Upgrade depending on deployment design. The server and client examples in sections 8/10 use **h2c prior knowledge on loopback**.

Do not mix HTTP/1.1 Upgrade and h2c prior-knowledge flows when configuring `Http2FrameCodec`. A pure HTTP/1.1 endpoint receiving a binary HTTP/2 preface will not understand it as a normal GET.

### 15.3. Security Cannot Be Inferred from Using HTTP/2

HTTP/2 framing/HPACK does not replace TLS, authentication, or authorization. You must authenticate clients/users, limit headers/bodies, validate origin/authority, and avoid forwarding connection-specific headers through gateways.

HTTP/2 has characteristic DoS vectors such as rapid stream open/reset, oversized header blocks, flow-control abuse, and stream concurrency exhaustion. Set quotas and monitor both parent and child streams.

## 16. Limits to Monitor When Multiplexing

An HTTP/2 connection can have 100 active streams, each with its own body buffer, handler state, and business request. "One socket" does not mean "little memory."

| Resource | Example limit | Where applied |
|---|---|---|
| Concurrent active streams | 100 | Connection settings + admission |
| Request header list | 16 KiB | Appropriate HTTP/2 decoder/SETTINGS |
| Request body per stream | 64 KiB | Streaming parser or bounded aggregator |
| In-flight business tasks per connection | 100 or fewer | Application admission |
| Global business tasks | Per CPU/DB pool capacity | Bounded executor/semaphore |
| Total pending body bytes per parent | Per memory budget | Connection-level quotas |
| Outbound pending bytes | Watermarks + bounded queues | Child + parent |
| Stream timeout | Per endpoint | Per-stream deadlines |
| Connection idle timeout | Per workload | Parent lifecycle |
| Max connections | Per FD/memory budget | Server admission |
| HPACK dynamic table | Per decoder settings/budget | Connection-level header processing |

All numbers are illustrative and must be tuned to RAM, CPU, request mix, TLS buffers, latency, and concurrent connection counts.

### 16.1. A Rough Budget Calculation

Suppose there are 1,000 HTTP/2 connections, each holding 100 streams with 64 KiB body buffers:

~~~text
1,000 connections × 100 streams × 64 KiB
  = 6,400,000 KiB ≈ 6.1 GiB
~~~

That covers body buffers alone, excluding metadata, HPACK, TLS, pending outbound writes, and object overhead. In practice not every stream holds the maximum buffer simultaneously, yet the calculation shows why **per-stream caps do not replace global caps**.

### 16.2. HEADERS Floods Are Not Fully Stopped by DATA Flow Control

A peer can send many streams with complex HEADERS without sending many DATA bytes. Therefore you must limit stream creation rate, header size, stream count, HPACK processing, and request completion time.

### 16.3. Do Not Block the EventLoop When One Stream Is Slow

Netty may run callbacks for multiple streams on the same parent EventLoop. Running `Thread.sleep`, synchronous JDBC, or `Future.join()` in a stream handler stalls other streams on the connection despite protocol multiplexing.

When offloading business work, use a bounded executor, maintain per-stream deadlines/cancellation, and return to the stream Channel's EventLoop before writing the response when state/ordering must be preserved.

## 17. Observability and Troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| Stream #3 receives #1's body | Handler holds shared state/wrong routing | Per-stream handler/ID mapping |
| Fast response still waits behind slow response | Blocked EventLoop, TCP loss, exhausted connection flow window | Distinguish HTTP HOL and TCP HOL |
| Hundreds of streams but only one responds | Flow-control blocked, full business queue | WINDOW_UPDATE, writable state, task latency |
| Client sends `Connection: keep-alive` and gets rejected | Invalid HTTP/1.1 header in HTTP/2 | Do not forward hop-by-hop headers |
| `DATA before HEADERS` | Broken parser/state machine | HTTP/2 stream frame validation |
| Stream reset drops entire connection | Exception handler mistakenly closes parent | Distinguish stream vs connection errors |
| GOAWAY causes retries with duplicate side effects | Non-idempotent retry | Check last-stream-ID, idempotency key |
| Heap/direct memory grows with stream count | Unbounded aggregation/queues | Per-stream, per-parent, global budgets |
| `IllegalReferenceCountException` | DATA frame/ByteBuf used after auto-release | Retain/copy and release by proper owner |
| Frame errors after HTTP/1.1 TLS handshake | ALPN h2 not negotiated | Proper SslHandler + ALPN |
| HTTP/2 client fails to connect to h2c server | Mismatched prior-knowledge/upgrade protocol | Compare wire startup modes |
| Headers rejected despite small payload | Header list size/HPACK limit | Decoder settings, header validation |
| Client `open()` succeeds but DATA sends slowly | Peer/connection windows, writability | Flow control and outbound queue |
| Frequent reconnects despite successful streams | Overly aggressive GOAWAY/idle policy | Connection metrics and drain |
| Thread count spikes with stream count | Creating pools/threads per stream | Shared EventLoop + bounded executor |

### 17.1. Useful Metrics

- Active parent HTTP/2 connections;
- Active streams per connection;
- Stream opens/sec, completed/sec, resets/sec;
- Request latency p50/p95/p99 per route;
- Stream timeouts and RST_STREAM error codes;
- GOAWAY reasons and drain duration;
- Connection/stream WINDOW_UPDATE, stalls;
- Pending outbound bytes and non-writable duration;
- Header decode errors and header-list limit violations;
- EventLoop task latency, business queue depth;
- Network-level TCP retransmissions/packet loss when investigating transport HOL.

Do not attach raw stream IDs, request IDs, full paths containing identifiers, or peer IPs as unbounded-cardinality metric labels.

## 18. Comparing HTTP/1.1 Keep-Alive, HTTP/2, and HTTP/3

| Feature | HTTP/1.1 keep-alive | HTTP/2 multiplexing | HTTP/3 |
|---|---|---|---|
| Typical transport | TCP (+ TLS for HTTPS) | TCP (+ TLS/ALPN for HTTPS) | QUIC over UDP |
| Multiple requests per connection | Yes | Yes | Yes |
| Multiple parallel streams with IDs | No at wire protocol level | Yes | Yes |
| Response order on a connection | Must follow request order in pipelining | Responses on different streams can finish out of order | Independent streams per QUIC |
| Framing | HTTP/1.1 text/chunked/length | Binary HTTP/2 HEADERS/DATA/END_STREAM | HTTP/3 frame protocol over QUIC streams |
| Header compression | No HPACK | HPACK | QPACK |
| Stream-level flow control | None in HTTP/1.1 | Yes, alongside connection window | Yes via QUIC |
| Transport HOL from TCP loss | Yes | Yes | Does not force all QUIC streams to wait on the same lost packet |
| Closing one request | Often tied to response order/connection | RST_STREAM can affect only one stream | Reset individual QUIC stream |
| Connection drain | HTTP/1.1 close/idle | GOAWAY | HTTP/3 GOAWAY per protocol |

Do not assume every system should migrate to HTTP/2 merely because multiplexing exists. Compatibility with proxies, TLS, downstreams, latency, and real-world load behavior still must be measured and tested.

## 19. Practice Exercises

### Exercise 1 — Interleave Two Streams

Draw the frame sequence for slow request A on stream #1 and fast request B on stream #3. Let B finish before A. Explain why bytes from the two streams do not mix despite sharing a TCP connection.

### Exercise 2 — Distinguish HOL

Describe HTTP/1.1 pipelining HOL and TCP transport HOL. Why does HTTP/2 mitigate the first while not eliminating the second?

### Exercise 3 — END_HEADERS vs END_STREAM

HEADERS on stream #5 has END_HEADERS but not END_STREAM. May the server assume the request body is complete? If subsequent DATA frames arrive and the final frame sets END_STREAM, what should the handler do?

### Exercise 4 — Parent/Child Channel

Write a Netty server pipeline `Http2FrameCodecBuilder.forServer()` + `Http2MultiplexHandler`; create a separate business handler per `Http2StreamChannel`. Explain why a stream does not create a TCP socket.

### Exercise 5 — Counting Content-Length

The server returns response body `Xin chào HTTP/2` via DATA. Compute `content-length` in UTF-8 bytes, not Java UTF-16 code units. Why is END_STREAM still required?

### Exercise 6 — Two-Level Flow Control

Suppose stream #1 has 32 KiB credit left while the connection has 8 KiB left; stream #3 has 16 KiB. Can 12 KiB of DATA be sent immediately for #1? Analyze WINDOW_UPDATE at connection and stream levels.

### Exercise 7 — RST_STREAM vs GOAWAY

The client cancels stream #5 while stream #1 is active. Compare `RST_STREAM`, `GOAWAY`, and closing the parent Channel. Which scenarios still allow #1 to finish?

### Exercise 8 — Stream Body Limit

Design a parser receiving 10 DATA frames of 8 KiB each, with a maximum total request body of 64 KiB. Where do you place the limit? How do you clean up buffers on overflow?

### Exercise 9 — EmbeddedChannel

Write tests for HEADERS GET /ping END_STREAM → response HEADERS 200 then DATA `pong` with END_STREAM; test 204 without body and body-carrying requests being reset per policy.

### Exercise 10 — Client Opening Multiple Streams

From a single parent Channel, open two client `Http2StreamChannel` instances and attach two Futures. Have the second stream's response finish first. Prove neither Future receives the wrong body.

### Exercise 11 — GOAWAY and Retry

The server sends GOAWAY last-stream-ID=5 while the client has opened #1, #3, #5, #7. Analyze which streams might have been processed and how to retry with/without an idempotency key.

### Exercise 12 — TLS ALPN

Draw a pipeline for a server supporting HTTPS HTTP/2 and HTTP/1.1. When ALPN chooses `h2`, which codecs are installed? Why must `HttpServerCodec` and `Http2FrameCodec` never parse the same byte stream together?

### Exercise 13 — Server-Wide Quotas

A server has 2,000 HTTP/2 connections with up to 100 streams each. Propose global in-flight task caps, body memory budgets, header caps, and timeouts to prevent unbounded resource growth.

### Exercise 14 — Header Compression

Explain the connection-wide HPACK dynamic table and why business parsers need not read compressed bytes directly. Propose header-list size controls and ways to protect sensitive headers under compression.

## 20. Pre-Deployment Checklist for HTTP/2 Multiplexing

- [ ] Distinguish parent TCP/TLS connection, logical stream, and binary frame.
- [ ] Know how stream IDs are assigned/incremented and never reused on the same connection.
- [ ] Do not correlate responses using a shared FIFO when HTTP/2 streams can finish out of order.
- [ ] Distinguish `END_HEADERS` and `END_STREAM`; finalize bodies at the right time.
- [ ] HEADERS/DATA of each stream are routed by the correct stream ID.
- [ ] Keep request/response state per stream; no connection-wide mutable `currentRequest`.
- [ ] Use `Http2FrameCodec` and `Http2MultiplexHandler` in proper parent pipeline order.
- [ ] Stream handlers receive `Http2StreamFrame` or sit behind `Http2StreamFrameToHttpObjectCodec` before HTTP object handlers.
- [ ] Do not treat each `Http2StreamChannel` as an independent TCP socket.
- [ ] Do not send HTTP/1.1 hop-by-hop headers like `Connection: keep-alive` in HTTP/2.
- [ ] Responses carry pseudo-header `:status` and end with END_STREAM.
- [ ] If sending `content-length`, ensure it matches actual DATA body bytes.
- [ ] Understand HPACK and set header-list/dynamic-table limits.
- [ ] Understand DATA flow control per stream **and** connection, and WINDOW_UPDATE.
- [ ] Configure `SETTINGS_MAX_CONCURRENT_STREAMS` and application admission limits.
- [ ] Enforce max body, max header, max pending outbound bytes, and per-stream timeouts.
- [ ] Never block the EventLoop or wait on Futures via sync/join inside handlers.
- [ ] Distinguish `RST_STREAM` from `GOAWAY`/parent close; stream errors must not automatically kill all streams.
- [ ] Have cancellation/idempotency semantics for business operations.
- [ ] Connection pool stops opening new streams after GOAWAY and handles draining.
- [ ] HTTPS negotiates `h2` via TLS ALPN; h2c prior knowledge must be configured explicitly.
- [ ] `Http2DataFrame`/`ByteBuf` are released with proper ownership, especially under async/cancel/error paths.
- [ ] `EmbeddedChannel` tests stream handlers, flags, body limits, and RST_STREAM.
- [ ] Integration tests against a real parent connection with 2+ streams, HPACK, flow control, GOAWAY, and TLS.
- [ ] Metrics for stream latency/concurrency/resets and parent connection stalls; never label by raw stream ID.

**Conclusion:** HTTP/2 multiplexes multiple **logical streams** over **a single TCP/TLS connection** using frames tagged with stream IDs. Consequently, a fast stream's response can finish before a slow stream's without mixing bytes; streams are independent in request state and lifecycle yet **still share** the TCP transport, HPACK, connection flow-control window, and memory/CPU budgets. In Netty, `Http2FrameCodec` handles the connection level, `Http2MultiplexHandler` dispatches frames into `Http2StreamChannel`s, and business handlers process individual streams ending with END_STREAM. Understanding stream/connection boundaries, flow control, `RST_STREAM`, `GOAWAY`, ALPN, and `ByteBuf` ownership is essential so multiplexing boosts concurrency without turning one TCP connection into a bottleneck or resource risk.
