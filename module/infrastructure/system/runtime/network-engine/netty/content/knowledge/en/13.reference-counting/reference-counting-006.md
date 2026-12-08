# SimpleChannelInboundHandler and Auto-Release

## 1. Why can a "simple" handler still cause memory bugs?

Suppose a Netty TCP server receives a `ByteBuf` and wants to send the exact same data back:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg); // Looks reasonable, but risks wrong ownership.
}
```

With `SimpleChannelInboundHandler<ByteBuf>` in its **default** configuration, Netty will **automatically release the inbound message accepted by the handler** after `channelRead0` completes. If that same buffer was transferred to outbound without retaining a separate reference, the two paths can contend for ownership and lead to `IllegalReferenceCountException`, invalidated data, or timing-dependent bugs.

The safe echo pattern for the case above is:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    // Hand a retained reference to outbound.
    ctx.writeAndFlush(msg.retain());
    // The original inbound reference will be auto-released by SimpleChannelInboundHandler.
}
```

The lesson **"SimpleChannelInboundHandler and Auto-Release"** belongs to the **Reference Management** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module. The module covers building asynchronous TCP/UDP clients and servers, understanding `EventLoop`, `Channel`, `ChannelPipeline`, codecs, TLS, backpressure, `ByteBuf` management, and `EmbeddedChannel` testing.

Here, the goal goes deeper than knowing `retain()/release()` syntax: **every reference must have a clear owner**. Learners must know when Netty auto-releases, when the handler must release, and when ownership has been transferred to another consumer.

After this lesson, you can:

- Explain accurately how `SimpleChannelInboundHandler<I>` filters types and auto-releases messages.
- Distinguish **accepted messages** from **type-mismatched messages that are forwarded**.
- Choose properly among `retain()`, `copy()`, `retainedDuplicate()`, and disabling `autoRelease`.
- Avoid double-release, use-after-release, and memory leaks during echo, forward, offload, and channel closure.
- Verify `refCnt()` with `EmbeddedChannel` across different ownership scenarios.

## 2. What is reference counting and what does it count?

Netty uses the `ReferenceCounted` interface for many data-carrying objects, notably `ByteBuf` and `ByteBufHolder` types such as `DatagramPacket`, `FullHttpRequest`, or `WebSocketFrame`. A new buffer typically has `refCnt() == 1`.

Key operations:

| Method | Meaning | Typical effect |
| --- | --- | --- |
| `refCnt()` | Reads the number of still-valid references. | Does not change ownership. |
| `retain()` | Increments the number of references holding the memory region. | Usually 1 → 2. |
| `release()` | Decrements the reference count; when reaching 0, memory can be reclaimed/reused. | Usually 1 → 0. |
| `ReferenceCountUtil.release(msg)` | Releases if the object supports reference counting; no-op for unsupported types. | Useful when `msg` is typed as `Object`. |
| `copy()` | Creates a separate copy of the data. | Independent ownership and memory. |
| `retainedSlice()` / `retainedDuplicate()` | Creates a view sharing backing memory while retaining. | Extends lifetime, yet does not create a byte copy. |

A new Java variable **does not** automatically increment the ref count:

```java
ByteBuf a = ctx.alloc().buffer(16); // refCnt is usually 1
ByteBuf b = a;                      // Only adds a variable pointing to the same object.
assert a.refCnt() == 1;

a.release();                        // refCnt drops to 0.
// b.readByte() is invalid at this point.
```

Never interpret `refCnt()` as "the number of Java variables pointing to the buffer." It is an **explicit ownership mechanism** managed by Netty and application code, independent of the garbage collector.

### 2.1. Sharing memory is different from owning memory

When calling plain `slice()` or `duplicate()`, the view can share memory with the parent yet **adds no reference**. If the parent is released down to 0, the view can become invalid. `retainedSlice()` and `retainedDuplicate()` add a reference so another consumer has a valid lifetime; that consumer is responsible for releasing it.

A safe principle:

> **Whoever retains an extra reference must have a matching release path, including on errors, timeouts, rejected tasks, and channel closure.**

### 2.2. Ownership diagram

```mermaid
flowchart TD
    A["Receive inbound ByteBuf refCnt=1"] --> B{"What does handler do?"}
    B -->|Read in place only| C["Let autoRelease drop 1→0"]
    B -->|Forward/echo same ByteBuf| D["retain: 1→2"]
    D --> E["Pass new reference to downstream/outbound"]
    E --> F["autoRelease input: 2→1"]
    F --> G["Final consumer releases: 1→0"]
    B -->|Async offload| H{"Copy or retain?"}
    H -->|Copy| I["Independent copy, separate lifetime management"]
    H -->|Retain| J["Worker owns one reference"]
    J --> K["Worker finally releases; input auto-releases original ref"]
```

The diagram assumes each handoff branch succeeds and no extra references exist. In practice, if code retains twice, two corresponding ownerships must be released.

## 3. Actual mechanism of SimpleChannelInboundHandler<I>

### 3.1. Type-filtering and release model

`SimpleChannelInboundHandler<I>` receives messages via `channelRead(ChannelHandlerContext, Object)`. It decides whether to accept a message using `acceptInboundMessage(msg)`, and invokes `channelRead0(ctx, I msg)` when the type matches.

A **pseudocode version illustrating behavior**, not a full copy of Netty's source:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg)
        throws Exception {
    boolean shouldRelease = true;
    try {
        if (acceptInboundMessage(msg)) {
            channelRead0(ctx, (I) msg);
        } else {
            shouldRelease = false;
            ctx.fireChannelRead(msg); // Transfer ownership to next inbound.
        }
    } finally {
        if (autoRelease && shouldRelease) {
            ReferenceCountUtil.release(msg);
        }
    }
}
```

Four rules follow from this:

1. **Type matches:** calls `channelRead0` and by default auto-releases the message after the callback.
2. **Type does not match:** forwards via `ctx.fireChannelRead(msg)`, **without auto-releasing in this handler**.
3. **Callback throws an exception:** for an accepted message with `autoRelease=true`, releasing still happens on the `finally` path.
4. **Enabling/disabling `autoRelease` is a handler choice**, not "a default property of every ChannelInboundHandler."

### 3.2. Do not misunderstand the scope of autoRelease

Auto-release means releasing **the exact inbound message accepted by `SimpleChannelInboundHandler`**, not:

- Netty cleaning up every `ByteBuf` the application created itself.
- Netty closing the Channel after every request.
- Netty freeing an object the application additionally `retain()`ed and stored elsewhere.
- Every handler in the pipeline auto-releasing messages.
- Type-mismatched messages also being released by that handler.
- A `writeAndFlush()` result having reached and been confirmed by the peer.

### 3.3. Two distinct termination paths of a message

```mermaid
flowchart TD
    A["channelRead(ctx, msg)"] --> B{"acceptInboundMessage(msg)?"}
    B -->|Yes| C["channelRead0(ctx, I msg)"]
    C --> D{"autoRelease?"}
    D -->|true default| E["ReferenceCountUtil.release(msg) in finally"]
    D -->|false| F["Application manages or transfers ownership"]
    B -->|No| G["ctx.fireChannelRead(msg)"]
    G --> H["Next inbound handler / TAIL"]
    H --> I["Downstream handler must consume/forward/release properly"]
```

Note: if no handler matches, the message can reach `TAIL`; the pipeline may release an unhandled message per its mechanism. However, **never rely on messages falling through to TAIL** as an intentional protocol classification, logging, or business policy.

## 4. Default autoRelease=true: when is it very convenient?

### 4.1. Handler only reads ByteBuf inside the callback

This is the best fit for `SimpleChannelInboundHandler<ByteBuf>`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class InspectFrameHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
        if (frame.readableBytes() < 1) {
            ctx.close();
            return;
        }

        int messageType = frame.getUnsignedByte(frame.readerIndex());
        // Fast processing, do not keep frame after callback.
        recordMetric(messageType);
    }

    private void recordMetric(int type) {
        // Demo: lightweight counter update, no blocking I/O.
    }
}
```

When a `ByteBuf` with `refCnt() == 1` enters the handler, after the callback Netty releases that reference to 0 (if no extra references exist). There is no need to call `frame.release()` inside `channelRead0()`.

### 4.2. Using String or non-reference-counted POJOs

```java
public final class CommandHandler
        extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String cmd) {
        ctx.writeAndFlush("OK:" + cmd + "\n");
    }
}
```

`String` does not implement `ReferenceCounted`, so `ReferenceCountUtil.release(String)` is effectively a no-op. The auto-release mechanism **is still invoked in terms of control flow**, yet there is no referenced memory region to decrement.

If a `Request` POJO holds a `ByteBuf` inside yet **does not implement `ReferenceCounted` or an appropriate cleanup contract**, `ReferenceCountUtil.release(request)` will not automatically walk every field to release buffers. This is an easy place to leak when converting `ByteBuf` into a domain object containing raw buffers.

### 4.3. Inbound message type must match

Codecs in the pipeline determine the Java type delivered to the handler.

| What does pipeline emit? | Handler picks type | Is `channelRead0` called? |
| --- | --- | --- |
| `StringDecoder` → `String` | `SimpleChannelInboundHandler<String>` | Yes. |
| TCP frame decoder → `ByteBuf` | `SimpleChannelInboundHandler<ByteBuf>` | Yes. |
| TCP frame decoder → `ByteBuf` | `SimpleChannelInboundHandler<String>` | No; forwards ByteBuf. |
| `HttpObjectAggregator` → `FullHttpRequest` | `SimpleChannelInboundHandler<FullHttpRequest>` | Yes. |
| UDP transport → `DatagramPacket` | `SimpleChannelInboundHandler<DatagramPacket>` | Yes. |
| WebSocket codec → `TextWebSocketFrame` | `SimpleChannelInboundHandler<TextWebSocketFrame>` | Yes. |
| Binary WebSocket frame | `SimpleChannelInboundHandler<TextWebSocketFrame>` | No; forwards. |

Type filtering is **independent** of reference counting. `SimpleChannelInboundHandler<String>` does not automatically decode a `ByteBuf` into a `String`. To handle TCP text, a framing decoder and `StringDecoder` must precede it.

## 5. Forwarding an accepted message: retain before forwarding

### 5.1. Anti-pattern: forward and let input auto-release

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg); // WRONG when autoRelease=true.
}
```

Because `msg` **matched the type**, the base class will still release it after `channelRead0`. The next handler can end up reading a buffer with `refCnt==0`, especially when running on another executor or processing later. Even if the downstream callback executes immediately on the same thread, the ownership rule is broken: the downstream consumer may have already released the buffer, making the upstream handler's auto-release a **double-release**.

### 5.2. Correct forwarding: retain a reference for downstream

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg.retain());
}
```

At normal execution moments:

| Operation | Illustrative reference count | Who owns? |
| --- | ---: | --- |
| Input enters handler | 1 | Current handler / inbound pipeline. |
| `msg.retain()` | 2 | 1 inbound reference, 1 for downstream. |
| `ctx.fireChannelRead(...)` | 2 until consumer releases | One reference transferred to downstream. |
| Downstream releases (order can be before/after) | Decrements 1 | Downstream finishes ownership. |
| `SimpleChannelInboundHandler` auto-releases input | Decrements 1 | Original reference released. |
| After both complete | 0 | No remaining usage rights. |

The release order between downstream and the current callback **is not always fixed**, especially when handlers are placed on different executors. The invariant to preserve is **each party owns exactly one reference**.

### 5.3. What about type-mismatched messages?

Suppose:

```java
new SimpleChannelInboundHandler<String>() {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String text) {
        // Only accepts String.
    }
}
```

If it receives a `ByteBuf`, Netty automatically forwards that message via `ctx.fireChannelRead(msg)` **without auto-releasing** in this handler. In that case:

- **No need** to retain just to fix automatic forwarding of mismatched messages.
- A downstream handler is responsible for consuming/releasing or forwarding further.
- Never assume "handler didn't run" means the socket received no data: the message may still be a `ByteBuf` while the handler selected `String`.

## 6. Echoing inbound ByteBuf to outbound: keep a separate reference

### 6.1. Correct approach in SimpleChannelInboundHandler<ByteBuf>

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ByteBufEchoHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
        ctx.writeAndFlush(input.retain())
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
```

`SimpleChannelInboundHandler` auto-releases the **original inbound reference**. The outbound path has received an additional reference and will free it per contract once written or failed.

Do not call `input.release()` again in the default callback. Also do not release the outbound buffer directly in a write listener because the pipeline owns it; listeners are for recording success/failure, closing connections, or applying error policies.

### 6.2. Alternative: copy into an independent buffer

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
    ByteBuf response = input.copy(); // Separate refCnt, independent data.
    ctx.writeAndFlush(response)
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    // Input still auto-releases; response belongs to outbound.
}
```

Advantage: sender and receiver do not share memory; avoids side effects if either side mutates the payload. Disadvantage: extra CPU/memory cost. For small payloads, copying can be simpler with clearer ownership; for large payloads, evaluate cost and benchmark.

### 6.3. Outbound codecs must still be on the right path

If the application uses length-prefixed TCP, echoing a `ByteBuf` payload directly only works if the outbound path adds the matching length header. Example pipeline:

```text
HEAD
  LengthFieldBasedFrameDecoder       inbound
  LengthFieldPrepender               outbound
  ByteBufEchoHandler                 inbound
TAIL
```

With `ctx.writeAndFlush(input.retain())` at the echo handler, outbound flows **backward toward HEAD** through `LengthFieldPrepender`. If the prepender were placed **toward TAIL** relative to the context, `ctx.writeAndFlush` could bypass it. The difference between `ctx.write` and `channel.write` is **where outbound traversal starts**, not release semantics.

With TLS, `SslHandler` must lie on the mandatory outbound path; a buffer with valid ownership that is written **bypassing TLS** is still an architectural bug and security risk.

## 7. Disabling autoRelease: using super(false) responsibly

### 7.1. Constructor with autoRelease option

You can intentionally stop the base class from releasing input:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ManualReleaseHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    public ManualReleaseHandler() {
        super(false); // Disable autoRelease for accepted messages.
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        try {
            // Read only inside callback, do not forward buffer.
            int value = msg.readUnsignedByte();
            // Process value.
        } finally {
            msg.release(); // Ownership belongs to this handler.
        }
    }
}
```

This is a **valid pattern** when wanting full control over releasing, yet never use `super(false)` to "patch" a ref-count bug you don't fully understand. When auto-release is disabled, the handler must decide release paths for **every branch**, including:

- Normal success.
- Parse/validation exceptions.
- Early returns.
- Executor offload success or rejection.
- Timeouts, cancellations, channel closure.
- Cases where ownership was transferred downstream/outbound.

### 7.2. With super(false), forwarding can transfer ownership without retaining

Example specialized handler with `autoRelease=false`, no longer auto-releasing inbound after callback:

```java
public final class ForwardWithoutAutoRelease
        extends SimpleChannelInboundHandler<ByteBuf> {
    public ForwardWithoutAutoRelease() {
        super(false);
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Ownership transfers to next handler.
        // Neither self-release nor mandatory extra retain.
        ctx.fireChannelRead(msg);
    }
}
```

Because there is no auto-release after the callback, the initial reference can be **transferred intact** to downstream. The receiving consumer must release or forward properly.

Watch out: if code simultaneously calls `msg.retain()` to forward and never releases the original reference under `false`, one reference **leaks**. You cannot apply a blanket rule "always retain on forward" while ignoring the `autoRelease` setting.

### 7.3. Matrix for the four core cases

| Handler | Action | What to do? |
| --- | --- | --- |
| AutoRelease **true**, consume | Read inside `channelRead0` and finish. | Do not release manually. |
| AutoRelease **true**, forward/echo same object | Pass message to another consumer. | `retain()` for consumer; auto-release original reference. |
| AutoRelease **false**, consume | Do not pass message anywhere. | `try/finally { msg.release(); }`. |
| AutoRelease **false**, transfer ownership outright | `fireChannelRead(msg)` or `writeAndFlush(msg)`. | Do not release transferred reference again. |

This is the "**one owner per reference**" model, not an unconditional rule that every `writeAndFlush` always needs `retain`.

## 8. Comparison with ChannelInboundHandlerAdapter: ownership differences

`ChannelInboundHandlerAdapter` receives `Object msg` via `channelRead()`. When overridden to **consume** a message, it **does not auto-release** for the application.

### 8.1. Consuming and discarding a message properly

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class DropHandler extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            // Demo policy: actively drop message, do not forward.
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }
}
```

If release is omitted, `ByteBuf` or `ByteBufHolder` can leak. If the message is just a `String`, `ReferenceCountUtil.release(String)` does nothing.

### 8.2. Forwarding without self-releasing

```java
public final class PassThroughHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        ctx.fireChannelRead(msg); // Transfer ownership downstream.
    }
}
```

**Do not** call `ReferenceCountUtil.release(msg)` after `ctx.fireChannelRead(msg)` when transferring the original reference. A downstream consumer could read the buffer after it is freed or release it itself, causing a double-release.

### 8.3. Comparison table

| Criterion | `SimpleChannelInboundHandler<I>` | `ChannelInboundHandlerAdapter` |
| --- | --- | --- |
| Generic message filtering | Yes, via `acceptInboundMessage`. | Does not auto-filter by generic. |
| Main processing callback | `channelRead0(ctx, I msg)`. | `channelRead(ctx, Object msg)`. |
| Non-matching message | Auto-forwarded, not auto-released by this handler. | Handler decides; adapter forwards by default. |
| Matching and handled message | Auto-released by default (true). | If consumed when overridden, must release. |
| Forwarding accepted ByteBuf | Needs retain if auto-release remains on. | Forwarding original ownership usually needs no retain. |
| Best suited for | Final consumer of a single message type; concise code. | General observers/filters, multi-type handling, custom ownership. |

Choose the class based on **ownership contract**, not just fewer lines of code.

## 9. Wrapper messages are also reference-counted

Not only `ByteBuf` has a ref count. Many messages wrap a `ByteBuf` inside a holder, such as:

- `DatagramPacket`: UDP packet with `content()` and sender/recipient addresses.
- `FullHttpRequest` / `FullHttpResponse`: HTTP messages with a `ByteBuf` body.
- `TextWebSocketFrame` / `BinaryWebSocketFrame`: WebSocket frames carrying a `ByteBuf`.
- Classes implementing `ByteBufHolder` and `ReferenceCounted` per Netty's contract.

**Releasing the wrapper** is normally the right way to free content per the wrapper's ownership. Do not release the wrapper and also release `wrapper.content()` as two independent references unless an extra reference was retained.

### 9.1. UDP handler: new response, do not keep input past callback

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;
import java.nio.charset.StandardCharsets;

public final class UdpReplyHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {

        // Read input while still inside callback.
        String command = packet.content().toString(StandardCharsets.UTF_8);

        ByteBuf reply = ctx.alloc().buffer();
        reply.writeCharSequence("ACK:" + command, StandardCharsets.UTF_8);

        // New response buffer, ownership transfers to outbound.
        ctx.writeAndFlush(new DatagramPacket(reply, packet.sender()));

        // Input DatagramPacket auto-releases per default handler.
    }
}
```

UDP preserves datagram boundaries and has no TCP stream framing, yet still suffers packet loss/out-of-order delivery and lacks reliable TCP flow control. A successful `writeAndFlush` does not prove the peer received the ACK.

### 9.2. HTTP FullHttpRequest: body does not live forever

With an appropriate `HttpServerCodec` and `HttpObjectAggregator(maxContentLength)` pipeline, a handler can receive `FullHttpRequest`:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.FullHttpRequest;

public final class HttpSizeHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, FullHttpRequest request) {
        int bytes = request.content().readableBytes();
        // Parse/validate while request is alive.
        // For async work, copy/retain content before callback ends.
    }
}
```

After the callback, `FullHttpRequest` auto-release can invalidate `request.content()`. Never stash `request.content()` in a field for later use. If the application wants to stream large bodies, do not use an unbounded aggregator; instead consume `HttpContent` chunks with explicit ownership and size limits.

### 9.3. WebSocketFrame: similar yet has protocol semantics

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

public final class TextFrameHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {
        ctx.writeAndFlush(
            new TextWebSocketFrame("ECHO:" + frame.text()));
        // Input frame auto-releases; new outbound frame belongs to pipeline.
    }
}
```

A handler receiving `TextWebSocketFrame` does not automatically handle `BinaryWebSocketFrame` or control frames. **Non-matching** messages are forwarded rather than released by this handler; the pipeline needs proper handling paths for them. Do not send back `frame` itself without accounting for reference counts and protocol rules.

## 10. Async offload: input lifetime extends beyond channelRead0

### 10.1. Wrong: capturing ByteBuf in a Java variable and using it in a worker

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workers.execute(() -> useBytes(msg)); // WRONG: input may auto-release.
}
```

The worker may start after the callback has finished. By then the input's `refCnt` may already be 0; calling `msg.getByte()`, `readBytes()`, or `toString()` is unsafe.

### 10.2. Option 1: copy to byte[] with independent lifetime

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    final byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot);

    try {
        workers.execute(() -> {
            // Process independent heap data; do not keep msg past callback.
            blockingService(snapshot);
        });
    } catch (java.util.concurrent.RejectedExecutionException overloaded) {
        // Illustrative overload policy: close Channel.
        ctx.close();
    }
    // Base class auto-releases msg whether submission succeeded or failed.
}
```

Here `workers` is a **bounded** executor and `blockingService(byte[])` is an application-provided function. Production code needs worker exception handling, timeouts, and cleanup. Payload size quotas must be enforced **before copying**; copying huge requests onto the heap can trigger OOM even without leaking direct memory.

### 10.3. Option 2: retain/retainedDuplicate and release in finally

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    // View retains an extra reference and has its own reader/writer indices.
    final ByteBuf owned = msg.retainedDuplicate();

    try {
        workers.execute(() -> {
            try {
                processReadOnly(owned);
            } finally {
                owned.release(); // Worker finishes ownership.
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        owned.release(); // Task did not accept, ownership remains with caller.
        ctx.close();
    }
    // Base class still auto-releases original input.
}
```

Critical condition: the task must not both release inside the worker and be released again by a timeout/cancel branch. If task cancellation and result callbacks can race, design explicit state/ownership so release happens **exactly once**.

`retainedDuplicate()` shares backing memory; it does not make data immutable or automatically thread-safe. Do not let another thread mutate memory while the worker reads. If independent immutable data is needed, copy.

### 10.4. What if the worker also has to send a response?

Inside the worker, compute a logical result, then dispatch back to the context's executor to update per-channel state:

```java
workers.execute(() -> {
    String result = blockingLookup(snapshot);
    try {
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) return;
            ctx.writeAndFlush(result + "\n");
        });
    } catch (java.util.concurrent.RejectedExecutionException shuttingDown) {
        // EventLoop may be shutting down.
    }
});
```

This is just a **snippet**: `snapshot` was copied earlier, an outbound `StringEncoder` must be in the pipeline, `blockingLookup` needs timeout/error handling, and the worker executor must be bounded. Never call `Future.get()/join()` to wait for a worker on the EventLoop. When requests have deadlines, late results arriving after channel closure should be discarded rather than holding onto `ByteBuf`s or sessions indefinitely.

## 11. View buffers, slice, duplicate, and release rules

### 11.1. Easily confused cases

| Operation | Copies bytes? | Adds reference? | Meaning |
| --- | --- | --- | --- |
| `ByteBuf b = a` | No. | No. | Two variables reference the same object. |
| `a.slice()` | No. | No. | View sharing memory and reference with parent. |
| `a.duplicate()` | No. | No. | Separate view/indices, does not extend lifetime. |
| `a.retainedSlice()` | No. | Yes. | View with additional reference ownership. |
| `a.retainedDuplicate()` | No. | Yes. | Duplicate view, retained to extend lifetime. |
| `a.copy()` | Yes. | Copy has its own ownership. | Costs CPU/memory, yet shares no backing bytes. |
| `a.retain()` | No. | Yes. | Same memory region is retained further. |

An example:

```java
ByteBuf original = Unpooled.copiedBuffer(
    "hello", java.nio.charset.StandardCharsets.UTF_8);
ByteBuf view = original.retainedSlice(1, 3); // "ell"

try {
    original.release(); // Decrement one reference.
    // view stays alive because retainedSlice added a reference.
    String text = view.toString(java.nio.charset.StandardCharsets.UTF_8);
    assert "ell".equals(text);
} finally {
    view.release();
}
```

Do not use a plain `slice()` after `original` has been released to 0. Regardless of the view, code must explicitly track **who is obligated to release the final reference**.

### 11.2. Decoder passing a retained slice to the next handler

In a frame-splitting `ByteToMessageDecoder`:

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {
    if (in.readableBytes() < 4) return;

    int length = in.getInt(in.readerIndex());
    if (length < 0 || length > MAX_FRAME) {
        throw new CorruptedFrameException("bad length");
    }

    if (in.readableBytes() - 4 < length) return;

    in.skipBytes(4);
    out.add(in.readRetainedSlice(length)); // Ownership sent downstream.
}
```

The snippet assumes `MAX_FRAME` is defined, the length prefix is 4 bytes, and the decoder is installed in the pipeline. `ByteToMessageDecoder` manages cumulation; `readRetainedSlice()` retains an extra reference so the frame remains valid after the decoder forwards and reuses/frees the input cumulation.

If downstream is a default `SimpleChannelInboundHandler<ByteBuf>`, it will auto-release the frame after processing. If downstream wants to keep the frame asynchronously, it needs its own copy/retain and release.

### 11.3. Don't retain "just in case" without a release plan

Suppose every inbound frame gets an extra `retain()` without anyone releasing the added reference. At 50,000 frames/s, the memory leak grows with frame rate and size, rapidly exhausting direct memory. Increasing heap or watermarks will not fix the leak's root cause.

Keeping buffers long term while waiting for application ACKs is also risky: `ChannelFuture` write success is not proof the peer read/committed. When retries are needed, it is usually safer to store **bounded metadata/payloads** (such as an immutable `byte[]` or domain object) and re-encode, rather than holding direct `ByteBuf`s indefinitely.

## 12. Error handling, close, and final ownership

### 12.1. When channelRead0 throws an exception

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    if (msg.readableBytes() > 8192) {
        throw new IllegalArgumentException("frame too large");
    }
    // Do not release manually in an autoRelease=true callback.
}
```

Even if the callback throws an exception, the base handler still releases the accepted input through its `finally` path. The exception propagates through the pipeline/handler mechanism, and the error-closing or response policy belongs to the application. **Do not manually release and then throw** while `autoRelease` is enabled: that is a double-release bug.

### 12.2. Rejected async task

When offloading with `retainedDuplicate()`:

- If the executor **accepts** the task, the worker is responsible for releasing in `finally`.
- If the executor **rejects before accepting** the task, the caller must release the retained reference.
- If the task was accepted yet cancelled before execution, the cancellation policy must ensure cleanup of the reference transferred to the task; avoid a branch where "nobody runs `finally`."
- If a request times out while the worker is still running, do not release a buffer currently in use by the worker unless ownership was transferred via a safe state machine.

**Never** call `release()` concurrently from two branches both assuming they are the owner.

### 12.3. Closing a Channel does not automatically clear all business resources

When a TCP child channel closes:

- Netty handles pending I/O and internal buffers per contract.
- The application must still clean up session state, timers, worker tasks, request maps, and separately retained/copied references.
- Worker callbacks may arrive after `channelInactive`; do not unconditionally send new replies and do not retain closed state.
- A `ChannelFuture` from `writeAndFlush()` succeeding **does not** prove the peer received or processed the message.

Use idempotent cleanup: the same request can time out, be closed, and finish its task almost simultaneously. Releasing/completing a promise must be coordinated so it executes the exact right number of times.

## 13. Testing with EmbeddedChannel: verify refCnt instead of guessing

`EmbeddedChannel` runs a pipeline in memory, ideal for verifying **typed acceptance, auto-release, forwarding, and outbound ownership**. It does not replicate real kernel sockets, real TLS handshakes, UDP loss, or NIC backpressure, so combine it with integration tests when needed.

The following examples illustrate JUnit 5 and Netty 4.1.x. Each test class is standalone or has imports as indicated; every buffer retrieved from `readInbound()/readOutbound()` must be released once the test owns it.

### 13.1. Test 1 — handled ByteBuf input is auto-released

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class AutoReleaseTest {
    @Test
    void acceptedByteBufIsReleasedAfterCallback() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    assertEquals(3, msg.readableBytes());
                    assertEquals(1, msg.refCnt());
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(new byte[] {1, 2, 3});
        try {
            ch.writeInbound(input);
            assertNull(ch.readInbound());  // Handler consumed it.
            assertEquals(0, input.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

The test proves the reference count after the callback without needing GC or waiting for the leak detector. Do not call `input.release()` again once `refCnt()==0`.

### 13.2. Test 2 — mismatched type is forwarded, not auto-released

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class TypeMismatchForwardTest {
    @Test
    void nonmatchingByteBufPassesThroughStringHandler() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String msg) {
                    fail("ByteBuf must not be accepted as String");
                }
            }
        );

        ByteBuf original = Unpooled.wrappedBuffer(new byte[] {7, 8});
        try {
            ch.writeInbound(original);
            ByteBuf forwarded = ch.readInbound();
            assertSame(original, forwarded);
            assertEquals(1, forwarded.refCnt());
            forwarded.release();    // Test took ownership.
            assertEquals(0, original.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

If the first handler had auto-released the non-matching input, `forwarded.refCnt()` would no longer be 1. That **does not** happen with `SimpleChannelInboundHandler<String>`'s default behavior.

### 13.3. Test 3 — retain before forwarding to the next handler

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RetainedForwardTest {
    @Test
    void bothAcceptedHandlersReleaseOneReference() {
        AtomicInteger calls = new AtomicInteger();

        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    // Retain a separate reference for the next handler.
                    ctx.fireChannelRead(msg.retain());
                }
            },
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    calls.incrementAndGet();
                    assertEquals(2, msg.readableBytes());
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(new byte[] {1, 2});
        try {
            ch.writeInbound(input);
            assertEquals(1, calls.get());
            assertEquals(0, input.refCnt());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Both handlers auto-release accepted input. The first handler retained so the next stage owns a separate reference, leaving `refCnt==0` after both callbacks finish. Do not write bad tests intentionally forwarding without retain to provoke double-release outside controlled diagnostic tests.

### 13.4. Test 4 — outbound echo via retain, then test releases

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OutboundRetainTest {
    @Test
    void echoTransfersOneReferenceToOutbound() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    ctx.writeAndFlush(msg.retain());
                }
            }
        );

        ByteBuf original = Unpooled.copiedBuffer(
            "ping", StandardCharsets.UTF_8);
        try {
            ch.writeInbound(original);
            ByteBuf outbound = ch.readOutbound();
            assertNotNull(outbound);
            try {
                assertEquals("ping",
                    outbound.toString(StandardCharsets.UTF_8));
                assertEquals(1, outbound.refCnt());
            } finally {
                outbound.release(); // Test receives outbound ownership.
            }
            assertEquals(0, original.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test uses `EmbeddedChannel` without a TCP socket, so outbound can be the original `ByteBuf` itself. The result verifies reference-count rules of the test pipeline.

### 13.5. Test 5 — disabling autoRelease requires manual release

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ManualReleaseTest {
    @Test
    void autoReleaseFalseRequiresApplicationCleanup() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>(false) {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    try {
                        assertEquals(1, msg.readableBytes());
                    } finally {
                        msg.release();
                    }
                }
            }
        );

        ByteBuf original = Unpooled.wrappedBuffer(new byte[] {9});
        try {
            ch.writeInbound(original);
            assertEquals(0, original.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

With `super(false)` or constructor `(false)`, the base handler **does not release** accepted messages, so the test passes with `refCnt=0` only because application code released it.

### 13.6. Test 6 — DatagramPacket wrapper is auto-released

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.socket.DatagramPacket;
import java.net.InetSocketAddress;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DatagramAutoReleaseTest {
    @Test
    void acceptedDatagramPacketReleasesItsContent() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<DatagramPacket>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, DatagramPacket packet) {
                    assertEquals(4, packet.content().readableBytes());
                }
            }
        );

        ByteBuf body = Unpooled.wrappedBuffer(
            new byte[] {1, 2, 3, 4});
        DatagramPacket packet = new DatagramPacket(
            body, new InetSocketAddress("127.0.0.1", 9000));

        try {
            ch.writeInbound(packet);
            assertEquals(0, packet.refCnt());
            assertEquals(0, body.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

The test simulates an inbound packet through the pipeline without sending real UDP. It demonstrates releasing the received wrapper; to verify peer behavior, OS sockets, and packet loss, a separate UDP integration test is required.

### 13.7. Additional test checklist

| Test case | Expected result |
| --- | --- |
| `channelRead0` throws exception | Accepted input still auto-releases (via finally path). |
| Handler filtering `String` receives `ByteBuf` | Does not invoke `channelRead0(String)`; `ByteBuf` forwards cleanly. |
| Forward accepted input without retain in test environment | Reproduces ownership violation/double-release to understand root cause. |
| Offload task rejected by executor | Newly retained reference is released by submitter. |
| Async task holds `retainedDuplicate` then completes | Worker releases last, no leak. |
| Async task cancelled before running | State cleanup releases exactly once. |
| `FullHttpRequest` with body | Auto-releasing wrapper ends content lifetime if unretained. |
| Outbound encoder fails or Channel closes early | Promise fails, buffer is not double-released. |
| Slow-reading client | Pending outbound is bounded and producer reacts to backpressure. |
| TCP decoder receives fragmented frame | Does not keep refs past lifetime or emit incomplete frames. |

## 14. Detecting leaks and double-releases in operations

### 14.1. Two bug classes have different symptoms

**Use-after-release / double-release** usually surfaces early via:

- `IllegalReferenceCountException` when accessing a buffer with `refCnt==0`.
- Stack traces at the second `release()` or at a read/write operation.
- Intermittent errors when an asynchronous callback runs after the handler auto-releases.

**Memory leaks** can remain silent longer:

- Direct memory/RSS climbs despite stable traffic and connection counts.
- Allocator pooled buffers are not reused as expected.
- JVM hits out-of-direct-memory errors, GC pressure, or throughput degradation.
- Netty leak detector reports reference-counted objects were not properly released.

However, not every increase in direct memory is a leak: a pooled allocator can **retain memory regions for reuse**, outbound queues can build up due to slow-reading peers, and some buffers are validly owned by in-flight requests. You must inspect metrics, queues, lifetimes, and ownership stacks together.

### 14.2. ResourceLeakDetector

Netty includes `ResourceLeakDetector` to help detect reference-counted objects forgotten without release. Levels such as `SIMPLE`, `ADVANCED`, and `PARANOID` have varying monitoring costs. You can raise detection levels in test environments to investigate; **do not enable the costliest level across all of production by default** without measuring overhead.

The leak detector relies on GC observation and level-dependent sampling, so **it is not a deterministic check** for every test case. In unit tests, explicitly assert `refCnt()` before/after callbacks; use the leak detector for extra visibility when needed.

### 14.3. Why isn't safeRelease a "universal cure"?

`ReferenceCountUtil.safeRelease(msg)` is designed to attempt release without throwing errors to callers in certain cases, yet **it does not turn wrong ownership into right ownership**. If code releases twice, hiding exceptions makes root causes harder to find. Use this tool only when a cleanup policy genuinely needs it and you understand the consequences, not by scattering it everywhere instead of determining who owns the buffer.

### 14.4. Checklist when encountering IllegalReferenceCountException

1. Identify **which handler** received the message and whether its Java type matches `I`.
2. Check if `SimpleChannelInboundHandler` uses `autoRelease=true` or `super(false)`.
3. Was the message **consumed, forwarded, or written outbound**?
4. If forwarding accepted input, did you call `retain()` or transfer ownership cleanly with `autoRelease=false`?
5. If using a worker/timer, is the input still alive when the task runs?
6. Did anyone call `release()` in the callback even though the base handler auto-releases?
7. Did a `slice()/duplicate()` view outlive its parent without retaining?
8. Did an outbound encoder/handler drop a message while forgetting to release/fail the promise?
9. Are timeout and close racing to clean up the same reference?
10. Reproduce with `EmbeddedChannel` and assert `refCnt()` at every ownership-handoff boundary.

## 15. Backpressure, EventLoop, and lifecycle: autoRelease does not solve everything

### 15.1. Auto-releasing input is not a system memory limit

Suppose a handler auto-releases `ByteBuf` right after reading, yet every request copies 1 MiB into `byte[]` and pushes it onto an unbounded queue. Even without leaking inbound direct buffers, heap can still grow with the backlog. Therefore, combine:

- Frame/message size caps and request ingestion rate limits.
- Bounded business executors/queues for blocking APIs.
- Global and per-client in-flight request limits.
- Outbound `WriteBufferWaterMark`, `isWritable()`, and `channelWritabilityChanged()`.
- Deadlines, timeouts, and cleanup on `channelInactive`.
- Metrics for direct memory, heap, queue depth, p99 latency, and error/rejection rates.

```mermaid
flowchart LR
    A["TCP/UDP inbound"] --> B["Decoder / frame limit"]
    B --> C["SimpleChannelInboundHandler"]
    C --> D["Consume + autoRelease input"]
    C --> E["Optional copy/retain for async"]
    E --> F["Bounded executor / in-flight"]
    F --> G["Outbound write / ChannelPromise"]
    G --> H["Watermark and slow-consumer policy"]
    H --> I["Socket"]
    F -. "timeout/close/cancel" .-> J["Cleanup ownership and pending state"]
```

### 15.2. Do not hold the EventLoop waiting for references "to be released"

One `EventLoop` typically serves many `Channel`s. Never use `Thread.sleep()`, `Future.get()`, or `ChannelFuture.sync()` inside `channelRead0` to "wait for the worker to finish before releasing" or wait for `isWritable()==true`. Blocking delays I/O and timers for other connections.

If a brief delay is needed, use `ctx.executor().schedule()`; if blocking work is needed, offload to a bounded executor; if observing write completion, use `ChannelFuture.addListener()`. None of those mechanisms replace the reference-count contract: any buffer still held by the application must be released at the proper time.

### 15.3. TLS security and protocol framing

When the pipeline contains `SslHandler`, TCP bytes are decrypted before reaching protocol decoders. `SimpleChannelInboundHandler<ByteBuf>` can receive plaintext frames after the decoder; that input remains reference-counted and requires normal ownership management.

A successful TLS handshake **does not** alter the handler's default auto-release. Writing responses via `ctx.writeAndFlush` must pass through the proper outbound encoders and `SslHandler`, avoiding pipeline bypasses. And as with plain TCP, `ChannelFuture` write success does not mean the peer parsed or committed business work.

### 15.4. Following proper shutdown lifecycles

During graceful shutdown:

1. Stop accepting new requests and limit new work.
2. Allow in-flight requests to drain within a deadline.
3. Cancel pending timeouts and complete/fail request promises exactly once.
4. Ensure every `ByteBuf` retained for workers/retries has a cleanup path.
5. Close Channels and await close futures from an appropriate thread.
6. Shut down business executors and `EventLoopGroup` without blocking I/O threads.

Closing a Channel does not replace cleaning up a `ByteBuf` retained by the application in an independent queue.

## 16. Exercises and self-check questions

### 16.1. Exercise A — draw the reference count diagram

With `SimpleChannelInboundHandler<ByteBuf>` having `autoRelease=true` and an initial input `refCnt=1`, predict the ref count in three cases:

- Read contents only and return.
- Call `ctx.fireChannelRead(msg.retain())` to a receiving handler that releases.
- Call `ctx.writeAndFlush(msg.retain())` to outbound and the final consumer releases.

**Answer:** after all consumers finish, the corresponding `refCnt` must return to 0 in all three cases. Specifically in the latter two cases, the retained reference must belong to the new consumer; the initial handler must not release redundantly.

### 16.2. Exercise B — changing autoRelease

Create a handler using `super(false)`. Write two variants:

1. Consume input and release in `finally`.
2. Forward input intact to the next handler without releasing manually.

Use `EmbeddedChannel` to verify ref count returns to 0 after the final consumer. Try intentionally adding `retain()` in the forward variant without a matching release, observe the abnormally rising ref count, and explain the memory leak.

### 16.3. Exercise C — TCP, UDP, HTTP/WebSocket

Design four pipelines with handlers typed as:

- `ByteBuf` after a length-prefixed TCP frame decoder.
- `DatagramPacket` on a UDP channel.
- `FullHttpRequest` after an HTTP aggregator.
- `TextWebSocketFrame` after a WebSocket codec.

For each type, state **which input object is auto-released**, whether it has reference-counted content, how to build an independent response, and where to retain/copy when offloading. Distinguish forwarding mismatched message types from accepted messages.

### 16.4. Exercise D — async and overload

Given a handler receiving `ByteBuf` and performing synchronous I/O via a bounded worker pool. Try:

1. No retain/copy and reading the buffer on the worker → broken case.
2. Copying to `byte[]` → no need to keep inbound buffer.
3. Retained duplicate → worker releases in `finally`.
4. Executor reject/timeout/channel close → determine ownership and clean up exactly once.

Measure worker queue, direct memory, throughput, and p99. Never intentionally induce memory leaks in production.

### 16.5. Self-check questions

1. In what case does `SimpleChannelInboundHandler<I>` auto-release input by default?
2. When `acceptInboundMessage(msg)==false`, is the message released by that handler?
3. Why doesn't `SimpleChannelInboundHandler<String>` receiving a `ByteBuf` automatically decode it into a `String`?
4. With `SimpleChannelInboundHandler<ByteBuf>`, when should you call `ctx.writeAndFlush(msg.retain())`?
5. Why is `ctx.fireChannelRead(msg)` inside `channelRead0` with `autoRelease=true` an ownership bug?
6. With `super(false)`, how do you forward the original reference without leaking?
7. If `ChannelInboundHandlerAdapter` consumes a `ByteBuf`, who must release it?
8. Why is `ReferenceCountUtil.release(String)` not equivalent to freeing a direct buffer?
9. When releasing a `DatagramPacket`, why shouldn't you also release `packet.content()`?
10. Is `FullHttpRequest.content()` valid to read in a worker after the callback without retaining/copying?
11. How does `slice()` differ from `retainedSlice()` in lifetime retention?
12. Why doesn't assigning `ByteBuf b = a` increment the ref count?
13. What must happen to the new reference when an executor rejects a task?
14. Does a successful write `ChannelFuture` confirm the peer finished processing the response?
15. Why do Netty's leak detector and asserting `refCnt()` in unit tests serve two different purposes?
16. Does `autoRelease` automatically bound business executor queues or outbound pending bytes?
17. When a timeout and channel close race against worker completion, what must be guaranteed about releasing?
18. If a handler receives a `WebSocketFrame` of a non-matching subtype, where does the input go?
19. Why does `ctx.writeAndFlush()` still require proper encoder/TLS ordering even when reference counts are correct?
20. When designing graceful shutdown, which resources outside Netty's outbound buffer still require cleanup?

**Conclusion:** `SimpleChannelInboundHandler<I>` makes typed message handling concise, yet comes with a strict rule: **type-matching messages normally auto-release after `channelRead0`; non-matching messages are forwarded without auto-releasing at that handler**. If you need to pass the input itself to downstream, outbound, or a worker, **transfer ownership explicitly** via retain/copy or configure `autoRelease=false` with thorough cleanup. Combine `EmbeddedChannel`, backpressure, timeouts, and non-blocking EventLoop handling so reference management is both accurate in unit tests and resilient under real load.
