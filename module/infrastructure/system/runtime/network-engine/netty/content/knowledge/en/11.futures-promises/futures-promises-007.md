# Propagating Promises Through Outbound Handlers

> **Chapter:** Futures and Promises  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients and servers with Netty; understanding EventLoop, Channel, ChannelPipeline, handlers, codecs, and TCP/UDP transports; practicing ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoiding blocking the EventLoop.

When a Netty application calls `ctx.writeAndFlush(response)`, the write operation does not necessarily finish while the method is executing. The message may still pass through multiple outbound handlers: encoding objects into bytes, prepending frame length, observing metrics, processing TLS, queuing into the outbound buffer, and finally being written to the socket by the transport. The caller needs an object to know **whether the write operation succeeded or failed**. In Netty, that object is usually a `ChannelFuture`; in APIs passing the completion handle directly to handlers, it is a `ChannelPromise`.

In `ChannelOutboundHandler.write(ctx, msg, promise)`, `promise` is **not a secondary parameter to ignore**. It carries the completion state of the logical write operation across the handler chain. If a handler only observes or transforms a single message and forwards it, the core rule is to **forward the same promise**. If a handler intentionally rejects the message, it must clearly report failure and clean up message ownership. If one write is split into multiple child writes, aggregate their outcomes instead of reusing one promise arbitrarily.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `ChannelFuture` (observing outcomes) and `ChannelPromise` (able to complete outcomes) in Netty 4.x.
2. Explain the relationship between `write`, `flush`, `writeAndFlush`, and when a promise completes.
3. Implement `ChannelOutboundHandlerAdapter.write(ctx, msg, promise)` forwarding the **exact same `msg` and `promise`** when merely observing operations.
4. Know when to call `tryFailure(...)`/`setFailure(...)` and `ReferenceCountUtil.release(msg)` if a handler consumes or rejects a message.
5. Avoid calling `setSuccess` yourself after forwarding a write, and avoid creating an independent promise per outbound layer.
6. Know how to aggregate multiple child writes into an overall outcome, understanding the difference between `ChannelPromise` and `PromiseCombiner`.
7. Use asynchronous listeners to handle success/failure, avoiding `sync()`, `await()`, or `get()` on the EventLoop.
8. Practice building a TCP server with an outbound observer preserving promises, and test success, failure, and write-before-flush with `EmbeddedChannel`.
9. Recognize the limits of write success: it is not a TCP ACK, not proof the peer read/decoded, and not proof business logic processed it.
10. Combine promises with ByteBuf ownership, timeouts, backpressure, TLS, and Channel lifecycle.

## 2. Why Does Outbound Need a Promise?

Suppose a server handles `PING` and replies `PONG`. Calling:

```java
ChannelFuture future = ctx.writeAndFlush("PONG\n");
```

is not a synchronous send API that "waits until the client finishes reading before returning." It **initiates the outbound operation** and returns a status-tracking object. Depending on the EventLoop, encoders, queues, and transport, the write may succeed immediately, succeed later, or fail.

```mermaid
flowchart LR
    B["Business handler<br/>ctx.writeAndFlush"] --> E["StringEncoder"]
    E --> O["Outbound metrics handler"]
    O --> T["Channel transport"]
    T --> K["Kernel send buffer"]
    B -. "ChannelFuture/Promise tracks write" .-> T
```

Without a future/promise, the caller has no way to know how to react when:

- The Channel is already closed;
- The transport encounters an I/O error;
- An outbound handler rejects the message;
- An encoder cannot convert the message to wire format;
- A timeout or error condition prevents the write from completing.

Even when a callback fires, the application must still distinguish **write completed in Netty** from **client read or processed the response**.

## 3. Future and Promise Differ in Authority to Affect the Outcome

### 3.1. `ChannelFuture`: The Observer

`ChannelFuture` describes the outcome of an asynchronous operation tied to a `Channel`. Typical users can:

- Attach a `ChannelFutureListener` via `addListener(...)`.
- Use `isDone()` to check if the operation reached a terminal state.
- Use `isSuccess()` to check whether it succeeded.
- Use `cause()` to obtain the failure reason if any.
- Check `isCancelled()` when cancellation applies.
- On an **appropriate thread, not an EventLoop callback**, use `sync()`/`await()` if genuinely intending to block—for instance `bootstrap.bind(port).sync()` in `main`.

A Future grants no API for an observer to arbitrarily call `setSuccess` and "force" a write to succeed.

### 3.2. `ChannelPromise`: The Completing Side

`ChannelPromise` is a `ChannelFuture` with the added capabilities of `Promise<Void>`, allowing the party **responsible for executing the operation** to report the result:

- `setSuccess()` / `trySuccess()`;
- `setFailure(Throwable)` / `tryFailure(Throwable)`;
- operations related to cancellation and completion-state control.

In the pipeline, the transport or the handler **actually consuming/completing the write** completes the promise. Intermediate handlers that only forward **must not complete it themselves**.

```text
Business code: creates / observes completion
       │
       ▼
ChannelPromise p  ────────────────────────────────────────────┐
       │                                                     │
       ▼                                                     │
Outbound handler A ── write(msg, p) ───────────────────────────┤
       ▼                                                     │
Outbound handler B ── write(msg', p) ──────────────────────────┤
       ▼                                                     │
Transport: succeeds or fails ───────► p.success / p.failure ─┘
       │
       ▼
Caller's listener observes outcome
```

**One promise represents one logical write operation**, not one promise per handler. Do not allocate an extra promise merely because the message passes through another handler.

### 3.3. Comparison Table

| Feature | `ChannelFuture` | `ChannelPromise` |
| --- | --- | --- |
| Purpose | Observe operation state | Observe **and** allow the operation owner to complete |
| `isSuccess()`, `cause()`, `addListener()` | Yes | Yes |
| `setSuccess()`, `tryFailure(...)` | Not exposed on observation API | Yes |
| Where is it commonly seen? | Return value of `writeAndFlush`, `connect`, `bind`, `close` | Parameter of `write(ctx,msg,promise)`, `ctx.newPromise()` |
| Who should complete it? | Observers do not complete it | Transport / handler truly responsible for the operation |
| Outcome data type | I/O operation status, not response body | I/O operation status, not business DTO |

`ChannelPromise` is not a container holding the client's response. For request/response flows, design response messages or ACKs in the **application protocol** if you need to know the peer processed it.

## 4. Outbound Traversal Path: Why Does a Promise Pass Through Multiple Handlers?

In a `ChannelPipeline`, inbound normally flows **HEAD → TAIL**, whereas outbound flows **in reverse, toward HEAD**. Consider this setup order:

```java
pipeline.addLast("wireAudit", new OutboundPromiseObserver());
pipeline.addLast("stringEncoder",
    new StringEncoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new PingHandler());
```

When `PingHandler` calls:

```java
ChannelPromise promise = ctx.newPromise();
ctx.writeAndFlush("PONG\n", promise);
```

The outbound path is:

```mermaid
sequenceDiagram
    participant B as PingHandler
    participant E as StringEncoder
    participant O as OutboundPromiseObserver
    participant T as Channel transport

    B->>E: write(String PONG, promise P)
    E->>O: write(ByteBuf UTF-8, promise P)
    O->>T: write(ByteBuf UTF-8, promise P)
    B->>T: flush through outbound pipeline
    T-->>O: promise P completes
    O-->>B: P's listener is triggered
```

The diagram illustrates **the same promise identity P along one logical write path**. In real implementations, an encoder may create a new message while base layers manage propagation/promises; do not assume callbacks execute in strict wall-clock ordering across every transport and already-completed state.

Keep in mind:

- `ctx.write(msg,promise)` starts outbound **before the current context**.
- `ctx.channel().write(msg,promise)` starts from **TAIL**.
- `ctx.writeAndFlush(msg,promise)` writes and triggers flush.
- `ChannelOutboundHandler.write(...)` receives the promise accompanying a write operation.
- `ChannelOutboundHandler.flush(...)` is a separate callback; if an observer overrides `flush`, it must call `ctx.flush()` to pass flush along.
- A `ChannelInboundHandler` does not necessarily receive outbound callbacks; proper handler ordering matters.

**Typical mistake:** Placing `StringEncoder` *after* `PingHandler` and calling `ctx.writeAndFlush(String)` from PingHandler. Outbound starts from PingHandler's context and travels backward, bypassing the encoder.

## 5. Passing Promises Properly in `write(...)`

This is the most important pattern of this lesson:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

public final class TransparentOutboundHandler
        extends ChannelOutboundHandlerAdapter {

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg,
                      ChannelPromise promise) {
        // May inspect metadata; do not consume msg.
        ctx.write(msg, promise); // Preserve both msg AND the same promise.
    }
}
```

`ctx.write(msg, promise)` forwards the write to the **next suitable outbound handler** toward HEAD. When the transport completes, this **same promise** holds the success/failure status for the caller to observe.

### Rules for an Observing-Only Handler

1. **Do not swallow messages.** Unless applying a rejection policy, always forward the write.
2. **Do not replace the promise.** Forward the same `promise`, unless intentionally conducting a new composite operation with clear aggregation rules.
3. **Do not call `setSuccess()` yourself.** The handler does not know whether the transport succeeded in writing.
4. **Do not release a forwarded message.** Ownership transferred to the next handler; releasing again risks double-release or use-after-release.
5. **Do not unconditionally flush inside `write`.** An enqueued write may be intentionally batched by the application with subsequent writes.
6. **Do not block the EventLoop.** Metrics recording or logging must be lightweight; listeners must not wait on networks or databases.
7. **Do not swallow exceptions or automatically close the Channel if acting solely as an observer.** You may attach a listener to record errors and let the error handler/system policy decide next steps.

### Common Mistakes

```java
// WRONG 1: swallows the write, leaving the promise unfinished.
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    log(msg);
    // No ctx.write, no promise completion, no msg release.
}
```

```java
// WRONG 2: reports success before the transport writes.
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    promise.setSuccess();
    ctx.write(msg, promise); // Promise completed too early.
}
```

```java
// WRONG 3: creates another promise and drops the original promise.
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    ctx.write(msg, ctx.newPromise());
    // Caller is still waiting on the old promise.
}
```

Wrong 1 also causes a **ByteBuf leak** if `msg` is reference-counted and never released. Wrong 2 misleads the caller into thinking the write succeeded even if it later fails; Wrong 3 severs completion tracking for the original operation.

## 6. Observer Tracking Outcomes Without Mutating the Promise

An outbound observer can register a listener **before forwarding**, so it measures writes that fail in earlier handlers or the transport.

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

import java.util.concurrent.atomic.LongAdder;

public final class OutboundMetricsHandler
        extends ChannelOutboundHandlerAdapter {

    private final LongAdder submitted;
    private final LongAdder succeeded;
    private final LongAdder failed;

    public OutboundMetricsHandler(LongAdder submitted,
                                  LongAdder succeeded,
                                  LongAdder failed) {
        this.submitted = submitted;
        this.succeeded = succeeded;
        this.failed = failed;
    }

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg,
                      ChannelPromise promise) {
        submitted.increment();

        // voidPromise does not support completion listeners.
        if (!promise.isVoid()) {
            promise.addListener((ChannelFutureListener) future -> {
                if (future.isSuccess()) {
                    succeeded.increment();
                } else {
                    failed.increment();
                    // Record failure metrics if any; do not block EventLoop.
                }
            });
        }

        ctx.write(msg, promise);
    }

    @Override
    public void flush(ChannelHandlerContext ctx) {
        ctx.flush(); // Preserve flush semantics.
    }
}
```

### Why Attach the Listener Before Forwarding?

If the transport completes very quickly, by the time `ctx.write(msg,promise)` returns the promise **may already be complete**. Attaching the listener beforehand makes registration order clearer. Netty also supports attaching a listener to an already-completed future; however, never rely on assuming the callback always runs *after* the registration call returns or on an arbitrary thread.

Key points:

- Listeners must be **short and non-blocking**; they are usually dispatched through the executor bound to the future/Channel, often the EventLoop.
- If the caller uses `voidPromise()`, an observing handler must **avoid attaching listeners** to that promise (`promise.isVoid()`), or choose an alternative instrumentation strategy per policy; never swap out the original promise yourself.
- Never mutate non-thread-safe shared multi-Channel state carelessly. `LongAdder` supports cross-thread aggregate stats; session state needs a clear owner.
- Do not count `submitted` as TCP packets or syscalls; one logical write may be written in multiple chunks.
- A failure listener does not replace ByteBuf cleanup by the owner. If a handler swallows a message itself, that handler must release it appropriately.
- Never use `future.cause()` before the future completes to judge success/failure.

### When You Want to React with an Action

```java
ChannelFuture writeFuture = ctx.writeAndFlush(response);
writeFuture.addListener((ChannelFutureListener) future -> {
    if (!future.isSuccess()) {
        // Example policy: close connection when response cannot be written.
        future.channel().close();
    }
});
```

You can use the built-in `ChannelFutureListener.CLOSE_ON_FAILURE` for a simple close policy. Yet do not close the Channel on every failure without understanding the error type and protocol lifecycle; production policies must distinguish protocol errors, timeouts, cancellations, and transport failures.

## 7. `write` vs. `flush`: When Does the Promise Complete?

This is one of the biggest sources of confusion.

```java
ChannelFuture pending = ctx.write(message);
// flush not called yet: message may sit in outbound buffer.

ctx.flush();
// Transport is now requested to push enqueued writes.
```

`write` routes the message through outbound handlers and enqueues the send; `flush` pushes pending writes out to the transport when possible. `writeAndFlush` combines both calls:

```java
ChannelFuture future = ctx.writeAndFlush(message);
```

On many Netty transports, an unflushed write **has not completed merely because `write` returned**. At the same time, do not equate flush count with syscalls or TCP packets: the transport, kernel, and writability may coalesce or split them.

```text
t0: ctx.write(A, promiseA)   → A pending
t1: ctx.write(B, promiseB)   → B pending
t2: ctx.flush()              → transport attempts to write A and B
t3: promiseA SUCCESS or FAILURE
t4: promiseB SUCCESS or FAILURE
```

There is no contract guaranteeing fixed timing between t3 and t4 or a 1:1 packet mapping. If the Channel becomes non-writable, remaining writes can continue on a later I/O turn.

### Never Accidentally Add flush Inside an Observer

```java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    ctx.writeAndFlush(msg, promise); // No longer a transparent observer!
}
```

This snippet **alters semantics**: the application may intentionally batch several `write` calls before flushing once, yet the handler forces a flush on every write. That can increase overhead and change p99 latency. If a handler's job is not flush scheduling, only call `ctx.write(msg,promise)` and forward `flush` separately.

### Never Complete the Promise Yourself Just Because flush Was Called

`ctx.flush()` is not a signal that "the client processed it." The caller must observe the write future listener to learn Netty's operation result. Even on success, the peer may close the connection or fail to process the message at the application layer.

## 8. Actively Rejecting an Outbound Write: The Promise Must Fail

Not every handler merely forwards. A protocol policy handler may reject oversized or invalid messages **before sending them down to the transport**.

When a handler **consumes and does not forward** a message, it must handle:

1. **Ownership:** release the message if it still owns a reference-counted object.
2. **Completion:** complete the promise in the appropriate state, usually `tryFailure(cause)`.
3. **Protocol semantics:** are logs, metrics, a distinct error response, or closing the Channel needed?
4. **Threading/exceptions:** do not let error callbacks block the EventLoop, and never leave the promise hanging indefinitely.

Example rejecting an outbound `ByteBuf` exceeding 64 KiB:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

public final class OutboundSizeGuard
        extends ChannelOutboundHandlerAdapter {

    private static final int MAX_BYTES = 64 * 1024;

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg,
                      ChannelPromise promise) {
        if (msg instanceof ByteBuf
                && ((ByteBuf) msg).readableBytes() > MAX_BYTES) {

            // Not forwarding => handler still owns msg, must release.
            ReferenceCountUtil.release(msg);

            // Mark the original write operation itself as failed.
            promise.tryFailure(new IllegalArgumentException(
                "Outbound frame exceeds " + MAX_BYTES + " bytes"));
            return;
        }

        // Valid: preserve the exact promise object.
        ctx.write(msg, promise);
    }
}
```

### `setFailure` or `tryFailure`?

- `setFailure(cause)` normally throws `IllegalStateException` if the promise is already completed and cannot be set again.
- `tryFailure(cause)` returns a boolean without throwing just because the promise completed earlier.
- Using `tryFailure` prevents secondary errors on error/cancellation paths; if it returns `false`, investigate why the operation already completed instead of masking systematic double completion.
- Likewise, `trySuccess` belongs only to a handler genuinely responsible for completing a successful operation, **never** an observer that forwards.

**Never** call only `ReferenceCountUtil.release(msg)` and return: the caller would be left with an unresolved write future. Equally, never call only `tryFailure(...)` while forgetting to release a blocked `ByteBuf`.

### When Should You Not Reject via the Promise?

If a client sends a syntactically invalid request yet expects a protocol-level **error response**, handle that error in the **inbound protocol/business layer** to emit a valid outbound error response. The `ChannelPromise` of sending that response must still succeed or fail based on **writing** that response; do not overload write promises to encode handled "business errors."

## 9. Transforming Messages Outbound While Preserving Completion

An encoder/transformer can convert `Response` into `ByteBuf`. For a **1 logical write → 1 output message** transformation, keep the same promise:

```java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    if (!(msg instanceof MyResponse)) {
        ctx.write(msg, promise);
        return;
    }

    MyResponse response = (MyResponse) msg;
    ByteBuf encoded = encodeResponse(ctx.alloc(), response);

    // If the encoder took ownership of a ReferenceCounted input,
    // it must release per contract.
    // Example assumes MyResponse is a non-ReferenceCounted DTO.
    ctx.write(encoded, promise);
}
```

This is an **illustrative snippet**: `MyResponse`, `encodeResponse`, and `ByteBuf` imports are application-defined. When `encodeResponse` can throw, production code must handle errors before handing off the buffer/input. If the encoder allocated a buffer and then cannot forward it, that buffer still needs releasing and the promise needs failing per contract.

Normally prefer Netty's `MessageToMessageEncoder<T>` or `MessageToByteEncoder<T>` over writing all ownership/exception handling manually. Those codec base classes handle critical contract steps, provided you understand exact message types and output emission rules.

### One Logical Write Split into Multiple Child Writes: Do Not Reuse One Promise Carelessly

Suppose you want to split a response into header and body and forward two writes:

```java
// WRONG: using the same promise for both sub-operations.
ctx.write(header, originalPromise);
ctx.write(body, originalPromise);
```

A Promise has one terminal state; if the first sub-write completes, the second sub-write may still be pending. Passing the same promise to two separate writes fails to represent "both finished" and can cause double-completion errors.

Instead:

- Build **a single valid frame ByteBuf/CompositeByteBuf** and forward with **one** promise, when appropriate;
- Or use **two child promises** and an **aggregation mechanism** like Netty's `PromiseCombiner`, so the original promise completes only once both child writes have resolved.

Conceptual pattern (must be run on the proper executor with full ownership/error handling):

```java
// Pseudocode: executed on the Channel's proper executor.
// header and body are two ByteBufs currently owned by the handler.
PromiseCombiner combiner = new PromiseCombiner(ctx.executor());
ChannelPromise headerPromise = ctx.newPromise();
ChannelPromise bodyPromise = ctx.newPromise();

combiner.add(headerPromise);
combiner.add(bodyPromise);

ctx.write(header, headerPromise);
ctx.write(body, bodyPromise);

combiner.finish(originalPromise);
// Do not call setSuccess on originalPromise.
// An appropriate flush must still follow the two child writes.
```

`PromiseCombiner` lives in `io.netty.util.concurrent` and combines registered future statuses to complete an aggregate promise. **This is structural pseudocode**, not a complete production implementation: you must handle exceptions thrown by the first write, unhanded buffers, rejected promises, flushing, cancellation, and executor requirements of your Netty version.

For ordinary encoders, **avoid splitting writes manually unless necessary**; emitting one clean outbound message is simpler, easier to test, and less prone to ownership bugs.

## 10. Complete Example: TCP Server with an Observer Forwarding the Same Promise

The following example uses **Netty 4.x**. Clients send each request as a UTF-8 line; the server replies `PONG\n` for `PING`, and `ERR unknown_command\n` otherwise.

The pipeline includes:

- `LineBasedFrameDecoder` and `StringDecoder` inbound to frame TCP messages;
- `PingHandler` to process commands;
- `StringEncoder` to encode outbound responses;
- `PromiseAuditHandler` positioned toward HEAD relative to the encoder to observe outbound `ByteBuf`s while keeping the **exact same promise**.

Save in `PromisePropagationServer.java`; the project needs compatible Netty 4.x and Java dependencies.

### 10.1. Source Code

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.LongAdder;

public final class PromisePropagationServer {

    static final class Counters {
        final LongAdder writes = new LongAdder();
        final LongAdder succeeded = new LongAdder();
        final LongAdder failed = new LongAdder();
        final LongAdder outboundBytes = new LongAdder();
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        Counters metrics = new Counters();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installPipeline(ch.pipeline(), metrics);
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on TCP port 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // Each child gets fresh decoders and handlers; Counters are shared thread-safely.
    static void installPipeline(ChannelPipeline p, Counters metrics) {
        p.addLast("promiseAudit", new PromiseAuditHandler(metrics))
         .addLast("frameDecoder", new LineBasedFrameDecoder(8192))
         .addLast("requestDecoder",
             new StringDecoder(StandardCharsets.UTF_8))
         .addLast("responseEncoder",
             new StringEncoder(StandardCharsets.UTF_8))
         .addLast("business", new PingHandler());
    }

    static final class PromiseAuditHandler
            extends ChannelOutboundHandlerAdapter {
        private final Counters metrics;

        PromiseAuditHandler(Counters metrics) {
            this.metrics = metrics;
        }

        @Override
        public void write(ChannelHandlerContext ctx,
                          Object msg,
                          ChannelPromise promise) {
            metrics.writes.increment();

            // Audit handler sits AFTER StringEncoder on the outbound path,
            // so in this demo protocol msg is typically a ByteBuf.
            if (msg instanceof ByteBuf) {
                metrics.outboundBytes.add(
                    ((ByteBuf) msg).readableBytes());
            }

            // Do not attempt addListener on voidPromise.
            if (!promise.isVoid()) {
                promise.addListener((ChannelFutureListener) future -> {
                    if (future.isSuccess()) {
                        metrics.succeeded.increment();
                    } else {
                        metrics.failed.increment();
                    }
                });
            }

            // Do not alter message, do not replace Promise, do not complete early.
            ctx.write(msg, promise);
        }

        @Override
        public void flush(ChannelHandlerContext ctx) {
            ctx.flush(); // Preserve application's flush policy.
        }
    }

    static final class PingHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String command) {
            String response = command.equals("PING")
                ? "PONG\n"
                : "ERR unknown_command\n";

            // Create one promise for THIS specific response write.
            ChannelPromise responsePromise = ctx.newPromise();
            responsePromise.addListener(
                ChannelFutureListener.CLOSE_ON_FAILURE);

            // Promise travels backward through encoder, audit, and transport.
            ctx.writeAndFlush(response, responsePromise);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Simple example: bounded logging and close child Channel.
            System.err.println("Client connection failed: " + cause);
            ctx.close();
        }
    }
}
```

### 10.2. Why Does This Example Match the Topic?

**`PromiseAuditHandler.write` receives the exact same promise from `PingHandler`**:

```text
PingHandler:
  p = ctx.newPromise()
  ctx.writeAndFlush("PONG\n", p)
          │
          ▼
StringEncoder:
  String → ByteBuf, promise p bound to logical write
          │
          ▼
PromiseAuditHandler:
  attach listener(p)
  ctx.write(ByteBuf, p)  ← forwards the same p
          │
          ▼
Channel transport:
  handles write / flush / pending buffer
          │
          ▼
p.success or p.failure
          │
          ▼
Metrics listener and CLOSE_ON_FAILURE listener observe p
```

- Audit only observes and forwards; it **does not** set success or failure itself.
- Audit can inspect the encoded `ByteBuf` because outbound flows backward through `StringEncoder` first.
- `writes` increments as writes pass through audit; `succeeded`/`failed` increment when the promise resolves.
- When callers pass `voidPromise`, audit can still count `writes` yet has **no** completion callback to increment `succeeded`/`failed`; hence completed counters need not sum to total observed writes.
- `outboundBytes` counts application bytes after encoding in **observed messages**, **not raw wire bytes if TLS or framing is added later**.
- `CLOSE_ON_FAILURE` closes the Channel if the write fails; it does not block the EventLoop waiting on the future.
- `LineBasedFrameDecoder` limits inbound lines to 8192 bytes; safe outbound paths also need response caps, queues, and timeouts.

### 10.3. A Response May Still Be In-Flight After the Handler Returns

`PingHandler.channelRead0` returns after `ctx.writeAndFlush(...)` without waiting for the peer. That is correct for an asynchronous server. When a failure occurs later, the listener handles it per policy.

If the handler needs to track business ACKs, define a separate ACK message from the client and match it via a request ID/sequence. Promises only track **outbound writes**, not that confirmation protocol.

## 11. Testing `EmbeddedChannel`: Same Promise Identity on the Write Path

`EmbeddedChannel` runs the pipeline in memory, letting you test promise identity, write outcomes, and ByteBuf handling without opening real sockets. Requires JUnit Jupiter and Netty 4.x.

### 11.1. Pass-Through Test Preserving the Exact Same Promise

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class PromiseForwardingTest {
    @Test
    void observerForwardsTheOriginalPromise() {
        AtomicReference<ChannelPromise> seen =
            new AtomicReference<>();

        ChannelOutboundHandlerAdapter observer =
            new ChannelOutboundHandlerAdapter() {
                @Override
                public void write(ChannelHandlerContext ctx,
                                  Object msg,
                                  ChannelPromise promise) {
                    seen.set(promise);
                    ctx.write(msg, promise);
                }
            };

        EmbeddedChannel ch = new EmbeddedChannel(observer);
        ChannelPromise original = ch.newPromise();

        try {
            ByteBuf message = Unpooled.copiedBuffer(
                "PONG\n", StandardCharsets.UTF_8);

            ch.writeAndFlush(message, original);

            assertSame(original, seen.get());
            assertTrue(original.isDone());
            assertTrue(original.isSuccess());

            ByteBuf sent = ch.readOutbound();
            try {
                assertNotNull(sent);
                assertSame(message, sent);
                assertEquals("PONG\n",
                    sent.toString(StandardCharsets.UTF_8));
            } finally {
                if (sent != null) {
                    sent.release();
                }
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

The test verifies:

- `ChannelOutboundHandler.write` receives **the exact `original`**.
- `ctx.write(msg, promise)` preserves promise identity across the observer.
- When `EmbeddedChannel` writes to its outbound queue, the promise completes successfully.
- The outbound `ByteBuf` is returned to the test; the test releases it after asserting.

**Limitation:** `EmbeddedChannel` writes to an in-memory queue and does not prove real TCP sent bytes. Thus success in this test only verifies write outcomes per `EmbeddedChannel`'s simulation.

### 11.2. Write Rejection Test: Failure and Release

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PromiseFailureTest {
    @Test
    void rejectingHandlerFailsPromiseAndReleasesBuffer() {
        ChannelOutboundHandlerAdapter reject =
            new ChannelOutboundHandlerAdapter() {
                @Override
                public void write(ChannelHandlerContext ctx,
                                  Object msg,
                                  ChannelPromise promise) {
                    ReferenceCountUtil.release(msg);
                    promise.tryFailure(
                        new IllegalArgumentException("blocked"));
                }
            };

        EmbeddedChannel ch = new EmbeddedChannel(reject);
        ChannelPromise original = ch.newPromise();
        ByteBuf message = Unpooled.copiedBuffer(
            "too large", StandardCharsets.UTF_8);

        try {
            ch.writeAndFlush(message, original);

            assertTrue(original.isDone());
            assertFalse(original.isSuccess());
            assertTrue(original.cause()
                instanceof IllegalArgumentException);
            assertEquals(0, message.refCnt());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This is the pattern for a **handler intentionally blocking a write**: it must fail the promise and release the reference-counted message. The test does not rely on simulating socket failures; the error comes from the policy handler.

If a handler chooses to **succeed without writing bytes** (for example, a write intentionally absorbed under a special protocol rule), it must clearly define those semantics and can complete the promise with success once the operation is genuinely considered done. That is **not** ordinary observer behavior; never pretend dropping a message equals a successful write.

### 11.3. Testing `write` Without `flush`

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WriteFlushTest {
    @Test
    void promiseCompletesAfterFlush() {
        EmbeddedChannel ch = new EmbeddedChannel();
        ChannelPromise promise = ch.newPromise();

        try {
            ch.write(Unpooled.copiedBuffer(
                "PONG", StandardCharsets.UTF_8), promise);

            // In EmbeddedChannel with no auto-flushing handler.
            assertFalse(promise.isDone());

            ch.flush();

            assertTrue(promise.isSuccess());

            ByteBuf message = ch.readOutbound();
            try {
                assertNotNull(message);
                assertEquals("PONG",
                    message.toString(StandardCharsets.UTF_8));
            } finally {
                if (message != null) {
                    message.release();
                }
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This tests **write/flush separation inside EmbeddedChannel**. Do not infer a 1:1 correspondence between one flush and one syscall, one TCP segment, or a peer ACK. Real transports may also hold data in outbound queues if the peer reads slowly.

### 11.4. Testing the Full Server Pipeline

Because Section 10's server exposes `installPipeline`, we can reuse that exact setup in a test:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PromisePropagationServerTest {
    @Test
    void pingResponseCompletesTheSameWriteOperation() {
        PromisePropagationServer.Counters metrics =
            new PromisePropagationServer.Counters();

        EmbeddedChannel ch = new EmbeddedChannel();
        PromisePropagationServer.installPipeline(
            ch.pipeline(), metrics);

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "PING\n", StandardCharsets.UTF_8));

            ByteBuf response = ch.readOutbound();
            try {
                assertNotNull(response);
                assertEquals("PONG\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }

            assertEquals(1, metrics.writes.sum());
            assertEquals(1, metrics.succeeded.sum());
            assertEquals(0, metrics.failed.sum());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

If an observer forgets `ctx.write(msg,promise)`, the test sees `writes=1` yet no response, or a hanging promise. If an observer calls `promise.setSuccess()` before forwarding, a simple success test might miss the bug; add transport/policy failure cases or completion-timing instrumentation to catch it.

### 11.5. Why Are Real-Socket Tests Still Needed?

`EmbeddedChannel` does not verify:

- Partial writes when the kernel send buffer is full;
- NIO/epoll/kqueue transport behavior and syscall costs;
- TCP backpressure from slow-reading peers;
- TLS handshakes, encryption, and record buffering;
- Timing-dependent I/O errors during connection closure;
- Listener latency and throughput under real load.

For production servers, write integration tests listening on an ephemeral port with clients sending multiple lines, closing mid-write, sending slowly, and reading responses slowly; then verify promise failure policies, metrics, and resource cleanup.

## 12. Promise and `ByteBuf`: Ownership When Forwarding

`ByteBuf` normally implements `ReferenceCounted`. Whether a write is **forwarded or blocked**—not merely whether the promise is done—determines who must release the message.

| Case | Ownership Rule |
| --- | --- |
| Observer handler calls `ctx.write(msg,promise)` | Transfers ownership of `msg` to the next handler; do not release after forwarding |
| Handler intentionally drops/rejects `msg` | Release if still owning the reference-counted message; fail original promise |
| Handler transforms `ByteBuf` into a new buffer | Manage input and output separately; transfer ownership properly on write/forward |
| Handler holds `msg` to write later | Must retain ownership until handoff or cleanup |
| Encoder base class consumes `ByteBuf` | Follow codec auto-release contract; never double-release |
| Test calls `readOutbound()` and gets `ByteBuf` | Test owns returned buffer and must release it |
| Write future reports success | Does not authorize releasing a message Netty already owns |

### Wrong Example: Forward Then Release

```java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    ctx.write(msg, promise);
    ReferenceCountUtil.release(msg); // WRONG: msg was already handed off.
}
```

If a later handler still reads the buffer, `IllegalReferenceCountException` or data corruption can occur.

### Wrong Example: Fail Without Releasing

```java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    promise.tryFailure(new IllegalStateException("rejected"));
    // WRONG: reference-counted msg still belongs to this handler.
}
```

A caller's failure listener **does not automatically free** resources swallowed by a handler. You must release them or transfer ownership deliberately.

### What If an Outbound Task Is Delayed?

Suppose a handler batches/delays messages before sending them to the transport. Once it intercepts `write`, **the handler is responsible for holding `msg` and `promise`** until:

- Actually forwarding (`ctx.write(msg,promise)` with an appropriate flush), or
- Failing/cancelling and releasing the message when no longer needed, or
- Channel closure, cleaning up all pending writes still held by the handler.

A very common bug is delaying `ctx.write(msg,promise)` until **after** the application's `flush()` call. If the handler only forwards `write` later without an additional flush mechanism, the message may sit idle and the promise never completes. Manage **buffering, write, and flush** relationships accurately.

## 13. Threading and Listeners: Never Block the EventLoop

Netty normally runs Channel-related I/O and callbacks on an `EventLoop`. When attaching listeners to write futures, **never perform blocking JDBC, `Thread.sleep`, `Future.get`, or `sync` inside the listener**.

Asynchronous pattern:

```java
ChannelFuture result = ctx.writeAndFlush(response);
result.addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        metrics.recordWriteSuccess(); // Lightweight action.
    } else {
        metrics.recordWriteFailure(future.cause());
        future.channel().close();
    }
});
```

`metrics` is an application-defined metrics service. Avoid logging large payloads or dumping full stack traces at high rates on the EventLoop.

### Differences Between `ChannelPromise` and `CompletableFuture`

Java `CompletableFuture<T>` usually represents an **asynchronous business result**. `ChannelPromise` represents the **result of a Channel I/O operation**. The two do not mean the same thing:

```text
CompletableFuture<Response> businessFuture:
    "Has the response finished computing?"

ChannelFuture writeFuture:
    "Has writing the response to the Channel completed?"

Application ACK:
    "Has the peer received/processed the message per contract?"
```

Coordination example (define dependencies and queue limits):

```java
businessFuture.whenComplete((response, failure) -> {
    try {
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }

            if (failure != null) {
                ctx.close();
                return;
            }

            ctx.writeAndFlush(response)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        });
    } catch (RejectedExecutionException shutdown) {
        // Handler/Channel executor has stopped;
        // clean up resources still owned by the callback.
    }
});
```

`businessFuture`, `response`, and the `RejectedExecutionException` import belong to this integration snippet, not a standalone server. If the handler uses a custom `EventExecutorGroup`, `ctx.executor()` may differ from `channel.eventLoop()`. Dispatch state updates to whichever executor owns them.

### Where Are `sync()` and `await()` Used?

Appropriate on `main` or a test thread when starting up a server:

```java
Channel server = bootstrap.bind(9000).sync().channel();
server.closeFuture().sync();
```

Inappropriate inside `channelRead0`, outbound `write`, or write listeners:

```java
// WRONG on EventLoop: can deadlock / throw BlockingOperationException.
ctx.writeAndFlush(response).sync();
```

**The goal of Futures/Promises is not holding the EventLoop waiting on I/O**; replace synchronous waits with listeners or continuation steps.

## 14. Cancellation, Timeouts, and Channel Lifecycle

A request can have three distinct timeouts:

1. **Business deadline:** business logic takes too long to compute a result;
2. **Write deadline:** writing to the Channel does not finish within the allowed time;
3. **Application ACK deadline:** the peer does not return business confirmation on time.

Do not overload `ChannelPromise` to merge all three deadlines into one. For example, a successful write future **does not cancel the application ACK timeout**, unless the protocol specifically defines it that way.

### When the Channel Closes

If the Channel closes before all pending writes finish, their promises may fail per Channel/transport behavior. If a **custom handler holds messages in its own queue before passing them to Netty**, that handler is responsible for failing/cancelling those promises and releasing messages on `channelInactive`/`handlerRemoved` or an equivalent cleanup hook.

### Cancelling a Future Does Not Retract All Bytes

Even when a future permits cancellation, API-level cancellation **does not guarantee** retracting bytes already written to the kernel by the transport or preventing the peer from seeing the data. Never treat `cancel` as a transactional rollback.

### Tracking Timeouts

Netty includes handlers such as `WriteTimeoutHandler` for certain write-timeout policies. When using them, understand their pipeline placement, write-future semantics, and timeout handling; never treat them as proof the peer received/read the message.

For request/response flows requiring business deadlines, use request IDs, timeout tasks, cleanup, and state checks before sending late responses. Never block the EventLoop with sleep to "wait for a response."

## 15. `voidPromise()`, Progressive Promises, and Advanced Choices

### `voidPromise()`

Some Netty APIs offer `ctx.voidPromise()` or `channel.voidPromise()` to reduce overhead when **intentionally skipping ordinary completion observation**. However:

- It cannot be used like a normal listener-capable promise to track success/failure.
- When writing an outbound observer, check `promise.isVoid()` before calling `addListener`, or the handler may throw when encountering a void-promise write.
- Do not use it on critical operations where knowing write failure is required.
- Do not use `voidPromise` with aggregators requiring listeners.
- If downstream handlers require a promise supporting completion tracking, supply a normal promise.
- Using void promises depends on context and error-handling needs and must be evaluated carefully—not picked to "fix having too many callbacks."

Starting with `ctx.newPromise()` or `ctx.writeAndFlush(msg)` and explicit listeners is easier to reason about. Optimize with void promises only after profiling overhead and establishing an alternative error-observation policy.

### `ChannelProgressivePromise`

Netty also offers a progressive promise concept for long-running operations like large content transfers. It reports **progress** and final completion per the respective API contract. Progress still does not prove the peer read the data.

For normal small messages, `ChannelPromise` suffices; do not force progressive APIs into every handler.

### `PromiseCombiner`

`PromiseCombiner` is useful when one logical outbound write produces multiple child writes. Keep one **original promise representing the aggregate outcome**, add child promises on the right executor, and finish the combiner with the original promise. Never share a single promise across independent operations and never report early success yourself.

## 16. TLS, Codecs, and Transports Do Not Change the Promise Contract

When the pipeline includes `SslHandler`:

```text
Business Response
    → Protocol encoder
    → Frame encoder
    → SslHandler (TLS encryption)
    → Transport / socket

ChannelPromise still tracks the logical write operation across the pipeline.
```

A successful write future **does not** prove another connection's TLS handshake finished properly or that the peer decrypted/processed the message. Handshakes have their own future/event, such as `SslHandler.handshakeFuture()`; application acknowledgment is yet another step.

Outbound codecs may convert an object into a `ByteBuf` or multiple parts, while the promise still represents the operation requested by the caller. Do not tie completion semantics manually to individual TCP/TLS record fragments.

### TCP and UDP

- **TCP:** Byte stream; the transport may perform partial writes, buffer, and retry upon readiness; success is not an application-layer ACK.
- **UDP:** Framed datagrams; Netty's write promise reports the transport send operation outcome; **does not guarantee datagram delivery to the peer**, with no TCP retransmission/ordering.
- **Native epoll/kqueue or NIO:** Specific kernel calls differ; the `ctx.write(msg,promise)` contract and listener observation remain the Netty API you rely on.

If an application demands "commit to the database once sent to the client," relying **solely** on ChannelFuture success is insufficient to confirm the client processed it. Design an explicit confirmation protocol, idempotency, and proper transaction boundaries.

## 17. Promises, Backpressure, and Pending Write Counts

A promise itself **does not prevent an application from issuing unbounded writes**. If a producer sends faster than the peer reads, Netty's outbound buffer and custom queues can accumulate unfinished messages/promises.

Relevant mechanisms:

- `ChannelOption.WRITE_BUFFER_WATER_MARK`: high/low thresholds for pending outbound bytes in Netty.
- `Channel.isWritable()`: writability signal; not a promise that every write completes instantaneously.
- `channelWritabilityChanged(...)`: event fired when writability changes.
- Per-write future listeners: report success/failure of each individual operation.
- Application in-flight limits: bound the number of pending requests and total bytes from the producer.

```mermaid
flowchart LR
    P["Producer creates responses"] --> Q["Application queue / in-flight"]
    Q --> N["Netty outbound buffer + promises"]
    N --> K["Kernel send buffer"]
    K --> C["Slow client"]
    N -. "isWritable / watermarks" .-> P
    N -. "Future listeners" .-> Q
```

A throttling model can reserve a permit per in-flight response and release it when the future completes, handling **success, failure, cancellation, and Channel close**. Completing a promise while the peer has not yet processed business logic means that permit only bounds **write concurrency**, not unacknowledged application requests.

Conceptual example:

```java
ChannelFuture f = ctx.writeAndFlush(response);
f.addListener((ChannelFutureListener) result -> {
    try {
        if (!result.isSuccess()) {
            recordFailure(result.cause());
        }
    } finally {
        pendingWrites.decrementAndGet();
        maybeResumeProducer();
    }
});
```

`pendingWrites` and `maybeResumeProducer()` are application-defined; **increment the counter/acquire the permit before initiating the write**, coordinate with the proper thread owner, and avoid resuming producers unboundedly inside EventLoop callbacks. If a write is rejected before delegation, do not leak the permit.

## 18. Diagnosing Uncompleted Promises

| Symptom | Common Causes | How to Inspect |
| --- | --- | --- |
| Future stays `isDone()==false` | Handler swallowed `write`; missing flush; custom queue never resumed | Check `ctx.write(msg,promise)`, `flush`, and pending tasks |
| Listener reports success too early | Handler called `setSuccess()` before transport | Remove manual completion from observer |
| Caller's listener never runs even though bytes sent | Handler forwarded with `ctx.newPromise()` and dropped original promise | Forward the exact same promise |
| `IllegalStateException` double complete | One promise set twice or shared across two sub-writes | Give each sub-operation its own promise; combine outcomes |
| ByteBuf leak on reject | Failed promise without releasing msg | Release message when consuming/dropping |
| `IllegalReferenceCountException` | Forwarded then released; encoder double-released | Audit ownership in every handler |
| Bytes sent but client gets wrong format | Wrong outbound/encoder order, missing framing | Trace TAIL→HEAD path, test wire format |
| Promise fails on Channel close | Pending writes cannot finish | Handle close/cleanup and failure listeners |
| High CPU with many pending listeners | Heavy callbacks or too many tiny writes | Limit in-flight, batch reasonably, keep listeners lightweight |
| TLS handshake done yet response invalid | Wrong TLS/codec pipeline order | Verify `SslHandler` placement and framing |
| `isWritable()==false` for a long time | Slow consumer / full kernel send buffer | Backpressure, queue bounds, and TCP metrics |
| EmbeddedChannel PASSES yet real TCP fails | Partial writes, TLS, network errors untested | Real-socket integration tests |

### Systematic Debugging Procedure

1. Identify **who created** the promise: who called `ctx.newPromise()` / `writeAndFlush`?
2. Trace the **outbound chain from the call site** toward HEAD. Which handlers receive `write`?
3. Check every `write(ctx,msg,promise)` override: does it forward or consume? If forwarding, does it preserve the **same** promise?
4. Check encoders: do they transform messages, release inputs, create outputs, and transfer ownership properly?
5. Check `flush`: did the application flush? Did any handler swallow `flush`?
6. Check Channel lifecycle: active/writable, close, handler removed, custom queues?
7. Check terminal states: `isDone`, `isSuccess`, `cause` (when done), are listeners attached?
8. Use `EmbeddedChannel` to test success/failure/identity before trying real sockets.
9. Under high load, measure pending writes, queue times, latency, direct memory, and slow consumers.
10. Verify protocol ACKs if you need proof the peer **processed** data; never substitute write futures.

## 19. Common Mistakes

1. **"Every outbound handler creates a new promise."** Wrong: pass-through handlers must preserve the caller's promise.
2. **"`ctx.write` returning means write succeeded."** Wrong: observe status through the future/promise.
3. **"Observers can call `promise.setSuccess()` to avoid waiting."** Wrong: falsifies outcomes and completion timing.
4. **"Calling `ctx.write(msg)` is enough when `promise` was passed in."** Wrong: dropping the original promise can leave the caller waiting forever.
5. **"Swallowing a write without releasing/completing is harmless."** Wrong: causes both leaks and hanging futures.
6. **"`write` flushes automatically."** Wrong: `write` and `flush` are separate operations; `writeAndFlush` combines both.
7. **"Outbound observers should call `writeAndFlush` inside `write`."** Wrong: breaks batching and latency semantics.
8. **"Call `ctx.write(msg,promise)` and then release msg."** Wrong: ownership already transferred.
9. **"Passing the same promise to two child writes still signals when both finish."** Wrong: requires aggregate completion.
10. **"Write future success proves the client read it."** Wrong: requires a protocol/application ACK.
11. **"Listeners are safe places to call JDBC or `sync`."** Wrong: they can run on the EventLoop and block it.
12. **"Promise failure automatically frees any ByteBuf swallowed by a handler."** Wrong: whoever owns the buffer must release it properly.
13. **"With TLS, write success means the TLS peer authenticated."** Wrong: handshakes and certificates have separate state.
14. **"`voidPromise` works everywhere as an optimization."** Wrong: unsuitable wherever listeners or error observation are needed.
15. **"EmbeddedChannel proves network delivery."** Wrong: it is an in-memory pipeline/transport simulation.

## 20. Practice Exercises

### Exercise A — Fix a Buggy Handler

Given:

```java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    inspect(msg);
    ctx.write(msg, ctx.newPromise());
    promise.setSuccess();
}
```

Fix it into a transparent observer, explain why the last two lines are wrong, and write an `EmbeddedChannel` test proving the promise identity remains unchanged.

### Exercise B — Add an Outbound Frame Size Limit

Design `OutboundSizeGuard` placed after the encoder on the outbound path, capping payloads at 16 KiB. For valid messages, forward the same promise. For oversized messages, release and fail the promise. Test both cases, specifically asserting `refCnt()==0` for the rejected buffer.

### Exercise C — Experiment with `write`/`flush`

Create two `ByteBuf`s A and B, and call `write(A,pA)` and `write(B,pB)` before `flush()`. In `EmbeddedChannel`, verify neither completes before flush under the test setup and both promises succeed once flushed. Do not infer TCP packet counts from this test.

### Exercise D — One Response, Two Child Writes

Try writing an encoder that emits a header and body via two separate writes. Explain why you must not pass the same `originalPromise` to both. Use child promises and `PromiseCombiner`, or pack a single frame buffer, to uphold the contract "complete once the entire logical response has been handled." Add a test simulating failure of one child write.

### Exercise E — Promises and Business ACKs

Design a request-ID protocol where the server sends `RESPONSE <id>` and the client returns `ACK <id>`. Compare the moments when:

- Business service finishes;
- Channel write future succeeds;
- Client ACK arrives;
- Client actually commits the action (if contract requires).

Analyze a scenario where the client disconnects after write future success yet before the ACK. Determine request status and retry/idempotency policy.

### Exercise F — Slow Outbound Consumer

Send many large responses to a slow-reading client. Measure `isWritable()`, pending writes, listener completion times, and direct memory. Design producer/in-flight limits; verify resources are cleaned up and promises fail when the client closes.

### Self-Assessment Questions

1. In what capability do `ChannelFuture` and `ChannelPromise` differ?
2. Why does `ChannelOutboundHandler.write` take a `ChannelPromise` parameter?
3. What must an observing-only handler call to forward both write and outcome?
4. Why is calling `promise.setSuccess()` before `ctx.write(...)` a bug?
5. How do `ctx.write` and `ctx.writeAndFlush` differ?
6. If a handler drops an outbound `ByteBuf`, what must it handle?
7. When should you use `tryFailure` instead of `setFailure`?
8. Where in the pipeline does an outbound operation from `ctx.writeAndFlush` begin?
9. How should a logical write that creates two child writes complete the outer promise?
10. Are write future listeners guaranteed to run on a dedicated worker thread?
11. What problems can calling `sync()` inside an EventLoop callback cause?
12. How do `Channel.isWritable()` and promise completion differ?
13. Why is write future success not a substitute for an application ACK?
14. When is `voidPromise()` inappropriate?
15. In `EmbeddedChannel`, how do you test that an outbound handler preserves promise identity?

## 21. Key Takeaways

**`ChannelPromise` is the completion handle of a logical outbound write operation.** An observing-only outbound handler must **forward the exact `msg` and `promise`** via `ctx.write(msg,promise)`, as well as forward `flush` when appropriate. Never set success/failure yourself once you hand off the write; if you **intentionally reject** a message, fail the promise and release any reference-counted data you still own. When an operation spawns multiple child writes, **aggregate their results** instead of misusing one shared promise. Use listeners instead of blocking the EventLoop; separate write success from peer ACKs; and protect the system with ByteBuf limits, in-flight request caps, backpressure, timeouts, and `EmbeddedChannel` tests paired with real TCP/TLS integration testing.
