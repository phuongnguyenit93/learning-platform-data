# Reference Counting and ByteBuf Lifecycle

## 1. Why does reference management determine the stability of a Netty server?

Imagine a Netty gateway receiving thousands of TCP messages per second. A handler decodes a `ByteBuf`, inspects the packet, builds a response, and passes the buffer through several processing steps. If one branch forgets to release the buffer, the application may gradually consume direct memory and crash even while the Java heap is not full. Conversely, if a handler calls `release()` too early, a downstream processing step may read an invalid buffer and encounter `IllegalReferenceCountException`.

Those two bugs have symmetrical causes:

- **Leak:** an object references a memory region that is no longer needed, but its reference count is not decremented properly.
- **Premature release / double release:** a memory region is treated as having no remaining owner while a handler, task, or outbound write still needs to use it.

In Netty, creating, forwarding, and releasing a `ByteBuf` are part of the **data ownership contract** between `Channel`, `ChannelPipeline`, codecs, and the application. This is not merely a "memory optimization": it affects correctness, security, and the ability to serve sustained load.

The lesson **"Reference Counting and ByteBuf Lifecycle"**, part of the **Reference Management** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module, explains reference counting in Netty 4.x, the principles of `retain()/release()`, the differences among `slice/copy/duplicate`, how to manage ownership in inbound/outbound pipelines, asynchronous tasks, TLS, TCP/UDP, and how to write `EmbeddedChannel` tests that verify reference counts.

**Core rule:** at every processing point, you must know who owns a valid reference, who receives ownership next, and who is responsible for the final release. There is no rule such as "always release in every handler" or "Netty will release everything for you."

## 2. What is reference counting?

`ByteBuf` implements the `io.netty.util.ReferenceCounted` interface. A reference-counted object has a reference counter `refCnt()` to determine whether the underlying resource is still owned and in use.

Typically, a newly allocated `ByteBuf` or one whose ownership is received starts with a **ref count of 1**. Key operations:

| API | Meaning | Notes |
| --- | --- | --- |
| `refCnt()` | Reads the current reference count | A state snapshot, not a business-logic lock |
| `retain()` | Increments the ref count by 1 | Whoever retains must ensure there is a corresponding release |
| `retain(int increment)` | Increments by multiple references | Only use when there genuinely are multiple owners responsible for releasing |
| `release()` | Decrements the ref count by 1 | Returns `true` when decrementing brings the count to 0 |
| `release(int decrement)` | Decrements multiple references | A wrong count can break ownership |
| `touch(hint)` | Records a hint to aid leak diagnostics on some implementations | Does not increment or decrement the ref count |
| `ReferenceCountUtil.release(msg)` | Releases if the object supports reference counting | Useful when a handler receives `Object` |

A small example:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf buf = Unpooled.buffer(16);
assert buf.refCnt() == 1;

buf.retain();
assert buf.refCnt() == 2;

boolean fullyReleasedFirstTime = buf.release();
assert !fullyReleasedFirstTime;
assert buf.refCnt() == 1;

boolean fullyReleasedSecondTime = buf.release();
assert fullyReleasedSecondTime;
assert buf.refCnt() == 0;

// Must not continue reading/writing buffer contents here.
```

**When the ref count reaches 0, access rights to the buffer's memory have ended.** A pooled buffer may return the memory region to the pool for reuse; another buffer may free it according to its own mechanism. Therefore, you cannot assume "0 means the memory is immediately returned to the operating system," but you must treat the buffer as no longer valid for the application.

### 2.1. Why is Java GC not enough?

The Java Garbage Collector manages the lifecycle of Java objects. Netty also uses direct memory regions (*direct/off-heap*) and pooling mechanisms. Reference counting allows Netty to know when a memory region can be freed or reused **according to the ownership contract**, without waiting for GC to collect the object wrapper.

Even a heap buffer can be reference-counted. Do not apply a "let GC handle heap buffers" rule when your code has taken ownership of a Netty `ByteBuf`.

### 2.2. Ref count is not "the number of variables pointing to the buffer"

```java
ByteBuf first = Unpooled.buffer();
ByteBuf second = first;

assert first == second;
assert first.refCnt() == 1;
```

Two Java variables referencing the same object **do not automatically increment the ref count**. Only when the application calls `retain()`, or an API creates a retained view under its contract, is the counter kept incremented.

This is a common source of confusion when putting a buffer into a `Map`, `List`, scheduled task, or lambda. Calling `queue.add(buf)` only stores a Java reference, **not a `retain` call**. If the current owner later releases it, the consumer in the queue may hold an object that is no longer valid.

## 3. Ownership transfer rules

Think of each `ByteBuf` as a resource with one or more "ownership tickets." A valid `retain` creates an additional ticket; each owner must return its ticket with one `release`. When transferring ownership, the sender must no longer arbitrarily release the ticket it just handed over.

```mermaid
flowchart TD
    N["Allocator creates ByteBuf<br/>refCnt = 1"]
    A["Handler A receives ownership"]
    D{"What does A do with the message?"}
    F["Forward message to B<br/>do not release at A"]
    C["Consume/drop at A<br/>A releases"]
    R["Keep for concurrent use<br/>retain creates extra ownership"]
    B["Handler B processes<br/>forward further or release"]
    Z["No owner left<br/>refCnt = 0"]
    N --> A --> D
    D -->|transfer| F --> B --> Z
    D -->|consume| C --> Z
    D -->|multiple owners| R --> B
```

Specific scenarios:

1. **Create a buffer and process it yourself:** the creator is the owner and releases it in `finally` when finished.
2. **Forward the buffer to the next handler:** use `ctx.fireChannelRead(buf)`; the current handler hands over ownership and **does not release it again**.
3. **Consume the buffer without forwarding:** the current handler must release it, unless using a handler with explicit auto-release.
4. **Keep the buffer alongside downstream:** retain an extra reference before forwarding, then each owner releases its own share.
5. **Create an independent copy with `copy()`:** the copy has its own lifetime/ownership; both the source and the copy must be managed.
6. **Send via `writeAndFlush(buf)`:** ownership enters the outbound pipeline; do not release the same reference immediately after a normal write call.

### Ownership checklist at a callback

Before writing:

```java
ctx.fireChannelRead(msg);
```

answer: "Am I trying to keep or modify `msg` in this handler after the call?" If yes, you need to copy or retain it properly, and clarify the concurrent access rules.

Before writing:

```java
ReferenceCountUtil.release(msg);
```

answer: "Am I truly the final owner of this message, or have I already transferred it to another consumer?" If it has already been transferred, releasing it here is usually a bug.

## 4. Simple case: create and release in the same scope

For a buffer allocated for temporary processing within a method, the `try/finally` pattern is a good choice:

```java
import io.netty.buffer.ByteBuf;

ByteBuf buffer = ctx.alloc().buffer(32, 1024);
try {
    buffer.writeInt(7);
    buffer.writeLong(System.nanoTime());

    int messageType = buffer.getInt(0);
    System.out.println(messageType);

    // Read and process locally only: ownership has not been transferred out.
} finally {
    buffer.release();
}
```

If an exception occurs during processing, `finally` still runs and releases the reference the method owns.

**Do not mechanically copy this pattern when ownership has already been transferred:**

```java
ByteBuf outbound = ctx.alloc().buffer();
try {
    outbound.writeInt(123);
    ctx.writeAndFlush(outbound); // Ownership has been transferred to Netty.
} finally {
    outbound.release(); // WRONG: may release prematurely.
}
```

To write this correctly, separate the preparation phase from the ownership handoff; if preparation fails, release it, and once handed over to Netty, do not release it again.

```java
ByteBuf outbound = ctx.alloc().buffer(4, 4);
try {
    outbound.writeInt(123);
} catch (RuntimeException | Error failure) {
    outbound.release();
    throw failure;
}

// Transfer ownership to the outbound pipeline.
// Attach a listener to observe errors, do not double-release.
ctx.writeAndFlush(outbound)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
```

**Note:** if the application has a custom API wrapper that can reject a message **before transferring ownership**, the wrapper must clearly define who releases on the rejection branch. Do not arbitrarily release the buffer in both the wrapper and the caller. Netty APIs typically follow the convention of transferring ownership on write; follow the contract of the exact API you are using.

## 5. Inbound pipeline: forward or consume?

For a reference-counted inbound message, the handler must decide whether to forward or keep/consume it.

### 5.1. ChannelInboundHandlerAdapter does not auto-release when you override channelRead

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class PassThroughHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Observe only, do not retain msg.
        ctx.fireChannelRead(msg); // Transfer ownership to downstream.
    }
}
```

A variant that consumes the message:

```java
import io.netty.util.ReferenceCountUtil;

public final class DropHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Decided not to forward: handler is the final consumer.
        ReferenceCountUtil.release(msg);
    }
}
```

`ReferenceCountUtil.release(msg)` helps when the type is `Object`, which may contain a `ByteBuf`, `ByteBufHolder`, or another message type. It does not mean every `Object` needs releasing.

**Common mistake:** overriding `channelRead`, neither calling `fireChannelRead(msg)` nor releasing when discarding a `ByteBuf`. The inbound path does not continue and the reference becomes an ownerless resource waiting to be cleaned up.

### 5.2. An observing handler does not release a forwarded buffer

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    inspectHeader(msg);
    ctx.fireChannelRead(msg);
    // DO NOT call ReferenceCountUtil.release(msg) here.
}
```

Similarly, do not call both `ctx.fireChannelRead(msg)` and `super.channelRead(ctx, msg)` in `ChannelInboundHandlerAdapter`: the superclass's default implementation also forwards, causing the message to be processed **twice**. With a reference-counted buffer, downstream may release it twice and cause an error.

### 5.3. A handler rejecting a packet and closing the channel

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (isRejected(msg)) {
        ReferenceCountUtil.release(msg);
        ctx.close();
        return;
    }
    ctx.fireChannelRead(msg);
}
```

`isRejected` is application-defined validation logic. Frame limit policies should be placed in an appropriate decoder; do not infer a complete TCP frame from an arbitrary inbound `ByteBuf`.

## 6. SimpleChannelInboundHandler and autoRelease

`SimpleChannelInboundHandler<I>` behaves differently from `ChannelInboundHandlerAdapter`. For messages it accepts, the default configuration `autoRelease=true` causes the handler to automatically release the message after `channelRead0` completes.

### 6.1. Consume and auto-release

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class InspectBytesHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        int bytes = msg.readableBytes();
        System.out.println("Received " + bytes + " bytes");
        // No forward, no manual release.
        // SimpleChannelInboundHandler will auto-release when the callback finishes.
    }
}
```

If the handler also calls `msg.release()` in the callback, the base class may still auto-release again, causing a double release.

### 6.2. Forwarding a ByteBuf requires retain while autoRelease is still enabled

**Wrong:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg);
    // When channelRead0 finishes, the base class auto-releases msg.
    // Downstream risks using a reference that is no longer valid.
}
```

**Correct:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg.retain());
    // retain: +1 so downstream owns a reference.
    // autoRelease after callback: -1 belonging to the current handler.
}
```

When downstream is the final consumer, it needs to release the reference it owns or use another handler with valid autoRelease.

Another approach is to construct `SimpleChannelInboundHandler<ByteBuf>(false)` to disable auto-release, but then you must design every consume/forward/exception branch with manual ownership. Do not disable auto-release merely to make leak symptoms disappear without reviewing every branch.

### 6.3. Type-mismatched messages

`SimpleChannelInboundHandler<String>` normally does not invoke `channelRead0` for an unaccepted inbound `ByteBuf`. The base class mechanism forwards unaccepted messages to subsequent handlers. Only messages accepted by the handler are subject to its auto-release policy.

This matters in pipelines with multiple message types, such as HTTP headers/content, WebSocket frames, or custom control messages.

## 7. Slice, duplicate, retainedSlice, and copy

An operation that creates a view does not necessarily create independent data. This is where ownership bugs become hardest to spot.

| Operation | Are byte contents shared? | Auto-increments ref count? | Responsibility |
| --- | --- | --- | --- |
| `slice(index, length)` | Yes | No | Do not use after the source/shared memory has been released |
| `duplicate()` | Yes | No | Indices can be independent, lifetime remains tied to source |
| `readSlice(length)` | Yes | No | Advances source readerIndex; requires source to stay valid |
| `retainedSlice(index, length)` | Yes | Yes | Must release the reference held by the retained view |
| `retainedDuplicate()` | Yes | Yes | Must release the additional reference |
| `readRetainedSlice(length)` | Yes | Yes | Advances source readerIndex and retains additional lifetime |
| `copy(index, length)` | No | Creates a new buffer with its own ownership | Release both source and copy according to each owner |

Views usually share the underlying storage; modifying bytes in the source may be reflected in the view, even though a duplicate's `readerIndex` and `writerIndex` are independent of the parent. Reference count solves **lifetime**, not making data immutable or thread-safe.

### 7.1. Plain slice and retainedSlice

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf root = Unpooled.wrappedBuffer(
    new byte[] {10, 20, 30, 40});

// Retained view owns an additional reference.
ByteBuf child = root.retainedSlice(1, 2);

assert root.refCnt() == 2;
assert child.getUnsignedByte(0) == 20;

// Can release source first; the retained view still has the right to exist.
root.release();
assert child.refCnt() == 1;
assert child.getUnsignedByte(1) == 30;

// After child is released, all ownership ends.
child.release();
assert child.refCnt() == 0;
```

With an unretained `root.slice(1, 2)`, the ref count does not automatically increment. If you release root and no other reference exists, the slice loses its valid lifetime. Do not treat creating another Java wrapper as a `retain()`.

### 7.2. Copy creates independent ownership

```java
ByteBuf source = Unpooled.wrappedBuffer(
    new byte[] {1, 2, 3, 4});
ByteBuf snapshot = source.copy(1, 2);

try {
    source.setByte(1, 99);

    assert source.getUnsignedByte(1) == 99;
    assert snapshot.getUnsignedByte(0) == 2;
} finally {
    source.release();
    snapshot.release();
}
```

`copy()` must allocate backing storage and copy the data, but it can be the right choice if the source memory is about to be compacted/reused or downstream holds a very small slice for a long time.

### 7.3. Aliasing and discardReadBytes

If a consumer holds a view over a decoder's cumulation buffer, a compaction operation such as `discardReadBytes()` or modifying the backing storage on the source side can affect the content the view sees. `retain()` preserves lifetime but does not guarantee an **immutable snapshot**.

Use `copy()` if you need data not to change while another owner continues processing, or transfer ownership explicitly so no other party mutates shared bytes.

## 8. ByteBufHolder and DatagramPacket also require ownership

Not only `ByteBuf` is reference-counted. Netty provides the `ByteBufHolder` interface for objects that contain a `ByteBuf` along with metadata. For example:

- `DatagramPacket` in UDP (sender/recipient + content).
- Certain HTTP contents or WebSocket frames.
- Other protocol wrappers whose `content()` is a `ByteBuf`.

When a handler receives a `DatagramPacket`, ownership generally applies to **the packet and the content it manages**, not just a standalone `ByteBuf` variable.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.socket.DatagramPacket;
import io.netty.util.ReferenceCountUtil;

public final class UdpFilterHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof DatagramPacket)) {
            ctx.fireChannelRead(msg);
            return;
        }

        DatagramPacket packet = (DatagramPacket) msg;
        if (packet.content().readableBytes() > 1400) {
            // Do not forward, release the entire packet per holder contract.
            ReferenceCountUtil.release(packet);
            return;
        }

        ctx.fireChannelRead(packet);
    }
}
```

The 1400-byte limit only illustrates a payload policy, **not a universal MTU**. When using `SimpleChannelInboundHandler<DatagramPacket>`, it auto-releases the packet by default when the callback finishes; to forward the entire packet, you must retain it appropriately or create a retained duplicate according to the packet/holder API.

### Do not release content separately and then release the packet

```java
// Wrong if packet is still the owner of content:
packet.content().release();
packet.release(); // May double-release the same backing storage.
```

Use a consistent ownership contract. If you detach a retained view of the content as an independent owner, retain/release the extra reference properly and avoid confusing it with releasing the holder.

## 9. Decoders and message emission responsibilities

Decoders typically convert one or more inbound `ByteBuf` instances into frames or domain objects. Because a decoder may keep cumulation across multiple TCP reads, you must clearly understand ownership of both input and output data regions.

### 9.1. ByteToMessageDecoder and readRetainedSlice

Example of a 4-byte length-prefixed decoder:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.TooLongFrameException;
import java.util.List;

public final class SafeLengthDecoder extends ByteToMessageDecoder {
    private static final int MAX_PAYLOAD_BYTES = 1024 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {
        if (in.readableBytes() < 4) {
            return;
        }

        in.markReaderIndex();
        int length = in.readInt();

        if (length < 0 || length > MAX_PAYLOAD_BYTES) {
            throw new TooLongFrameException(
                "Invalid length: " + length);
        }

        if (in.readableBytes() < length) {
            in.resetReaderIndex();
            return;
        }

        // Decoder manages cumulation; output has its own reference.
        out.add(in.readRetainedSlice(length));
    }
}
```

Because `ByteToMessageDecoder` manages the underlying cumulation, the output uses `readRetainedSlice(length)` to preserve a valid lifetime when passing downstream. Do not use `in.readSlice(length)` and assume the output lives independently after the decoder releases or reuses the memory region.

In many protocols, the built-in `LengthFieldBasedFrameDecoder` is simpler and less error-prone than a custom decoder. Regardless of the implementation used, frame length limits must be explicitly set so data from a client does not accumulate indefinitely.

### 9.2. Decoders with String output

If a codec converts a `ByteBuf` into a `String`, it is normally responsible for handling input ownership according to the decoder contract, whereas `String` is a plain Java object and **does not have `refCnt()`**.

Do not release a `String` the way you release a `ByteBuf`, and do not release the input again if the decoder has already consumed it. Keep the input/output types of each handler distinct.

### 9.3. CompositeByteBuf

`CompositeByteBuf` can hold multiple reference-counted components. When components are added via an ownership-transferring API, the composite takes responsibility for managing them. When the composite is released down to 0, the components it owns are also released according to the contract.

```java
ByteBuf header = alloc.buffer(4, 4);
ByteBuf body = alloc.buffer(3, 3);

header.writeInt(3);
body.writeBytes(new byte[] {1, 2, 3});

CompositeByteBuf combined = alloc.compositeBuffer(2);
combined.addComponents(true, header, body); // Transfers ownership.

try {
    System.out.println(combined.readableBytes()); // 7
} finally {
    combined.release(); // Do not release header/body separately again.
}
```

This is the **happy path** to illustrate ownership. In production code, you must handle exceptions during allocation or adding components: components that **have not yet been transferred** still need to be released by the current owner, avoiding both leaks and double releases.

## 10. Outbound write: who releases the outgoing ByteBuf?

When creating an outbound message:

```java
ByteBuf response = ctx.alloc().buffer(4, 4);
response.writeInt(42);
ChannelFuture future = ctx.writeAndFlush(response);
```

On Netty's normal write path, the application **transfers ownership of `response` to the outbound pipeline**. Netty's components handle releasing the message when writing completes or when the operation fails/is discarded. The caller **must not** manually release the same reference immediately after the write call.

If you need to observe the result:

```java
ctx.writeAndFlush(response).addListener(f -> {
    if (!f.isSuccess()) {
        System.err.println("Write failed: " + f.cause());
        ctx.close();
    }
    // Do not call response.release() in the listener:
    // the outbound pipeline has taken ownership.
});
```

**A write future is not a peer ACK.** When the future completes successfully, that only reflects Netty's local write outcome, not proof that the receiving application processed the payload. The protocol contract needs an ACK/response message if business-level confirmation is required.

### 10.1. Do not share one ByteBuf across two writes

```java
ByteBuf message = ctx.alloc().buffer(4, 4);
message.writeInt(123);

ctx.writeAndFlush(message);
ctx.writeAndFlush(message); // WRONG: the same reference already had ownership transferred.
```

If you truly need to send the same bytes to two channels:

```java
ByteBuf original = ctx.alloc().buffer(4, 4);
original.writeInt(123);

// Create two valid ownerships, two views with separate indices:
ByteBuf first = original.retainedDuplicate();
ByteBuf second = original.retainedDuplicate();

// Return the reference initially created by the caller:
original.release();

// Each write receives a retained reference.
channelA.writeAndFlush(first);
channelB.writeAndFlush(second);
```

**Note:** two retained duplicates can share contents. Do not modify the shared byte region after handing them off to the channels. If independent data is needed, use `copy()`. The two channels may be on different event loops; sharing mutable content can cause races even when the reference count is incremented properly.

### 10.2. Pending writes when a channel closes

If a channel closes while outbound writes are still pending, the futures for incomplete writes may fail and Netty handles ownership of the pending messages. The application should still observe failures to fail waiting requests or log appropriately, **without trying to release the message a second time just because the write failed**.

Conversely, if a message is still in an **application-managed queue** and has not been passed into outbound, the queue/producer itself must release the remaining ByteBufs when cancelling or closing the channel.

## 11. Async handoff: passing a ByteBuf across threads

Netty recommends keeping event loop callbacks short. If payload processing requires heavy CPU work or blocking API calls, the application can offload to another executor. However, switching threads **does not automatically transfer reference counts**; ownership must be defined at the handoff point.

### 11.1. ChannelInboundHandlerAdapter transfers ownership into a task

Example of a handler receiving a `ByteBuf` without forwarding it down the pipeline; it hands the buffer off to a worker:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class OffloadBytesHandler extends ChannelInboundHandlerAdapter {
    private final Executor workerPool;

    public OffloadBytesHandler(Executor workerPool) {
        this.workerPool = workerPool;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof ByteBuf)) {
            ctx.fireChannelRead(msg);
            return;
        }

        ByteBuf owned = (ByteBuf) msg;

        try {
            workerPool.execute(() -> {
                String outcome;
                try {
                    // Worker is the sole owner of the buffer in this step.
                    outcome = inspectWithoutSharing(owned);
                } finally {
                    owned.release(); // Release even if processing fails.
                }

                // Pass immutable result back to the executor owning the channel.
                try {
                    ctx.executor().execute(() -> {
                        if (ctx.channel().isActive()) {
                            ctx.writeAndFlush(outcome + "\n");
                        }
                    });
                } catch (RejectedExecutionException shuttingDown) {
                    // String result does not hold ByteBuf; log/metrics if needed.
                }
            });
            // Do not release owned on the event loop after the task is accepted.
        } catch (RejectedExecutionException rejected) {
            // Task was not accepted: ownership stays with the current handler.
            ReferenceCountUtil.release(owned);
            ctx.fireExceptionCaught(rejected);
        }
    }

    private static String inspectWithoutSharing(ByteBuf data) {
        return "BYTES=" + data.readableBytes();
    }
}
```

Key point: `ChannelInboundHandlerAdapter` does not auto-release, so when the handler **does not forward**, it can transfer the single reference to the worker without calling `retain()`. Only one party is the owner at any given moment.

If the executor rejects the task, the `catch` branch releases the buffer because no new consumer exists. If the task runs, `finally` in the worker releases it, even if processing throws an exception. This lesson focuses on ownership; production applications also need to handle job failures to fail requests or close channels according to policy, bound queues, and handle late results.

**Thread-safety constraint:** the worker must not read/write the same buffer concurrently with the event loop after ownership has been transferred; `readerIndex/writerIndex` are not synchronization mechanisms.

### 11.2. With SimpleChannelInboundHandler you must retain or copy

If the class above is replaced with the default `SimpleChannelInboundHandler<ByteBuf>`, the `channelRead0` callback will auto-release when it finishes. Before handing the buffer to the worker, you must create an additional reference:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf retained = msg.retainedDuplicate();

    try {
        workerPool.execute(() -> {
            try {
                process(retained); // Task uses the retained reference.
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        retained.release();
        ctx.fireExceptionCaught(rejected);
    }

    // SimpleChannelInboundHandler will auto-release the original msg.
}
```

**Do not call `msg.release()` inside this callback**, because that is the job of auto-release. Do not pass `msg` directly to the worker and hope it stays alive after the callback returns.

### 11.3. Bounded queues and request cancellation

Even when `retain/release` is correct, if a producer continuously adds `ByteBuf` instances to an unbounded queue, memory can still grow beyond budget. Your design needs:

- Limits on the number of messages and total unprocessed bytes.
- A policy when the executor/queue is overloaded (reject, backpressure, or close the connection).
- Releasing any buffers remaining in the queue when an operation is cancelled.
- Completing/failing the Promise on timeout or channel inactive.
- Distinguishing buffers whose ownership was transferred to outbound from buffers still held by the application.

**Do not use ref count increments to mask a queue without a lifecycle.** Retaining is only valid if you know who will release and when.

## 12. ByteBuf in TCP, UDP, and TLS

### TCP and codecs

TCP is a byte stream and does not preserve individual `write` boundaries. Decoders may retain incomplete data across multiple reads. Retaining every chunk without frame/timeout limits can cause the server to hold memory indefinitely.

You should use `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder`, or a decoder explicit about cumulation and ownership, and set an appropriate `maxFrameLength`. When a decoder emits a `ByteBuf` frame, downstream becomes the owner per the pipeline contract.

### UDP and DatagramPacket

A single `DatagramChannel` can receive from multiple peers over the same channel. A handler receiving `DatagramPacket` must forward/consume/release the packet properly, without keeping a `static ByteBuf lastPacket` holding data from a previous peer. If copying datagram contents into another object, the original holder still needs to be released if not forwarded.

A successful UDP write future does not guarantee the datagram reached the peer, just as proper reference counting does not guarantee a reliable protocol.

### TLS and SslHandler

`SslHandler` converts ciphertext into application data and encrypts outbound data. It manages internal buffers according to the handler's contract. Do not release internal buffers that the application does not own. When a business handler receives plaintext `ByteBuf` behind the TLS pipeline, it must still handle ownership just like any other inbound buffer.

TLS may create intermediate buffers and alter the copy path; reference counting does not turn encryption into zero-copy. Do not reuse a single `SslHandler` instance across multiple channels just to "save buffers."

## 13. Lifecycle: channelInactive, handlerRemoved, and shutdown

A `ByteBuf` may be held by a per-channel handler, pending request, scheduled task, or application queue. Those references must be released when the owner is no longer active.

Example of a handler storing the last payload per channel:

```java
public final class LastPayloadHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private ByteBuf last; // New instance per channel.

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        // Copy an independent version for this owner.
        ByteBuf next = msg.copy();

        ByteBuf previous = last;
        last = next;
        if (previous != null) {
            previous.release();
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cleanup();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        cleanup();
    }

    private void cleanup() {
        if (last != null) {
            last.release();
            last = null;
        }
    }
}
```

Here:

- The handler is created anew for each child channel; do not share a single instance holding `last` state across all connections.
- `msg.copy()` creates an independent buffer; `SimpleChannelInboundHandler` auto-releases the inbound `msg` after the callback.
- Each time the payload is replaced, the old buffer is released.
- `channelInactive` and `handlerRemoved` both call `cleanup()`; checking and setting null prevents double-release when cleanup runs multiple times.

**Security and resource note:** do not retain payloads arbitrarily. You should limit copy size, lifetime, and sensitive data, and handle premature channel closure. `copy()` increases memory footprint if many channels retain large frames.

### Channel.attr does not automatically free all resources

When placing a session object in `Channel.attr(...)` and later clearing the attribute, the Java reference from the channel is dropped. However, if the session holds reference-counted `ByteBuf` instances, timers, Promises, or queues, the application must still release or cancel them properly. `attr.set(null)` **does not automatically call `release()` on ByteBufs nested inside the session object**.

### Shared handlers and static fields

Do not store per-connection `ByteBuf` instances in `static` fields or `@Sharable` handler instances without clear ownership/isolation. Doing so can cause both cross-client data leakage and broken lifetimes, because channel A may release memory that channel B is still using.

## 14. Leak detector: spotting forgotten releases

Netty provides **ResourceLeakDetector** to help detect certain cases where a reference-counted `ByteBuf` was not released properly. In Netty 4.x, common levels are:

| Level | General purpose | Impact |
| --- | --- | --- |
| `DISABLED` | Disables leak tracking | No reports from leak detector |
| `SIMPLE` | Samples objects with minimal detail | Lower cost, does not catch everything |
| `ADVANCED` | Collects additional access locations for sampled objects | Higher overhead |
| `PARANOID` | Tracks many or all eligible objects | High overhead, primarily for diagnostics/testing |

Example configuration on JVM startup:

```bash
java -Dio.netty.leakDetection.level=advanced -jar app.jar
```

In dedicated tests, `paranoid` mode may be considered if runtime and memory allow. Do not enable the heaviest level in high-load production without measuring its impact.

A warning typically contains information like:

```text
LEAK: ByteBuf.release() was not called before it's garbage-collected
...
Recent access records: ...
```

The snippet above illustrates the log's meaning; actual output varies by version/configuration. The leak detector can detect certain buffers when the wrapper object is GC'd while its reference count has not reached 0; it **does not guarantee detecting every leak immediately**. If a queue/static map still holds a Java reference to the buffer, GC may not collect the wrapper to emit a signal.

### 14.1. touch(hint) when debugging ownership

```java
ReferenceCountUtil.touch(msg, "after-authentication-gate");
ctx.fireChannelRead(msg);
```

Some pipelines attach hints across ownership transfer stages. When the leak detector is at an appropriate level, this information helps identify where a buffer traveled. `touch` does not retain/release and is not a fix for leaks.

### 14.2. How to investigate a leak

1. Confirm which object/path the leak warning belongs to; do not attribute every OOM to a ByteBuf leak.
2. Identify who **received final ownership** and which branch failed to release.
3. Inspect error paths, cancellation, timeouts, executor rejections, `channelInactive`, and `handlerRemoved`.
4. Check collections holding ByteBufs for a long time: `static Map`, pending requests, async queues, scheduled lambdas.
5. Check whether `SimpleChannelInboundHandler` auto-releases, and whether custom handlers forward or consume.
6. Add tests checking `refCnt() == 0` after the final consumer completes.
7. Monitor direct memory, heap, pooled allocation, pending buffer counts, and data retention durations.

**Do not "fix" a leak merely with `System.gc()`** or by increasing `MaxDirectMemorySize`. Those measures may alter symptoms but do not restore proper ownership.

## 15. Testing reference counting with EmbeddedChannel

`EmbeddedChannel` runs a pipeline in memory, making it useful for testing handler consume/forward/release behavior without opening TCP sockets.

### 15.1. AutoRelease of SimpleChannelInboundHandler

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
    void consumesAndReleasesInboundByteBuf() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    assertEquals(3, msg.readableBytes());
                    // No forward, no manual release.
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(
            new byte[] {1, 2, 3});
        try {
            // Message was consumed by the terminal handler.
            assertFalse(channel.writeInbound(input));
            assertEquals(0, input.refCnt());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

The test keeps the `input` variable to check `refCnt()`, but **does not read its contents** after the ref count reaches 0. This is a unique case where inspecting the state of a released wrapper is useful in tests.

### 15.2. Retain before forwarding in SimpleChannelInboundHandler

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RetainedForwardTest {
    @Test
    void downstreamReceivesValidReference() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    ctx.fireChannelRead(msg.retain());
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(new byte[]{7, 8});
        try {
            assertTrue(channel.writeInbound(input));

            ByteBuf received = channel.readInbound();
            assertNotNull(received);
            try {
                assertEquals(1, received.refCnt());
                assertEquals(2, received.readableBytes());
                assertEquals(7, received.readUnsignedByte());
            } finally {
                received.release();
            }

            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

The `msg.retain()` call increments the ref count so downstream has a valid owner after the current handler auto-releases. Without `retain`, the handler's output could already be invalid before the test calls `readInbound()`.

### 15.3. Testing how copy differs from retainedSlice

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ViewLifetimeTest {
    @Test
    void retainedSliceKeepsStorageAliveAndCopyIsIndependent() {
        ByteBuf root = Unpooled.wrappedBuffer(
            new byte[]{10, 20, 30, 40});

        ByteBuf view = root.retainedSlice(1, 2);
        ByteBuf copy = root.copy(1, 2);

        try {
            assertEquals(2, root.refCnt());
            root.setByte(1, 99);

            assertEquals(99, view.getUnsignedByte(0));
            assertEquals(20, copy.getUnsignedByte(0));

            root.release(); // retainedSlice still keeps storage alive.
            assertEquals(1, view.refCnt());
            assertEquals(99, view.getUnsignedByte(0));
        } finally {
            // root was released once in the try block.
            // If an assertion fails early, cleanup must release validly.
            if (root.refCnt() > 1) {
                root.release();
            }
            view.release();
            copy.release();
        }
        assertEquals(0, view.refCnt());
    }
}
```

Note that the test uses `root.refCnt()` to decide cleanup of root's reference if an exception occurs before the release call. In production code, prefer clearer ownership structure rather than guessing ownership from a `refCnt()` snapshot; this test focuses on the lifetime relationship between view and source.

### 15.4. Testing a decoder and frame reference count

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FrameOwnershipTest {
    @Test
    void emitsOneFrameAndConsumerReleasesIt() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4)
        );

        try {
            ByteBuf first = Unpooled.buffer();
            first.writeInt(3);
            first.writeByte(10);

            assertFalse(channel.writeInbound(first));

            ByteBuf second = Unpooled.wrappedBuffer(
                new byte[]{20, 30});
            assertTrue(channel.writeInbound(second));

            ByteBuf payload = channel.readInbound();
            assertNotNull(payload);
            try {
                assertEquals(3, payload.readableBytes());
                assertEquals(10, payload.readUnsignedByte());
                assertEquals(20, payload.readUnsignedByte());
                assertEquals(30, payload.readUnsignedByte());
            } finally {
                payload.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

When passing a buffer into `EmbeddedChannel.writeInbound(...)`, the test transfers ownership to the pipeline. If the decoder accumulates an incomplete frame, it is responsible for keeping and releasing the cumulation according to its lifecycle. When reading a frame out via `readInbound()`, **the test becomes the final consumer** and must release it.

### 15.5. Scenarios worth adding

| Scenario | What to verify |
| --- | --- |
| Handler consumes ByteBuf | Ref count reaches 0 after processing |
| Adapter forwards | Downstream is owner, upstream does not release |
| SimpleHandler forwards without retain | Test catches invalid lifetime |
| SimpleHandler forwards with retain | Downstream reads validly and releases last |
| Take `retainedSlice` then release parent | View stays valid until released |
| Use `copy` | Snapshot is independent and released separately |
| Send ByteBuf outbound | Caller does not release after ownership transfer |
| Outbound write fails | Future handles failure, buffer is cleaned up per contract |
| A request times out while holding ByteBuf | Application-held buffer is released on the timeout branch |
| Executor rejects task | Owner is not lost, buffer is released |
| Channel inactive with timer holding buffer | Timer is cancelled and buffer is released |
| Filtered DatagramPacket | Holder/content neither leaks nor double-releases |
| Multi-component CompositeByteBuf | Releasing composite cleans up components properly |
| Split/coalesced TCP frames | Decoder accumulates and emits the exact number of frames |

`EmbeddedChannel` tests handler/codec semantics, **not** real TCP sockets, real TLS handshakes, memory allocators under load, or network fragmentation rates. For production, combine it with integration tests and leak/direct-memory monitoring.

## 16. Reference counting and backpressure

A pipeline can manage reference counts **completely accurately** and still run out of memory if it holds too many messages simultaneously. For example, a server receives 10,000 requests, each creating a retained buffer queued for a slow downstream service.

```mermaid
flowchart LR
    C["Client sends data"]
    N["Channel inbound ByteBuf"]
    Q["Application queue<br/>retained buffers"]
    W["Slow worker pool"]
    R["Release upon completion"]
    C --> N --> Q --> W --> R
```

If the producer is faster than the consumer, the queue can grow without bound. Even though every buffer is eventually released, holding references for **too long** still causes memory pressure.

Control this across multiple layers:

- **Frame limit:** use a decoder with `maxFrameLength`.
- **Per-channel quota:** limit the number of messages and total bytes held per connection.
- **Application quota:** limit aggregate pending bytes, worker queue depth, and concurrency.
- **Outbound backpressure:** observe `channel.isWritable()` and `WRITE_BUFFER_WATER_MARK`.
- **Inbound read control:** consider temporarily pausing `AUTO_READ` by design to avoid continuing to read while downstream is overloaded.
- **Timeout/cancellation:** every terminal request must release any references the application still owns.

**`retain()` is not an "anti-leak" mechanism and `release()` does not solve overload by itself.** Retain manages valid existence rights; quotas and backpressure manage how much data is allowed to exist.

## 17. Common mistakes and how to fix them

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Receive `ByteBuf` and neither forward nor release | Leak | Release on consume, or use an appropriate autoRelease handler |
| Adapter forwards and also releases | Downstream uses invalid buffer | Transfer ownership exactly once, do not release upstream |
| SimpleHandler forwards without retain | Auto-release ends lifetime | `msg.retain()` or retained view/copy |
| SimpleHandler manually releases despite autoRelease enabled | Double release | Let the base class release its reference |
| Same ByteBuf written twice without retain | Two writes contend for one owner | Create separate copies or `retainedDuplicate`s |
| Store ByteBuf in static field or unbounded queue | Long-lived memory, cross-connection state | Per-connection owner and quotas/cleanup |
| Release only on success path | Leak on exception, timeout, reject | Release on every terminal branch |
| Release ByteBuf in write listener after outbound took it | Double release | Only observe future, do not release again |
| Keep `slice()` after parent release | Invalid memory lifetime | Use `retainedSlice()` or `copy()` |
| Treat `retainedSlice()` as an immutable snapshot | Data aliasing and races | Use `copy()` if content must be independent |
| Release content and then release holder | Double release | Manage ownership at the `ByteBufHolder`/`DatagramPacket` level |
| Clear `Channel.attr` holding an object with ByteBuf | Inner reference is not released | Call cleanup on the owning session/resource |
| Forget to handle executor rejection | Leak on unaccepted task branch | Release on rejection, fail request |
| Only raise direct memory limit when leaking | Masks bug, outage returns | Trace ownership via tests and leak detector |

### Common error: IllegalReferenceCountException

```text
io.netty.util.IllegalReferenceCountException: refCnt: 0
```

This usually indicates code accessed or tried to retain a reference that is no longer valid. You need to locate **the earlier `release` call** and ownership handoff, not just patch the line throwing the exception.

### Common symptom: memory growing with no leak warning

If a queue still holds a Java reference to a `ByteBuf`, the leak detector may not report it yet. Monitor the volume of buffers retained in queues, pending request counts, pooled/direct memory levels, and task lifetimes. GC cannot collect an object that remains reachable from a queue or static field.

## 18. Pre-deployment review checklist

When reviewing a Netty handler or decoder, answer:

1. Who created this buffer? What is its initial ref count?
2. Does the current callback **forward**, **consume**, **transform**, **store**, or **send** it?
3. If forwarding, does the current location accidentally release it?
4. If consuming, who performs the release? The handler or the base class's autoRelease?
5. If creating a retained view, is there a matching release when the consumer finishes?
6. If creating a copy, is the copy's owner independent and equipped with cleanup?
7. If an executor receives the buffer for async processing, does the executor rejection branch release it?
8. On timeout, `channelInactive`, `handlerRemoved`, or shutdown, which buffers remain in queues?
9. When sending outbound, does a listener mistakenly release a message already owned by Netty?
10. Are there limits on buffer count and total bytes held per channel?
11. Is `maxFrameLength` configured to prevent oversized cumulation?
12. Are `EmbeddedChannel` tests covering success/failure/close and asserting `refCnt`?
13. Is the leak detector enabled at an appropriate level for test/staging environments?
14. Are GC and reference counting—or `Channel.attr.set(null)` and releasing a `ByteBuf`—being confused?

### Short rules of thumb

- **Created for local use:** release at the final owner.
- **Forward:** hand over ownership, do not release upstream.
- **Consume:** release, unless an autoRelease handler handles it.
- **Keep extra:** retain or copy; each owner releases its share.
- **Send outbound:** Netty takes ownership; caller observes future, does not release redundantly.
- **Cancel/error/close:** run cleanup just like on the success path; leave no orphaned buffers.

## 19. Self-check questions

1. Does `refCnt()` represent the number of Java variables referencing a ByteBuf or the number of Netty ownership references?
2. When `release()` returns `true`, what should you understand about the buffer's lifetime?
3. Why must a `ByteBuf` backed by heap memory still be released according to contract?
4. How do `ChannelInboundHandlerAdapter` and `SimpleChannelInboundHandler<ByteBuf>` differ regarding `autoRelease`?
5. Why does forwarding a buffer from `SimpleChannelInboundHandler` usually require `retain()`?
6. What is dangerous about calling `ctx.fireChannelRead(msg)` followed by `ReferenceCountUtil.release(msg)`?
7. Why is passing the same `ByteBuf` into two `writeAndFlush` calls an error without extra ownership?
8. How do `slice()` and `retainedSlice()` differ in lifetime?
9. Why can `copy()` be more appropriate than `retainedSlice()` when an immutable snapshot is needed?
10. When a decoder emits a frame via `readRetainedSlice(n)`, to whom does release responsibility transfer?
11. If a `DatagramPacket` is dropped at a gate, should you release the packet or only its content?
12. If a worker pool rejects a task processing a ByteBuf, who must release on the reject branch?
13. Why might `Channel.attr(KEY).set(null)` not release ByteBufs held by a session?
14. Does `ResourceLeakDetector` always detect every forgotten release immediately? Why or why not?
15. Why is proper reference count management insufficient to protect a server when application queues grow unboundedly?
16. When needing to keep an inbound ByteBuf past a `SimpleChannelInboundHandler` callback, what criteria guide choosing `retain`, `retainedDuplicate`, or `copy`?
17. Does a failed write future mean the application must release the ByteBuf already handed to outbound?
18. What can `EmbeddedChannel` tests verify about ownership, and what still requires integration/load testing?

**Hands-on exercise:** create an `EmbeddedChannel` pipeline containing an observing handler, a length-prefixed decoder, and a `SimpleChannelInboundHandler<ByteBuf>` consumer. Write tests for all three branches: forward, consume, and reject; assert the buffer's `refCnt()` after the final consumer finishes. Next, create a retained slice and a copy from the same buffer, mutate a source byte to observe aliasing; release the owners the exact number of times. Finally, add a bounded worker queue receiving ByteBufs, simulating task acceptance, rejection, timeout, and channel closure to ensure neither leaks nor double-releases occur.

## 20. Key takeaways

**Reference counting is the lifecycle and ownership contract of a ByteBuf.** A new buffer typically has `refCnt=1`; `retain()` holds an additional reference, `release()` returns a reference, and when the count reaches 0, the data must no longer be accessed. In an inbound pipeline, handlers must clearly choose to **forward**, **consume**, or **transform**. `ChannelInboundHandlerAdapter` does not auto-release, whereas `SimpleChannelInboundHandler` auto-releases accepted messages by default; forwarding the same reference-counted message from it requires retaining additional ownership properly. `slice/duplicate` share storage without auto-retaining, while `retainedSlice/retainedDuplicate` retain additional lifetime and `copy` creates independent data. When writing outbound, Netty manages messages whose ownership it has accepted; the application must not release them redundantly. Every exception, timeout, executor rejection, `channelInactive`, and shutdown branch needs complete cleanup, combined with leak detection, frame limits, and backpressure to keep servers stable over the long term.
