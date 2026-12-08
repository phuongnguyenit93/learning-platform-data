# Derived Buffers, retainedSlice, and retainedDuplicate

In Netty, many `ByteBuf` operations **do not copy bytes**; instead they create a new **view** pointing to the same memory region. For example, `slice()` creates a view over a slice of data, `duplicate()` creates a view with its own read/write indices, while `retainedSlice()` and `retainedDuplicate()` retain additional reference ownership so the view can live independently of when the original buffer's owner calls `release()`.

This mechanism reduces data copying when splitting headers/payloads, forwarding frames, implementing codecs, or emitting responses in Netty. Yet it is also the source of many hard-to-reproduce bugs: **use-after-release, double-release, keeping a large direct memory region alive just to use a few bytes, or mutating data while another Channel is writing it**.

This lesson belongs to the **Reference Management** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module. Its goal is to understand accurately the differences among **unretained views**, **views with retained ownership**, and **independent copies**; apply them in `ChannelPipeline`, `SimpleChannelInboundHandler`, asynchronous processing with `EventLoop`, `EmbeddedChannel` testing, and proper backpressure organization.

## 1. What is a derived buffer?

A `derived buffer` is a `ByteBuf` created from another `ByteBuf` via an operation such as `slice()` or `duplicate()`. Normally, it **shares the same storage** with the source buffer:

~~~text
Storage holds:    [ H ][ D ][ R ][ P ][ I ][ N ][ G ]
                    0    1    2    3    4    5    6
                     \_________    \_______________
                         |                 |
                         |                 +-- payload slice(3, 4)
                         |
                         +-- header slice(0, 3)

Original ByteBuf:
  data = HDRPING, original capacity / indices

Header view:
  data = HDR, readerIndex=0, writerIndex=3

Payload view:
  data = PING, readerIndex=0, writerIndex=4

Different views can access the same storage concurrently.
No byte copy happens merely because two ByteBuf objects exist.
~~~

**Sharing storage** means a change at the corresponding byte in view A is visible through view B. **Independent read/write indices** do not mean independent data; each view can read at its own position while still looking at the original bytes.

Two properties must be distinguished:

- **Memory/storage ownership:** how long the underlying memory is kept valid, and who must call `release()`.
- **Read/write indices:** which slice the view looks at and which index advances when calling `readByte()` or `writeByte()`.

If you only care whether data is copied, you understand **half** the story; the other half is **reference counting**.

## 2. Revisiting reference counting before using views

Reference-counted `ByteBuf`s provide `refCnt()`, `retain()`, and `release()`:

- `retain()`: retains an additional reference right to the data, used when extending buffer lifetime.
- `release()`: returns one reference right; when no reference rights remain, storage can be reclaimed or reused.
- `refCnt()`: serves diagnostics and understanding of the mechanism, and **should not** be used as a conditional replacing an ownership contract.
- Using a `ByteBuf` after its valid ownership and lifetime have ended can cause `IllegalReferenceCountException` or invalid behavior per contract.

~~~text
                 One ByteBuf storage region
                          |
                 initial owner has ref
                          |
             +------------+-------------+
             |                          |
        Borrow view only           Keep view for later
        slice()/duplicate()        retainedSlice()
             |                     retainedDuplicate()
     Does not extend lifetime           |
             |                     adds retention right
     Parent owner releases              |
             |                     Parent releases
     View NO LONGER guaranteed          |
     safe to use                   retained view
                                   remains valid
                                        |
                               retained view.release()
                                        |
                                   resource eligible
                                   to be reclaimed
~~~

In Netty 4.x, `slice()` and `duplicate()` do not automatically increment the reference count. Operations like `retainedSlice()` and `retainedDuplicate()` create views that **retain additional usage rights over the storage**. Across pooled/derived implementations, how counters are represented on view and parent can differ; do not design logic assuming `view.refCnt()` must always equal a specific value of `parent.refCnt()`.

**A practical rule more important than `refCnt` numbers:** every transferred or retained ownership must have **a matching `release` by the final owner**. Do not release an unretained view as if it were an independent copy while still using the parent.

### Retain is not copy

`retain()` adds a reference-holding right; it **does not copy data**. If you need a copy you can mutate freely without affecting the source, use `copy()` or copy into a `byte[]`.

## 3. Comparing derived buffer operations

| API | Visible data region | Separate indices? | Copies bytes? | Retains own lifetime for use after parent release? |
| --- | --- | --- | --- | --- |
| `slice(index, length)` | Specified range | Yes; usually starts reader=0, writer=length | No | **Does not** auto-retain |
| `readSlice(length)` | `length` bytes from current reader index | Yes; parent advances reader index | No | **Does not** auto-retain |
| `duplicate()` | Entire `ByteBuf` region represented by view | Yes; initialized from current indices | No | **Does not** auto-retain |
| `retainedSlice(index, length)` | Specified range | Yes | No | **Yes**, per retained view contract |
| `readRetainedSlice(length)` | Range from reader index; parent advances reader index | Yes | No | **Yes** |
| `retainedDuplicate()` | Entire `ByteBuf` region represented by view | Yes | No | **Yes** |
| `copy(index, length)` | Specified range | Yes | **Yes** | **Yes**, independent storage |

Usage-wise, `retainedSlice()` and `retainedDuplicate()` are equivalent to obtaining a view that is **retained**, yet Netty may optimize their implementations differently from `slice().retain()` / `duplicate().retain()`. Do not rely on subclass structure or internal counter details.

To avoid confusion:

- `slice` and `retainedSlice`: same idea of **taking a slice of bytes**, differing in lifetime retention.
- `duplicate` and `retainedDuplicate`: same idea of **viewing the full buffer with independent indices**, differing in lifetime retention.
- `copy`: creates **independent data**, suited when content must be mutated or kept long term.
- Prefix `read` in `readSlice` / `readRetainedSlice`: adds the action of **advancing the source's `readerIndex`**.

## 4. Slice and readSlice: extracting the exact byte range

Suppose a message extracted completely by a frame decoder has a 2-byte header and a 4-byte payload:

~~~text
Original readable bytes:
   [ 0x01 ][ 0x02 ][ P ][ I ][ N ][ G ]
      ^                     ^
      |                     |
  readerIndex          payload starts
      |
  bytes 0,1 = header; bytes 2..5 = payload

header:  slice(readerIndex, 2)
payload: slice(readerIndex + 2, 4)
~~~

Use `slice(index, length)` when you want a slice **by absolute index in the current view** without changing the parent's indices:

~~~java
import io.netty.buffer.ByteBuf;

static void inspectFrame(ByteBuf frame) {
    int start = frame.readerIndex();
    int available = frame.readableBytes();
    if (available < 2) {
        throw new IllegalArgumentException("Missing header");
    }

    ByteBuf headerView = frame.slice(start, 2);
    ByteBuf payloadView = frame.slice(start + 2, available - 2);

    int version = headerView.getUnsignedByte(0);
    int kind = headerView.getUnsignedByte(1);
    int size = payloadView.readableBytes();

    // Read views IMMEDIATELY while frame is alive.
    // Do not release headerView/payloadView separately since not retained.
    // This example only inspects, without transferring ownership elsewhere.
}
~~~

If you only need sequential reads, `readSlice(length)` can keep the code shorter:

~~~java
static void readFrameFields(ByteBuf frame) {
    if (frame.readableBytes() < 2) {
        throw new IllegalArgumentException("Missing header");
    }

    ByteBuf header = frame.readSlice(2);
    ByteBuf payload = frame.readSlice(frame.readableBytes());

    // Parent has advanced readerIndex to end of frame.
    // header and payload are borrowed views; use only
    // while frame still has valid ownership/lifetime.
}
~~~

**Do not send unretained views for asynchronous processing** if the parent will be released right after the callback. `readSlice` may advance the reader index, yet **does not** turn into extended ownership.

### Impact on arrayOffset

For heap buffers with `hasArray() == true`, a `slice()` can have a different `arrayOffset()` than its parent. If you must pass the view to a synchronous API reading `byte[]`, always use:

~~~java
if (payloadView.hasArray()) {
    byte[] bytes = payloadView.array();
    int offset = payloadView.arrayOffset()
            + payloadView.readerIndex();
    int length = payloadView.readableBytes();
    // Only read [offset, offset + length) while view is still valid.
}
~~~

Do not infer direct/heap from the existence of a derived view: `slice()` preserves the underlying storage type; `CompositeByteBuf` may not have a single backing array.

## 5. duplicate(): independent indices, still shared content

`duplicate()` is suitable when you want to read the same data region with **a separate set of indices** without advancing the source's `readerIndex`.

~~~java
ByteBuf original = ...; // Owned and still alive.

ByteBuf view = original.duplicate();

int before = original.readerIndex();
if (view.isReadable()) {
    view.readByte(); // Only view's readerIndex advances.
}

// original.readerIndex() is still before.
// Yet original and view still point to the same storage.
~~~

If you modify a byte via `setByte(index, value)`, the change may appear in both views. Thus `duplicate()` is **not** a snapshot and **does not create thread-safety**.

When an async task needs to read the buffer after the Netty callback ends, `duplicate()` is not enough: consider `retainedDuplicate()` or copying into a data structure with independent ownership.

## 6. retainedSlice(): keeping payload after parent auto-release

A common Netty scenario: `SimpleChannelInboundHandler<ByteBuf>` defaults to **auto-releasing** the inbound message after `channelRead0()` finishes. The handler only wants to forward the frame's payload outbound or downstream without copying bytes.

**Wrong — unretained view:**

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf frame) {
    ByteBuf payload = frame.slice(
            frame.readerIndex() + 2,
            frame.readableBytes() - 2);

    // DANGEROUS: frame will be auto-released by SimpleChannelInboundHandler
    // immediately after this method finishes.
    ctx.writeAndFlush(payload);
}
~~~

In some cases where writes execute quickly on the same EventLoop, the bug may **not surface right away**; yet it violates the ownership contract: Netty may still need `payload` after the parent has been released. Never rely on lucky flush timing.

**Correct — hand off a retained view to outbound:**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class StripTwoByteHeaderHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf frame) {
        final int headerSize = 2;
        if (frame.readableBytes() < headerSize) {
            ctx.close();
            return;
        }

        int payloadStart = frame.readerIndex() + headerSize;
        int payloadLength = frame.readableBytes() - headerSize;

        ByteBuf payload = frame.retainedSlice(
                payloadStart, payloadLength);

        // Hand payload ownership to Netty outbound.
        ctx.writeAndFlush(payload)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // DO NOT call payload.release() here.
        // Handler will auto-release original frame after callback.
    }
}
~~~

Key points of this snippet:

1. `retainedSlice` creates a view over the exact payload, **without copying** bytes.
2. The view holds a **reference retention right** sufficient to keep storage valid when the inbound parent is auto-released.
3. Once `ctx.writeAndFlush(payload)` succeeds at accepting the message, outbound ownership transfers to Netty. **Do not release** `payload` again in the handler.
4. Netty manages releasing outbound messages per pipeline contract; the future is for observing success/failure, not a signal that "it's time to manually release payload again."
5. If you do not send outbound and instead store the view for later use, the code owning the view must release it on every success, error, and cancel branch.

Note that **the entire backing memory block stays alive**, not just the small payload slice; if the parent is a large allocation, holding a small retained slice for a long time can pin a large memory region.

## 7. retainedDuplicate(): echo without copying data

When a handler needs to reply with **all currently readable data** without modifying bytes, `retainedDuplicate()` is often more convenient than `copy()`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class EchoBytesHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {

        // Create view with separate reader/writer indices and
        // retain an additional usage right over storage for outbound.
        ByteBuf outbound = msg.retainedDuplicate();

        ctx.writeAndFlush(outbound)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // Do not release outbound; Netty has taken ownership.
        // msg will be auto-released after callback.
    }
}
~~~

Why isn't `duplicate()` enough? Because when `channelRead0` completes, `SimpleChannelInboundHandler` auto-releases the received message. `duplicate()` does not retain an additional reference to guarantee the view stays alive while writes are pending; `retainedDuplicate()` solves that exact lifetime boundary.

**However, `retainedDuplicate` does not create a snapshot:** if the source is modified after transferring ownership, outbound may see mutated bytes. For data needing immutability across workers or Channels, consider `copy()`, encoding before emission, or explicitly designing who is allowed to mutate memory.

### When to copy instead of retainedDuplicate?

| Requirement | Typical choice |
| --- | --- |
| Echo exact payload, write outbound immediately via same pipeline | `retainedDuplicate()` |
| Extract one payload field and forward without copying | `retainedSlice(...)` |
| Another library processes asynchronously and does not understand `ByteBuf`/release | Copy to DTO/`byte[]` |
| Need to modify reply without altering input | `copy()` or allocate new buffer |
| Keep a few bytes from a huge frame for several minutes | Copy small slice to avoid pinning large allocation |
| Multiple independent consumers with different lifetimes | Clear ownership per consumer, usually copy or retain per branch |
| Move buffer out of process / persist durably | Appropriate serialization/copy, do not keep `ByteBuf` views long term |

## 8. readRetainedSlice() and ownership when a parser consumes data

`readRetainedSlice(length)` both **advances the source's reader index** and returns a **retained** view that can outlive the parent. It fits when a parser already knows the exact length of the section to extract:

~~~java
static ByteBuf extractPayload(ByteBuf frame) {
    if (frame.readableBytes() < 2) {
        throw new IllegalArgumentException("Missing header");
    }

    int payloadLength = frame.readableBytes() - 2;
    frame.skipBytes(2); // Advance reader index past header.
    return frame.readRetainedSlice(payloadLength);
}
~~~

Key contract: **the caller owns the returned ByteBuf** and must transfer ownership to the pipeline/Netty or release it if not forwarded. The parent frame retains its own ownership and must be released per the inbound lifecycle.

The snippet below illustrates consuming a view in place, without holding it past the callback:

~~~java
ByteBuf frame = ...; // Code currently owns valid frame.
ByteBuf borrowed = frame.readSlice(4); // No retain.

// Process borrowed synchronously while frame is still alive.
// DO NOT release borrowed separately as an independent reference.
// When code owning frame finishes, release frame exactly once.
~~~

If replaced with `readRetainedSlice(4)`, the view retains an additional reference, so the receiver must release the view or transfer ownership properly.

## 9. Ownership by handler type: it's not just about API names

Netty handlers have different reference-management contracts. You must identify **who owns the message after each call**:

| Pipeline position | What to do |
| --- | --- |
| `SimpleChannelInboundHandler<ByteBuf>` with default auto-release | To keep data past callback, copy or use a retained view |
| `ChannelInboundHandlerAdapter` receiving and **consuming** inbound ByteBuf | Release manually in `finally`, even if parsing fails |
| Adapter only calling `ctx.fireChannelRead(msg)` | Transfers ownership to next handler; do not also release `msg` |
| `ByteToMessageDecoder` managing cumulation | Follow decoder contract; do not manually free Netty's internal buffer |
| `ctx.writeAndFlush(buf)` | Outbound receives ownership per contract; do not release immediately after call |
| Business task holding retained view | Task/coordinator must release view on completion or cancellation |
| `EmbeddedChannel.readOutbound()` | Test receives message ownership; must release after asserting |

### Example of manual release when consuming inbound

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

final class InspectAndDiscardHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object message) {
        try {
            ByteBuf buf = (ByteBuf) message;
            if (buf.isReadable()) {
                int kind = buf.getUnsignedByte(buf.readerIndex());
                // Observe metadata only; do not retain buffer.
                recordKind(kind); // Application function, non-blocking.
            }
        } finally {
            // Handler consumes message itself, does not forward.
            ReferenceCountUtil.release(message);
        }
    }

    private static void recordKind(int kind) {
        // Illustrative: update lightweight counter or metric only.
    }
}
~~~

A common mistake is creating a `slice()` and calling `release()` on both parent and slice as if they were **two** independent buffers. With an unretained derived view, two releases can exhaust reference rights and cause other branches to read freed memory.

### An example that does not need retain

If a `ChannelInboundHandlerAdapter` only creates a view for synchronous reading and then forwards the whole message to the next handler via `ctx.fireChannelRead(msg)`, the code can use a temporary `slice()` without retaining: the view is only borrowed **while the handler still has usage rights to the message**. After forwarding, do not use the borrowed view again without explicit ownership.

## 10. Passing a retained view to another executor: lifetime and concurrency

One `EventLoop` can serve many `Channel`s; never block an EventLoop for JDBC, heavy compression, or CPU-intensive processing. When offloading is needed, keeping a retained view is an option that requires lifecycle coordination:

~~~text
Netty EventLoop
  │
  ├── inbound ByteBuf / frame
  │
  ├── retainedSlice(payload)
  │
  ├── submit to bounded business executor
  │            │
  │            ├── read payload, long parse
  │            ├── extract DTO/result
  │            └── release retained view in finally
  │
  └── inbound handler completes
        │
        └── auto-release parent frame
             (retained view keeps storage alive if owned properly)
~~~

Illustrative pattern, with an application-managed bounded executor:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf frame) {

    int payloadStart = frame.readerIndex();
    int payloadLength = frame.readableBytes();
    ByteBuf held = frame.retainedSlice(payloadStart, payloadLength);

    try {
        businessExecutor.execute(() -> {
            try {
                // Do not mutate original buffer from another thread;
                // convert data into an independent DTO/value.
                byte[] bytes = new byte[held.readableBytes()];
                held.getBytes(held.readerIndex(), bytes);

                Result result = service.process(bytes);
                ctx.executor().execute(() -> {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(encodeResult(result));
                    }
                });
            } finally {
                held.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        // Executor rejected before accepting task:
        // handler still owns held, must return reference.
        held.release();
        ctx.close();
    }
}
~~~

Here `businessExecutor`, `Result`, `service`, and `encodeResult` are hypothetical application components; the snippet illustrates ownership and is not a complete class. Production code must handle service errors, timeouts, rejection of `ctx.executor().execute(...)` on shutdown, in-flight limits, and cleanup of cancelled tasks.

**Subtle point:** a retained view solves **lifetime**, not **thread-safety**. If the EventLoop still mutates storage while the worker reads, even with a valid `refCnt` you risk data races or reading inconsistent bytes. It is best to decode into a DTO/`byte[]` when data is not large, or designate the buffer as **read-only by contract** while shared.

A **small retained slice** can still hold onto a huge parent's entire storage region. If it must sit in a long queue, copying just the needed slice reduces direct memory pressure at the cost of one copy.

## 11. Derived buffers with heap/direct and pooling

`slice/duplicate/retained...` operations are **view and reference-counting** mechanisms, not tied exclusively to heap or direct memory:

- Heap `ByteBuf` may expose `byte[]` via `hasArray()`, yet a view still has its own `arrayOffset()` and remains subject to lifetime.
- Direct `ByteBuf` does not provide an ordinary Java array; `getBytes` or `nioBuffer` can be used without copying protocol logic.
- Pooled `ByteBuf` can reuse memory regions once references are returned; using a view after release is especially dangerous.
- `CompositeByteBuf` may consist of multiple components; a derived view does not guarantee a single underlying array.
- `ByteBufAllocator` is used to allocate buffers; an independently created buffer must be released unless ownership is transferred elsewhere.

~~~java
ByteBuf source = ctx.alloc().directBuffer(128);
try {
    source.writeBytes(new byte[] {1, 2, 3, 4});

    // Borrow only to read immediately; do not release view separately.
    ByteBuf borrowed = source.slice(1, 2);
    int a = borrowed.readUnsignedByte();
    int b = borrowed.readUnsignedByte();
} finally {
    source.release();
}
~~~

If `slice(1, 2)` is replaced with `retainedSlice(1, 2)`, the holder of the retained view **must** have a matching release, even if only read in the same method; do not create a retained view when there is no need to extend lifetime.

## 12. Netty 4.x illustration: strip header then echo without copying

A TCP server receives frames structured as:

~~~text
4-byte length prefix (big-endian)
        |
        v
+------------+---------------+-------------------+
| length = 6 | 2-byte header | payload: "PING"   |
+------------+---------------+-------------------+

Inbound decoder strips the length prefix.
Handler receives [header][payload].
Handler uses retainedSlice to send back payload.
Outbound encoder prepends a new length prefix.
~~~

This server uses NIO transport only for the example, yet `ByteBuf` handling does not depend on backing arrays or memory types.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

public final class RetainedPayloadServer {
    private static final int HEADER_BYTES = 2;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bosses = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            Channel server = new ServerBootstrap()
                    .group(bosses, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            installPipeline(ch.pipeline());
                        }
                    })
                    .bind("127.0.0.1", 9000)
                    .sync() // Wait only on main thread.
                    .channel();

            System.out.println("Listening on 127.0.0.1:9000");
            server.closeFuture().sync();
        } finally {
            bosses.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    static void installPipeline(ChannelPipeline p) {
        // Max 2-byte app header + 64 KiB payload + 4-byte length.
        p.addLast("frameIn", new LengthFieldBasedFrameDecoder(
                MAX_PAYLOAD_BYTES + HEADER_BYTES + 4,
                0, 4, 0, 4));

        // Outbound flows backward from handler toward head.
        p.addLast("lengthOut", new LengthFieldPrepender(4));
        p.addLast("echo", new StripHeaderEchoHandler());
    }

    static final class StripHeaderEchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf frame) {

            if (frame.readableBytes() < HEADER_BYTES) {
                ctx.close();
                return;
            }

            int start = frame.readerIndex() + HEADER_BYTES;
            int length = frame.readableBytes() - HEADER_BYTES;

            // Hand off a retained view to outbound.
            ctx.writeAndFlush(frame.retainedSlice(start, length))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            // original frame is auto-released after callback.
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: safe logging + cleanup per policy.
            ctx.close();
        }
    }
}
~~~

**Ownership analysis:**

1. `LengthFieldBasedFrameDecoder` manages TCP bytes and emits a `ByteBuf` containing the logical frame. TCP can split/coalesce reads; never rely on a single `channelRead`.
2. `StripHeaderEchoHandler` creates a `retainedSlice` over the payload region after the two header bytes.
3. `SimpleChannelInboundHandler` auto-releases `frame` when the callback finishes.
4. Outbound receives the retained view and passes it through `LengthFieldPrepender`; Netty owns releasing it when processed or failed per contract.
5. Do not manually release the retained view after `writeAndFlush`. If copying instead of viewing, encoding remains correct yet incurs copy overhead.
6. `ChannelFutureListener.CLOSE_ON_FAILURE` handles asynchronous write errors without blocking the `EventLoop`.

The example omits TLS, auth, and heartbeats. In real systems, place `SslHandler` before framing if security is needed and apply request limits, write buffer watermarks, and slow-peer policies. The retained view mechanism only optimizes byte operations; **it does not automatically provide backpressure**.

## 13. JUnit 5 tests: zero-copy view and retained view surviving release

The test below uses `Unpooled` to focus on view contracts. When running Netty 4.x with pooled implementations, do not assert exact `refCnt()` numbers on parent/derived views unless specifically testing that implementation.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class DerivedByteBufTest {

    @Test
    void sliceSharesBytesWithSeparateIndices() {
        ByteBuf parent = Unpooled.copiedBuffer(
                "HDRPING", StandardCharsets.UTF_8);

        try {
            ByteBuf payload = parent.slice(3, 4);

            assertEquals("PING",
                    payload.toString(StandardCharsets.UTF_8));

            int originalIndex = parent.readerIndex();
            payload.readByte();

            assertEquals(originalIndex, parent.readerIndex());

            parent.setByte(3, 'K');
            assertEquals('K', payload.getUnsignedByte(0));

            // No payload.release(): slice does not retain.
        } finally {
            parent.release();
        }
    }

    @Test
    void retainedSliceRemainsValidAfterParentRelease() {
        ByteBuf parent = Unpooled.copiedBuffer(
                "HDRPING", StandardCharsets.UTF_8);
        ByteBuf payload = parent.retainedSlice(3, 4);

        try {
            parent.release(); // Return original ownership.
            assertEquals("PING",
                    payload.toString(StandardCharsets.UTF_8));
        } finally {
            // Test owns payload and returns retained right.
            payload.release();
        }
    }

    @Test
    void retainedDuplicateKeepsContentAndSeparateReadIndex() {
        ByteBuf parent = Unpooled.copiedBuffer(
                "PING", StandardCharsets.UTF_8);
        ByteBuf duplicate = parent.retainedDuplicate();

        try {
            parent.release();
            assertEquals("PING",
                    duplicate.toString(StandardCharsets.UTF_8));

            duplicate.readByte();
            assertEquals(3, duplicate.readableBytes());
        } finally {
            duplicate.release();
        }
    }
}
~~~

What the test verifies is the **valid lifetime of retained views** and **shared storage**, not the existence of a copy. If code only tests `slice()` without releasing the parent before the end of the test, you haven't tested the common failure boundary: using a view after the source owner has finished.

Production code must handle exceptions between `retainedSlice` and the ownership handoff step: if the view was created yet an error occurs **before the receiver actually accepts it**, the current caller remains responsible for releasing the view. Never let an error branch drop a retained right.

## 14. Testing pipelines with EmbeddedChannel

`EmbeddedChannel` is how to verify a handler using `retainedSlice` does not leak references when frames arrive fragmented. It simulates the pipeline in memory without opening a real TCP socket.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class RetainedPayloadServerTest {

    @Test
    void stripsHeaderAndEchoesPayloadWhenFrameIsFragmented() {
        EmbeddedChannel ch = new EmbeddedChannel();
        RetainedPayloadServer.installPipeline(ch.pipeline());

        try {
            // 00 00 00 06 = 6 bytes after length header.
            // 01 02 = app header; 50 49 4E 47 = "PING".
            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 0, 0}));
            assertNull(ch.readOutbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {6, 1, 2, 'P'}));
            assertNull(ch.readOutbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {'I', 'N', 'G'}));

            ByteBuf outbound = ch.readOutbound();
            assertNotNull(outbound);
            try {
                // Output only has 4-byte length + payload.
                assertEquals(4, outbound.readInt());
                assertEquals("PING",
                        outbound.toString(StandardCharsets.UTF_8));
            } finally {
                // readOutbound transfers buffer ownership to test.
                outbound.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

The test above proves the codec reads a fragmented frame properly, the handler strips the app header, and the retained payload still passes through outbound after input auto-release. It does not measure performance, does not prove "end-to-end network zero-copy," and does not test TLS or memory limits under slow peers.

Add tests for oversized frames, empty payloads, closing mid-write, timeouts while holding retained views in an executor, service cancellation, and write failure scenarios. Monitor leaks with `ResourceLeakDetector` and confirm every retained right is returned by the time the test finishes.

## 15. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `slice()` in `SimpleChannelInboundHandler` and sending outbound | Parent auto-release can invalidate the view | `retainedSlice()` or copy per contract |
| Using `duplicate()` and keeping until async callback | Does not retain lifetime itself | `retainedDuplicate()` or copy |
| Releasing both parent and unretained view as two independent owners | Double-release, use-after-release | Only release ownerships actually held |
| Not releasing retained view when task is cancelled/rejected | Direct/heap memory leak | Clean up on all branches, use `finally` |
| Calling `retain()` multiple times "just to be safe" | Leak when not released enough times | Every retain must have an owner and matching release |
| Treating `retainedDuplicate()` as a deep copy | Data race, unintended response mutation | Copy if data independence is required |
| Keeping a tiny slice of a huge parent in a long queue | Pins large allocation, raises memory pressure | Copy small slice into an independent buffer |
| Using `refCnt()` to decide whether to release | Race and masks ownership contract bugs | Manage owners/transfers explicitly |
| Passing retained view to multiple consumers without assigning ownership | Consumer releases wrongly or uses after release | Each branch gets its own retain/copy and releaser |
| Sending `ByteBuf` then manually releasing right after `writeAndFlush` | Double-release / corrupted outbound buffer | Transfer ownership to Netty and observe future |
| Mutating source while outbound uses shared view | Sent data may change mid-flight | Immutability policy or copy |
| Retaining buffer to run JDBC directly on EventLoop | Does not solve blocking, slows many other Channels | Actually offload and bound in-flight |

### Backpressure and retained memory

Even when every `release()` is exact, a system can still run out of memory if **too many retained views** exist at once. For example, a server broadcasts to 10,000 clients; each client reads slowly so an outbound pending write holds a reference to the same storage. Reference counting is right, yet data stays pinned until writes complete or fail.

Therefore, combine:

- `Channel.isWritable()` and `WriteBufferWaterMark` to throttle producers.
- Quotas on in-flight requests, outbound queues, and live retained buffers.
- Deadlines and drop/retry/close policies for slow-reading peers.
- Frame limits in `LengthFieldBasedFrameDecoder` and other codecs.
- Monitoring of memory/GC, direct memory, pending bytes, EventLoop lag, and leak detector.
- TLS/auth when required by protocol; `retainedSlice` implies no security or session management.

Do not treat `release()` as an automatic wipe of sensitive bytes; pooled storage can be reused. For secrets, apply dedicated policies for lifetime, log protection, and memory handling.

## 16. Real-world scenario: IoT gateway forwarding payloads

A Netty gateway receives binary frames from 20,000 devices. Each frame has 2 bytes of flags, a 4-byte sequence number, and up to 256 KiB of payload. The gateway must forward the payload to another service and sometimes keep the header for later analysis.

Suitable workflow:

1. **Framing:** decoder extracts complete messages and checks length before creating derived views.
2. **Header processing:** if read synchronously on the EventLoop, use `slice()` or `getUnsignedByte/getInt` without retaining; do not let the header view outlive inbound lifetime.
3. **Payload forwarding:** if sending directly outbound, use `retainedSlice(payloadStart, payloadLength)` and hand ownership to Netty; do not release it again.
4. **Long-term storage of a few metadata bytes:** copy into a small DTO/`byte[]` instead of a retained slice of a 256 KiB payload buffer, avoiding pinning a large allocation.
5. **Worker pool processing:** if offloading is needed, copy to DTO or keep a retained view with an explicit owner; release in `finally` and handle cancellation/rejection.
6. **Responses:** use `ChannelFuture` to observe writes; write success differs from a business ACK from the remote service.
7. **Throttling:** when a Channel is not writable, do not create unbounded retained views or tasks. Cap queues, frames, requests, and close peers violating policy.
8. **Security:** configure appropriate TLS and authorization, avoiding accidentally broadcasting buffers holding another tenant's data.

### Self-check questions

1. **Does `slice()` copy bytes?** No, it is a view sharing storage.
2. **Does `duplicate()` change the parent's `readerIndex` when reading through the duplicate?** No, view indices are independent.
3. **Does `slice()` keep storage alive if the parent releases?** No. Using it later requires a retained view or copy.
4. **Where does `retainedSlice(index,length)` differ most from `slice(index,length)`?** It retains reference ownership so the view outlives the original owner's lifetime.
5. **Does `retainedDuplicate()` create an independent byte array?** No, storage is still shared.
6. **How does `readRetainedSlice()` differ from `retainedSlice(index,length)`?** It takes bytes from the current reader index and advances the source's reader index.
7. **Why does `SimpleChannelInboundHandler<ByteBuf>` need a retained view when passing data outbound?** Because the inbound buffer auto-releases by default after the callback.
8. **Who releases the view after `ctx.writeAndFlush(view)`?** Netty/pipeline per the outbound contract; the handler must not release it again after successful handoff.
9. **When an executor rejects a task holding a retained view, what must happen?** The current owner must release the view and handle the error/rejection per policy.
10. **Does accurate reference counting solve unbounded outbound backlogs?** No; backpressure and resource limits must still be applied.
11. **Should you keep a 20-byte `retainedSlice` of a 10 MiB buffer for several minutes?** Usually you should copy the 20 bytes into separate data to avoid pinning the large allocation.
12. **Is `refCnt()` a mechanism for delegating release authority among handlers?** No. Ownership is defined by contract, not by guessing from the ref count at a moment in time.

**Key takeaway:** `slice()` and `duplicate()` are **borrowed views** that share data without retaining lifetime. `retainedSlice()` and `retainedDuplicate()` are **retained views** suitable when transferring ownership across callbacks, outbound writes, or async tasks; they still **do not copy bytes**. Only `copy()` or converting to independent data resolves aliasing. In Netty, memory safety requires **proper ownership, proper retain/release, never blocking the EventLoop, lifecycle testing, and bounding retained data with backpressure**.
