# RST_STREAM, GOAWAY, and Handling Connection Termination

> **Chapter:** HTTP/2 and Extensions  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — build asynchronous network clients/servers with Netty; understand EventLoop, Channel, pipeline handlers, codecs, TCP/UDP; manage ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel, and avoid blocking the EventLoop.

One HTTP/2 TCP connection can serve many concurrent requests across different **streams**. When a request is canceled, times out, or violates protocol, the application usually wants to terminate **that stream**, without destroying every other request sharing the connection. Conversely, when a server needs maintenance, deployment, or detects an error leaving connection state untrustworthy, it must stop accepting new streams, let in-flight streams finish if possible, and close the connection cleanly.

HTTP/2 has two control frames addressing these two scopes:

- **`RST_STREAM`:** immediately terminates **one stream**, carrying a reason code; does not by itself require closing the entire connection.
- **`GOAWAY`:** announces the connection **is ending or will end**, preventing new streams on that connection; the **`last-stream-id`** field indicates up to which stream may have been processed so the client can classify retries.

In addition, TCP can close **abruptly without sending GOAWAY**; HTTP/2 streams can also close **normally via END_STREAM** without RST_STREAM. Each case affects pending futures, ByteBufs, transaction state, retries, and connection pools differently.

This lesson examines protocol rules under **RFC 9113** and handling in **Netty 4.1.x** using `Http2FrameCodec`, `Http2MultiplexHandler`, `Http2StreamChannel`, `Http2ResetFrame`, and `Http2GoAwayFrame`. The goal is accurate cleanup and retry logic without confusing "socket write succeeded" with "server finished processing."

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish normal end-of-stream, single-stream reset, GOAWAY, and TCP close.
2. Identify which errors belong to a **stream** and which corrupt **connection state**.
3. Read the wire format of RST_STREAM (type 0x03) and GOAWAY (type 0x07).
4. Understand key error codes such as `NO_ERROR`, `CANCEL`, `REFUSED_STREAM`, `PROTOCOL_ERROR`, `FLOW_CONTROL_ERROR`, and `INTERNAL_ERROR`.
5. Explain why RST_STREAM **does not roll back business work** already executed on the server.
6. Understand `last-stream-id` in GOAWAY: processed or **possibly** processed, not a count of successful requests.
7. Identify when a request may be retried based on GOAWAY or `REFUSED_STREAM` vs when the outcome is ambiguous.
8. Distinguish an initial GOAWAY announcing draining from a final GOAWAY narrowing `last-stream-id`.
9. Avoid opening new streams on a connection that received GOAWAY while letting valid in-flight streams finish.
10. Bound grace periods, per-stream deadlines, and retry budgets.
11. Handle Netty parent/child Channels without accidentally closing sibling streams.
12. Use `DefaultHttp2ResetFrame` and `DefaultHttp2GoAwayFrame` per Netty API without guessing outbound `last-stream-id`.
13. Manage ByteBuf/ReferenceCounted in DATA and GOAWAY debug data.
14. Clean up futures/timers on reset, GOAWAY, TCP close, cancellation, or handler removal.
15. Test state machines, retry classification, and frame bytes with JUnit/EmbeddedChannel.
16. Specify integration tests involving multiple concurrent streams, TLS ALPN, and fault injection.

## 2. Recap: Connection, Stream, and Frame

```text
TCP/TLS connection (parent SocketChannel)
   ├── stream 1: HEADERS → DATA ← HEADERS → DATA END_STREAM
   ├── stream 3: HEADERS END_STREAM ← RST_STREAM(CANCEL)
   ├── stream 5: HEADERS END_STREAM ← HEADERS → DATA END_STREAM
   └── control: SETTINGS / PING / GOAWAY
```

One **parent Channel** is the TCP connection. Multiple **child Http2StreamChannels** share the parent and are distinguished by stream ID. RST_STREAM and GOAWAY both live in the HTTP/2 framing layer; TCP has no equivalent concepts.

| Event | Scope | Impact |
| --- | --- | --- |
| DATA/HEADERS with `END_STREAM` | One **direction** of one stream | That sending half ends; receiving half may stay open |
| Both directions have END_STREAM | One stream | Stream finishes normally |
| `RST_STREAM` | One stream | Terminates/resets the specified stream |
| `GOAWAY` | Entire HTTP/2 connection | Stops opening new streams, prepares drain/close |
| TCP FIN/RST/TLS failure | Parent transport | All streams on the parent are impacted |
| HTTP/2 SETTINGS/PING | Entire connection | Not confirmation of a request finishing |

One request A failing need not fail request B. Conversely, closing the parent socket leaves every active child stream on that parent unable to transmit frames further.

## 3. Four Termination Paths Requiring Separate Handling

```mermaid
flowchart TD
    X["Open HTTP/2 stream"] --> N{"What happened?"}
    N --> A["Valid HEADERS/DATA END_STREAM"]
    N --> B["Stream-level RST_STREAM"]
    N --> C["Connection-level GOAWAY"]
    N --> D["Unexpected TCP/TLS parent close"]
    A --> A1["Normal completion when both directions end"]
    B --> B1["Fail/cancel only that stream; sibling streams continue"]
    C --> C1["Stop new streams, inspect last-stream-id, drain"]
    D --> D1["Fail all incomplete streams, classify retries"]
```

**Never** write a generic `exceptionCaught` calling `ctx.channel().parent().close()` for all errors; that turns one stream error into a connection-wide outage.

### END_STREAM Is Normal Protocol Completion, Not RST_STREAM

A client can send a bodyless GET with `HEADERS(END_STREAM=true)`. At that point the client **has no more request body**, yet still **waits for the response**. The stream is `half-closed(local)`, not fully closed. Only when the server returns response HEADERS/DATA with END_STREAM does the client know the response stream finished normally per protocol.

RST_STREAM is used when canceling or reporting an error before the exchange can complete normally.

## 4. When Is It a Stream Error vs a Connection Error?

Under RFC 9113, HTTP/2 errors fall into two categories:

- **Stream error:** an issue bound to a single stream that does not corrupt the frame parser, HPACK, or connection state of other streams.
- **Connection error:** continuing HTTP/2 processing on the connection is no longer safe or meaningful, such as severe corruption of connection-level framing, HPACK, or flow-control state.

| Example | Typical scope | Action |
| --- | --- | --- |
| Caller cancels one request | Stream | RST_STREAM with `CANCEL` when needed |
| Server rejects request before processing | Stream | RST_STREAM with `REFUSED_STREAM` if guaranteed unprocessed |
| One stream sends semantically invalid data | Stream or escalated per policy | Reset stream / appropriate HTTP error |
| One request exceeds body quota | Stream | 413 or reset stream, clean up state |
| Malformed HTTP/2 preface | Connection | Protocol error, close parent |
| SETTINGS/GOAWAY frame with invalid stream ID | Connection | Protocol error, GOAWAY/close per RFC |
| Corrupted HPACK decoder state | Connection | GOAWAY/close, do not reuse |
| Lost TCP socket | Connection/transport | Fail incomplete streams on parent |
| Server deploy or scale-down | Connection lifecycle | GOAWAY `NO_ERROR`, graceful drain |

The RFC allows endpoints in certain cases to escalate stream errors to connection errors; that does not mean business code should **by default** close the entire parent before attempting stream-scoped handling.

## 5. Wire Format of RST_STREAM

RST_STREAM has **type = 0x03**, an exact **4-byte** payload carrying a 32-bit HTTP/2 error code. The Stream ID in the frame header must identify a specific stream and **must not be 0**.

```text
+------------------------------+
| Length = 4          (24 bit) |
| Type = 0x03         (8 bit)  |
| Flags = 0           (8 bit)  |
| R + Stream ID       (32 bit) |
+------------------------------+
| Error Code          (32 bit) |
+------------------------------+
```

Example resetting stream 3 due to caller cancellation:

```text
00 00 04       Length = 4
03             Type = RST_STREAM
00             Flags = 0
00 00 00 03    Stream ID = 3
00 00 00 08    Error Code = CANCEL (0x08)
```

Total **13 bytes**: 9-byte frame header + 4-byte payload. RST_STREAM cannot use stream ID 0; receiving RST_STREAM with ID 0 is a **connection-level PROTOCOL_ERROR**. Receiving RST_STREAM with a payload length other than 4 bytes is a connection-level **FRAME_SIZE_ERROR**.

### RST_STREAM Means No Further Frames May Be Sent on That Stream

After emitting RST_STREAM, the endpoint must not send any further frames on that stream. However, it may still receive frames the peer **had already placed on the wire before receiving the reset**; the implementation must handle or ignore them cleanly without corrupting connection state like HPACK or flow control.

This is why "send reset and immediately discard all knowledge of incoming wire bytes" breaks low-level parsers/codecs.

## 6. Key HTTP/2 Error Codes

| Code | Hex | Typical meaning | Retry hint |
| --- | --- | --- | --- |
| `NO_ERROR` | `0x00` | No error; used for graceful GOAWAY | Not a business outcome |
| `PROTOCOL_ERROR` | `0x01` | Protocol violation | Usually fix configuration/protocol |
| `INTERNAL_ERROR` | `0x02` | Unexpected internal failure | Retry only per idempotency/backoff |
| `FLOW_CONTROL_ERROR` | `0x03` | Flow-control violation | Investigate protocol/flow control |
| `SETTINGS_TIMEOUT` | `0x04` | SETTINGS not ACKed in time | Connection/protocol error |
| `STREAM_CLOSED` | `0x05` | Frame invalid for stream state | Investigate lifecycle |
| `FRAME_SIZE_ERROR` | `0x06` | Invalid frame size | Framing error |
| `REFUSED_STREAM` | `0x07` | Stream refused **prior to processing** | Replayable per RFC if peer complies |
| `CANCEL` | `0x08` | Stream no longer needed or canceled | Does not prove request unprocessed |
| `COMPRESSION_ERROR` | `0x09` | HPACK/field compression error | Usually affects connection |
| `CONNECT_ERROR` | `0x0a` | Connection error on CONNECT-related stream | Context-dependent |
| `ENHANCE_YOUR_CALM` | `0x0b` | Peer deems resource usage excessive | Shed load, back off |
| `INADEQUATE_SECURITY` | `0x0c` | Security properties insufficient | Fix TLS/security config |
| `HTTP_1_1_REQUIRED` | `0x0d` | Peer requires HTTP/1.1 | Controlled fallback |

Never turn every error code into "retry immediately." `CANCEL`, `INTERNAL_ERROR`, and TCP close can all occur **after** the server processed part or all of the request.

### REFUSED_STREAM Has a Special Contract

RFC 9113 specifies `REFUSED_STREAM` is used when the endpoint **has not processed** the request on that stream. If any bytes/request state were already handed up to the application where side effects could occur, the server **must not** claim `REFUSED_STREAM`.

This is a stronger signal than `CANCEL`: HTTP-level retry can be safe even for non-idempotent methods, **provided the peer obeys the protocol**. You still need retry budgets, replayable bodies, and loop protections.

## 7. CANCEL Does Not Undo Committed Transactions

Consider a side-effecting POST:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEADERS stream 5 POST /charge
    C->>S: DATA stream 5 END_STREAM
    Note over S: Transaction written to DB
    Note over C: Caller deadline expired
    C->>S: RST_STREAM stream 5 CANCEL
    Note over S: Reset arrives too late to roll back
    S--xC: Response has no receiver left
```

Client timeout/`RST_STREAM(CANCEL)` **does not prove** the server never executed the charge. If retrying the POST on another stream or connection, the server needs an **idempotency key** and deduplication/transaction semantics.

### Differences Among Three Kinds of "Cancel"

- **Local future.cancel():** caller no longer wants the result; may be purely local state.
- **HTTP/2 RST_STREAM(CANCEL):** protocol signal terminating the stream; peer may already have processed it.
- **Business cancellation:** domain request to stop/compensate; requires its own contract and may fail if side effects already committed.

Never conflate these three concepts.

## 8. Wire Format of GOAWAY

GOAWAY has **type = 0x07**, **stream ID in the HTTP/2 frame header must be 0**, and a minimum **8-byte** payload:

```text
+----------------------------------+
| Length >= 8             (24 bit) |
| Type = 0x07              (8 bit) |
| Flags = 0                (8 bit) |
| R + Stream ID = 0       (32 bit) |
+----------------------------------+
| R + Last-Stream-ID      (32 bit) |
| Error Code             (32 bit) |
| Debug Data             (0..N B) |
+----------------------------------+
```

Example clean GOAWAY with last-stream-id 3 and no debug data:

```text
00 00 08       Length = 8
07             Type = GOAWAY
00             Flags = 0
00 00 00 00    Frame Stream ID = 0 (connection scope)
00 00 00 03    Last-Stream-ID = 3
00 00 00 00    Error Code = NO_ERROR
```

Total **17 bytes** = 9 header + 8 payload. `last-stream-id` is 31 bits, not a `ChannelId` or TCP sequence number.

### Distinguish Two Stream IDs in GOAWAY

- **Frame header Stream Identifier = 0:** GOAWAY always applies to the entire connection.
- **Payload Last-Stream-ID = N:** highest **peer-initiated stream** that the GOAWAY sender **has processed or might have processed**.

Confusing these two fields leads to broken retries or mistaking GOAWAY for a frame belonging to stream N.

## 9. What Does Last-Stream-ID Actually Tell You?

Suppose the client opened odd streams 1, 3, 5, and 7. The server sends:

```text
GOAWAY(lastStreamId=3, NO_ERROR)
```

Deductions:

| Stream client sent | Compared to last ID 3 | Valid conclusion |
| --- | --- | --- |
| 1 | `<= 3` | Server **may have processed** |
| 3 | `<= 3` | Server **may have processed** |
| 5 | `> 3` | Server **did not process** that stream per GOAWAY contract |
| 7 | `> 3` | Server **did not process** that stream per GOAWAY contract |

The server may have finished stream 1's response, be mid-processing stream 3, or not have started stream 3 yet; last ID gives only the **processing boundary**, not a list of successes or failures.

### Resulting Retry Logic

- Requests on stream IDs **greater than** the peer's GOAWAY last-stream-id can be re-sent on a **new connection** under the HTTP/2 guarantee: the GOAWAY sender did not process them.
- Requests on stream IDs **less than or equal to** last-stream-id without a complete response have unknown outcomes; retry only per idempotency rules or using an application idempotency key.
- Requests that already received a valid full response are **never retried**, regardless of a later GOAWAY.
- Requests where it is unknown whether a stream ID was actually assigned/sent must be classified using evidence from the pipeline/codec rather than guessing "definitely unsent."

### When No GOAWAY Arrives

RFC 9113 treats the effective last-stream-id as the **highest possible ID** if a connection dies without GOAWAY. Thus no signal proves an in-flight request went unprocessed; you must rely on idempotency or other trustworthy evidence.

## 10. GOAWAY Does Not Close the Socket Immediately

GOAWAY enables **graceful draining**:

```text
t0: Server has active streams 1,3,5
t1: Server sends GOAWAY, stops accepting new streams
t2: Stream 3 completes
t3: Stream 1 completes
t4: Stream 5 completes
t5: Server closes TCP connection
```

A client receiving GOAWAY must stop opening **new streams on that connection**, yet **must not treat all existing streams as immediately failed**. Valid already-accepted streams can continue receiving DATA, trailers, and END_STREAM before the parent closes.

### Two States to Separate

- **Draining:** connection accepts no new work; existing streams retain deadlines and a chance to finish.
- **Closed:** transport is closed; all incomplete streams must terminate locally.

There may be a `NO_ERROR` GOAWAY for maintenance, an error GOAWAY to close promptly, or sudden parent socket death with no chance to emit GOAWAY.

## 11. Multiple GOAWAYs and Monotonicity of Last-Stream-ID

The RFC permits an endpoint to send **multiple GOAWAYs** as conditions evolve. Subsequent GOAWAYs **must not increase** `last-stream-id`, because the peer may already have retried streams above the earlier bound.

Example:

```text
GOAWAY #1: last = 2147483647, NO_ERROR  (advance shutdown notice)
[wait briefly for peers to notice]
GOAWAY #2: last = 9, NO_ERROR           (lock in streams possibly processed)
[drain streams <=9]
TCP close
```

After sending `last=9`, you must never later send `last=15`. Doing so could cause the peer to have retried streams 11, 13, 15 on another connection while the old connection still processes them, duplicating side effects.

### Two-Phase Graceful GOAWAY

A server can send an initial GOAWAY with the maximum last-stream-id `2^31-1` and `NO_ERROR` to signal shutdown start. After a brief settle delay, the server sends a follow-up GOAWAY with the actual highest received/processed stream ID, then waits for bounded draining.

Note: the initial GOAWAY with max last ID **does not yet prove any request was unprocessed**; you need the follow-up lower value or other proof.

## 12. Abrupt Termination: TCP FIN, RST, and TLS Failures

Events such as:

- Peer process crashes or receives `kill -9`;
- TCP RST or abrupt peer close;
- Load balancer/NAT drops the socket;
- TLS close before streams reach END_STREAM;
- Network drop triggering liveness/idle timers;
- Netty `EventLoopGroup` shutting down with active streams.

All share the same consequence: no more HTTP/2 frames can be sent or received on the old parent.

### What Is Known and Unknown

The client **knows** the connection is dead and incomplete responses cannot arrive on the old socket. The client **does not know** how many request bytes the server read, whether side effects committed, or whether the server sent a response whose bytes never reached the caller.

Even when Netty `writeAndFlush(HEADERS/DATA)` succeeds, that **does not** prove the server processed the request. TCP's reliable byte stream does not replace application confirmation.

### Cleanup Rules

On parent `channelInactive`:

1. Mark the connection terminal.
2. Reject new stream-open requests.
3. Fail all pending incomplete exchanges with a cause distinguishing connection loss.
4. Cancel per-stream timeouts and retry/open-queue timers.
5. Clean up retained DATA buffers, response aggregators, and worker tasks.
6. Hand off to the retry coordinator to execute policy on a **new connection**, never "resurrecting" the dead parent.
7. Remove/evict the connection from the pool and decrement in-flight counters.

## 13. Retry Decisions Are Multi-Dimensional

Do not do this:

```java
if (goAwayReceived || resetReceived || connectionClosed) {
    retryEverything();
}
```

Check:

- Did the request already receive a full response?
- Is the stream ID greater than GOAWAY's `last-stream-id`?
- Was the reset code `REFUSED_STREAM`, guaranteeing no processing occurred?
- Is the operation idempotent or carrying an idempotency key?
- Can the request body be replayed from the beginning?
- Do deadline, attempt budget, and quotas still allow it?
- Is backoff required for `ENHANCE_YOUR_CALM`/overload?
- Would a security/protocol error simply recur on a new connection?

### Policy Table

| Event | Likelihood server processed | Action |
| --- | --- | --- |
| Full response HEADERS/DATA/END_STREAM | Outcome known | Return response, do not retry |
| Valid `RST_STREAM(REFUSED_STREAM)` | Peer confirms **unprocessed** | May retry within budget |
| GOAWAY and `streamId > lastStreamId` | Peer confirms **unprocessed** | May retry on another connection |
| GOAWAY and `streamId <= lastStreamId` | Uncertain | Retry only if idempotent/idempotency key |
| `RST_STREAM(CANCEL)` | May have processed | Do not auto-retry non-idempotent ops |
| `RST_STREAM(INTERNAL_ERROR)` | May have processed | Consider idempotent retry with backoff |
| TCP close without GOAWAY | Uncertain | Retry based on idempotency, not "socket closed" |
| `GOAWAY(NO_ERROR)` | Connection termination only | Not a business outcome |
| Repeated cert/ALPN/PROTOCOL_ERROR | Likely config/protocol error | Fail/alert, avoid retry storms |

### "Safe to Replay" Differs from "Guaranteed Business Exactness"

`REFUSED_STREAM` and GOAWAY IDs above `lastStreamId` guarantee at **the signal emitter** that the request was not processed. For side effects spanning multiple systems, architects must still evaluate proxies, delegation, idempotency, and multi-hop retries; never use an HTTP/2 stream ID as a durable idempotency key.

## 14. Idempotency Key Differs from Stream ID

A stream ID is unique only within **one HTTP/2 connection** and restarts after reconnecting. One logical POST can span two connections:

```text
Connection A: stream 7, POST /orders, Idempotency-Key: op-abc
Connection A: socket close, unknown whether server committed
Connection B: stream 1, POST /orders, Idempotency-Key: op-abc
```

To avoid creating two orders, the server must process `Idempotency-Key` scoped by caller/tenant using durable deduplication and proper transactions. Stream ID 7 cannot serve as a global key because other clients and other connections also have stream 7.

### Deduplication Logic Must Bind to the Business Commit

```text
BEGIN TRANSACTION
  lookup (tenant, idempotencyKey)
  if outcome already exists → return stored outcome
  if not → execute mutation + persist outcome atomically
COMMIT
```

This is pseudocode for **business semantics**, not an automatic feature of Netty or HTTP/2. You must manage key TTLs, conflicts when the same key carries a different payload, authentication, response caching, and crash recovery.

## 15. Netty 4.x: Distinguishing Parent and Child Channels

Typical multiplexing pipeline:

```text
parent SocketChannel (TCP/TLS)
    ├── SslHandler (if HTTPS + ALPN h2)
    ├── Http2FrameCodec
    └── Http2MultiplexHandler
          ├── child Http2StreamChannel stream 1 → request handler A
          ├── child Http2StreamChannel stream 3 → request handler B
          └── child Http2StreamChannel stream 5 → request handler C
```

In this configuration:

- `ctx.channel()` inside a **stream handler** is the child Channel.
- `ctx.channel().parent()` is the physical parent Channel.
- `ctx.close()` in a child closes the stream; **it does not close the TCP socket**.
- `parent.close()` terminates the connection, affecting **all** child streams.
- `Http2FrameCodec` handles framing/protocol state; `Http2MultiplexHandler` coordinates child streams.

### Be Careful with Active State

A Netty child `Http2StreamChannel` can become active upon EventLoop registration, **before valid HTTP/2 HEADERS have been sent/received**. Never use `channel.isActive()` to conclude a request definitely reached the peer.

A stream is truly open on the HTTP/2 wire only once its initial valid HEADERS frame has been processed successfully; allocating/opening the child Channel is not application delivery confirmation.

## 16. Netty API for RST_STREAM

Netty 4.1 provides:

```java
import io.netty.handler.codec.http2.DefaultHttp2ResetFrame;
import io.netty.handler.codec.http2.Http2Error;

ctx.writeAndFlush(new DefaultHttp2ResetFrame(Http2Error.CANCEL));
```

This runs **inside a child Http2StreamChannel handler** with `Http2MultiplexHandler` on the parent; Netty attaches the frame to the corresponding stream.

Common codes:

```java
new DefaultHttp2ResetFrame(Http2Error.CANCEL);
new DefaultHttp2ResetFrame(Http2Error.REFUSED_STREAM);
new DefaultHttp2ResetFrame(Http2Error.PROTOCOL_ERROR);
```

**Use `REFUSED_STREAM` only when certain no request processing occurred.** Never treat it as a "generic error so the client retries quickly" after the server has already called business services.

### Closing a Child May Also Emit CANCEL

`Http2MultiplexHandler` Javadocs note that closing a child `Http2StreamChannel` can cause Netty to emit `Http2ResetFrame(CANCEL)` when needed. If a specific error code is desired, write `DefaultHttp2ResetFrame(error)` directly on the child or use the `Http2FrameStreamException` mechanism of your Netty version.

Do not simultaneously send resets and close the child from competing callbacks without clear guards/lifecycle policies; the goal is **exactly-once** application completion with no DATA writes after reset.

## 17. Netty API for GOAWAY: Outbound Last-Stream-ID Is Codec-Managed

An important distinction compared to hand-rolling HTTP/2 wire bytes:

```java
import io.netty.handler.codec.http2.DefaultHttp2GoAwayFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.handler.codec.http2.Http2GoAwayFrame;

Http2GoAwayFrame notice =
    new DefaultHttp2GoAwayFrame(Http2Error.NO_ERROR)
        .setExtraStreamIds(Integer.MAX_VALUE);

parent.writeAndFlush(notice);
```

Netty Javadocs specify **the application must not directly set `last-stream-id` on an outbound `Http2GoAwayFrame`**. Instead, use `setExtraStreamIds(...)`; the codec computes the proper last ID from local state/bounds. `lastStreamId()` on the frame object is meant for **inbound GOAWAY** populated by the decoder; on a newly created outbound object it may return `-1`.

### Why Does extraStreamIds Exist?

While a GOAWAY notice is in flight on the network, the client may already have opened additional streams before learning the connection is closing. Extra IDs let the codec reserve an ID margin during graceful shutdown. Per Netty's API, `setExtraStreamIds(Integer.MAX_VALUE)` is documented to support a wide initial GOAWAY announcement for graceful draining.

Never treat `extraStreamIds` as a business request quota; it is strictly a parameter for *computing `last-stream-id`* in the GOAWAY frame.

## 18. Netty Code: Client Handling RST_STREAM Inside a Child Stream

Example **`ClientReplyHandler`** receiving HEADERS/DATA for one request, failing the right promise on reset, capping body RAM, cleaning up on child close, and never closing the parent for stream-level errors.

**Example file:** `ClientReplyHandler.java`, Netty 4.1.x.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.DefaultHttp2ResetFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.handler.codec.http2.Http2StreamFrame;
import io.netty.util.concurrent.Promise;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.channels.ClosedChannelException;
import java.nio.charset.StandardCharsets;

public final class ClientReplyHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    private static final int MAX_BODY_BYTES = 64 * 1024;
    private final Promise<String> reply;
    private final ByteArrayOutputStream bytes =
        new ByteArrayOutputStream();
    private boolean gotFinalHeaders;
    private boolean finished;
    private int statusCode;

    public ClientReplyHandler(Promise<String> reply) {
        this.reply = reply;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                Http2StreamFrame frame) {
        if (finished) {
            return;
        }

        if (frame instanceof Http2ResetFrame) {
            Http2ResetFrame reset = (Http2ResetFrame) frame;
            fail(ctx, new IOException(
                "HTTP/2 RST_STREAM code=" + reset.errorCode()));
            return;
        }

        if (frame instanceof Http2HeadersFrame) {
            Http2HeadersFrame hf = (Http2HeadersFrame) frame;

            if (hf.headers().status() != null) {
                String raw = hf.headers().status().toString();
                int code;
                try {
                    code = Integer.parseInt(raw);
                } catch (NumberFormatException badStatus) {
                    failAndReset(ctx, "Malformed :status");
                    return;
                }
                if (code >= 200) {
                    gotFinalHeaders = true;
                    statusCode = code;
                } // 1xx informational responses do not complete.
            }

            if (hf.isEndStream()) {
                finish(ctx);
            }
            return;
        }

        if (frame instanceof Http2DataFrame) {
            Http2DataFrame df = (Http2DataFrame) frame;
            ByteBuf data = df.content();
            int n = data.readableBytes();

            if (!gotFinalHeaders || n > MAX_BODY_BYTES - bytes.size()) {
                failAndReset(ctx, "Body overflow or missing final headers");
                return;
            }

            byte[] copy = new byte[n];
            data.getBytes(data.readerIndex(), copy);
            bytes.write(copy, 0, copy.length);

            if (df.isEndStream()) {
                finish(ctx);
            }
        }
        // SimpleChannelInboundHandler auto-releases inbound DATA.
    }

    private void finish(ChannelHandlerContext ctx) {
        if (finished) return;
        if (!gotFinalHeaders) {
            failAndReset(ctx, "Missing final response headers");
            return;
        }

        finished = true;
        String body = new String(bytes.toByteArray(),
                                 StandardCharsets.UTF_8);
        if (statusCode >= 400) {
            reply.tryFailure(new IOException(
                "HTTP response status=" + statusCode + " body=" + body));
        } else {
            reply.trySuccess(body);
        }
        // END_STREAM does not require closing parent.
        // Child will be closed/cleaned up by Netty per stream lifecycle.
    }

    private void failAndReset(ChannelHandlerContext ctx, String reason) {
        if (finished) return;
        finished = true;
        reply.tryFailure(new IOException(reason));
        // Write reset while child is still usable, then close child.
        ctx.writeAndFlush(
            new DefaultHttp2ResetFrame(Http2Error.CANCEL))
            .addListener((ChannelFutureListener) written -> ctx.close());
    }

    private void fail(ChannelHandlerContext ctx, Throwable cause) {
        if (finished) return;
        finished = true;
        reply.tryFailure(cause);
        // Close only child stream; never ctx.channel().parent().close().
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        if (!finished) {
            finished = true;
            reply.tryFailure(new ClosedChannelException());
        }
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        if (!finished) {
            finished = true;
            reply.tryFailure(new IOException(
                "HTTP/2 reply handler removed"));
        }
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx,
                                Throwable cause) {
        fail(ctx, cause);
    }
}
```

### Key Takeaways

- Each stream has **one handler instance and one Promise**.
- `RST_STREAM` fails only the child stream's promise; sibling streams keep running.
- The `finished` flag prevents double completion across reset, normal END_STREAM, and `channelInactive`.
- Received `ByteBuf` is only **copied** in the callback; `SimpleChannelInboundHandler` auto-releases.
- `MAX_BODY_BYTES` stops a peer from sending an unbounded body and exhausting RAM.
- Response `:status >= 400` is not an HTTP/2 framing error; the example maps it to a caller failure per business API.
- For binary/UTF-8 chunks, the example accumulates bytes and decodes after END_STREAM rather than decoding per DATA frame assuming every frame ends on a complete UTF-8 character.

### Notes on the Error Path

This is a **teaching handler**, not a complete RPC library. `failAndReset` deliberately marks terminal state, writes `RST_STREAM` while the child is still open, and only then closes the child in the write listener. Production apps should add request deadlines, cancellation listeners, write-failure handling, and error-code selection policies; never let another callback close the child before the reset traverses the pipeline.

## 19. Stream Cancellation Pattern: Send RST_STREAM Before Closing Child

When actively resetting a stream, **do not** close the child blindly before calling write reset: an already-closed child can reject the outbound frame. A cleaner pattern:

```java
private void abortStream(ChannelHandlerContext ctx,
                         Promise<?> result,
                         Throwable cause,
                         Http2Error error) {
    // Caller guarantees this runs on the child EventLoop
    // and is invoked once via a completion guard.
    result.tryFailure(cause);

    ctx.writeAndFlush(new DefaultHttp2ResetFrame(error))
       .addListener((ChannelFutureListener) written -> {
           // Closing the child does not mean closing the parent.
           ctx.close();
       });
}
```

This is an **illustrative helper** that must be paired with state guards in real handlers. If the handler already completed or the child is already inactive, do not send another reset. With `SimpleChannelInboundHandler`, inbound reference-counted DATA is still auto-released after the callback; do not keep references to re-send.

### Avoiding Two Sources of Reset

If the application calls `ctx.close()` on a child, `Http2MultiplexHandler` may automatically emit `CANCEL` as needed. If you also manually write `RST_STREAM`, check your Netty version and stream state to avoid duplicate resets or failed write futures. Best practice is picking one unified abort path per request.

## 20. Netty Code: Stop-New-Streams and Graceful GOAWAY on the Parent

A skeleton for two-phase server draining:

**Example file:** `H2GracefulDrain.java`. This logic belongs **on the parent Channel**, not inside each child handler.

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.handler.codec.http2.DefaultHttp2GoAwayFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.handler.codec.http2.Http2GoAwayFrame;

import java.util.concurrent.TimeUnit;

public final class H2GracefulDrain {
    private H2GracefulDrain() {}

    public static void begin(Channel parent,
                             long settleMillis,
                             long drainMillis) {
        if (settleMillis < 0 || drainMillis <= 0) {
            throw new IllegalArgumentException("Invalid drain budget");
        }

        Runnable start = () -> {
            if (!parent.isActive()) return;

            // Application must gate new work independently,
            // rather than relying on the codec to throttle business queues.
            Http2GoAwayFrame initial =
                new DefaultHttp2GoAwayFrame(Http2Error.NO_ERROR)
                    .setExtraStreamIds(Integer.MAX_VALUE);

            parent.writeAndFlush(initial)
                .addListener((ChannelFutureListener) sent -> {
                    if (!sent.isSuccess()) {
                        parent.close();
                    }
                });

            // After giving the first GOAWAY a window to reach the client,
            // the next GOAWAY uses the codec-computed last-stream-id.
            parent.eventLoop().schedule(() -> {
                if (!parent.isActive()) return;
                parent.writeAndFlush(
                    new DefaultHttp2GoAwayFrame(Http2Error.NO_ERROR))
                    .addListener((ChannelFutureListener) sent -> {
                        if (!sent.isSuccess()) parent.close();
                    });
            }, settleMillis, TimeUnit.MILLISECONDS);

            // Hard deadline: production apps should close early when
            // active streams == 0, not solely wait on this timer.
            parent.eventLoop().schedule(
                parent::close,
                settleMillis + drainMillis,
                TimeUnit.MILLISECONDS);
        };

        if (parent.eventLoop().inEventLoop()) {
            start.run();
        } else {
            parent.eventLoop().execute(start);
        }
    }
}
```

### This Is a Skeleton, Not a Full Graceful Lifecycle Manager

Production additions needed:

- Service-level gate stopping new streams **just before** GOAWAY; never admit new business work just because the frame is still on the way;
- Active stream counter driven by request/stream lifecycle, including response streaming;
- Early close **when active count = 0** or waiting up to the bounded deadline;
- Idempotency/generation token preventing scheduling drain twice;
- Canceling shutdown timers if the parent closes early;
- Overflow guarding when summing `settle + drain` (callers must pass reasonable values);
- Handling `RejectedExecutionException` if the EventLoop is shutting down;
- Awaiting necessary outbound writes or failing them at deadline expiry;
- Testing real GOAWAY through the HTTP/2 codec without forcing `last-stream-id` on `DefaultHttp2GoAwayFrame`.

**GOAWAY write future success** proves only that Netty processed the frame locally outbound; it does not prove the peer received it or that requests finished draining.

## 21. Netty: Receiving GOAWAY and Handling Notifications at the Right Layer

`Http2MultiplexHandler` processes connection-level frames and notifies child streams of events such as GOAWAY/RST_STREAM. Javadocs state children can receive notifications via **user events**, while connection-level events can continue propagating down the parent pipeline.

Recommended design:

- A **connection coordinator** owns the `draining` flag, received `last-stream-id`, pool membership, and open-stream queue.
- Each **child stream owner** owns the request future, stream ID, deadline, response bytes, and cancellation.
- When GOAWAY arrives, the coordinator stops opening new streams on the parent and classifies pending requests by stream ID.
- Already-accepted valid streams can continue receiving responses; do not fail them en masse on a normal GOAWAY.

### Sample Parent Handler Observing GOAWAY

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http2.Http2GoAwayFrame;
import io.netty.util.ReferenceCountUtil;

final class ParentGoAwayObserver extends ChannelInboundHandlerAdapter {
    private final GoAwayCoordinator coordinator;

    ParentGoAwayObserver(GoAwayCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof Http2GoAwayFrame)) {
            ctx.fireChannelRead(msg);
            return;
        }

        Http2GoAwayFrame frame = (Http2GoAwayFrame) msg;
        try {
            // Inbound frame already has last-stream-id filled by codec.
            coordinator.onGoAway(frame.lastStreamId(),
                                  frame.errorCode());
            // Do not retain frame.content() after release.
        } finally {
            ReferenceCountUtil.release(frame);
        }
        // Terminal GOAWAY consumer; if downstream also needs the frame,
        // forward instead of releasing.
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        coordinator.onTransportClosed();
        ctx.fireChannelInactive();
    }
}
```

`GoAwayCoordinator` is a **self-implemented application interface/component** (see section 22). The handler must sit **after** the codec/multiplex stage in the parent pipeline where connection-level GOAWAY propagates. Real setups may also need to catch `userEventTriggered` depending on listener placement and Netty version. Never let a parent callback touch mutable child state directly without dispatching to the proper EventLoop/owner.

### Reference Counting of GOAWAY

`Http2GoAwayFrame` is a `ByteBufHolder` whose `content()` carries optional debug data. When a terminal consumer finishes with it, release the frame if ownership was taken. If forwarding via `ctx.fireChannelRead(msg)`, ownership passes downstream—**do not release right away**. If copying debug data to log, bound byte count and sanitize sensitive content.

## 22. Retry Classifier: Separating Pure Decisions from Netty Callbacks

Instead of embedding retry branches inside `channelInactive`, extract a small function to classify signals. The example below is a **standalone policy helper** that neither opens sockets nor retries directly.

**Example file:** `H2RetryDecision.java`.

```java
public final class H2RetryDecision {
    private H2RetryDecision() {}

    public enum Advice {
        ALREADY_COMPLETED,
        REPLAY_UNPROCESSED,
        RETRY_IF_IDEMPOTENT,
        DO_NOT_RETRY
    }

    // Apply only when inbound GOAWAY comes from the peer/connection
    // and streamId was genuinely assigned by the HTTP/2 codec.
    public static Advice fromGoAway(int streamId,
                                    int lastStreamId,
                                    boolean alreadyCompleted,
                                    boolean idempotent) {
        if (alreadyCompleted) {
            return Advice.ALREADY_COMPLETED;
        }
        if (streamId <= 0 || lastStreamId < 0) {
            return idempotent
                ? Advice.RETRY_IF_IDEMPOTENT
                : Advice.DO_NOT_RETRY;
        }
        if (streamId > lastStreamId) {
            return Advice.REPLAY_UNPROCESSED;
        }
        return idempotent
            ? Advice.RETRY_IF_IDEMPOTENT
            : Advice.DO_NOT_RETRY;
    }

    public static Advice fromReset(long errorCode,
                                   boolean alreadyCompleted,
                                   boolean idempotent) {
        if (alreadyCompleted) {
            return Advice.ALREADY_COMPLETED;
        }
        if (errorCode == 0x07L) { // REFUSED_STREAM
            return Advice.REPLAY_UNPROCESSED;
        }
        return idempotent
            ? Advice.RETRY_IF_IDEMPOTENT
            : Advice.DO_NOT_RETRY;
    }

    public static Advice fromUnexpectedClose(
            boolean alreadyCompleted, boolean idempotent) {
        if (alreadyCompleted) {
            return Advice.ALREADY_COMPLETED;
        }
        return idempotent
            ? Advice.RETRY_IF_IDEMPOTENT
            : Advice.DO_NOT_RETRY;
    }
}
```

### Conditions That Must Be Checked Outside the Classifier

- `REPLAY_UNPROCESSED` means **eligible per HTTP/2 protocol**, not "retry immediately."
- Verify whether the request body is replayable (one-shot streaming inputs usually are not).
- Check deadlines, retry counts, jittered backoff, and rate/queue quotas.
- Check authentication/authorization, target service endpoint, and tenant scope.
- Check application idempotency if upstream/intermediary semantics require it.
- If the caller future was canceled, do not retry even if the classifier returns `REPLAY_UNPROCESSED`.
- New connections must pass TLS ALPN/hostname verification; never reuse a GOAWAY parent.

## 23. What Should a GOAWAY Coordinator Do?

A connection coordinator can track state:

```text
ConnectionState {
    phase: READY | DRAINING | CLOSED
    lastGoAwayStreamId: 2^31 - 1 (initially before any GOAWAY)
    errorCode: last received
    activeStreams: Map<streamId, StreamExchange>
    pendingOpens: bounded queue
    drainDeadline
    parentChannel
}
```

When GOAWAY arrives:

1. Transition `READY → DRAINING`; block new opens on the parent.
2. Keep `lastStreamId` **non-increasing** across multiple GOAWAYs, taking the minimum on decreasing updates.
3. Classify streams with ID **greater than** last: definitely unprocessed, eligible for retry on a new connection.
4. Streams with ID **<= last** may still receive responses while the parent remains open; do not fail prematurely.
5. Never abuse `REFUSED_STREAM`/`GOAWAY` into an infinite retry loop.
6. Monitor close/timeout and complete futures exactly once.
7. Track active streams/drain deadline, then close/discard the parent when appropriate.

### Race While a Stream Open Is Pending

The client may schedule `Http2StreamChannelBootstrap.open()` right as GOAWAY arrives. Because a child can become active before HEADERS actually allocates a stream ID, the coordinator should:

- Gate new requests **before submitting open**;
- Recheck `draining` right before writing HEADERS;
- If GOAWAY strikes mid-race, let the codec/open future surface the failure and clean up the child;
- Classify retries using a **confirmed** stream ID whenever possible, never guessing IDs for unsent HEADERS;
- Never open new streams on the parent once GOAWAY has been received.

## 24. Exactly-Once Completion: Promise, Timeout, Reset, Close

A single request can have multiple callbacks racing:

```text
t0  send HEADERS
t1  app schedules deadline timer
t2  receive response DATA
t3  deadline task fires
t4  receive RST_STREAM or GOAWAY
t5  parent channelInactive
```

You must avoid succeeding/failing the promise twice, retrying after the caller already got a result, or releasing a ByteBuf twice.

**State machine pattern:**

```text
NEW → OPENING → WRITING → WAITING_RESPONSE
                         ├─ END_STREAM → COMPLETED
                         ├─ RST_STREAM → FAILED
                         ├─ TIMEOUT → CANCELLED/FAILED
                         ├─ PARENT_CLOSE → FAILED/RETRY_ELIGIBLE
                         └─ GOAWAY → DRAINING/RETRY_ELIGIBLE

Terminal:
  complete promise once
  cancel timeout
  release retained buffers
  decrement per-connection active count
  stop touching child channel after release/close
```

### EventLoop Confinement

Use the child/parent EventLoop to serialize state mutations; if a business worker finishes on another thread, call `ctx.executor().execute(...)` to update child state. `ConcurrentHashMap` alone does not prevent races among timeouts, responses, resets, and cancellation; identity/generation guards and exactly-once cleanup are still required.

### Old Timers Must Not Cancel New Requests

When a retry opens a new stream, an old stream's timer must never erase the new stream's state. Key pending state by **connection identity + stream identity + logical request generation** where needed, or bind each timer/Promise strictly to its owning child Channel.

## 25. GOAWAY and Connection Pools

With HTTP/2, a connection pool typically manages:

- Multiple **parent connections** to an origin (per TLS/ALPN/host policy);
- Multiple **concurrent child streams** per parent;
- Streams/connection limits from SETTINGS + capacity policy;
- A bounded pending request queue with deadlines;
- Connection-level health, GOAWAY/drain state, and rebalancing.

When a parent receives GOAWAY:

1. Stop selecting that parent for new requests.
2. Route new requests to another parent or create a new connection.
3. Let valid in-flight streams finish within a bounded drain.
4. Close/discard the parent once no active streams remain or the deadline expires.
5. Never return the parent to the **healthy ready** pool merely because its TCP socket is still active.

### Do Not Confuse ChannelPool with an HTTP/2 Stream Pool

A `FixedChannelPool` caps borrowed TCP **Channels**; it has no built-in understanding of `SETTINGS_MAX_CONCURRENT_STREAMS` or HTTP/2 stream concurrency. The parent pool and stream scheduler must cooperate; a borrowed parent can serve many requests simultaneously. Never call `release(parent)` per stream as if it were an individual HTTP/1.1 request without a matching ownership contract.

## 26. Service-Level Graceful Shutdown: Recommended Order

A service handling HTTP/2 traffic should follow this sequence:

1. Transition the service to **stopping**: readiness/health gates reject new external traffic.
2. Stop internal producers from initiating new streams.
3. For open parents, send an initial **GOAWAY NO_ERROR** to announce draining.
4. Wait a settle period for peers to notice, then send a final GOAWAY with the determinable `last-stream-id`.
5. Grant processed streams a **bounded grace period**, enforcing per-stream deadlines.
6. When active streams hit 0, close parents early; on deadline expiry, cancel/reset remaining streams and close parents.
7. Complete/fail all pending Promises, cancel timers, and close shared resources.
8. Shut down `EventLoopGroup` in ownership order (after closing Channels and draining callbacks).
9. Shut down service-owned TLS/resolver/worker pools per their lifecycles.
10. Emit metrics/traces tracking requests completed, canceled, retried, or failed due to server drain.

### Never Block on the EventLoop

`parent.closeFuture().sync()` or `eventLoopGroup.shutdownGracefully().sync()` is fine on the **main/lifecycle thread** after stopping work; never call them from `channelRead0`, `userEventTriggered`, timer callbacks, or any EventLoop handler.

### Do Not Use Fixed Sleeps as a State Machine

The skeleton uses timers to illustrate the two phases, yet production must track active stream counts, response completions, shutdown acknowledgments, and early-close conditions. Sleeping an arbitrary duration and closing the socket can sever unfinished requests.

## 27. Distinguish GOAWAY Errors from Request Errors

`GOAWAY(NO_ERROR)` states that **the connection is ending cleanly**, not whether stream 1 returned 200 or 500. Similarly:

- `RST_STREAM(PROTOCOL_ERROR)` is not HTTP response `400 Bad Request`;
- `RST_STREAM(INTERNAL_ERROR)` is not HTTP response `500 Internal Server Error`;
- `GOAWAY(ENHANCE_YOUR_CALM)` is a connection-level HTTP/2 resource/overload signal, not an API business response;
- `HEADERS(:status=404) + END_STREAM` is a **protocol-valid** complete HTTP response, even though the status indicates a domain error.

Your error model should include:

```java
enum FailureLayer {
    HTTP_RESPONSE,       // Valid HTTP status present.
    STREAM_RESET,        // RST_STREAM + code.
    CONNECTION_GOAWAY,   // GOAWAY + last ID + code.
    TRANSPORT_CLOSE,     // Socket gone.
    TLS_FAILURE,         // TLS/ALPN/verification.
    LOCAL_TIMEOUT,       // Client-side deadline.
    LOCAL_OVERLOAD       // Queue/stream quota.
}
```

Throwing a single `IOException("request failed")` across all layers obscures retry classification and observability.

## 28. ByteBuf and ReferenceCountUtil Rules During Shutdown

`Http2DataFrame` typically carries a `ByteBuf` and implements `ReferenceCounted`. `Http2GoAwayFrame` is also a `ByteBufHolder` containing optional debug data.

| Object | Who owns it and when? | Cleanup |
| --- | --- | --- |
| Inbound DATA to `SimpleChannelInboundHandler<Http2StreamFrame>` | Handler reading inside callback | Base handler auto-releases |
| Inbound DATA to `ChannelInboundHandlerAdapter` | App handler/consumer | Explicit release or forward ownership |
| Outbound DATA passed to `writeAndFlush` | Netty outbound pipeline | Never release buffer after ownership handoff |
| Retained DATA for async worker | Worker/application | Release once even on timeout/cancel |
| Inbound GOAWAY debug data | Terminal consumer or downstream | Release frame after processing/forwarding |
| Pending aggregated response | Per-stream owner | Clear on success/reset/close |
| Pending GOAWAY retry metadata | Connection coordinator | Copy primitives/immutable fields; never keep frame ByteBuf |

If a worker holds retained slices when the parent closes, calling `ctx.close()` alone does not free references outside the pipeline. Clean up worker tasks and buffers via their owners. Netty's leak detector helps spot leaks, yet **does not** replace lifecycle design.

### Do Not Log Entire debugData

GOAWAY debug data is purely diagnostic with no mandatory protocol semantics. A peer can send arbitrary bytes, sensitive data, or non-UTF-8 content. Cap logged bytes, sanitize, and prevent remote peers from inflating log volume unboundedly.

## 29. TLS, ALPN, and GOAWAY in HTTPS

For `https://` using HTTP/2:

```text
TCP connect
  ↓
TLS handshake + ALPN "h2"
  ↓
HTTP/2 preface/SETTINGS
  ↓
HEADERS/DATA across streams
  ↓
GOAWAY or RST_STREAM
  ↓
TLS/TCP close
```

Never send HTTP/2 GOAWAY if the TLS handshake did not establish or ALPN did not select `h2`; it is not a valid frame on an HTTP/1.1 pipeline. And an abrupt TLS close before an HTTP/2 response receives END_STREAM is an **incomplete response**, never marked successful simply because TLS closed cleanly.

### Session Resumption Does Not "Rescue" Old Streams

When opening a new TCP/TLS connection, even if TLS session resumption succeeds, the old connection's HTTP/2 stream IDs, HPACK state, flow-control windows, and pending requests **do not** transfer to the new connection. Retries must open fresh streams and rely on application correlation/idempotency if needed.

### h2c

Cleartext HTTP/2 prior knowledge over TCP also uses GOAWAY/RST_STREAM with the same HTTP/2 semantics. TLS is not required for these control frames to exist, yet **data confidentiality and peer authentication** must be solved separately. Never expose h2c publicly without proper trust boundaries.

## 30. Metrics and Logging for Reset/GOAWAY

| Suggested metric | Meaning |
| --- | --- |
| `h2.stream.reset.count{code}` | Stream resets by error code |
| `h2.stream.timeout.count` | Request timeouts by service/method |
| `h2.goaway.received{code}` | Inbound GOAWAY count and reason |
| `h2.goaway.sent{code}` | Outbound GOAWAY count |
| `h2.goaway.last_stream_id` | Last ID received per connection |
| `h2.connection.drain.duration` | Time from GOAWAY to close |
| `h2.connection.active_streams` | Currently active streams |
| `h2.connection.unexpected_close` | Parent closed with active streams |
| `h2.request.retry{reason}` | Retries triggered by REFUSED_STREAM/GOAWAY/transport |
| `h2.request.retry_rejected` | Retries ineligible |
| `h2.pending_stream_open` | Queue waiting to open streams |
| `h2.stream.response_bytes` | Response content bytes kept/received |
| `h2.connection.outbound_queued_bytes` | Memory/backpressure pressure |

Avoid high cardinality by never attaching raw stream IDs directly as metric labels. Keep request/stream IDs in sampled traces/logs alongside a connection-scoped ID to distinguish stream 1 on different connections.

### Interpreting Metrics

- High `REFUSED_STREAM`: peer overloaded, concurrent stream ceiling, or admission policy.
- High `CANCEL`: caller timeouts/cancellations, slow downstreams, or clients aborting requests.
- `GOAWAY NO_ERROR` rising during deploys/scale-downs: often expected.
- `GOAWAY PROTOCOL_ERROR` rising: check codec interoperability/HPACK/framing.
- Unexpected transport closes rising: investigate proxies, TLS, idle timeouts, network, and EventLoop stalls.

## 31. EmbeddedChannel: Testing Child Streams on RST_STREAM

`EmbeddedChannel` can inject `Http2StreamFrame` directly into a handler without sockets. This test verifies **Promise/cleanup logic**; it cannot prove the Netty HTTP/2 wire codec encodes/decodes RST_STREAM properly on a parent.

**File:** `ClientReplyHandlerTest.java`, JUnit Jupiter.

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.DefaultHttp2ResetFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.util.concurrent.Promise;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ClientReplyHandlerTest {

    @Test
    void streamResetFailsOnlyItsOwnPromise() {
        EmbeddedChannel a = new EmbeddedChannel();
        EmbeddedChannel b = new EmbeddedChannel();

        try {
            Promise<String> resultA = a.eventLoop().newPromise();
            Promise<String> resultB = b.eventLoop().newPromise();

            a.pipeline().addLast(new ClientReplyHandler(resultA));
            b.pipeline().addLast(new ClientReplyHandler(resultB));

            a.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers().status("200"), false));
            b.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers().status("200"), false));

            a.writeInbound(
                new DefaultHttp2ResetFrame(Http2Error.CANCEL));

            assertTrue(resultA.isDone());
            assertFalse(resultA.isSuccess());
            assertFalse(resultB.isDone());
            assertTrue(b.isActive()); // Sibling logic unaffected.
        } finally {
            a.finishAndReleaseAll();
            b.finishAndReleaseAll();
        }
    }

    @Test
    void completedResponseDoesNotBecomeFailureAfterClose() {
        EmbeddedChannel ch = new EmbeddedChannel();
        Promise<String> result = ch.eventLoop().newPromise();

        try {
            ch.pipeline().addLast(new ClientReplyHandler(result));
            ch.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers().status("200"), true));

            assertTrue(result.isSuccess());
            assertEquals("", result.getNow());

            ch.close();
            assertTrue(result.isSuccess()); // Does not alter terminal result.
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

### What Are the Test's Limits?

- A and B here are **two independent EmbeddedChannels**, proving only that the handler does not share mutable state.
- There is no real **parent Http2FrameCodec/Http2MultiplexHandler**; `b.isActive()` does not prove sibling streams survive a real failure on the same TCP connection.
- This code does not verify GOAWAY propagation, HPACK, stream IDs, TLS, or cancel-vs-flow-control races.
- Integration tests with **one real HTTP/2 parent and two child streams** are needed to verify isolation.

## 32. Unit Testing the Retry Classifier with Last-Stream-ID

**File:** `H2RetryDecisionTest.java`. This is a **pure-logic test** needing no sockets.

```java
import org.junit.jupiter.api.Test;

import static H2RetryDecision.Advice.*;
import static org.junit.jupiter.api.Assertions.*;

class H2RetryDecisionTest {

    @Test
    void goAwaySeparatesDefinitelyUnprocessedFromAmbiguous() {
        assertEquals(REPLAY_UNPROCESSED,
            H2RetryDecision.fromGoAway(
                5, 3, false, false));

        assertEquals(DO_NOT_RETRY,
            H2RetryDecision.fromGoAway(
                3, 3, false, false));

        assertEquals(RETRY_IF_IDEMPOTENT,
            H2RetryDecision.fromGoAway(
                1, 3, false, true));

        assertEquals(ALREADY_COMPLETED,
            H2RetryDecision.fromGoAway(
                5, 3, true, false));
    }

    @Test
    void refusedStreamIsStrongerThanCancel() {
        assertEquals(REPLAY_UNPROCESSED,
            H2RetryDecision.fromReset(
                0x07L, false, false)); // REFUSED_STREAM

        assertEquals(DO_NOT_RETRY,
            H2RetryDecision.fromReset(
                0x08L, false, false)); // CANCEL

        assertEquals(RETRY_IF_IDEMPOTENT,
            H2RetryDecision.fromReset(
                0x08L, false, true));
    }

    @Test
    void unexpectedCloseDoesNotProveNonProcessing() {
        assertEquals(DO_NOT_RETRY,
            H2RetryDecision.fromUnexpectedClose(
                false, false));

        assertEquals(RETRY_IF_IDEMPOTENT,
            H2RetryDecision.fromUnexpectedClose(
                false, true));
    }
}
```

For applications using HTTP verbs, `idempotent` must reflect real semantics and business side effects: `GET` is normally safe, while `PUT`/`DELETE` can be idempotent under HTTP semantics yet carry caveats regarding side-effect metadata or backend implementation. Never allow infinite retries merely because an idempotency key exists.

## 33. Testing Binary RST_STREAM/GOAWAY Frame Headers

To practice reading 9-byte frame headers, sample bytes can be parsed with `ByteBuf`. This is **not** a production HTTP/2 codec and does not handle full frame state machines.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class Http2TerminationFrameHeaderTest {

    @Test
    void parsesResetStream3Cancel() {
        ByteBuf b = Unpooled.wrappedBuffer(new byte[] {
            0,0,4,    // Length = 4
            3,        // RST_STREAM
            0,        // flags
            0,0,0,3,  // stream 3
            0,0,0,8   // CANCEL
        });

        try {
            assertEquals(4, b.readUnsignedMedium());
            assertEquals(3, b.readUnsignedByte());
            assertEquals(0, b.readUnsignedByte());
            assertEquals(3, b.readInt() & 0x7fffffff);
            assertEquals(8L, b.readUnsignedInt());
        } finally {
            b.release();
        }
    }

    @Test
    void parsesGoAwayLastStream3NoError() {
        ByteBuf b = Unpooled.wrappedBuffer(new byte[] {
            0,0,8,    // Length = 8
            7,        // GOAWAY
            0,        // flags
            0,0,0,0,  // frame stream ID = 0
            0,0,0,3,  // last-stream-id = 3
            0,0,0,0   // NO_ERROR
        });

        try {
            assertEquals(8, b.readUnsignedMedium());
            assertEquals(7, b.readUnsignedByte());
            assertEquals(0, b.readUnsignedByte());
            assertEquals(0, b.readInt() & 0x7fffffff);
            assertEquals(3, b.readInt() & 0x7fffffff);
            assertEquals(0L, b.readUnsignedInt());
        } finally {
            b.release();
        }
    }
}
```

Over TCP, a 13-byte RST_STREAM or 17-byte GOAWAY can arrive split across multiple socket reads. The `Http2FrameCodec` decoder handles fragmentation; manual byte-parsing tests check layout only, not split/coalesce resilience.

## 34. Integration Tests: Two Streams on One Parent

Real tests with `Http2FrameCodecBuilder` and `Http2MultiplexHandler` should cover these scenarios:

| Scenario | Input/action | Expected |
| --- | --- | --- |
| Client cancels A | RST_STREAM A while B runs | A fails, B returns normal response |
| Peer resets A | `REFUSED_STREAM` | Retry eligibility per classifier |
| Peer resets A after side effect | `CANCEL` | Does not auto-retry dangerous POST |
| Server GOAWAY last=3 | Client has 1,3,5 | 5 eligible for protocol retry; 1/3 evaluated carefully |
| Initial GOAWAY MAX then final 3 | Two notices | No reopening on parent, last ID decreases |
| Clean server drain | Active streams present | Waits for END_STREAM before TCP close |
| Parent TCP RST | Many pending streams | Fails all, never assumes unprocessed |
| Response finished before GOAWAY | Stream A already terminal | Do not retry A |
| GOAWAY with no debug data | Data length 0 | Never accesses released ByteBuf |
| GOAWAY with large debug data | Peer sends many bytes | Bounded logging, no OOM |
| TLS ALPN h2 | Valid certificate | Correct HTTP/2 pipeline |
| TLS/ALPN failure | h2 not selected | Never sends HTTP/2 GOAWAY onto HTTP/1.1 |
| Child DATA retained | Cancel/parent close | Released exactly once |
| Client opening stream as GOAWAY arrives | Race | Leaks neither child nor open future |
| Max concurrent streams | Small SETTINGS | Bounded queue/rejection |
| Flow-control stall | Insufficient WINDOW_UPDATE | No unbounded outbound queue |
| Server restart | GOAWAY then reconnect | Fresh stream IDs and HPACK state |
| Per-stream timeout | A times out, B still runs | Parent not closed because of A |
| Shutdown deadline | Stream never finishes | Parent closes after bounded drain |
| Connection HPACK error | Connection error | GOAWAY/close and fail all |

### Never Treat EmbeddedChannel as a Full Protocol Test

An `EmbeddedChannel(new ClientReplyHandler(...))` tests only per-stream logic. To verify GOAWAY vs RST_STREAM **accurately on the wire**, run against a real HTTP/2 codec/peer or a fixture controlling binary frames and TCP fragmentation. Test TLS handshake/ALPN, socket close, load balancers, reconnects, and business retry execution under disconnects.

## 35. When to Retry, When to Stop?

A solid retry policy answers each question accurately:

1. Has the request already completed or been canceled?
2. Is this a stream reset or a connection GOAWAY/close?
3. What is the error code, and does it carry an unprocessed contract (`REFUSED_STREAM`)?
4. If GOAWAY, is the request's stream ID **greater than last-stream-id**?
5. On the old connection, how far was the request sent/accepted?
6. Does the caller still want to wait? How much deadline remains?
7. Is the request body replayable (streaming sources often are not)?
8. Is the HTTP method/business operation idempotent?
9. Is there a durable tenant-scoped idempotency key if required?
10. Do retry attempts and connection capacity remain?
11. Is backoff/jitter needed before opening more connections?
12. Should security/protocol errors fail fast instead of retrying?

### Concrete Scenarios

**Case A:** GET `/profile` on stream 5; GOAWAY last=3. The GET was unprocessed by the GOAWAY sender, so it can move to another parent if unfinished and within deadline.

**Case B:** POST `/orders` on stream 3; GOAWAY last=3, incomplete response. Uncertain whether server committed; do not retry non-idempotent operation without a deduplication key/contract.

**Case C:** POST `/orders` stream 7; server returns `REFUSED_STREAM` prior to processing. Protocol allows retry, though replayable request body, deadline, and quotas are still needed.

**Case D:** Client sends `RST_STREAM(CANCEL)` because the user navigated away. Server may already have run processing; caller canceled, so do not auto-retry.

**Case E:** Parent receives TCP RST while stream 1 awaits response, with no GOAWAY. Insufficient proof the request did not run; an idempotent GET can undergo bounded retries, whereas side-effecting operations require dedicated policies.

## 36. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Closing parent when one child stream errors | All sibling requests fail | Reset/close only the child |
| Treating END_STREAM as RST_STREAM | Turns normal completion into failure | Distinguish normal vs abrupt |
| Treating GOAWAY as immediate close | Kills draining streams | Stop new streams, continue valid processing |
| Opening streams on parent after GOAWAY | Protocol error / new requests fail | Mark DRAINING and switch parent |
| Interpreting last-stream-id as successful request count | Broken retries | "Processed or possibly processed" |
| Setting non-zero stream ID in GOAWAY frame header | Wrong frame scope | GOAWAY frame header ID is always 0 |
| Treating GOAWAY NO_ERROR as business success | False success | Await HTTP response/END_STREAM |
| Treating RST_STREAM CANCEL as unprocessed | Side effects execute twice | Never auto-retry non-idempotent by default |
| Sending REFUSED_STREAM after committing | Peer retries and duplicates side effects | Send only if guaranteed unprocessed |
| Retrying every POST after TCP reset | Duplicate transactions | Idempotency key/transactions |
| Using stream ID across reconnects as global key | Confuses exchanges | Key by connection/request generation |
| Increasing GOAWAY last ID on follow-up frames | Breaks retry guarantee | Last ID may only stay same or decrease |
| Manually setting outbound GOAWAY lastStreamId with dummy field | Wrong Netty API | `setExtraStreamIds` + codec |
| Closing child before writing RST_STREAM arbitrarily | Reset write fails | Write/close via one unified abort path |
| Sending multiple resets from timeout and exception | Races/double cleanup | Exactly-once guard |
| Writing DATA after reset | Protocol error | Mark terminal, stop producer |
| Not canceling per-stream timers | Memory leaks/post-close retries | Cancel timers on all terminal paths |
| Retaining ByteBuf past SimpleChannelInboundHandler | Use-after-release | Copy or retain/release |
| Releasing GOAWAY frame then reading debug data | Illegal ref count | Copy primitives/bytes before release |
| Forgetting to release inbound GOAWAY in terminal consumer | ByteBuf leak | `ReferenceCountUtil.release` |
| Using GOAWAY to roll back business work | Wrong contract | Business cancellation/idempotency |
| Calling `closeFuture.sync()` inside EventLoop | Deadlocks or stalls many streams | Listeners, asynchronous shutdown |
| Unbounded grace period | Hanging shutdown | Bounded drain deadline |
| Bounding capacity by max parent sockets only | One parent holds unlimited pending work | Stream/byte/queue quotas |
| Treating write future success as server commit | False delivery assumption | HTTP response/business ACK |
| Testing only one stream | Misses sibling interference | Multi-stream integration tests |
| Treating EmbeddedChannel child test as wire test | Misses codec/ALPN issues | Test real HTTP/2 parent |
| Retrying protocol errors infinitely | Retry storm | Fail fast, investigate config |
| Unbounded logging of GOAWAY debugData | Log injection/memory pressure | Bounded sanitized logging |

## 37. Practice Exercises

### Exercise A — Identify Error Scopes

Draw a parent TCP connection with streams 1, 3, 5. Apply `RST_STREAM(CANCEL)` on stream 3, `GOAWAY` on parent, and TCP RST on parent. For each event, list which streams can still complete and which futures must fail.

### Exercise B — Decode RST_STREAM Bytes

Given frame:

```text
00 00 04 03 00 00 00 00 05 00 00 00 07
```

Identify type, length, flags, stream ID, and error code. Explain why `REFUSED_STREAM` differs from `CANCEL` for retries.

### Exercise C — Decode GOAWAY Bytes

Given frame:

```text
00 00 08 07 00 00 00 00 00 00 00 00 03 00 00 00 00
```

Identify header stream ID, payload last-stream-id, and `NO_ERROR`; state how client streams 1, 3, 5 must be handled differently.

### Exercise D — Retry and Idempotency

Client sends `POST /orders` on stream 3, GOAWAY last=3. Write policies with and without an idempotency key. When the server sends `REFUSED_STREAM` per protocol, explain why retry handling differs.

### Exercise E — Preserving Sibling Streams

Using a real Netty parent/child setup, open 3 streams. Reset stream 3; verify streams 1 and 5 still receive responses. Check parent `channelInactive` to confirm TCP did not close.

### Exercise F — Two-Phase Draining

Server sends initial GOAWAY with max last ID, then 100 ms later sends final GOAWAY with actual last ID. Client stops new opens right after the initial frame; verify last ID never increases and requests beyond last move to a new connection.

### Exercise G — Dead Parent Socket

Open 100 response-streaming streams and abruptly close the parent TCP connection. Verify exactly 100 terminal outcomes/futures, with zero leftover timeout tasks, worker references, or retained DATA after shutdown.

### Exercise H — GoAwayRetryPolicy

Add metrics and a retry budget to `H2RetryDecision`: max attempts=3, overall deadline, backoff+jitter. If the caller cancels after attempt 1, do not retry even if the decision permits it.

### Exercise I — GOAWAY Debug Data

Receive a GOAWAY carrying 1 MiB of debugData. Design a 256-byte log cap, sanitization, prompt ByteBuf release, and memory protection if many peers send it concurrently.

### Exercise J — TLS ALPN

Run an HTTPS HTTP/2 server and an HTTP/1.1-only client. Verify ALPN mismatch is handled at TLS/protocol negotiation rather than trying to emit RST_STREAM/GOAWAY onto an HTTP/1.1 connection.

### Exercise K — Kubernetes/Service Deployment Shutdown

Design the sequence readiness off → GOAWAY → drain → TCP close → EventLoopGroup shutdown. Size the grace period against p99 request latency, request deadlines, and platform termination deadlines.

### Self-Assessment Questions

1. In what scope do RST_STREAM and GOAWAY differ?
2. Does END_STREAM end both directions of a stream?
3. When a client sends RST_STREAM, is the server guaranteed not to have processed the request?
4. What is the wire frame length/payload size of RST_STREAM?
5. Can RST_STREAM use stream ID 0?
6. What guarantee does REFUSED_STREAM give that CANCEL does not?
7. What must the GOAWAY frame header stream ID equal?
8. Which mandatory fields does a GOAWAY payload contain?
9. Does last-stream-id mean "definitely processed" or "processed or possibly processed"?
10. Upon receiving GOAWAY last=3, can stream 5 retry?
11. Upon receiving GOAWAY last=3, is retrying POST on stream 3 guaranteed safe?
12. If a connection dies without GOAWAY, do we know a request went unprocessed?
13. Why might GOAWAY be sent more than once?
14. Is last-stream-id allowed to increase across successive GOAWAYs?
15. What is the purpose of an initial GOAWAY with last=`2^31-1`?
16. Why should the parent not close immediately when GOAWAY NO_ERROR arrives?
17. Does Netty child `ctx.close()` close the TCP parent?
18. Does an active child guarantee HEADERS were sent onto the wire?
19. In Netty, how is outbound GOAWAY last-stream-id configured?
20. Does `Http2GoAwayFrame` require releasing debug data?
21. Why does parent close affect multiple pending streams?
22. Why does a stream ID not replace an idempotency key?
23. When a request has a non-replayable streaming body, what must retries consider?
24. Does `writeAndFlush` success prove the server committed?
25. Which state/timers need cleanup after reset/close?
26. Why does event-loop confinement help avoid double completion?
27. What does an EmbeddedChannel child test prove, and what does it fail to prove?
28. Why should shutdown not call `sync()` on the EventLoop?
29. Do pending flow-control queues need cleanup on GOAWAY?
30. Which metrics help distinguish overload GOAWAY from network closes?

## 38. Key Takeaways

**RST_STREAM terminates one stream, GOAWAY signals stopping a connection, and TCP/TLS close affects every stream on the parent.** Never mix these three scopes. END_STREAM is the **normal per-direction** completion mechanism, not a reset error.

**GOAWAY last-stream-id marks "processed or possibly processed":** requests with stream IDs above that mark may retry under HTTP/2 guarantees; IDs at or below may already have caused side effects. `REFUSED_STREAM` applies only when the peer guarantees non-processing and permits replay, whereas `CANCEL`/disconnects give no such guarantee. Never auto-retry non-idempotent requests; rely on idempotency keys and retry budgets.

In Netty 4.1, use `DefaultHttp2ResetFrame` on **child Http2StreamChannels**, `DefaultHttp2GoAwayFrame` on the **parent Channel** with `setExtraStreamIds` for graceful shutdown, and let the codec manage outbound `last-stream-id`. While the parent drains, stop new streams, let valid streams finish within deadlines, fail pending streams on transport close, cancel timers, and release retained ByteBufs. Test both the stream-level state machine with `EmbeddedChannel` and multiplexing/wire/TLS via HTTP/2 integration tests.

## 39. References

- RFC 9113 — HTTP/2 `5.4 Error Handling`, `6.4 RST_STREAM`, `6.8 GOAWAY`, `8.7 Request Reliability`: https://www.rfc-editor.org/rfc/rfc9113.html
- Netty 4.1 `Http2MultiplexHandler`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html
- Netty 4.1 `Http2FrameCodec`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodec.html
- Netty 4.1 `Http2GoAwayFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2GoAwayFrame.html
- Netty 4.1 `DefaultHttp2GoAwayFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http2/DefaultHttp2GoAwayFrame.html
- Netty 4.1 `Http2ResetFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2ResetFrame.html
- Netty 4.1 `DefaultHttp2ResetFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http2/DefaultHttp2ResetFrame.html
- Netty 4.1 `Http2StreamChannelBootstrap`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamChannelBootstrap.html
- Netty 4.1 `Http2ConnectionHandler`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2ConnectionHandler.html

Code snippets use the Netty **4.1.x** API family and are presented for learning protocol/lifecycle mechanics. For production deployments, verify against your running Netty version, integrate retries/idempotency/timeouts/stream quotas, test GOAWAY on real parents, and do not substitute teaching examples for dedicated QA, security review, or deployment testing.
