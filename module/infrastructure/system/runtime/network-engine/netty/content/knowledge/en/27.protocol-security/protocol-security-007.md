# Slow Clients, Slow Requests, and Message Completion Deadlines

## 1. Problem: The Connection Stays Alive, Yet the Message Never Finishes

A TCP server written with Netty typically accepts many `Channel`s across a limited number of `EventLoop`s. TCP is a byte stream: one `channelRead()` call may carry part of a message, multiple messages, or the tail of a previous message. Therefore, the decoder must buffer incomplete data until a full frame arrives.

A **slow client** can read responses very slowly, causing outbound data to pile up, or send data too slowly. A **slow request** is a request that starts yet stalls abnormally in one phase—for example, between the first byte and completing headers/body, or while awaiting business work. At the HTTP layer, trickling headers to keep many connections open is commonly called *Slowloris*. The same problem happens in custom TCP protocols: a client declares a 16 KiB payload and sends one byte every few seconds.

For example, a TCP protocol with a 4-byte big-endian length and payload:

```text
00 00 40 00    # declares 16,384 bytes
50             # first payload byte ('P')
...            # waits a very long time before sending the next byte
```

If the server only checks `Channel.isActive()` or time **without new bytes**, a client can keep the connection alive by sending one byte before each idle timeout expires. `ByteToMessageDecoder` keeps holding the pending data; many such connections can consume memory, file descriptors, session state, and processing time.

The goal of this lesson in the **Protocol Protection** chapter is to bound **size**, **completion time**, **rate/work volume**, and **outbound memory**, while never blocking the EventLoop and never mistakenly closing legitimately slow clients.

## 2. Distinguishing Four Types of Deadlines

| Limit | Measurement Starts | Expiration Condition | What It Protects |
| --- | --- | --- | --- |
| **Idle/gap timeout** | From last read/write | No activity for N seconds | Completely stalled connections |
| **Absolute message deadline** | From the **first byte of a frame** | Frame still incomplete after N seconds, even if bytes keep arriving | Clients trickling bytes to hold partial frames open |
| **Request processing timeout** | Once full request arrives and enters business logic | Processing/dependency wait takes too long | Workers, DB pools, memory, and pending requests |
| **Write/response timeout** | When writing a response begins | Write operation does not finish within deadline | Output backlogs and stuck write operations |

Some protocols also need a **first-byte deadline** from connection accept or TLS handshake completion until the first application byte. An absolute message deadline starts on the first byte of a frame, so it does **not** by itself catch a client holding a socket open without sending any bytes at all.

Consider three cases:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Netty server
    Note over C,S: A. Client stops sending
    C->>S: 2 header bytes
    Note over S: 10 s with no new bytes → idle timeout
    Note over C,S: B. Trickling client
    C->>S: 2 header bytes
    loop Every 4 seconds
        C->>S: 1 next byte
    end
    Note over S: 10 s idle never expires; 5 s deadline must close partial frame
    Note over C,S: C. Client sends full frame
    C->>S: 4-byte length + payload
    S-->>C: Response
```

**Important distinction:** `IdleStateHandler` and `ReadTimeoutHandler` help detect periods with no read activity, yet if placed **before the decoder**, trickling bytes continually reset the timer. Placing them **after the decoder** measures activity of completed frames, which is still **time since the last complete read**, not a dedicated deadline for **each frame under assembly**. A new frame starting right after an old frame and then stalling could time out at an instant unrelated to the first byte of that new frame. For strict semantics, manage deadlines where frame-assembly state is known.

## 3. Netty Tools Protecting Each Layer

| Tool | Primary Purpose | What It Does Not Solve Alone |
| --- | --- | --- |
| `ChannelOption.CONNECT_TIMEOUT_MILLIS` | Client TCP connect handshake timeout | Slow requests after connecting |
| `SslHandler.setHandshakeTimeoutMillis(...)` | Deadline to finish TLS handshake | Application request completion deadlines |
| `IdleStateHandler` | Emits `IdleStateEvent` on reader/writer/all idle | Deciding to close or quotas; does not enforce absolute deadlines |
| `ReadTimeoutHandler` | Throws `ReadTimeoutException` and closes channel on prolonged read silence | Trickled bytes if timer resets on each chunk |
| `LengthFieldBasedFrameDecoder(maxFrameLength, ...)` | Splits frames by length field and bounds total frame length | Time spent waiting for a complete frame |
| `DelimiterBasedFrameDecoder`, `LineBasedFrameDecoder` | Bounds message size up to delimiter | Time spent waiting for delimiter |
| `HttpServerCodec` / `HttpObjectAggregator` | Bounds HTTP headers/chunks/bodies per config | Time-based slow HTTP requests across all phases |
| `WriteTimeoutHandler` | Timeout for incomplete write operations | Whether the application peer actually **read** the data |
| `WriteBufferWaterMark` and `Channel.isWritable()` | Observes channel write-buffer pressure | Global server resources or app-managed queues |

No single default handler protects completely against every slow-client pattern. Each mechanism must be positioned properly and combined with quotas, connection caps, business deadlines, and rejection policies.

## 4. Designing Policy for a TCP Protocol

Suppose the server receives messages structured as:

```text
 +-------------------+---------------------------+
 | length: uint32 BE | payload: length bytes     |
 +-------------------+---------------------------+
```

Choose illustrative policies:

- **Max payload:** 16 KiB per frame, zero length disallowed.
- **Read inactivity:** close if 10 seconds pass with no bytes reaching `IdleStateHandler`.
- **Frame completion:** from the first byte of the 4-byte header to the last byte of payload, at most 5 seconds.
- **Outbound responses:** write operations may not stall over 5 seconds; write buffer uses 32/64 KiB low/high watermarks.
- **Business load:** lightweight handling on the EventLoop; any synchronous JDBC/HTTP must move to a bounded-concurrency executor with separate deadlines and quotas.

These numbers are for exercise purposes only. In production, measure RTT, request-size distributions, mobile conditions, and p99 latency to pick thresholds. A fixed 5-second deadline for 16 KiB implicitly requires a minimum average throughput; legitimately slow networks may require size-scaled or request-type deadlines.

## 5. Netty 4.1 Example: Decoder with Absolute Deadline

`LengthFieldBasedFrameDecoder` handles size limits but has no built-in "from first byte of this frame to last byte" deadline. To demonstrate exact measurement scope, the example below builds a small `ByteToMessageDecoder`:

1. As soon as the decoder sees the first byte of a frame, record start time and schedule a close if expired.
2. If fewer than 4 header bytes or incomplete payload are available, keep assembly state and return.
3. When more bytes arrive later, **do not reset** the start time; before decoding further, also check elapsed time with a monotonic clock.
4. Once the frame completes, emit the `ByteBuf` downstream and cancel the timer; if the buffer holds another frame, Netty invokes `decode()` again to start an independent deadline.
5. When the channel closes or the handler is removed, cancel any remaining timer.

The example is a minimal TCP server using UTF-8 payloads and returning replies in the same format. Code uses Netty 4.1 APIs:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;
import io.netty.handler.timeout.WriteTimeoutHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class SlowClientProtectedServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();

                        // Monitor incoming bytes before passing into decoder.
                        p.addLast("readIdle",
                            new IdleStateHandler(10, 0, 0, TimeUnit.SECONDS));
                        p.addLast("frame", new DeadlineFrameDecoder());

                        // Outbound handler must precede business handler
                        // to observe ctx.writeAndFlush(...) from business.
                        p.addLast("writeTimeout",
                            new WriteTimeoutHandler(5, TimeUnit.SECONDS));
                        p.addLast("guard", new GuardHandler());
                        p.addLast("service", new ReplyHandler());
                    }
                });

            Channel listening = server.bind(9000).sync().channel();
            System.out.println("Listening on 9000");
            listening.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class DeadlineFrameDecoder
            extends ByteToMessageDecoder {
        private static final int MAX_PAYLOAD = 16 * 1024;
        private static final long MAX_NANOS =
            TimeUnit.SECONDS.toNanos(5);

        // All this state belongs to the channel's EventLoop.
        private int payloadLength = -1; // -1 means awaiting header.
        private boolean assembling;
        private long startedNanos;
        private ScheduledFuture<?> deadline;

        @Override
        protected void decode(
                ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {
            if (!in.isReadable()) {
                return;
            }

            if (!assembling) {
                assembling = true;
                startedNanos = System.nanoTime();
                deadline = ctx.executor().schedule(() -> {
                    if (assembling) {
                        // Fires even if no new bytes arrive.
                        ctx.close();
                    }
                }, 5, TimeUnit.SECONDS);
            }

            // Independent of whether EventLoop delayed firing the timer.
            if (System.nanoTime() - startedNanos >= MAX_NANOS) {
                ctx.close();
                return;
            }

            if (payloadLength == -1) {
                if (in.readableBytes() < 4) {
                    return; // Header incomplete.
                }

                long rawLength = in.getUnsignedInt(in.readerIndex());
                if (rawLength == 0) {
                    throw new CorruptedFrameException("Zero-length frame");
                }
                if (rawLength > MAX_PAYLOAD) {
                    throw new TooLongFrameException(
                        "Frame payload too large: " + rawLength);
                }

                in.skipBytes(4);
                payloadLength = (int) rawLength;
            }

            if (in.readableBytes() < payloadLength) {
                return; // Trickled bytes do not reset deadline.
            }

            // readRetainedSlice() transfers frame ownership downstream.
            out.add(in.readRetainedSlice(payloadLength));
            payloadLength = -1;
            cancelDeadline(); // Frame complete; do not keep old timer.
        }

        private void cancelDeadline() {
            assembling = false;
            startedNanos = 0;
            if (deadline != null) {
                deadline.cancel(false);
                deadline = null;
            }
        }

        @Override
        protected void decodeLast(
                ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {
            // Connection closed mid-frame: discard partial cumulation bytes.
            cancelDeadline();
        }

        @Override
        protected void handlerRemoved0(ChannelHandlerContext ctx) {
            cancelDeadline();
        }
    }

    private static final class GuardHandler
            extends ChannelInboundHandlerAdapter {
        @Override
        public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
            if (evt instanceof IdleStateEvent
                    && ((IdleStateEvent) evt).state() == IdleState.READER_IDLE) {
                System.err.println("Reader idle > 10 seconds");
                ctx.close();
                return;
            }
            ctx.fireUserEventTriggered(evt);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            // Real apps classify and count violations, avoiding log floods.
            System.err.println("Protocol/transport error: " + cause);
            ctx.close();
        }
    }

    private static final class ReplyHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
            if (!ctx.channel().isWritable()) {
                // Demo policy: close clients that cannot keep up with output.
                ctx.close();
                return;
            }

            String request = frame.toString(StandardCharsets.UTF_8);
            String response = "PING".equals(request) ? "PONG" : "ERR";
            byte[] body = response.getBytes(StandardCharsets.UTF_8);

            ByteBuf outbound = ctx.alloc().buffer(4 + body.length);
            outbound.writeInt(body.length);
            outbound.writeBytes(body);
            ctx.writeAndFlush(outbound)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }
    }
}
```

### Examining the Choices in the Example

**When does the deadline start?** When the first byte of a frame reaches the decoder. It covers both waiting for the 4-byte header and the payload. If a client sends multiple complete frames in one TCP read, the decoder opens/closes a deadline for each frame in turn; an immediately complete frame does not lose an extra 5 seconds.

**Why use both a timer and `System.nanoTime()`?** The timer closes the session even if no further bytes arrive. Checking elapsed time on every `decode()` prevents accepting an expired frame merely because the EventLoop ran the timer late. `System.nanoTime()` measures elapsed time rather than wall-clock `currentTimeMillis()`, which can jump.

**Why cancel the timer?** Every pending `ScheduledFuture` holds a callback and can keep references to context/channel. The decoder releases the handle when a frame finishes or on removal/close. Once the server knows a connection is unrecoverable in that session, it stops waiting for bytes.

**Who owns the `ByteBuf`?** `readRetainedSlice()` creates a view with an incremented reference count for forwarding. `SimpleChannelInboundHandler<ByteBuf>` auto-releases that reference after `channelRead0()` by default. If passing the frame to an async task, call `retain()` again before the callback returns and `release()` the matching number of times, or copy data into a DTO. Never hold the decoder's cumulation buffer on another thread.

**Why didn't the decoder use `LengthFieldBasedFrameDecoder`?** Because the exercise requires knowing the *exact arrival time of the first byte of each frame* and assembly state to enforce the deadline. In production systems, you can encapsulate the policy in a dedicated decoder or state machine beside an existing codec, while ensuring exact byte-arrival order and handling partial frames cleanly.

**Example limitations:** The business code is kept trivial to keep the EventLoop clear. It lacks global server connection caps, per-IP quotas, authentication/TLS, request concurrency limits, detailed metrics, graceful draining, or retry policies. Add those according to your deployment environment.

## 6. Defending Against Slow Requests at Other Stages

An absolute frame-completion deadline is only one layer. Look at the entire request lifecycle:

```mermaid
flowchart LR
    A["TCP Accept"] --> B["TLS handshake<br/>timeout"]
    B --> C["Wait first byte<br/>first-byte timeout"]
    C --> D["Read header/body<br/>size + total deadline"]
    D --> E["Business processing<br/>timeout + quota"]
    E --> F["Write response<br/>watermark + timeout"]
    F --> G["Keep or close session<br/>idle/keepalive"]
```

| Stage | Risk | How to Bound |
| --- | --- | --- |
| Accept/handshake | Client opens many connections without finishing TLS | Connection limits, handshake timeouts, pre-auth quotas |
| Awaiting first byte | Client holds socket silent | Reader idle/first-byte deadline from session-ready mark |
| Headers | Trickling headers byte by byte, too many fields | Total header deadline, max header size, max field count |
| Body/frame | Declaring valid length then trickling indefinitely | Max length + deadline from first byte + optional min throughput |
| Business logic | DB queries or external API calls hang | Execution deadlines, pools/bulkheads, in-flight request caps |
| Response | Client stops reading or reads very slowly | Watermarks, outbound quotas, write timeouts, close overloaded connections |
| Keep-alive | Connections idle for long periods with no requests | Idle timeouts and concurrent connection caps |

In HTTP, **header/body size** and **header/body completion time** are separate settings. `HttpServerCodec` or `HttpObjectAggregator` can enforce size limits, yet a request failing to finish within allowed time still needs timeout policies. For HTTP chunked, WebSocket fragmented messages, or multiplexed streams like HTTP/2, apply deadlines/quotas to the right **message or stream unit**, never assuming each `channelRead()` equals one complete request. Stream-level deadlines must be independent of connection timeouts when many streams share one socket.

If the server intentionally pauses `AUTO_READ` to apply backpressure, incomplete-frame deadlines need a clear policy: continue ticking and possibly close, or pause while the **server itself** stopped reading. Without distinguishing this, legitimate clients may be closed due to server-induced delays.

## 7. Slow Clients on the Response-Read Side and Backpressure

Slow clients do not just trickle requests. A client reading very slowly can force the server to buffer large amounts of outbound data in memory. A succeeded write `ChannelFuture` only confirms the write at the Netty/transport layer per its semantics; it **does not prove the client read or processed the response**.

Suppose a server tries to push 10,000 events/second to a client reading only 100 events/second. If the app keeps calling `writeAndFlush()` for every event and queuing extras internally, memory can grow even when request decoding is well protected.

Coordinated mechanisms to use:

1. Configure `WriteBufferWaterMark(low, high)` and watch `channel.isWritable()`/`channelWritabilityChanged()`. This reflects only pending bytes in Netty's write buffer; it does not cap app-managed queues.
2. Cap **pending messages/bytes** per channel and server-wide. When exceeded, choose a policy: pause data producers, throttle, drop non-critical messages, or close the slow connection.
3. Respect `WriteTimeoutHandler`, yet do not confuse write timeouts with application ACK timeouts. Small amounts of data can succeed writing into socket buffers even if the client stopped reading; the stall surfaces only when buffers fill or protocol ACKs go missing.
4. Monitor `pending outbound bytes`, queued message counts, write latency, p95/p99, and time spent `!isWritable()`. Set prolonged-unwritable close thresholds if SLA requires.
5. Never use `Thread.sleep()`, `Future.sync()`, `CompletableFuture.join()`, or blocking JDBC on the EventLoop to "wait for the client to read"; that stalls all channels sharing that EventLoop.

In the Java example, `ReplyHandler` closes the connection immediately when `!isWritable()` as a simple illustrative rejection policy. Real systems may tolerate brief overload with a recovery deadline, yet still need hard quotas to prevent unbounded data accumulation.

## 8. Why Increasing Timeouts or Connection Limits Does Not Fix the Problem

Suppose each channel may hold up to 16 KiB of incomplete payload. Across 10,000 channels each holding a partial frame, payload memory alone can reach roughly 156 MiB (about 164 MB decimal), **not counting** internal buffers, headers, channel metadata, sockets, timers, and other queues. Raising timeouts from 5 to 60 seconds extends how long resources are held. Raising `maxConnections` without quotas and deadlines further amplifies the risk.

A practical protection policy needs multiple independent bounds:

- **Per-frame:** max bytes and completion time.
- **Per-channel:** in-flight requests, undecoded bytes, pending write bytes, idle state, and resource budgets.
- **Per-client/per-IP/per-identity:** connection caps, request rates, concurrency, and post-auth quotas; behind proxies/CDNs, verify trusted sources before relying on client-address headers.
- **Server-wide:** socket/file descriptor caps, heap and direct memory, threads/queues, CPU, database connection pools, error rates, and shedding policies.
- **By priority:** distinct deadlines can apply to large requests, mobile networks, or file transfers, while always maintaining a reasonable ceiling.

Never handle overload by assigning a new `EventExecutorGroup` per channel or spawning a thread per client. Heavy business tasks need a shared bounded executor, bounded queues, timeouts, and explicit rejection mechanisms.

## 9. Test Scenarios to Prove

| Test | Expected Behavior |
| --- | --- |
| Send full header and payload under 5 seconds | Decoder emits one frame, returns valid reply |
| Split frame across multiple TCP packets under 5 seconds | Processed cleanly; TCP packets not confused with frames |
| Send first 1–2 bytes then stop completely | Closes on 5-second absolute deadline, even before 10-second idle |
| Send 1 byte every 4 seconds | Still closes around 5-second deadline from first byte; never reset |
| Header declares 16 KiB payload yet never finishes | Channel not held indefinitely; deadline closes it |
| Declared payload exceeds 16 KiB | Rejected early with too-long-frame error and closed |
| Send multiple complete frames in one TCP read | Decoder emits multiple frames; each has its own lifecycle |
| Close socket mid-frame | Cancels timer, frees cumulation, emits no partial frame |
| Client sends zero bytes after connect | First-byte/reader-idle policy closes it |
| Client reads responses very slowly | Outbound quota/watermark or write deadline triggers per policy |
| Server intentionally pauses `AUTO_READ` | Verify legitimate clients are not falsely closed |
| Many concurrent slow connections | Connection/memory limits respected; event-loop lag and reject rate within bounds |

`EmbeddedChannel` is great for testing decoders with split bytes, bad lengths, coalesced frames, and cleanup on incomplete close. Initialization example:

```java
EmbeddedChannel ch = new EmbeddedChannel(new DeadlineFrameDecoder());

ByteBuf partial = Unpooled.buffer();
partial.writeInt(4);
partial.writeByte('P'); // Missing 3 payload bytes.
ch.writeInbound(partial);

// Frame not complete yet:
assert ch.readInbound() == null;
ch.finishAndReleaseAll();
```

This snippet is a **test sketch** placed in the decoder's accessible scope (e.g., a nested test class inside the decoder's enclosing class) and requires `EmbeddedChannel` and `Unpooled` imports. It verifies frame assembly and cleanup, not the 5-second deadline. `runPendingTasks()` or `runScheduledPendingTasks()` do not advance wall-clock time by 5 seconds on their own; deadline tests need a controllable clock/scheduler or bounded-timeout integration tests. For many clients, use integration/load tests to measure memory, pending bytes, and event-loop lag.

In operations, maintain clear per-source metrics: partial frames per channel, age of incomplete frames, oversized-frame errors, total deadline-exceeded counts, open connections by IP/identity, read/write idles, `channel.isWritable()`, pending outbound bytes, number of in-flight requests, business duration, and error budgets. Avoid logging full payloads or stack traces for every malicious byte, as logging itself can become a bottleneck.

## 10. Common Design Mistakes

| Practice | Problem | Fix |
| --- | --- | --- |
| Using only `IdleStateHandler(10, 0, 0)` | One byte every few seconds keeps resetting idle | Add an **absolute per-frame deadline** |
| Using only `LengthFieldBasedFrameDecoder` | Valid-sized frame can still stall forever | Track elapsed time from first byte to frame completion |
| Resetting deadline on every `channelRead()` | Trickling client stretches indefinitely | Keep deadline fixed throughout assembling frame |
| Scheduling timer without canceling on frame completion | Stale timer falsely closes channel or retains context | Cancel timer on all completion/close paths |
| Applying request timeout from connect for all protocols | Can close valid clients during TLS/handshake | Choose start points per protocol phase |
| Treating write future success as peer receipt | Misses clients not reading app data | Monitor backpressure and business ACKs if needed |
| Bounding only Netty buffers while app queues grow | Can still exhaust memory | Total quotas across all application queues |
| Mutating decoder state from external threads | Races between timer, decode, and close | Serialize on `ctx.executor()` |
| Blocking EventLoop to wait on network speed | Slows all channels on that EventLoop | Async timers, bounded queues, drop/close |

## 11. Self-Assessment Questions

1. Why can a client sending one byte every 4 seconds bypass a 10-second reader idle timeout yet not bypass a 5-second frame-completion deadline?
2. How do `ReadTimeoutHandler` and an absolute message deadline differ in start point and reset conditions?
3. Why must a decoder enforce **both** size limits and deadlines? What risk remains with only one of them?
4. When must a frame's `ScheduledFuture` be canceled? Why is canceling on channel close still necessary?
5. Does `Channel.isWritable() == true` guarantee the client is reading enough data? What extra limits are needed?
6. With HTTP chunked or multiplexed HTTP/2 streams, should deadlines be applied per connection, per request, per stream, or combined? Why?
7. If `AUTO_READ` is turned off due to server overload, what must change in deadline policy to avoid false positives?

**Key takeaway:** Protecting a Netty protocol against slow clients and slow requests requires bounding **bytes, message completion time, concurrency, and outbound data**. Idle timeouts detect silent gaps; absolute deadlines stop frames stretched by trickled bytes; backpressure and quotas stop slow-reading clients from filling memory. Every mechanism must run without blocking the EventLoop and be verified under controlled slow-network scenarios.
