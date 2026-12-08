# Double Release, Use-After-Release, and IllegalReferenceCountException

> **Chapter: Reference Management**  
> In the `RUNTIME_NETWORK_ENGINE_NETTY` module, learners build asynchronous TCP/UDP clients and servers with `EventLoop`, `ChannelPipeline`, codecs, `ByteBuf`, TLS, and backpressure. This lesson focuses on three reference-management bugs: **double release**, **use-after-release**, and **`IllegalReferenceCountException`**. The goal is to pinpoint ownership boundaries, diagnose root causes, manage error paths, and verify with `EmbeddedChannel` rather than merely "adding retain/release until exceptions go away."

## 1. Context: a Java variable does not guarantee a ByteBuf is still valid

`ByteBuf` represents a byte container that Netty may allocate on the heap or in direct/pooled memory. Unlike a plain Java object, the resource `ByteBuf` manages has a **reference-counting** lifecycle.

A variable can still hold a Java reference to the `ByteBuf` wrapper after its reference count has dropped to 0. By then, Netty may have returned the underlying memory to the allocator and reused it for other work. Therefore, never conclude "the variable still exists so it must be readable."

~~~java
ByteBuf response = ctx.alloc().buffer(4);
response.writeInt(42);

ctx.writeAndFlush(response); // Transfer ownership to outbound pipeline.

// WRONG: caller no longer has rights to use response.
response.setInt(0, 123);
response.release();
~~~

If the outbound pipeline already released it, the trailing lines can throw `IllegalReferenceCountException`. If `refCnt` has not reached 0 yet, the operations still **violate the ownership contract** and can mutate the buffer right while Netty uses it.

**Core principle:** *Access a `ByteBuf` only while holding a valid reference right that has not been transferred to another component.*

### 1.1. Three concepts that must stay separate

| Concept | Meaning | Common misconception |
|---|---|---|
| Java reference | Variable, field, queue, or lambda still pointing to wrapper | "Having a variable means it can still be used" |
| Reference count | Number of reference rights keeping the resource alive | "`refCnt()>0` means anyone with a variable may use it" |
| Logical ownership | Who is permitted to use, who must hand off or release | "Release in multiple places just to be safe" |

`refCnt() > 0` **does not return rights** to an owner that already handed off the buffer. For example, after `ctx.fireChannelRead(msg)`, the message may still stay alive because downstream holds a right, yet the upstream handler must not release or mutate its contents.

### 1.2. Three related yet distinct bug classes

| Bug class | What happened | Consequence |
|---|---|---|
| **Double release / over-release** | Attempted to decrement more reference rights than owned | Exception, resource freed prematurely |
| **Use-after-release / use-after-handoff** | Used buffer with no remaining rights, or after resource ended | Exception, corrupted data, races/corruption |
| **Memory leak** | Held a reference right without releasing | Direct/heap memory climbs, GC cannot reclaim in time |

A leak is **too few releases**; a double release is **too many releases**. Both can occur in the same system, yet they must never be fixed the same way.

## 2. refCnt lifecycle and the single-right principle

`ByteBuf` normally implements `io.netty.util.ReferenceCounted` with:

- `refCnt()`: current reference count of the resource;
- `retain()`/`retain(int)`: increments rights;
- `release()`/`release(int)`: returns rights, decrementing count;
- `touch()`/`touch(hint)`: adds trace markers for leak detection when appropriately configured.

Example with a normally allocated buffer:

~~~java
ByteBuf b = Unpooled.buffer(8);

System.out.println(b.refCnt()); // Usually 1.
b.retain();                      // 1 -> 2

boolean first = b.release();     // 2 -> 1, returns false.
boolean finalOne = b.release();  // 1 -> 0, returns true.

// Do not access or retain b after the final release.
~~~

A `release()` return value of `false` does not mean release failed. It means the resource **still has other reference rights**. `true` simply indicates the latest decrement brought `refCnt` to 0.

### 2.1. Ownership timeline

~~~text
Owner A allocates buffer
       refCnt = 1
          |
          +-- retain one extra right to hand to B
          v
       refCnt = 2
          |
          +-- A releases A's right
          v
       refCnt = 1  (B valid; A NO LONGER has rights)
          |
          +-- B releases B's right
          v
       refCnt = 0  (no one may use the resource)
~~~

**Note:** at `refCnt=1` after A releases, A must not read or write through its old reference. The remaining right belongs to B, not a "free-for-all shared right."

### 2.2. Audit model

Think of it as:

\[
\text{Existing rights} = \text{initial rights} + \text{retains} - \text{releases}
\]

However, ownership is not just addition: each right also has **a responsible party**. Once rights transfer successfully, the old owner stops using it; the new owner must release when finished or transfer onward.

### 2.3. Methods that do not replace release

`clear()` resets `readerIndex`/`writerIndex`, `discardReadBytes()` shifts data positions, and `capacity()` relates to capacity. They **do not** replace `release()`. Setting `buf=null` also does not replace the reference-counting contract, because direct/pooled memory may need releasing before GC collects the wrapper object.

## 3. Double release: typical causes

A double release is attempting to release a right already released earlier, or two components both believing they own **the single remaining right**.

### 3.1. Minimal bug

~~~java
ByteBuf b = Unpooled.buffer(4);

b.release(); // 1 -> 0
b.release(); // Wrong: refCnt has no remaining rights to decrement.
~~~

In standard Netty reference-counted buffers, the second line throws `IllegalReferenceCountException`. The learning goal is avoiding that second line, not catching the exception and moving on.

### 3.2. Releasing in finally after write

~~~java
ByteBuf out = ctx.alloc().buffer();
try {
    out.writeInt(123);
    ctx.writeAndFlush(out); // Handed off to Netty.
} finally {
    out.release();          // Wrong: may double-release.
}
~~~

`finally` does not distinguish whether code already transferred ownership. After `writeAndFlush`, the outbound pipeline assumes responsibility for handling the message, including releasing per contract. The caller must not "clean up extra just to be safe."

More accurately: the builder holds the buffer while constructing it; if building fails before handoff, the builder releases; once handed off, the caller does not release. If an API could throw synchronously after accepting ownership, rely on that exact API's contract rather than guessing ownership from the presence of an exception.

### 3.3. Manual release inside SimpleChannelInboundHandler

~~~java
final class WrongHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {

        parse(msg);
        msg.release(); // Wrong with default autoRelease.
    }
}
~~~

`SimpleChannelInboundHandler` with `autoRelease=true` auto-releases matching messages after `channelRead0`. If code also releases inside the callback, the parent class releases a second time after the callback returns.

Correct when processing in place:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    parse(msg);
    // Base class auto-releases.
}
~~~

If you genuinely pass `super(false)` to turn off auto-release, you must release or hand off the message on **all paths**. That is a change in ownership design, not merely fixing one line to silence an error.

### 3.4. Forward then release

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // Wrong: rights already transferred downstream.
}
~~~

A downstream handler may release immediately on the same call stack. Never wrap `fireChannelRead` in `finally { release(msg); }`.

Choose one of the two paths:

~~~java
// Transfer ownership.
ctx.fireChannelRead(msg);
// Do not touch msg afterward.
~~~

~~~java
// Consume here, do not forward.
try {
    consume(msg);
} finally {
    ReferenceCountUtil.release(msg);
}
~~~

## 4. Use-after-release and use-after-handoff

Use-after-release is accessing a `ByteBuf` when the resource has no valid reference count left. Use-after-handoff is accessing it **after transferring ownership**, even if `refCnt` is still positive.

Both bugs can look similar, though use-after-handoff sometimes does not throw immediately.

### 4.1. Wrong: offloading ByteBuf from an auto-releasing callback

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    workerPool.execute(() -> {
        int command = msg.readInt(); // May run after auto-release.
        executeCommand(command);
    });
}
~~~

Sequence:

~~~text
EventLoop: channelRead0(msg)
          -> workerPool.execute(task)
          -> callback finishes
          -> SimpleChannelInboundHandler auto-releases msg
Worker:   -> task starts, tries readInt() on expired msg
~~~

No amount of "hoping the worker runs faster" yields a reliable fix. Design must guarantee lifetime or use an independent snapshot.

### 4.2. Option A: copy data before offloading

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    int n = msg.readableBytes();
    if (n > MAX_FRAME_BYTES) {
        ctx.close();
        return;
    }

    byte[] snapshot = new byte[n];
    msg.getBytes(msg.readerIndex(), snapshot);

    try {
        workerPool.execute(() -> process(snapshot));
    } catch (RejectedExecutionException overloaded) {
        ctx.close();
    }

    // msg continues to be auto-released by handler.
}
~~~

`workerPool`, `MAX_FRAME_BYTES`, and `process` are application components. `snapshot` is independent of the `ByteBuf`. If multiple threads can mutate the array, you still need owner rules or immutable data, yet the `ByteBuf` use-after-release bug is eliminated.

### 4.3. Option B: retain a dedicated right for the task

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {

    ByteBuf ownedByTask = msg.retainedDuplicate();

    try {
        workerPool.execute(() -> {
            try {
                parseReadonly(ownedByTask);
            } finally {
                ownedByTask.release();
            }
        });
        // After execute succeeds, handler no longer uses ownedByTask.
    } catch (RejectedExecutionException rejected) {
        ownedByTask.release(); // Task was not accepted.
        ctx.close();
    }
}
~~~

This approach works only when the pool has a matching ownership contract. If a task is pulled from the queue before running (such as via `shutdownNow()`), `finally` inside the task **will not execute**; a release mechanism for unrun tasks is needed.

`retainedDuplicate()` increments `refCnt` and creates a view with its own cursors; **it does not copy bytes** and does not make contents thread-safe. The worker must avoid reading while another owner mutates the same backing data.

### 4.4. Wrong: capturing ByteBuf in a field or closure

~~~java
final class StaleBufferHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    ByteBuf last;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        last = msg; // Not retained/copied.
    }

    void later() {
        inspect(last); // May already be released.
    }
}
~~~

Storing `msg` in a field, map, list, callback, or lambda does not increment `refCnt()`. If you must store it, use explicit ownership and free it when replaced, when the Channel goes inactive, when a task is cancelled, or on timeout.

## 5. IllegalReferenceCountException: signs and diagnostics

Netty uses `io.netty.util.IllegalReferenceCountException` to signal various invalid reference-count operations:

- `release()` on a resource already at `refCnt=0`;
- `retain()` after the resource has been freed;
- Attempting to increment/decrement `refCnt` out of valid bounds;
- Certain read/write operations when an implementation verifies the buffer is no longer accessible.

Illustrative log example:

~~~text
io.netty.util.IllegalReferenceCountException: refCnt: 0, decrement: 1
    at io.netty.util...
    at app.MyHandler.channelRead0(...)
~~~

Do not match the string `"decrement: 1"` to judge whether a bug is fixed. Error formatting, stack traces, and throw sites vary by Netty version, allocator, and call path.

### 5.1. Meaning of common signals

| Signal | Clue | Do not jump to conclusions |
|---|---|---|
| `refCnt: 0` on release | Rights exhausted before current release | That the throwing method was the first release site |
| `refCnt: 0` on retain | Retain called too late after release | That simply adding a retry will fix it |
| Exception in `channelRead0` | Handler may have misused or released buffer | That no upstream handler is involved |
| Exception in codec | Input/output ownership or view problem | That Netty's codec definitely has a bug |
| Exception in outbound write | Caller or outbound handler used after handoff | That Future failure returns buffer to caller |
| Occurs only under load | Lifetime/race/queue scheduling may be a factor | That adding threads automatically fixes ownership |

A stack trace typically shows **where the bug was detected**, not necessarily **where the ownership bug originated**. For example, a buffer released prematurely in a decoder causes a later business handler reading it to throw.

### 5.2. Ordered investigation checklist

1. Identify the specific buffer/message and Channel involved; do not log sensitive payloads.
2. Identify the current handler and its parent class: does it auto-release?
3. Locate `fireChannelRead`, `writeAndFlush`, `out.add`, `retain`, and `release` along the path.
4. For codecs, check who releases input and who receives output.
5. For `ByteBufHolder`, check whether holder and `content()` share a ref-count lifecycle.
6. For `slice`/`duplicate`, verify whether it was retained before parent release.
7. For executors, inspect rejected tasks, tasks cancelled before running, and queue shutdown.
8. For write failures, inspect whether callbacks release already-handed-over messages.
9. Create an `EmbeddedChannel` reproduction verifying `refCnt` at boundaries **still owned**.
10. When needed, run real-socket integration tests for TLS, fragmentation, slow readers, and reconnects.

Never use `refCnt()>0` as a check for whether a handler that already lost rights may reuse a buffer.

### 5.3. Not every violation throws an exception

Some implementations check accessibility in many methods; some shared-memory or pooled-memory paths may not catch errors right away. Code that manages to read data after handoff or release **does not mean it is valid**.

Reference counting is part of the resource-management mechanism; ownership is a design-level contract.

## 6. Memory-sharing views: slice, duplicate, and retained

| API | Backing bytes | Auto-increments refCnt? | Consequence |
|---|---|---|---|
| `slice(index,length)` | Shared | No | No separate lifetime right |
| `readSlice(length)` | Shared | No | Source `readerIndex` advances |
| `duplicate()` | Shared | No | Can have separate cursors, shared refcount |
| `retainedSlice(index,length)` | Shared | Yes | Must release retained right |
| `readRetainedSlice(length)` | Shared | Yes | Source reader advances, release retained view |
| `retainedDuplicate()` | Shared | Yes | Separate indices, backing bytes still shared |
| `copy(...)` | Independent | Creates new buffer | Copied buffer must also be released |

### 6.1. Wrong: thinking parent and non-retained slice have two rights

~~~java
ByteBuf parent = Unpooled.buffer(8);
parent.writeInt(123);

ByteBuf view = parent.slice(0, 4);

view.release();   // Returned the shared reference right.
parent.release(); // Wrong: double release.
~~~

`slice()` does not increment `refCnt`, so you cannot release parent and view as two separate rights.

### 6.2. Correct: create a retained view for the second right

~~~java
ByteBuf parent = Unpooled.buffer(8);
parent.writeInt(123);

ByteBuf view = parent.retainedSlice(0, 4);

parent.release(); // Parent owner returns right; stop using parent.
try {
    int x = view.readInt();
    if (x != 123) {
        throw new AssertionError("Unexpected value");
    }
} finally {
    view.release(); // View owner returns right.
}
~~~

The `refCnt` sequence is 1 → 2 → 1 → 0. After parent releases, only the retained view keeps rights; parent must not continue using the data.

### 6.3. retained does not mean immutable

`retainedSlice`/`retainedDuplicate` keeps the resource alive past another right's release, yet views still share backing bytes. If thread A mutates bytes while thread B reads, a valid `refCnt` **does not prevent data races**. For immutable data or long analysis, copy/snapshot fits better.

## 7. Inbound management: adapters, auto-release, and forward

### 7.1. ChannelInboundHandlerAdapter

`ChannelInboundHandlerAdapter` does not by default release messages your code receives. If a handler **consumes or drops** a message, release it:

~~~java
@Override
public void channelRead(
        ChannelHandlerContext ctx, Object msg) {
    try {
        validateAndConsume(msg);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

If the handler **forwards**, do not release:

~~~java
@Override
public void channelRead(
        ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    // Stop using msg.
}
~~~

For invalid messages:

~~~java
@Override
public void channelRead(
        ChannelHandlerContext ctx, Object msg) {
    if (invalid(msg)) {
        ReferenceCountUtil.release(msg);
        ctx.close();
        return;
    }

    ctx.fireChannelRead(msg);
}
~~~

Define the exception path before forwarding so unhanded messages do not leak. Wrapping `fireChannelRead` in an unconditional `finally` release is wrong.

### 7.2. SimpleChannelInboundHandler and proper forwarding

If an auto-releasing `SimpleChannelInboundHandler<ByteBuf>` still needs to forward input:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg.retain());
    // Base class releases inbound right after callback.
    // Downstream owns the newly created retained right.
}
~~~

If a handler strictly forwards, choosing `ChannelInboundHandlerAdapter` is often simpler. Do not mix two ownership styles without documenting who releases.

### 7.3. MessageToMessageDecoder manages input

`MessageToMessageDecoder` auto-releases handled input messages. Example parsing an `int`:

~~~java
public final class IntDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {
        if (in.readableBytes() != 4) {
            throw new CorruptedFrameException("Expected 4 bytes");
        }

        out.add(in.readInt());
        // DO NOT call in.release(): base class frees input.
    }
}
~~~

If needing to forward the input itself through the decoder:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf in,
        List<Object> out) {
    out.add(in.retain()); // Output has its own right after input auto-release.
}
~~~

Calling `out.add(in)` without retain risks downstream receiving a released buffer. Calling `out.add(in.retain())` and then manually `in.release()` risks double-release because the base class also does that.

### 7.4. ByteToMessageDecoder and retained frames

`ByteToMessageDecoder` accumulates TCP chunks in cumulation. When emitting a frame as a view, use the appropriate retained slice:

~~~java
// Assume length was validated and enough bytes are present.
if (in.readableBytes() < length) {
    return;
}

ByteBuf frame = in.readRetainedSlice(length);
out.add(frame); // Hand off frame downstream; do not release frame.
~~~

The decoder does not auto-release `frame` after `out.add`. Downstream receives rights and must release per contract. Creating an unretained `readSlice` when cumulation gets discarded/released can leave `frame` pointing to expired memory.

## 8. Outbound: writeAndFlush is an ownership transfer boundary

When `ctx.writeAndFlush(buf)` returns a Future, the caller has asked the pipeline to manage the outbound buffer. Do not:

- Call `buf.setByte(...)` or `writerIndex(...)` after handoff;
- Read data or metadata from the handed-over buffer for metrics;
- Release the buffer inside the Future's listener;
- Release the buffer yourself when the Future reports failure;
- Pass the old reference to another task.

Wrong example:

~~~java
ByteBuf out = ctx.alloc().buffer();
out.writeInt(42);

ctx.writeAndFlush(out).addListener(f -> {
    if (!f.isSuccess()) {
        out.release(); // Wrong: Netty manages the accepted right.
    }
});
~~~

Correct: capture metadata before handing off:

~~~java
ByteBuf out = ctx.alloc().buffer();
out.writeInt(42);

int bytes = out.readableBytes();

ctx.writeAndFlush(out).addListener(f -> {
    if (f.isSuccess()) {
        recordBytes(bytes);
    } else {
        recordFailure(f.cause(), bytes);
        f.channel().close();
    }
});
~~~

`recordBytes`/`recordFailure` are application methods; they do not touch `out`. A write Future reporting success only means success per Netty's write contract, **not** a business ACK from the remote application.

### 8.1. Outbound handler rejecting a message

If a custom `ChannelOutboundHandler` intentionally drops a message, **the handler owns the right on the drop branch**. It must release the message and fail the Promise:

~~~java
public final class RejectLargeWrites
        extends ChannelOutboundHandlerAdapter {

    private final int maxBytes;

    public RejectLargeWrites(int maxBytes) {
        this.maxBytes = maxBytes;
    }

    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) {
        if (msg instanceof ByteBuf
                && ((ByteBuf) msg).readableBytes() > maxBytes) {
            ReferenceCountUtil.release(msg);
            promise.tryFailure(
                new IllegalArgumentException("Outbound frame too large")
            );
            return;
        }

        ctx.write(msg, promise);
        // Message forwarded, do not release again.
    }
}
~~~

If outbound is a `ByteBufHolder` or custom protocol object, check size by its exact type. Do not mark `promise.setSuccess()` early before transport finishes.

### 8.2. MessageToMessageEncoder auto-releases input

With `MessageToMessageEncoder<ByteBuf>`, the base class manages the input message. To forward the same content:

~~~java
@Override
protected void encode(
        ChannelHandlerContext ctx,
        ByteBuf in,
        List<Object> out) {
    out.add(in.retain()); // Output keeps a right after input auto-release.
}
~~~

Do not call `in.release()` yourself when the base class already releases. If creating `ByteBuf copy = in.copy()` and adding it to `out.add(copy)`, the copied output has independent ownership and must not be released right after handoff.

### 8.3. TLS does not change the ownership contract

`SslHandler` encrypts/decrypts using internal buffers, yet a `ByteBuf` created and handed off by the application must still be managed properly. Adding TLS shifts timing and can expose a pre-existing bug; do not conclude TLS is buggy just because `SslHandler` appears in the stack trace. Investigate retain/forward/release paths first.

## 9. Echoing inbound ByteBuf: retain is needed under auto-release

Wrong:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg);
    // SimpleChannelInboundHandler auto-releases msg after callback,
    // yet outbound also needs msg.
}
~~~

Correct when sending the same buffer:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg.retain())
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    // Auto-release returns inbound right;
    // outbound holds the handed-over retained right.
}
~~~

Or use a retained view with independent cursors:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf outbound = msg.retainedDuplicate();

    ctx.writeAndFlush(outbound)
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    // Do not release outbound after handoff.
}
~~~

A safer option when outbound encoders may alter data is creating `msg.copy()` and handing off the copy. Yet copies must also be released if processing fails before the application manages to hand them off.

**Framing still matters:** when using `LineBasedFrameDecoder`, the frame buffer may already have stripped the delimiter; echoing the raw buffer will not automatically re-append `'\n'` for a line-based protocol. Valid ownership does not automatically produce valid message framing.

## 10. ByteBufHolder, UDP, and CompositeByteBuf

### 10.1. DatagramPacket has referenced content

In UDP, `DatagramPacket` is a `ByteBufHolder`. When the handler auto-releases the packet, `packet.content()` can lose its valid reference.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, DatagramPacket packet) {
    ByteBuf content = packet.content();

    byte[] data = new byte[content.readableBytes()];
    content.getBytes(content.readerIndex(), data);

    InetSocketAddress sender = packet.sender();
    enqueueImmutableDatagram(sender, data);
    // Do not retain packet/content past callback.
}
~~~

`enqueueImmutableDatagram` is an application function. If forwarding the whole packet downstream, verify whether the handler auto-releases and retain/forward per contract. Never release `packet` and `packet.content()` as two independent rights merely because two Java references exist.

### 10.2. CompositeByteBuf owns its components

When combining multiple `ByteBuf`s via `CompositeByteBuf.addComponents(...)` in an API that **takes ownership**, the composite is responsible for releasing added components.

~~~java
ByteBuf header = ctx.alloc().buffer(4);
header.writeInt(payload.readableBytes());

ByteBuf body = payload.retainedDuplicate();

CompositeByteBuf composite = ctx.alloc().compositeBuffer(2);
composite.addComponents(true, header, body);

// Happy-path example: composite already received header and body.
// DO NOT call header.release() or body.release() in caller.
ctx.writeAndFlush(composite);
~~~

This snippet illustrates the **happy path**. If an exception occurs while allocating/adding components, you must know exactly which components were already transferred to prevent both leaks and double releases. Do not put `payload` into the composite as a caller-owned right if it belongs to an auto-releasing inbound handler.

## 11. Cancellation, timeout, and shutdown: buffer rights do not vanish on their own

A Netty server often offloads tasks and maintains its own queues. When a Channel closes or a task is cancelled, buffers **not yet handed to another framework** can remain in the application's queues.

| Event | Risk | How to handle |
|---|---|---|
| Executor rejects task | Unaccepted retained view | Caller releases held right |
| Task runs then parsing throws | Forgot release on error branch | Worker releases in `finally` |
| `shutdownNow()` pops unrun tasks | `finally` inside `run()` never runs | Queue owner / task wrapper cleans up |
| Business result times out | Old task still runs and holds buffer | Cancel policy + owner-based release |
| Channel already inactive | Late callback writes reply for old session | Check session identity and Channel state |
| Outbound Future fails | Caller manually releases handed-off buffer | Do not release; Netty owns outbound |
| Reconnect creates new Channel | Old task mistakenly writes to new session | Check request/session identity |
| Server shutdown | Closed listener yet forgot queues/children | Drain, close children, clean up tasks and EventLoopGroups |

### 11.1. Retain does not grant multi-thread access rights

`retain()` protects memory lifetime; it does not create a lock or make `ByteBuf` immutable. Two views can have independent cursors while sharing backing bytes. If one thread mutates and another reads, enforce exclusive ownership/serialization or copy.

### 11.2. Returning results to EventLoop via independent data

~~~java
Channel channel = ctx.channel();
byte[] snapshot = copyReadableBytes(msg); // Application function.

workerPool.execute(() -> {
    Result result = doBlockingWork(snapshot);

    try {
        channel.eventLoop().execute(() -> {
            if (!channel.isActive()) {
                return;
            }
            channel.writeAndFlush(encodeResponse(result));
        });
    } catch (RejectedExecutionException shuttingDown) {
        // Clean up any result resources still owned by worker.
    }
});
~~~

`Result`, `copyReadableBytes`, `doBlockingWork`, and `encodeResponse` are application components. Add exception handling, bounded worker queues, timeouts, response ordering, session identity, and cleanup for tasks dropped before running.

## 12. Complete example: TCP echo server avoiding double release

Java 11+ example with Netty 4.1.x, binding `127.0.0.1:9000`, receiving UTF-8 lines up to 4096 bytes, and replying `echo: <line>\n`.

Strategy: `LineBasedFrameDecoder` produces inbound frames; `SimpleChannelInboundHandler<ByteBuf>` auto-releases frames after the callback; the handler **copies bytes into a new outbound buffer** and hands it off outbound. Both buffers have independent ownerships.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.LongAdder;

public final class ReferenceCountSafeEchoServer {
    private static final int PORT = 9000;
    private static final int MAX_LINE_BYTES = 4096;

    private static final ChannelGroup CHILDREN =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private static final LongAdder REQUESTS = new LongAdder();
    private static final LongAdder WRITE_ERRORS = new LongAdder();

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            CHILDREN.add(ctx.channel());
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf inbound) {

            // inbound belongs to callback and auto-releases after return.
            int length = inbound.readableBytes();

            ByteBuf response = ctx.alloc().buffer(length + 7);
            try {
                response.writeCharSequence(
                    "echo: ", StandardCharsets.US_ASCII);
                response.writeBytes(
                    inbound, inbound.readerIndex(), length);
                response.writeByte('\n');
            } catch (RuntimeException | Error failure) {
                response.release(); // Not yet handed off.
                throw failure;
            }

            // Response ownership transfers to outbound pipeline.
            // Do not use response inside listener.
            ctx.writeAndFlush(response)
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       WRITE_ERRORS.increment();
                       future.channel().close();
                   }
               });

            REQUESTS.increment();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: controlled metrics/logging.
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listener = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(MAX_LINE_BYTES))
                            .addLast("business", new EchoHandler());
                    }
                });

            listener = server.bind("127.0.0.1", PORT)
                .sync().channel();

            System.out.println("Listening: " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }

            CHILDREN.close().awaitUninterruptibly();

            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();

            System.out.println(
                "requests=" + REQUESTS.sum()
                + ", writeErrors=" + WRITE_ERRORS.sum()
            );
        }
    }
}
~~~

### 12.1. Step-by-step ownership

| Step | Buffer | Responsible party |
|---|---|---|
| Decoder emits frame | `inbound` | Transferred to `EchoHandler` |
| `channelRead0` processes frame | `inbound` | Handler uses inside callback; base class auto-releases |
| `ctx.alloc().buffer` | `response` | Handler allocates and currently owns |
| Preparing response fails | `response` | Handler releases in catch before handoff |
| `ctx.writeAndFlush(response)` | `response` | Outbound pipeline takes rights |
| Write Future failure | No rights left at caller | Listener handles error/closes Channel, does not release `response` |
| Callback ends | `inbound` | `SimpleChannelInboundHandler` releases per contract |

In the example, outbound does not reuse the inbound buffer, reducing cursor/shared-memory risks. For small frames, one copy can be a reasonable tradeoff; high-throughput systems can optimize later once ownership tests and benchmarks are in place.

### 12.2. Production limitations

The example lacks TLS, authentication, idle timeouts, connection quotas, comprehensive backpressure, metrics exporters, and deadline-based draining. Callbacks perform no blocking I/O. In production, manage all child Channels, business queues, app-owned buffers, and handle Channel closes prior to write completion. A write failure **is not** proof that the peer did not receive the request.

### 12.3. Simple TCP probe

~~~java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class EchoProbe {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);

            OutputStreamWriter out = new OutputStreamWriter(
                socket.getOutputStream(), StandardCharsets.UTF_8);
            BufferedReader in = new BufferedReader(
                new InputStreamReader(
                    socket.getInputStream(), StandardCharsets.UTF_8));

            out.write("ping\n");
            out.flush();

            String answer = in.readLine();
            if (!"echo: ping".equals(answer)) {
                throw new AssertionError("Unexpected: " + answer);
            }
        }
    }
}
~~~

The probe shows framing/echo working over TCP; it does not replace the underlying ownership/lifecycle tests.

## 13. Testing double release with JUnit and EmbeddedChannel

`EmbeddedChannel` runs a pipeline without opening real sockets. It is a good tool for checking auto-release, retain, drop/forward, and `ChannelFuture` outcomes.

### 13.1. Test A: direct double release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.util.IllegalReferenceCountException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class DoubleReleaseTest {
    @Test
    void secondReleaseIsInvalid() {
        ByteBuf b = Unpooled.buffer(4);

        assertEquals(1, b.refCnt());
        assertTrue(b.release());
        assertEquals(0, b.refCnt());

        assertThrows(
            IllegalReferenceCountException.class,
            () -> b.release()
        );

        // Do not use b to read/write data after release.
    }
}
~~~

This is a test intentionally provoking an error in a test environment, **not** a production pattern. Never assert the exception's message string as it can change across Netty versions.

### 13.2. Test B: auto-release without manual release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

final class AutoReleaseTest {
    @Test
    void handlerAutoReleasesInput() {
        AtomicInteger size = new AtomicInteger();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    size.set(msg.readableBytes());
                }
            }
        );

        ByteBuf inbound = Unpooled.wrappedBuffer(
            new byte[] {1, 2, 3}
        );

        try {
            channel.writeInbound(inbound);

            assertEquals(3, size.get());
            assertEquals(0, inbound.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The handler consumes the message without forwarding, so the base class releases the input. The test only inspects `refCnt()` to verify, without attempting to read data after release.

### 13.3. Test C: retained slice stays alive after parent release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class RetainedSliceTest {
    @Test
    void retainedViewKeepsOwnReference() {
        ByteBuf parent = Unpooled.wrappedBuffer(
            new byte[] {10, 20, 30, 40}
        );

        ByteBuf view = parent.retainedSlice(1, 2);

        assertEquals(2, view.refCnt());
        parent.release();

        try {
            assertEquals(1, view.refCnt());
            assertEquals(20, view.readUnsignedByte());
            assertEquals(30, view.readUnsignedByte());
        } finally {
            view.release();
        }

        assertEquals(0, view.refCnt());
    }
}
~~~

The parent owner returned its right, yet the view owner still has read rights. That does not mean the parent retains permission to continue using the old reference.

### 13.4. Test D: outbound drop releases and fails promise

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

final class OutboundDropTest {
    @Test
    void rejectedWriteReleasesAndReportsCause() {
        IllegalStateException rejection =
            new IllegalStateException("quota");

        ChannelOutboundHandlerAdapter drop =
            new ChannelOutboundHandlerAdapter() {
                @Override
                public void write(
                        ChannelHandlerContext ctx,
                        Object msg,
                        ChannelPromise promise) {
                    ReferenceCountUtil.release(msg);
                    promise.tryFailure(rejection);
                }
            };

        EmbeddedChannel channel = new EmbeddedChannel(drop);
        ByteBuf message = Unpooled.wrappedBuffer(
            new byte[] {7, 8, 9}
        );

        try {
            ChannelFuture f = channel.writeAndFlush(message);
            channel.runPendingTasks();

            assertTrue(f.isDone());
            assertFalse(f.isSuccess());
            assertSame(rejection, f.cause());
            assertEquals(0, message.refCnt());
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The handler intentionally drops the message, so it releases and fails the promise. The caller only observes the Future; do not release `message` again.

### 13.5. Test E: decoder forwards with valid ownership

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.MessageToMessageDecoder;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

final class DecoderForwardTest {
    private static final class ForwardingDecoder
            extends MessageToMessageDecoder<ByteBuf> {

        @Override
        protected void decode(
                ChannelHandlerContext ctx,
                ByteBuf in,
                List<Object> out) {
            out.add(in.retain());
        }
    }

    @Test
    void forwardedMessageHasAValidReference() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ForwardingDecoder());

        ByteBuf input = Unpooled.wrappedBuffer(
            new byte[] {4, 5, 6}
        );

        try {
            assertTrue(channel.writeInbound(input));

            ByteBuf received = channel.readInbound();

            try {
                assertNotNull(received);
                assertEquals(3, received.readableBytes());
                assertEquals(4, received.readUnsignedByte());
            } finally {
                if (received != null) {
                    received.release();
                }
            }

            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

The decoder auto-releases the input right; `in.retain()` grants a right so the output remains valid. When `readInbound()` returns the message, the test takes ownership and releases after reading.

### 13.6. Test paths worth adding

- Auto-releasing custom handler that also calls manual release: test must catch the error without depending on exact stack trace strings.
- Forwarding from `SimpleChannelInboundHandler` with `msg.retain()`: downstream receives a live buffer.
- Dropping a message in an outbound handler: Future fails and `refCnt` reaches 0.
- Using `retainedDuplicate()` across a worker and releasing on every path.
- Executor rejecting task: caller releases unhanded right.
- Task cancelled before running: queue/task owner cleans up.
- Channel closing while task is pending: do not use closed session.
- Adding TLS/codecs: separate ownership bugs from handshake/framing bugs.

`EmbeddedChannel` does not test kernel TCP, native transports, end-to-end TLS, or races across multiple I/O EventLoops; those require proper integration tests.

## 14. Leak detector and tool limitations

Netty has `ResourceLeakDetector` to help catch cases of allocating without releasing. In dev/CI you can raise the check level:

~~~java
import io.netty.util.ResourceLeakDetector;

ResourceLeakDetector.setLevel(
    ResourceLeakDetector.Level.ADVANCED
);
~~~

`PARANOID` level carries higher overhead, so enable it only when needed and measure impact. Configure early before the workload so new buffers are tracked at the desired level.

**Limitations:** the leak detector primarily catches **missing releases**; it does not prove the program is free of double-release or use-after-handoff. A buffer with positive `refCnt` thanks to another owner that an old caller still reads wrongly will not necessarily be flagged by the leak detector.

`touch(hint)` can assist investigation when called while still holding rights:

~~~java
msg.touch("validated-before-forward");
ctx.fireChannelRead(msg);
~~~

Do not call `touch` after handing off just to check whether the buffer is "still alive."

### 14.1. Never use safeRelease to hide bugs

`ReferenceCountUtil.safeRelease(...)` has legitimate uses for defensive cleanup, yet does not replace clear ownership. If code must use `safeRelease` everywhere to avoid exceptions, branches are likely over-releasing or multiple places believe they are the owner.

### 14.2. Do not log sensitive payloads when hunting memory bugs

Log handler types, event types, transfer states, and exception class/cause chains; never log tokens, TLS keys, or personal data. High-volume synchronous logging on the `EventLoop` can also delay callbacks and cause timing-sensitive races to surface more often.

## 15. Distinguishing reference-management bugs from other bugs

| Symptom | Possibility | Investigation direction |
|---|---|---|
| `IllegalReferenceCountException` on release | Double/over-release | Auto-release? Already forwarded/written? |
| `IllegalReferenceCountException` on retain | Retain after lifetime ended | Did handoff or callback already finish? |
| `IllegalReferenceCountException` on read/write | Use-after-release | Who was final owner, who released first? |
| Direct memory climbs | Leak or pending queue | Was `retain` released? Are queues bounded? |
| Slow-reading client, `isWritable=false` | Backpressure | Watermarks, producer pacing, pending bytes |
| Wrongly decoded frame | Framing or buffer lifetime | TCP frame boundaries, reader/writer indices |
| TLS handshake fails | Trust/cert/protocol or corrupted bytes | Handshake future, `SslHandler`, pipeline |
| Write Future failure | Channel closed, transport, or encoder | `cause()`, cleanup, outbound ownership |

**Never use a broad catch on `IllegalReferenceCountException` and continue serving data from a suspected freed buffer.** When ownership is broken, data can no longer be trusted; fix the ownership flow and close the channel/abort the request appropriately.

## 16. Owner-based code review workflow

For each processing path, trace the cycle:

~~~mermaid
flowchart TD
    A["Create or receive a ByteBuf right"] --> B{"Need to use internally?"}
    B -->|Yes| C["Read/process within valid lifetime"]
    B -->|No| D["Decide forward/drop"]
    C --> E{"Hand off or finish?"}
    E -->|Forward| F["fireChannelRead / writeAndFlush / new owner"]
    E -->|Finish| G["release current right"]
    D -->|Forward| F
    D -->|Drop| G
    F --> H["Stop using transferred reference"]
    G --> I["Stop using after release"]
~~~

### 16.1. Review checklist table

| Code point | Question |
|---|---|
| `ctx.alloc().buffer(...)` | If preparing message fails before handoff, who releases? |
| `SimpleChannelInboundHandler.channelRead0` | Does auto-release overlap with manual release? |
| `ChannelInboundHandlerAdapter.channelRead` | Is message forwarded or consumed/dropped? |
| `ctx.fireChannelRead(msg)` | Does any code touch `msg` after forwarding? |
| `ByteToMessageDecoder.out.add(...)` | Does the frame have independent ownership? |
| `MessageToMessageDecoder/Encoder` | Does base class auto-release input? |
| `ctx.writeAndFlush(buf)` | Does caller or future listener release/mutate buffer? |
| `slice/duplicate` | Is the view retained or merely sharing lifetime? |
| `DatagramPacket.content()` | Does releasing the holder affect content? |
| `CompositeByteBuf.addComponent` | When did component ownership transfer? |
| `pool.execute(task)` | How do task reject/cancel/shutdown before running clean up? |
| `channelInactive` | Do application-owned queues/timers/retained buffers remain? |
| `@Sharable` handler | Could mutable state/ByteBufs mix across multiple Channels? |

### 16.2. Aim to keep code simple

In many cases, **copying small data to `byte[]`, `String`, or an immutable object** before offloading is easier to get right than keeping pooled/direct `ByteBuf`s across multiple callbacks. Only optimize for zero-copy after having ownership tests, workload measurements, and memory/latency benchmarks.

## 17. Hands-on exercises

### Exercise 1 — Calculate refCnt

A buffer is created with `refCnt=1`. Call `retain()`, hand one right to a worker, original owner calls `release()`, worker calls `release()`. Write down `refCnt` after each step, state who is allowed to read at each phase, and state who cleans up if the task is cancelled before running.

### Exercise 2 — Fix double release

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    try {
        parse(msg);
    } finally {
        msg.release();
    }
}
~~~

The handler extends default `SimpleChannelInboundHandler<ByteBuf>`. Fix it without losing business processing.

### Exercise 3 — Fix use-after-handoff

~~~java
ByteBuf out = ctx.alloc().buffer(4);
out.writeInt(123);
ctx.writeAndFlush(out);
audit(out.getInt(0));
~~~

Why is this wrong even when `refCnt` is still positive? Fix using a primitive snapshot or copying before handoff.

### Exercise 4 — Decoder forward

`MessageToMessageDecoder<ByteBuf>` calls `out.add(in)`. Analyze input auto-release and fix using `in.retain()`. If allocating a new copied buffer, who releases input and who releases the copy?

### Exercise 5 — Retained views

Compare `slice`, `retainedSlice`, `duplicate`, `retainedDuplicate`, and `copy` across lifetime, `refCnt`, cursors, shared backing bytes, and who releases. Write a test that avoids double-releasing parent/slice.

### Exercise 6 — Outbound drop

Write a `ChannelOutboundHandlerAdapter` rejecting frames over a quota; on the reject branch it must call `ReferenceCountUtil.release(msg)` and `promise.tryFailure(...)`; on the valid branch it calls `ctx.write(msg,promise)` with no extra release.

### Exercise 7 — Worker pool shutdown

A task holding `retainedDuplicate()` is popped from the queue by `shutdownNow()` before running. Why doesn't `finally` in `run()` execute? Design a task wrapper or queue owner guaranteeing release happens exactly once even when a running task and cancellation coincide.

### Exercise 8 — UDP DatagramPacket

`SimpleChannelInboundHandler<DatagramPacket>` forwards `packet.content()` to an analytics pool. State the auto-release path and two fixes: copying payload or retaining a right with cleanup. Distinguish ownership of inbound packets from outbound reply packets.

### Exercise 9 — Reading a stack trace

You encounter `IllegalReferenceCountException: refCnt: 0, decrement: 1` in a decoder. List how to locate the first release, check auto-release, codec parent classes, unretained views, forwarding, and thread handoffs without simply wrapping in `safeRelease`.

### Exercise 10 — Test suite

Add JUnit/`EmbeddedChannel` tests for auto-releasing handlers, retained views, output drops, worker reject/cancel, Channel inactive, TCP framing, and TLS. Distinguish unit test findings from real-socket integration tests.

## 18. Checklist and conclusion

- [ ] Distinguish Java reference, `refCnt`, and logical ownership.
- [ ] Know that one `retain` creates a release obligation; handoff changes the owner.
- [ ] Do not manually release input of an auto-releasing `SimpleChannelInboundHandler`.
- [ ] With `ChannelInboundHandlerAdapter`, choose forward or release, never both.
- [ ] With codecs that auto-release input, forwarding requires creating an independent right.
- [ ] Do not release in `finally` after handing off an outbound buffer.
- [ ] Do not use buffers in a write Future listener after handoff.
- [ ] Understand how `slice`/`duplicate` differ from `retainedSlice`/`retainedDuplicate`.
- [ ] Understand that retained views share bytes and do not automatically provide thread safety.
- [ ] Manage `ByteBufHolder`, `DatagramPacket`, and `CompositeByteBuf` per contract.
- [ ] Implement cleanup for task reject, cancel, timeout, and shutdown before execution.
- [ ] Never use `refCnt()>0` to legitimize access by a former owner.
- [ ] Write `EmbeddedChannel` tests for release, forward, drop, and promise paths.
- [ ] Use leak detector to aid diagnostics rather than masking bugs with `safeRelease`.
- [ ] Never block the `EventLoop` and enforce quotas/backpressure when keeping data asynchronously.

**Conclusion:** `IllegalReferenceCountException` signals an invalid reference-counting operation or resource access, yet the throwing line may merely be where the bug is **detected**. **Double release** is returning one right multiple times; **use-after-release/use-after-handoff** is continuing to use an ended right; a **leak** is holding a right and forgetting to return it. The durable fix is defining clear owners at every handler/codec/worker/outbound boundary, choosing `retain` or `copy` intentionally, releasing once, and testing error and shutdown paths.
