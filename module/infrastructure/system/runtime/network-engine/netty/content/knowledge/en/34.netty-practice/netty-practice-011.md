# Building an HTTP Streaming Endpoint or WebSocket Server

## Practice Objectives

In this lesson, you build an HTTP endpoint that streams data in chunks using Netty. The endpoint returns a Server-Sent Events (SSE) stream, sending one event per second and ending after ten events. Through this, you practice how Netty decodes HTTP, organizes `ChannelPipeline`, writes data asynchronously, manages `Channel` lifecycle, and pauses emission when a client reads slowly.

After completing it, you can:

- Explain the path of an HTTP request and response through `ChannelPipeline`.
- Distinguish HTTP streaming from WebSocket and choose the right approach for a data stream.
- Create an `HttpResponse`, write multiple `HttpContent` chunks, and terminate the response with `LastHttpContent`.
- Allocate `ByteBuf` properly and understand when buffer ownership transfers to Netty.
- Use `EventLoop` to schedule lightweight work, handle backpressure, and clean up tasks when the channel closes.
- Test handlers with `EmbeddedChannel` and identify what must not run on the EventLoop.

## 1. Choosing HTTP Streaming or WebSocket

HTTP streaming keeps an HTTP response open and sends content in multiple parts. With SSE, the server pushes unidirectional events to the browser in a text format. The browser can use `EventSource` to receive events and automatically reconnect when the connection drops.

WebSocket begins with an HTTP handshake and then upgrades the connection into a bidirectional channel. Both client and server can send frames at any time. The application must design its own heartbeat, handle reconnects, and bound queued outbound data.

| Requirement | Appropriate Choice | Reason |
|---|---|---|
| Server pushes order status, progress, or notifications to browser | SSE | Unidirectional, uses HTTP, and has built-in reconnect in `EventSource` |
| Client and server exchange continuously, e.g., chat or live collaboration | WebSocket | Bidirectional over the same connection after handshake |
| Browser sends a standard HTTP request and server returns a long response | HTTP streaming | Preserves HTTP request/response semantics |

In the main section, we build an SSE endpoint at `GET /events`. The final section shows how to switch the pipeline to WebSocket if product requirements call for bidirectional communication.

## 2. Pipeline Design and Processing Flow

The server uses an `NioEventLoopGroup` to accept connections and a worker group to handle I/O for accepted channels. Each channel is bound to an EventLoop; I/O callbacks for that channel execute sequentially on its corresponding EventLoop.

```mermaid
flowchart LR
    C[HTTP client] -->|TCP bytes| S[SocketChannel]
    S --> TLS[Optional: SslHandler]
    TLS --> CODEC[HttpServerCodec]
    CODEC --> H[SseHandler]
    H -->|HttpResponse and HttpContent| CODEC
    CODEC -->|HTTP bytes| S
    S --> C
```

The pipeline is assembled in inbound order: TLS, HTTP codec, then business handler. Inbound data travels from head to tail. When `SseHandler` calls `ctx.writeAndFlush(...)`, outbound data travels backward through preceding handlers; `HttpServerCodec` encodes HTTP objects into bytes before sending over the socket.

`HttpServerCodec` handles both request decoding and response encoding. We do not add `HttpObjectAggregator` to this SSE pipeline: the aggregator merges request parts into a complete message and could buffer large amounts of data. The endpoint only needs to read the request line and headers, while the response will be streamed in multiple chunks.

## 3. Creating the HTTP Server

The examples use Netty 4.1.x. Use the same Netty version managed by your project's build; the minimal dependency for the HTTP codec is `netty-codec-http`.

```xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-codec-http</artifactId>
    <version>${netty.version}</version>
</dependency>
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-handler</artifactId>
    <version>${netty.version}</version>
</dependency>
```

The Java snippets below use the following core Netty imports; tests use JUnit 5:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.*;
import io.netty.handler.codec.http.websocketx.*;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.util.CharsetUtil;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
```

Create the server with a boss group accepting connections and a worker group serving channels:

```java
public final class SseServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap();
            bootstrap.group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        ChannelPipeline pipeline = channel.pipeline();
                        pipeline.addLast("http", new HttpServerCodec());
                        pipeline.addLast("sse", new SseHandler());
                    }
                });

            Channel serverChannel = bootstrap.bind(8080).sync().channel();
            System.out.println("SSE server listening on port 8080");
            serverChannel.closeFuture().sync();
        } finally {
            workerGroup.shutdownGracefully().sync();
            bossGroup.shutdownGracefully().sync();
        }
    }
}
```

`bind(...).sync()` waits for binding to complete on the server startup thread. Never put this kind of blocking wait inside a handler running on an EventLoop. When the server stops, both groups are shut down to release threads and resources.

## 4. Writing the SSE-Emitting Handler

SSE requires a response with content type `text/event-stream`. Each event ends with a blank line. In this example, each event has `id`, `event`, and `data`; the HTTP response uses chunked transfer encoding because the total response size is unknown upfront.

```java
public final class SseHandler extends SimpleChannelInboundHandler<HttpObject> {
    private static final int MAX_EVENTS = 10;

    private boolean streaming;
    private boolean waitingForWritable;
    private int sentEvents;
    private ScheduledFuture<?> nextWrite;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, HttpObject message) {
        if (!(message instanceof HttpRequest)) {
            // Request HttpContent is auto-released by SimpleChannelInboundHandler.
            return;
        }
        HttpRequest request = (HttpRequest) message;

        if (!request.decoderResult().isSuccess()) {
            reject(ctx, HttpResponseStatus.BAD_REQUEST);
            return;
        }

        if (streaming) {
            // A streaming response is already open; do not accept a second request on this channel.
            ctx.close();
            return;
        }

        if (!HttpMethod.GET.equals(request.method())) {
            reject(ctx, HttpResponseStatus.METHOD_NOT_ALLOWED);
            return;
        }

        if (!"/events".equals(request.uri())) {
            reject(ctx, HttpResponseStatus.NOT_FOUND);
            return;
        }

        if (HttpUtil.getContentLength(request, 0) > 0
                || HttpUtil.isTransferEncodingChunked(request)) {
            reject(ctx, HttpResponseStatus.BAD_REQUEST);
            return;
        }

        streaming = true;
        HttpResponse response = new DefaultHttpResponse(
            HttpVersion.HTTP_1_1, HttpResponseStatus.OK);
        response.headers().set(HttpHeaderNames.CONTENT_TYPE,
            "text/event-stream; charset=UTF-8");
        response.headers().set(HttpHeaderNames.CACHE_CONTROL, "no-cache");
        response.headers().set("X-Accel-Buffering", "no");
        HttpUtil.setTransferEncodingChunked(response, true);
        // Finite demo: close connection after the final event.
        HttpUtil.setKeepAlive(response, false);

        ctx.writeAndFlush(response).addListener(future -> {
            if (future.isSuccess()) {
                writeNextEvent(ctx);
            } else {
                ctx.close();
            }
        });
    }

    private void writeNextEvent(ChannelHandlerContext ctx) {
        if (!streaming || !ctx.channel().isActive()) {
            return;
        }

        if (!ctx.channel().isWritable()) {
            // Wait for outbound buffer to drop below the low water mark.
            waitingForWritable = true;
            return;
        }

        waitingForWritable = false;
        int eventId = ++sentEvents;
        String event = "id: " + eventId
            + "\nevent: tick"
            + "\ndata: Netty event " + eventId
            + "\n\n";

        ChannelFuture chunkFuture = ctx.writeAndFlush(
            new DefaultHttpContent(
                Unpooled.copiedBuffer(event, CharsetUtil.UTF_8)));

        if (eventId == MAX_EVENTS) {
            chunkFuture.addListener(future -> {
                if (future.isSuccess()) {
                    ctx.writeAndFlush(LastHttpContent.EMPTY_LAST_CONTENT)
                        .addListener(ChannelFutureListener.CLOSE);
                } else {
                    ctx.close();
                }
            });
            return;
        }

        chunkFuture.addListener(future -> {
            if (!future.isSuccess()) {
                streaming = false;
                ctx.close();
                return;
            }
            if (streaming && ctx.channel().isActive()) {
                nextWrite = ctx.executor().schedule(() -> {
                    nextWrite = null;
                    writeNextEvent(ctx);
                }, 1, TimeUnit.SECONDS);
            }
        });
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        if (ctx.channel().isWritable() && waitingForWritable) {
            waitingForWritable = false;
            writeNextEvent(ctx);
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        streaming = false;
        if (nextWrite != null) {
            nextWrite.cancel(false);
            nextWrite = null;
        }
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        cause.printStackTrace();
        streaming = false;
        if (nextWrite != null) {
            nextWrite.cancel(false);
            nextWrite = null;
        }
        ctx.close();
    }

    private static void reject(ChannelHandlerContext ctx,
                               HttpResponseStatus status) {
        FullHttpResponse response = new DefaultFullHttpResponse(
            HttpVersion.HTTP_1_1, status);
        HttpUtil.setContentLength(response, 0);
        HttpUtil.setKeepAlive(response, false);
        if (HttpResponseStatus.METHOD_NOT_ALLOWED.equals(status)) {
            response.headers().set("Allow", HttpMethod.GET.name());
        }
        ctx.writeAndFlush(response).addListener(ChannelFutureListener.CLOSE);
    }
}
```

### Key Points to Understand in the Handler

**The response is sent in multiple parts.** `DefaultHttpResponse` sends the status and headers. Each `DefaultHttpContent` carries a chunk of body content. `LastHttpContent.EMPTY_LAST_CONTENT` signals that the response has ended; omitting this terminator may leave the client waiting for more data and prevent proper protocol completion.

**HTTP chunk boundaries are not SSE event boundaries.** An HTTP chunk can contain one or more parts of application data. Clients parse SSE based on lines and blank lines inside the payload, not based on how HTTP splits chunks on the wire.

**Do not block the EventLoop.** `ctx.executor().schedule(...)` schedules lightweight event emission on the channel's EventLoop. Never use `Thread.sleep`, synchronous database queries, large file reads, synchronous HTTP calls, or long computation loops inside a handler. Time-consuming work must be offloaded to a bounded executor; once results are ready, dispatch the write back to the EventLoop via `ctx.executor().execute(...)` and check that the channel is still active.

**Respect ByteBuf ownership.** `Unpooled.copiedBuffer(...)` creates a new buffer. When passing `DefaultHttpContent` into `writeAndFlush`, message ownership transfers to the Netty pipeline; the handler must not release that buffer after writing. For inbound messages handled by `SimpleChannelInboundHandler`, Netty auto-releases the message after `channelRead0`. If an inbound `ByteBuf` must be kept past the callback, `retain()` it at the right time and `release()` it when done.

**Backpressure is checked before creating the next chunk.** `Channel.isWritable()` reflects outbound buffer state relative to write buffer watermarks. When the channel is not writable, the handler pauses emission; `channelWritabilityChanged` resumes when the buffer drops below the allowed threshold. This prevents continuing to push data into a slow-reading connection. In production systems, add wait-time limits, queued data limits, policies to drop/coalesce stale events, and metrics for slow clients.

**Tasks must terminate alongside the channel.** Scheduled tasks are cancelled in `channelInactive` and `exceptionCaught`. Failing to clean up tasks can keep references to the handler or channel alive after the client disconnects.

## 5. Running and Observing the Endpoint

Start `SseServer`, then open another terminal and run:

```bash
curl -i -N http://localhost:8080/events
```

`-N` tells curl not to buffer output on the client side. You will receive a `200 OK` response, content type `text/event-stream`, and ten events spaced roughly one second apart. After the final event, the server sends `LastHttpContent` and closes the connection.

In a browser, you can test with:

```javascript
const source = new EventSource("http://localhost:8080/events");

source.addEventListener("tick", (event) => {
  console.log(event.lastEventId, event.data);
});

source.onerror = (error) => {
  console.log("SSE connection state:", source.readyState, error);
};
```

`EventSource` automatically attempts to reconnect when the stream ends or drops. The current example server always restarts from event id `1`; to resume from the exact position, the application needs to read the `Last-Event-ID` header and stream from the corresponding event onward. When deploying behind a reverse proxy, check whether the proxy buffers responses or enforces an overly short idle timeout. The `X-Accel-Buffering: no` header helps disable buffering on Nginx when configuration permits.

The illustrative endpoint uses HTTP/1.1 and chunked transfer encoding. With HTTP/2, do not send the `Transfer-Encoding: chunked` header; use appropriate HTTP/2 codecs/frame APIs instead. TLS must also be configured in the pipeline before the HTTP codec.

## 6. Testing the Handler with EmbeddedChannel

`EmbeddedChannel` allows feeding messages into the pipeline and reading outbound messages without opening real sockets. We can verify the status, chunked header, and first chunk:

```java
class SseHandlerTest {
    @Test
    void streamsEventsForEventsRoute() {
        EmbeddedChannel channel = new EmbeddedChannel(new SseHandler());

        channel.writeInbound(new DefaultHttpRequest(
            HttpVersion.HTTP_1_1, HttpMethod.GET, "/events"));

        HttpResponse response = channel.readOutbound();
        assertEquals(HttpResponseStatus.OK, response.status());
        assertEquals("chunked", response.headers().get(
            HttpHeaderNames.TRANSFER_ENCODING));

        HttpContent firstChunk = channel.readOutbound();
        assertTrue(firstChunk.content().toString(CharsetUtil.UTF_8)
            .contains("event: tick"));
        firstChunk.release();

        channel.finishAndReleaseAll();
    }

    @Test
    void rejectsUnknownRoute() {
        EmbeddedChannel channel = new EmbeddedChannel(new SseHandler());

        channel.writeInbound(new DefaultHttpRequest(
            HttpVersion.HTTP_1_1, HttpMethod.GET, "/missing"));

        FullHttpResponse response = channel.readOutbound();
        assertEquals(HttpResponseStatus.NOT_FOUND, response.status());
        response.release();

        channel.finishAndReleaseAll();
    }
}
```

In the first test, `EmbeddedChannel` runs the listener writing headers and the first chunk immediately inside the pipeline; the scheduled task for the next chunk is not due yet. The test releases the read chunk and calls `finishAndReleaseAll()` to clean up remaining messages. When extending tests for backpressure or emission schedules, use the time/task control features of your Netty version or extract the event emitter into a test-controllable component.

Beyond unit tests, manually verify the following scenarios:

- Client disconnects mid-stream: scheduled task must be cancelled and no further writes may occur on the closed channel.
- Slow-reading client: handler stops emitting when the channel becomes unwritable and resumes when it becomes writable again.
- Request with wrong method, wrong path, or a body: server returns the appropriate status and closes the connection.
- Multiple concurrent clients: each client maintains independent streaming state; one slow client must not stall the EventLoop for other clients.

## 7. Enabling TLS for HTTP Streaming

For HTTPS, build `SslContext` once during server startup and add `SslHandler` before `HttpServerCodec`:

```java
SslContext sslContext = SslContextBuilder
    .forServer(certificateFile, privateKeyFile)
    .build();

// Inside ChannelInitializer:
pipeline.addLast("tls", sslContext.newHandler(channel.alloc()));
pipeline.addLast("http", new HttpServerCodec());
pipeline.addLast("sse", new SseHandler());
```

`SslHandler` decrypts TLS before bytes reach the HTTP codec and encrypts responses before data leaves the socket. Certificate and private key paths must come from secure deployment configuration. Never create a new `SslContext` per connection; context initialization is expensive and should happen once and be reused.

## 8. WebSocket Server Variant

If clients need to send and receive data continuously, WebSocket can be used. The pipeline must aggregate the HTTP handshake into a `FullHttpRequest` before processing the upgrade. `HttpObjectAggregator` in the example is bounded at 64 KiB to prevent unbounded request aggregation.

```java
pipeline.addLast("http", new HttpServerCodec());
pipeline.addLast("http-aggregate", new HttpObjectAggregator(64 * 1024));
pipeline.addLast("websocket", new WebSocketServerProtocolHandler("/ws"));
pipeline.addLast("frames", new SimpleChannelInboundHandler<WebSocketFrame>() {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, WebSocketFrame frame) {
        if (frame instanceof TextWebSocketFrame) {
            TextWebSocketFrame textFrame = (TextWebSocketFrame) frame;
            ctx.writeAndFlush(new TextWebSocketFrame("echo: " + textFrame.text()));
        }
    }
});
```

`WebSocketServerProtocolHandler` executes the handshake and handles protocol control frames. Downstream handlers process data frames, here simply echoing text frames. Because `SimpleChannelInboundHandler` is used, inbound frames are automatically released after the callback. If passing a frame's content to an async task, retain the data being kept and release it once the task completes.

Browser test client:

```javascript
const socket = new WebSocket("ws://localhost:8080/ws");

socket.addEventListener("open", () => socket.send("hello Netty"));
socket.addEventListener("message", (event) => console.log(event.data));
```

When deploying over TLS, use `wss://` and place `SslHandler` before `HttpServerCodec`, just like an HTTPS pipeline. In production WebSockets, authenticate during the handshake, limit frame sizes, configure idle timeouts, track ping/pong, and handle client reconnects. Never send unbounded data when the channel is not writable.

## 9. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Client receives headers but no events | Handler never called `writeAndFlush`, task not scheduled, or channel closed | Inspect header write future, `channelActive`, `channelInactive`, and scheduled tasks |
| Client hangs even though server sent data | Missing `LastHttpContent`, proxy buffering responses, or response not flushed | Verify response termination, test with `curl -N`, and inspect proxy config |
| Memory grows when client reads slowly | Producer keeps writing to outbound buffer or unbounded app queue | Monitor `channel.isWritable()`, watermarks, and queued byte counts |
| `IllegalReferenceCountException` | Buffer read/written after release, or retained without release | Trace ownership transfers; check every retain/release branch |
| EventLoop delayed across many connections | Handler is blocking or doing heavy CPU work | Take thread dumps, measure handler duration, and offload slow tasks to bounded executor |
| WebSocket handshake fails | Wrong path, missing aggregator, proxy stripping Upgrade header, or wrong TLS scheme | Check HTTP handshake status, Upgrade header, and proxy configuration |

## 10. Extension Exercises and Completion Criteria

1. Replace the sample data with order status events; each event has a stable `id` and JSON payload.
2. Read `Last-Event-ID` to resume the stream from the next event after reconnect.
3. Add a time limit for how long a client can stay unwritable; close the channel when exceeded.
4. Set an explicit `WriteBufferWaterMark` and observe when `channelWritabilityChanged` fires.
5. Write tests for wrong HTTP method, requests with a body, client disconnect, and scheduled task cancellation.
6. Enable TLS, then verify the client connects over HTTPS.
7. If choosing WebSocket, add multi-client broadcasting, ping/pong, handshake authentication, and frame limits.

This practice meets its criteria when the server serves the right route, emits multiple events over time, terminates the response validly, cleans up scheduled tasks on channel close, respects writable state, and has `EmbeddedChannel` tests for both success flows and invalid requests. You should be able to explain why handlers do not block the EventLoop and who is responsible for releasing every `ByteBuf` along all implemented paths.
