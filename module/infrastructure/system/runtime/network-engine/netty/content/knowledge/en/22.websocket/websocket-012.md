# Reference Counting Management for WebSocketFrame in Netty

## 1. Why Does WebSocketFrame Require Reference Counting Management?

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, we build asynchronous clients/servers with Netty, combining `EventLoop`, `Channel`, `ChannelPipeline`, codecs, and TCP/UDP transports. When switching to WebSocket, data is no longer handled directly as raw byte streams: Netty decodes frames per protocol and passes objects like `TextWebSocketFrame`, `BinaryWebSocketFrame`, `PingWebSocketFrame`, and `PongWebSocketFrame` down the pipeline.

An easily overlooked detail: **`WebSocketFrame` is a reference-counted object** because it wraps a `ByteBuf`. Saving a frame for later processing, forwarding it incorrectly, or broadcasting the same frame to multiple clients can trigger two categories of bugs:

- **Memory leaks:** failing to release an owned reference, which is especially dangerous with pooled/direct memory when a server holds tens of thousands of WebSocket channels.
- **Use-after-free:** `IllegalReferenceCountException` or reading corrupted data because one component called `release()` on the frame while another still uses it.

For instance, a chat server receives a `TextWebSocketFrame` from client A and wants to broadcast it to B and C. If the handler receives the frame and releases it while also passing the exact same frame to two outbound writes, one client may hit an error or corrupt data. Conversely, if every forward calls `retain()` without matching `release()` calls, memory climbs steadily with every message.

**Objective:** identify who owns a reference at every processing boundary, distinguish `retain`/`release` from `copy`/`duplicate`, use handler auto-release properly, and verify frame lifecycles with `EmbeddedChannel`.

## 2. Object Model: WebSocketFrame, ByteBuf, and refCnt

In Netty 4.1, WebSocket frames extend `WebSocketFrame`; this class builds on `DefaultByteBufHolder` and implements `ReferenceCounted` via its content buffer.

```text
WebSocketFrame (ByteBufHolder / ReferenceCounted)
 ├─ TextWebSocketFrame
 ├─ BinaryWebSocketFrame
 ├─ ContinuationWebSocketFrame
 ├─ PingWebSocketFrame
 ├─ PongWebSocketFrame
 └─ CloseWebSocketFrame
          │
          └── content() → ByteBuf (has refCnt)
```

Key methods:

| API | Effect | When to use |
| --- | --- | --- |
| `frame.content()` | Returns the `ByteBuf` holding the frame payload | Reading/writing payload while the reference is still valid |
| `frame.refCnt()` | Inspects the buffer's reference count | Debugging and lifecycle testing |
| `frame.retain()` | Increments reference count by one; does not copy data | Need to keep access past when the current owner will `release` |
| `frame.release()` | Decrements reference count by one; may free memory at 0 | When done with the corresponding ownership |
| `frame.copy()` | Creates a frame with an independently copied payload | Need an isolated copy detached from the source |
| `frame.duplicate()` | Creates another view/frame sharing content, **does not increment refCnt** | Safe only when the source lifetime is guaranteed to remain valid |
| `frame.retainedDuplicate()` | Creates another view/frame sharing data **and increments refCnt** | Sending to multiple destinations without copying payloads |
| `frame.touch(hint)` | Records a memory-access trace hint if leak detector supports it | Investigating leaks in test environments |

**Distinguish the Java object from the payload memory:** two different frame objects can point to the same underlying memory; two views share that memory's reference count. `duplicate()` returns a new Java wrapper yet grants no extra memory ownership.

For a normal buffer, the lifecycle looks like:

```mermaid
flowchart LR
    A["Create WebSocketFrame<br/>refCnt = 1"] --> B["retain()<br/>refCnt = 2"]
    B --> C["release() owner A<br/>refCnt = 1"]
    C --> D["release() owner B<br/>refCnt = 0"]
    D --> E["Buffer no longer usable"]
```

Simple example:

```java
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

TextWebSocketFrame frame = new TextWebSocketFrame("xin chào");

System.out.println(frame.refCnt()); // Normally 1.
frame.retain();
System.out.println(frame.refCnt()); // 2

frame.release(); // 1: one valid ownership still remains.
System.out.println(frame.refCnt()); // 1

frame.release(); // 0: no further permission to access payload.
System.out.println(frame.refCnt()); // 0

// frame.text(); // WRONG: may throw IllegalReferenceCountException.
```

`release()` returns `true` when that call brings the reference count to 0; it returns `false` if other references remain. **Never call `release()` a second time just because the first call returned `false`**. Track ownership strictly by the number of references your code holds. Certain special buffers have different management behavior (e.g., empty buffers that are unreleasable); therefore do not deduce ownership solely by inspecting `refCnt()`.

## 3. Ownership Rules at Pipeline Boundaries

`ChannelPipeline` passes messages through multiple handlers. Netty cannot automatically know whether a handler stored a message for later use; handler code must obey one consistent rule: **every received reference must be handed off or released exactly once**.

| Situation | Current owner | Correct action |
| --- | --- | --- |
| Inbound handler receives frame and finishes synchronously | Receiving handler, per superclass policy | `release` when managing manually; let auto-release run with default `SimpleChannelInboundHandler` |
| Inbound handler forwards message unchanged downstream | Transfers ownership down pipeline | Call `ctx.fireChannelRead(msg)`; do not `release` when managing manually after handoff |
| Auto-releasing handler wants to forward the received frame | Handler auto-releases after callback | Call `ctx.fireChannelRead(frame.retain())` to hand a valid reference downstream |
| Need to use frame after auto-release callback returns | Requires new ownership | `retain()` before returning and `release()` when background work ends; or copy needed data |
| Created new frame to write outbound | Creating code owns frame until write | Call `writeAndFlush(frame)` to transfer ownership to Netty; do not `release` again just because write hasn't finished |
| Created frame but decided not to send | Creating code still owns it | `release()` on the skip branch |
| Broadcasting same payload to many channels | Each write needs its own reference | Use `retainedDuplicate()` or `copy()` per write; release the original template reference |

**Key point:** `writeAndFlush` returns a `ChannelFuture`, yet callers retain no `release` duty for the object handed to the pipeline. Even when the future fails, do not release again because Netty releases the message along the failed write path. Calling `release` after writing easily creates a double-release.

## 4. SimpleChannelInboundHandler: Convenient, Yet Auto-Releasing

`SimpleChannelInboundHandler<I>` defaults to `autoRelease = true`. After processing a frame **matching type `I`** in `channelRead0`, the superclass calls `ReferenceCountUtil.release(msg)`. Messages not matching type `I` are forwarded down the pipeline by the superclass.

### 4.1. Reading Only and Replying with a New Frame

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

public final class EchoTextHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            TextWebSocketFrame inbound) {

        // text() is called while inbound is still valid.
        String text = inbound.text();

        // Reply frame owns its own ByteBuf; ownership moves to write.
        ctx.writeAndFlush(new TextWebSocketFrame("Echo: " + text));

        // DO NOT call inbound.release(): superclass will auto-release.
    }
}
```

Once `channelRead0` finishes, if nothing incremented the reference count, `inbound.refCnt()` normally drops to 0. The `String` produced by `inbound.text()` is independent of the frame's memory and can safely outlive the callback. Do not retain `inbound.content()` or buffer views for other tasks without an explicit ownership strategy.

### 4.2. Forwarding a Type-Matched Frame

In the handler below, we handle text frames starting with `/local` locally and forward all remaining text frames to the next handler:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

public final class CommandGate
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {

        if (frame.text().startsWith("/local")) {
            ctx.writeAndFlush(new TextWebSocketFrame("Handled locally"));
            return; // Superclass releases original frame.
        }

        // Add one reference before superclass auto-releases.
        ctx.fireChannelRead(frame.retain());
    }
}
```

Step-by-step with an initial frame having `refCnt=1`: `retain()` raises the count to 2, the downstream handler receives one reference, and `SimpleChannelInboundHandler` decrements the count back to 1. The next handler is responsible for consuming or forwarding the remaining reference.

**Common mistake:**

```java
// WRONG inside SimpleChannelInboundHandler.channelRead0:
ctx.fireChannelRead(frame);
// Afterward superclass still auto-releases -> downstream may see refCnt = 0.
```

Likewise, **never** call `release()` inside `channelRead0` and then return to let the superclass release again. If you genuinely want to manage the entire lifecycle manually, pass `super(false)` and enforce explicit release rules, though most business handlers should keep the default to minimize risk.

## 5. ChannelInboundHandlerAdapter: Manual Forwarding or Release

`ChannelInboundHandlerAdapter` **does not auto-release** inbound messages. It fits handlers processing multiple message types, though it demands stricter ownership discipline:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

public final class ManualOwnershipHandler extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof TextWebSocketFrame) {
            TextWebSocketFrame textFrame = (TextWebSocketFrame) msg;
            try {
                // Consume frame here; do not forward original msg.
                String text = textFrame.text();
                ctx.writeAndFlush(new TextWebSocketFrame("OK: " + text));
            } finally {
                // Must release even if processing above throws an exception.
                textFrame.release();
            }
        } else {
            // Transfer ownership of unhandled message to downstream handler.
            ctx.fireChannelRead(msg);
            // DO NOT release msg after forwarding.
        }
    }
}
```

This pattern separates two clear paths: **if consumed, release; if forwarded, yield ownership**. Never both call `ctx.fireChannelRead(msg)` and `release(msg)` in the same branch without a separate `retain`.

For custom outbound encoding handlers (`MessageToMessageEncoder` or `MessageToByteEncoder`), the same discipline applies: understand the input auto-release behavior provided by the codec base class before retaining or forwarding messages. Never assume all handlers in a pipeline share identical auto-release rules.

## 6. Retaining Frames for Asynchronous Processing

Netty drives many connections on `EventLoop`s. A callback returns very quickly yet may schedule work to run later: queueing, timers, or thread pools. Inside `SimpleChannelInboundHandler`, the frame is auto-released right as the callback returns.

### 6.1. Preferred Approach: Extract Data into an Independent Object

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {

    String command = frame.text(); // Copy into a String.

    workerPool.execute(() -> {
        // Run business logic on worker thread without holding original ByteBuf.
        String result = handleCommand(command);

        ctx.executor().execute(() -> {
            if (ctx.channel().isActive()) {
                ctx.writeAndFlush(new TextWebSocketFrame(result));
            }
        });
    });

    // Inbound frame auto-releases normally.
}
```

This illustrates `workerPool` and `handleCommand` as existing application components. Real implementations must handle worker errors, executor task rejection, and channel closure between steps. The key benefit is that background work retains no reference to the inbound buffer.

For large binary payloads, copying can be expensive. If you must keep the `ByteBuf` itself for asynchronous processing, increment its reference count before returning:

### 6.2. Retain Before Scheduling, Release in finally

```java
import java.util.concurrent.RejectedExecutionException;

@Override
protected void channelRead0(
        ChannelHandlerContext ctx, TextWebSocketFrame frame) {

    frame.retain(); // Keep 1 extra reference for the deferred task.
    try {
        ctx.executor().execute(() -> {
            try {
                // Runs on EventLoop; do only brief, non-blocking work.
                String text = frame.text();
                if (ctx.channel().isActive()) {
                    ctx.writeAndFlush(new TextWebSocketFrame("Received: " + text));
                }
            } finally {
                frame.release(); // Return the task's reference.
            }
        });
    } catch (RejectedExecutionException rejected) {
        frame.release(); // Task was rejected; nobody else will release it.
        throw rejected;
    }

    // Upon return, SimpleChannelInboundHandler auto-releases the initial reference.
}
```

In this example, `execute()` only schedules short work onto the `EventLoop`; **never use it for blocking I/O, sleeping, or heavy computation**. When offloading to another thread pool, ensure callbacks and cleanup follow thread-safety rules, and every task-cancellation path returns the held reference. If a timer can be cancelled before the task runs, releasing inside the callback alone is not enough; the cancellation branch also needs an exact, single-execution cleanup path.

Another option is creating `frame.copy()` and giving the recipient independent ownership, suitable when immutability or very long task lifetimes are needed. Weigh copy cost against the risk of pinning a large pooled buffer merely because a small slice remains referenced.

## 7. Broadcasting a Message to Multiple WebSocket Channels

Broadcasting is a classic ownership pitfall. **Do not pass the same `WebSocketFrame` instance repeatedly into multiple `writeAndFlush` calls**: each write may consume the reference, mutate encoder read indices, and complete at different times.

The solution is creating a template frame and giving each write its own reference-counted view:

```java
import io.netty.channel.Channel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;

import java.util.Collection;

public final class Broadcaster {

    public static void broadcast(
            Collection<Channel> recipients, String text) {

        TextWebSocketFrame template = new TextWebSocketFrame(text);
        try {
            for (Channel recipient : recipients) {
                if (!recipient.isActive()) {
                    continue;
                }

                // Each channel gets its own frame/view and its own reference.
                WebSocketFrame outbound = template.retainedDuplicate();
                recipient.writeAndFlush(outbound);
                // Ownership of outbound has moved to the write pipeline.
            }
        } finally {
            template.release(); // Release the template's own reference.
        }
    }
}
```

This assumes the list contains only WebSocket-upgraded channels and the payload is never mutated after broadcast begins. Each `retainedDuplicate()` maintains independent reader/writer indices while **sharing the underlying byte storage with the template**; use this only when treating payloads as read-only. If payloads must be customized per client, use `copy()` or construct a fresh `TextWebSocketFrame` from independent data.

When channels belong to different `EventLoop`s, writes to individual clients can finish out of order. Reference-counted memory sharing assists multiple async writes, yet **does not replace** backpressure policies: slow clients can still accumulate outbound buffers. Bound backlogs, check `Channel.isWritable()`, tune `WriteBufferWaterMark`, and drop/close slow clients as appropriate.

When fanning out from an **inbound frame inside `SimpleChannelInboundHandler`**, you can call `retainedDuplicate()` for each send directly in the callback and let the handler auto-release the inbound frame upon return. Never call `inbound.release()` additionally.

## 8. Comparing copy, duplicate, retainedDuplicate, and slice

Different ways of creating views directly affect lifetimes:

| Operation | Payload storage | Increments source `refCnt`? | Usable after source is released? |
| --- | --- | --- | --- |
| `frame.copy()` | Independent copy | No | Yes, if the copy's reference is managed properly |
| `frame.duplicate()` | Shared storage | No | Not guaranteed; safe only while another valid reference exists |
| `frame.retainedDuplicate()` | Shared storage | Yes | Yes, until the retained duplicate's reference is released |
| `frame.content().slice(...)` | Shared view | No | Not guaranteed |
| `frame.content().retainedSlice(...)` | Shared view | Yes | Yes, until the slice's ownership is released |

Example using `retainedDuplicate`:

```java
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;

TextWebSocketFrame source = new TextWebSocketFrame("thông điệp");
WebSocketFrame anotherView = source.retainedDuplicate();

System.out.println(source.refCnt());      // 2
source.release();                         // 1 reference remains, held by anotherView.
System.out.println(anotherView.refCnt()); // 1

// Reading anotherView.content() is valid here.
anotherView.release();                    // Drops to 0.
```

Note that `retain()` increments the count for the same underlying content—**it does not make that content thread-safe for concurrent writes**. Multi-threaded reads are safe only when data is safely published, no writer mutates it, and references remain alive throughout the reads. Never check `refCnt() > 0` and assume the buffer stays safe until later use: another thread could `release()` immediately after that check.

## 9. Control Frames and Handler Placement in the Pipeline

`TextWebSocketFrame` and `BinaryWebSocketFrame` are the common business types, yet control frames (`PingWebSocketFrame`, `PongWebSocketFrame`, and `CloseWebSocketFrame`) **also carry reference-counted semantics**. If a handler receives and consumes a control frame, it must obey the exact same ownership rules.

Example WebSocket server pipeline:

```java
pipeline.addLast(new HttpServerCodec());
pipeline.addLast(new HttpObjectAggregator(65536));
pipeline.addLast(new WebSocketServerProtocolHandler("/ws"));
pipeline.addLast(new EchoTextHandler());
```

`WebSocketServerProtocolHandler` can handle certain control frames directly (e.g., replying to Ping and handling Close), so downstream business handlers will not necessarily see every frame. Pong forwarding also depends on configuration, such as `dropPongFrames(false)` when actively tracking Pongs.

This affects **where ownership transfers**: if a codec/protocol handler already consumed a frame, the business handler must not try releasing it again. Handle only objects that actually enter your callback. Skipping a `WebSocketFrame` type when writing a handler does not mean its buffer is freed automatically, unless the parent handler or a responsible pipeline component is configured to do so.

## 10. Analyzing Two Classic Bugs

### 10.1. Double Release from Wrong Forwarding

```java
// Inside SimpleChannelInboundHandler<TextWebSocketFrame>:
protected void channelRead0(ChannelHandlerContext ctx,
                            TextWebSocketFrame frame) {
    ctx.fireChannelRead(frame); // WRONG: forgot retain.
}
```

What happens: frame enters with `refCnt=1` → handler forwards the reference it still owns → callback exits and superclass calls `release`, dropping `refCnt` to 0 → the next handler may read a freed buffer. The bug may hide temporarily if the downstream handler executes synchronously before the superclass auto-releases, yet it violates the lifetime contract because downstream could store the frame or go async.

**Fix:** `ctx.fireChannelRead(frame.retain())`, or use `ChannelInboundHandlerAdapter` with explicit handoff discipline.

### 10.2. Memory Leak When Queueing Frames

```java
// WRONG: retaining frame without defining who releases it.
pendingFrames.add(frame.retain());
// Long-lived queue lacks release paths on timeout/Channel close.
```

Here `retain()` is right so the frame survives the callback, yet the queue holds references indefinitely. Every exit path must be handled: consumed, error, timeout, cancel, channel close, and shutdown. When clearing the queue, release all frames not yet handed elsewhere. An easy invariant to audit: **references admitted by queue = references handed off or released**.

Drain example:

```java
WebSocketFrame queued;
while ((queued = pendingFrames.poll()) != null) {
    queued.release(); // Only for frames the queue still owns.
}
```

Do not run this drain loop on frames already handed off to `writeAndFlush`: at that point the queue yielded ownership and must not release that reference. When a queue supports multiple threads, ensure `poll`/removal and ownership transfer are atomic at the data-structure level.

## 11. Testing Lifecycles with EmbeddedChannel

`EmbeddedChannel` lets us test handlers without opening real sockets. In this lesson, the most important tests verify **reference counts before and after processing branches**, while releasing any frames left in `EmbeddedChannel`'s inbound/outbound queues.

JUnit 5 and Netty 4.1 example:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketFrameOwnershipTest {

    @Test
    void consumedFrameIsReleasedBySimpleHandler() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<TextWebSocketFrame>() {
                @Override
                protected void channelRead0(ChannelHandlerContext ctx,
                                            TextWebSocketFrame msg) {
                    assertEquals("hello", msg.text());
                }
            }
        );

        TextWebSocketFrame inbound = new TextWebSocketFrame("hello");
        assertEquals(1, inbound.refCnt());

        ch.writeInbound(inbound);
        assertEquals(0, inbound.refCnt()); // Auto-release completed.
        ch.finishAndReleaseAll();          // Clean up any queued messages.
    }

    @Test
    void forwardingRetainedFrameKeepsOneReferenceForNextHandler() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<TextWebSocketFrame>() {
                @Override
                protected void channelRead0(ChannelHandlerContext ctx,
                                            TextWebSocketFrame msg) {
                    ctx.fireChannelRead(msg.retain());
                }
            }
        );

        TextWebSocketFrame inbound = new TextWebSocketFrame("forward");
        ch.writeInbound(inbound);

        TextWebSocketFrame received = ch.readInbound();
        assertNotNull(received);
        assertEquals("forward", received.text());
        assertEquals(1, received.refCnt());

        received.release();               // Queue reader's ownership.
        assertEquals(0, inbound.refCnt());
        ch.finishAndReleaseAll();
    }

    @Test
    void retainedDuplicateSurvivesReleaseOfSource() {
        TextWebSocketFrame source = new TextWebSocketFrame("fanout");
        TextWebSocketFrame copy =
                (TextWebSocketFrame) source.retainedDuplicate();

        assertEquals(2, source.refCnt());
        source.release();
        assertEquals(1, copy.refCnt());
        assertEquals("fanout", copy.text());

        copy.release();
        assertEquals(0, source.refCnt());
    }
}
```

For tests with outbound writes, call `ch.readOutbound()` to pull messages, assert contents, and call `release()` when done. When not draining every message manually, `finishAndReleaseAll()` is required for cleanup.

Expanding tests for real systems:

1. Forward an inbound frame across multiple handlers and verify none is released before the final handler finishes.
2. Broadcast a payload to multiple `EmbeddedChannel`s or test channels; ensure each outbound frame is released exactly once.
3. Throw an exception inside a callback and verify `try/finally` still releases the handler's reference.
4. Simulate rejected or cancelled async tasks; verify no references stay stuck in queues.
5. Enable leak detection in test/load-test environments to catch forgotten release paths; do not rely exclusively on one fast test because the leak detector samples.

## 12. Detecting Memory Leaks in Operations

When direct memory grows while heap stays relatively flat, or `LEAK: ByteBuf.release() was not called` warnings appear, trace the lifecycle of every frame. Netty offers `ResourceLeakDetector`, configurable at an appropriate detection level for test environments. For instance, for deep investigation via system property:

```text
-Dio.netty.leakDetection.level=advanced
```

`advanced` adds helpful trace records at some resource cost. Do not leave `paranoid` enabled across all production systems without evaluating overhead. `touch("pending broadcast")` can attach trace hints to buffers supported by the leak detector.

When analyzing leak logs, trace:

- Which handler received a frame without forwarding or releasing it?
- Did code store `frame` or `frame.content()` in a field, queue, cache, future, or timer?
- Did an error/cancel/timeout branch bypass cleanup?
- Was one frame written multiple times without creating separate references?
- Is the handler using default `SimpleChannelInboundHandler` or managing manually inside `ChannelInboundHandlerAdapter`?

Avoid scattering `ReferenceCountUtil.safeRelease(...)` everywhere to mask bugs. It is useful during cleanup when an object may be null or unknown, yet swallowing double-release errors hides root ownership bugs. The durable solution is designing clearly who owns each reference and when ownership transfers.

## 13. Practical Checklist

Before finishing a WebSocket handler, verify:

- Every frame received is **either** consumed and released exactly once **or** handed off exactly once.
- When using default `SimpleChannelInboundHandler`, never manually release handled frames in `channelRead0`, and only forward `retain`ed frames.
- Never keep `ByteBuf`/frames across asynchronous boundaries without retaining, copying, or extracting independent data.
- Every added reference has a release path across success, failure, cancellation, and channel close.
- Outbound messages after `writeAndFlush` belong to the pipeline; never release a second time in the caller.
- Broadcasts allocate separate views/references per write and release the original template.
- `EmbeddedChannel` tests check `refCnt()`, release inbound/outbound messages, and cover error paths.

### Practical Exercise

Build a Netty WebSocket server receiving `TextWebSocketFrame` and broadcasting to clients in the same chat room. Compare three sending strategies: creating a new frame per recipient, `copy()`, and `retainedDuplicate()`. Use `EmbeddedChannel` to check `refCnt()` before/after broadcast, intentionally create a broken version missing `retain()` to observe the failure, and then fix it so every branch finishes with valid reference counts. Afterward, add a bounded pending-message queue per client and ensure it releases properly when the channel closes.

## 14. Summary

`WebSocketFrame` is a wrapper around a reference-counted `ByteBuf`; thus a frame "still existing as a Java object" does not mean its payload remains valid. Read `retain()` as **acquiring another ownership**, `release()` as **returning ownership**, and `writeAndFlush()`/`fireChannelRead()` as **ownership handoff boundaries**. Combined properly with `SimpleChannelInboundHandler`, `ChannelInboundHandlerAdapter`, `EventLoop`, and `EmbeddedChannel` testing, a WebSocket system can avoid both memory leaks and use-after-free bugs.

### References

- [Netty 4.1 API — WebSocketFrame](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketFrame.html).
- [Netty 4.1 API — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html).
- [Netty 4.1 API — ReferenceCounted](https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html).
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [Netty Wiki — Reference counted objects](https://netty.io/wiki/reference-counted-objects.html).
