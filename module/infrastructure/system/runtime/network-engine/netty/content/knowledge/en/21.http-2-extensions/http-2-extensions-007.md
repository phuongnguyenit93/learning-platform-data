# Concurrent Stream Limits and Stream Lifecycle

In the **`RUNTIME_NETWORK_ENGINE_NETTY`** module, we build asynchronous network clients/servers with Netty; understand `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; and practice managing `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing without blocking the event loop. In the **HTTP/2 and Extensions** chapter, this lesson focuses on two tightly coupled questions: **how many concurrent streams are allowed on one HTTP/2 connection** and **how each stream transitions through states from open to close**.

HTTP/2 lets multiple requests/responses share a single TCP connection by tagging HTTP/2 frames with individual **stream IDs**. That overcomes HTTP/1.1's requirement to serialize responses in order on a connection, yet **does not make resources infinite**. Each stream carries state, headers, a flow-control window, timers, request context, and potentially retained ByteBufs or worker tasks. The server must advertise a concurrent stream limit to the peer, the client must respect that advertised limit, and both sides must clean up state cleanly when a stream closes normally, resets, expires, or the connection receives GOAWAY.

**Core principle:** `SETTINGS_MAX_CONCURRENT_STREAMS` limits the number of **peer-initiated streams currently active under HTTP/2**; it does not limit queued requests in the application, data size, TCP connection count, or total memory. You must combine stream lifecycle management with admission control, HTTP/2 flow control, deadlines, bounded work, and graceful shutdown.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish TCP connection, HTTP/2 stream, and HTTP/2 frame; describe HTTP/2 multiplexing.
2. State stream ID usage, stream initiation rights, monotonic progression, and the non-reuse rule.
3. Explain the `idle`, `reserved`, `open`, `half-closed`, and `closed` states.
4. Recognize state transitions via HEADERS, DATA, END_STREAM, RST_STREAM, and PUSH_PROMISE.
5. Distinguish **one-way END_STREAM** from **full stream closure**.
6. Understand `SETTINGS_MAX_CONCURRENT_STREAMS`: limit directionality, receiving SETTINGS updates, and enforcement on peers.
7. Design admission control that does not open streams beyond peer/server capacity.
8. Distinguish concurrent-stream limits from connection/stream flow-control windows, header limits, and frame-size limits.
9. Use `Http2FrameCodecBuilder` and `Http2MultiplexHandler` to create child stream Channels in Netty.
10. Handle response streaming, resets, timeouts, errors, and ByteBuf/worker cleanup matching lifecycle.
11. Understand GOAWAY/last-stream-ID during graceful shutdown, retries, and reconnects.
12. Test concurrency ceilings, HEADERS-only requests, DATA + trailing HEADERS, RST_STREAM, and late callbacks.
13. Observe active streams, rejected streams, flow-control stalls, queue depth, direct memory, and EventLoop lag.
14. Distinguish protocol compliance from application resource limits in production environments.

## 2. From HTTP/1.1 to HTTP/2 Multiplexing

HTTP/1.1 normally processes one request and response in sequence per TCP connection; pipelining still requires non-interleaved responses. HTTP/2 breaks content into **binary frames** tagged with stream IDs, allowing frames of multiple streams to interleave on one connection while the receiver reconstructs each message.

```text
One TCP connection running HTTP/2:

  HEADERS(stream=1, :path=/alpha)
  HEADERS(stream=3, :path=/beta)
  DATA(stream=1, "abc")
  HEADERS(stream=3, :status=200)
  DATA(stream=3, "quick", END_STREAM)
  DATA(stream=1, "def", END_STREAM)
  HEADERS(stream=1, :status=200, END_STREAM)

Frame order on the connection is preserved as TCP bytes,
but streams 1 and 3 maintain independent request/response logic.
```

This is a conceptual timeline; outbound headers/data from both sides interleave according to actual transmission direction. Do not read it as one side sending both request headers and response headers for the same stream.

Key takeaways:

- **Connection**: a TCP connection hosting an HTTP/2 session, connection-level settings, and flow control.
- **Stream**: an exchange sequence isolated by state, ID, ordering, and flow-control window within a connection.
- **Frame**: binary protocol unit such as HEADERS, DATA, SETTINGS, WINDOW_UPDATE, RST_STREAM, PING, GOAWAY.
- HTTP/2 preserves DATA/HEADERS ordering **within each stream**, while permitting multiplexing across streams.
- One errored stream can be reset without necessarily closing the entire TCP connection; connection-level errors affect all streams.
- HTTP/2 over TCP still suffers **TCP transport head-of-line blocking** on TCP packet loss; multiplexing does not eliminate every form of head-of-line blocking.

### Parallel Processing Example

The server is streaming a video preview response on stream 1 while a tiny metadata request arrives on stream 3. HTTP/2 lets the server interleave stream 3's frames with stream 1 rather than finishing all of stream 1's body before sending stream 3's response. Even so, the server must bound active streams and pending outbound bytes.

## 3. Stream ID: Unique Identifier Within One Connection

An HTTP/2 stream ID is a **31-bit unsigned** integer in the frame header's stream identifier field. ID 0 is reserved for connection-level frames/operations, not an HTTP request stream.

Standard rules:

- Client-initiated streams use **odd** IDs: 1, 3, 5, 7, ...
- Server-initiated streams under classic server push use **even** IDs: 2, 4, 6, ...
- A new stream ID must be **strictly greater** than previous stream IDs initiated by the same side on that connection.
- Used stream IDs are never reused, even after the stream closes.
- The ID is **local to the connection**, not a business operation ID or authentication identity.
- When no valid IDs remain for new streams, open a new connection per protocol/policy instead of wrapping IDs.

```text
Connection X:
  client stream IDs: 1, 3, 5, 7...
  stream 1 closed
  next stream is still 9, never back to 1

Connection Y after reconnect:
  client stream ID may restart at 1
  but the connection/session identity has changed.
```

Server push is rarely used today and is restricted or disabled by many clients/ecosystems. Consequently, in HTTP/2 REST/RPC most streams are odd client-initiated IDs; do not emit PUSH_PROMISE by default if protocols/browsers do not support it.

### Stream ID Is Not a Business Request ID

A payment attempt on stream 5 might be reset and retried on stream 7. The stream ID changes, whereas the **idempotency key** for that business operation must remain identical to prevent double execution. Never build business deduplication on stream ID alone.

## 4. States of an HTTP/2 Stream

HTTP/2 defines a formal state machine with these core states:

| State | Meaning | Counted as active in max-concurrent limit? |
|---|---|---|
| `idle` | Stream not yet opened/initiated | No |
| `reserved (local)` | Reserved locally for push per protocol | No |
| `reserved (remote)` | Reserved by peer for push | No |
| `open` | Both directions can exchange valid data frames | Yes |
| `half-closed (local)` | Local finished sending; peer may still send | Yes |
| `half-closed (remote)` | Peer finished sending; local may still send | Yes |
| `closed` | Stream ended in both directions or reset/closed | No |

Note that `half-closed` still counts as an **active stream** under HTTP/2 concurrency counting. Completing a request body does not remove the stream from the concurrency limit while the response is still being sent.

```mermaid
stateDiagram-v2
  [*] --> idle
  idle --> open: HEADERS without END_STREAM
  idle --> halfClosedRemote: inbound HEADERS + END_STREAM
  idle --> halfClosedLocal: outbound HEADERS + END_STREAM
  open --> halfClosedLocal: local sends END_STREAM
  open --> halfClosedRemote: peer sends END_STREAM
  halfClosedLocal --> closed: peer END_STREAM
  halfClosedRemote --> closed: local END_STREAM
  open --> closed: RST_STREAM / connection error
  halfClosedLocal --> closed: RST_STREAM / connection error
  halfClosedRemote --> closed: RST_STREAM / connection error
  closed --> [*]
```

This diagram illustrates standard request/response flows and **omits PUSH_PROMISE reserved branches** for clarity. Local/remote are always relative to the endpoint viewing the state machine; the same stream's local/remote state labels flip between client and server.

## 5. HEADERS, DATA, END_STREAM: Opening and Closing Two Directions

Example of a client sending a bodyless GET:

```text
CLIENT                           SERVER
HEADERS(stream=1,
  :method=GET,
  :path=/items,
  END_STREAM=true)  ---------->
                                  half-closed(remote)
                    <----------   HEADERS(stream=1,
                                    :status=200)
                    <----------   DATA(stream=1, bytes)
                    <----------   DATA(stream=1,
                                    END_STREAM=true)
STREAM CLOSED                   STREAM CLOSED
```

From the client's viewpoint, after sending HEADERS with END_STREAM, the stream is typically `half-closed(local)`: the client sends no further body, yet **waits for the response**. From the server's viewpoint, the stream is `half-closed(remote)`: the request body is finished, and the server may still emit the response.

### POST with Request Body

```text
Client -> Server:
  HEADERS(stream=3, :method=POST, :path=/upload)
  DATA(stream=3, "part A")
  DATA(stream=3, "part B", END_STREAM=true)

Server -> Client:
  HEADERS(stream=3, :status=201)
  DATA(stream=3, "created", END_STREAM=true)
```

If the request includes trailing headers, the sender can close its side with a final HEADERS frame carrying END_STREAM. **Do not end the request just upon seeing one small DATA chunk**; check END_STREAM.

### END_STREAM Is Not TCP FIN

- `END_STREAM` closes one **direction of a single HTTP/2 stream**.
- `RST_STREAM` closes a stream along the reset path.
- `GOAWAY` signals the connection is ending or will end under HTTP/2.
- TCP FIN/RST affects the entire connection and all existing streams.

An HTTP/2 client can continue opening other streams on the same TCP connection after stream 1 closes, provided the connection remains valid and concurrency/GOAWAY policies permit.

## 6. Resetting a Stream: RST_STREAM Differs from HTTP 4xx/5xx Status

An HTTP response `:status=404` or `:status=503` is still a **valid application-layer response**; the stream can close normally via END_STREAM. By contrast, `RST_STREAM` is an **HTTP/2 stream-control frame** terminating the stream before the exchange completes normally.

Common error codes:

| Error code | Typical meaning | Interpretation |
|---|---|---|
| `NO_ERROR` | Termination/reset without severe protocol error | Does not confirm business success |
| `CANCEL` | Sender no longer needs the stream | Remote task may still be executing |
| `REFUSED_STREAM` | Stream rejected before processing per protocol semantics | May relate to safe retries if contract holds |
| `ENHANCE_YOUR_CALM` | Endpoint wants peer to back off load | Not a sole rate-limiting mechanism |
| `FLOW_CONTROL_ERROR` | HTTP/2 flow-control violation | May affect stream or connection depending on error |
| `PROTOCOL_ERROR` | Violation of HTTP/2 rules | Scope depends on stream/connection error |
| `INTERNAL_ERROR` | Implementation error | Does not imply side effects never occurred |

Do not equate `RST_STREAM(CANCEL)` with a successful transaction rollback. If the server already wrote to the DB before receiving the reset, the side effect remains. Similarly, a client receiving `RST_STREAM` must not blindly retry non-idempotent business operations.

### Cleanup on Reset

On reset or child stream Channel inactivity, the application must:

1. Stop emitting new data chunks for that stream.
2. Cancel scheduled timeouts and worker tasks if the contract allows.
3. Release `ByteBuf`/`Http2DataFrame` currently owned by the application.
4. Complete/fail the corresponding request's Promise **exactly once**.
5. Remove the session/stream context from registries.
6. Decrement the application in-flight counter exactly once.
7. Do not close the parent TCP connection when only one stream needs resetting, unless there is a connection-level protocol/security error.

## 7. What Is SETTINGS_MAX_CONCURRENT_STREAMS?

`SETTINGS_MAX_CONCURRENT_STREAMS` is an HTTP/2 setting that **one endpoint advertises to its peer** to cap the number of **peer-initiated streams allowed to be concurrently active** on the connection.

Example:

```text
Server -> Client: SETTINGS_MAX_CONCURRENT_STREAMS = 100

Client may have at most 100 client-initiated active streams
on that connection, comprising:
  OPEN + HALF_CLOSED_LOCAL + HALF_CLOSED_REMOTE

Excluded:
  IDLE, RESERVED, CLOSED
```

Things to remember:

- **Directional limit.** The server advertises the limit governing client-initiated streams; the client advertises its limit governing peer-initiated streams (typically server push when supported).
- **Counted per connection**, not per process, per user, total queued requests, or total client connections.
- Values are exchanged via a **SETTINGS frame on stream 0** with protocol **ACK**.
- Peers must obey the advertised value even before application resource errors occur.
- The setting can be updated over the lifetime of a connection; endpoints must handle new values.
- If the limit drops below the currently active stream count, do not assume all existing streams must be canceled; the design should stop opening new streams until active count falls below the effective limit.

### Does Setting Limit 100 Mean at Most 100 Requests on the Server?

**No.** If a server allows 100 streams/connection across 2,000 TCP connections, total streams can reach hundreds of thousands without a service-wide quota. The server needs maximum connections, per-user/per-IP active stream limits, bounded workers, and memory limits.

Moreover, individual streams hold vastly different resources: a fast HEADERS-only GET versus a multi-GiB download or a long-lived server-streaming RPC. Thus, count-only limits do not replace byte/time/CPU quotas.

## 8. Defaults, Setting Directionality, and Runtime Changes

At the HTTP/2 protocol level, `SETTINGS_MAX_CONCURRENT_STREAMS` has **no finite default bound imposed by an initial specification value** prior to receiving a peer's setting. However, Netty, gateways, proxies, LBs, or services may impose their own defaults and policies. Never assume from the spec that production servers allow unlimited streams.

| Component | Who controls it? | Purpose |
|---|---|---|
| Local HTTP/2 settings sent to peer | Local endpoint itself | How many active streams the peer may open toward local |
| Remote settings received | Remote peer | How many active streams local may open toward remote |
| Application admission limit | Application | Cap on work in flight (may be lower than peer limit) |
| Global/tenant quotas | Service/gateway | Stop one user or many connections from overloading |
| Stream timeout | Application | Prevent streams from holding resources indefinitely |

### Updating While Many Streams Are Active

Suppose the server advertises 100 and then lowers it to 20 under overload while the client has 60 active streams. Do not immediately reset 40 streams just for emitting the new SETTINGS; verify setting semantics and avoid generating unnecessary errors. The client pauses opening new streams until active count drops sufficiently.

### Do Not Mistake SETTINGS ACK for an Application ACK

A SETTINGS ACK confirms a SETTINGS frame was processed in the HTTP/2 control plane. It does **not** confirm that a business request stream was accepted by the server, a response completed, or deadlines were met.

## 9. Concurrent Stream Ceilings and Real-World Resources

Consider a server with:

```text
500 TCP connections
100 permitted active streams per connection
= theoretical max 50,000 active streams

Each stream holds 32 KiB average state/pending bytes:
50,000 x 32 KiB ≈ 1.56 GiB
```

This is only an illustrative estimate; ByteBufs, flow-control windows, headers/HPACK, TLS, worker tasks, socket queues, and runtime software consume additional memory. Conversely, if each request keeps only a few hundred bytes, memory is lower. Therefore **measure per-stream state** rather than treating "100 streams" as a safety guarantee.

### Important Complementary Limits

| Limit | Protects against | Replaces SETTINGS_MAX_CONCURRENT_STREAMS? |
|---|---|---|
| Max TCP connections | Number of parent Channels | No |
| Per-connection active streams | HTTP/2 stream concurrency | This setting itself |
| Per-tenant/in-flight operations | Fairness and business load | No |
| Header list size | Header memory/CPU | No |
| DATA frame size | Size of one HTTP/2 DATA frame | No |
| Stream flow-control window | Unconsumed DATA bytes in transit | No |
| Connection flow-control window | Aggregate DATA across streams | No |
| Pending outbound bytes | Write queue pressure | No |
| Worker queue capacity | CPU/DB/disk overload | No |
| Deadlines/idle timeouts | Time-bound resource retention | No |
| Max body size | Total request memory/storage/CPU | No |

**Stream count, flow control, and admission control are three distinct layers.** Putting all three in place prevents one connection from accumulating excessive work or a single stream from sending an oversized body.

## 10. Flow Control Is Independent of Stream Count

HTTP/2 enforces **flow control** for DATA frames at both stream and connection levels. Both sides advertise windows through SETTINGS and WINDOW_UPDATE. This flow control does not govern HEADERS the way DATA windows do; header compression/size have separate protections.

```text
Connection-level flow-control window
        |
        +-- stream 1: available DATA window
        +-- stream 3: available DATA window
        +-- stream 5: available DATA window

A DATA frame requires credit in both stream and connection windows.
```

Example:

- Server allows 100 active streams.
- Stream 1 is downloading a 2 GiB file, read slowly by the client.
- Stream 3 only sends a 1 KiB response.
- If the application manages windows and outbound scheduling properly, stream 3 still gets to progress, though connection-level flow control and TCP congestion can still bottleneck.

Do not interpret `SETTINGS_INITIAL_WINDOW_SIZE=65535` as "max body 64 KiB." The window is the number of DATA bytes allowed in flight before receiving another WINDOW_UPDATE; it is **not the total permitted body size**. The window can be replenished repeatedly over a stream's lifetime.

### Common Pitfall in Netty

If a handler retains `Http2DataFrame` too long or fails to return/release per ownership contracts, the stack may fail to report flow-control consumption promptly, causing stalls or memory leaks. Conversely, if it reads quickly and pushes all bytes into an unbounded business queue, HTTP/2 flow control may release credit too early relative to the real sink speed.

Application backpressure should tie to **actual consumption or bounded handoffs**, not merely the moment `channelRead0` ran.

## 11. Netty: Parent Channel and Stream Child Channel

In Netty 4.1, an intuitive HTTP/2 setup combines:

- `Http2FrameCodecBuilder`: creates the HTTP/2 codec on the **parent TCP Channel** to encode/decode HTTP/2 frames and manage stream state and SETTINGS.
- `Http2MultiplexHandler`: multiplexes HTTP/2 streams into **child stream Channels**.
- `Http2StreamChannel`: logical Channel representing one stream, not a new TCP socket.
- Child stream `ChannelInitializer`: installs isolated per-stream handlers.
- `Http2HeadersFrame`, `Http2DataFrame`, `Http2ResetFrame`: inbound/outbound messages on the stream pipeline.
- `Http2StreamFrameToHttpObjectCodec`: optional adapter converting stream frames into familiar HTTP object abstractions instead of working directly with `Http2*Frame`.
- `Http2StreamChannelBootstrap`: client API for opening an outbound stream on an active parent HTTP/2 connection.

```mermaid
flowchart TB
    S["TCP Socket / Netty parent Channel"] --> F["Http2FrameCodec"]
    F --> M["Http2MultiplexHandler"]
    M --> A["Http2StreamChannel #1"]
    M --> B["Http2StreamChannel #3"]
    M --> C["Http2StreamChannel #5"]
    A --> HA["Stream handler A"]
    B --> HB["Stream handler B"]
    C --> HC["Stream handler C"]
    M -. "Connection SETTINGS / GOAWAY" .-> F
```

**One child stream Channel does not equal one TCP connection.** Multiple child Channels share the parent transport, bandwidth, connection flow-control window, EventLoop resources, and TLS session. One child erroring/closing does not immediately close the parent TCP Channel.

### Separating Parent-Level and Stream-Level State

| Level | Example state | When cleaned up |
|---|---|---|
| Parent connection | TLS/ALPN, SETTINGS, GOAWAY, connection-level flow control, active stream registry | Parent Channel inactive |
| Child stream | Request method/path, body count, response writer, deadline, cancellation token, per-stream pending ByteBuf | Child stream closed/reset |
| Application/tenant | In-flight quota, DB concurrency, worker queue, retained memory budget | When request/task truly finishes |
| Business operation | Idempotency key, transaction outcome | Per domain policy; may outlive the stream |

When a child stream's `channelInactive` runs, release stream-specific state. When the parent Channel becomes inactive, associated streams are affected too; never allow stale stream Promises/workers to keep writing responses to a closed parent.

## 12. Netty HTTP/2 Server Example: SETTINGS and Per-Stream Handlers

The following example uses **cleartext HTTP/2 prior knowledge (h2c prior knowledge)** for loopback lab use on Java 11+/Netty 4.1.x. It includes neither TLS nor an HTTP/1.1 Upgrade handshake; the client must speak HTTP/2 from byte zero. Production HTTPS requires `SslHandler` + ALPN negotiating `h2` and certificate validation. **Never** expose h2c on the public Internet just for demo simplicity.

The server:

- Advertises `SETTINGS_MAX_CONCURRENT_STREAMS = 64` to the client.
- Gives each inbound HTTP/2 stream its own handler instance.
- Accepts `POST /count`, incrementing DATA byte count up to a hard 1 MiB cap.
- Handles request completion via END_STREAM on HEADERS/DATA/trailers.
- Returns a small response body with the byte count, closing outbound with END_STREAM.
- Does not aggregate the entire request body.
- When a request exceeds the cap, emits RST_STREAM on that stream without closing the parent connection.

### Complete Code: Http2ConcurrentStreamServerDemo

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

import io.netty.handler.codec.http2.DefaultHttp2DataFrame;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.DefaultHttp2ResetFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.handler.codec.http2.Http2Settings;
import io.netty.handler.codec.http2.Http2StreamFrame;

import java.nio.charset.StandardCharsets;

public final class Http2ConcurrentStreamServerDemo {
    private Http2ConcurrentStreamServerDemo() {}

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        Channel listener = null;

        try {
            Http2Settings localSettings = new Http2Settings()
                .maxConcurrentStreams(64L)
                .maxHeaderListSize(16 * 1024L);

            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("http2", Http2FrameCodecBuilder
                                .forServer()
                                .initialSettings(localSettings)
                                .build())
                            .addLast("multiplex",
                                new Http2MultiplexHandler(
                                    new ChannelInitializer<Channel>() {
                                        @Override
                                        protected void initChannel(
                                                Channel streamChannel) {
                                            streamChannel.pipeline().addLast(
                                                new CountingStreamHandler()
                                            );
                                        }
                                    }
                                )
                            );
                    }
                });

            // Port 8081, loopback only; client uses h2 prior knowledge.
            listener = server.bind("127.0.0.1", 8081)
                .sync() // Main waits only; never block EventLoop.
                .channel();

            System.out.println(
                "HTTP/2 h2c prior-knowledge: 127.0.0.1:8081"
            );

            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    public static final class CountingStreamHandler
            extends SimpleChannelInboundHandler<Http2StreamFrame> {

        private static final long MAX_BODY_BYTES = 1024L * 1024;

        private boolean headersSeen;
        private boolean terminal;
        private long receivedBytes;

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    Http2StreamFrame frame) {
            if (terminal) {
                return;
            }

            if (frame instanceof Http2ResetFrame) {
                // Peer abandoned stream; stop continuing prior work.
                terminal = true;
                return;
            }

            if (frame instanceof Http2HeadersFrame) {
                onHeaders(ctx, (Http2HeadersFrame) frame);
                return;
            }

            if (frame instanceof Http2DataFrame) {
                onData(ctx, (Http2DataFrame) frame);
            }
            // Base SimpleChannelInboundHandler auto-releases DATA frame.
        }

        private void onHeaders(ChannelHandlerContext ctx,
                               Http2HeadersFrame frame) {
            if (!headersSeen) {
                headersSeen = true;
                Http2Headers headers = frame.headers();

                CharSequence method = headers.method();
                CharSequence path = headers.path();

                if (method == null || path == null ||
                        !"POST".contentEquals(method) ||
                        !"/count".contentEquals(path)) {
                    // Demo policy: reset streams on wrong route.
                    reset(ctx, Http2Error.CANCEL);
                    return;
                }
            } else {
                // Subsequent HEADERS may be trailing headers.
                // Demo accepts trailers without treating them as data.
                // Production must validate trailers/header list size.
            }

            if (frame.isEndStream()) {
                replyAndFinish(ctx);
            }
        }

        private void onData(ChannelHandlerContext ctx,
                            Http2DataFrame frame) {
            if (!headersSeen) {
                reset(ctx, Http2Error.PROTOCOL_ERROR);
                return;
            }

            ByteBuf payload = frame.content();
            int bytes = payload.readableBytes();

            if (bytes > MAX_BODY_BYTES - receivedBytes) {
                reset(ctx, Http2Error.CANCEL);
                return;
            }

            receivedBytes += bytes;

            if (frame.isEndStream()) {
                replyAndFinish(ctx);
            }
        }

        private void replyAndFinish(ChannelHandlerContext ctx) {
            if (terminal) {
                return;
            }
            terminal = true;

            String content = "receivedBytes=" + receivedBytes + "\n";

            Http2Headers headers = new DefaultHttp2Headers()
                .status("200")
                .add("content-type", "text/plain; charset=utf-8");

            ctx.write(new DefaultHttp2HeadersFrame(
                headers, false
            ));

            ctx.writeAndFlush(new DefaultHttp2DataFrame(
                Unpooled.copiedBuffer(
                    content, StandardCharsets.UTF_8
                ),
                true // END_STREAM: outbound response finished.
            )).addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        private void reset(ChannelHandlerContext ctx, Http2Error error) {
            if (terminal) {
                return;
            }
            terminal = true;
            ctx.writeAndFlush(
                new DefaultHttp2ResetFrame(error)
            );
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("HTTP/2 stream error: " + cause);
            if (!terminal) {
                reset(ctx, Http2Error.INTERNAL_ERROR);
            }
            // Do not close parent TCP Channel when only this stream errors.
        }
    }
}
```

Here `CountingStreamHandler` counts body bytes on the EventLoop with O(1) state and retains no ByteBuf. `SimpleChannelInboundHandler<Http2StreamFrame>` auto-releases consumed reference-counted frames; the application **must not call `frame.release()` again** inside `channelRead0`. If passing frames/bodies to a worker, ownership must be explicitly transferred as covered in the ByteBuf lessons.

### Code Scope Notes

This demo illustrates **HTTP/2 stream lifecycle and settings**, not a full production-grade HTTP server: it omits TLS/ALPN, authentication, full header/trailer validation, body/request deadlines, global quotas, and graceful draining. Route/reset policies are kept simple to make the state machine easy to observe.

The code defines an h2c prior-knowledge server without an HTTP/1.1 Upgrade path. Classes and methods target Netty 4.1.x; when moving to another Netty version, verify APIs and run compatibility tests.

## 13. Testing and Observing Multiple Streams

If your `curl` build supports HTTP/2, try:

```bash
curl --http2-prior-knowledge -i \
  -X POST --data-binary 'abcdef' \
  http://127.0.0.1:8081/count
```

Expected body:

```text
receivedBytes=6
```

Points to observe:

- HTTP/2 headers use pseudo-headers such as `:method`, `:path`, `:scheme`, `:authority`.
- HTTP/2 DATA frames do not equate to HTTP/1.1 `Transfer-Encoding: chunked`.
- A request can complete on a single HEADERS frame carrying END_STREAM when the body is empty.
- The server replies with HEADERS `:status=200` then DATA carrying END_STREAM.
- Each child stream handler holds its own `receivedBytes`; 10 concurrent requests do not add into the same variable.
- 64 is the limit the server **advertises per connection**; a single `curl` invocation does not test ceiling behavior.

To genuinely test concurrent streams, use a client keeping N streams active simultaneously on **one parent HTTP/2 connection**, rather than spawning N separate `curl` processes that each open their own connection. Upon hitting the limit, the client must pause opening new streams or wait for older streams to close; the test client must read and respect the server's SETTINGS.

### HEADERS-Only Request

A `POST /count` with an empty body can send HEADERS and END_STREAM in the same frame; the handler calls `replyAndFinish` with `receivedBytes=0`. Do not demand at least one `Http2DataFrame` to complete a request.

### Trailing HEADERS

HTTP/2 can use trailing HEADERS to end a request body. For streams with trailing headers, the code above handles the second HEADERS frame and checks `isEndStream()`, without interpreting the trailers. Production must validate trailer field names, header list size, and trailer semantics.

## 14. Client Opening Outbound Streams: Respecting Remote SETTINGS

On the client side, before opening a new request stream on a parent HTTP/2 connection, account for:

1. Remote-advertised `SETTINGS_MAX_CONCURRENT_STREAMS`.
2. Parent GOAWAY/draining status.
3. Application/tenant/operation quotas.
4. Remaining deadline and queue depth.
5. Ability to send/receive data within flow-control windows.
6. Memory limits and retained in-flight ByteBufs.

Netty supplies `Http2StreamChannelBootstrap` to open child streams. Below is an **illustrative pattern**, assuming the parent finished HTTP/2 setup and an application-defined `admission` limiter exists:

```java
// ILLUSTRATION: parent, admission, and StreamResponseHandler
// are application-initialized components.
if (!parent.isActive() || !admission.tryReserve()) {
    // Never block EventLoop; bound-queue or reject per policy.
    rejectOrQueueRequest();
    return;
}

Http2StreamChannelBootstrap bootstrap =
    new Http2StreamChannelBootstrap(parent);

bootstrap.handler(new ChannelInitializer<Channel>() {
    @Override
    protected void initChannel(Channel streamChannel) {
        streamChannel.pipeline().addLast(
            new StreamResponseHandler(admission)
        );
    }
});

bootstrap.open().addListener(opened -> {
    if (!opened.isSuccess()) {
        admission.release();
        failRequest(opened.cause());
        return;
    }

    Http2StreamChannel stream = (Http2StreamChannel) opened.getNow();
    Http2Headers requestHeaders = new DefaultHttp2Headers()
        .method("GET")
        .path("/status")
        .scheme("https")
        .authority("service.example");

    stream.writeAndFlush(
        new DefaultHttp2HeadersFrame(requestHeaders, true)
    );
});
```

Helpers `admission.tryReserve`, `admission.release`, `rejectOrQueueRequest`, `failRequest`, and `StreamResponseHandler` are application-defined; this snippet is **not a standalone compilable Java file**. The client must implement completion cleanup to `release` the quota **exactly once** when the stream ends or resets, plus timeouts if opening/sending fails.

`service.example` merely illustrates HTTP/2 pseudo-headers. For h2c prior knowledge in a lab, use scheme `http` and the real endpoint authority; for HTTPS use ALPN h2 and proper trust/certificate validation.

### Never Call Semaphore.acquire on the EventLoop

Wrong:

```java
admissionSemaphore.acquire(); // BLOCKING, never use on EventLoop.
openNewHttp2Stream();
```

Replace with non-blocking `tryAcquire()` or a bounded pending queue, resuming when a stream becomes inactive and capacity opens up. Never sleep/wait on an EventLoop thread for another stream to finish, because that very EventLoop may need to process DATA/END_STREAM to free the slot.

## 15. Admission Control Needs at Least Three Layers

**Protocol layer:** Netty and HTTP/2 settings regulate peer-initiated active stream count.

**Connection layer:** the application may set a soft limit below the protocol limit, e.g., at most 32 expensive streams on one parent Channel even if HTTP/2 allows 64.

**Service layer:** total tasks/DB queries/bytes across all connections have a global budget so every connection cannot max out concurrently.

```text
                         +------------------------+
Incoming HTTP/2 streams -> SETTINGS_MAX_CONCURRENT  |
                         +------------+-----------+
                                      |
                                      v
                        Per-connection app budget
                                      |
                                      v
                       Tenant / global in-flight cap
                                      |
                                      v
                           Bounded worker / sink
```

Do not push requests into an unbounded service-wide queue just because concurrent stream count is capped. Queues also need max items, max bytes, max wait time, fairness policies, cancellation, and fast rejection/failure when full.

### What to Do When Capacity Runs Out?

| Scenario | Reasonable behavior |
|---|---|
| Client has not opened stream | Bounded queue upstream of stream, or return local error |
| Server receives stream exceeding protocol limit | HTTP/2 implementation handles per protocol error semantics |
| Server has valid stream under business overload | May return `:status=429/503` or reset per policy |
| Streaming request too large | Send application error if possible, then stop reading/close stream per semantics |
| Client received GOAWAY | Do not open new streams on draining parent |
| Request deadline expires waiting for slot | Fail at client; do not open an already-expired stream |

Do not arbitrarily emit `RST_STREAM(REFUSED_STREAM)` after the server **has already executed** side-effecting business work while promising the client safe retries. Error semantics and idempotency must reflect the actual point of execution.

### Fairness Across Streams

HTTP/2 stream priority mechanisms have evolved across specs/implementations; applications should not treat default priority as a complete fairness guarantee. Use per-tenant quotas, weighted work queues, caps on CPU-heavy streams, or dedicated task schedulers so one batch of long requests cannot starve other worker slots.

## 16. Bidirectional END_STREAM and Response Streaming

A request can finish the client side long before the server finishes its response:

```text
Client: HEADERS + END_STREAM -> request sending complete
Server: HEADERS(:status=200)
        DATA(chunk1)
        DATA(chunk2)
        ...
        DATA(chunkN, END_STREAM=true)

While streaming response:
   client = half-closed(local)
   server = half-closed(remote)
   stream STILL counts as active.
```

This is why counting "request bodies still arriving" differs from counting "active HTTP/2 streams." Decrementing the active counter as soon as the client sends END_STREAM allows too many concurrent response-streaming operations, causing outbound pressure.

### One Stream Half Ending Does Not Close the TCP Connection

A response body may be emitted across many `Http2DataFrame`s. When both server and client have sent END_STREAM, the stream transitions to `closed`; the parent TCP connection keeps serving other streams.

An `Http2DataFrame` with END_STREAM does not necessarily have non-zero content. Likewise, HEADERS with END_STREAM can conclude a bodyless request or response.

### HTTP/2 Does Not Use HTTP/1.1 Transfer-Encoding: chunked

HTTP/2 DATA frames already carry payload length in binary framing and an END_STREAM flag. Never write HTTP/1.1 chunk markers `"5\r\nhello..."` inside a DATA payload simply because the app is "streaming." To emit data incrementally, write multiple DATA frames with proper flow-control management and close the sending half with END_STREAM.

## 17. RST_STREAM, Timeouts, and Canceling Asynchronous Work

Each stream can have independent deadlines, for example:

- Header timeout.
- Request body idle/deadline.
- Business processing deadline.
- Response streaming/write deadline.

One stream can expire **without closing the parent connection** if sibling streams remain healthy.

```text
stream 1: 200 response succeeded
stream 3: deadline expired -> RST_STREAM(CANCEL)
stream 5: streaming normally
parent TCP connection: stays active
```

### Per-Stream Timer Pattern

```java
// PSEUDOCODE inside child stream handler:
ScheduledFuture<?> timeout = ctx.executor().schedule(
    () -> {
        if (!terminal) {
            terminal = true;
            cancelWorkerIfSafe();
            ctx.writeAndFlush(
                new DefaultHttp2ResetFrame(Http2Error.CANCEL)
            );
        }
    },
    5, TimeUnit.SECONDS
);
```

Remember to cancel the timer when the stream finishes normally or the child Channel goes inactive. If the timeout callback fires after completion, it must inspect terminal state to avoid resetting mistakenly.

**RST_STREAM does not roll back a DB transaction.** When the client cancels, the server may already have committed; retrying side-effecting operations requires an idempotency key, operation status lookup, and clear policy. An HTTP/2 stream ID is only connection-scoped correlation, not a business idempotency token.

### Late Callbacks

If a worker finishes after the stream was reset or the Channel became inactive:

- Do not call `writeAndFlush` on a closed child stream.
- Release any output `ByteBuf` not yet handed off.
- Do not complete the Promise a second time.
- Do not hold references to the Channel/request context indefinitely.
- Do not let worker threads mutate EventLoop state directly if not thread-safe.

Use tokens/generations/per-stream owner executors and `trySuccess`/`tryFailure` to handle races cleanly.

## 18. GOAWAY and Graceful Shutdown

`GOAWAY` is a connection-level frame informing the peer that an endpoint is stopping acceptance of new streams on this connection. It is **not** like a single-stream `RST_STREAM` and does not necessarily close the TCP socket immediately.

GOAWAY carries `lastStreamId` indicating the highest peer-initiated stream ID the endpoint may have processed or intends to process per protocol semantics. The client must distinguish:

- Streams with ID **greater than** `lastStreamId`: the peer guarantees those streams were not processed; they may be retried on another connection per protocol/application semantics.
- Streams with ID **no greater than** `lastStreamId`: **cannot conclude** from GOAWAY alone whether side effects occurred; treat outcome as unknown, relying on idempotency or status queries.
- Never open new streams on a GOAWAY connection.
- Allow permitted in-flight streams to finish within a **bounded grace period**, then close the connection when the deadline expires.

### Two-Phase Graceful Drain

A common strategy:

```text
RUNNING
   |
   +-- stop admitting new application requests
   |
   v
DRAINING
   | send GOAWAY per API/protocol
   | no new streams opened
   | wait for active streams to complete, up to drainTimeout
   |
   v
CLOSING
   | reset/abort remaining streams on deadline expiry
   | close parent TCP Channel
   | shut down EventLoopGroup after Channels close
```

Some HTTP/2 implementations send more than one GOAWAY to reduce startup-drain races. Do not assume calling `Channel.close()` immediately after GOAWAY is graceful: it can sever active responses.

Netty's `Http2ConnectionHandler` provides graceful-handling/GOAWAY APIs and frame codecs support this mechanism; configuration/lifecycle details depend on Netty version and codec architecture. Use the proper APIs for your pinned version and test client retry/draining over real networks instead of crafting raw GOAWAY bytes manually.

## 19. Application Stream Budgets Separate from SETTINGS

A server should not allow every business handler to occupy all 64 streams just because it advertised 64. Lightweight routes like `GET /health` consume very little, whereas `GET /report` holds DB cursors, `POST /upload` holds disk write tasks, and `POST /payment` runs transactions requiring idempotency.

Layered budgets can be set:

```text
Protocol limit: SETTINGS_MAX_CONCURRENT_STREAMS = 64
Application per-connection cap: 32 expensive streams
Tenant cap: 80 expensive requests across all connections
Global cap: bounded database/CPU workers, queues, pending bytes
```

Example `StreamBudget` shared among child stream handlers **on one parent connection**:

```java
// Call only on the EventLoop owning the parent/child Channels.
public final class StreamBudget {
    private final int maximum;
    private int active;

    public StreamBudget(int maximum) {
        if (maximum <= 0) {
            throw new IllegalArgumentException("maximum");
        }
        this.maximum = maximum;
    }

    public boolean tryAcquire() {
        if (active >= maximum) {
            return false;
        }
        active++;
        return true;
    }

    public void release() {
        if (active <= 0) {
            throw new IllegalStateException("double release");
        }
        active--;
    }

    public int active() {
        return active;
    }
}
```

This `StreamBudget` is **thread-confined**, not a global thread-safe counter. If sharing quotas across multiple EventLoops, use an atomic/coordinator design. Reserve once when the stream is admitted and release once at terminal stream lifecycle.

### Admission Guard on the Child Channel

```java
// Design pattern; add matching Netty imports when integrating.
public final class AdmissionGuard
        extends ChannelInboundHandlerAdapter {

    private final StreamBudget budget;
    private boolean acquired;

    public AdmissionGuard(StreamBudget budget) {
        this.budget = budget;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        if (!budget.tryAcquire()) {
            // Use REFUSED_STREAM only if no side effects were processed.
            ctx.writeAndFlush(
                new DefaultHttp2ResetFrame(Http2Error.REFUSED_STREAM)
            );
            return;
        }

        acquired = true;
        ctx.fireChannelActive();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        if (acquired) {
            acquired = false;
            budget.release();
        }
        ctx.fireChannelInactive();
    }
}
```

This is a conceptual admission pattern, not a universal recipe across every Netty version: verify when a child stream receives its stream ID and whether emitting RST from lifecycle callbacks works as intended. Once business processing has started, use error semantics reflecting reality; do not emit `REFUSED_STREAM` claiming retries are always safe.

**Do not release the slot immediately upon receiving request END_STREAM.** While the server is still streaming the response, the HTTP/2 stream remains active. Use `channelInactive` or accurate stream state transitions to release the slot.

## 20. Threading and ByteBuf Ownership Under Multiplexing

Child stream Channels share the parent transport and usually the same EventLoop, yet async worker tasks can arrive late or retain buffers.

Principles:

1. Never call `Thread.sleep()`, `Future.sync()`, or blocking JDBC/filesystem I/O on the EventLoop.
2. Fast parsers/validators can run inside stream handlers; CPU/IO-heavy work needs bounded executors.
3. `Http2DataFrame` holds a reference-counted `ByteBuf`; `SimpleChannelInboundHandler` normally auto-releases input after the callback.
4. If a worker needs body bytes after the callback, copy/retain and release exactly once in the new owner.
5. Worker completion returns to `ctx.executor()` to inspect stream state; never mutate EventLoop-confined stream state from a worker thread.
6. On reset/timeout/connection close, cancel tasks if safe, free pending bytes, and never write to a closed child.
7. Never create unbounded worker queues even when HTTP/2 flow control is active.

Pattern for handing off body chunks to a worker, **incomplete pseudocode**:

```java
ByteBuf owned = dataFrame.content().retainedDuplicate();

try {
    worker.execute(() -> {
        try {
            processChunk(owned);
        } finally {
            owned.release();
        }

        ctx.executor().execute(() -> {
            if (ctx.channel().isActive() && !terminal) {
                onChunkCommitted();
            }
        });
    });
} catch (RejectedExecutionException rejected) {
    owned.release();
    resetStreamForOverload(ctx);
}
```

Helpers `processChunk`, `onChunkCommitted`, `resetStreamForOverload`, and executor `worker` are application-supplied. Production must add a per-stream sequential writer, bounded pending bytes, handling for worker/Channel shutdown races, and cleanup if dispatching results back to the EventLoop fails.

### Flow-Control Credit Differs from Business Completion

DATA flow control is managed by the HTTP/2 codec and `Http2MultiplexHandler` per Netty's contract. Do not manually emit `WINDOW_UPDATE` per ByteBuf when using high-level APIs without knowing exact byte-consumption accounting. Releasing an inbound frame while holding a copy in an unprocessed queue lets flow control allow the peer to keep sending while memory queues grow.

A sound design enforces **in-flight byte quotas and bounded handoffs**, optionally combined with pausing/resuming child Channel reads; do not treat `AUTO_READ=false` as a hard cap because the parent/decoder may already hold buffered bytes.

## 21. Half-Closed Streams, Deadlines, and Lingering State

A `half-closed(remote)` stream may still wait on a database or stream a response for minutes. It continues holding:

- An HTTP/2 active stream slot.
- Request trace, principal, and context.
- Scheduled timeouts, Promise/Future, and cancellation tokens.
- DB cursors/file descriptors or worker tasks.
- Outbound chunks, headers, and queued bytes.
- A share of connection/stream flow-control management.

Set separate deadlines for request body, business processing, and response. Bounding stream lifetimes also prevents peers from pinning hundreds of streams open/half-closed by trickling tiny DATA frames.

Sending HEADERS `:status=200` **does not close the response** if END_STREAM is unset. A server writing headers and forgetting the end-of-body marker leaves the client waiting indefinitely, pinning slots and leaking resources.

### Local Timeouts and Remote Cancellation

When an individual stream expires, emit `RST_STREAM(CANCEL)` and cancel its worker per policy; avoid closing the parent connection if sibling streams remain valid. Remember that RST_STREAM **does not roll back DB transactions**. For side effects, use operation IDs/idempotency keys and status-query endpoints when outcomes are uncertain.

### Late Callbacks After Reset

A worker may complete after the child Channel became inactive. In that case:

- Write no further HEADERS/DATA onto the closed stream.
- Release outbound ByteBufs not yet handed to the pipeline.
- Never complete a Promise twice.
- Release the application in-flight quota exactly once.
- Do not retain Channel/trace references long after the stream finishes.

## 22. Testing Stream Handlers with EmbeddedChannel

`EmbeddedChannel` is ideal for feeding `Http2HeadersFrame`/`Http2DataFrame` directly into a business stream handler. It checks the state machine and ByteBuf ownership, **without** verifying SETTINGS or assigning real stream IDs.

To test the handler from section 12 in a separate class, keep the nested class modifier `public static final class CountingStreamHandler` (or place the test in the same class).

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.DefaultHttp2DataFrame;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.util.ReferenceCountUtil;

import java.nio.charset.StandardCharsets;

public final class Http2StreamHandlerEmbeddedCheck {
    private Http2StreamHandlerEmbeddedCheck() {}

    public static void main(String[] args) {
        EmbeddedChannel stream = new EmbeddedChannel(
            new Http2ConcurrentStreamServerDemo.CountingStreamHandler()
        );

        Object outHeaders = null;
        Object outData = null;

        try {
            stream.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers()
                    .method("POST")
                    .path("/count"),
                false
            ));

            stream.writeInbound(new DefaultHttp2DataFrame(
                Unpooled.copiedBuffer(
                    "abc", StandardCharsets.UTF_8
                ), false
            ));

            stream.writeInbound(new DefaultHttp2DataFrame(
                Unpooled.copiedBuffer(
                    "de", StandardCharsets.UTF_8
                ), true
            ));

            outHeaders = stream.readOutbound();
            outData = stream.readOutbound();

            if (!(outHeaders instanceof Http2HeadersFrame) ||
                    !(outData instanceof Http2DataFrame)) {
                throw new AssertionError(
                    "Expected HTTP/2 HEADERS + DATA response"
                );
            }

            Http2HeadersFrame h = (Http2HeadersFrame) outHeaders;
            Http2DataFrame d = (Http2DataFrame) outData;

            if (h.headers().status() == null ||
                    !"200".contentEquals(h.headers().status()) ||
                    !d.isEndStream() ||
                    !"receivedBytes=5\n".equals(
                        d.content().toString(StandardCharsets.UTF_8)
                    )) {
                throw new AssertionError("Unexpected stream response");
            }

            System.out.println("HTTP/2 stream handler test OK");
        } finally {
            ReferenceCountUtil.release(outHeaders);
            ReferenceCountUtil.release(outData);
            stream.finishAndReleaseAll();
        }
    }
}
```

This test verifies two DATA frames totaling 5 bytes and the server emitting HEADERS `:status=200` followed by DATA END_STREAM. Extend it with:

- HEADERS with END_STREAM and no DATA: result must be `receivedBytes=0`.
- Trailing HEADERS with END_STREAM after DATA.
- Body exceeding 1 MiB: handler emits RST_STREAM, not a 200 response.
- RST_STREAM from peer before response finishes.
- Two independent EmbeddedChannel handlers keeping separate byte counters.

Because neither `Http2FrameCodec` nor `Http2MultiplexHandler` is present in this test, **do not infer** that stream IDs, flow control, SETTINGS, and GOAWAY behave properly on the network.

## 23. Testing the 64-Stream Limit on a Real Connection

`EmbeddedChannel` from the previous section cannot prove the server enforces `SETTINGS_MAX_CONCURRENT_STREAMS=64`. You need an HTTP/2 client able to open multiple streams **on the same parent TCP connection**, inspect SETTINGS, and hold streams active on demand.

A test procedure:

1. Open a parent TCP/TLS or h2c connection and complete the preface/SETTINGS handshake.
2. Verify the client reads the server-advertised SETTINGS with max concurrent = 64.
3. Open 64 request streams with HEADERS **without END_STREAM** and send no DATA yet so all streams stay active.
4. Attempt to open stream #65. A compliant client delays/rejects or queues; if intentionally exceeding the limit, the server/codec must handle it per HTTP/2 error semantics.
5. Finish one stream's request, let its response send END_STREAM, and confirm the active count drops.
6. Open a new stream and verify stream IDs strictly increase, **never reusing closed IDs**.
7. Lower the remote-advertised limit while streams are active; the client opens no new streams until enough slots free up.
8. Send GOAWAY while streams are active; verify draining, retries, and last-stream-ID policy.

**Common test mistake:** running 65 separate `curl` processes. That may open **65 TCP connections**, each carrying just one HTTP/2 stream, failing to test the per-connection limit.

### Do Not Hang Streams Forever in Tests

A client can send HEADERS without END_STREAM to keep a stream open, yet a production server should enforce a request-body timeout. Tests must enforce bounded deadlines and clean up cleanly so resources do not leak after runs.

## 24. Stream Lifecycle Test Matrix

| Scenario | What to verify |
|---|---|
| HEADERS with END_STREAM | Bodyless request still completes accurately |
| HEADERS without END_STREAM then final DATA | Total bytes/logic match, transitions to half-closed |
| HEADERS + DATA + trailing HEADERS END_STREAM | Parser finishes when trailers arrive |
| Response HEADERS without END_STREAM | Stream remains open; producer still responsible for body |
| Response DATA END_STREAM | Closes outbound half; full close when both halves finish |
| Peer sends RST_STREAM(CANCEL) | Cancel/clean up per-stream state without closing parent |
| Local timeout sends RST_STREAM | No further writes on terminal child |
| Worker finishes after stream close | Drop result; no ByteBuf leaks |
| Invalid/reused stream ID | Codec rejects and never mixes state |
| Exceeding MAX_CONCURRENT_STREAMS | Limit respected; clear protocol error policy |
| SETTINGS updated while active | Admission policy follows new value |
| Slow receiver | Outbound queue bounded, no OOM |
| Slow sender | Request deadline/body idle policy triggers |
| Body exceeds max bytes | Stream reset or HTTP error per policy |
| Many large HEADERS/CONTINUATION | Header list/HPACK protection holds |
| Rapid stream resets | Rate limit/churn budget, leak-free cleanup |
| Parent channel inactive | All child streams/pending tasks cleaned up |
| GOAWAY while requests active | No new streams; proper draining and retries |
| Multiple connections near limit | Global/tenant caps still hold |
| TLS ALPN h2 negotiation | HTTP/2 enabled only on properly negotiated connections |

### Tests Must Inspect Both Client and Server Sides

The client reports when it opened/closed a stream, while the server reports state after decoding. Due to network latency, for brief windows the two sides can observe different active counts because frames are in transit; do not assert instantaneous equality between client and server gauges.

## 25. HTTP/2 Abuse: Rapid Stream Open/Reset and Header Floods

Multiplexing saves connection overhead while introducing new resource-exhaustion surfaces. A peer can repeatedly open streams and send `RST_STREAM` rapidly: at any instant active stream count looks low, yet the server burns CPU parsing headers, allocating state, and cleaning up.

Abuse vectors include:

- **Rapid reset:** continuous create/cancel cycles driving CPU/allocator load.
- **Header flood:** huge HEADERS/CONTINUATION frames or abnormal header field counts.
- **HPACK pressure:** abusing dynamic header table decompression and header list size.
- **Slow-body streams:** holding streams open with trickle DATA to pin slots.
- **Slow response consumers:** many slow downloads inflating outbound pending bytes.
- **Stream churn:** high open/close rates straining GC and metrics.
- **Many connections:** peer obeys per-connection limits while breaching aggregate quotas.
- **Connection/stream window abuse:** unbalanced configurations stalling DATA or bloating memory.
- **Stream ID exhaustion:** applications improperly attempting to reuse/wrap IDs.
- **Unauthenticated requests:** valid stream IDs carrying unauthorized requests.

Mitigations:

1. Advertise a reasonable `SETTINGS_MAX_CONCURRENT_STREAMS`.
2. Rate-limit stream creation and reset rates, not just active counts.
3. Cap header list size and HPACK resources; reject malformed/oversized headers.
4. Set per-connection, per-user/tenant, and global quotas.
5. Enforce deadlines, in-flight body caps, bounded worker queues, and pending response byte limits.
6. Never allocate expensive business contexts before authentication/admission.
7. Use bounded queues + per-route budgets with clean cancellation cleanup.
8. Size windows/frame settings for actual workloads rather than chasing synthetic benchmark numbers.
9. Monitor rapid resets/churn and keep Netty/HTTP/2 stacks patched per security advisories.
10. Never expose secrets/payloads in logs or high-cardinality metric labels.

HTTP/2 SETTINGS are not a firewall, authentication layer, or DoS guarantee. They are merely one protocol throttling layer.

## 26. Observability and Measuring Concurrency

A useful HTTP/2 dashboard separates connection counts, active streams, and actual in-flight business operations:

| Metric | Meaning |
|---|---|
| Active parent HTTP/2 connections | Scale of TCP/TLS sessions |
| Active streams / connection | Utilization against SETTINGS limit |
| Peak active streams | Catch unexpected bursts |
| Active half-closed streams | Detect long-held responses/bodies |
| Streams opened/closed/reset per second | Churn rate and rapid resets |
| Stream lifetime p50/p95/p99 | Track long-lived requests |
| Header decode failures / size violations | Input abuse or client bugs |
| Flow-control blocked time | Window stalls |
| Connection and stream window levels | Understand DATA pressure |
| Outbound pending bytes | Slow consumers/backpressure |
| Pending application admissions | Queue depth/timeouts |
| Worker active/queued/rejected | CPU/DB/file sink saturation |
| Deadline exceeded / canceled streams | Distinguish timeouts from client cancels |
| GOAWAY sent/received | Draining/reconnects |
| Parent close with active children | Loss/cancellation impact |
| Direct/heap allocations and RSS | Memory/per-stream footprint |
| EventLoop lag | Detect blocking code |

Never attach raw stream IDs or request IDs as **metric labels** due to extreme cardinality; put them in sampled, retention-bounded logs/traces instead. When debugging, correlation keys should combine parent connection/session + stream ID + business trace ID.

### Active-Stream Gauge Differs from Completed-Request Counter

A stream can stay open for a long time continuously streaming responses. High completed requests per second does not prove active streams are low; low active streams does not prove CPU is low if an attacker is rapid-resetting streams. Measure **concurrency and churn rate together**.

## 27. Tuning: How to Choose Stream Limits and Windows?

There is no single ideal `MAX_CONCURRENT_STREAMS` for every system. Start from a conservative budget (e.g., 32–100 streams/connection depending on workload) and tune via benchmarks rather than assuming "bigger is faster."

Controlled tuning process:

1. Classify requests: HEADERS-only, small body, large upload, long-lived streaming, CPU-heavy, DB-heavy.
2. Measure per-stream memory and in-flight tasks/bytes.
3. Determine parent connection counts and client/tenant distribution.
4. Configure per-connection stream limits plus per-tenant/global business limits.
5. Measure p50/p95/p99 latency, queue lengths, reset/error rates, GC, and EventLoop lag.
6. Test different settings values under identical workloads.
7. Test slow clients and reset-heavy workloads, not only fast clients.
8. Inspect flow-control windows, outbound bytes, and socket/TLS pressure as stream count rises.
9. Define runtime limit-reduction and graceful drain policies.
10. Lock approved limits, alert on high saturation, and roll back if overload occurs.

### Are Large Windows Always Better?

No. Large flow-control windows help high bandwidth-delay product links, yet allow more DATA bytes in flight, increasing memory exposure if application sinks fall behind. Shrinking windows too far lowers throughput due to frequent WINDOW_UPDATEs. Tune **connection-level and per-stream windows together**, never in isolation.

## 28. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Treating an HTTP/2 stream as a TCP socket | Wrong cleanup/ownership level | Separate parent and child Channels |
| Releasing slot immediately on request END_STREAM | Counter drops while response is still active | Hold until proper stream close/terminal state |
| Treating `SETTINGS_MAX_CONCURRENT_STREAMS` as global cap | Many connections still overload server | Per-tenant/global admission |
| Calling `Semaphore.acquire()` on EventLoop | Deadlock/starvation | Non-blocking acquire + bounded queue |
| Opening streams during GOAWAY/draining | Requests rejected/lost | Pick healthy connection, follow drain policy |
| Reusing stream IDs after close | PROTOCOL_ERROR | Strictly increasing IDs, never reuse |
| Using HTTP2 stream ID as idempotency key | Retried side effects duplicate | Separate business operation ID |
| Assuming END_STREAM closes entire connection | Kills healthy sibling streams | Understand half-closed vs closed |
| Sending HEADERS 200 and forgetting END_STREAM | Client hangs, active stream leaks | Final DATA/HEADERS must carry END_STREAM |
| Closing TCP parent because one stream reset | Drops all sibling streams | Reset only the affected child stream |
| Treating RST_STREAM(CANCEL) as DB rollback | Side effects still happen | Explicit transaction/idempotency semantics |
| Retaining DATA frames past async callback without retain | Use-after-release | Clear ownership, copy/retain |
| Releasing ByteBuf twice | IllegalReferenceCountException | Follow base handler contract |
| Using unbounded worker queues | Memory grows despite windows | Bounded queues/in-flight byte quotas |
| Raising windows endlessly to boost throughput | Buffer/flow-control pressure | Benchmark within memory budgets |
| Limiting active count without rate-limiting opens | Rapid-reset CPU DoS | Stream create/reset rate budgets |
| Forgetting to clean up deadlines/timers on child inactive | Timer/Promise leaks | Single-shot terminal cleanup |
| Worker writing response after stream close | Unexpected write failures/leaks | Dispatch back to EventLoop, check state |
| Thinking EmbeddedChannel server handler test verifies SETTINGS | No HTTP/2 connection/frame codec | Integration test one parent N streams |
| Writing HTTP/1.1 chunked markers in HTTP/2 DATA | Corrupted payload | Use DATA + END_STREAM |
| Using h2c on public Internet like production TLS | Exposed traffic/no authentication | TLS + ALPN h2 |
| Sending PUSH_PROMISE to unsupported clients | Protocol failures | Feature negotiation, avoid push by default |

## 29. Practice Exercises

### Exercise A — Draw Stream State Machine

For a bodyless GET, a POST with two DATA frames, and a POST with trailing HEADERS, identify `open`/`half-closed(local)`/`half-closed(remote)`/`closed` states from both client and server perspectives at each step.

### Exercise B — Max Concurrent 3 on One Connection

Set `SETTINGS_MAX_CONCURRENT_STREAMS` to 3. Use a Netty HTTP/2 client to open three streams without END_STREAM, then try a fourth. Observe behavior and verify stream IDs continue incrementing after older streams close.

### Exercise C — Half-Closed Remains Active

Have the server stream a response body over 10 seconds after the client's HEADERS+END_STREAM. Count active streams across the lifecycle; demonstrate why counters must not drop just because the client finished sending its request.

### Exercise D — Non-Blocking Client Admission

Implement a bounded 10-entry queue and a non-blocking 3-stream capacity limiter. When one stream closes, drain one queued request if its deadline hasn't expired. Never call `sync()`/`await()` on the EventLoop.

### Exercise E — RST_STREAM and Late Worker

Introduce a controlled worker delay in a test; send `RST_STREAM` before the worker finishes. Verify no outbound DATA is written after reset, no ByteBuf leaks occur, and the quota is released once.

### Exercise F — Flow Control vs Body Size

Allow a 64 KiB stream window while sending a 1 MiB request body across multiple DATA frames; demonstrate the window replenishes and is **not** max body size. Then add a 512 KiB application body cap.

### Exercise G — Runtime SETTINGS Update

Client has 20 active streams; server lowers the setting from 64 to 10. Verify the client opens no new streams until active count falls below the new limit, while already-open valid streams keep completing.

### Exercise H — Graceful GOAWAY

Server receives SIGTERM while 5 streams are active. Drain with a deadline, reject new streams, let existing streams finish, then close the parent. Record last-stream-ID and determine which streams can safely retry per operation semantics.

### Exercise I — Rapid Reset and Stream Churn

In an authorized lab environment, open/reset streams rapidly at a bounded rate and measure CPU, allocations, active stream count, reset rate, GC, and EventLoop lag. Add a dedicated stream creation/reset rate limit; never generate unbounded traffic or target unauthorized environments.

### Exercise J — Header Limits and HPACK

Send requests with many headers/long values. Verify `maxHeaderListSize` and frame-codec error handling. Compare HPACK wire size with post-decompression header memory.

### Exercise K — One StreamBudget per Parent

Create two parent HTTP/2 connections, each with a budget of 3. Allow 6 active streams at the connection level, then add a global tenant budget of 4; verify the two connections together do not breach the tenant cap.

### Exercise L — EmbeddedChannel

Run `Http2StreamHandlerEmbeddedCheck`, adding tests for bodyless HEADERS+END_STREAM and DATA exceeding 1 MiB. Ensure outbound frames are ordered, END_STREAM is set properly, and the test releases every frame read from outbound.

## 30. Self-Check Questions

1. **Can one TCP HTTP/2 connection carry multiple streams?** Yes.
2. **Is an HTTP/2 stream a separate TCP socket?** No.
3. **Is Stream ID 0 used for HTTP requests?** No, it is reserved for connection-level frames.
4. **Are client-initiated stream IDs normally odd or even?** Odd.
5. **Can IDs be reused after a stream closes?** No.
6. **Does a half-closed stream count as active?** Yes.
7. **Does END_STREAM always close both directions of a stream?** No; it closes one direction.
8. **Does END_STREAM close the parent TCP Channel?** No.
9. **Does HEADERS with END_STREAM need DATA?** No.
10. **Can trailers finish a request?** Yes, via HEADERS with END_STREAM.
11. **How does RST_STREAM differ from HTTP 404?** One is a protocol reset, the other is an application response status.
12. **Who advertises SETTINGS_MAX_CONCURRENT_STREAMS?** The endpoint receiving peer-initiated streams sets the limit for the peer.
13. **Does limit 64 mean the server handles only 64 requests total?** No; it is per connection, requiring service-wide quotas.
14. **When lowering the setting while many streams are active, must all be reset?** Not by default; stop opening new streams.
15. **Is SETTINGS ACK a business ACK?** No.
16. **Is the flow-control window a max body size?** No.
17. **Does HTTP/2 use HTTP/1.1 Transfer-Encoding chunked?** No.
18. **What does `Http2MultiplexHandler` do?** Separates stream logic into child stream Channels.
19. **Does Http2StreamChannel always have an independent EventLoop?** No; it shares parent transport/executor resources.
20. **May blocking `Semaphore.acquire()` be called on the EventLoop?** No.
21. **What if a worker finishes after RST_STREAM?** Drop/do not write, clean up state/ByteBuf.
22. **Does GOAWAY reset only one stream?** No, it is connection-level draining control.
23. **In GOAWAY, do stream IDs greater than or less than lastStreamId allow safe protocol retries?** Streams greater than `lastStreamId` were unprocessed per the notice and may retry per policy; the rest have unknown outcomes.
24. **Does raising max streams always increase throughput?** No; it can increase latency/memory.
25. **Does measuring active count alone detect rapid resets?** No; open/reset rates are needed.
26. **What happens if you forget response DATA END_STREAM?** The stream stays active, the client hangs, and resources leak.
27. **Does resetting a stream roll back a transaction?** No.
28. **Does a pure-handler `EmbeddedChannel` test verify SETTINGS?** No.
29. **Is even-ID server push supported by all clients today?** No, many clients disable/restrict push.
30. **Why is TLS/ALPN needed?** To safely negotiate h2 over HTTPS and authenticate peers per policy.

## 31. HTTP/2 Stream Lifecycle Implementation Checklist

- [ ] Understand parent TCP Channel differs from child HTTP/2 stream Channel.
- [ ] Configure HTTP/2 frame codec and multiplexing in the right order.
- [ ] TLS + ALPN h2, or h2c prior knowledge only in appropriate environments.
- [ ] Distinguish stream ID 0, odd/even, and monotonic/no-reuse rules.
- [ ] Implement state logic for HEADERS, DATA, END_STREAM, trailing HEADERS, and RST_STREAM.
- [ ] Distinguish half-closed from closed; do not release active slots prematurely.
- [ ] Advertise sensible `SETTINGS_MAX_CONCURRENT_STREAMS` for peer-initiated streams.
- [ ] Client obeys remote SETTINGS and updates when settings change.
- [ ] Enforce application per-connection, per-tenant, and global concurrency budgets.
- [ ] Never block the EventLoop waiting for slots, writes, workers, or databases.
- [ ] Bounded pending queues, in-flight bytes, and request admission deadlines.
- [ ] DATA bodies have a dedicated total max bytes limit, distinct from flow-control windows.
- [ ] HTTP/2 stream-level and connection-level flow-control windows properly managed.
- [ ] Tight header list/HPACK settings, plus rate limits on stream churn/rapid resets.
- [ ] Policies for slow senders/receivers and long-lived streams.
- [ ] Proper ByteBuf/Http2DataFrame ownership on read, retain, forward, and release.
- [ ] On reset/timeout/child inactive: cancel tasks/timers and return quota once.
- [ ] Late worker results never write to closed streams or inactive parents.
- [ ] GOAWAY handled during graceful shutdown; no new streams opened while draining.
- [ ] Retries rely on HTTP/2 semantics plus idempotency/business outcomes, not stream IDs alone.
- [ ] EmbeddedChannel tests cover HEADERS-only, DATA, trailers, resets, and response END_STREAM.
- [ ] Integration tests cover many streams on **one** connection, limit updates, GOAWAY, and parent close.
- [ ] Metrics track active streams, half-closed durations, churn, reset rates, queues, memory, windows, and EventLoop lag.

## 32. Summary

**An HTTP/2 stream is a logical exchange session within a TCP connection, with its own stream ID and lifecycle.** HEADERS opens a stream; DATA transfers content; END_STREAM closes one direction; RST_STREAM can terminate a stream early; GOAWAY coordinates stopping new streams at the connection level. Both `open` and `half-closed` states count toward the active-stream limit. Consequently, **a finished request does not mean the stream stopped holding resources** while its response is still running.

`SETTINGS_MAX_CONCURRENT_STREAMS` lets an endpoint advertise a limit on **peer-initiated streams**, without replacing flow-control windows, memory quotas, bounded worker queues, per-tenant admission, deadlines, or rate limiting. In Netty, `Http2FrameCodecBuilder` and `Http2MultiplexHandler` manage the parent connection and child stream Channels; the application must still implement lifecycle cleanup, ByteBuf ownership, cancellation, and graceful GOAWAY properly. Combining `EmbeddedChannel` for stream handlers with multi-stream integration tests, metrics, and load testing lets you harness multiplexing without turning an HTTP/2 connection into a resource-exhaustion hazard.
