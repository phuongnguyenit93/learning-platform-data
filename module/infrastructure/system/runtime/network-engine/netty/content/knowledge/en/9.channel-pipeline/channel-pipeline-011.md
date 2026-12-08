# Designing Error-Handling Branches and Error-Handler Ordering

In Netty, where you place an `exceptionCaught()` method in `ChannelPipeline` determines **which errors are observed, which are forwarded, and which are terminated locally**. A misplaced error handler can miss errors from downstream handlers; a handler that swallows errors can leave broken connections open; and catching `Exception` while ignoring `ChannelFuture` can miss asynchronous write failures.

This lesson belongs to the **Pipeline** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. The goal is to design **intentional error paths** for asynchronous clients/servers: distinguishing decoder errors, protocol errors, business errors, transport/TLS errors, and write errors; ordering handlers according to event propagation direction; managing `ByteBuf`, avoiding blocking `EventLoop`, and testing error branches with `EmbeddedChannel`.

## 1. The Pipeline's Two Event Flows and the Error Branch

`ChannelPipeline` consists of multiple ordered `ChannelHandler`s. For normal inbound callbacks like `channelRead()`, events flow **from head to tail**. Conversely, an outbound operation initiated with `ctx.writeAndFlush(...)` travels from the calling context **backward toward head** through matching outbound handlers.

The `exceptionCaught(ctx, cause)` error event propagates **toward handlers placed after the point where the error occurred**, i.e., toward **tail** if handlers call `ctx.fireExceptionCaught(cause)`. Therefore, do not picture it as a `try/catch` block wrapping everything declared after it.

~~~text
                      ChannelPipeline (addLast order)
HEAD
  |
  v
[FrameDecoder] --> [StringDecoder] --> [StringEncoder] --> [CommandHandler]
                                                              |
                                                error raised by handler
                                                              v
                                                       [ErrorAudit]
                                                              |
                                                   fireExceptionCaught
                                                              v
                                                     [ErrorResponder]
                                                              |
                                                 handle or close Channel
                                                              |
                                                             TAIL

Inbound data:           HEAD ----------------------------------------> TAIL
Exception event:        point of origin -----------------------------> TAIL
Outbound from responder:                   <---------------------- HEAD
~~~

Read the diagram by three principles:

1. **Error origin matters.** If `FrameDecoder` throws an error, the error event originates at the decoder position and can pass through subsequent handlers. If `CommandHandler` throws an error, an error handler placed **before** `CommandHandler` will normally **not** see that error automatically.
2. **Handlers can stop the error chain.** When `exceptionCaught(...)` handles an error and **does not call `ctx.fireExceptionCaught(cause)`**, downstream handlers will not receive that same error event.
3. **Outbound is a separate flow.** `writeAndFlush()` returns a `ChannelFuture`; write-completion failures are not always turned into `exceptionCaught()` calls. The application must inspect futures or promises.

Some errors are caught at the current handler and trigger that handler's `exceptionCaught` before possibly being forwarded. Avoid assuming “every error surely starts at the head of the pipeline”; design around **actual error origins and forwarding paths**.

### `ctx.fireExceptionCaught` vs. `pipeline.fireExceptionCaught`

- `ctx.fireExceptionCaught(cause)`: forwards the error event to the **next matching handler after the current context**. Use inside handlers when delegating handling to a downstream error layer.
- `ctx.pipeline().fireExceptionCaught(cause)`: initiates propagation from the **head of the pipeline**. Do not casually substitute it for `ctx.fireExceptionCaught` because upstream handlers may receive duplicate events or break handling policies.
- **Do not forward** after intentionally completing handling—for example, after writing a protocol error code to the client. Both replying and forwarding risks a terminal handler replying a second time or closing the channel prematurely.

**Practical rule:** every error-catching handler must have a clear contract: *observe and forward*, *translate into a reply and terminate*, or *close the channel and terminate*. Do not treat `exceptionCaught` as a casual logging dump without deciding who owns the error next.

## 2. Ordering Handlers So Errors Reach the Right Place

An illustrative line-based TCP pipeline:

~~~text
HEAD
  |
  +-- [LineBasedFrameDecoder]  # Oversized frame error
  |
  +-- [StringDecoder]          # Converts ByteBuf to String
  |
  +-- [StringEncoder]          # Encodes outbound String
  |
  +-- [CommandHandler]         # May throw protocol errors
  |
  +-- [ErrorAuditHandler]      # Counts/tags errors, always forwards
  |
  +-- [ErrorReplyHandler]      # Classifies; replies error or closes
  |
TAIL
~~~

**Why are `ErrorAuditHandler` and `ErrorReplyHandler` placed after `CommandHandler`?** Errors raised by decoders or business handlers propagate toward tail via default or explicit forwarding in `exceptionCaught`. Placing an audit handler before the command handler will **not** make it a `try/catch` wrapper around the command handler.

**Why is `StringEncoder` placed before `ErrorReplyHandler`?** When the error responder calls `ctx.writeAndFlush("ERR:...\n")`, the outbound event travels backward from the responder's context and meets `StringEncoder` before reaching transport. If the encoder sits **after** the responder, calls via `ctx` skip the encoder and cause message-type errors when writing to the socket.

**Why doesn't the error responder need to be the first handler?** It needs to receive errors forwarded from error-producing stages. A “pipeline-end” error handler usually serves as a safety net (fallback), while specific errors can be handled directly at the protocol layer when richer context is available.

### When Should You Have Multiple Error Handlers?

There is no fixed number of error handlers. Separate by **responsibility**:

| Position / handler type | Recommended responsibility | Forward? |
| --- | --- | --- |
| Decoder or byte-receiving handler | Emit framing/codec errors; clean up buffers per contract | Usually let error propagate if not handled locally |
| Auth/validation handler | Detect auth/validation errors and optionally return specialized errors | Do not forward if handled; otherwise forward |
| Business handler | Throw explicitly typed business errors; avoid masking programming bugs | Can let Netty propagate to error chain |
| Error audit/metrics | Count, roughly classify, attach safe context | **Yes**, call `ctx.fireExceptionCaught` |
| Error responder/fallback | Map error to protocol response/close | **No**, once deciding to terminate |
| Default Tail | Observe unhandled errors | Should not be relied upon as production policy |

A handler placed after the decoder yet **before** the business handler can catch decoder errors, but will miss errors raised in the business handler. To measure all errors under one consistent policy, place audit and responder **after all error-producing stages**, or carefully structure intentional multi-tier auditing without double counting.

## 3. Classifying Errors Before Deciding Action

Not every error warrants the same response or closing the connection.

| Error category | Common source | Typically appropriate action |
| --- | --- | --- |
| Oversized frame | `TooLongFrameException` from frame decoder | Record metric, send short error code if still writable, then close to limit abuse |
| Malformed frame | `DecoderException` / `CorruptedFrameException` | Reject, close if parser cannot recover frame boundaries |
| Unsupported command | Explicitly typed application exception | Reply `ERR:UNKNOWN_COMMAND`, may keep connection if state remains valid |
| Unauthenticated / unauthorized | Auth/authorization handler | Map to protocol error without leaking security details; close per policy |
| Recoverable business error | Validation, quota, conflict | Return defined application error code; track violation counts |
| Programming bug or internal dependency failure | `NullPointerException`, DB/logic failure | Controlled logging, avoid exposing stack traces; usually close or enter safe state |
| TCP I/O error | `IOException`, connection lost, RST | Clean up and observe; do not expect replies to still send |
| Outbound write error | Failed `ChannelFuture` | Listener inspects cause, cleans up/closes or retries per design |
| TLS handshake failure | `SslHandler`, handshake future, TLS event | Close connection, observe safely; usually send no plaintext response |
| Idle timeout | `IdleStateEvent` or other timeout handler | Decide heartbeat/close; idle event is **not** an exception by default |

**Separate two questions:** *Is the error recoverable on the same connection?* and *Should we reply or simply close?* Protocol errors that desynchronize framing usually require closing. An unsupported command inside a valid frame can return an error and keep reading further commands. These policies are defined by the application; Netty does not understand wire protocols automatically.

Never send raw `cause.getMessage()`, class names, stack traces, file paths, tokens, or SQL errors to clients. Public errors need controlled codes; detailed diagnostics belong strictly in access-controlled logs/metrics.

## 4. Netty Server Example: Observe Error → Reply → Close When Needed

The Netty 4.x example below uses a simple TCP protocol: one UTF-8 command per line terminated by `\n`, bounded line length, replying `PONG\n` for `PING`. Any other command raises business exception `UnsupportedCommandException` so the error branch replies `ERR:UNKNOWN_COMMAND\n` **without closing** the connection. An oversized frame raises `TooLongFrameException`, and the server replies `ERR:FRAME_TOO_LONG\n` and **closes**.

### 4.1. Pipeline Configuration and Error Policy

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.LongAdder;

public final class ErrorFlowServer {
    private static final int MAX_LINE_BYTES = 128;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        LongAdder errorsObserved = new LongAdder();

        try {
            Channel listening = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            installPipeline(
                                    ch.pipeline(), errorsObserved, MAX_LINE_BYTES);
                        }
                    })
                    .bind("127.0.0.1", 9000)
                    .sync() // Wait only on main thread.
                    .channel();

            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // package-private so EmbeddedChannel tests can configure the same pipeline.
    static void installPipeline(ChannelPipeline pipeline,
            LongAdder errorsObserved, int maxLineBytes) {

        pipeline.addLast("framing",
                new LineBasedFrameDecoder(
                        maxLineBytes, true, true)); // strip delimiter, fail fast
        pipeline.addLast("textDecoder",
                new StringDecoder(StandardCharsets.UTF_8));
        pipeline.addLast("textEncoder",
                new StringEncoder(StandardCharsets.UTF_8));

        pipeline.addLast("command", new CommandHandler());
        pipeline.addLast("auditError",
                new ErrorAuditHandler(errorsObserved));
        pipeline.addLast("replyError", new ErrorReplyHandler());
    }

    static final class UnsupportedCommandException
            extends RuntimeException {
        UnsupportedCommandException() {
            super("unsupported command");
        }
    }

    static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String command) {
            if (!"PING".equals(command)) {
                // Protocol error, though the frame was complete and safely read.
                throw new UnsupportedCommandException();
            }

            // Write future success is not a peer business ACK.
            ctx.writeAndFlush("PONG\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }
    }

    static final class ErrorAuditHandler
            extends ChannelInboundHandlerAdapter {
        private final LongAdder errorCounter;

        ErrorAuditHandler(LongAdder errorCounter) {
            this.errorCounter = errorCounter;
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Do not log raw input/secrets directly on EventLoop.
            errorCounter.increment();

            // Observe only; leave reply decision to downstream handler.
            ctx.fireExceptionCaught(cause);
        }
    }

    static final class ErrorReplyHandler
            extends ChannelInboundHandlerAdapter {

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {

            if (cause instanceof UnsupportedCommandException) {
                ctx.writeAndFlush("ERR:UNKNOWN_COMMAND\n")
                        .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                return; // Handled; do not forward again.
            }

            if (causedBy(cause, TooLongFrameException.class)) {
                // Frame exceeded limit: stop trusting input stream.
                ctx.writeAndFlush("ERR:FRAME_TOO_LONG\n")
                        .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            // I/O errors, unrecognized errors, or bugs without a public
            // response contract: close without leaking cause onto the wire.
            ctx.close();
        }

        static boolean causedBy(Throwable error,
                Class<? extends Throwable> expectedType) {
            Throwable current = error;
            for (int i = 0; current != null && i < 16; i++) {
                if (expectedType.isInstance(current)) {
                    return true;
                }
                current = current.getCause();
            }
            return false;
        }
    }
}
~~~

**Design decisions in the example:**

- `LineBasedFrameDecoder` splits messages on `\n` and caps length. `failFast=true` raises an error as soon as an oversized frame is seen; the client may still have leftover bytes of the bad frame in flight, so the demo policy closes after a short reply.
- `StringDecoder` turns complete `ByteBuf`s into `String`s. The sample focuses on length and command syntax; `StringDecoder` does not automatically guarantee rejection of all invalid UTF-8 byte sequences (Java decoders may emit replacement characters). Protocols requiring strict UTF-8 validation must add explicit decoding checks.
- `CommandHandler` is the business handler; on invalid commands it **throws a dedicated exception type**. It knows nothing about transport error logging and never returns raw internal messages.
- `ErrorAuditHandler` counts errors and **forwards** downstream. `LongAdder` safely aggregates counts across multiple worker `EventLoop`s without coarse locking around increments.
- `ErrorReplyHandler` applies a **single policy** for forwarded errors. It terminates the error branch after replying or closing, avoiding double error responses.
- `StringEncoder` sits ahead of both `CommandHandler` and `ErrorReplyHandler`, so both success and error replies are encoded properly when calling `ctx.writeAndFlush(String)`.
- All writes are asynchronous. `CLOSE_ON_FAILURE` or `CLOSE` listeners handle completion/close without calling `sync()` inside the `EventLoop`.

Because this example focuses on error paths, it omits authentication, TLS, in-flight request limits, or request-ID-correlated replies. Production services must add them as required by protocol and threat model.

### 4.2. Flow of Three Requests

| Client sends | Origin | Processing branch | Outcome |
| --- | --- | --- | --- |
| `PING\n` | `CommandHandler` succeeds | `writeAndFlush("PONG\n")` | `PONG\n`; connection stays open |
| `NOPE\n` | `CommandHandler` throws `UnsupportedCommandException` | Audit counts → responder writes error | `ERR:UNKNOWN_COMMAND\n`; connection can continue |
| Line exceeding decoder limit | `LineBasedFrameDecoder` emits error | Error traverses handlers to audit/responder | `ERR:FRAME_TOO_LONG\n` then closes |

Note the table describes **pipeline logic**. Real network conditions can cause writes to fail even after the server constructs a response. If the `ChannelFuture` fails or closes, never assume the client received the payload.

## 5. Testing Error Paths with EmbeddedChannel

`EmbeddedChannel` verifies handler order and write outputs without opening sockets or relying on real `Selector` scheduling. Install the exact server pipeline and feed fragmented data to ensure the decoder still frames properly.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.LongAdder;

import static org.junit.jupiter.api.Assertions.*;

class ErrorFlowServerTest {

    @Test
    void validAndInvalidCommandsFollowProperOutboundPath() {
        LongAdder observedErrors = new LongAdder();
        EmbeddedChannel channel = new EmbeddedChannel();
        ErrorFlowServer.installPipeline(
                channel.pipeline(), observedErrors, 128);

        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                    "PI", StandardCharsets.UTF_8));
            assertNull(channel.readOutbound()); // No delimiter yet.

            channel.writeInbound(Unpooled.copiedBuffer(
                    "NG\nBAD\n", StandardCharsets.UTF_8));

            assertEquals("PONG\n", takeString(channel));
            assertEquals("ERR:UNKNOWN_COMMAND\n", takeString(channel));
            assertNull(channel.readOutbound());
            assertEquals(1L, observedErrors.sum());
            assertTrue(channel.isOpen()); // Command error is recoverable.
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void oversizedFrameIsRecordedAndClosed() {
        LongAdder observedErrors = new LongAdder();
        EmbeddedChannel channel = new EmbeddedChannel();
        ErrorFlowServer.installPipeline(
                channel.pipeline(), observedErrors, 8);

        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                    "123456789\n", StandardCharsets.UTF_8));
            channel.runPendingTasks();

            assertEquals("ERR:FRAME_TOO_LONG\n", takeString(channel));
            assertTrue(observedErrors.sum() >= 1L);
            assertFalse(channel.isOpen());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    private static String takeString(EmbeddedChannel channel) {
        ByteBuf out = channel.readOutbound();
        assertNotNull(out);
        try {
            return out.toString(StandardCharsets.UTF_8);
        } finally {
            out.release(); // readOutbound transfers ownership to the test.
        }
    }
}
~~~

The tests confirm a fragmented decoder **does not** emit business events until `\n` arrives; the business handler replies properly; intentional exceptions travel through audit to responder; and oversized frames trigger the close branch. They also enforce clear `ByteBuf` ownership: every outbound `ByteBuf` read via `readOutbound()` is released right after assertion.

**Limitations:** `EmbeddedChannel` does not verify real TCP, bind/connect, TLS handshakes, or OS timeouts. Add integration tests for unexpected peer closes, read/write failures, TLS errors, and concurrent clients. Also test cases where an error handler **does not forward** to verify downstream handlers do not receive the same error, plus cases where encoders/transport fail promises.

## 6. Exception Propagation Does Not Replace Checking Async Write Errors

A common mistake is overriding `exceptionCaught` and assuming every I/O problem arrives there. In Netty, `writeAndFlush(...)` returns a `ChannelFuture` to observe write completion **success or failure**; do not assume every future failure automatically generates an inbound `exceptionCaught`.

Example listener needed for critical messages:

~~~java
ctx.writeAndFlush(response).addListener(future -> {
    if (!future.isSuccess()) {
        // Record metrics/logs asynchronously; do not log secrets.
        recordSendError(ctx.channel(), future.cause());
        ctx.close();
    }
});
~~~

`response` is a message encoded appropriately for the pipeline; `recordSendError` is an application-implemented observer. `ChannelFuture` listeners normally run on Netty's dispatch context, so **never** perform blocking or heavy CPU work inside a listener. To hand the event to an error responder, you may explicitly call `ctx.fireExceptionCaught(future.cause())`, carefully avoiding duplicate handling or retrying a failed write in a loop.

When an outbound handler needs to report failure on `write`, it can fail the `ChannelPromise`; callers must still observe `ChannelFuture`. Never “swallow” a `write` call and forget to complete/fail the promise, leaving callers hanging forever.

**Another bug:** sending an error response and calling `ctx.close()` immediately before the flush completes. For errors where a response is allowed, use `ctx.writeAndFlush(message).addListener(ChannelFutureListener.CLOSE)` to close the connection **after** the write finishes within Netty's scope. Future success still does not guarantee the peer processed the response; application-level ACKs are needed if confirmation is required.

### Partial Failures and Retries

Suppose an application broadcasts an event across multiple connections via `ChannelGroup`. `ChannelGroupFuture` can report partial success; it aggregates many write outcomes rather than firing one `exceptionCaught`. Applications must inspect per-recipient results, define retry/idempotency policies, and avoid assuming “delivered” from the broadcast call alone.

For request-response protocols, write errors can occur **after** business logic already executed. Retrying without request IDs or idempotency keys can duplicate side effects; pipeline error code alone cannot solve that.

## 7. TLS, Idle, and Events That Should Not Pretend to Be Exceptions

Not every abnormal Channel lifecycle condition goes through `exceptionCaught`. Netty also provides `userEventTriggered`, `channelInactive`, and dedicated futures.

| Signal | Where usually emitted | How to react |
| --- | --- | --- |
| `SslHandshakeCompletionEvent` | `SslHandler`, via `userEventTriggered` | Check success/failure; permit business only after required verification |
| `SslHandler.handshakeFuture()` | Async TLS handshake outcome | Attach listener; handle failure/cancel/timeout per policy |
| `IdleStateEvent` | `IdleStateHandler` | Send heartbeat, record metric, or close per protocol; not an error by itself |
| `channelInactive()` | Transport/Channel went inactive | Clean up session state and pending tasks; clean closes arrive here too |
| `ChannelInputShutdownEvent` | Half-closure when transport supports and enables it | Peer closed send side; output side may still reply |
| `exceptionCaught()` | Handler/codec/transport exception event | Map error by cause and connection safety |

Example catching TLS handshake failure as a **user event**:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

final class TlsHandshakeObserver extends ChannelInboundHandlerAdapter {
    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event) throws Exception {

        if (event instanceof SslHandshakeCompletionEvent handshake) {
            if (!handshake.isSuccess()) {
                // Do not send plaintext error before TLS is established.
                ctx.close();
                return;
            }
            // TLS is ready; application auth remains a separate step.
        }

        ctx.fireUserEventTriggered(event);
    }
}
~~~

With TLS, the inbound pipeline is normally **`SslHandler` → frame decoder → codec → auth → business → error responder**. TLS handshake can fail before the decoder ever runs; applications must handle handshake futures/events and ensure closing/cleanup is idempotent rather than waiting for a command handler to receive a request.

`IdleStateHandler` emits `IdleStateEvent` when the configured idle time elapses; handlers must decide whether to ping or close. `channelInactive()` fires even on normal peer closes, so do not treat every disconnect as an `Exception`.

## 8. Avoid Losing ByteBuf Ownership on Error Branches

Decoder and handler errors can occur **after a buffer has been partially read**. Besides closing connections promptly, avoid memory leaks and double-releases:

- `SimpleChannelInboundHandler<ByteBuf>` auto-releases inbound `ByteBuf`s after `channelRead0()` by default, even when the callback throws. If passing the buffer to an async task, `retain()` or copy before the callback exits.
- A `ChannelInboundHandlerAdapter` that receives and **consumes** a `ByteBuf` (not calling `ctx.fireChannelRead(msg)`) is responsible for calling `release` when finished, even if parsing fails.
- If a handler forwards `ctx.fireChannelRead(msg)`, ownership moves downstream; do not simultaneously release the same message.
- Once `ctx.writeAndFlush(ByteBuf)` takes ownership, do not call `release()` on the sent buffer; use a future listener to handle completion failures.
- `ByteToMessageDecoder` and Netty codecs manage internal buffers per their contracts. Never try to release buffers owned or already freed by decoders.

Example safely consuming a `ByteBuf` when operations may throw:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

final class ConsumeHeaderHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object message) {
        try {
            ByteBuf bytes = (ByteBuf) message;
            if (!bytes.isReadable()) {
                throw new IllegalArgumentException("missing message type");
            }
            int kind = bytes.getUnsignedByte(bytes.readerIndex());
            if (kind != 1) {
                throw new IllegalArgumentException("unknown message type");
            }
            // Example: check header only and consume message.
        } finally {
            ReferenceCountUtil.release(message);
        }
    }
}
~~~

If `ConsumeHeaderHandler` throws and does not catch it locally, Netty propagates an exception event through the pipeline. Because `finally` already released the input buffer, the error responder **must not** retain or read the expired message. If payload info is needed for logs/metrics, extract **safe metadata** before releasing rather than attaching raw buffers to long-lived exceptions.

## 9. Error Policies Under Load: Backpressure, Quotas, and Anti-Abuse

A good error branch must not become a new bottleneck:

1. **Cap error responses:** a client sending thousands of invalid commands can force the server to generate thousands of outbound replies. Enforce quotas/rate limits and disconnect when thresholds are breached.
2. **Watch `Channel.isWritable()`:** for slow-reading peers, writing continuous error replies swells pending outbound. `WriteBufferWaterMark` only signals; the application must decide to drop/reject/close.
3. **Do not log every error verbosely on the EventLoop:** synchronous console, disk, or remote logging blocks worker threads and slows other Channels.
4. **Never wait synchronously:** avoid `Future.sync()`, `await()`, blocking JDBC, or `Thread.sleep()` in `exceptionCaught`, write listeners, and other handlers.
5. **Separate recoverable errors from protocol-desynchronizing errors:** when a decoder loses sync, closing the connection is safer than guessing the next frame.
6. **Keep metric cardinality bounded:** never use raw payloads or arbitrary user IDs as metric labels to avoid series explosion.
7. **Report status accurately:** TCP/write future success does not prove the client saw an error response; avoid logging “error delivered” when it was merely queued.

Example replying once with an error and closing:

~~~java
// Send a bounded error message and terminate.
ctx.writeAndFlush("ERR:BAD_FRAME\n")
        .addListener(ChannelFutureListener.CLOSE);
~~~

Use this pattern when `StringEncoder` sits ahead of `ctx` and the connection is still safe enough to write. When the transport is broken or TLS failed, writing a response is usually meaningless; close directly and clean up resources.

## 10. Handler Ordering Anti-Patterns and Fixes

| Anti-pattern | Why it is wrong | Fix |
| --- | --- | --- |
| Placing `ErrorHandler` before `CommandHandler` expecting to catch command errors | Exceptions do not flow backward to handlers before the origin | Place fallback after business or forward errors intentionally |
| Error handler calls `ctx.fireExceptionCaught` and also replies | Easily causes two handlers to reply or close the connection | Audit only forwards; final responder decides |
| Catch-all handler swallows exceptions without cleanup | Broken connection stays alive, leaking data/sessions | Define close/cleanup/reply and explicit error ownership |
| Responder sends raw `cause.toString()` to client | Exposes class names, paths, internal data, or secrets | Return only controlled public error codes |
| Placing `StringEncoder` after error responder | `ctx.writeAndFlush(String)` may skip encoder on outbound | Place encoder before outbound call sites |
| Catching `TooLongFrameException` and continuing unboundedly | Peer can keep pushing bad data and holding resources | Enforce frame limits, reject, and close per policy |
| Relying solely on `exceptionCaught` for `writeAndFlush` errors | Write failures arrive on `ChannelFuture`, not always as exception events | Check success/failure in listeners |
| Sending response then calling `ctx.close()` immediately | Can cut off the write path before flush completes | Use `ChannelFutureListener.CLOSE` |
| Manually releasing buffers owned by decoders/Netty | Double-release or use-after-release | Clarify ownership at every pipeline stage |
| Running blocking logs/DB in error handlers | Blocks EventLoop, slowing many connections | Non-blocking observation, bounded offload |

## 11. Design Checklist and Applied Scenario

Suppose a Netty server accepts length-prefixed binary messages and must verify permissions before executing commands. Design the order:

~~~text
TCP socket
  → SslHandler (if TLS)
  → LengthFieldBasedFrameDecoder (frame limit)
  → MessageDecoder (schema/version check)
  → Authentication/Authorization
  → BusinessHandler
  → ErrorMetricsHandler (forward)
  → ProtocolErrorResponder (handle + close/recover)
~~~

Outbound from `ProtocolErrorResponder` must pass through the appropriate **encoders and `SslHandler`**; when calling `ctx.writeAndFlush(response)`, those outbound handlers must sit **before the responder context**. If an authentication step handles errors locally without forwarding, the final audit will miss those events: record metrics where handled or adopt a unified forwarding convention without generating duplicate replies.

Before taking a pipeline to production, check:

- Identify **error origins** and which handler receives the event first.
- Give each error handler a clear **handle or forward** rule; never handle the same error twice.
- Decoder errors have **size limits**, safe error messages, and sensible close rules.
- Outbound responses pass through **encoders/TLS** in exact order.
- Critical `writeAndFlush` calls attach listeners or failure-tracking mechanisms.
- `channelInactive`, idle, TLS events, and half-close signals are handled per lifecycle.
- No EventLoop blocking inside error callbacks, listeners, or logging steps.
- `ByteBuf`s are properly released/retained on parser errors, forwards, resends, and async offloading.
- `EmbeddedChannel` tests cover fragmented frames, oversized frames, error commands, write failures, and timely closes.
- Separate integration tests cover real TCP, TLS, peer disconnects, backpressure, and shutdown.

### Self-Check Questions

1. **If `ErrorAuditHandler` sits before `BusinessHandler`, will it automatically catch every exception from business?** No. Exception events normally propagate toward tail from their origin; place audit after business or forward errors under an explicit contract.
2. **Why is `ctx.fireExceptionCaught(cause)` important for metrics-only handlers?** So downstream error-policy handlers still get the chance to receive and handle the error.
3. **Why shouldn't you always reply with an error and keep the connection open after `TooLongFrameException`?** The frame could be an attack or the parser may need to discard partial bad data; closing per policy avoids trusting corrupted stream state.
4. **Does `ChannelFuture.isSuccess()` confirm the peer executed the command?** No. It reports Netty I/O completion; a business response/ACK is needed to confirm execution.
5. **Is a TLS handshake failure always a command exception?** No. There are handshake futures and `SslHandshakeCompletionEvent`; usually close without sending plaintext errors.
6. **Why should `StringEncoder` stand ahead of `ErrorReplyHandler`?** Because outbound fired from the responder's `ctx` travels backward toward head and must hit the encoder to convert strings to bytes.
7. **When `SimpleChannelInboundHandler<ByteBuf>` throws an exception, must the error responder release the inbound buffer?** No. The receiving handler has an auto-release contract; releasing again can trigger reference-count errors.
8. **Which handler should close the connection after sending a final error frame?** The handler owning error policy can attach `ChannelFutureListener.CLOSE` to the write future instead of closing immediately.

**Key takeaway:** `exceptionCaught` is **a directed event stream**, not a `catch` block wrapping every handler. Proper error-branch design requires **correct handler ordering, clear forward/handle rules, error classification by protocol and lifecycle, write future monitoring, ByteBuf ownership control, and non-blocking close/recovery actions on the EventLoop**.
