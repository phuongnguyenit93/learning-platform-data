# refCnt, retain, and release

In the **`RUNTIME_NETWORK_ENGINE_NETTY`** module, we build asynchronous network clients and servers, understand `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; while practicing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the event loop. The **Reference Management** chapter addresses a critical part of correctness in high-performance I/O systems: **who owns the buffer and when is the buffer no longer in use?**

Netty's three core operations are:

- **`refCnt()`:** observes the current reference count per the `ReferenceCounted` contract.
- **`retain()`:** records an additional valid ownership over the contents so the buffer can continue to live when another party releases it.
- **`release()`:** returns one ownership; when the reference count reaches 0, the associated storage can be reused/freed and must no longer be accessed via the invalidated reference.

If a buffer is held too long, heap/direct/pooled memory can accumulate. If released too early, the application may hit `IllegalReferenceCountException` or access data it no longer owns. If forgotten after completion, a leak may not show up immediately in small unit tests, yet manifests under many connections and sustained load.

> **Core mindset:** `refCnt` is a lifecycle management mechanism, **not a synchronization lock**, **not the count of handlers currently reading**, and **not a substitute for defining ownership** of each message. Every additional ownership created with retain requires a corresponding release path, unless ownership is transferred to another component under a clear contract.

## 1. Learning objectives

After this lesson, you can:

1. Explain the purpose of `ReferenceCounted`, `ByteBuf.refCnt()`, `retain()`, and `release()` in Netty.
2. Distinguish **exclusive ownership**, **retained sharing**, and **ownership transfer** in a pipeline.
3. Know the differences between `slice()/duplicate()` and `retainedSlice()/retainedDuplicate()` as well as `copy()`.
4. Properly apply the lifecycle of inbound messages in `SimpleChannelInboundHandler`, `ChannelInboundHandlerAdapter`, and `ByteToMessageDecoder`.
5. Hand off `ByteBuf` to an outbound pipeline or worker pool without double release or use-after-release.
6. Explain why a correct reference count **does not automatically make ByteBuf thread-safe**, and why async tasks require queue/backpressure limits.
7. Handle `ByteBufHolder`, `DatagramPacket`, and TLS/TCP fragmentation considerations in buffer management.
8. Use `EmbeddedChannel`, the leak detector, and error/cancellation/timeout tests to verify ownership.
9. Build a TCP Echo example with `retainedDuplicate()`, error handling, and controlled resource cleanup.

## 2. Why does Netty need reference counting?

Java has a garbage collector, but that does not mean all I/O memory resources are managed efficiently simply by waiting for GC. Netty can use **direct memory**, **pooled allocators**, buffers sharing backing storage, and multiple codec layers to reduce allocation and copying on the hot data path.

Objects such as `ByteBuf` can implement `io.netty.util.ReferenceCounted`, so the application and pipeline **return usage rights** when the data is no longer needed:

```mermaid
flowchart LR
    A["Allocator / decoder creates ByteBuf<br/>initial refCnt usually = 1"] --> B["Single owner"]
    B --> C{"Keep or hand off?"}
    C -->|"retain()"| D["Add one ownership"]
    C -->|"transfer"| E["Receiving component takes responsibility"]
    D --> F["Each owner releases its own share"]
    E --> F
    F --> G{"refCnt reaches 0?"}
    G -->|"Not yet"| H["Contents still have valid owner"]
    G -->|"Yes"| I["Deallocate/recycle per implementation"]
```

For a normally allocated `ByteBuf`, the initial `refCnt` is usually **1**. Calling `retain()` increments the counter; calling `release()` decrements it. When the value reaches 0, the buffer is no longer valid to access and the allocator may reclaim/reuse the backing memory.

### Reference count does not tell how many Java references exist

Suppose:

```java
ByteBuf a = Unpooled.buffer(16);
ByteBuf b = a; // Only adds another Java variable pointing to the same object.
```

Two variables `a` and `b` do not mean `refCnt()==2`. Simply assigning a Java reference **does not call retain**; the reference count continues to be managed per the `ReferenceCounted` API and ownership contract.

Similarly, Java GC can still see the wrapper object, yet Netty needs to know **when the contents can be reclaimed**. An existing Java reference does not grant valid access rights if `refCnt` has dropped to 0.

## 3. The `ReferenceCounted` contract

Key APIs:

| API | Meaning | What it does not mean |
|---|---|---|
| `refCnt()` | Reference count value of the object per implementation | Not the number of threads using it or Java variables |
| `retain()` | Retains one additional valid reference | Does not copy contents, does not lock the buffer |
| `retain(int increment)` | Retains multiple additional references by a positive count | Does not mean multiple threads can mutate freely together |
| `release()` | Returns one reference | Does not necessarily free backing storage immediately if other references remain |
| `release(int decrement)` | Returns multiple references by a positive count | Not a "clean up just to be safe" tool if you don't know how many you own |
| `touch()` / `touch(hint)` | Supplies usage trace hints to leak detection tools when supported | Does not increment/decrement reference count |
| `ReferenceCountUtil.release(obj)` | Releases if the object supports `ReferenceCounted` | Does not automatically determine who truly owns the object |
| `ReferenceCountUtil.retain(obj)` | Retains if the object supports `ReferenceCounted` | Does not automatically duplicate data |

For a `ByteBuf`, after the counter drops to 0, many read/write operations will throw `IllegalReferenceCountException`. Do not rely on an implementation coincidentally allowing reads from recycled memory: that is an ownership bug that can expose data from another message.

### Typical sequence of reference counts

```text
Allocate buffer:       refCnt=1
retain():              refCnt=2
release():             refCnt=1    (not yet deallocated)
release():             refCnt=0    (final ownership terminates)
readByte() afterward:  invalid
```

The numbers illustrate a typical root buffer. For **derived buffers** like a retained slice, the internal model may use shared or independent reference-count wrappers; **do not infer a view's lifetime solely by printing a counter on the parent**. What must be maintained is valid ownership of each handed-over object/view.

## 4. Small demo: how does refCnt increment and decrement?

Standalone Java snippet for Netty 4.1.x:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class RefCntWalkthrough {
    private RefCntWalkthrough() {}

    public static void main(String[] args) {
        ByteBuf buffer = Unpooled.buffer(8);

        System.out.println("new: " + buffer.refCnt());   // 1
        buffer.writeInt(123456);

        buffer.retain();
        System.out.println("retain: " + buffer.refCnt()); // 2

        boolean deallocatedFirst = buffer.release();
        System.out.println("release #1: " +
            deallocatedFirst + ", refCnt=" + buffer.refCnt());

        // One reference still remains, so reading is allowed.
        System.out.println("int=" + buffer.getInt(0));

        boolean deallocatedLast = buffer.release();
        System.out.println("release #2: " +
            deallocatedLast + ", refCnt=" + buffer.refCnt());

        // Do not read/write buffer anymore after final ownership ends.
    }
}
```

Expected output for this buffer:

```text
new: 1
retain: 2
release #1: false, refCnt=1
int=123456
release #2: true, refCnt=0
```

This example illustrates when **the same flow controls both ownerships**. In a real system, only create an extra reference when there is **a specific reason and owner**, rather than calling `retain()` arbitrarily to dodge errors.

### Boolean return value of release

`release()` returns `true` when the operation brings the reference count to 0 and the object is deallocated per contract; it returns `false` if valid references remain. Do not use this boolean as a signal that "the message was sent successfully" or "the peer read it."

Common mistake:

```java
ByteBuf b = Unpooled.buffer(8);
b.release();
b.release(); // WRONG: extra release when refCnt is already 0.
```

The second release can throw `IllegalReferenceCountException`. **Do not solve this with `while (b.refCnt() > 0) b.release()` in application code**, because you might be stripping valid ownership from another component.

## 5. Ownership: distinguishing create, borrow, retain, and transfer

Every message should have an ownership contract:

| Scenario | Who owns it at this step? | Who releases? |
|---|---|---|
| `allocator.buffer()` returns new ByteBuf | Caller that created the buffer | Caller, **unless** ownership is transferred |
| Handler receives inbound and **consumes** without forwarding | Handler | Handler releases manually or uses appropriate auto-release |
| Handler calls `ctx.fireChannelRead(msg)` | Ownership transfers to downstream | Downstream component that consumes or forwards further |
| Handler needs a copy to use after callback | Handler creates new ownership via `retain` or `copy` | Handler/async task releases the held instance |
| Successful `writeAndFlush(msg)` handoff to pipeline | Outbound pipeline/transport | Outbound handling component per contract |
| Application holds ByteBuf in an unwritten queue | The application itself | Application releases on send failure, cancellation, timeout, or close |
| Decoder emits `out.add(retainedSlice)` | Downstream receives a valid reference | Final consuming handler |
| `EmbeddedChannel.readOutbound()` returns ByteBuf | Test receiving the message | Test releases after asserting |

The key point is that **ownership transfer** and **retained sharing** are different.

**Transfer:** party A hands the object to party B, after which A no longer uses/releases the handed-over object. Transferring does not necessarily increment `refCnt`.

**Share:** A still needs to use it while B also needs to use it. A must ensure an independent reference/lifetime for B, such as `retain()`/`retainedDuplicate()` or `copy()`, and then each owner handles its own reference.

### Example of two owners

```text
Handler receives inbound ByteBuf
    |
    +-- Keep for further analysis (owner A)
    |
    +-- retain() -> hand off to outbound (owner B)
        |
        +-- outbound completes -> release B's share

When owner A finishes -> release A's share
```

If the handler is `SimpleChannelInboundHandler<ByteBuf>` with auto-release, the framework itself will release the inbound share after `channelRead0`. Therefore, when the handler wants to echo the input without copying, it must create a **retained reference** for outbound before the callback ends.

## 6. `retain()` preserves lifetime, it does not create a copy

`retain()` grants **additional ownership of existing data**. There is no guarantee that backing storage is duplicated.

```java
ByteBuf data = Unpooled.copiedBuffer(
    "hello", java.nio.charset.StandardCharsets.UTF_8
);

data.retain();    // Two valid references to the contents.
try {
    // Read data via a reference that is still valid.
    System.out.println(data.toString(
        java.nio.charset.StandardCharsets.UTF_8
    ));
} finally {
    data.release(); // Return the additionally retained reference.
    data.release(); // Return the initial reference.
}
```

This snippet merely illustrates two ownerships managed **in the same method**. In real code, not every branch has two releases in one place. When a reference is transferred to another component, **the new owner** is responsible for releasing it.

### Why doesn't retain solve thread safety?

Two threads can hold two valid references to the same data, yet calling `readByte()` on **the very same ByteBuf object** can still concurrently mutate `readerIndex`. Even `duplicate()` with separate indices can still share contents: if one thread writes bytes and another reads the same region, reference counting does not provide the necessary synchronization.

Best practices:

- Use a `byte[]`/`copy()` snapshot if you need independent, stable content across threads.
- If using a shared backing buffer for performance, enforce **no concurrent writes**, which executor owns the indices, and when to release.
- When an async task needs to read after a callback, retain a reference before the callback ends and release in `finally`.
- Bound queues/tasks; a valid reference can keep data alive **for too long** if the owner never completes.

## 7. `release()` and release mistakes

`release()` is an operation to **return ownership**, not "immediately wipe bytes." With a pooled allocator, the memory region may be returned to the pool; that does not mean zero-filling or scrubbing secrets.

Common mistakes:

1. **Double release:** two handlers both assume they are the owner and both release one reference.
2. **Use-after-release:** continuing `getBytes`/`readByte` after `refCnt` has dropped to 0.
3. **Missing release:** receiving a ByteBuf, consuming it, and neither forwarding nor releasing.
4. **Retain without paired release:** calling retain before offloading, then skipping release when the task is cancelled, rejected, or throws an exception.
5. **Release too early:** creating an unretained slice, passing it to an asynchronous handler, and releasing the parent before the receiver reads.
6. **Release wrong object:** releasing a `ByteBufHolder` and also releasing its `content()` without extra ownership.
7. **"Cleanup by refCnt":** seeing a large refCnt and calling release repeatedly down to 0, accidentally breaking another owner's lifetime.

**Do not use `ReferenceCountUtil.safeRelease(obj)` as a way to hide every ownership exception.** That method is helpful on certain defensive cleanup paths and can log errors, yet if abused to swallow double releases, the bug remains. You must track down the source of ownership and pair its release.

### Why is finally needed?

Because any processing block can fail:

```java
ByteBuf own = allocator.buffer();
try {
    encodePayload(own);
    processLocally(own);
} finally {
    own.release();
}
```

`allocator`, `encodePayload`, and `processLocally` are illustrative components. This pattern is correct if **ownership remains with this method** across both calls. If `processLocally` already transferred the buffer to the outbound pipeline, `finally` must not release the same ownership again; you must change the ownership design, such as allocating another buffer or using an explicit transfer flag.

## 8. `SimpleChannelInboundHandler` and automatic release

One of Netty's most important features is `SimpleChannelInboundHandler<I>`. For matching message types, the handler is normally constructed with **`autoRelease=true`** (the default).

Example:

```java
public final class ConsumeHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                ByteBuf message) {
        int size = message.readableBytes();
        System.out.println("consumed " + size + " bytes");
        // DO NOT call message.release() here.
    }
}
```

When `channelRead0` returns, `SimpleChannelInboundHandler` releases the inbound message it processed via its auto-release mechanism. Therefore, **do not manually release again** if you only consume it inside the callback.

### Mistake 1: releasing again

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf message) {
    process(message);
    message.release(); // WRONG with default autoRelease=true.
}
```

After the method returns, the framework performs its release, causing a double release if no other owner exists.

### Mistake 2: forwarding without retaining

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf message) {
    ctx.fireChannelRead(message); // DANGEROUS with autoRelease=true.
}
```

If the message will be processed after the callback by another handler/executor, auto-release may invalidate the message before downstream uses it. The intentional approach:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf message) {
    ctx.fireChannelRead(message.retain());
    // autoRelease will return this handler's inbound reference.
    // Downstream receives the newly retained ownership.
}
```

**Alternative options:** use `ChannelInboundHandlerAdapter` for full control over handing off the message, or construct `SimpleChannelInboundHandler` with a different `autoRelease` setting if that is an explicit contract. Do not let both mechanisms release the same ownership.

### Exceptions and auto-release

`SimpleChannelInboundHandler` releases an accepted message through a `finally` path, even if `channelRead0` throws an exception in normal cases. However, if before failing you created an additional retained reference and handed it to a task/queue, **that extra reference still needs its own cleanup**. Auto-release does not free every subsequently created ownership.

## 9. `ChannelInboundHandlerAdapter`: you must manage the message yourself

`ChannelInboundHandlerAdapter` does not automatically release messages that a subclass **consumes**. If overriding `channelRead`, there are three clear options:

**A. Forward ownership:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object message) {
    // Observe only; do not keep.
    ctx.fireChannelRead(message); // Downstream takes over.
}
```

**B. Consume and release:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object message) {
    try {
        processMessage(message);
    } finally {
        ReferenceCountUtil.release(message);
    }
}
```

`processMessage` here is a synchronous application-defined function; it must not silently transfer ownership and still let `finally` release it.

**C. Partially consume then hand off to another owner:** conditional design. If the message is forwarded, do not release the transferred share. If an error branch prevents forwarding, release the old ownership so it does not leak.

`ReferenceCountUtil.release(message)` accepts `Object`; for messages implementing `ReferenceCounted` it releases accordingly, while ordinary objects like `String` require no release. This helps handlers receiving multiple message types, but **does not tell you whether the handler is the true owner**.

## 10. Outbound write: transferring ownership to the pipeline

When the application creates a `ByteBuf` and sends it:

```java
ByteBuf request = channel.alloc().buffer();
request.writeBytes("hello".getBytes(
    java.nio.charset.StandardCharsets.UTF_8
));

ChannelFuture write = channel.writeAndFlush(request);
write.addListener((ChannelFutureListener) done -> {
    if (!done.isSuccess()) {
        System.err.println("Write failed: " + done.cause());
    }
});

// DO NOT call request.release() after handing off to the outbound pipeline.
```

Netty and outbound handlers take over the message per the pipeline contract. When the write succeeds or fails, the appropriate transport/handler is responsible for freeing the data it owns. **Do not release the buffer again in a write listener merely because the Future failed.**

Watch out for two cases:

- If `request` is still in an **application-owned queue** and has not been passed to `write`, the application still owns it and must clean it up on timeout/close.
- If an outbound handler **creates a new buffer** from the incoming buffer, you must decide clearly who releases the input and who owns the output. A custom handler must not rely on guessing that Netty will release every intermediate message if it intercepted the message before it reached the transport.

### Write Future is not a peer ACK

`writeFuture.isSuccess()` only reports that the write operation completed per Netty's contract. It does not mean the TCP peer read it, the decoder processed it, TLS verified it, or business logic committed the data. If the application requires confirmation, you must design a response/ACK with request ID, timeout, and idempotency.

### Backpressure cannot be fixed with retain

When a peer reads slowly, the outbound queue can accumulate. If the application keeps calling `retain()` or allocating new buffers without bounds, `refCnt` can remain valid at all times while memory still grows. You must use `channel.isWritable()`, `channelWritabilityChanged(...)`, write-buffer watermarks, in-flight/byte limits, and producer throttling mechanisms.

## 11. `slice`, `duplicate`, `copy`, and retained versions

`ByteBuf` view/copy APIs are easily confused with `retain`.

| API | Can share backing bytes? | Performs new retain ownership? | Points to remember |
|---|---|---|---|
| `slice(index, length)` | Yes | Does not auto-retain | View has own indices; lifetime depends on backing storage |
| `readSlice(length)` | Yes | Does not auto-retain | Source advances `readerIndex`; view does not retain lifetime |
| `duplicate()` | Yes | Does not auto-retain | View's indices are independent; contents normally shared |
| `retainedSlice(index, length)` | Yes | Yes | For views needing an independent lifetime |
| `readRetainedSlice(length)` | Yes | Yes | Source advances `readerIndex`; downstream has a valid reference |
| `retainedDuplicate()` | Yes | Yes | View of contents with retained ownership |
| `copy()` | No (copies data into new buffer) | Creates independent buffer, usually initial `refCnt` 1 | Must release the new buffer |
| `retain()` | Same existing data | Yes | Does not copy, does not give separate indices if using same object |

A safe example:

```java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDE", java.nio.charset.StandardCharsets.US_ASCII
);

ByteBuf child = parent.retainedSlice(1, 3); // "BCD".
try {
    // Release parent's owner.
    parent.release();

    // child has retained ownership so it can continue reading.
    System.out.println(
        child.toString(java.nio.charset.StandardCharsets.US_ASCII)
    );
} finally {
    child.release(); // Return retained view's ownership.
}
```

With an unretained `slice()`, releasing the parent before using the view can invalidate the view. With `copy()`, contents are copied and have an independent lifetime; copying costs more but is easier to reason about when passing across executors.

**Do not assume `parent.refCnt()` and `child.refCnt()` must always equal a specific number.** Derived buffers may manage reference counts and wrappers differently across APIs/implementations; design around the lifetime contract rather than writing business logic that guesses from each view's counter.

### Sharing contents does not mean thread-safe

`retainedDuplicate()` gives a view with separate indices, yet **does not guarantee an independent byte snapshot**. If parent and child both write to backing storage from two threads, data races can occur. To process an immutable snapshot on a worker pool, use `copy()`/`byte[]` or enforce a no-concurrent-writes rule.

## 12. TCP decoders and cumulation ownership

TCP is a **byte stream**: each `channelRead` does not correspond to one complete message. `ByteToMessageDecoder` retains incomplete bytes in **cumulation** and invokes `decode(...)` as more bytes arrive.

An illustrative length-field decoder:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class LengthFrameDecoder extends ByteToMessageDecoder {
    private static final int HEADER = 4;
    private static final int MAX_PAYLOAD = 1024;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        if (in.readableBytes() < HEADER) {
            return;
        }

        int n = in.getInt(in.readerIndex());
        if (n < 0 || n > MAX_PAYLOAD) {
            throw new CorruptedFrameException("Invalid length: " + n);
        }

        if (in.readableBytes() - HEADER < n) {
            return;
        }

        in.skipBytes(HEADER);
        // retained view: downstream can still use it when decoder
        // continues processing / releases its cumulation.
        out.add(in.readRetainedSlice(n));
    }
}
```

Key distinctions:

- `in` is the buffer managed by the decoder; **do not manually release `in`** in `decode(...)` as that breaks the framework's cumulation handling.
- `out.add(in.readRetainedSlice(n))` emits a message with valid ownership for downstream.
- Downstream consuming the `ByteBuf` must release it or transfer ownership onward; if using `SimpleChannelInboundHandler<ByteBuf>`, auto-release handles the received inbound share.
- If you replace `readRetainedSlice(n)` with `readSlice(n)` and emit the view, its lifetime may be insufficient once cumulation is freed.
- If the protocol length comes from the peer, you must cap the length and prevent unbounded payload/overflow issues, even when reference counting is correct.

**Prefer the built-in `LengthFieldBasedFrameDecoder`** for matching formats rather than writing a custom decoder solely for experimentation. When writing a custom one, test fragmented headers/payloads, multiple frames in one buffer, oversized frames, and closing while incomplete bytes remain.

## 13. Async handoff: keeping ByteBuf past the callback

A worker pool task may need to process a payload longer than the lifetime of `channelRead0`. Wrong approach:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerPool.execute(() -> {
        // WRONG: SimpleChannelInboundHandler may have released msg
        // before the worker runs.
        inspectPayload(msg);
    });
}
```

Here `workerPool` and `inspectPayload` are purely illustrative identifiers.

### Approach 1: byte[] snapshot with no dependence on inbound reference count

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot);

    try {
        boundedExecutor.execute(() -> {
            // Only uses the application-owned snapshot.
            Result result = process(snapshot);

            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    acceptResult(ctx, result);
                }
            });
        });
    } catch (RejectedExecutionException rejected) {
        ctx.close();
    }
}
```

`Result`, `boundedExecutor`, `process`, and `acceptResult` are application-defined. The snapshot can be used after inbound auto-release. **However, the snapshot queue must still be bounded**, and the completion callback must handle errors, close, timeouts, and executor shutdown. In an application with per-Channel state, update state only on one explicit owner executor.

### Approach 2: retainedDuplicate and finally in the worker

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf held = msg.retainedDuplicate();

    try {
        boundedExecutor.execute(() -> {
            try {
                // Worker only reads, does not concurrently mutate backing bytes.
                inspectPayload(held);
            } finally {
                held.release(); // Each task returns its own reference.
            }
        });
    } catch (RejectedExecutionException rejected) {
        held.release(); // Task was rejected; old owner cleans up retained part.
        ctx.close();
    }
    // SimpleChannelInboundHandler auto-releases the original msg.
}
```

With this approach:

- `retainedDuplicate()` must be created **before** the callback finishes.
- If submission is rejected, the catch branch releases the retained reference.
- If the task is accepted, the worker releases in `finally` even if processing fails.
- Do not release `held` again on the EventLoop after handing it off to the worker.
- Do not mutate indices/backing storage from the EventLoop while the worker is reading the view.
- On shutdown, tasks waiting in the queue that are discarded **without running** will not execute `finally`; you need a cancellation/release policy at the queue owner. That is why you should not blindly call `shutdownNow()` and discard the list of unexecuted `Runnable`s if each `Runnable` holds a reference.

### Relationship between refCnt and EventLoop

`retain/release` solves lifetime, **not** event-loop blocking. Do not wait for a task to finish using `future.sync()` or `CountDownLatch.await()` inside `channelRead0`. Let the EventLoop continue I/O and use callbacks/`ctx.executor().execute(...)` for completion. Queues, memory budgets, and in-flight counts must be bounded.

## 14. TCP Echo example: retainedDuplicate with inbound auto-release

The following program uses **Netty 4.1.x**, Java NIO transport, and runs a TCP server/client on IPv4 loopback in the same JVM. It shows how the server echoes back the exact payload without keeping an inbound reference that `SimpleChannelInboundHandler` auto-releases.

Protocol: each frame consists of a **4-byte length header** (big-endian) and a UTF-8 payload, with bounded length. The server echoes the payload, and the client verifies the response. The snippet requires the appropriate Netty 4.1.x dependency in the Java project.

Create `ReferenceCountedEchoDemo.java`:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.util.CharsetUtil;

import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class ReferenceCountedEchoDemo {
    private ReferenceCountedEchoDemo() {}

    private static void installFraming(SocketChannel ch) {
        ch.pipeline()
            // Inbound: [length:4 bytes][payload] -> payload ByteBuf
            .addLast(new LengthFieldBasedFrameDecoder(
                1024, 0, 4, 0, 4
            ))
            // Outbound: payload ByteBuf -> [length:4 bytes][payload]
            .addLast(new LengthFieldPrepender(4));
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        EventLoopGroup clients = new NioEventLoopGroup(1);

        Channel listener = null;
        Channel client = null;
        CountDownLatch replyReceived = new CountDownLatch(1);

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installFraming(ch);
                        ch.pipeline().addLast(new RetainedEchoHandler());
                    }
                });

            // OS picks an available local port.
            listener = server.bind("127.0.0.1", 0).sync().channel();
            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();

            Bootstrap bootstrap = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installFraming(ch);
                        ch.pipeline().addLast(
                            new ClientReplyHandler(replyReceived)
                        );
                    }
                });

            client = bootstrap.connect("127.0.0.1", port)
                .sync()
                .channel();

            ByteBuf payload = client.alloc().buffer();
            payload.writeCharSequence("hello netty", CharsetUtil.UTF_8);

            // Ownership of payload transfers to outbound pipeline.
            client.writeAndFlush(payload)
                .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);

            // Wait in demo's main thread, not inside EventLoop.
            if (!replyReceived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("No echo reply in time");
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clients.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class RetainedEchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf inbound) {
            System.out.printf(
                "Server inbound: readable=%d refCnt=%d%n",
                inbound.readableBytes(), inbound.refCnt()
            );

            // Handler will auto-release inbound when callback finishes.
            // Echo needs its own reference going through outbound pipeline.
            ByteBuf outbound = inbound.retainedDuplicate();

            ctx.writeAndFlush(outbound)
                .addListener((ChannelFutureListener) written -> {
                    if (!written.isSuccess()) {
                        System.err.println(
                            "Echo write failed: " + written.cause()
                        );
                        written.channel().close();
                    }
                });

            // Neither outbound.release() nor inbound.release() here.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable error) {
            System.err.println("Server child error: " + error);
            ctx.close();
        }
    }

    private static final class ClientReplyHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        private final CountDownLatch received;

        ClientReplyHandler(CountDownLatch received) {
            this.received = received;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf reply) {
            System.out.println(
                "Client got: " + reply.toString(CharsetUtil.UTF_8)
            );
            received.countDown();
            // reply is auto-released after callback.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable error) {
            System.err.println("Client error: " + error);
            ctx.close();
        }
    }
}
```

Illustrative output:

```text
Server inbound: readable=11 refCnt=1
Client got: hello netty
```

The `refCnt=1` value in the log is just a **typical example** for a new inbound message; do not hardcode that assertion for every derived buffer/allocator. What matters is:

1. The inbound ByteBuf is emitted to the handler by the decoder with valid ownership.
2. `SimpleChannelInboundHandler<ByteBuf>` auto-releases inbound when `channelRead0` completes.
3. `inbound.retainedDuplicate()` creates retained ownership for the outbound echo.
4. `ctx.writeAndFlush(outbound)` hands over outbound ownership to the pipeline.
5. `LengthFieldPrepender` encodes the outbound frame without altering the cleanup requirement of an already handed-over message.
6. The client processes data **only inside the callback**, without holding `reply` after auto-release.
7. `sync()`/`CountDownLatch.await(...)` are used only on the `main` thread for the demo, not blocking the EventLoop.
8. Production code must additionally handle TLS, timeouts, authentication, quotas, and slow-client/backpressure policies.

**Do not modify the demo** by calling `release()` inside the write listener on error. If you want an independent copy of contents instead of a shared view, use `inbound.copy()` and pass that copy to outbound with clear ownership.

## 15. Simple test: release to 0 and do not use after release

A basic check without needing sockets:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class RefCntBasicsCheck {
    private RefCntBasicsCheck() {}

    public static void main(String[] args) {
        ByteBuf buf = Unpooled.buffer(4);
        buf.writeInt(42);

        if (buf.refCnt() != 1) {
            throw new AssertionError("Expected initial refCnt=1");
        }

        buf.retain();
        if (buf.refCnt() != 2) {
            throw new AssertionError("Expected refCnt=2");
        }

        boolean first = buf.release();
        if (first || buf.refCnt() != 1 || buf.getInt(0) != 42) {
            throw new AssertionError("First release was incorrect");
        }

        boolean second = buf.release();
        if (!second || buf.refCnt() != 0) {
            throw new AssertionError("Final release was incorrect");
        }

        // Do not attempt to use buf to write requests anymore.
    }
}
```

This test does not call `release()` a third time because correct behavior **does not require intentionally throwing an exception**; if you want to verify double-release errors in a dedicated test, explicitly catch `IllegalReferenceCountException` and do not continue using the buffer. Never put an error-inducing test in the production request path.

## 16. EmbeddedChannel: testing autoRelease

`EmbeddedChannel` lets you run a pipeline in memory and verify `refCnt`/handler behavior. The example below uses a handler that consumes inbound ByteBuf without forwarding:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.CharsetUtil;

import java.util.concurrent.atomic.AtomicInteger;

public final class AutoReleaseEmbeddedCheck {
    private AutoReleaseEmbeddedCheck() {}

    public static void main(String[] args) {
        AtomicInteger processed = new AtomicInteger();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(ChannelHandlerContext ctx,
                                            ByteBuf msg) {
                    if ("PING".equals(msg.toString(CharsetUtil.UTF_8))) {
                        processed.incrementAndGet();
                    }
                    // By default the framework auto-releases msg.
                }
            }
        );

        ByteBuf inbound = Unpooled.copiedBuffer(
            "PING", CharsetUtil.UTF_8
        );

        try {
            // Transfer ownership to EmbeddedChannel/pipeline.
            channel.writeInbound(inbound);
            channel.runPendingTasks();

            if (processed.get() != 1 || inbound.refCnt() != 0) {
                throw new AssertionError(
                    "Expected one processed inbound and final release"
                );
            }
        } finally {
            channel.finishAndReleaseAll();
            // Do not call inbound.release(): ownership was transferred.
        }
    }
}
```

With a newly created root buffer without extra retains, after `SimpleChannelInboundHandler` consumes it, `refCnt` returns to 0. This is a **unit test for pipeline and ownership**, not proof of real TCP accept/transport behavior or that direct-memory leaks can never occur.

### Testing when a handler forwards with retained ownership

A good variant: `SimpleChannelInboundHandler<ByteBuf>` creates `retainedDuplicate()` and calls `ctx.writeAndFlush(...)`. Retrieve outbound from `EmbeddedChannel.readOutbound()`, inspect contents, and **release outbound in `finally`**. The test itself is now the owner of the read outbound message.

If `readOutbound()` is not called, `EmbeddedChannel.finishAndReleaseAll()` can clean up items remaining in the inbound/outbound queues. That does not replace the responsibility to release messages **already read out** and held by the test.

## 17. Async tasks, cancellation, and hidden memory leaks

A real-world scenario:

```text
EventLoop receives ByteBuf
  -> retain() because worker needs to process
  -> enqueue worker task
  -> client disconnects
  -> application cancels request
  -> task still sits in queue or is discarded
  -> who releases the retained reference?
```

If nobody takes responsibility, `refCnt` stays above 0 and data can linger long after disconnect. Therefore, every task holding a ByteBuf needs an explicit lifecycle:

| Scenario | Ownership of retained buffer |
|---|---|
| Submit succeeds, task runs to completion | Task releases in `finally` |
| Submit is rejected | Caller releases retained buffer immediately |
| Task throws exception | Task releases in `finally` |
| Task is cancelled before running | Queue/task owner must release via cancellation mechanism |
| Queue is cleared or `shutdownNow()` drops queued tasks | Component managing executor must clean up unrun tasks |
| Channel closes before task finishes | Task must not write back to old Channel; must still release reference |
| Retry on a new Channel | Do not automatically reuse a ByteBuf handed off in an earlier attempt without proper ownership |

**A bounded worker queue** can still hold large references. You need quotas **on both task count and bytes**, deadlines/cancellation, and limits on unsent results. Do not use `Thread.sleep` or `Future.sync()` on the EventLoop to wait for workers.

### A safe option for cross-thread

If data is small, copy into `byte[]` or an immutable DTO and pass to the executor:

```java
byte[] snapshot = new byte[msg.readableBytes()];
msg.getBytes(msg.readerIndex(), snapshot);

workerPool.execute(() -> {
    // Does not retain the inbound ByteBuf.
    process(snapshot);
});
```

`workerPool` and `process` are application-defined components. This avoids extra inbound retain/release, yet **still requires managing `byte[]` quotas** and errors when the pool rejects tasks.

## 18. ByteBufHolder and DatagramPacket: do not release both wrapper and content

Some Netty messages are **`ByteBufHolder`**: they contain `ByteBuf content()` and implement `ReferenceCounted` to manage the content's lifecycle. Examples: `DatagramPacket` in UDP, and HTTP messages such as `FullHttpRequest` and `FullHttpResponse`.

UDP handler example:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx,
                            DatagramPacket packet) {
    int size = packet.content().readableBytes();
    System.out.println("UDP bytes=" + size);

    // Create a retained view for the outbound reply.
    ByteBuf echo = packet.content().retainedDuplicate();

    ctx.writeAndFlush(new DatagramPacket(echo, packet.sender()))
        .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);

    // SimpleChannelInboundHandler<DatagramPacket> auto-releases packet.
    // DO NOT call packet.release() or packet.content().release() here.
}
```

This snippet belongs inside `SimpleChannelInboundHandler<DatagramPacket>`; import `DatagramPacket`, `ByteBuf`, and `ChannelFutureListener`. `packet.sender()` is the remote endpoint of the **just-received UDP packet**, not necessarily `channel.remoteAddress()`.

Notes:

- `packet.release()` releases ownership of holder/content per contract; do not also call `packet.content().release()` unless you hold a separate retained owner.
- Once outbound accepts `new DatagramPacket(echo, recipient)`, ownership of the holder and content transfers to the pipeline.
- UDP preserves datagram boundaries, yet does not guarantee delivery, ordering, or peer authentication. Proper reference counting does not solve those protocol problems.
- When using `FullHttpRequest`, do not retain `request.content()` separately after the callback if the request will be auto-released; to keep it, copy/retain and follow ownership rules.

**Rule for holders:** define ownership at **the message level moving through the pipeline**. Extra releases on inner content after releasing the holder without an extra reference will cause a double release.

## 19. Reference counting in a TLS pipeline

`SslHandler` processes TLS records and passes encrypted/decrypted data through the pipeline. It maintains per-connection state and buffers. Business handler authors must still follow `ByteBuf` ownership **on the messages their handlers receive and emit**.

Architectural example:

```text
Inbound:
socket -> SslHandler -> frame decoder -> business handler

Outbound:
business handler -> frame encoder -> SslHandler -> socket
```

- TCP `channelActive` does not prove a TLS handshake succeeded; monitor `handshakeFuture()`/corresponding events.
- A new `SslHandler` should be created for **each Channel**; do not share one instance holding TLS state across connections.
- If a business handler keeps a plaintext `ByteBuf` for an async task, it must still copy/retain and release properly even though `SslHandler` already decrypted it.
- TLS introduces extra buffers and overhead; a program with zero ByteBuf leaks can still consume large amounts of memory if pending writes, handshakes, and application queues are unbounded.
- Do not use `retain()` to try to "keep" a TLS connection alive after the Channel has closed. Byte lifetime and Channel/protocol lifetime are distinct.

## 20. Leak detection and how to investigate

Netty provides `ResourceLeakDetector` to help find `ByteBuf` objects forgotten without being released. Detection levels can be configured via system properties or APIs depending on the Netty version.

Example during development/testing (one configuration option):

```text
-Dio.netty.leakDetection.level=advanced
```

Or in test startup code:

```java
ResourceLeakDetector.setLevel(
    ResourceLeakDetector.Level.ADVANCED
);
```

`ResourceLeakDetector` requires importing `io.netty.util.ResourceLeakDetector`. `PARANOID` level increases visibility during focused debugging but incurs significant overhead; avoid enabling heavy modes everywhere in production without measuring cost.

### What does leak detector detect and not detect?

- It helps observe **suspected leaks from missing releases**, potentially with stack/access records depending on sampling and configuration.
- It does not prove code is leak-free if a single test run emits no warnings; detection depends on lifecycle/GC/sampling.
- It does not prove the absence of double releases or races. Use-after-release bugs typically surface via `IllegalReferenceCountException` or other tests/diagnostics.
- It does not track every byte in application queues or guarantee total memory is bounded; buffers with valid `refCnt > 0` held for too long can still drive up memory.
- Whenever a `ByteBuf` is allocated from Netty's allocator, reference counting/lifetime must be controlled even if the leak detector stays silent.

### Using touch to add ownership trails

`ReferenceCounted.touch(hint)` and `ReferenceCountUtil.touch(msg, hint)` can help record where ownership was transferred:

```java
ByteBuf retained = inbound.retainedDuplicate();
retained.touch("handoff to async parser");

// ... transfer ownership to worker ...
// Worker after processing:
retained.release();
```

`touch` does not change `refCnt`; it is a diagnostic hint when leak tracking is configured. Avoid putting passwords, tokens, encryption keys, or sensitive payloads into hints/logs.

### A practical leak investigation checklist

1. Find the exact point where the buffer is **allocated** and identify its initial owner.
2. Trace every `retain`, `retainedSlice`, `retainedDuplicate`, `copy`, and insertion into queues/tasks.
3. Classify every execution branch: success, failure, timeout, cancel, reconnect, close, rejected task, shutdown.
4. Identify every **ownership transfer** via `fireChannelRead`, `out.add`, `writeAndFlush`, `EmbeddedChannel.readInbound/readOutbound`.
5. Count each ownership created and its corresponding release point; do not count Java references.
6. Use the leak detector, unit tests, integration tests, and memory/direct-memory metrics to narrow down the issue.
7. Verify no tasks/queues retain buffers once a Channel has closed or a component has shut down.
8. After fixing, run sustained load tests and failure scenarios, not only happy paths.

## 21. RefCnt, pooling, and the impact of backpressure

Not all memory issues are caused by forgotten `release()` calls:

```text
Producer -> application queue -> handler -> Netty outbound -> OS socket
               |                  |              |
             retained          encoded         pending
             buffers           buffers         bytes
```

If a client reads slowly, pending outbound data can pile up. If the producer keeps allocating new ByteBufs and the application's queue retains ownership of them, each buffer's `refCnt` may be completely valid while total buffer count keeps climbing.

Signals and limits to use:

- `channel.isWritable()` and `channelWritabilityChanged(...)`: indicate Netty wants the producer to throttle outbound writes.
- `WRITE_BUFFER_WATER_MARK`: low/high thresholds for pending outbound managed by Netty; **not a hard memory ceiling**.
- Message/byte quotas waiting in **application queues**, **worker queues**, and **response reorder buffers**.
- Timeouts/idempotent cleanup of pending requests when a connection drops.
- Heap/direct memory/allocator statistics and throughput metrics, instead of only looking at a single buffer's `refCnt()`.

**Do not confuse `ByteBuf.isWritable()` with `Channel.isWritable()`.** `ByteBuf.isWritable()` tells whether the buffer still has room between `writerIndex` and capacity; `Channel.isWritable()` tells whether the Channel can accept more pending outbound writes. Increasing `ByteBuf.capacity()` will not make the network transmit faster when a client is slow.

## 22. Thread safety: valid refCnt can still corrupt data

Suppose two threads hold a shared `ByteBuf` with a valid reference count, yet concurrently modify `writerIndex` or write into the backing bytes. This is a **concurrency** issue, not a lifetime issue.

```java
ByteBuf shared = /* A buffer with valid owners */;

// Do not do this without synchronization/ownership:
threadA.execute(() -> shared.writeByte(1));
threadB.execute(() -> shared.writeByte(2));
```

The two tasks can race on `writerIndex`, contents, and ordering. Solutions:

1. Create an independent snapshot/copy per task where appropriate.
2. Have only one `EventLoop`/handler executor own mutable objects, with other threads sending immutable commands back to the owner.
3. If sharing is required, use an appropriate synchronization strategy and API; avoid long locks/waits on the EventLoop.
4. For retained views, distinguish **independent indices** from **shared backing bytes**.
5. When async completion arrives after `channelInactive`, check that the Channel is still active, check generation/request ID, and release the buffer even if the response is discarded.

**Reference counting only protects lifetime per contract; it does not protect read/write ordering or business state.**

## 23. Common anti-patterns

| Anti-pattern | Cause / consequence | Fix |
|---|---|---|
| `ByteBuf b = a` assuming refCnt increases | Java assignment does not retain | Only retain when genuinely adding an owner |
| `release()` right after `writeAndFlush(buf)` | Possible double release / invalid buffer | Transfer ownership to outbound |
| `SimpleChannelInboundHandler` manually `release`s input | Framework also auto-releases | Let framework release inbound share |
| `ChannelInboundHandlerAdapter` consumes without releasing | Reference leak | Release in `finally` if not forwarding |
| `ctx.fireChannelRead(msg)` from auto-release Simple handler | Downstream may receive invalidated data | `retain` for downstream or use adapter with transfer |
| Using `readSlice` after parent release | View does not retain lifetime | `readRetainedSlice` or `copy` |
| `retainedDuplicate()` without releasing | New reference leaks | Identify owner and release |
| Calling `retain()` to "fix" `IllegalReferenceCountException` without clear owner | Hides root ownership bug | Trace release/transfer paths |
| Calling `release` repeatedly until `refCnt=0` | May free another owner's right | Only release the share you own |
| Using `safeRelease` to mask double release | Bug remains unresolved | Fix the ownership path |
| Holding ByteBuf in unbounded executor queue | Memory grows despite valid refCnt | Bounded queue and cancel/release |
| `shutdownNow` discarding tasks holding ByteBuf | Tasks never execute `finally` | Clean up discarded tasks |
| Copying to a new buffer and forgetting to release the copy | New buffer has its own ownership | Release copy when done |
| Releasing both `DatagramPacket` and `packet.content()` | May double-release the same data | Manage at holder level or explicit extra owner |
| Worker and EventLoop both mutating ByteBuf | Race despite valid reference count | Immutable snapshot or ownership confinement |
| Logging payload/buffer after release | Use-after-release; possible data exposure | Log metadata before release, control PII |
| Attempting release in every error callback regardless of ownership | Double release / hides flow | Track transfer and terminal state |
| Using write future success as proof peer processed request | Confuses I/O with business ACK | Use explicit response/request ID |
| Treating `clear()` as freeing/wiping buffer contents | Resets indices, neither releases nor zero-fills | Use release for lifetime, scrubbing per security policy |
| Ignoring partial frame reads in TCP | Decoder may hold cumulation too long or emit bad output | Length caps, idle timeouts, and proper ownership |

## 24. Hands-on exercises

### Exercise A — Draw the ownership graph

A handler receives a `ByteBuf` that is auto-released after the callback. The handler wants both to store the payload in an asynchronous task and to echo it back to the peer. Describe how many ownerships are needed and who releases each:

- The handler's inbound message.
- The reference held for the worker task or copied snapshot.
- The reference handed off to the outbound pipeline.

Explain why a single `retain()` can be insufficient if **two independent owners** need it after the callback, and when copying helps avoid data races.

### Exercise B — Find the double release

Given the code:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf buf) {
    ctx.writeAndFlush(buf);
    buf.release();
}
```

In a default `SimpleChannelInboundHandler<ByteBuf>`, point out the erroneous releases and rewrite it using `retainedDuplicate()`/`copy()`, or choose an adapter handler with explicit ownership transfer.

### Exercise C — Handoff to an executor

Write two approaches allowing a worker to process a payload after the callback:

1. `byte[]` snapshot, holding no inbound reference.
2. `retainedDuplicate()`, with the worker calling `release()` in `finally`.

Test pool rejection, task throwing an error, task cancelled before execution, and Channel closure. Which approach needs special cleanup when `shutdownNow` discards queued `Runnable`s?

### Exercise D — Fragmented frame

Using `EmbeddedChannel` with `LengthFrameDecoder`, send 2 header bytes, the remaining 2 header bytes, part of the payload, and the rest of the payload sequentially. Emit output only when the frame is complete. Check the output's `refCnt` and release it in the test upon retrieval, without releasing the decoder-owned cumulation.

### Exercise E — HTTP/UDP holder

Practice with `DatagramPacket` or `FullHttpRequest`. Distinguish releasing the holder from releasing the content; create a retained copy/view for use after the callback. Explain why you must not release both the wrapper and content twice without extra ownership.

### Exercise F — Debugging memory with a slow-reading client

Create a bounded producer emitting large messages to a slow-reading TCP client. Monitor `channel.isWritable()`, pending outbound, queue depth, allocator memory, and sample `refCnt`. Demonstrate that memory can rise because **buffers are validly retained for too long**, not necessarily due to a missing-release leak.

### Exercise G — Testing the echo handler

Run `ReferenceCountedEchoDemo`, then use `EmbeddedChannel` with an equivalent `RetainedEchoHandler`. Retrieve the outbound `ByteBuf`, verify the payload, and release it in `finally`. Ensure the input is auto-released while the outbound stays valid until the test finishes checking it.

### Quick questions and answers

1. **Does `refCnt()==2` mean two Java threads are reading?** No; it is a counter per the ownership contract.
2. **Does `retain()` copy bytes?** No.
3. **Does `release() == true` mean the peer received the data?** No; it indicates the object was deallocated after the final release.
4. **Does `SimpleChannelInboundHandler<ByteBuf>` auto-release?** By default yes, for messages it accepts and processes.
5. **Does `ChannelInboundHandlerAdapter` auto-release messages it consumes?** No; you must transfer or release them.
6. **Does `readSlice()` auto-retain?** No; `readRetainedSlice` is needed if an independently living ownership is required.
7. **Does `retainedDuplicate()` give an independent byte snapshot?** Not necessarily; backing storage may be shared.
8. **Does `copy()` need to be released?** Yes, if it creates a new `ByteBuf` with reference-counted ownership.
9. **Why not release after `writeAndFlush`?** Ownership has been handed off to the outbound pipeline.
10. **Does `refCnt()>0` guarantee there is no leak?** No; resources may be held too long or a reference may never be returned.
11. **If a worker task is rejected, who releases the retained buffer?** The caller still owns the retained share and must release it.
12. **If a task is cancelled before running, does `finally` inside the task execute?** No; cleanup is needed in the cancellation/queue mechanism.
13. **If `ResourceLeakDetector` reports nothing, is there definitely no leak?** No; it still depends on configuration, sampling, lifecycle, and test paths.
14. **Does a valid `refCnt` make a `ByteBuf` thread-safe?** No.
15. **Is releasing the holder and then releasing the content valid?** No, unless there is an independent extra reference.
16. **Can a retained buffer be used when the Channel has closed?** Only within valid ownership and lifetime bounds; never assume you can keep writing to a closed Channel.
17. **Does TCP guarantee each `channelRead` is one complete message?** No; a framing decoder is needed.
18. **Does `touch(hint)` increment `refCnt`?** No; it is for diagnostics.
19. **When a `ByteBuf` is cleared, does `refCnt` drop to 0?** No, `clear` only resets indices.
20. **What should you do when it's unclear who releases?** Trace allocate/retain/transfer/consume/close and write an explicit ownership contract.

## 25. Reference management review checklist

Before deploying a handler or codec to production, check:

- [ ] Every allocated/copied buffer has a well-defined initial owner.
- [ ] Every `retain` has a new owner and a corresponding release path.
- [ ] The handler clearly chooses **consume**, **forward**, or **share**; never mixes accidentally.
- [ ] `SimpleChannelInboundHandler` auto-release and manual release do not overlap.
- [ ] `ChannelInboundHandlerAdapter` consumes/forwards properly and cleans up error branches.
- [ ] Buffers sent into the outbound pipeline are not released again by the caller.
- [ ] Slices/duplicates outlive callbacks only with valid lifetime/retained ownership.
- [ ] `ByteBufHolder` is released at the right level, without double-releasing content.
- [ ] Cross-thread code does not use buffers after release or concurrently mutate backing data/indices without control.
- [ ] Worker pools have bounded queues, and reject/cancel/shutdown mechanisms release retained buffers.
- [ ] Decoders handle partial frames, cap lengths, and do not release Netty-owned cumulation.
- [ ] When a Channel closes, pending requests, timers, application queues, and still-owned buffers are cleaned up.
- [ ] Leak detector is appropriately enabled in tests and failure cases; silence is not treated as proof of zero leaks.
- [ ] Backpressure throttles producers and pending bytes instead of relying solely on `refCnt`.
- [ ] `EmbeddedChannel` tests cover success, exceptions, timeouts, cancellations, closes, retain/transfer, and outbound message ownership.

## 26. Summary

**`refCnt()` describes the reference count, `retain()` creates an additional ownership, and `release()` returns that ownership.** When the reference count reaches 0, the buffer is no longer valid to use; while greater than 0, access must still obey **the right owner, the right executor, and the right data contents**.

In Netty, the most maintainable way to write code is to **declare the ownership contract right at pipeline boundaries**: consuming handlers release; forwarding handlers hand over ownership; handlers needing to keep data longer retain/copy; worker tasks release every handed-over reference even on error or cancellation. Combining reference counting with `ChannelFuture`, `ByteToMessageDecoder`, `EmbeddedChannel`, TLS, backpressure, and non-blocking `EventLoop` practices ensures asynchronous clients and servers avoid leaking memory, reading recycled data, or sending corrupt messages due to misunderstood buffer lifetimes.
