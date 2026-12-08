# Connection-Level and Stream-Level Flow Control

HTTP/2 allows multiple logical **streams** to operate concurrently over a single TCP connection. A client might send a large file download request on stream 1, a search request on stream 3, and several short API requests on stream 5. If every side kept sending DATA continuously without knowing how far the receiver has processed, server or client buffers could grow until memory runs out. Therefore HTTP/2 includes **flow control** so the receiver can bound how many data bytes the sender may put onto the wire.

The easiest mistake is forgetting that HTTP/2 **does not have just one window**. Every DATA frame must simultaneously fit within the budget of both the **connection-level window** and **that stream's window**. If a stream still has window credit while the connection window is exhausted, all DATA must wait; if the connection has window credit while one stream is exhausted, that stream must wait even as other streams continue.

This lesson belongs to the **HTTP/2 and Extensions** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. The module builds asynchronous clients/servers with Netty, covering EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP; managing ByteBuf, reference counting, backpressure, TLS, and EmbeddedChannel testing. In this lesson we move from HTTP/2 principles to organizing DATA frame processing in Netty 4.x, measuring flow-control stalls, and testing without blocking the EventLoop.

## 1. What Problem Does Flow Control Solve?

Suppose a mobile app downloads video while also sending telemetry and making small API calls. All traffic travels over **one TCP connection**:

~~~text
                  ONE TCP CONNECTION
 Client                                          Server
   |                                               |
   |<-- DATA stream=1  video chunk ----------------|
   |<-- DATA stream=1  video chunk ----------------|
   |<-- DATA stream=3  API response ---------------|
   |<-- DATA stream=1  video chunk ----------------|
   |<-- DATA stream=5  telemetry ACK --------------|
   |                                               |

 Streams are independent in request/response semantics,
 yet share the same transport and connection window.
~~~

If the client decodes video slower than the server sends it, TCP reads slow down. TCP flow control will eventually apply pressure to the whole connection, yet has no awareness that stream 3 is a small priority API call. HTTP/2 adds protocol-layer windows so the receiver can state explicitly how many DATA bytes may be sent on **each stream** and **across the whole connection**.

Goals:

- Prevent a fast stream from forcing the receiver to buffer excessive unprocessed DATA.
- Bound total in-flight DATA across an HTTP/2 connection.
- Allow different streams to consume data at different speeds.
- Coordinate with queues, allocators, EventLoops, and backends to control memory.
- Establish a foundation for backpressure instead of waiting until heap/direct memory runs out.

**HTTP/2 flow control regulates byte counts, not request counts, not authentication, and not network congestion control.** It does not replace TCP congestion control or application resource limits.

## 2. Two Independent Windows: Connection and Stream

When sending a DATA frame on stream `s`, the sender needs two kinds of credit:

1. **Connection send window:** how many DATA bytes may still be sent across the **entire** connection per peer-granted quota.
2. **Stream send window:** how many DATA bytes may still be sent on **stream s** per peer-granted quota.

~~~text
HTTP/2 sender

               Connection window = 20 KiB
                    |
        +-----------+------------+
        |           |            |
  Stream 1      Stream 3      Stream 5
  window 8 KiB  window 0      window 12 KiB
        |           |            |
        v           X            v
   Can DATA     No DATA       Can DATA
   <= 8 KiB     stream 3      <= 12 KiB

Total DATA sent concurrently still
cannot exceed connection window 20 KiB.
~~~

For any send decision at a given moment, the budget is bounded by:

\[
\text{DATA bytes} \le
\min\big(
  W_{\mathrm{connection}},
  W_{\mathrm{stream}},
  \text{MAX\_FRAME\_SIZE},
  \text{bytes pending}
\big)
\]

This is an **upper bound** on how much DATA can go out right now, not a guarantee that one application write creates a single frame of exactly that size. Netty may split, schedule, or buffer DATA according to windows, frame sizes, writability, and stream lifecycle.

### Sender and Receiver States Are Separate per Direction

Each endpoint acts simultaneously as sender and receiver. Thus an HTTP/2 connection maintains **two directions of flow control**:

~~~text
               A  <====================>  B

Direction A -> B:
  A tracks send-window from credit granted by B.
  B tracks receive-window and sends WINDOW_UPDATE to A.

Direction B -> A:
  B tracks send-window from credit granted by A.
  A tracks receive-window and sends WINDOW_UPDATE to B.
~~~

Never share one `windowSize` variable across upload and download. A client can exhaust upload credit while downloading normally, and vice versa.

| Window | Applies to what data? | Who grants more credit? |
|---|---|---|
| Sender connection window | Total DATA sent in one direction on the connection | Receiving peer via WINDOW_UPDATE on stream 0 |
| Sender stream window | DATA sent in one direction on a specific stream | Receiving peer via WINDOW_UPDATE on that stream |
| Receiver connection window | Total DATA peer may send to this endpoint | Receiving endpoint |
| Receiver stream window | DATA peer may send on one stream | Receiving endpoint |

## 3. Initial Default: 65,535 Bytes

In HTTP/2, the **initial** protocol-level flow-control windows are:

~~~text
Connection initial window: 65,535 octets
Stream initial window:     65,535 octets
~~~

This is the default size for a DATA flow in each direction when not yet updated; it is not a max total request or response size. `SETTINGS_INITIAL_WINDOW_SIZE` defaults to 65,535 and can change initial stream windows. The connection window starts at 65,535 and is increased directly via `WINDOW_UPDATE` with stream identifier 0.

Suppose:

~~~text
Connection sendWindow = 65,535
Stream 1 sendWindow   = 65,535
Stream 3 sendWindow   = 65,535

Sender sends DATA stream 1, flow-controlled payload = 16,000

Connection sendWindow = 49,535
Stream 1 sendWindow   = 49,535
Stream 3 sendWindow   = 65,535

Sender sends DATA stream 3, flow-controlled payload = 8,000

Connection sendWindow = 41,535
Stream 1 sendWindow   = 49,535
Stream 3 sendWindow   = 57,535
~~~

Every stream's DATA **always** consumes connection window, while consuming only its own stream window.

### Connection Window Is Not the Sum of Stream Windows

Having 100 streams each with a 65,535 window does not mean the connection can immediately send 100 × 65,535 bytes of DATA. The connection window remains an independent aggregate cap. Conversely, raising the connection window does not automatically raise stream windows; a slow stream remains capped individually.

## 4. Which Frames Are Subject to Flow Control?

**HTTP/2 flow control applies to DATA frames.** The DATA frame's 9-byte frame header does not count toward flow-controlled payload; padding bytes inside the DATA frame do count.

| HTTP/2 frame | Consumes DATA flow-control window? | Notes |
|---|---|---|
| DATA | Yes | Entire frame payload, including encoded padding bytes |
| HEADERS | No | Still subject to header size/HPACK/CPU limits |
| CONTINUATION | No | Still requires bounds on header fragment sequences |
| SETTINGS | No | May alter initial stream window |
| WINDOW_UPDATE | No | Grants credit; invalid increments cause errors |
| PING | No | Can be abused; requires rate limits |
| RST_STREAM | No | Cancels stream; requires state cleanup |
| GOAWAY | No | Signals stopping new streams |
| PRIORITY / PRIORITY_UPDATE | No | Relates to scheduling; grants no credit |

### How Is Padding Counted?

When a DATA frame has the PADDED flag set, its payload contains the `Pad Length` byte, application data, and padding. Flow-control accounting counts **the entire DATA frame payload**, not just `data.readableBytes()` seen by the application.

Illustrative example:

~~~text
DATA frame:
  9-byte HTTP/2 frame header   -> NOT deducted from flow-control window
  1-byte Pad Length            -> DEDUCTED
  1,024 bytes application data -> DEDUCTED
  5 padding bytes              -> DEDUCTED

Flow-controlled length = 1 + 1,024 + 5 = 1,030 bytes.
~~~

This detail easily causes bugs if you write a custom frame listener returning "consumed bytes" equal only to `data.readableBytes()` while forgetting `padding`. In `Http2FrameListener.onDataRead(...)`, Netty passes `padding` so your code accounts for flow-controlled bytes accurately.

**Do not confuse the 9-byte HTTP/2 frame header with DATA payload length.** Nor use `ByteBuf.capacity()` as the actual DATA bytes sent. Use the byte counts defined by the API's wire/data contract.

### Header Frames Are Not Flow-Controlled by WINDOW_UPDATE

A client can send many HEADERS or PING frames even while the DATA window is 0. Therefore you must enforce:

- Max header list size and header validation.
- Max concurrent streams.
- Limits on request URI length, metadata, and HPACK state.
- Rate limits on abnormal PING/SETTINGS and resource budgets.
- Timeouts, authentication, and slow-client protections.

**Flow control is not a complete DoS defense.** It regulates DATA bytes only, not every frame type or processing cost.

## 5. WINDOW_UPDATE: Receiver Returns Credit

`WINDOW_UPDATE` is the frame used to **increase** a flow-control window. It carries a 31-bit increment field that must be non-zero. An increment of 0 or an update overflowing the permitted window limit triggers a protocol/flow-control error at the corresponding stream or connection scope.

Two scopes:

- `WINDOW_UPDATE(streamId=0, increment=N)` increases the receiving peer's **connection send window**.
- `WINDOW_UPDATE(streamId=s, increment=N)` increases **stream s's send window**.

~~~text
A is sending DATA to B

A                                     B
|--- DATA(stream=1, 10 KiB) --------->|
|                                     |
|    B processes/consumes data        |
|                                     |
|<-- WINDOW_UPDATE(stream=1, +10KiB)--|
|<-- WINDOW_UPDATE(stream=0, +10KiB)--|
|                                     |
|--- DATA stream=1 continues -------->|
~~~

There does not have to be **one WINDOW_UPDATE per DATA frame**; implementations may batch credit to reduce overhead. The diagram shows the principle that both windows must be replenished, not a fixed frame count or ordering rule.

### Why Must Both Be Updated?

Suppose the connection window is 0 while stream 1 was just granted 32 KiB. Stream 1 **still cannot send DATA**, because the connection window is a shared cap. Conversely, updating only the connection window does not unblock stream 1 if its own stream window is 0.

| Connection send window | Stream send window | DATA on that stream |
|---:|---:|---|
| > 0 | > 0 | Can send up to min of both windows |
| 0 | > 0 | Blocked by connection |
| > 0 | 0 | Blocked by stream |
| 0 | 0 | Blocked by both |
| > 0 | < 0 after SETTINGS window reduction | Must wait until stream credit becomes positive again |

The receiver should advertise credit only when it has budget to accept more data. If the application processes slowly while Netty/handlers return credit immediately, the peer can keep sending and data piles up in application buffers/queues instead of exerting real backpressure.

### WINDOW_UPDATE Is Not a Business ACK

WINDOW_UPDATE pertains solely to how many DATA bytes may be transmitted. It **does not** prove a business transaction committed, an uploaded file finished saving, or the application sent a successful response. For exactly-once or durability guarantees, you still need business-layer responses/acks/idempotency.

## 6. SETTINGS_INITIAL_WINDOW_SIZE Applies to Streams

`SETTINGS_INITIAL_WINDOW_SIZE` tells the peer the **stream** initial flow-control window, ranging from 0 to `2^31 - 1` bytes.

For example, the server advertises:

~~~text
SETTINGS_INITIAL_WINDOW_SIZE = 262,144  (256 KiB)
~~~

Upon applying the setting, the client must adjust active stream send windows by the **delta**:

\[
\Delta = W_{\text{new initial}} - W_{\text{old initial}}
\]

\[
W_{\text{stream,new}} = W_{\text{stream,old}} + \Delta
\]

This applies to relevant open streams rather than simply "resetting every stream window to 256 KiB." The connection window is **not** updated by this setting.

### Example Increasing the Initial Window

~~~text
Old SETTINGS_INITIAL_WINDOW_SIZE = 65,535
New SETTINGS_INITIAL_WINDOW_SIZE = 131,071
Delta = +65,536

Stream 1 send window before: 20,000
Stream 1 send window after:  85,536

Stream 3 send window before: 0
Stream 3 send window after:  65,536

Connection send window: unchanged
~~~

### Example Decreasing the Initial Window (Window Can Become Negative)

~~~text
Old SETTINGS_INITIAL_WINDOW_SIZE = 65,535
New SETTINGS_INITIAL_WINDOW_SIZE = 16,384
Delta = -49,151

Stream 1 send window before: 20,000
Stream 1 send window after: -29,151
~~~

**A negative stream window after a SETTINGS change can be a valid transient state.** The sender must not emit further DATA on that stream until its window becomes positive again via WINDOW_UPDATE or a new setting adjustment. Do not assume a negative value after shrinking the setting automatically means "corrupted" in all cases.

Conversely, a window update pushing the value past `2^31 - 1` must be treated as a flow-control error. Never cast or add integers carelessly without overflow checks.

### SETTINGS ACK and Event Ordering

HTTP/2 SETTINGS uses an ACK mechanism to confirm application. When configuring Netty, know which side sent the setting, which side applies it, and when it takes effect. Changing initial window does not retroactively alter DATA already sent; each side maintains state and processes frames sequentially on the connection.

**Do not use `SETTINGS_INITIAL_WINDOW_SIZE` to raise the connection window.** This is a common misconfiguration where throughput fails to improve as expected under multi-stream load.

## 7. Frame Size Limit Differs from Window Limit

HTTP/2 defines `SETTINGS_MAX_FRAME_SIZE`, defaulting to at most 16,384 DATA payload bytes; valid values follow protocol bounds. Frame size and flow-control windows are distinct mechanisms:

- **Max frame size:** largest single DATA frame allowed.
- **Stream window:** total uncredited DATA allowed on one stream.
- **Connection window:** total uncredited DATA allowed across the connection.
- **Application quota:** total bytes/requests/tasks the application is willing to hold.

For example, with connection window 65,535, stream window 65,535, and max frame 16,384: the sender can send consecutive DATA frames, while total bytes before WINDOW_UPDATE cannot exceed the windows.

~~~text
MAX_FRAME_SIZE = 16,384
stream window = 40,000
connection window = 25,000

DATA frame #1 = 16,384
Remaining stream = 23,616
Remaining conn   = 8,616

DATA frame #2 = 8,616
Remaining stream = 15,000
Remaining conn   = 0

Stream still has 15,000 left, yet connection is exhausted.
~~~

That is merely one valid frame split, not a mandatory scheduler behavior. Smaller frames can be sent, and applications should avoid assuming "one write always equals one frame."

## 8. Multi-Stream Example: Why Is the Connection the Bottleneck?

Suppose the server sends responses on three streams and the peer advertises:

~~~text
Connection send window = 48 KiB
Stream 1 send window   = 48 KiB
Stream 3 send window   = 24 KiB
Stream 5 send window   = 48 KiB
~~~

The server schedules sends:

~~~text
Step 1: stream 1 sends 16 KiB
  connection = 32 KiB
  stream 1   = 32 KiB

Step 2: stream 3 sends 16 KiB
  connection = 16 KiB
  stream 3   = 8 KiB

Step 3: stream 5 sends 16 KiB
  connection = 0
  stream 5   = 32 KiB

Now no stream can send DATA,
even though streams 1/3/5 still have individual window credit.
~~~

If the peer does not send a connection-level `WINDOW_UPDATE`, all response bodies stall. Still, HEADERS, PING, or appropriate control frames can continue to be processed.

### Where Does Head-of-Line Blocking Happen?

HTTP/2 multiplexing lets streams exchange frames on one TCP connection, yet still encounters:

- **Connection-level flow control:** a zero connection window can block DATA on every stream.
- **TCP loss:** losing a TCP byte segment prevents delivering subsequent bytes to the HTTP/2 parser.
- **EventLoop/backend overload:** a blocking handler stalls all Channels/streams sharing that EventLoop.
- **Application queues:** one slow stream can hog memory if the app lacks per-stream quotas.

HTTP/2 does not eliminate all head-of-line blocking. Flow control manages memory and receiver capacity; it does not turn TCP into independent transport connections.

## 9. Why Are Huge Windows Not Always Better?

Enlarging windows can improve throughput when network latency or the bandwidth-delay product is high. Yet raising them too high across hundreds of streams can force the receiver to buffer huge amounts of data before the application consumes it.

~~~text
Receiving large payloads across many streams:

100 streams × 1 MiB stream credit
  = 100 MiB potential in-flight DATA per stream windows

Connection credit = 8 MiB
  => shared DATA ceiling stays below 100 MiB total

Yet if connection credit is also raised sharply:
  => app must carry a large enough memory/queue budget,
     or grant flow credit strictly matching real consumption progress.
~~~

Capacity estimate:

\[
B_{\text{potential}} =
\min\left(
W_{\text{connection}},
\sum_{s \in \text{active streams}} W_s
\right)
\]

This models **simultaneous DATA bytes permitted by the protocol**, not exact heap/direct memory consumption. An upload may be copied, decompressed, or queued again inside the application; TLS buffers, TCP buffers, and object overhead consume extra resources.

### Bandwidth-Delay Product

If a connection has round-trip time `RTT` and target receive rate `R` bytes/second, keeping the pipe full relates to:

\[
\mathrm{BDP} = R \times RTT
\]

For instance, 10 MiB/s with 0.1 s RTT yields a BDP around 1 MiB. A 65,535-byte connection window can be substantially below BDP and cap throughput when updates/latency cannot keep pace.

**Do not blindly raise windows by hundreds of MiB based on BDP arithmetic alone.** Measure flow stalls, RTT, CPU, allocator pressure, per-stream pending bytes, connection memory, and concurrent stream counts. Also remember TCP congestion control, receiver bandwidth, and server backends impose their own limits.

## 10. HTTP/2 Flow Control Differs from Netty Channel Writability

A common implementation bug is checking `ctx.channel().isWritable()` and assuming "HTTP/2 windows have credit" or vice versa.

| Mechanism | Who controls it? | What does it signal? |
|---|---|---|
| HTTP/2 stream window | Receiving peer via protocol | Whether DATA can be sent on one stream |
| HTTP/2 connection window | Receiving peer via protocol | Total DATA permitted across the connection |
| `Channel.isWritable()` | Netty outbound buffering/watermarks and transport state | Whether the Channel accepts more writes under current writability thresholds |
| `WriteBufferWaterMark` | Application-configured in Netty | Pending outbound byte thresholds |
| TCP receive window | Peer's TCP stack | TCP transport flow control |
| TCP congestion window | TCP sender/network path | How much data can be in flight without overloading the network |

A Channel can be writable while the HTTP/2 stream window is exhausted. Netty may buffer `Http2DataFrame` waiting for credit. If the application keeps creating infinite response frames, memory grows even though `isWritable()` returned true. Conversely, a stream may have credit while the parent Channel is unwritable, forcing data to wait anyway.

**Solution:** rely on Netty's flow-control mechanism combined with **bounded producer queues**, per-stream in-flight caps, connection-level memory quotas, and writability/backpressure signals. Never accumulate all responses in a giant `ArrayList` waiting for `WINDOW_UPDATE`.

## 11. What HTTP/2 Abstractions Does Netty 4.x Provide?

There are two useful API styles:

### 11.1. Low-Level Connection/Frame Listeners

Representative classes:

- `Http2ConnectionHandler` manages HTTP/2 connection state and lifecycle.
- `Http2ConnectionHandlerBuilder` builds the handler.
- `Http2FrameListener`/`Http2FrameAdapter` receives callbacks for DATA, HEADERS, SETTINGS, WINDOW_UPDATE.
- `Http2ConnectionEncoder` and `Http2ConnectionDecoder` write/read frames.
- `Http2LocalFlowController` manages credit for inbound DATA.
- `Http2RemoteFlowController` schedules outbound DATA per remote peer credit.
- `Http2Settings` holds settings such as `initialWindowSize`.

This API level fits when you need direct visibility into flow credit, proxy integration, or strict real-consumption accounting for DATA. Never interfere manually with the local controller while a higher-level abstraction already manages credit, or you risk double-crediting or corrupting the state machine.

### 11.2. Frame Codec + Multiplexing

Representative classes:

- `Http2FrameCodecBuilder.forServer().build()` creates a frame-level HTTP/2 handler.
- `Http2MultiplexHandler` creates a child `Http2StreamChannel` per stream.
- `Http2HeadersFrame` carries HTTP/2 headers.
- `Http2DataFrame` carries reference-counted DATA payloads.
- `DefaultHttp2HeadersFrame`/`DefaultHttp2DataFrame` serve outbound writes.
- `Http2SettingsFrame`, `Http2WindowUpdateFrame` reflect control frames where supported by the pipeline API.

This style aligns with writing per-request handlers, simplifying per-stream state and application logic. Still, every stream shares the **connection-level window** and parent connection. A child Channel is not a new TCP socket.

~~~text
TLS / ALPN h2
      |
      v
SslHandler
      |
      v
Http2FrameCodec (connection-level flow/control)
      |
      v
Http2MultiplexHandler
      |
      +--> Http2StreamChannel #1 -> stream handler #1
      +--> Http2StreamChannel #3 -> stream handler #3
      +--> Http2StreamChannel #5 -> stream handler #5
      |
      +--> All share same TCP Channel, HTTP/2 connection window
~~~

## 12. Low-Level Example: onDataRead and Consumed Credit

`Http2FrameListener.onDataRead` returns **the number of flow-controlled bytes consumed by the listener**. In Netty 4.x, the return value updates receive-side accounting in the flow controller. If the handler synchronously finishes processing the data without retaining the buffer for later, it can return the full `data.readableBytes() + padding`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.http2.Http2ConnectionHandler;
import io.netty.handler.codec.http2.Http2ConnectionHandlerBuilder;
import io.netty.handler.codec.http2.Http2Exception;
import io.netty.handler.codec.http2.Http2FrameAdapter;

public final class AccountingListener extends Http2FrameAdapter {

    private long acceptedBodyBytes;
    private final long maxTotalBodyBytes;

    public AccountingListener(long maxTotalBodyBytes) {
        if (maxTotalBodyBytes <= 0) {
            throw new IllegalArgumentException("body cap must be positive");
        }
        this.maxTotalBodyBytes = maxTotalBodyBytes;
    }

    @Override
    public int onDataRead(
            ChannelHandlerContext ctx,
            int streamId,
            ByteBuf data,
            int padding,
            boolean endOfStream) throws Http2Exception {

        int payloadBytes = data.readableBytes();
        int accounted = Math.addExact(payloadBytes, padding);

        // Example counts bytes without retaining ByteBuf or doing I/O.
        // This is connection/handler-wide; production needs per-stream
        // state, quotas, and stream reset policy.
        if (payloadBytes > maxTotalBodyBytes - acceptedBodyBytes) {
            // Data arrived and must be accounted to flow controller.
            // Application should reset stream properly and clean up state.
            return accounted; // Discarded bytes, return credit.
        }

        acceptedBodyBytes += payloadBytes;

        if (endOfStream) {
            // Stream body ended; does not equal business commit.
            // Coordinate response/status on the stream accordingly.
        }

        return accounted; // Synchronous processing done; may return receive credit.
    }

    public static Http2ConnectionHandler newHandler(
            AccountingListener listener) {

        return new Http2ConnectionHandlerBuilder()
                .server(true)
                .frameListener(listener)
                .build();
    }
}
~~~

**Sample scope:** this handler demonstrates accounting and is not a complete HTTP/2 server. It does not send HEADERS/responses, persist bodies, reset streams on overflow, or manage the full request lifecycle. In real implementations, each stream must have its own `bodyBytes` counter; using one shared total allows one stream to cause another request to be rejected and complicates state cleanup.

### Why Not Return Only data.readableBytes()?

The API provides `padding` so you account for all flow-controlled bytes beyond the application payload. For padded DATA frames, returning too few bytes withholds credit unnecessarily, potentially stalling the peer and hurting throughput; returning more than actually consumed risks growing the receive window prematurely.

### Does Returning Credit Mean the Data Was Persisted?

No. In the example, "consumed" means the callback processed/discarded that slice and did not keep it in a queue. If the application hands data off to a worker and must hold it until the worker finishes, implement **delayed consumption** via `Http2LocalFlowController` or equivalent backpressure per your Netty version's API, rather than immediately returning full credit.

### When the Payload Cannot Be Processed

Do not silently return full credit and keep accepting unbounded data when the backend is overloaded. Combine:

- Byte limits per request/stream.
- Bounded admission for work in flight.
- Appropriate `RST_STREAM`/HTTP error when a request violates policy.
- Never retaining buffers past the callback without retain/copy.
- Cleanup and canceling pending tasks when the stream closes.

Whether to reset or return an HTTP status depends on stream state and error kind; not every flow-control stall is a protocol error.

## 13. Delayed Consumption: Return Credit Only When Budget Is Freed

An upload service may read DATA quickly while the backend file writer is slow. If `onDataRead` always returns `payloadBytes + padding` immediately upon enqueuing a task, the sender keeps transmitting and the queue can grow without bound.

~~~text
Peer sending DATA
       |
       v
Netty HTTP/2 decoder
       |
       v
Bounded staging/queue
       |
       +--> Queue has capacity
       |      -> hold/copy bytes
       |      -> worker writes/consumes
       |      -> on EventLoop: return flow credit
       |
       +--> Queue full
              -> stop accepting more app work;
                 reset/close/pause per protocol
~~~

With low-level `Http2ConnectionHandler`, the conceptual flow is:

1. `onDataRead` checks sizes and quotas.
2. If data is not yet consumed, the listener can report **0 bytes consumed** per contract.
3. The worker processes payload that was properly **copied or retained** (never using an expired callback `ByteBuf`).
4. Once budget is freed, dispatch back onto the Channel's EventLoop to invoke consumption logic on `Http2LocalFlowController`.
5. The controller emits `WINDOW_UPDATE` for stream/connection per thresholds and current state.
6. If the stream was reset/closed before the worker finishes, handle completion per Netty API and accounting rules; do not arbitrarily grant credit for a vanished stream.

Illustrative pseudocode for a custom protocol flow; **not a standalone runnable snippet**:

~~~java
// PSEUDO-CODE: requires wiring Http2Connection, Http2LocalFlowController,
// Http2Stream, and the work queue for your exact Netty version.

int onDataRead(ctx, streamId, data, padding, endOfStream) {
    int flowBytes = data.readableBytes() + padding;

    if (!queue.hasCapacityFor(flowBytes)) {
        resetStreamOrRejectRequest(streamId);
        return flowBytes; // Drop data; do not retain queue/buffer.
    }

    byte[] copiedPayload = copyOnlyReadableBytes(data);
    queue.submit(() -> {
        try {
            process(copiedPayload);
        } finally {
            ctx.executor().execute(() -> {
                // Verify stream/connection controller remain valid.
                localFlowController.consumeBytes(stream, flowBytes);
            });
        }
    });

    return 0; // Deferred accounting to avoid returning credit too early.
}
~~~

Never call `consumeBytes` concurrently from a worker thread off the EventLoop if controller/connection state is EventLoop-confined. Handle **queue rejections**, **stream resets**, **worker exceptions**, **timeouts**, and **EventLoop shutdown** cleanly. If data was copied and queue submission fails, discard the copy and return/close credit per controller logic; never leave a stream permanently wedged.

**Important warning:** Depending on the Netty API, abstractions like `Http2FrameCodec`/`Http2MultiplexHandler` manage windows and frame releases on their own. Never combine automatic credit management from those abstractions with manual `consumeBytes` calls; doing so can double-credit and corrupt flow-control windows. Read your chosen API's contract and verify with real `WINDOW_UPDATE` tests.

## 14. Frame-Codec Example: Multi-Stream Pipeline in Netty 4.x

The snippet below configures cleartext HTTP/2 at the protocol layer for illustration. In public HTTPS deployments, use `SslHandler` with ALPN selecting `h2`, installing `Http2FrameCodec` after the right protocol is chosen.

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.handler.codec.http2.Http2FrameCodec;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2Settings;

public final class H2Pipeline {
    private H2Pipeline() {}

    public static void install(ChannelPipeline pipeline) {

        Http2Settings settings = new Http2Settings();
        settings.initialWindowSize(256 * 1024); // Per-stream receive window.
        settings.maxConcurrentStreams(100L);

        Http2FrameCodec codec = Http2FrameCodecBuilder
                .forServer()
                .initialSettings(settings)
                .build();

        pipeline.addLast("h2FrameCodec", codec);

        pipeline.addLast("h2Multiplex",
                new Http2MultiplexHandler(
                        new ChannelInitializer<Channel>() {
                            @Override
                            protected void initChannel(Channel streamChannel) {
                                streamChannel.pipeline().addLast(
                                        "streamHandler",
                                        new BodySummaryStreamHandler());
                            }
                        }));
    }
}
~~~

Explanation:

- `initialWindowSize(256 * 1024)` advertises the **stream-level** DATA receive budget in HTTP/2 SETTINGS. It **does not raise the connection-level window**.
- `maxConcurrentStreams(100L)` limits concurrent streams the peer may open; it is not a byte count or TCP Channel count.
- `Http2MultiplexHandler` creates child stream Channels for per-request handling, while streams still share the parent HTTP/2 connection and flow controller.
- If `SslHandler` precedes it, TLS records and ALPN are handled before HTTP/2 frames are decoded.
- For h2c/upgrade, the pipeline needs a different bootstrap negotiation; never blindly install an HTTP/2 codec on every HTTP/1.1 connection.

### 14.1. A Handler Processing DATA Inside a Stream

The following handler only counts DATA bytes, retains no payload, and never blocks. It returns a response once the request body ends.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.*;

import java.nio.charset.StandardCharsets;

public final class BodySummaryStreamHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    private static final long MAX_BODY_BYTES = 1L * 1024 * 1024;

    private long bodyBytes;
    private boolean finished;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Http2StreamFrame frame) {

        if (finished) {
            return;
        }

        if (frame instanceof Http2HeadersFrame headers) {
            if (headers.isEndStream()) {
                finished = true;
                sendSummary(ctx);
            }
            return;
        }

        if (frame instanceof Http2DataFrame dataFrame) {
            int readable = dataFrame.content().readableBytes();

            if (readable > MAX_BODY_BYTES - bodyBytes) {
                finished = true;
                // Demo: error response rather than buffering unbounded body.
                sendError(ctx, "request too large");
                return;
            }

            bodyBytes += readable;

            // Counting only; no reference kept past callback.
            // SimpleChannelInboundHandler auto-releases DATA frame.
            if (dataFrame.isEndStream()) {
                finished = true;
                sendSummary(ctx);
            }
        }
    }

    private void sendSummary(ChannelHandlerContext ctx) {
        sendResponse(ctx, "200", "received=" + bodyBytes);
    }

    private void sendError(
            ChannelHandlerContext ctx, String reason) {
        sendResponse(ctx, "413", reason);
    }

    private void sendResponse(
            ChannelHandlerContext ctx, String status, String text) {

        Http2Headers headers = new DefaultHttp2Headers()
                .status(status)
                .add("content-type", "text/plain; charset=utf-8");

        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        ByteBuf payload = Unpooled.wrappedBuffer(bytes);

        ctx.write(new DefaultHttp2HeadersFrame(headers, false));
        ctx.writeAndFlush(new DefaultHttp2DataFrame(payload, true))
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

**Example limits:** the handler keeps a `bodyBytes` counter per `Http2StreamChannel` and never retains the whole body. When a request exceeds the cap, production must choose between `RST_STREAM` and HTTP 413, decide whether to consume/discard trailing DATA, coordinate with HTTP/2 stream lifecycle, and avoid sending multiple responses or misaccounting flow credit. When replying early with an error, the peer may still be sending body data; ensure stream closure and remaining frames are handled per protocol.

### 14.2. Writability and Unbounded Producers

Real applications often stream responses from databases or files. Avoid:

~~~java
// Bad backpressure: a loop pushing infinite DATA.
while (fileHasMoreBytes()) {
    ByteBuf chunk = readNextChunkIntoByteBuf();
    ctx.write(new DefaultHttp2DataFrame(chunk, false));
}
ctx.flush();
~~~

Even if the codec knows the HTTP/2 window, the application loop has already allocated huge numbers of ByteBufs before the peer grants credit. Use a bounded producer:

- Do not read/create the next chunk once current backlog exceeds a byte budget.
- Monitor futures/writability and protocol flow-control progress at the right API level.
- Read from file or fetch from backend only when headroom exists.
- Stop/destroy the producer when the stream resets, times out, or the Channel becomes inactive.
- Offload blocking I/O to a bounded executor.
- Keep only one or a few chunks pending per stream per budget.

A write `ChannelFuture` is not an HTTP acknowledgment. It reflects Netty outbound processing, not that the remote application read or committed the DATA.

## 15. EmbeddedChannel: Testing DATA Frame Lifecycle and Stream Handlers

`EmbeddedChannel` tests handlers receiving `Http2HeadersFrame`/`Http2DataFrame` without opening sockets. The test below verifies each stream keeps its own counter and inbound `Http2DataFrame`s are released.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.*;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class BodySummaryStreamHandlerTest {

    @Test
    void traVeTongBytesVaReleaseDataFrame() {
        EmbeddedChannel stream = new EmbeddedChannel(
                new BodySummaryStreamHandler());

        Http2DataFrame first = new DefaultHttp2DataFrame(
                Unpooled.copiedBuffer("abc", StandardCharsets.US_ASCII),
                false);

        Http2DataFrame last = new DefaultHttp2DataFrame(
                Unpooled.copiedBuffer("de", StandardCharsets.US_ASCII),
                true);

        try {
            stream.writeInbound(new DefaultHttp2HeadersFrame(
                    new DefaultHttp2Headers()
                            .method("POST")
                            .path("/sum"),
                    false));

            stream.writeInbound(first);
            stream.writeInbound(last);

            Http2HeadersFrame responseHeaders = stream.readOutbound();
            Http2DataFrame responseData = stream.readOutbound();

            assertNotNull(responseHeaders);
            assertNotNull(responseData);

            try {
                assertEquals("200",
                        responseHeaders.headers().status().toString());
                assertEquals("received=5",
                        responseData.content().toString(
                                StandardCharsets.UTF_8));
                assertTrue(responseData.isEndStream());
            } finally {
                ReferenceCountUtil.release(responseHeaders);
                ReferenceCountUtil.release(responseData);
            }

            // Handler auto-released inbound DATA frames.
            assertEquals(0, first.refCnt());
            assertEquals(0, last.refCnt());
        } finally {
            stream.finishAndReleaseAll();
        }
    }
}
~~~

**Integration note:** some metadata frames like `Http2HeadersFrame` do not expose reference counting like DATA frames across all Netty APIs/versions. The test uses `ReferenceCountUtil.release(...)` to clean up messages safely whether reference-counted or not; DATA frames always hold a `ByteBuf` requiring ownership-safe release.

Testing an isolated child handler **creates no real HTTP/2 connection window**, since `Http2FrameCodec` is absent and no preface/SETTINGS/WINDOW_UPDATE ran. To test real flow windows, use the frame codec with two simulated HTTP/2 endpoints (or loopback integration tests) and assert wire DATA bytes and WINDOW_UPDATE events.

## 16. Two-Window Pure-Java Model for Testing Credit Allocation Logic

Before debugging a complex pipeline, you can build a pure-Java model of byte reservation. The model does not replace Netty's `Http2RemoteFlowController`; it simply clarifies why both windows must have room.

~~~java
final class WindowPairModel {
    static final long MAX_WINDOW = (1L << 31) - 1;

    private long connectionWindow;
    private long streamWindow;

    WindowPairModel(long connectionWindow, long streamWindow) {
        if (connectionWindow < 0 || streamWindow < 0
                || connectionWindow > MAX_WINDOW
                || streamWindow > MAX_WINDOW) {
            throw new IllegalArgumentException("invalid initial window");
        }
        this.connectionWindow = connectionWindow;
        this.streamWindow = streamWindow;
    }

    long allowedNow(long pending, long maxFrameSize) {
        if (pending < 0 || maxFrameSize <= 0) {
            throw new IllegalArgumentException("invalid request");
        }
        return Math.max(0, Math.min(
                Math.min(connectionWindow, streamWindow),
                Math.min(pending, maxFrameSize)));
    }

    void send(long bytes) {
        if (bytes < 0 || bytes > allowedNow(bytes, Long.MAX_VALUE)) {
            throw new IllegalStateException("insufficient window");
        }
        connectionWindow -= bytes;
        streamWindow -= bytes;
    }

    void updateConnection(long increment) {
        connectionWindow = checkedWindowIncrease(
                connectionWindow, increment);
    }

    void updateStream(long increment) {
        streamWindow = checkedWindowIncrease(
                streamWindow, increment);
    }

    void applyInitialStreamDelta(long delta) {
        // SETTINGS can drive stream window negative.
        long next = Math.addExact(streamWindow, delta);
        if (next > MAX_WINDOW) {
            throw new IllegalStateException("stream window overflow");
        }
        streamWindow = next;
    }

    long connectionWindow() {
        return connectionWindow;
    }

    long streamWindow() {
        return streamWindow;
    }

    private static long checkedWindowIncrease(
            long current, long increment) {
        if (increment <= 0 || increment > MAX_WINDOW) {
            throw new IllegalArgumentException("invalid WINDOW_UPDATE");
        }
        long next = Math.addExact(current, increment);
        if (next > MAX_WINDOW) {
            throw new IllegalStateException("flow-control overflow");
        }
        return next;
    }
}
~~~

The model uses `long` to avoid addition overflow even though the HTTP/2 wire window field is spec-bounded. In a real flow controller, the connection window and each stream's window are separate state objects; one `WindowPairModel` describes **one specific stream** alongside the shared connection window.

### JUnit 5 Test

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WindowPairModelTest {

    @Test
    void connectionHetThiStreamConCreditVanBiChan() {
        WindowPairModel model = new WindowPairModel(10, 100);

        model.send(10);

        assertEquals(0, model.connectionWindow());
        assertEquals(90, model.streamWindow());
        assertEquals(0, model.allowedNow(20, 16_384));

        model.updateConnection(5);
        assertEquals(5, model.allowedNow(20, 16_384));
    }

    @Test
    void streamHetThiConnectionConCreditVanBiChan() {
        WindowPairModel model = new WindowPairModel(100, 10);

        model.send(10);

        assertEquals(90, model.connectionWindow());
        assertEquals(0, model.streamWindow());
        assertEquals(0, model.allowedNow(20, 16_384));

        model.updateStream(7);
        assertEquals(7, model.allowedNow(20, 16_384));
    }

    @Test
    void giamInitialWindowCoTheLamStreamAm() {
        WindowPairModel model = new WindowPairModel(65_535, 20_000);

        model.applyInitialStreamDelta(-49_151);

        assertEquals(-29_151, model.streamWindow());
        assertEquals(0, model.allowedNow(10, 16_384));

        model.updateStream(30_000);
        assertEquals(849, model.allowedNow(10_000, 16_384));
    }

    @Test
    void windowUpdateKhongDuocBangKhongHoacOverflow() {
        WindowPairModel model =
                new WindowPairModel(WindowPairModel.MAX_WINDOW, 10);

        assertThrows(IllegalArgumentException.class,
                () -> model.updateStream(0));
        assertThrows(IllegalStateException.class,
                () -> model.updateConnection(1));
    }
}
~~~

Model tests are good for basic invariants, yet do not verify HTTP/2 parsers, DATA padding, SETTINGS ACK, or Netty's auto WINDOW_UPDATE. Production requires testing at the frame-codec and wire levels.

## 17. How to Test Real Flow Control with Two HTTP/2 Endpoints

An integration test can use loopback client/server sockets or wire two codec `EmbeddedChannel`s together, pumping one endpoint's outbound byte buffers into the other's inbound. With HTTP/2, run real preface, SETTINGS, and ACKs before testing DATA.

Scenario:

1. Server configures `SETTINGS_INITIAL_WINDOW_SIZE=32 KiB`.
2. Client opens a stream and tries to send 128 KiB of DATA.
3. Temporarily withhold server-side application consumption in the flow controller.
4. Observe the client can only emit DATA up to stream and connection credit limits.
5. Server consumes 16 KiB; Netty may emit WINDOW_UPDATE once thresholds are met.
6. Pump WINDOW_UPDATE back to the client and confirm DATA resumes.
7. Open a second stream, leave the first stream with private credit while exhausting the connection window to 0.
8. Confirm both streams are blocked by the connection window.
9. Send a connection-level `WINDOW_UPDATE` (`streamId=0`) and verify a stream with credit unblocks.
10. Decrease `SETTINGS_INITIAL_WINDOW_SIZE` so a stream window turns negative; verify the sender emits no DATA past credit.
11. Reset a stream with queued writes and verify ByteBuf release and future outcomes.
12. Send malformed WINDOW_UPDATE with increment 0 and window overflow, verifying errors match stream/connection scope.

**Do not claim WINDOW_UPDATE occurred merely because an application callback ran.** Inspect your Netty version's real consumption APIs and observe outbound HTTP/2 frames or the effect of additional DATA being permitted.

### Useful Assertions

| Situation | Expected outcome |
|---|---|
| Stream window = 0, connection > 0 | No new DATA for that stream |
| Connection window = 0, stream > 0 | No new DATA for any stream |
| WINDOW_UPDATE stream 0 | Increases only connection window |
| WINDOW_UPDATE stream s | Increases only stream s window |
| SETTINGS_INITIAL_WINDOW_SIZE changed | Stream windows adjust by delta |
| Initial window drop makes window negative | Stream pauses DATA until credit turns positive |
| DATA with padding | Flow-controlled bytes counted accurately |
| WINDOW_UPDATE increment = 0 | Protocol error |
| WINDOW_UPDATE overflows window limit | Flow-control error |
| App queue full | No unbounded ByteBuf backlog |
| Stream reset with pending writes | Future fails/cancels per API, payload released |
| HEADERS when DATA window = 0 | Not blocked by DATA flow control; still obeys own limits |

## 18. Application Backpressure: Windows Do Not Replace Queue Quotas

An HTTP/2 upload server receives many streams. Even if each stream has a 256 KiB window and the connection window is 2 MiB, the application can still:

- Copy every DATA frame again into a byte array.
- Enqueue many backend jobs holding those copies.
- Run checksums/virus scans.
- Write large files to high-latency filesystems.
- Simultaneously hold response ByteBufs for slow clients.

Hence independent budgets are required:

| Scope | Example resource budget | When exceeded |
|---|---|---|
| Per-stream DATA bytes | Max request/file bytes | Return 413/reset stream per protocol |
| Per-stream pending work | Max 2 worker chunks | Stop reading further from backend, pause/admission |
| Per-connection in-flight | Total retained payloads | Throttle credit/reduce producer workload |
| Global upload concurrency | Max active uploads | Controlled rejection of new requests |
| Global temp storage | Disk quota/tenant quota | Reject before writing more |
| Outbound pending bytes | Watermarks and app backlog | Pause producer/timeout |
| CPU-intensive tasks | Bounded executor | Reject/load-shed |

Never use unbounded queues to avoid stream flow-control stalls. Doing so merely shifts data from transport windows into application heap/direct memory.

### Coordinating Credit with Real Progress

In an upload pipeline:

~~~text
HTTP/2 DATA (stream s)
      |
      v
Check request size and memory budget
      |
      v
Bounded staging buffer
      |
      v
File-I/O or storage worker
      |
      v
Worker reports bytes durably consumed / capacity freed
      |
      v
Flow credit consumption on correct EventLoop/API
      |
      v
WINDOW_UPDATE emitted when appropriate
~~~

"Durably consumed" differs from "copied into a queue." Depending on goals, flow credit may be returned once bytes leave the bounded buffer without necessarily waiting for `fsync`, provided no downstream queue can grow unboundedly. Place capacity boundaries **once and consistently**.

## 19. Fairness, Starvation, and Scheduling

Flow control dictates only **how much may be sent**, not **which stream goes first** when the connection window is scarce.

For instance, stream 1 transfers a huge file while stream 3 is an API request needing a fast response. Both have positive stream windows, while the connection has only 4 KiB left. If stream 1's producer always writes first, stream 3 may wait behind connection `WINDOW_UPDATE`.

Complementary mechanisms:

- Keep DATA chunks small enough for interleaving opportunities.
- Bounded per-stream queues and total connection limits.
- Fair or priority-aware scheduling matching actual protocol/Netty capabilities.
- Prevent one stream from monopolizing CPU/bandwidth when hundreds of streams run concurrently.
- Measure stream stall durations and per-stream pending bytes.
- Isolate massive or low-priority workloads onto separate connections when needed.

HTTP/2 has historical stream priority mechanisms alongside newer priority extensions; do not assume every runtime or client executes identical priority algorithms. Compatibility and fairness must be measured on your actual Netty/client versions.

### Slow-Stream Example

If a client reads stream 7's response very slowly, the server can end up holding pending DATA for stream 7. Never let stream 7 consume all memory and outbound queues. HTTP/2 stream windows limit DATA in flight on the wire, while application-generated data needs a per-stream bounded producer.

Distinguish a **flow-control stall** (waiting for WINDOW_UPDATE) from a **slow backend** (no bytes ready to send yet) and **TCP congestion** (slow network). All three stretch response time yet demand different fixes.

## 20. Observability: What to Measure to Spot Flow-Control Bottlenecks

Detailed signals matter more than average throughput. A service must know which streams lack credit, which connections exhaust their window, and where backlogs grow.

| Suggested metric | Type | Meaning |
|---|---|---|
| `h2_active_connections` | Gauge | Live HTTP/2 connections |
| `h2_active_streams` | Gauge | Active stream count |
| `h2_stream_send_window_bytes` | Aggregated gauge | Remaining per-stream credit |
| `h2_connection_send_window_bytes` | Gauge | Remaining connection credit |
| `h2_stream_flow_stall_seconds` | Histogram | Time streams wait for credit |
| `h2_connection_flow_stall_seconds` | Histogram | Time connection window sits at 0 |
| `h2_window_update_total{scope}` | Counter | Stream/connection WINDOW_UPDATE count |
| `h2_data_bytes_sent_total` | Counter | DATA bytes emitted per accounting |
| `h2_data_bytes_received_total` | Counter | DATA bytes received |
| `h2_queued_outbound_bytes` | Gauge | Data waiting to be written |
| `h2_stream_reset_total{reason}` | Counter | RST_STREAM by timeout/limit/peer |
| `h2_eventloop_lag_seconds` | Gauge/histogram | EventLoop stalls |
| `h2_offload_queue_depth` | Gauge | Backend/executor backlog |
| `h2_allocator_used_direct_bytes` | Gauge | Direct buffer usage |

Pull metrics from HTTP/2 flow controllers/handlers when your version allows, rather than guessing windows by counting `writeAndFlush()` bytes. The codec splits frames, TCP retransmits, SETTINGS applies, and queues buffer, so "write requested" differs from "DATA emitted."

Never use stream IDs, connection IDs, or user IDs as unbounded metric labels. Record sampled per-stream traces for investigation while aggregating dashboards over bounded scopes/reasons.

### Distinguishing Three Bottleneck Signatures

| Symptom | Primary suspect | Action |
|---|---|---|
| Connection window often 0, many streams waiting | Total receive credit too small or slow peer consumption | Measure peer consumption, BDP, and connection budget |
| One stream window 0 while others progress | Stream-specific bottleneck | Inspect request body parser/storage/consumer |
| Windows positive, Channel non-writable/high RTT | TCP/outbound/network/backpressure | Check TCP, watermarks, pending writes |
| Windows positive, backend queue large | Asynchronous production/consumption mismatch | Bounded executor, admission, worker latency |
| Very frequent WINDOW_UPDATEs yet low throughput | Overhead/tiny chunks/CPU | Check batching, chunk sizing, EventLoop |
| Raising window spikes direct memory | Credit granted faster than consumer drains | Lower window or redesign consumption/backpressure |

## 21. Security and Special Failure Modes

### 21.1. Flow-Control Deadlock

If both sides wait on each other under a flawed state machine, a stream can stall indefinitely:

~~~text
Client waits for complete response
Server waits for client to send more DATA
Client stream window = 0
Server withholds WINDOW_UPDATE because app has not consumed queued bytes
~~~

The fix is not always raising the window. Identify which stage holds credit yet cannot advance: full queues, uninvoked callbacks, ByteBufs retained too long, reset streams whose accounting leaked, or policies that both pause reading and wait for more data.

Use per-request/stream timeouts and log flow-control state, without killing the entire HTTP/2 connection merely because one stream stalled unless policy demands it. A single broken stream can usually be reset independently.

### 21.2. Invalid WINDOW_UPDATE

An increment of 0 is an error. An increment overflowing the connection/stream window limit is also an error. Classify stream-specific vs connection-wide per spec and Netty's state machine. Never catch every `Http2Exception` and "recover" by resetting windows to 65,535 — that hides non-compliant peers and corrupts accounting.

### 21.3. Stream Reset While Holding DATA

Upon receiving `RST_STREAM` or peer disconnect:

- Stop producers and cancel associated futures/callbacks.
- Release all application-owned `ByteBuf`s, including queued retained buffers.
- Clean up per-stream state and timers.
- Send no further DATA for the reset stream.
- Do not call consumption on a vanished stream if the API forbids it.
- Record metrics and avoid leaking connection credit.

Post-reset flow-control accounting must follow Netty's API and lifecycle; never maintain ad-hoc out-of-band counters separate from the state controller.

### 21.4. DATA Flow Control Does Not Protect Against Decompression Bombs

A 64 KiB DATA payload can decompress into many MiB at the application layer. HTTP/2 windows count **wire DATA payloads**, not decompressed bytes. When using content-encoding, bound expansion ratio, output bytes, CPU time, and compression nesting depth.

### 21.5. TLS Does Not Replace Flow Control

`SslHandler` secures the transport channel, the HTTP/2 frame codec manages DATA flow control, and TCP manages transport byte delivery. All three can buffer data. Using proper TLS and ALPN does not eliminate memory exhaustion risks from unbounded app queues or bodies.

## 22. Common Anti-Patterns

| Anti-pattern | Why it is wrong | Fix |
|---|---|---|
| Checking only stream window | Connection window may be 0 | Always consider both |
| Checking only connection window | Individual stream may be 0/negative | Track stream windows |
| Using `SETTINGS_INITIAL_WINDOW_SIZE` to raise connection window | Setting changes only initial stream window | Use connection-level `WINDOW_UPDATE` per protocol |
| Counting payload bytes while ignoring padding | Credit misaccounted | Include padding per contract |
| Subtracting 9-byte frame header from flow window | HTTP/2 frame header is not flow-controlled | Only DATA payload per spec |
| Treating `isWritable` = HTTP/2 credit available | Two independent mechanisms | Use codec/controller and bounded queues |
| Returning credit immediately on enqueue regardless of queue capacity | Backpressure never reaches sender | Credit only per freed budget |
| Failing to return credit after discarding DATA | Peer may stall | Return/consume exact discarded bytes |
| Calling `consumeBytes` twice | Flow controller can overflow/skew windows | Single accounting owner |
| Sharing one `bodyBytes` counter across all streams | One stream breaks another | Per-stream state/handler |
| Loop reading file and writing every chunk | Allocates unbounded ByteBufs before credit exists | Demand-driven bounded producer |
| Raising windows infinitely to fix throughput | Memory pressure; fails to fix slow backend | Measure BDP and consumption |
| Assuming HEADERS/PING fall under DATA flow control | Misses flood protections | Header limits, concurrent streams, rate limits |
| Blocking EventLoop waiting for `WINDOW_UPDATE` | Starves the very window processing needed | Async callbacks, never block |
| Forgetting to release DATA frames after handler | Direct memory leak | Netty ownership/`ReferenceCountUtil` |
| Treating `WINDOW_UPDATE` as proof file upload committed | Wrong semantics | Application-level commit/response |
| Using stream 0 `WINDOW_UPDATE` for all streams | Fails to unblock private stream windows | Stream-specific credit also needed |
| Keeping state after `RST_STREAM` | Leaks and writes to closed streams | Lifecycle-driven cleanup |
| Testing pure-Java model and claiming codec works | Untested wire/SETTINGS/padding | Real HTTP/2 integration tests |

## 23. HTTP/2 Flow-Control Implementation Checklist

Before releasing an HTTP/2 server or client with streaming payloads:

- Distinguished send/receive windows and both directions of the connection?
- Understood connection window differs from stream window?
- Verified `WINDOW_UPDATE` on stream ID 0 and specific stream IDs?
- Known that `SETTINGS_INITIAL_WINDOW_SIZE` does not update the connection window?
- Handled negative stream windows when initial size shrinks?
- Accounted accurately for DATA padding and 9-byte frame headers?
- Enforced independent max frame/body sizes and stream concurrency limits?
- Kept per-stream state and quotas without broken shared mutable state?
- Released DATA frames/`ByteBuf` according to ownership?
- Implemented delayed consumption/backpressure when backends are slow?
- Used bounded outbound queues and demand-driven producers?
- Handled `RST_STREAM`, `GOAWAY`, timeouts, `connectionInactive`, and cancellation?
- Avoided blocking file/DB/HTTP calls on the EventLoop?
- Distinguished Netty `isWritable`, HTTP/2 credit, and TCP congestion?
- Instrumented metrics for connection/stream stalls, `WINDOW_UPDATE`, and queued bytes?
- Tested two concurrent streams, one stalled stream, and exhausted connection window?
- Tested negative SETTINGS updates, zero/overflow `WINDOW_UPDATE`, and padding?
- Run integration tests with two HTTP/2 endpoints exchanging real preface/SETTINGS/ACK?
- Evaluated memory/disk budgets before enlarging flow windows?
- Bounded HEADERS/SETTINGS/PING outside DATA flow control?

### Self-Check Questions

1. **Why does HTTP/2 have two levels of flow control?** To bound DATA both per stream and across the entire connection simultaneously.
2. **One stream has 32 KiB window, connection has 0; can DATA be sent?** No.
3. **Connection has 64 KiB, stream window is 0; what happens?** That stream cannot send DATA; other streams with window credit can.
4. **What is the default connection initial window?** 65,535 octets.
5. **Which window does `SETTINGS_INITIAL_WINDOW_SIZE` change?** Initial stream windows, not the connection window.
6. **Can lowering SETTINGS produce a negative stream window?** Yes; the sender must wait until credit becomes positive again.
7. **What does `WINDOW_UPDATE(streamId=0)` increase?** The connection window of the frame's recipient.
8. **What does `WINDOW_UPDATE(streamId=7)` increase?** Stream 7's window, without automatically raising the connection window.
9. **Is a `WINDOW_UPDATE` with increment=0 valid?** No.
10. **What is the maximum window limit per protocol?** `2^31 - 1`.
11. **Do HEADERS consume DATA flow-control credit?** No; separate limits are still required.
12. **Does DATA padding count toward flow control?** Yes, padded payload bytes count per spec.
13. **Is the 9-byte HTTP/2 frame header deducted from the DATA window?** No.
14. **Does `isWritable() == true` prove a positive stream window?** No.
15. **Does `WINDOW_UPDATE` mean a file upload committed?** No.
16. **What is the risk if a listener enqueues data and immediately returns full credit?** Queues can grow without bound and break backpressure.
17. **Why must blocking the EventLoop be avoided?** The same EventLoop must process DATA, `WINDOW_UPDATE`, and other Channels/streams.
18. **Does an `Http2StreamChannel` have its own TCP socket?** No; streams share the parent HTTP/2 connection.
19. **Can raising stream windows without raising the connection window fail to improve throughput?** Yes, if the connection window is the bottleneck.
20. **Does an `EmbeddedChannel` test of one stream handler test HTTP/2 wire flow control?** No; it requires the frame codec and real `WINDOW_UPDATE`/SETTINGS exchange.
21. **Why does enlarging windows raise memory risk?** Peers can transmit more DATA before the application frees buffers.
22. **What must happen when sending `RST_STREAM` with pending ByteBufs?** Cancel producers and release per ownership.
23. **Are flow control and TCP congestion control the same?** No; one manages HTTP/2 receive capacity, the other manages transport/network congestion.
24. **May one `bodyBytes` counter be shared across all streams?** Not for per-request quotas; use per-stream state.

**Remember:** To send an HTTP/2 DATA frame, the sender must hold **both connection credit and stream credit**. DATA consumes both; `WINDOW_UPDATE(streamId=0)` replenishes connection credit while `WINDOW_UPDATE(streamId=s)` replenishes stream credit. `SETTINGS_INITIAL_WINDOW_SIZE` adjusts only stream windows and can drive a stream window negative when reduced. Flow control governs DATA bytes, not request commit guarantees or all frame types. In Netty, pair `Http2FrameCodec`/`Http2MultiplexHandler` or low-level `Http2FrameListener` with ByteBuf ownership, bounded producers, non-blocking EventLoops, and wire-level tests to achieve genuine backpressure instead of shifting data into unbounded queues.
