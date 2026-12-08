# Ownership After Forwarding or Writing Messages

> **Chapter:** Reference Management  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients and servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP; managing ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoiding blocking the EventLoop.

A `ByteBuf` passed into `channelRead(...)` does not necessarily belong to that handler forever. As soon as a handler calls `ctx.fireChannelRead(msg)`, the right to **process** the message transfers to the next inbound handler; when calling `ctx.writeAndFlush(msg)`, the message is handed to the outbound pipeline. From the moment of handoff, the sending handler **must not arbitrarily release or continue using the transferred reference**. If it still needs to keep the data, the handler must create a separate reference or copy **before the handoff**.

This is the root cause of two hard-to-diagnose bug classes in Netty: **memory leaks** caused by forgotten messages after interception, and `IllegalReferenceCountException` or corrupted data caused by premature release or reusing a buffer already handed off to an asynchronous operation. This lesson establishes a clear ownership convention from inbound to outbound, covering auto-release, multiple receivers, scheduled tasks, connection closure, and testing.

## 1. Learning objectives

After this lesson, you can:

1. Explain `refCnt()`, `retain()`, `release()`, and the difference between reference counting and the Java Garbage Collector.
2. Identify the **current owner** after `ctx.fireChannelRead(msg)`, `ctx.write(msg)`, `ctx.writeAndFlush(msg)`, and when an outbound handler intercepts a message.
3. Distinguish `ChannelInboundHandlerAdapter` from `SimpleChannelInboundHandler<I>` regarding auto-release behavior.
4. Choose properly among `retain()`, `retainedDuplicate()`, `retainedSlice()`, and `copy()` when using the same data in multiple places.
5. Apply ownership rules to `ByteBufHolder` types such as `DatagramPacket` or `HttpContent`, and to encoders/decoders.
6. Design handoffs to asynchronous tasks, handling reject/cancel/close branches without leaks or double releases.
7. Test write success, write rejection, and release timing using `EmbeddedChannel`.

## 2. Ownership model: who is obligated to release?

A `ByteBuf` can use **heap** or **direct memory**. Reference counting tells Netty when managed memory can be reclaimed; it cannot be replaced by waiting for the Garbage Collector to collect Java objects. A new reference-counted buffer typically starts with `refCnt()==1`.

~~~text
Create ByteBuf:     refCnt = 1   (one ownership)
retain():           refCnt = 2   (one additional ownership)
release():          refCnt = 1   (one ownership returned)
release():          refCnt = 0   (memory region no longer valid for use)
access afterward:   INVALID
~~~

| API | Meaning | Points to note |
| --- | --- | --- |
| `buf.refCnt()` | Number of references still held according to the storage counter. | Use for debugging/testing; do not write business logic depending on a number mutated by another thread. |
| `buf.retain()` | Increments remaining live references; returns the buffer. | Only call when needing to own an additional reference, not to arbitrarily mask leaks. |
| `buf.release()` | Returns one reference; returns `true` when releasing brings the counter to 0. | Do not call more times than references actually owned. |
| `ReferenceCountUtil.retain(msg)` | Performs retain if the object is reference-counted; applies utility semantics for other types. | Useful when message type is generic `Object`. |
| `ReferenceCountUtil.release(msg)` | Conditional release for reference-counted messages. | Commonly used in handlers accepting multiple message types or outbound rejection branches. |
| `ReferenceCountUtil.touch(msg, hint)` | Marks a leak-tracing hint on supported objects. | Does not increment/decrement reference count and does not replace release. |

**Ownership is a contract**, not a Java variable: every party taking responsibility for handling a message must either hand it off onward or release the reference it holds. A `ByteBuf` with `refCnt()==2` where no one knows **who must release the two ownerships** can still leak.

### Three fundamental actions

| Action | Effect on ownership responsibility |
| --- | --- |
| **Consume and release** | The handler finishes using it and releases its own reference. |
| **Forward / hand off** | The handler passes the message along; the next receiver takes responsibility for processing or forwarding further. **Do not release the transferred reference again.** |
| **Retain / copy before handoff** | The handler keeps a separate reference or copy to use after handing off another reference to the receiver. |

~~~mermaid
flowchart LR
    S["Inbound ByteBuf<br/>1 ownership"] --> H{"Handler processes"}
    H -->|Consume| R["Process + release"]
    H -->|Forward| N["ctx.fireChannelRead(msg)<br/>downstream handler manages"]
    H -->|Outbound| W["ctx.writeAndFlush(msg)<br/>outbound pipeline manages"]
    H -->|Need to keep extra| T["retain or copy BEFORE"]
    T --> N
    T --> W
~~~

**Important:** the diagram illustrates **transferring handling rights**, which does not mean `fireChannelRead` or `writeAndFlush` automatically increments the counter. When handing off a single reference, `refCnt` normally **does not increase** at the handoff point.

## 3. Decision table: after forwarding or writing, who releases?

| Scenario | Handler code | Who releases the transferred reference? | Can sender still use the same reference? |
| --- | --- | --- | --- |
| Inbound handler observes only | `ctx.fireChannelRead(msg)` | Downstream handler / pipeline tail per contract. | **No**. |
| Handler consumes inbound, no forward | `ReferenceCountUtil.release(msg)` | Current handler itself. | No, after releasing to 0. |
| Handler echoes inbound via outbound pipeline | `ctx.writeAndFlush(msg)` | Outbound pipeline / transport after taking ownership. | **No**. |
| Handler sends the same data multiple times | Create a retained reference or copy for **each** handoff. | Each consumer returns its handed-over reference; creator returns its own retained reference. | Yes, **only** if a separate valid reference/instance remains and concurrent access is safe. |
| `SimpleChannelInboundHandler<ByteBuf>` with default auto-release | `ctx.writeAndFlush(msg.retain())` | Base handler returns inbound ref; outbound returns retained ref. | Do not reuse after callback unless holding a separate reference. |
| Outbound handler rejects message, no forward | `ReferenceCountUtil.release(msg); promise.tryFailure(cause);` | Rejecting outbound handler itself. | No. |
| Outbound handler forwards | `ctx.write(msg, promise)` | Earlier outbound handler / transport. | Do not arbitrarily release or complete promise. |
| Async worker needs data after callback | `msg.copy()` or `msg.retain()` before submitting. | Worker releases **its own reference** on all branches. | Callback can only use the reference it still owns. |
| `EmbeddedChannel.readOutbound()` | Test dequeues `ByteBuf` from outbound queue. | **Test** becomes owner and must release. | Channel does not release a message already read out. |

Only say "Netty will release it" when the message has been **properly handed off to a Netty component with an appropriate handling contract**. If you write a handler that abandons a message mid-way, **Netty will not guess** that the handler meant to release it.

## 4. Inbound: where does fireChannelRead transfer ownership?

`ChannelInboundHandlerAdapter.channelRead(...)` forwards messages by default. When overriding, the handler must choose to **forward**, **consume**, or **keep using explicit ownership**.

### Correct pattern: read metadata only then forward

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class ObserveInbound extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf data = (ByteBuf) msg;
            System.out.println("Readable bytes: " + data.readableBytes());
        }
        ctx.fireChannelRead(msg); // Handoff; do not release msg afterward.
    }
}
~~~

`ctx.fireChannelRead(msg)` continues through the **subsequent inbound contexts**. It does not promise the message has been processed at business level or freed immediately when the call returns: downstream may hold it for later processing per contract. What the forwarder knows for sure is **it no longer owns the handed-over reference**.

### Wrong pattern: forward then release again

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // WRONG: releasing a handed-off reference.
}
~~~

Downstream processing may hold the message for decoding, socket writing, or async execution. If an upstream handler also releases it, downstream may hit `IllegalReferenceCountException`, read invalid data, or double-release. Do not "fix" this by sprinkling `retain()` indiscriminately; fix **the ownership scope**.

### Correct pattern: consume and release manually

~~~java
import io.netty.util.ReferenceCountUtil;

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        // Process all of msg here; DO NOT forward.
        handleMessage(msg); // Application-provided function.
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

If the handler cannot handle every message type, forward unrecognized types instead of silently releasing them. If the handler creates a **new message** to send downstream, define ownership of the old and new messages independently.

## 5. SimpleChannelInboundHandler: auto-release changes the math

`SimpleChannelInboundHandler<I>` helps process inbound messages of a given type. By default, it **auto-releases** accepted messages after `channelRead0(...)` completes. That is the key difference from `ChannelInboundHandlerAdapter`.

### Wrong echo: writing msg without retaining

~~~java
final class WrongEcho extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ctx.writeAndFlush(msg); // WRONG under auto-release ownership.
        // At end of callback, base class also auto-releases msg.
    }
}
~~~

One reference is handed to outbound and then auto-released at the end of the callback; if outbound has not finished using the message, the buffer may run out of references or be double-released. Do not assume `writeAndFlush` always finishes synchronously before `channelRead0` returns.

### Correct echo: reserve a reference for outbound

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class RetainingEcho extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ctx.writeAndFlush(msg.retain());
    }
}
~~~

| Point in time | Typical `refCnt` | Who is responsible? |
| --- | --- | --- |
| Before `channelRead0` | 1 | Inbound handler. |
| After `msg.retain()` | 2 | Inbound ownership + new outbound ownership. |
| After `ctx.writeAndFlush(...)` | 2 (may change as I/O executes) | Outbound reference has been handed to pipeline. |
| After auto-release at end of callback | 1 (if outbound hasn't released yet) | Outbound pipeline. |
| After outbound finishes releasing | 0 | No one may access the buffer anymore. |

This table shows a **conceptual progression**: outbound can complete or fail very quickly, so do not depend on exact `refCnt` values at each line under concurrency. The invariant is **each ownership is released exactly once**.

### If you want to manage release manually

There is a `SimpleChannelInboundHandler(boolean autoRelease)` constructor (or matcher variants) to turn off auto-release. When `autoRelease=false`, the handler author **takes responsibility** for forwarding or releasing accepted messages. Do not disable the mechanism merely to avoid errors; keeping the default and calling `retain()` at handoffs is usually clearer.

## 6. Outbound: how do write and flush transfer ownership?

`ctx.write(msg)` is an asynchronous write request; `flush` triggers pushing pending writes through the outbound pipeline. `ctx.writeAndFlush(msg)` combines both. **Ownership handoff occurs when placing the message onto the write path**, not when the future reports success.

~~~java
// Inside a handler currently owning msg:
ChannelFuture write = ctx.writeAndFlush(msg);
// From here do not release msg, and do not continue mutating/reading
// unless holding a separate valid reference or copy from earlier.
write.addListener(future -> {
    if (!future.isSuccess()) {
        System.err.println("Write failure: " + future.cause());
    }
});
~~~

`ChannelFuture` describes the status of the **Netty-managed write operation**, not proof that the peer read, decoded, or committed the request. **A write failure also does not return message ownership to the caller**; do not release again inside the listener when the reference has already been handed to Netty.

### Wrong: releasing immediately after write

~~~java
ctx.writeAndFlush(msg);
ReferenceCountUtil.release(msg); // WRONG: ownership was transferred.
~~~

### Wrong: releasing inside the writeFuture listener

~~~java
ChannelFuture f = ctx.writeAndFlush(msg);
f.addListener(done -> ReferenceCountUtil.release(msg)); // WRONG.
~~~

In both patterns, the outbound pipeline is responsible for releasing the reference it received. Listeners should only record results, close the connection per policy, or complete **independent application state**. If the application intentionally kept **an extra reference** for another purpose, it must manage that reference separately and release it once, without confusing it with the reference handed to write.

## 7. Outbound handler: hand off on forward, release and fail promise on block

An outbound handler receives `msg` together with `ChannelPromise`. It must either **forward**, **handle itself and complete the promise**, or **reject and clean up the message**.

### Correct forwarding

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

final class OutboundObserver extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        System.out.println("Outbound type=" + msg.getClass().getSimpleName());
        ctx.write(msg, promise); // Forward both msg and promise.
    }
}
~~~

After `ctx.write(msg, promise)`, this handler **does not** release the message and **does not** call `promise.setSuccess()`: the upstream write path/transport determines completion.

### Correct rejection

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

final class RejectOversizeOutbound extends ChannelOutboundHandlerAdapter {
    private static final int MAX_BYTES = 4096;

    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        if (msg instanceof ByteBuf
                && ((ByteBuf) msg).readableBytes() > MAX_BYTES) {
            ReferenceCountUtil.release(msg); // Not forwarding => clean up here.
            promise.tryFailure(new IllegalArgumentException(
                "Message exceeds " + MAX_BYTES + " bytes"));
            return;
        }
        ctx.write(msg, promise);
    }
}
~~~

If you merely `return` without forwarding/releasing, the buffer can leak and `ChannelPromise` may never complete. If you release and still forward, downstream receives an invalid buffer. If you fail the promise and still forward the same request, the promise may already be terminal before the transport finishes writing.

**Handler ordering:** outbound events travel from the call site toward `HEAD`; if `RejectOversizeOutbound` is placed behind the `ctx.writeAndFlush` call site, it may **not be invoked**. Check pipeline ordering and message types at the filter location: a `StringEncoder` may convert a String into a ByteBuf before or after the filter depending on order.

## 8. Multiple receivers of one buffer: retain or copy *before* any handoff

Suppose you need to send the same payload to two Channels. **Do not** pass the same reference into two writes without granting separate ownership:

~~~java
// WRONG: the same ownership is handed to two outbound paths.
channelA.writeAndFlush(payload);
channelB.writeAndFlush(payload);
~~~

Clear approach when the buffer contents are **immutable across both writes**:

~~~java
// payload belongs to caller, initial refCnt typically equals 1.
ByteBuf toA = payload.retainedDuplicate(); // Add one ownership.
ByteBuf toB = payload.retainedDuplicate(); // Add one ownership.

payload.release();           // Caller returns original reference.
channelA.writeAndFlush(toA); // Ownership of toA transfers to outbound A.
channelB.writeAndFlush(toB); // Ownership of toB transfers to outbound B.
~~~

This snippet illustrates the **happy path**: production code must handle errors between creating views and submitting, releasing any unhanded references. `retainedDuplicate()` yields two buffers with **independent reader/writer indices**, yet they **share underlying memory contents**. Do not mutate bytes in shared memory while any receiver is writing/reading.

If each party requires independently mutable data, use `payload.copy()` to allocate **separate memory** rather than using a retained duplicate. The cost is allocating and copying bytes.

## 9. duplicate, slice, retainedSlice, retainedDuplicate, and copy

A common source of ownership bugs is **confusing a view that shares a reference count with an additionally retained reference**.

| API | Shares content with source? | Increments reference count? | Index/offset | When to use |
| --- | --- | --- | --- | --- |
| `buf.duplicate()` | **Yes** | **No** | Independent reader/writer indices on view. | View same bytes within **the same lifetime**, without creating independent ownership. |
| `buf.retainedDuplicate()` | Yes | **Yes** | Independent reader/writer indices. | Hand off a view to another consumer and keep a separate lifetime. |
| `buf.slice(index, length)` | Yes | **No** | View over a sub-region, indices relative to slice. | Synchronous processing while original owner is still alive. |
| `buf.retainedSlice(index, length)` | Yes | **Yes** | View over sub-region. | Hand off a portion of a message to a separate consumer. |
| `buf.readSlice(length)` | Yes | **No** | Creates slice and advances source `readerIndex`. | Synchronous parsing within the same ownership. |
| `buf.readRetainedSlice(length)` | Yes | **Yes** | Creates retained slice and advances source `readerIndex`. | Parser needs to hand a sub-frame to another handler. |
| `buf.copy()` | **No**, independent memory | New buffer has its own ownership | Data is copied. | Need independent lifetime **and** independent content; copy cost acceptable. |

Views sharing memory also **share that memory's reference-counting mechanism**. A `duplicate()` call does not increment the counter; you cannot release `buf` and still use the view as an independent buffer.

~~~java
ByteBuf source = Unpooled.copiedBuffer("abcdef", StandardCharsets.UTF_8);

ByteBuf borrowed = source.slice(0, 3);          // No retain.
ByteBuf owned = source.retainedSlice(3, 3);     // Adds one reference.

source.release();  // Borrowed has no separate lifetime; do not use anymore.
try {
    System.out.println(owned.toString(StandardCharsets.UTF_8)); // "def"
} finally {
    owned.release(); // Return retained slice's reference.
}
~~~

In this code `borrowed` only illustrates a view **not owning a separate reference**. After `source.release()`, the backing storage counter may still be greater than 0 because `owned` retained it; however, the right to use `borrowed` **was not automatically extended**: the view creator was never granted separate ownership for it.

**Do not confuse memory safety with thread safety:** `retain()` only guarantees lifetime; it **does not** synchronize operations mutating bytes, `readerIndex`, `writerIndex`, or other metadata. If two threads need to freely modify data, copy or design an immutable handoff; if only reading shared memory, ensure no thread is still writing to the same byte region.

## 10. Async handoff: buffer may be auto-released before the worker runs

In `SimpleChannelInboundHandler<ByteBuf>`, `channelRead0` will return before another worker picks up the task. If the worker holds onto the `msg` reference directly without retaining/copying, the message may already have been auto-released.

### Anti-pattern: holding msg across the callback

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workerPool.execute(() -> process(msg)); // WRONG: msg may be released.
}
~~~

### Option 1: copy to independent Java data

This is usually the easiest approach to control when input size is **bounded**:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.RejectedExecutionException;

final class CopyBeforeAsync extends SimpleChannelInboundHandler<ByteBuf> {
    private static final int MAX_INPUT = 8192;
    private final ExecutorService workers;

    CopyBeforeAsync(ExecutorService workers) {
        this.workers = workers;
    }

    private static byte[] calculate(byte[] input) {
        // Illustrates echoing data independent of ByteBuf.
        // Can be replaced with application work suitable for a worker.
        return input;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        if (msg.readableBytes() > MAX_INPUT) {
            ctx.close();
            return; // Base class still auto-releases inbound.
        }

        byte[] copy = new byte[msg.readableBytes()];
        msg.getBytes(msg.readerIndex(), copy); // Does not change readerIndex.

        try {
            workers.execute(() -> {
                try {
                    byte[] response = calculate(copy); // Application function.
                    ctx.executor().execute(() -> {
                        if (ctx.channel().isActive()) {
                            // Must have appropriate outbound encoder for byte[].
                            ctx.writeAndFlush(Unpooled.wrappedBuffer(response));
                        }
                    });
                } catch (RejectedExecutionException shuttingDown) {
                    // No executor left to write response; byte[] is collected by GC.
                } catch (RuntimeException failure) {
                    // Application chooses appropriate error/close policy.
                }
            });
        } catch (RejectedExecutionException tooBusy) {
            ctx.fireExceptionCaught(tooBusy);
        }
    }
}
~~~

This is an **illustrative handler pattern** with a simple byte echo; the application supplies an `ExecutorService` managed at the service lifecycle level and can replace `calculate(...)` with real work. Because the worker only holds `byte[]`, the inbound `ByteBuf` lifetime is not extended past the callback. However, copying has memory/CPU overhead, the worker pool needs a bounded queue, and the application must define response ordering if one Channel sends multiple concurrent requests.

**Note:** `Unpooled.wrappedBuffer(response)` is created only **inside the branch where the Channel is active** and handed straight to `writeAndFlush`. If you create a ByteBuf earlier and the executor rejects the task, application code itself must release it. Placing allocation where shown reduces this risk.

### Option 2: retained reference for tasks needing ByteBuf

When zero-copy is required and a worker only reads the data, you can retain an additional reference:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf workerView = msg.retainedDuplicate();
    try {
        workers.execute(() -> {
            try {
                processReadOnly(workerView); // Do not mutate shared bytes.
            } finally {
                workerView.release(); // Worker returns its own reference.
            }
        });
    } catch (RejectedExecutionException rejected) {
        workerView.release(); // Task was not accepted: caller cleans up.
        ctx.fireExceptionCaught(rejected);
    }
}
~~~

`workers` and `processReadOnly(...)` are application components. **There is an additional risk compared to copying:** if a task is **accepted into the queue and then cancelled before running**, the worker's `finally` block may **never execute**. Production must design an ownership mechanism for **queued-but-never-started**: clean up each item when removed/cancelled from the queue, or wrap the task in an object with idempotent cleanup and explicit ownership state transitions.

Thus, `retain()` is not a "free and always safe" method for async work. It avoids copying yet demands much more careful handling of cancellation, worker rejection, Channel closure, and executor shutdown.

## 11. ByteBufHolder: DatagramPacket and HttpContent

Not every reference-counted message appears directly as a `ByteBuf`. Examples:

- `DatagramPacket` holds a `ByteBuf` payload and sender/recipient address metadata.
- `HttpContent`/`LastHttpContent` hold a `ByteBuf` in an HTTP pipeline.
- Classes implementing `ByteBufHolder` normally provide `content()`, `retain()`, and `release()`; the lifetimes of the holder and content are linked per contract.

**Forwarding the whole holder:** if an inbound handler only observes, use `ctx.fireChannelRead(msg)`, do not release additionally. **Consuming the holder:** release the holder per contract. Never call both `packet.release()` and `packet.content().release()` for **the same ownership**, because the holder already frees the corresponding content.

Correct UDP echo example with `SimpleChannelInboundHandler<DatagramPacket>`:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;

final class UdpEcho extends SimpleChannelInboundHandler<DatagramPacket> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                DatagramPacket packet) {
        // packet is auto-released by base class after callback.
        // Create a NEW holder with a retained reference to content.
        DatagramPacket reply = new DatagramPacket(
            packet.content().retain(),
            packet.sender());
        ctx.writeAndFlush(reply); // Outbound owns reply.
    }
}
~~~

If you want to forward **the entire holder** elsewhere inside a default auto-release `SimpleChannelInboundHandler`, you must call `packet.retain()` before handoff. If creating a new holder with the same content, retain the content first and handle the new holder's ownership separately. `sender()`/`recipient()` addresses in UDP are metadata; they do not replace the payload's reference count.

### HTTP body and TLS are not exempt from ownership

When using HTTP codecs, `HttpContent` may be consumed and released by a handler, or retained for aggregation/streaming. With `SslHandler`, TLS data is decrypted into messages for subsequent handlers; the app must not keep a `ByteBuf` after a consuming callback without retaining. TLS/codec handlers manage their own internal buffers under their own contracts; **do not manually re-release buffers already transferred to them**.

## 12. Codecs that auto-manage input: read the specific class contract

Codecs such as `MessageToMessageDecoder<I>` and `MessageToMessageEncoder<I>` normally manage releasing input appropriately after decode/encode. For instance, in a `MessageToMessageDecoder<ByteBuf>`, if you want to emit the same source buffer into `out`, you must supply a retained reference before the base class releases the input.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.util.List;

final class PassThroughDecoder extends MessageToMessageDecoder<ByteBuf> {
    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
        out.add(msg.retain()); // Base class will release input.
    }
}
~~~

**Do not** write `out.add(msg)` when the base class will release the input after the callback; downstream could receive an unreferenced buffer. If creating a new `ByteBuf` via copy, the output has independent ownership and **does not need to retain input** just to keep the output alive.

`ByteToMessageDecoder` uses a **cumulation** model instead: it manages incomplete received bytes and internal buffer releases per decoder logic. Inside `decode(...)`, `readRetainedSlice(length)` is useful when passing a frame to `out`; `readSlice(length)` does not grant an independent reference. Do not arbitrarily release `ByteToMessageDecoder`'s input buffer yourself, because the decoder framework owns it and may continue using it.

~~~java
// Inside ByteToMessageDecoder.decode(...):
if (in.readableBytes() >= frameLength) {
    out.add(in.readRetainedSlice(frameLength));
    // Frame has retained ownership; downstream must process/release it.
}
~~~

This snippet only illustrates slicing a frame once `frameLength` is known and sufficient bytes are verified; real codecs must handle length prefixes, frame limits, invalid input, and cumulation states. **Do not share** a single stateful decoder instance across multiple TCP Channels.

## 13. Multiple handlers in place, ownership must still be unique

Consider a TCP pipeline:

~~~text
Socket -> [FrameDecoder] -> [StringDecoder] -> [BusinessHandler]
       -> [OutboundEncoder] -> Socket    (outbound goes in reverse)
~~~

Codecs can **change message types**, so you must identify **at each position** whether a `ByteBuf`, `String`, or `ByteBufHolder` is held:

| Position | Example message | Rule |
| --- | --- | --- |
| Inbound start | `ByteBuf` from socket | Do not retain "just in case"; forward or consume intentionally. |
| Frame decoder | `ByteBuf` / derived frame buffer | Codec framework manages cumulation; output has own ownership per codec. |
| String decoder | `String` | No `ByteBuf` refCnt on `String`; codec manages input ByteBuf per contract. |
| Business handler | `String` or DTO | Return new `String`/DTO, or if using `ByteBuf` apply retain/release properly. |
| Outbound encoder | New `ByteBuf` or other message | Once output is handed outbound, encoder does not re-release the same reference. |
| Outbound socket | ByteBuf awaiting transport | Netty outbound buffer manages it, including on write error or Channel close. |

**Non-sharable / sharable handlers:** a `@Sharable` handler is only safe if it never stores Channel A's `ByteBuf` in a field where Channel B could overwrite it. Valid reference counting **does not** replace per-Channel state isolation. Each `ChannelHandlerContext` is a separate position; always use the `ctx` for the current message.

## 14. Write and ChannelFuture: success, failure, connection close

A Channel write can be in one of these states:

1. Write succeeds: the outbound buffer can release the message when transport finishes processing it.
2. Write fails: the outbound pipeline/transport is responsible for handling the received message; the listener only observes the error and decides the next action.
3. Channel closes with pending messages: Netty handles pending outbound per Channel lifecycle, yet **messages held by the application in another queue** must still be cleaned up by the application.
4. Write intercepted by an application outbound handler: that handler must release or forward onward and complete the promise appropriately.

~~~java
// Write a message whose ownership is ready to hand off:
ChannelFuture future = ctx.writeAndFlush(msg);
future.addListener(done -> {
    if (!done.isSuccess()) {
        System.err.println("Write failed: " + done.cause());
        done.channel().close(); // Strictly per application error policy.
    }
    // DO NOT release(msg) here.
});
~~~

A successful future only describes completion of the I/O tracked by Netty. If the application needs to know the peer **processed** the request, there must be a protocol-level response/ACK; do not use `future.isSuccess()` as proof of business transaction success.

## 15. Backpressure and business queue ownership

`WRITE_BUFFER_WATER_MARK` and `Channel.isWritable()` help the application detect Netty's pending outbound level. However, data held by the application's **business queue** sits **outside** Netty's outbound buffer responsibility until handed off.

~~~text
Application producer
   |
   v
Application queue (ownership: application)
   |
   +-- drop/cancel --> application must release pending ByteBuf
   |
   +-- ctx.write --> transfer ownership to Netty outbound buffer
                        |
                        +-- flush/write/close --> Netty manages received reference
~~~

If the queue becomes full and you choose to drop a message, you **must release** the never-handed-off reference. If the queue drains successfully into `ctx.write(...)`, **do not release it again** from the queue. Dequeuing an item and transferring ownership must be designed atomically enough per your concurrency policy so two threads never release or write the same reference concurrently.

**Do not treat `isWritable()` as a promise that every write will succeed.** Writability can change when peers slow down; limit both queues and in-flight requests, and use future listeners to observe write results. When pausing reads via `AUTO_READ=false`, account for control frames/ACKs and how reads are resumed to avoid application-level deadlocks.

## 16. Testing ownership with EmbeddedChannel

`EmbeddedChannel` runs the pipeline in memory, suitable for verifying **who owns a ByteBuf after each handoff**. The following tests require no open TCP ports or network `EventLoopGroup`.

### Java test suite: forward, echo, and reject

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;

import java.nio.charset.StandardCharsets;

public final class OwnershipContractTest {
    static final class Forward extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            ctx.fireChannelRead(msg); // Do not release after handoff.
        }
    }

    static final class Echo extends SimpleChannelInboundHandler<ByteBuf> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
            // Auto-release inbound: outbound must have its own reference.
            ctx.writeAndFlush(msg.retain());
        }
    }

    static final class Reject extends ChannelOutboundHandlerAdapter {
        @Override
        public void write(ChannelHandlerContext ctx,
                          Object msg, ChannelPromise promise) {
            ReferenceCountUtil.release(msg);
            promise.tryFailure(
                new IllegalArgumentException("Rejected by test handler"));
        }
    }

    static void check(boolean condition, String detail) {
        if (!condition) {
            throw new AssertionError(detail);
        }
    }

    static void testForward() {
        EmbeddedChannel ch = new EmbeddedChannel(new Forward());
        try {
            ByteBuf source = Unpooled.copiedBuffer(
                "forward", StandardCharsets.UTF_8);

            ch.writeInbound(source);
            ByteBuf received = ch.readInbound();
            check(received != null, "Forwarded message was lost");
            try {
                check(received.refCnt() == 1, "Forward must not retain extra");
                check("forward".equals(
                    received.toString(StandardCharsets.UTF_8)),
                    "Wrong inbound content");
            } finally {
                received.release(); // Test took ownership from inbound queue.
            }
            check(source.refCnt() == 0, "Test has not released message");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void testEchoWithRetain() {
        EmbeddedChannel ch = new EmbeddedChannel(new Forward(), new Echo());
        try {
            ByteBuf source = Unpooled.copiedBuffer(
                "echo", StandardCharsets.UTF_8);

            ch.writeInbound(source);
            ByteBuf out = ch.readOutbound();
            check(out != null, "Missing outbound echo");
            try {
                check("echo".equals(out.toString(StandardCharsets.UTF_8)),
                    "Wrong echo content");
                check(out.refCnt() > 0,
                    "Buffer released before outbound consumer used it");
            } finally {
                out.release(); // Test owns the dequeued outbound message.
            }
            check(source.refCnt() == 0, "Echo has leaked reference");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    static void testRejectedWrite() {
        EmbeddedChannel ch = new EmbeddedChannel(new Reject());
        try {
            ByteBuf source = Unpooled.copiedBuffer(
                "reject", StandardCharsets.UTF_8);

            ChannelFuture future = ch.writeAndFlush(source);
            check(future.isDone(), "Promise was not completed");
            check(!future.isSuccess() && future.cause() != null,
                "Promise must fail");
            check(source.refCnt() == 0,
                "Rejecting outbound handler must release");
            check(ch.readOutbound() == null,
                "Rejected message must not appear in outbound queue");
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        testForward();
        testEchoWithRetain();
        testRejectedWrite();
        System.out.println("Ownership contract: PASS");
    }
}
~~~

**Interpreting the results:**

1. `testForward` proves handler A hands the message to the downstream inbound queue; when the test retrieves it with `readInbound()`, **the test** is responsible for releasing it.
2. `testEchoWithRetain` proves `SimpleChannelInboundHandler` can auto-release inbound while outbound still retains a reference thanks to `retain()`. When the test reads outbound and releases it, the final count reaches 0.
3. `testRejectedWrite` proves the outbound handler releases the rejected message itself and marks `ChannelPromise` as failed. No message is sent to the outbound queue.

`finishAndReleaseAll()` frees messages **still remaining in the queues** of `EmbeddedChannel`. It **does not replace** the obligation to release messages the test already retrieved via `readInbound()/readOutbound()`, or buffers held in an application field or executor.

**Testing limitations:** `EmbeddedChannel` does not accurately simulate kernel send buffer pressure, real TCP sockets, epoll/kqueue/io_uring, or TLS handshakes. It is well suited for verifying local ownership, yet integration tests under real load are still needed to catch races when requests are cancelled or Channels close.

## 17. Leak detector, refCnt assertions, and error handling

Netty has `ResourceLeakDetector` to find reference-counted buffers forgotten without release. In **test environments**, a high check level can be enabled:

~~~bash
# Example JVM option for tests (high overhead):
-Dio.netty.leakDetection.level=paranoid
~~~

In production, pick a leak detection level matching performance and observability needs. `PARANOID` level can slow systems down considerably, so do not treat it as a default setting for high-load servers.

When tracing ownership is needed:

~~~java
ByteBuf msg = ...; // A live buffer genuinely owned by the application.
msg.touch("received before handing off to async worker");
// Once handed off, do not access/release the same reference anymore.
~~~

`touch(hint)` helps attach tracing markers for the leak detector, yet **does not change `refCnt`** and does not release the buffer. Do not put passwords, tokens, encryption keys, or personal data into logs/hints just to investigate leaks.

### Using refCnt checks in the right places

- In tests owning the message, you can assert `refCnt()==1` before handoff and `refCnt()==0` after **all** references are released.
- Do not assert intermediate values of an asynchronous write when another EventLoop can change them between statements.
- `IllegalReferenceCountException` typically indicates using a message with no remaining access rights, or releasing more times than retained. Before adding `retain()`, redraw ownership rather than masking the bug.
- Java GC does not replace `release()`. Running without exceptions does not prove there are no leaks; many bugs only appear as direct memory climbs or under sustained load.

## 18. Common bugs and how to fix them

| Symptom / anti-pattern | Cause | Fix |
| --- | --- | --- |
| `ctx.fireChannelRead(msg); msg.release();` | Releasing a reference already transferred downstream. | Remove release; if keeping separately, retain/copy **before** handoff. |
| `ctx.writeAndFlush(msg); msg.release();` | Double ownership / early release after write. | Do not release a reference already handed to outbound. |
| `writeFuture.addListener(f -> msg.release())` | Assuming caller still owns buffer when write completes. | Listener handles result; Netty manages received message. |
| `SimpleChannelInboundHandler<ByteBuf>` echo without `retain()` | Auto-release inbound and outbound use the same reference. | `ctx.writeAndFlush(msg.retain())`. |
| Handler overrides `channelRead` and returns without forward/release | Message forgotten. | Forward matching types or consume and release. |
| Outbound handler blocks write without release/`tryFailure` | Leak and hung future. | Release still-owned message and fail promise. |
| `out.add(msg)` inside `MessageToMessageDecoder` that auto-releases input | Output has no separate reference. | `out.add(msg.retain())` or create a new output. |
| `buf.slice()` or `buf.duplicate()` used after memory runs out of refs | View does not increment `refCnt`. | `retainedSlice/retainedDuplicate` or `copy()`. |
| One `ByteBuf` sent to two Channels without extra references | Both outbound paths will release the same ownership. | Provide a retained reference/copy for **each** consumer. |
| Async worker uses `msg` after callback returns | Base handler auto-released or upstream transferred rights. | Copy/retain before submitting; clean up every branch. |
| Cancelling queued task leaks retained ByteBuf | Task never ran so `finally` in body was never invoked. | Clean up when cancelling queued items; consider copying to `byte[]`. |
| `DatagramPacket.release()` followed by `content().release()` | Duplicate release of the same ownership. | Follow holder contract, do not arbitrarily release both. |
| Application queue drops message without releasing | Message was never handed to Netty so app still owns it. | Release on drop/cancel/overflow paths. |
| Channel closed yet memory keeps growing | Custom queue, retained buffer, timer, or worker still holds message. | Review ownership outside Netty outbound buffer and lifecycle cleanup. |
| Shared handler stores Channel A's `ByteBuf` in a field | Connection state/lifetimes mix, possible races. | Use per-Channel handlers or Channel-isolated state. |
| `future.isSuccess()` used as application ACK | Write completion differs from peer processing. | Add protocol-level ACK/correlation ID. |

## 19. Real-world application scenarios

**Scenario A — TCP echo:** `SimpleChannelInboundHandler<ByteBuf>` receives 1024 bytes and needs to echo the entire buffer. Because the base class auto-releases, you must retain before `writeAndFlush`. If using `ChannelInboundHandlerAdapter` and passing directly to outbound without auto-release, retaining is normally unnecessary because you transfer **the exact same ownership** from inbound to outbound.

**Scenario B — gateway logs then forwards:** A logging handler only reads `readableBytes()`/metadata and calls `ctx.fireChannelRead(msg)`. It must not release; the logger must also not store `msg` in an async queue without copying/retaining. If logging contents is required, control sensitive data and size limits.

**Scenario C — fan-out to multiple clients:** A read-only snapshot is sent to three Channels. Give a retained duplicate to each outbound path or create independent copies; the creator returns the original reference. If one Channel is slow, monitor `isWritable()` and limit queues; never mutate shared backing bytes while writes are pending.

**Scenario D — UDP telemetry:** `SimpleChannelInboundHandler<DatagramPacket>` receives a packet and sends a reply. Create a new outbound `DatagramPacket` with `packet.content().retain()` and the sender address, or retain the entire holder via `packet.retain()` when forwarding. Do not manually release the inbound holder again if auto-release is enabled.

**Scenario E — worker timeout:** A handler can copy up to 8 KiB of input into `byte[]` and offload it. If choosing to retain the ByteBuf instead of copying, define who releases when the worker finishes, when submission is rejected, when the Channel closes, or when the task is cancelled **before running**. A Future timeout does not automatically release the buffer.

**Scenario F — TLS/HTTP server:** `SslHandler` and codecs transform messages across layers. Never directly free an input owned by a decoder. With `HttpContent` or `ByteBufHolder`, release according to the holder contract. A successful TLS write future does not replace an ACK from the business system.

## 20. Hands-on exercises

1. **Trace ownership:** with `ChannelInboundHandlerAdapter`, describe the owner after `fireChannelRead`, after `ctx.write`, and after `writeAndFlush`; explain why `refCnt` does not need to increase when merely transferring a single reference.
2. **Fix echo:** write two `ByteBuf` echo handlers: one extending `ChannelInboundHandlerAdapter` transferring the message to outbound; one extending `SimpleChannelInboundHandler<ByteBuf>`. Clarify when `retain()` is needed.
3. **Derived buffers:** create `slice`, `retainedSlice`, `duplicate`, and `copy` from the same source; try releasing the source, measure `refCnt`, and explain how ownership of each view is managed. Only access when references are still valid.
4. **Outbound reject:** modify `RejectOversizeOutbound` to reject messages over the limit; use `EmbeddedChannel` to assert the future failed and `refCnt()==0`.
5. **Fan-out:** send a payload to three `EmbeddedChannel`s using retained duplicates or copies; try closing one Channel early and verify the remaining two Channels suffer no `refCnt` errors.
6. **Async cleanup:** use a bounded executor with two branches: task run and task rejected. Also try cancelling a task while still queued; prove no reference remains held after every branch.
7. **UDP holder:** receive a `DatagramPacket` and echo to the sender. Compare creating a new holder from `packet.content().retain()` with forwarding the original holder via `packet.retain()`.
8. **Backpressure:** build an application queue with a byte limit; when the queue drops an unhanded item, release it; once a write has handed off, do not release from the queue again. Test races between producer, consumer, and Channel close.
9. **Leak diagnosis:** enable leak detector at `paranoid` level in tests, intentionally write a handler that swallows a `ByteBuf` without releasing, observe the warning, and fix the ownership contract. Do not keep that heavy setting as a production default.

### Self-check questions

1. **Does `fireChannelRead(msg)` automatically `retain()`?** No; it normally only transfers ownership of the existing reference.
2. **After `ctx.writeAndFlush(msg)`, may you call `release(msg)`?** No, once that reference has been handed off to the outbound pipeline.
3. **Why does `SimpleChannelInboundHandler<ByteBuf>` need `retain()` when echoing the same buffer?** Because the base class auto-releases the inbound reference after the callback; outbound needs a separate reference.
4. **Does `duplicate()` increment `refCnt`?** No; `retainedDuplicate()` grants an additional reference.
5. **How does `copy()` differ from `retainedSlice()`?** Copy allocates independent memory; retained slice shares backing bytes while holding its own lifetime ownership.
6. **What must an outbound handler rejecting a write do?** Release the unforwarded message and fail `ChannelPromise`.
7. **When a write `ChannelFuture` succeeds, has the peer committed business work?** No; a protocol-level ACK is required.
8. **If a worker holds a `ByteBuf` yet the Future is cancelled before the task runs, who releases?** The task/queue management component must have independent cleanup; `finally` in the task never runs if the task never starts.
9. **Can `DatagramPacket.release()` release its content?** Yes, per the holder contract; do not arbitrarily release the same ownership again.
10. **When retrieving a `ByteBuf` from `EmbeddedChannel.readOutbound()`, who must release it?** The test/code that retrieved the message.
11. **Does `retain()` make a ByteBuf thread-safe?** No; it only preserves lifetime, not synchronizing operations on shared byte regions.
12. **If an application queue drops an unwritten message, who releases it?** The application still owns the message and must release on the drop path.

**Completion criteria:** You can trace a message from inbound handler to outbound transport, pinpoint the exact owner after every forward/write, allocate and return references when multiple consumers or async tasks are needed, understand auto-release on base handlers/codecs, and write tests proving neither leaks nor double-releases on both write success and write rejection.

## 21. Official references

- [Netty 4.2 — `ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html): `refCnt`, `retain`, `release`, `slice`, `retainedSlice`, `duplicate`, and `copy`.
- [Netty 4.2 — `ReferenceCounted`](https://netty.io/4.2/api/io/netty/util/ReferenceCounted.html) and [`ReferenceCountUtil`](https://netty.io/4.2/api/io/netty/util/ReferenceCountUtil.html): release contracts and utilities for generic messages.
- [Netty Wiki — Reference counted objects](https://netty.io/wiki/reference-counted-objects.html): ownership, transfer, derived buffers, and leak detection.
- [Netty 4.2 — `ChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandler.html), [`ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html): `channelRead`, `fireChannelRead`, `write`, and `writeAndFlush`.
- [Netty 4.2 — `SimpleChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/SimpleChannelInboundHandler.html): `autoRelease` in `channelRead0`.
- [Netty 4.2 — `ChannelOutboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelOutboundHandler.html), [`ChannelPromise`](https://netty.io/4.2/api/io/netty/channel/ChannelPromise.html): handling `write` and operation outcomes.
- [Netty 4.2 — `ByteBufHolder`](https://netty.io/4.2/api/io/netty/buffer/ByteBufHolder.html) and [`DatagramPacket`](https://netty.io/4.2/api/io/netty/channel/socket/DatagramPacket.html): holder reference counts and UDP payloads.
- [Netty 4.2 — `MessageToMessageDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/MessageToMessageDecoder.html), [`MessageToMessageEncoder`](https://netty.io/4.2/api/io/netty/handler/codec/MessageToMessageEncoder.html), [`ByteToMessageDecoder`](https://netty.io/4.2/api/io/netty/handler/codec/ByteToMessageDecoder.html): ownership and release across codecs.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html), [`ResourceLeakDetector`](https://netty.io/4.2/api/io/netty/util/ResourceLeakDetector.html): testing and investigating memory leaks.

> **Core rule:** **Forwarding or writing is handing over ownership; consuming means releasing; wanting to use after handoff means retaining or copying beforehand.** Every reference must have exactly one cleanup responsibility, including when a worker is cancelled, an outbound promise fails, the Channel closes, or the application drops messages due to backpressure.
