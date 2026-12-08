# slice, duplicate, and Shared Memory

> **Chapter:** ByteBuf  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Focus:** Creating `ByteBuf` views without copying data, distinguishing shared memory from independent read/write indices, and managing reference counting when transferring ownership.

In Netty, a network message often passes through several layers: the transport receives bytes, the decoder splits frames, handlers inspect fields, the encoder builds a reply, and the Channel writes data to the socket. Copying all bytes at every step wastes memory and CPU. That is why **`ByteBuf`** provides *view*-creating operations such as **`slice()`** and **`duplicate()`**: creating another perspective over the same data without copying underlying bytes.

However, "no copying" brings two major constraints. First, **mutating content through one view can alter the content visible through other views**. Second, **a view must not outlive the memory region it references**, unless it holds appropriate reference-counted ownership. Many **`IllegalReferenceCountException`** errors, memory leaks, or unexpected data corruptions stem from misunderstanding these two rules.

This lesson belongs to module **RUNTIME_NETWORK_ENGINE_NETTY** (asynchronous clients/servers with `EventLoop`, `Channel`, pipeline handlers, codecs, TCP/UDP). Choosing among `slice`/`duplicate`/`copy` also determines how you handle **`ByteBuf` and reference counting**, **backpressure**, **TLS**, off-EventLoop processing, and testing with **`EmbeddedChannel`**.

**Learning outcomes:**

1. Explain how **`readerIndex`, `writerIndex`, `capacity`** interact with shared data.
2. Distinguish **`slice()`**, **`duplicate()`**, **`readSlice()`**, **`copy()`**, and **`retained`** variants.
3. Predict which view observes content mutations from another view, and which indices change independently.
4. Choose the right API when a decoder emits frames, when a handler echoes, or when retaining data for asynchronous work.
5. Design clear ownership to prevent double release, use-after-release, and holding a large memory block alive too long.

## 1. Recap of ByteBuf Structure

`ByteBuf` is Netty's byte-buffer abstraction, backed by heap or direct memory, pooled or unpooled depending on the allocator and implementation. Unlike a raw byte array, `ByteBuf` tracks **memory storage**, **`capacity`**, and indices:

- **`readerIndex`**: current relative read start position.
- **`writerIndex`**: end of the written portion; sequential reads must not exceed this value.
- **`capacity`**: number of bytes currently addressable through the view; does not necessarily equal the valid data byte count.
- **`maxCapacity`**: capacity growth limit of the buffer per implementation type.
- **`readableBytes() = writerIndex - readerIndex`**.
- **`writableBytes() = capacity - writerIndex`**.

~~~text
ByteBuf with capacity = 12
         0       3           8          12
         |-------|-----------|-----------|
         | read  | readable  | unwritten |
         |-------|-----------|-----------|
                 ^           ^
             readerIndex  writerIndex

readableBytes = 8 - 3 = 5
writableBytes = 12 - 8 = 4
~~~

Index-related APIs:

| API | Where does it read/write? | Changes indices? |
| --- | --- | --- |
| **`getByte(i)`** | Reads byte at an absolute offset relative to the *current view* | No |
| **`setByte(i, value)`** | Writes byte at an absolute offset relative to the current view | No |
| **`readByte()`** | Reads at current `readerIndex` | Advances `readerIndex` |
| **`writeByte(value)`** | Writes at current `writerIndex` | Advances `writerIndex` |
| **`readerIndex(i)`** | Sets read position | Yes |
| **`writerIndex(i)`** | Sets write position | Yes |

**Important:** "absolute offset" in **`getByte(index)`** means the offset inside the `ByteBuf` currently being used, not necessarily the byte address from the beginning of the root buffer. On a slice, index 0 of the view can correspond to index 5 of the parent.

### Example Setup

~~~java
ByteBuf original = Unpooled.copiedBuffer(
    "ABCDEFGH", StandardCharsets.US_ASCII);
try {
    // readerIndex = 0; writerIndex = 8; readableBytes = 8.
    original.readByte(); // Reads 'A', readerIndex = 1.
    assert original.readerIndex() == 1;
    assert original.writerIndex() == 8;
} finally {
    original.release();
}
~~~

**`Unpooled.copiedBuffer`** allocates a `ByteBuf` owning its data; when done, the example releases the buffer in `finally`. In the remainder of this lesson, you will see that **a view does not automatically own an independent copy** of that memory.

## 2. slice(): Just a Portion of Memory, Without Copying Data

**`slice(int index, int length)`** creates a new `ByteBuf` representing **a contiguous segment of the original buffer**. In terms of bytes, it is a *view* over the same memory, not a copy.

~~~text
Parent bytes:
index:    0 1 2 3 4 5 6 7
data:     A B C D E F G H
                |-----|
slice(2, 4):    C D E F

Slice index:    0 1 2 3
Parent index:   2 3 4 5
~~~

**Properties:**

1. **`slice(2, 4)`** has capacity **4**, viewing parent bytes at offsets **2..5**.
2. **`readerIndex` of the slice = 0, `writerIndex` = 4** on the newly created view.
3. **Parent's `readerIndex`/`writerIndex` do not change** merely from creating the slice.
4. **The slice has its own indices**; reading on the slice does not advance the parent's `readerIndex`.
5. **Content is shared**; **`slice.setByte(0, 'x')`** makes the parent see `'x'` at index 2 and vice versa.
6. **`slice()` does not call `retain()`** and does not increment the reference count for a new owner. Once the parent is completely released, the slice generally becomes invalid.

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFGH", StandardCharsets.US_ASCII);
try {
    ByteBuf part = parent.slice(2, 4); // CDEF.
    assert part.capacity() == 4;
    assert part.readerIndex() == 0;
    assert part.writerIndex() == 4;

    part.setByte(0, (byte) 'x');
    assert parent.getByte(2) == (byte) 'x';

    part.readByte();
    assert part.readerIndex() == 1;
    assert parent.readerIndex() == 0;
} finally {
    parent.release(); // part has no separate retained ownership.
}
~~~

### Zero-Argument slice()

**`buf.slice()`** creates a view of the **remaining readable portion**: starting at **`buf.readerIndex()`** with length **`buf.readableBytes()`**. It **does not** advance `buf`'s `readerIndex` and does not increment the reference count.

~~~java
// parent holds ABCDEFGH; 2 bytes read so readerIndex = 2.
ByteBuf remaining = parent.slice();  // view "CDEFGH".
assert remaining.readerIndex() == 0;
assert remaining.readableBytes() == 6;
assert parent.readerIndex() == 2;    // Unchanged.
~~~

In both forms of `slice`, **memory is shared while view indices are independent**. When you need to keep a view past a callback where the parent might be released, never use plain `slice` in a "create and store" fashion: see the retained variants in Section 6.

### A Slice Does Not Expand Along With Its Parent

A slice's visible region is fixed to the selected range. A **`slice(2, 4)`** cannot access parent byte index 6 just because the parent has a larger capacity; **`slice.getByte(4)`** exceeds the view's bounds.

Never rely on resizing or reallocating the parent while views remain alive. Views may still reference the old memory or buffer structure; design lifecycles so backing storage is never released or reused before all views complete.

## 3. duplicate(): The Entire Memory Region, With Independent Indices

**`duplicate()`** creates a view over **the entire addressable region of the original `ByteBuf`**, rather than just one segment. Initial **`readerIndex`** and **`writerIndex`** of the duplicate match the parent at creation time, yet are **tracked independently thereafter**.

~~~text
Parent:    capacity 8, readerIndex 2, writerIndex 8
           A B C D E F G H
               ^           ^
            reader         writer

Duplicate at creation:
           A B C D E F G H   (shared bytes and memory)
               ^           ^
            reader         writer

After duplicate.readByte():
  Duplicate.readerIndex = 3
  Parent.readerIndex    = 2
~~~

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFGH", StandardCharsets.US_ASCII);
try {
    parent.readerIndex(2);
    ByteBuf dup = parent.duplicate();

    assert dup.capacity() == parent.capacity();
    assert dup.readerIndex() == 2;
    assert dup.writerIndex() == 8;

    dup.readByte(); // Reads 'C'.
    assert dup.readerIndex() == 3;
    assert parent.readerIndex() == 2;

    dup.setByte(4, (byte) 'x');
    assert parent.getByte(4) == (byte) 'x';
} finally {
    parent.release(); // dup() does not auto-retain.
}
~~~

**`duplicate()` does not call `retain()`** and does not increment the reference count. Parent and duplicate **share content**; separate read/write cursors do not imply two copies of the data.

### Do Not Confuse duplicate with clone/deep copy

These operations return completely different things:

~~~text
duplicate()  = full-region view, shared bytes, separate indices, no retain
copy()       = new byte region, independent both in content and reference count
~~~

If you need a data-immutable snapshot before handing off to another business thread, **`duplicate()` does not qualify**: another thread could mutate the shared data. Consider **`copy()`**, creating an independent `byte[]`, or handing off sole ownership while guaranteeing no concurrent mutation.

## 4. readSlice and readRetainedSlice: Create a View While Advancing readerIndex

The name **`readSlice(int length)`** is easily confused with **`slice(index, length)`**. Both create non-copying views over a slice of bytes, yet **`readSlice`** also **advances the source buffer's `readerIndex`**.

~~~text
Input:  A B C D E F G H
        ^               ^
     reader=0        writer=8

readSlice(3) returns view "ABC"
        Parent readerIndex = 3

Next readSlice(2) returns view "DE"
        Parent readerIndex = 5
~~~

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFGH", StandardCharsets.US_ASCII);
try {
    ByteBuf first = parent.readSlice(3); // ABC
    ByteBuf second = parent.readSlice(2); // DE

    assert parent.readerIndex() == 5;
    assert first.readerIndex() == 0;
    assert second.readerIndex() == 0;
    assert first.readableBytes() == 3;
    assert second.readableBytes() == 2;

    // Only use views while parent remains alive.
} finally {
    parent.release();
}
~~~

**Quick comparison:**

| Method | Parent `readerIndex` | Initial view indices | Reference count |
| --- | --- | --- | --- |
| **`slice(index, length)`** | Unchanged | `0..length` | Unchanged |
| **`slice()`** | Unchanged | `0..readableBytes` | Unchanged |
| **`duplicate()`** | Unchanged | Copies initial read/write positions | Unchanged |
| **`readSlice(length)`** | Advances by `length` | `0..length` | Unchanged |
| **`readRetainedSlice(length)`** | Advances by `length` | `0..length` | Retained for view |
| **`retainedSlice(index, length)`** | Unchanged | `0..length` | Retained for view |
| **`retainedDuplicate()`** | Unchanged | Copies initial read/write positions | Retained for view |
| **`copy()`** | Unchanged | Indices of independent copy | Allocates new memory |

The **`readSlice`/`readRetainedSlice`** APIs are only valid when **`length <= readableBytes()`**. By contrast, indexed `get`/`slice` methods check buffer capacity bounds; **never treat every byte within `capacity` as a received message**. Protocol parsers must validate readable byte counts and frame lengths before creating views.

### readBytes(length) Differs from readSlice(length)

**`readBytes(int length)`** creates a **new `ByteBuf` containing a copy** of the read bytes and advances `readerIndex`, whereas **`readSlice(int length)`** advances `readerIndex` but returns a shared-memory view. They require releasing under different ownership rules:

- The buffer returned by **`readBytes`** owns its own memory and must be released when no longer needed.
- The view returned by **`readSlice`** does not increment `refCnt`; never release both parent and view as two independent owners.
- If you need to both consume bytes from the parent and pass a view downstream, use **`readRetainedSlice`** or **`readSlice(...).retain()`** per proper ownership.

## 5. copy(): Truly Detaching Data When Independence Is Required

**`copy()`** and **`copy(index, length)`** return a new `ByteBuf` with **copied** data, sharing no bytes with the parent. Modifying bytes on the copy does not alter the parent and vice versa.

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFGH", StandardCharsets.US_ASCII);
ByteBuf copied = parent.copy(2, 4); // CDEF, separate memory.
try {
    copied.setByte(0, (byte) 'x'); // xDEF.
    assert parent.getByte(2) == (byte) 'C';

    parent.setByte(3, (byte) 'y'); // Parent = ABCyEFGH.
    assert copied.getByte(1) == (byte) 'D';
} finally {
    copied.release();
    parent.release();
}
~~~

**`copy()`** incurs allocation and byte-copy overhead, yet is valuable when:

- Data must outlive the original buffer's lifecycle.
- Data must be handed to another thread while the parent continues to be mutated or reused.
- You want to retain only a small frame from a large buffer without keeping the entire large allocation alive.
- You need a snapshot before hashing, signing, encrypting, or storing in an immutable cache.
- You want to simplify ownership across subsystems.

**`copy()` does not make a `ByteBuf` immutable**: the recipient can still modify the copy; it is only storage-independent from its parent. If true immutability is required, use an immutable DTO, a `byte[]` without exposing mutation access, or a clear single-owner design.

## 6. Retained Variants: Surviving After the Parent Is Released

The **`slice()`**, **`duplicate()`**, and **`readSlice()`** methods do not increment the reference count. Once the source buffer is completely released, an unretained view may point to reclaimed or reused memory.

When you need to **hand off a view outside the original ownership scope**, use one of these APIs:

- **`retainedSlice()`** or **`retainedSlice(index, length)`**.
- **`retainedDuplicate()`**.
- **`readRetainedSlice(length)`**.
- Or **`slice(...).retain()`**, **`duplicate().retain()`** when needed, though the `retained*` variants are clearer and can optimize intermediate wrapper objects.

~~~text
Initially:
  Parent owns buffer                 refCount sufficient for 1 owner

Create retainedSlice:
  Parent + retained view             adds 1 retention claim on the data

Parent owner finishes:
  Parent.release()                   view still holds valid data ownership

View owner finishes:
  retainedView.release()             final retention claim returned
~~~

**Technical note:** The concrete reference-counting mechanism for derived `ByteBuf` instances can vary between pooled and unpooled implementations; a retained derived buffer may maintain its **own reference count** while retaining the parent underneath. Therefore, never infer from a raw **`view.refCnt()`** number that parent and view occupy separate memory. The essential contract is that **a retained view keeps the content alive until it is itself released**.

### Example: Retaining a Slice After the Parent Relinquishes Ownership

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFGH", StandardCharsets.US_ASCII);
ByteBuf retained = null;

try {
    retained = parent.retainedSlice(2, 4); // CDEF.
} finally {
    parent.release(); // Return initial ownership.
}

try {
    // Byte region stays valid because retained view still owns a claim.
    assert "CDEF".equals(
        retained.toString(StandardCharsets.US_ASCII));
} finally {
    retained.release(); // Return final claim.
}
~~~

This example illustrates releasing properly per owner. Real applications may involve multiple retained views, outbound queues, decoders, and async tasks, all of which must explicitly release or transfer ownership; **never release both a parent and unretained views as if they were independent copies**.

### A Small Slice Can Still Pin a Large Memory Region

A **32-byte** retained slice from a **10 MiB** parent does not reduce actual memory consumption to 32 bytes. The view can keep the **entire backing storage/chunk** alive until the final reference is released.

That is the trade-off of "zero-copy":

- Passing a small frame briefly along the pipeline → **`retainedSlice`** is usually effective.
- Caching a small frame for several minutes when the parent is huge → **`copy()`** is usually wiser despite one allocation/copy.
- Retaining unbounded payloads when a client reads slowly → both views and copies cause memory pressure; **backpressure** and quotas are required.

## 7. Complete Java Program: Observing the Differences

This example uses the Netty **4.1.x** API. It creates a parent, slice, duplicate, and copy, then mutates data and indices in turn to show what is shared and what is not. Run with a matching Netty dependency such as **`io.netty:netty-buffer`** and aligned transitive dependencies.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

import java.nio.charset.StandardCharsets;

public final class ByteBufViewsDemo {
    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ByteBuf original = Unpooled.copiedBuffer(
            "ABCDEFGH", StandardCharsets.US_ASCII);
        ByteBuf copied = null;

        try {
            ByteBuf slice = original.slice(2, 4);  // CDEF.
            ByteBuf duplicate = original.duplicate(); // ABCDEFGH.
            copied = original.copy(2, 4);         // CDEF, independent.

            System.out.println("Original: " +
                original.toString(StandardCharsets.US_ASCII));
            System.out.println("Slice: " +
                slice.toString(StandardCharsets.US_ASCII));
            System.out.println("Duplicate: " +
                duplicate.toString(StandardCharsets.US_ASCII));
            System.out.println("Copy: " +
                copied.toString(StandardCharsets.US_ASCII));

            check(slice.capacity() == 4,
                "Slice must limit visible region");
            check(duplicate.capacity() == original.capacity(),
                "Duplicate must see entire parent region");

            // Data mutated via slice also changes in original/duplicate.
            slice.setByte(0, (byte) 'x');
            check(original.getByte(2) == (byte) 'x',
                "Original must observe change from slice");
            check(duplicate.getByte(2) == (byte) 'x',
                "Duplicate must observe change from slice");
            check(copied.getByte(0) == (byte) 'C',
                "Copy must keep initial data");

            // Read indices are independent, not linked together.
            slice.readByte();
            check(slice.readerIndex() == 1, "Slice readerIndex advances");
            check(original.readerIndex() == 0,
                "Original readerIndex unchanged");

            duplicate.readerIndex(2);
            check(duplicate.readerIndex() == 2,
                "Duplicate readerIndex changed independently");
            check(original.readerIndex() == 0,
                "Original readerIndex still unchanged");

            // Writing via original reflects back in slice.
            original.setByte(3, (byte) 'y');
            check(slice.getByte(1) == (byte) 'y',
                "Slice must observe change from original");
            check(copied.getByte(1) == (byte) 'D',
                "Copy does not observe change from original");

            System.out.println("All assertions passed.");
        } finally {
            if (copied != null) {
                copied.release(); // Copy has independent ownership.
            }
            original.release(); // Slice and duplicate did NOT auto-retain.
        }
    }
}
~~~

**Cleanup explanation:** Only call **`release()`** on **`copied`** and **`original`**. In this example, `slice` and `duplicate` are used **while `original` is still alive** and were not retained; therefore **do not release each view separately**. Calling **`slice.release()`** and still calling **`original.release()`** could decrement the reference count twice for the same backing memory.

**Distinguishing data from cursors:** After **`slice.readByte()`**, **`slice.readerIndex()`** advances from 0 to 1, yet the bytes visible through `slice` still reside on the same backing storage; moving a cursor never copies data.

## 8. Why Do Decoders Usually Need readRetainedSlice?

**`ByteToMessageDecoder`** receives inbound `ByteBuf` fragments that may contain part of a frame, multiple frames, or chunks spread across separate reads. The decoder normally combines bytes into a **cumulation buffer** and emits one or more messages downstream.

Once the decoder finishes consuming the cumulation buffer, Netty may **release the source buffer**. Thus, emitting an **unretained `readSlice()`** to the next handler can leave that view invalid when the decoder frees the parent. This is a very common lifetime bug.

### Wrong: Returning a View Without Ownership

~~~java
// WRONG: view depends on the lifetime of the cumulation ByteBuf.
// This is part of a ByteToMessageDecoder, not a complete class.
@Override
protected void decode(ChannelHandlerContext ctx,
                      ByteBuf in, List<Object> out) {
    if (in.readableBytes() < 4) {
        return;
    }

    out.add(in.readSlice(4)); // Does not retain extra ref count.
}
~~~

When the caller/decoder releases cumulation, downstream may receive an invalid view. Failure may appear as **`IllegalReferenceCountException`**, or silent data corruption when memory is reused.

### Right: readRetainedSlice Transfers Ownership Downstream

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;

import java.util.List;

public final class Fixed4Decoder extends ByteToMessageDecoder {
    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        if (in.readableBytes() < 4) {
            return; // Wait for full 4-byte frame.
        }

        // Advance in's readerIndex and retain region for downstream.
        out.add(in.readRetainedSlice(4));
    }
}
~~~

Here **`ByteToMessageDecoder`** owns the cumulation buffer while the **`ByteBuf` frame** added to `out` is a retained view for downstream. Subsequent handlers must **consume/release** or **forward** it per contract.

### Do Not Release the Decoder's Cumulation Manually

Inside **`decode(...)`**, `ByteToMessageDecoder` manages the input buffer. You **must not call `in.release()`** unless implementing a specialized API/contract explicitly stating otherwise. Releasing manually can cause the decoder to access freed memory or double-release later.

**The 4-byte fixed frame length here is for illustration only.** With length-prefixed protocols, verify sufficient bytes for the header, validate length, enforce max size bounds, and only then call `readRetainedSlice(payloadLength)`. If an attacker sends an oversized or invalid length, never allocate or buffer infinitely waiting for it.

## 9. Echoing and Outbound: retainedDuplicate to Hand Off Memory

With **`SimpleChannelInboundHandler<ByteBuf>`**, the handler **auto-releases** the message after **`channelRead0`** finishes by default. To echo the same contents back without copying bytes, you cannot pass raw `msg` outbound and let the handler auto-release the exact reference just transferred: the write path could access a freed buffer or double-release.

Use **`retainedDuplicate()`** to create a view with outbound ownership:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class EchoFrameHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
        // Outbound gets its own hold. Original frame still auto-releases.
        ByteBuf outbound = frame.retainedDuplicate();

        // From here outbound belongs to Netty's write path.
        ctx.writeAndFlush(outbound)
           .addListener((ChannelFutureListener) future -> {
               if (!future.isSuccess()) {
                   System.err.println("Write failed: " + future.cause());
                   future.channel().close();
               }
           });
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Pipeline error: " + cause);
        ctx.close();
    }
}
~~~

**Never call `outbound.release()` inside the listener above**: once Netty accepts the message into the outbound pipeline, ownership transfers; Netty and its handlers manage the reference per contract, even on write failure. Releasing again from caller code causes double release. If a custom outbound handler explicitly drops a message, that handler itself must release it and fail the promise.

Even though **`retainedDuplicate`** avoids copying bytes, it still shares the data region. After writing outbound, **never modify `frame` or the backing storage** until all involved owners finish. Mutating unstable data can cause the peer to receive corrupted bytes.

### Why duplicate Instead of slice?

If `frame` holds exactly the payload to echo, both **`retainedSlice()`** (of readable bytes) and **`retainedDuplicate()`** can work. However, they differ in visible range and cursor positions:

- **`retainedDuplicate()`** keeps a view over the full capacity of `frame`, preserving its `readerIndex`/`writerIndex` at call time.
- **`retainedSlice()`** creates a new view over the **unread portion**, starting at `readerIndex = 0`, `writerIndex = readableBytes`.
- **`retainedSlice(index, length)`** is used when sending only a specific byte segment, such as payload without header.
- **`copy()`** is used when you want to detach content from parent memory, accepting one copy pass.

To avoid sending unintended headers or non-message bytes, explicitly determine which readable range to transmit; never choose `duplicate` merely because its name sounds like "copy".

## 10. Complete Netty TCP Program Using Retained Frames

Combining **`Fixed4Decoder`** and **`EchoFrameHandler`** above, we build a TCP echo server with fixed **4-byte** frames. This is an educational example of ownership; a production protocol normally requires length-prefixed framing, timeouts, TLS, and size protection.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class RetainedFrameEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            .addLast("frame", new Fixed4Decoder())
                            .addLast("echo", new EchoFrameHandler());
                    }
                });

            // Only main awaits bind/close Futures.
            Channel listening = bootstrap.bind("127.0.0.1", 8080)
                                         .sync().channel();
            System.out.println("4-byte echo: 127.0.0.1:8080");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

The three classes **`Fixed4Decoder`**, **`EchoFrameHandler`**, and **`RetainedFrameEchoServer`** are three separate Java classes that can live in the same package. Use the same Netty 4.1.x version across **`netty-buffer`**, **`netty-codec`**, **`netty-transport`**, and related modules.

If you have netcat, test connecting with **`nc 127.0.0.1 8080`**. Send exactly 8 ASCII bytes like **`ABCDEFGH`** and the server returns those 8 bytes as **two 4-byte frames**. If you only send **`ABC`**, the decoder holds the data awaiting the fourth byte; that is framing behavior, not a network error.

**Ownership flow:**

~~~mermaid
sequenceDiagram
    participant Kernel as TCP socket
    participant Decoder as Fixed4Decoder
    participant Echo as EchoFrameHandler
    participant Out as Outbound transport
    Kernel->>Decoder: Inbound ByteBuf (possibly fragmented)
    Decoder->>Decoder: readRetainedSlice(4)
    Decoder->>Echo: retained frame
    Note over Decoder: Cumulation may be released
    Echo->>Echo: frame.retainedDuplicate()
    Echo->>Out: ctx.writeAndFlush(outbound)
    Note over Echo: Original frame auto-released
    Out-->>Echo: Write future completion
    Note over Out: Outbound buffer released per contract
~~~

These ownership "handoff" points are the essence of zero-copy pipelines; never confuse **callback completion** with **when a memory region is safe to release**.

## 11. Passing Views Across Threads and Backpressure

Netty's **`EventLoop`** can serve many Channels. If a handler needs blocking file/DB operations or heavy CPU computation, offload it off the EventLoop. Yet keeping a `ByteBuf` as task input complicates lifetime management:

- When a handler receives a frame, **`SimpleChannelInboundHandler`** may auto-release it right after the callback.
- If a worker needs the data past the callback, you must **retain a view** or **copy** before the callback ends.
- If the worker queue rejects the task, the submit branch must **release the retained view** because ownership did not transfer.
- If the worker accepts the task, **the worker must release** in `finally`, even on failure or cancellation.
- Never access the same memory concurrently from multiple threads assuming reference counting makes it thread-safe.

### Handler Example Computing a Checksum on a Bounded Pool

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class OffloadChecksumHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    private final Executor workers; // Created and lifecycle-managed by server.

    public OffloadChecksumHandler(Executor workers) {
        this.workers = workers;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Retain only the readable region for the post-callback task.
        ByteBuf ownedByWorker =
            msg.retainedSlice(msg.readerIndex(), msg.readableBytes());

        try {
            workers.execute(() -> {
                try {
                    long checksum = 0;
                    for (int i = ownedByWorker.readerIndex();
                         i < ownedByWorker.writerIndex(); i++) {
                        checksum += ownedByWorker.getUnsignedByte(i);
                    }
                    System.out.println("Checksum = " + checksum);
                } finally {
                    ownedByWorker.release(); // Worker returns ownership.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            ownedByWorker.release(); // Not submitted; worker does not own it.
            ctx.close(); // Simple overload policy for example.
        }
        // Original msg is auto-released by SimpleChannelInboundHandler.
    }
}
~~~

The handler above neither creates its own thread pool nor shuts down the shared executor inside **`handlerRemoved`**. The server creates a **bounded `ThreadPoolExecutor`** and shuts it down properly after draining pending tasks.

**Note:** Under thousands of concurrent requests, each retained view can keep substantial backing memory pinned. A bounded-queue pool is only a necessary condition; also cap per-Channel in-flight bytes, enforce timeouts, and tie **`Channel.isWritable()` / `channelWritabilityChanged`** to outbound production rate. Passing views does not solve memory pressure.

### When Should You Copy to byte[] Instead?

If tasks are long-lived, data is small inside a huge backing buffer, or the source may still be mutated by other threads, copying is usually easier to reason about:

~~~java
// Inside channelRead0; msg is a ByteBuf alive during the callback.
byte[] snapshot = new byte[msg.readableBytes()];
msg.getBytes(msg.readerIndex(), snapshot);

// Worker receives an independent byte[]; no need to retain source ByteBuf.
// Still need queue limits and total retained byte[] bounds.
workers.execute(() -> compute(snapshot));
~~~

**`compute`** is application business logic. The `byte[]` data is independent of `ByteBuf`'s lifecycle, yet exposing the array to concurrent writes across threads still risks data races; storage independence does not replace immutability design.

## 12. Testing with JUnit 5 and EmbeddedChannel

Differences in content, indices, and reference counts should be verified with **assertions**, not just by reading logs. **`EmbeddedChannel`** lets you test a `ByteBuf` pipeline without opening real ports; standalone unit checks can use **`Unpooled`** directly.

### Testing slice, duplicate, and copy

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ByteBufViewTest {
    @Test
    void contentIsSharedButIndicesAreIndependent() {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDEFGH", StandardCharsets.US_ASCII);
        ByteBuf copy = null;

        try {
            ByteBuf slice = parent.slice(2, 4); // CDEF.
            ByteBuf duplicate = parent.duplicate();
            copy = parent.copy(2, 4);

            assertEquals(4, slice.capacity());
            assertEquals(0, slice.readerIndex());
            assertEquals(4, slice.writerIndex());
            assertEquals(0, duplicate.readerIndex());
            assertEquals(8, duplicate.writerIndex());

            slice.setByte(0, (byte) 'x');
            assertEquals((byte) 'x', parent.getByte(2));
            assertEquals((byte) 'x', duplicate.getByte(2));
            assertEquals((byte) 'C', copy.getByte(0));

            slice.readByte();
            assertEquals(1, slice.readerIndex());
            assertEquals(0, parent.readerIndex());

            duplicate.readerIndex(3);
            assertEquals(3, duplicate.readerIndex());
            assertEquals(0, parent.readerIndex());

            parent.setByte(3, (byte) 'y');
            assertEquals((byte) 'y', slice.getByte(1));
            assertEquals((byte) 'D', copy.getByte(1));
        } finally {
            if (copy != null) {
                copy.release();
            }
            parent.release(); // Non-retained slice/duplicate not released.
        }
    }

    @Test
    void readSliceMovesOnlyTheSourcesReaderIndex() {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDEFGH", StandardCharsets.US_ASCII);
        try {
            ByteBuf first = parent.readSlice(3);
            ByteBuf second = parent.readSlice(2);

            assertEquals(5, parent.readerIndex());
            assertEquals("ABC",
                first.toString(StandardCharsets.US_ASCII));
            assertEquals("DE",
                second.toString(StandardCharsets.US_ASCII));
            assertEquals(0, first.readerIndex());
            assertEquals(0, second.readerIndex());
        } finally {
            parent.release();
        }
    }

    @Test
    void retainedSliceSurvivesTheOriginalOwnersRelease() {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDEFGH", StandardCharsets.US_ASCII);
        ByteBuf retained = parent.retainedSlice(2, 4);

        // Original owner releases immediately, yet retained view survives.
        parent.release();
        try {
            assertEquals("CDEF",
                retained.toString(StandardCharsets.US_ASCII));
        } finally {
            retained.release();
        }
    }
}
~~~

These tests do **not** rely on hardcoded `refCnt` values across all derived implementations; they verify contract behavior, lifetimes, and ownership. For unretained views, all accesses happen **before `parent.release()`**.

### EmbeddedChannel Testing the Decoder and Zero-Copy Outbound

Using **`Fixed4Decoder`** and **`EchoFrameHandler`** from Sections 8–9:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class RetainedFramePipelineTest {
    @Test
    void fragmentedInputProducesTwoValidOutboundFrames() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new Fixed4Decoder(),
            new EchoFrameHandler()
        );

        try {
            // Fewer than 4 bytes, decoder buffers and waits.
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer(
                    "AB", StandardCharsets.US_ASCII)));
            assertNull(channel.readOutbound());

            // Combined with "AB" makes two frames: ABCD and EFGH.
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer(
                    "CDEFGH", StandardCharsets.US_ASCII)));

            ByteBuf first = channel.readOutbound();
            ByteBuf second = channel.readOutbound();

            assertNotNull(first);
            assertNotNull(second);
            try {
                assertEquals("ABCD",
                    first.toString(StandardCharsets.US_ASCII));
                assertEquals("EFGH",
                    second.toString(StandardCharsets.US_ASCII));
            } finally {
                first.release();
                second.release();
            }

            assertNull(channel.readOutbound());
        } finally {
            // Releases any messages still in queues when test finishes.
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Why did both `writeInbound` calls return `false`?** Input was accumulated by the decoder, and then each frame was consumed by **`EchoFrameHandler`**; no messages remained in the EmbeddedChannel's **inbound queue**. The output assertions examine the **outbound queue**.

**Reference path:**

1. The decoder holds cumulation across incoming reads.
2. **`readRetainedSlice(4)`** emits a frame holding a data claim even when Netty processes/releases cumulation.
3. The echo handler creates a **`retainedDuplicate`** for outbound.
4. `SimpleChannelInboundHandler` auto-releases the inbound frame after the callback.
5. `EmbeddedChannel` holds the outbound `ByteBuf`; the test receives ownership via **`readOutbound()`** and calls **`release()`** after asserting.

Never call **`first.release()`** without having acquired ownership of `first`, and never double-release a `ByteBuf` already sent into the outbound path. In failure tests, **`finishAndReleaseAll()`** releases queued messages, though it does not substitute for releasing references already read out by the test.

### Testing Lifetimes Over Real Sockets

`EmbeddedChannel` verifies logic, yet does not fully simulate real I/O factors like kernel TCP fragmentation, peer slowness, direct buffer pooling, TLS handshakes, or EventLoop-to-worker races. For integration tests:

- Send frames over real TCP across multiple writes to verify the decoder under fragmented input.
- Run with direct/pooled `ByteBuf` under sustained load to uncover leaks hidden in short tests.
- Simulate slow-reading peers to observe outbound retained buffers and memory pressure.
- Close Channels while workers still hold views to ensure no double-release or use-after-release occurs.
- When TLS is active, ensure handlers never mutate shared payloads after handing them to **`SslHandler`** / transport.

## 13. Choosing the Right API by Goal

| Need | Usually appropriate API | What must be controlled |
| --- | --- | --- |
| Read a subregion inside callback while parent stays alive | **`slice(index,length)`** | Do not keep view past parent release |
| Create a view of remaining readable bytes without advancing parent cursor | **`slice()`** | Still shares memory |
| Create an independent cursor to re-parse the whole buffer | **`duplicate()`** | Does not copy bytes; does not auto-retain |
| Consume N bytes from source and process immediately in scope | **`readSlice(N)`** | Advances parent `readerIndex`; short view lifetime |
| Decoder consumes N bytes and passes frame downstream | **`readRetainedSlice(N)`** | Downstream receives ownership/release duty |
| Hand off a subregion to outbound or async worker | **`retainedSlice(i,N)`** | Release in final owner; avoid mutating shared content |
| Echo entire readable region needing outbound ownership | **`retainedDuplicate()`** or **`retainedSlice()`** | Decouple ownership from inbound auto-release |
| Retain a small frame long-term from a large source buffer | **`copy(index,length)`** | Pay copy cost and release copy separately |
| Obtain remaining readable bytes as an independent copy | **`copy()`** | No backing memory shared |
| Read N bytes into a new independent buffer while advancing source cursor | **`readBytes(N)`** | Release new buffer; distinct from `readSlice` |
| Pass data across threads where contents may be overwritten | **`copy()`** or immutable DTO | Explicit synchronization and ownership |
| Create multiple views only to compute checksum synchronously | **unretained `slice`/`duplicate`** | Do not release views; never escape owner scope |
| Keep view past `SimpleChannelInboundHandler` callback | **`retainedSlice`/`retainedDuplicate`** or `copy` | Async branches always release / handle rejected submits |

**Quick selection rule:** Ask three questions: "Do I need to **keep the data** after the parent is released?", "Do I need **content independence** from the parent?", and "Do I need to **advance the parent's `readerIndex`**?". Those three answers usually select the exact API group.

## 14. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| **`IllegalReferenceCountException`** when downstream uses frame | Decoder emitted unretained `readSlice`, then cumulation released | Emit **`readRetainedSlice`** when handing off ownership |
| Original buffer corrupted after parser patched header | Parser used `slice`/`duplicate` thinking it had a copy | Use **`copy`** or avoid mutating shared content |
| `parent.readerIndex` changed unexpectedly | Code called **`readSlice`** instead of **`slice`** | Check API and when `readerIndex` advances |
| Slice's `readerIndex` changed while parent's did not | Expected behavior of a view | Do not expect a shared cursor |
| Outbound echo fails after auto-release | Handler forwarded `msg` without retaining or copying | Use **`retainedDuplicate`** or handle ownership properly |
| Double release on write failure | Caller manually released `ByteBuf` already sent outbound | Track ownership handoff and never double-release |
| Direct memory climbs steadily | Retained views / worker queues not released | Bound queues, release in `finally`, enable leak detection |
| Holding 30 bytes yet memory spikes sharply | Retained slice pins a large backing allocation | Use `copy` for long-lived small excerpts |
| Data race, frame mutates while worker reads | Views sharing bytes mutated concurrently | Single-writer ownership or independent snapshot |
| Slice throws `IndexOutOfBoundsException` | `index`/`length` exceeds view capacity, or `readSlice` exceeds `readableBytes` | Validate lengths and protocol bounds before slicing |
| Parser reads non-message bytes | Slice used `capacity` instead of `writerIndex`/`readableBytes` | Validate written region and framing length |
| Buffer fails after parent grows/shrinks capacity | View relies on backing region that relocated/reallocated | Keep layout stable while views remain in use |
| Worker thread fails on frame | Passed unretained view and source callback auto-released | Retain/copy before submit; handle rejections |
| Everything passes in `EmbeddedChannel` yet fails under load | Pooled/direct memory, EventLoop concurrency, backpressure, TLS | Add integration/load tests and leak metrics |

### Enabling Leak Detection Judiciously

Netty includes a reference-counting leak detector, especially helpful when testing exception, cancellation, or pipeline-swap paths. Tests/investigations can run with JVM flag:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Deeper inspection levels incur overhead; never enable the heaviest level blindly in high-load production environments. The **`ByteBuf.touch(hint)`** API can attach hints at ownership handoffs to aid leak reports. Analyze leak reports by finding where a reference was **retained** without a matching release, not merely where the object was first allocated.

**Note:** The leak detector helps catch **unreleased** memory; it does not guarantee catching every **access after losing ownership** while `refCnt` is still positive. Ownership is a design invariant enforced by code review and testing, not just a leak message.

## 15. Practice Exercises and Self-Check Questions

1. Given a parent holding **`ABCDEFGH`**, what is the result of **`slice(2, 4)`**? What are the view's initial `capacity`, `readerIndex`, and `writerIndex`?
2. Create **`duplicate()`** when `parent.readerIndex == 3`. Then call **`duplicate.readByte()`**. Does the parent's index change? Is memory copied?
3. Explain the differences among **`slice()`**, **`slice(index, length)`**, and **`readSlice(length)`**. Which API advances the source's `readerIndex`?
4. A handler needs to retain 64 bytes from an 8 MiB `ByteBuf` for 10 minutes. Between **`retainedSlice`** and **`copy`**, which can save more total memory and why?
5. A **`ByteToMessageDecoder`** emits **`out.add(in.readSlice(4))`**, and then Netty releases cumulation. Where can a lifetime bug occur? Which API fixes it?
6. Using **`SimpleChannelInboundHandler<ByteBuf>`** to echo without copying bytes, why is **`frame.retainedDuplicate()`** usually valid whereas passing raw `frame` under auto-release fails?
7. Based on Section 7's example, swap the order of **`slice.setByte`** and **`parent.copy`**. How does the copy's content change and why?
8. If two worker threads share one `retainedSlice` and both call `setByte` on that memory, does retaining make the operation thread-safe?
9. If a worker pool rejects a `Runnable` after the handler created a **`retainedSlice`**, which side must release the view? How does that differ when submission succeeds?
10. Explain why you must never release both **`parent`** and a **non-retained slice** as two separately allocated references.
11. Write a JUnit test verifying **`copy`** is unaffected by mutations to the parent, whereas `slice` and `duplicate` observe them.
12. Simulate TCP receiving 2 bytes followed by 6 bytes via `EmbeddedChannel` with `Fixed4Decoder`. Why does output contain two 4-byte frames even though input arrived in two chunks misaligned with frame boundaries?
13. With TLS, why does creating non-copying views in a decoder **not** prove the entire path to the socket is zero-copy?
14. Design an ownership matrix for a pipeline containing a frame decoder, validator, business executor, and outbound encoder: who owns each retained view, when it is released, and how errors are handled.
15. Describe how to verify `ByteBuf` leaks using the leak detector, direct memory metrics, and load tests with slow-reading clients.

## 16. References

- [Netty 4.1 — ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html): `slice`, `duplicate`, retained variants, `readSlice`, `readRetainedSlice`, and `copy` methods.
- [Netty — Reference counted objects](https://netty.io/wiki/reference-counted-objects.html): derived buffers, `refCnt`, `retain`/`release`, and ownership.
- [Netty 4.1 — ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html): framing byte streams and decoder ownership notes.

Examples in this lesson target the Netty **4.1.x** API line; when adopting in a real project, verify APIs and dependencies for your exact version. Never treat a passing demo as proof of production performance.

**Key takeaway:** **`slice()`** creates a view of a segment, **`duplicate()`** creates a full-region view, and both **share bytes while keeping independent cursors**. **`readSlice()`** also advances the source's `readerIndex`; **`copy()`** detaches memory entirely. Non-retained views cannot keep a parent alive independently; when passing across handlers, threads, or outbound beyond the callback, choose **`retainedSlice`/`retainedDuplicate`/`readRetainedSlice`** or **`copy()`** per contract. Zero-copy only works safely when **reference-count lifecycles, ownership, thread safety, and backpressure** are all under control.
