# Close Frames and Protocol-Compliant Closing

## 1. Context and Goals

In a WebSocket connection, **closing the connection according to protocol** is not simply calling `Channel.close()` to tear down TCP. Both endpoints need to exchange a **Close control frame** to announce intent to terminate, record a reason code, and release resources in a controlled way. In Netty, this process ties into `Channel`, `ChannelPipeline`, `WebSocketServerProtocolHandler`, `CloseWebSocketFrame`, and asynchronous `ChannelFuture`s.

This lesson belongs to the **WebSocket** group of the `RUNTIME_NETWORK_ENGINE_NETTY` module: building asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, TCP/UDP transports, managing `ByteBuf` and reference counting, backpressure, TLS, testing with `EmbeddedChannel`, and avoiding blocking the event loop.

After this lesson, learners will be able to:

- Explain the structure of a Close frame and the meaning of close code/reason.
- Distinguish the **WebSocket closing handshake** from closing the TCP connection.
- Properly handle three scenarios: peer closes first, application closes first, and simultaneous close.
- Use Netty's automatic handling properly or manually process Close frames when custom requirements dictate.
- Verify timeouts, abnormal errors, reference counting, and frame ordering.

## 2. What Is a Close Frame?

RFC 6455 defines three main control frames: `Close` (opcode `0x8`), `Ping` (`0x9`), and `Pong` (`0xA`). A Close frame is a signal **at the WebSocket layer** to initiate or acknowledge closure. It differs from:

- **HTTP opening handshake:** the HTTP request/response used to upgrade the connection to WebSocket before exchanging frames.
- **TCP FIN/RST:** transport-layer closure. TCP can be disconnected without the application ever receiving a Close frame.
- **Business "logout" notification:** a Text/Binary message may request logging out, but by itself does not replace a Close frame.

### 2.1. Encoding Rules

| Property | Rule |
|---|---|
| Opcode | `0x8` |
| FIN | Must be `1`; control frames must not be fragmented |
| RSV | Must be `0` unless a negotiated extension permits otherwise |
| Payload | Maximum **125 bytes** |
| Payload content | Empty, or 2-byte status code + optional UTF-8 reason string |
| Status byte order | Network byte order (big-endian) |
| Reason | Maximum **123 UTF-8 bytes** if a status code is present |
| Client → server | Frame must be **masked** |
| Server → client | Frame **must not** be masked |

A payload of exactly **1 byte is invalid**, because a status code requires 2 full bytes. An empty payload is valid and means no status code is sent; a 2-byte-only Close frame is also valid, with an empty reason.

For example, payload `03 E8 42 79 65` consists of code `0x03E8 = 1000` and UTF-8 text `"Bye"`. The 123-byte limit applies to the **encoded byte count**, not the character count; accented Vietnamese letters often occupy more than one byte.

~~~text
Opcode Close = 0x8; FIN=1; RSV=000
Payload with code:    [2-byte status, big-endian] [UTF-8 reason 0..123 bytes]
Payload without code: [empty]
Invalid:              [exactly 1 byte], or [status + invalid UTF-8 reason]
~~~

Clients must mask frames sent to the server, while servers do not mask frames sent to the client. The WebSocket decoder is responsible for checking mask/FIN/opcode/payload before the business handler runs; do not manually assemble raw frame bytes to avoid violating the RFC.

Because Close is a control frame, it may appear interleaved between fragments of a data message. However, once an endpoint has **sent Close**, it must not emit any further **data frames**. Close must never be treated as the final fragment of a Text/Binary message.

## 3. Protocol-Compliant Closing Sequence

### 3.1. Client Initiates Close

`WebSocket A` is the client, `WebSocket B` is the server.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Server B
    A->>B: Close(1000, "Done")
    Note over A: Stop sending data frames
    B-->>A: Close(1000)
    Note over B: Both sent and received Close
    B-xA: Close TCP after flushing Close
    Note over A: TCP closed, release resources
```

Sequence:

1. The client sends a valid Close frame and transitions to **CLOSING**.
2. The server receives Close; if it has not yet sent Close, the server **replies with a Close frame**. Usually the server echoes the status code sent by the client, though the protocol does not require copying the reason.
3. After having both sent **and** received Close, either side may close TCP; the server typically initiates closing the transport.
4. Once the TCP connection actually closes, the state transitions to **CLOSED**, and the application handles `channelInactive()`, cancels subscriptions, frees buffers, and updates session state.

**There is no separate ACK frame type:** the Close frame sent in reply is itself the acknowledgment in the closing handshake.

### 3.2. Server Initiates Close

The server may need to close due to maintenance, session expiration, or access policy:

1. The server stops queuing new application work and sends `Close(1001, "...")` (if the service is going away) or an appropriate code.
2. The server **does not close TCP immediately when `writeAndFlush()` returns**, but waits for the reply Close.
3. Upon receiving the client's Close, the server closes TCP; if the client stays silent past a permitted timeout, the server proactively closes to prevent leaking the `Channel`.

Remember: `writeAndFlush()` only starts an asynchronous operation. A `ChannelFuture` completing successfully shows that the write/flush succeeded on Netty's side—**it does not prove the peer received or replied to Close**.

### 3.3. Both Sides Send Close Simultaneously

Both endpoints may decide to close and send Close before receiving the frame from the other side. Upon receiving the peer's Close, **do not send a second Close** since both already have an outbound Close in flight. Each side waits for its outbound frame to complete, then closes TCP.

Consequence: each endpoint may observe a different close code, because the "received close code" is the code inside the **first Close frame from the other side**, not necessarily the code it sent itself.

### 3.4. States to Manage

```mermaid
stateDiagram-v2
    [*] --> OPEN: Opening handshake succeeded
    OPEN --> CLOSING: Close sent or received
    CLOSING --> CLOSED: Close exchanged and TCP closed
    OPEN --> CLOSED: TCP/TLS lost, connection error
    CLOSING --> CLOSED: Timeout or transport error
```

At the implementation level, track `closeSent`, `closeReceived`, and `Channel` state separately. `CLOSING` does not mean `Channel.isActive() == false`: TCP may still be active while the application **must not send new data frames**.

## 4. Close Codes: Choosing Codes and Explaining Reasons

| Code | Meaning | Example usage |
|---|---|---|
| `1000` | Normal Closure | User leaves a chat room normally |
| `1001` | Going Away | Server shutting down for deploy, client leaving page |
| `1002` | Protocol Error | Peer sent a frame violating WebSocket rules |
| `1003` | Unsupported Data | Endpoint does not support the received data type |
| `1007` | Invalid Frame Payload Data | Text payload contains malformed UTF-8 |
| `1008` | Policy Violation | Policy violation; details may be withheld |
| `1009` | Message Too Big | Message exceeds processing limit |
| `1010` | Mandatory Extension | **Client** expected an extension the server did not negotiate |
| `1011` | Internal Error | Server encountered an unexpected error preventing fulfillment |
| `1012` | Service Restart | Server or service is restarting (IANA registered extension code). |
| `1013` | Try Again Later | Temporarily overloaded or unavailable (IANA code). |
| `1014` | Bad Gateway | Gateway/proxy encountered an upstream response error (IANA code). |

**Codes that must never be placed into a Close frame on the wire:**

- `1005`: sentinel value indicating **no close code was present in the received frame**.
- `1006`: sentinel value indicating **abnormal closure without receiving a Close frame**.
- `1015`: sentinel value indicating **TLS handshake failure**; never send as a WebSocket close code.
- `1004`: reserved code; do not select as an application code.

Codes `3000–3999` are for libraries/frameworks via registration; `4000–4999` are for application-defined conventions and must stay consistent between client and server. Never use `1006` to "announce network loss": this code is purely an **endpoint observation**.

With **browser JavaScript**, `WebSocket.close(code, reason)` normally accepts only `1000` or custom codes in `3000–4999` chosen by the application, even though `CloseEvent.code` can display other standard codes such as `1001` or `1006`. Do not infer that the browser API allows **sending** every code it can **observe**.

The reason is a short explanatory string to aid diagnostics, not a channel for stack traces, tokens, sensitive details, or long payloads. If no description is needed, send only the close code.

### Reason Must Be Valid UTF-8 and Measured in Bytes

A Close control frame is at most 125 bytes; with a 2-byte status code, the reason is at most **123 UTF-8 bytes**. Never slice in the middle of a multi-byte character. Client-sent reasons are untrusted input: bound them, sanitize before logging, and never put them directly into UI or unbounded-cardinality metric labels.

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static int checkedReasonBytes(String reason) throws CharacterCodingException {
    if (reason == null) {
        return 0;
    }
    // REPORT prevents silently replacing invalid UTF-16 surrogates.
    ByteBuffer bytes = StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .encode(CharBuffer.wrap(reason));
    if (bytes.remaining() > 123) {
        throw new IllegalArgumentException("Close reason exceeds 123 UTF-8 bytes");
    }
    return bytes.remaining();
}
~~~

For application-specific cases: `1000` (normal closure), `1001` (server going away), `1008` (policy), `1009` (too large), and `1011` (server error) suffice for most situations. Never pass `1006` or `1015` to outbound constructors: they are **observed** codes and do not exist on the wire.

## 5. Netty: Letting the Framework Handle Close Automatically

On a Netty 4.2 server, `WebSocketServerProtocolHandler` handles the opening handshake and control frames. By default `handleCloseFrames = true`: the handler consumes inbound Close frames and replies/closes the connection per Netty policy. Business handlers **downstream** of it in the pipeline normally do not receive Close frames.

The Java code below configures a server handling only Text frames and letting the client enter `QUIT` so the server initiates closing:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketCloseStatus;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolConfig;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

final class WsInitializer extends ChannelInitializer<SocketChannel> {
    @Override
    protected void initChannel(SocketChannel ch) {
        WebSocketServerProtocolConfig config =
            WebSocketServerProtocolConfig.newBuilder()
                .websocketPath("/ws")
                .handleCloseFrames(true)
                .sendCloseFrame(WebSocketCloseStatus.NORMAL_CLOSURE)
                .forceCloseTimeoutMillis(5_000)
                .build();

        ch.pipeline().addLast(new HttpServerCodec());
        ch.pipeline().addLast(new HttpObjectAggregator(65_536));
        ch.pipeline().addLast(new WebSocketServerProtocolHandler(config));
        ch.pipeline().addLast(new TextHandler());
    }
}

final class TextHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {
    // One handler per Channel, accessed on the same EventLoop.
    private boolean closeInitiated;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                TextWebSocketFrame frame) {
        if (closeInitiated) {
            return; // Do not process new data after initiating close.
        }

        String text = frame.text();
        if ("QUIT".equals(text)) {
            closeInitiated = true;
            // Outbound close goes through WebSocketServerProtocolHandler upstream:
            // the protocol handler builds/schedules Close per sendCloseFrame.
            // Do not manually write another CloseWebSocketFrame in this branch.
            ctx.close();
            return;
        }

        ctx.writeAndFlush(new TextWebSocketFrame("echo: " + text));
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        // Cancel timers, subscriptions, and session state here.
        super.channelInactive(ctx);
    }
}
```

Key points explained:

- When the client sends Close first, `WebSocketServerProtocolHandler` handles the reply under `handleCloseFrames(true)`; `TextHandler` does not need to write Close manually.
- Upon receiving `QUIT`, the handler **does not manually write a Close frame** and also call `close()`: it calls `ctx.close()`, letting the outbound close pass through `WebSocketServerProtocolHandler` so Netty uses the configured `sendCloseFrame` code. Avoid two components both emitting Close.
- `forceCloseTimeoutMillis(5_000)` bounds the protocol handler's force-close mechanism; exact wait duration and close order depend on the API/version and close branch. This is not an application-level ACK. If you need to explicitly wait for and record the **inbound** Close before closing, use a manual state machine with a timer as in Section 6.
- `CloseWebSocketFrame` extends `ByteBufHolder` and is reference-counted. When the application creates the frame and calls `writeAndFlush()` in the manual model, ownership moves to the outbound pipeline: do not `release()` after handoff.
- `SimpleChannelInboundHandler` auto-releases the inbound `TextWebSocketFrame` after `channelRead0`. Do not retain `frame` or `frame.content()` for async processing without `retain()` or copying the needed data.
- `channelInactive()` is the final cleanup point; this event **does not by itself prove** the closing handshake completed normally.

On the client, `WebSocketClientProtocolHandler` also has a `handleCloseFrames` option, defaulting to `true`. If the application handler needs to read the close code/reason, deliberately choose a separate frame-handling strategy.

> **Note on `close()`:** `ctx.close()` from a handler **downstream** of the protocol handler propagates backward through it and can be converted by Netty into a Close control frame; `ChannelHandlerContext.close()` from **upstream** of the protocol handler or calls bypassing the handler can close the transport directly. Do not equate every `close()` call with performing a complete WebSocket closing handshake. If writing Close manually and needing to wait for the peer's reply, choose a clear manual strategy with a timeout.

## 6. When Manual Close Frame Handling Is Needed

Some systems need to record the exact Close code from the peer, drain messages before closing, or terminate the transport **only after** receiving the reply Close. In that case, configure `handleCloseFrames(false)` so inbound Close frames are forwarded to the application handler. This is an **alternative strategy**—do not combine a business handler sending Close manually with a protocol handler that also replies automatically.

### State and Deadlines Must Belong to One Channel

Minimum per-connection state: `closeSent`, `closeReceived`, `closeWrite`, and `forceCloseTask`. All fields are mutated only on the EventLoop. When the client closes first, reply with **exactly one** Close and close the transport after the write Future; when the server closes first, send Close and wait for the client's Close or a 5-second deadline. If both sides close simultaneously, do not send a second Close.

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

final class ManualCloseHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {
    // Fresh handler per Channel; state accessed from the EventLoop.
    private boolean closeSent;
    private boolean closeReceived;
    private ChannelFuture closeWrite;
    private ScheduledFuture<?> forceCloseTask;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, WebSocketFrame frame) {
        if (frame instanceof CloseWebSocketFrame) {
            CloseWebSocketFrame incoming = (CloseWebSocketFrame) frame;
            closeReceived = true;

            int peerCode = incoming.statusCode();
            String peerReason = incoming.reasonText();
            // Can record metric for code + bounded/sanitized reason.
            // Do not trust peer-supplied content.

            if (!closeSent) {
                closeSent = true;
                armTimeout(ctx);
                // Inbound will be auto-released by SimpleChannelInboundHandler
                // after callback: retain an extra reference for outbound.
                closeWrite = ctx.writeAndFlush(incoming.retain());
                closeWrite.addListener(done -> closeTransport(ctx));
            } else {
                // Already sent Close earlier: do not reply Close a second time.
                // If the first Close write is still pending, wait for its Future first.
                if (closeWrite != null && !closeWrite.isDone()) {
                    closeWrite.addListener(done -> closeTransport(ctx));
                } else {
                    closeTransport(ctx);
                }
            }
            return;
        }

        // After sending or receiving Close, do not process new application data.
        if (closeSent || closeReceived) {
            return;
        }
        if (frame instanceof TextWebSocketFrame) {
            String text = ((TextWebSocketFrame) frame).text();
            ctx.writeAndFlush(new TextWebSocketFrame("echo: " + text));
        }
    }

    // Call only from EventLoop, after stopping application producers.
    void initiateClose(ChannelHandlerContext ctx) {
        if (closeSent || !ctx.channel().isActive()) {
            return;
        }
        closeSent = true;
        armTimeout(ctx);
        closeWrite = ctx.writeAndFlush(
            new CloseWebSocketFrame(1001, "Server going away"));
        closeWrite.addListener(done -> {
            if (!done.isSuccess() || closeReceived) {
                closeTransport(ctx);
            }
            // If write succeeded and no inbound Close yet:
            // wait for peer or forceCloseTask, NEVER block the EventLoop.
        });
    }

    private void armTimeout(ChannelHandlerContext ctx) {
        if (forceCloseTask == null) {
            forceCloseTask = ctx.executor().schedule(
                () -> closeTransport(ctx), 5, TimeUnit.SECONDS);
        }
    }

    private void cancelTimeout() {
        ScheduledFuture<?> task = forceCloseTask;
        forceCloseTask = null;
        if (task != null) {
            task.cancel(false);
        }
    }

    private void closeTransport(ChannelHandlerContext ctx) {
        cancelTimeout();
        // Since the app already emitted Close, bypass the outbound close hook
        // of WebSocketServerProtocolHandler to avoid emitting a duplicate Close.
        ChannelHandlerContext protocol =
            ctx.pipeline().context(WebSocketServerProtocolHandler.class);
        if (protocol != null) {
            protocol.close(); // Starts from the handler BEFORE protocol.
        } else {
            ctx.close();
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelTimeout();
        // Stop producers, cancel tasks, release un-handed-off app queues.
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cancelTimeout();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        closeTransport(ctx);
    }
}
~~~

### Corresponding Pipeline Configuration

~~~java
WebSocketServerProtocolConfig config =
    WebSocketServerProtocolConfig.newBuilder()
        .websocketPath("/ws")
        .handleCloseFrames(false)
        .build();

// Placed after HTTP codec and aggregator:
pipeline.addLast("ws-protocol",
    new WebSocketServerProtocolHandler(config));
pipeline.addLast("manual-close", new ManualCloseHandler());
~~~

This is an abbreviated snippet inside an existing initializer/server, requiring imports for `WebSocketServerProtocolConfig` and `WebSocketServerProtocolHandler`. `ManualCloseHandler` holds state for **one** connection only; do not annotate it `@Sharable`. If the application needs to call `initiateClose` from a worker thread or shutdown hook, dispatch the request onto `ctx.executor().execute(...)` rather than mutating fields across threads.

**Why close using the protocol handler's context?** When calling `ChannelHandlerContext.close()`, the outbound event starts from the position **ahead of** that context. In this manual branch, the Close frame was already emitted by the application, so `protocol.close()` intentionally bypasses `WebSocketServerProtocolHandler`'s outbound close hook to prevent emitting a second frame. This technique depends on pipeline order: if you remove or reorder the protocol handler, re-verify behavior via integration tests.

### Notes on Simultaneous Close

When the server has sent Close while `closeWrite` is still pending, an inbound Close can arrive early. The handler waits for the write Future to finish before closing the transport; the timer is not cancelled until actually closing, avoiding an infinite hang if the write never finishes. Conversely, if the peer sends Close first, the handler retains the inbound frame when echoing it back because the callback will auto-release the received reference.

The demo handler manages only outbound data it creates itself. In production, **all per-Channel producers** (subscriptions, broadcasts, workers, timers) must honor a shared closing state: stop enqueuing Text/Binary/Continuation once Close sending starts, release un-handed-off app queues, and handle failed write Futures. A frame already handed off to the outbound pipeline must not be released again in a listener.

## 7. Failure Scenarios and Diagnostics

| Symptom | Likely cause | Resolution |
|---|---|---|
| Client sees `1006` even though server meant to close `1000` | TCP/TLS dropped before receiving Close, network loss, or timeout | Check outbound Close ordering, flush, timeouts, and socket errors |
| Server receives Close but business handler never sees it | `handleCloseFrames = true`, so Netty consumed the control frame | Explicitly set `false` if you need to inspect and manage it manually |
| Two consecutive outbound Close frames appear | Two places closing at once or reply branch didn't check `closeSent` | Consolidate close logic into one per-Channel state machine |
| Application still sends Text after `writeAndFlush(Close)` | Business flow not blocked upon entering `CLOSING` | Set closing flag before sending Close; reject new data |
| Channel never closes | Peer unresponsive or write stalled | Configure force-close timeout and monitor `ChannelFuture` |
| `IllegalReferenceCountException` when echoing Close | Inbound frame auto-released in `SimpleChannelInboundHandler` | `retain()` when transferring ownership or allocate a new outbound frame |
| Abnormally long reason or invalid UTF-8 payload | Violates 125-byte limit / UTF-8 requirement | Bound in bytes and let decoder/validator reject invalid frames |
| Cannot distinguish normal close from network failure | Relying solely on `channelInactive()` | Record Close sent/received states and transport errors separately |

For `wss://`, TLS sits beneath WebSocket. A TLS handshake failure occurring **before** WebSocket upgrade has no WebSocket Close frame; that is why `1015` is a reserved observed code, never transmitted over the wire.

## 8. Testing Closing Behavior

Use `EmbeddedChannel` for handler and frame logic, then add real client/server integration tests to verify flushing and TCP/TLS shutdown. A minimum test suite:

1. **Peer closes first:** inject `Close(1000)` manually into the pipeline; verify **exactly one** outbound Close with the same or agreed code, followed by Channel closure.
2. **Server closes first:** call `initiateClose`, verify one outbound Close and no further data; inject a reply Close and verify the Channel closes.
3. **Simultaneous close:** server sends `1001` then receives `1000`; verify no second outbound Close is generated.
4. **No response:** send Close from server and inject no client Close; verify the timeout mechanism in timed tests or integration tests.
5. **Close without status:** an empty payload is accepted; do not synthesize a fake `1000`.
6. **Malformed Close:** test 1-byte payload, control opcode with `FIN=0`, forbidden wire codes, invalid UTF-8 reason, and bad masking; the frame decoder must handle per protocol without passing corrupt data to business logic.
7. **Abnormal termination:** drop TCP before the closing handshake; the application records abnormal closure rather than claiming a two-way Close completed.
8. **Reference counting:** after receiving/writing Close, ensure no `ByteBuf`s remain needlessly retained and no released frames are accessed.

When testing with `EmbeddedChannel`, manually reclaim outbound objects returned by `readOutbound()` via `ReferenceCountUtil.release(...)` after inspecting them. For asynchronous handlers, trigger scheduled tasks (`runPendingTasks()`, `runScheduledPendingTasks()`) as appropriate; never assume a single `writeInbound()` models all network delays.

Useful production metrics include: `close_initiator` (client/server), `close_code_sent`, `close_code_received`, duration from outbound Close to inbound Close, force-close timeout counts, final-frame write errors, connections dropped without Close exchange, and uncollected `Channel` counts.

### Testing with EmbeddedChannel

With `handleCloseFrames(false)` mode, you can test the `ManualCloseHandler` **state machine in isolation** without a TCP socket. The `EmbeddedChannel` test below does not test wire-level masking or HTTP Upgrade; those belong in integration tests.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.util.ReferenceCountUtil;

public final class ManualCloseHandlerTest {
    static void check(boolean ok, String description) {
        if (!ok) throw new AssertionError(description);
    }

    static CloseWebSocketFrame outboundClose(EmbeddedChannel ch) {
        Object message = ch.readOutbound();
        if (!(message instanceof CloseWebSocketFrame)) {
            ReferenceCountUtil.release(message);
            throw new AssertionError("Expected outbound Close frame");
        }
        return (CloseWebSocketFrame) message;
    }

    static void peerClosesFirst() {
        EmbeddedChannel ch = new EmbeddedChannel(new ManualCloseHandler());
        try {
            ch.writeInbound(new CloseWebSocketFrame(1000, "done"));
            ch.runPendingTasks();
            CloseWebSocketFrame response = outboundClose(ch);
            try {
                check(response.statusCode() == 1000,
                      "Must reply with valid Close exactly once");
            } finally {
                ReferenceCountUtil.release(response);
            }
            check(ch.readOutbound() == null, "Must not send a second Close");
            check(!ch.isOpen(), "Transport must close after Close write");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void serverClosesFirst() {
        ManualCloseHandler handler = new ManualCloseHandler();
        EmbeddedChannel ch = new EmbeddedChannel(handler);
        try {
            handler.initiateClose(ch.pipeline().context(handler));
            ch.runPendingTasks();
            CloseWebSocketFrame first = outboundClose(ch);
            try {
                check(first.statusCode() == 1001,
                      "Server must send Going Away");
            } finally {
                ReferenceCountUtil.release(first);
            }
            check(ch.isOpen(), "Wait for reply Close or timeout");

            ch.writeInbound(new CloseWebSocketFrame(1000, "ok"));
            ch.runPendingTasks();
            check(ch.readOutbound() == null,
                  "When peer replies Close, must not send a second time");
            check(!ch.isOpen(), "Must close transport after receiving Close");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void closeWithoutStatus() {
        EmbeddedChannel ch = new EmbeddedChannel(new ManualCloseHandler());
        try {
            ch.writeInbound(new CloseWebSocketFrame());
            ch.runPendingTasks();
            CloseWebSocketFrame response = outboundClose(ch);
            try {
                check(response.content().readableBytes() == 0,
                      "Empty Close must not automatically add status 1000");
            } finally {
                ReferenceCountUtil.release(response);
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        peerClosesFirst();
        serverClosesFirst();
        closeWithoutStatus();
        System.out.println("Manual Close handler: PASS");
    }
}
~~~

The test uses `EmbeddedChannel` to drive callbacks sequentially, reads outbound frames, and calls `ReferenceCountUtil.release(...)` after taking ownership from the queue. When testing timers, use the virtual/scheduled-time API supported by your `EmbeddedChannel` version or an integration test with deadlines; never call `Thread.sleep()` on the EventLoop. In integration tests, send Close frames through a real WebSocket client to verify the encoder/masking, TLS `wss://`, and transport shutdown.

## 9. Practical Exercise

**Scenario:** a Netty chat server needs to roll out a new version. The server has 30 seconds to broadcast a system notice, stop accepting new messages, finish previously accepted tasks, and then close WebSockets with code `1001`. Some clients reply with Close immediately, some lose connectivity, and some send Close `1000` right as the server initiates closing.

Design:

1. The state machine `OPEN → DRAINING → CLOSING → CLOSED` per Channel.
2. Where `CloseWebSocketFrame(1001, "...")` is sent and the condition to stop sending Text/Binary.
3. How to wait for the client's Close within a 5-second bound and close TCP at the right time.
4. How to guarantee only one Close is sent when both server and client request closure simultaneously.
5. Metrics distinguishing **normal closure**, **timeout**, and **transport loss**.

**Pass criteria:** no data frames emitted after outbound Close; no duplicate Close sent; `1006` never placed in an outbound frame; EventLoop never blocked waiting for a client; no `ByteBuf` leaks; and connections released when peers go silent.

## 10. Takeaways

- A `Close frame` is a WebSocket-layer signal; `TCP close` is a transport-layer event.
- Each side sends **at most one Close frame** during a closing handshake.
- When receiving Close without having sent one, reply with Close; when already sent, **do not send a duplicate**.
- After **sending Close**, stop emitting new data frames.
- Close TCP after exchanging Close frames, or upon timeout/transport error when the handshake cannot complete.
- In Netty, decide explicitly whether `WebSocketServerProtocolHandler` handles Close automatically or the application receives and manages the frame; always respect the `ByteBuf` lifecycle.

### References

- [RFC 6455 — WebSocket Protocol, Sections 5.5.1, 7.1, and 7.4](https://www.rfc-editor.org/rfc/rfc6455.html): Close payload, handshake, and status codes.
- [Netty 4.2 — WebSocketServerProtocolHandler](https://netty.io/4.2/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolHandler.html): server opening/control frame handling.
- [Netty 4.2 — WebSocketServerProtocolConfig.Builder](https://netty.io/4.2/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolConfig.Builder.html): `handleCloseFrames`, `sendCloseFrame`, `forceCloseTimeoutMillis`.
- [Netty 4.2 — WebSocketServerProtocolConfig](https://netty.io/4.2/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolConfig.html): close/handshake configuration.
- [Netty 4.2 — CloseWebSocketFrame](https://netty.io/4.2/api/io/netty/handler/codec/http/websocketx/CloseWebSocketFrame.html): constructors, status code, reason, and ownership.
- [Netty 4.2 — WebSocketClientProtocolHandler](https://netty.io/4.2/api/io/netty/handler/codec/http/websocketx/WebSocketClientProtocolHandler.html): client-side Close handling strategy.
- [Netty 4.2 — EmbeddedChannel](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): in-memory handler testing.
- [Netty 4.2 — ReferenceCounted](https://netty.io/4.2/api/io/netty/util/ReferenceCounted.html): retain and release.
