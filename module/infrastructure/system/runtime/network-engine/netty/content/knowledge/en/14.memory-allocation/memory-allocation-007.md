# Buffer Capacity, Fragmentation, and the Cost of Retaining Large Buffers

In the **Memory Allocation** chapter of the **`RUNTIME_NETWORK_ENGINE_NETTY`** module, TCP/UDP server performance does not depend solely on `EventLoop` thread count or codec speed. An application may have very few bytes *actively in use* yet retain massive heap/direct memory because it chose oversized buffers, expanded capacity uncontrollably, held views/slices for too long, or accumulated messages in asynchronous queues.

Three questions are frequently conflated:

1. **Logical capacity:** how many *readable* bytes, how many *writable* bytes, and what current `capacity()` does a `ByteBuf` have?
2. **Allocation overhead:** the allocator may have to reserve more memory than the logical capacity due to pooling, size classes, alignment, chunks, and reserve memory.
3. **Retention cost:** a tiny reference such as `retainedSlice(0, 32)` can prolong the lifetime of the **large memory region** it references, even though the message itself only has 32 useful bytes left.

> **Core takeaway:** Do not rely on `readableBytes()` or `refCnt()` alone to infer how much memory has actually been returned to the system. Also inspect **capacity, how the allocator manages backing memory, retained buffer counts, lifetimes, and total pending byte budgets**.

This lesson connects to the goals of the **`RUNTIME_NETWORK_ENGINE_NETTY`** service: building asynchronous network clients/servers, handling `ChannelPipeline`, codecs, `ByteBuf`, and reference counting, while applying backpressure, TLS, `EmbeddedChannel` testing, and **never blocking the EventLoop**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `readerIndex`, `writerIndex`, `readableBytes`, `capacity`, `maxCapacity`, and the memory the allocator actually retains.
2. Explain internal fragmentation, external fragmentation, memory retention, and the difference between **heavy allocation** and a **memory leak**.
3. Understand `PooledByteBufAllocator`, `UnpooledByteBufAllocator`, heap/direct buffers, and size classes at a high level without relying on internal parameters of a specific version.
4. Analyze why a small `retainedSlice`/`duplicate` can **keep a large parent allocation alive**.
5. Compare `retainedSlice()`, `copy()`, `capacity(int)`, and `CompositeByteBuf` in terms of memory cost, copying, and lifecycle.
6. Enforce frame size limits, in-flight byte limits, task limits, and pending outbound data caps for TCP servers.
7. Measure and interpret allocator metrics accurately; avoid treating memory that does not drop immediately after `release()` as proof of a leak.
8. Write and test Netty 4.x examples for both **memory-retaining views** and **memory-detaching copies**.

## 2. Capacity Seen from ByteBuf: Four Non-Equivalent Quantities

A `ByteBuf` exposes key metrics:

- `capacity()`: current logical capacity of the buffer.
- `maxCapacity()`: growth ceiling for **that buffer**, not an application-wide cap.
- `readerIndex()`: next byte to be read by relative read operations.
- `writerIndex()`: boundary of the written and readable region.
- `readableBytes() = writerIndex - readerIndex`.
- `writableBytes() = capacity - writerIndex`.

```text
ByteBuf (unit: bytes)
0                  readerIndex          writerIndex             capacity
|-----------------------|======================|------------------------|
         read                  readable                writable

                        capacity ≤ maxCapacity
             (maxCapacity is NOT the server's memory budget)
```

Example:

```java
ByteBuf b = ctx.alloc().buffer(1024, 8192);
try {
    b.writeBytes(new byte[200]);
    b.skipBytes(150);

    System.out.println(b.capacity());      // 1024 (initial logical).
    System.out.println(b.maxCapacity());   // 8192.
    System.out.println(b.readerIndex());   // 150.
    System.out.println(b.writerIndex());   // 200.
    System.out.println(b.readableBytes()); // 50.
    System.out.println(b.writableBytes()); // 824.
} finally {
    b.release();
}
```

In this example, only **50 bytes are readable**, yet `capacity` remains 1,024 bytes. If a library retains a reference to this buffer, you cannot account for the retention cost as just 50 bytes.

**Note:** For pooled buffers, the backing allocation size may be rounded to a size class; `capacity()` is the logical size the buffer reports to callers, not a complete measurement of memory reserved by the allocator. Implementations can vary; do not assume `capacity()` always equals physical allocation size.

### 2.1. Having Read Everything Does Not Mean Memory Was Returned

```java
ByteBuf b = ctx.alloc().buffer(4096);
b.writeBytes(payload);
b.skipBytes(b.readableBytes());

System.out.println(b.readableBytes()); // 0
System.out.println(b.capacity());      // Capacity still exists.
```

The code above is a snippet; `payload` is assumed to be appropriately sized, and the caller must still call `release()` when done with the buffer.

Having `readerIndex == writerIndex` only means no unread bytes remain. The buffer is still retained, may still hold a large capacity, and other references or views may remain alive. `clear()` resets indices; it **does not release memory**. Similarly, `discardReadBytes()` may shift contents and indices, yet **is not a promise to shrink capacity to a minimum**.

### 2.2. `maxCapacity` Is Not a Safety Limit for Network Data

`ctx.alloc().buffer(1024, 8 * 1024 * 1024)` lets one buffer grow up to a large API limit. It **does not** cap:

- Total live buffers across Channels.
- Total pending outbound bytes.
- Business executor tasks/queues.
- TLS buffers, decoder cumulation, or kernel sockets.
- Concurrent connections and concurrent requests.

You need **quotas at the request, Channel, and application levels**. A small `maxCapacity` helps stop *one buffer* from growing, but does not replace system-wide limits.

## 3. Practical Allocation: Heap, Direct, Pooled, and Unpooled

Netty has two key memory dimensions:

| Classification | Characteristics | Effects to Measure |
| --- | --- | --- |
| **Heap `ByteBuf`** | Backing data sits in Java heap or heap-related structure | GC pressure, heap occupancy, copies to native I/O depending on path |
| **Direct `ByteBuf`** | Backing data sits in off-heap/native memory per implementation | Direct memory, RSS, reference lifecycle, and off-heap error risks |
| **Pooled allocator** | Reuses memory regions from allocator structures | Less allocation churn; retains memory for reuse |
| **Unpooled allocator** | Allocates without applying Netty's pool reuse mechanism for that region | Repeated creation/destruction cost; memory still subject to JVM/OS management |

Key APIs:

```java
ByteBufAllocator allocator = ctx.alloc();

ByteBuf heap = allocator.heapBuffer(1024);
ByteBuf direct = allocator.directBuffer(1024);
ByteBuf preferred = allocator.buffer(1024);

try {
    System.out.println(heap.isDirect());   // false for heapBuffer.
    System.out.println(direct.isDirect()); // true for directBuffer.
    System.out.println(preferred.isDirect()); // Depends on allocator.
} finally {
    preferred.release();
    direct.release();
    heap.release();
}
```

This is illustrative; you must import `io.netty.buffer.ByteBuf` and `ByteBufAllocator`. `buffer(...)` usually honors the allocator's direct/heap preference, so **do not hard-code the assumption that every `buffer()` call allocates direct**.

### 3.1. Do Not Equate Direct Memory with the Java Heap

Direct buffers create pressure **outside the Java heap**, while still requiring wrapper objects on the Java heap. Thus, an app with low `heapUsed` can still climb in RSS or hit direct memory errors from long-held buffers.

Conversely, pooled regions deallocated back to the **allocator pool** are not necessarily returned immediately to the OS. Nor is the Java garbage collector the primary lifecycle mechanism for reference-counted `ByteBuf` instances. Treat **heap, direct, native allocations, memory pool caching, and kernel buffers** as distinct components of total footprint.

### 3.2. Pooling Is Reuse, Not Free Memory

`PooledByteBufAllocator` manages allocation regions to reduce repeated creation and destruction of byte storage. Depending on version and configuration, it uses management units such as arenas, chunks, pages, size classes, and thread-local caches.

```mermaid
flowchart TB
    ALLOC["PooledByteBufAllocator"] --> ARENA["Heap/direct arenas"]
    ARENA --> CHUNK["Chunks / large allocation regions"]
    CHUNK --> BLOCK["Regions assigned to ByteBufs"]
    BLOCK --> A["ByteBuf A, logical capacity"]
    BLOCK --> B["ByteBuf B, logical capacity"]
    CHUNK --> FREE["Free / reusable portions"]
    ARENA --> CACHE["Caches for common allocation paths"]
```

This diagram is **conceptual**, not a guarantee that every Netty 4.1 release uses identical chunk/page sizes or exact management layouts. Never hard-code allocator assumptions using familiar numbers from an old article without checking your deployed version.

## 4. Three Distinct Issues Often Lumped Under "Fragmentation"

The word "fragmentation" is sometimes used loosely for three different phenomena. Distinguish them to pick the right fix.

### 4.1. Internal Fragmentation — Over-Allocation Inside a Slot

A request needs 1,000 bytes, yet the allocator assigns a larger slot or backing region, e.g., per size class. The difference may hold no application data at all.

```text
Logical request:     [          1000 bytes          ]
Allocated region:    [          1000 bytes          | slack ]
```

Across millions of small allocations, repeated slack can be substantial. However, actual slot sizes depend on the allocator implementation; do not infer them directly from `capacity()`.

### 4.2. External Fragmentation — Total Free Bytes Exist, Yet Suitable Regions Are Hard to Allocate

A chunk/arena may still have many free regions interleaved with live allocations. If a large allocation needs a matching contiguous layout, the allocator may have to pick another chunk or take a separate allocation path.

```text
Chunk A:
[IN USE][FREE][IN USE][FREE][IN USE][FREE]

Total free > 0
Yet there may not be a contiguous region / matching size class for a new request.
```

Pooling and size classes reduce certain overheads, yet do not eliminate external fragmentation in all workloads. Mixing wildly different buffer sizes and lifetimes can lower chunk utilization.

### 4.3. Memory Retention — Few Useful Bytes, Yet Large Backing Region Kept Alive

This is the central phenomenon of this lesson. You can keep a huge `ByteBuf` alive merely because a tiny view/slice remains live.

```text
4 MiB parent allocation:
[32 bytes needed][                 remaining region                  ]
      |
      └── retainedSlice(0, 32) keeps backing memory alive

Useful data size: 32 B
Parent region not yet reusable: potentially ~4 MiB
```

A large amount of memory is **validly retained by reference count**, so the leak detector will not necessarily flag a leak. This is **retention/over-retention**, distinct from "permanently forgetting to release."

### 4.4. Diagnostic Table

| Phenomenon | Signal | Investigation Direction |
| --- | --- | --- |
| Internal fragmentation | Many small allocations; allocator reserves more than logical need | Size distributions, pooling metrics, reasonable coalescing/chunking |
| External fragmentation | Pools/chunks show free space yet still allocate extra regions | Lifetime/size-class distributions, active chunks, and caches |
| Retaining large parent buffer | `readableBytes` small while parent capacity/backing memory is huge | Slices/duplicates, decoder cumulation, queued references |
| Memory leak | Final reference is never released | Ownership paths, `ResourceLeakDetector`, cancellation/error tests |
| Pool cache retaining memory | Released, yet allocator retains free regions for reuse | Gap between active memory and pool reserved, post-warm-up workload |
| Outbound backlog | Slow-reading peer causes queued bytes/Channels to climb | Watermarks, `isWritable`, producer rate |
| Java heap pressure | Many `byte[]` snapshots/DTOs/queues | Heap profiling, GC logs, in-flight byte quotas |

**Never use a heap dump alone or one RSS metric to diagnose the error category.** Correlate allocator metrics, Channel state, live buffer counts, queues, and environment GC/native memory.

## 5. Why Can a Tiny retainedSlice Be Very Expensive?

`ByteBuf.slice(index, length)` normally creates a view sharing the original buffer's contents **without incrementing the reference count**. `retainedSlice(index, length)` creates a slice **holding an appropriate reference** to live more independently in lifetime, yet it can still **share backing storage** with the parent.

Different API families:

| API | Copies Bytes? | Reference/Lifetime | When to Use |
| --- | --- | --- | --- |
| `slice(index, length)` | Usually no | Shares parent; does not add ownership | Only when parent is guaranteed alive |
| `retainedSlice(index, length)` | Usually no | Retains extra lifetime on backing storage | Needs short-lived view past callback, with cleanup |
| `duplicate()` | Usually no | Separate indices, shares data and ref count per implementation | Controlled concurrent inspection/reading |
| `retainedDuplicate()` | Usually no | Retains extra reference/lifetime on backing storage | Same content needed in async step without copying |
| `copy(index, length)` | **Yes** | Independent copy of backing bytes | Needs small snapshot, avoids pinning large parent |
| `readRetainedSlice(length)` | Usually no | Advances source `readerIndex` and retains slice | Decoder emitting frames with clear ownership contract |

**Note:** some retained derived buffers manage `refCnt` independently at the wrapper layer, so do not rely on the exact value of `parent.refCnt()` to infer pinned memory size. The essential contract is that **backing storage remains valid for the retained view** until all related references are released.

### 5.1. Example: 32 B of Data Pinning 4 MiB of Backing Storage

Suppose 10,000 connections each keep a 32 B slice from a 4 MiB parent allocation:

```text
Useful data = 10,000 × 32 B = 320,000 B ≈ 312.5 KiB

Pinned backing allocations (illustrative):
10,000 × 4 MiB = 40,000 MiB ≈ 39.1 GiB
```

The 39.1 GiB figure is a **conditional estimate**, not a guaranteed outcome on every allocator: it assumes each slice pins a distinct ~4 MiB backing allocation. In pooled systems, shared regions and size classes complicate physical/reserved accounting. Even so, the principle stands: **few useful bytes does not mean low memory retention cost**.

### 5.2. Choose Copy When Lifetimes Differ Greatly

If data is only 32 B long while the parent has a huge capacity and needs to live long-term, **copying 32 B** is usually far better than holding a retained slice referencing the parent. Copying a few dozen bytes typically costs far less than pinning a huge allocation long-term.

Conversely, for a multi-MiB payload written directly to the socket without prolonged retention, retaining/viewing can avoid an expensive copy; the right choice depends on **size, lifetime, concurrency, allocator, and throughput**.

### 5.3. Do Not "Free" the Parent by Releasing the Wrong Slice

With retained views, the safe order is: retain a separate reference for the view; release the parent ownership held by the caller; use the view only while its reference is valid; finally release the view. **Never** call release again on the parent after transferring ownership, and never double-release the same reference.

If you use an **unretained** `slice()` and release the parent before reading the slice, you risk accessing invalid memory. Both **use-after-release** and **memory retention** stem from failing to track ownership explicitly.

## 6. Standalone Runnable Example: Retention vs. Snapshot Copy

The Netty 4.1 example below uses a 4 MiB direct `ByteBuf`, keeping the first 32 bytes via `retainedSlice` in one branch and via `copy` in another. It highlights that a retained slice still uses the original backing storage, whereas a copy allocates an independent buffer.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;

public final class BufferRetentionLab {

    private static final int FOUR_MIB = 4 * 1024 * 1024;

    public static void main(String[] args) {
        PooledByteBufAllocator alloc = PooledByteBufAllocator.DEFAULT;

        ByteBuf big = alloc.directBuffer(FOUR_MIB, FOUR_MIB);
        ByteBuf tinyView = null;
        ByteBuf tinyCopy = null;

        try {
            // Only 32 bytes of useful data to keep long-term.
            big.writeZero(32);
            big.setByte(0, 0x42);

            tinyView = big.retainedSlice(0, 32);
            tinyCopy = big.copy(0, 32);

            System.out.println("big capacity=" + big.capacity());
            System.out.println("view readable=" + tinyView.readableBytes());
            System.out.println("copy readable=" + tinyCopy.readableBytes());

            // Caller no longer needs parent.
            big.release();
            big = null;

            // View and copy remain valid until released individually.
            System.out.println("view first=" + tinyView.getUnsignedByte(0));
            System.out.println("copy first=" + tinyCopy.getUnsignedByte(0));

            // View keeps original backing memory alive;
            // copy does not pin parent backing memory.
        } finally {
            if (tinyView != null) {
                tinyView.release();
            }
            if (tinyCopy != null) {
                tinyCopy.release();
            }
            if (big != null) {
                big.release();
            }
        }
    }
}
```

**Points to observe:**

- `tinyView.capacity()` may report only 32, **hiding** the entire region it keeps the allocator from reusing.
- `tinyCopy` uses a new allocation for the small useful data; the parent backing region does not stay pinned for the copy.
- After `big.release()`, **never access `big` again**. Reading `tinyView` still works because we created a valid retained view; finally release the view once.
- In this example, `PooledByteBufAllocator.DEFAULT` may retain chunks/caches for future allocations even after all references are released. **Do not** interpret allocator metrics not dropping immediately as a leak.
- If the goal is a snapshot insulated from mutations by another thread, **`copy`** is safer than a view sharing backing bytes.

### 6.1. Another Trap: Copying After Releasing the Parent

```java
// WRONG: using parent after release.
ByteBuf parent = ctx.alloc().directBuffer(1024 * 1024);
parent.writeInt(42);
parent.release();

ByteBuf detached = parent.copy(0, 4); // Use-after-release.
```

To copy, you must copy **while the source is still alive**, and only then release the source. Inside `SimpleChannelInboundHandler<ByteBuf>` with auto-release, copying or retaining must happen **before `channelRead0` returns**.

## 7. Capacity Growth: Expanding Also Has a Cost

`ByteBuf.ensureWritable(minWritableBytes)` and `writeBytes(...)` methods can grow the buffer if writable space is insufficient and `maxCapacity` allows. Expansion can require **allocating a new backing region and copying existing data**, depending on implementation.

```java
ByteBuf b = ctx.alloc().buffer(256, 4 * 1024 * 1024);
try {
    b.writeZero(200);
    b.ensureWritable(512 * 1024);

    System.out.println("capacity=" + b.capacity());
    System.out.println("readable=" + b.readableBytes());
} finally {
    b.release();
}
```

Calling `ensureWritable(512 KiB)` does not mean 512 KiB of useful bytes exist; it asks to ensure **capacity for future writes**. A growth step can trigger allocation/copying, impacting EventLoop latency. Never call `ensureWritable(lengthFromUntrustedHeader)` without validating length and quotas first.

### 7.1. Growing and Shrinking Capacity Are Not Free

- **Grow:** may allocate/copy, briefly keeping both old and new regions and raising peak memory.
- **Shrink:** `capacity(smaller)` may free or alter backing storage depending on buffer/allocator type, yet does not guarantee pooled memory drops immediately in RSS.
- **Clear/discard:** mainly resets indices or shifts data; does not guarantee freeing large memory regions.
- **Composite:** lets you join multiple byte regions without copying everything at assembly time, yet increases component counts, metadata, references, and sometimes forces consolidation.

Avoid optimizing by constantly shrinking/growing on the hot path. If message sizes follow a stable distribution, designing **size budgets and buffer reuse strategies** after measuring works better.

### 7.2. Over-Reserving Increases Memory Retention

A handler allocating a 16 MiB buffer per request "just in case a large request arrives," while most requests are a few KiB, increases allocator pressure and hurts memory locality. Even though `capacity()` does not always equal physical allocation right away, **over-sizing capacity** still inflates footprint, especially across many long-lived Channels.

A better approach:

1. Pick initial capacity from measured common message sizes, not unbounded worst cases.
2. Enforce hard caps on frames and aggregate payloads.
3. Switch to chunking/streaming for large data.
4. Avoid holding full-sized buffers just to read tiny metadata.
5. Evaluate p95/p99 allocation latency and memory high-water marks, not just average throughput.

## 8. ByteToMessageDecoder, Cumulation, and Long-Lived Large Buffers

`ByteToMessageDecoder` may have to **cumulate** bytes read from TCP until a complete frame arrives. A client sending slowly or stopping mid-frame can cause cumulation to retain memory for a long time. Risk spikes when:

- Frame size limits are too loose or absent.
- Client-declared length headers go unvalidated.
- The decoder awaits a multi-MiB body while the client stops sending.
- Connections hold substantial state/buffers while idle with overly long deadlines.
- Retained views from cumulation lack proper lifetime termination.

### 8.1. Merge vs. Composite Cumulation

Netty offers cumulation strategies such as **merge** (combining by copying into an appropriate buffer) and **composite** (managing multiple buffers as one logical aggregate). Both involve trade-offs:

| Approach | Benefits | Costs / Risks |
| --- | --- | --- |
| Merge cumulation | Fewer components, simple contiguous access | May copy/resize data during accumulation |
| Composite cumulation | Can avoid some copies when joining chunks | Metadata/component overhead, reference management, random access and consolidation can be expensive |
| Streaming/chunking | Lowers peak memory if downstream processes incrementally | More complex state machine, deadlines, and backpressure |

Do not switch cumulators thinking composite is automatically faster. Actual effectiveness depends on frame size, TCP segmentation count, component count, allocator, and lifetime; benchmark realistic workloads, especially under concurrency.

### 8.2. Frame Size Differs from Total Pending Capacity

A decoder allowing at most 64 KiB per frame **does not** bound total memory if one Channel simultaneously holds 1,000 frames. Two limit layers are needed:

- **Per-frame:** caps bytes per single request/message.
- **Aggregate in-flight:** caps total payloads retained per Channel, worker, or service.

Example:

```text
maxFrameBytes = 64 KiB
maxInflightFramesPerChannel = 8
maxInflightBytesPerChannel = 256 KiB

=> Cannot admit 8 max-sized 64 KiB frames
   concurrently without hitting the aggregate byte budget.
```

In production, quotas must also account for outbound bytes, buffers used by business tasks, and libraries outside Netty. Tune thresholds so **total limits hold even when individual quotas peak simultaneously**.

## 9. TCP Server Example: Frame Limits and Outbound Budget

The Netty 4.x example below **does not retain long-lived slices**. It receives frames with a 4-byte length header, caps payloads around 64 KiB, allocates an appropriately sized independent response buffer, and hands it off to the outbound pipeline.

To stop outbound memory from accumulating unboundedly, the handler tracks a budget of **response bytes awaiting write Future completion**, and uses `Channel.isWritable()` to pause auto-reading in the demo. This is a practical example of *logical in-flight accounting* and ownership; it **is not an exact measurement of physical direct memory**.

### 9.1. Java Server Code

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

public final class MemoryBudgetEchoServer {
    private static final int MAX_PAYLOAD = 64 * 1024;
    private static final int MAX_FRAME = 4 + MAX_PAYLOAD;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(
                        32 * 1024, 128 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME, 0, 4, 0, 4))
                            .addLast("length-out",
                                new LengthFieldPrepender(4))
                            .addLast("echo",
                                new BoundedEchoHandler());
                    }
                })
                .bind("127.0.0.1", 9100)
                .sync() // Wait only on the main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9100");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    static final class BoundedEchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private static final long MAX_PENDING_RESPONSE_BYTES =
            256L * 1024;

        private long pendingResponseBytes;
        private boolean pausedByWritability;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf input) {
            int n = input.readableBytes();

            if (n > MAX_PAYLOAD
                    || pendingResponseBytes + n >
                       MAX_PENDING_RESPONSE_BYTES) {
                // Demo closes when exceeding quota to avoid holding more data.
                ctx.close();
                return; // Inbound is auto-released by base handler.
            }

            // Copy creates an independent outbound owner, not pinning inbound slice.
            ByteBuf response = ctx.alloc().buffer(n, n);
            response.writeBytes(input, input.readerIndex(), n);

            // Only this handler updates the counter on the EventLoop.
            pendingResponseBytes += n;

            ChannelFuture write = ctx.writeAndFlush(response);
            // Response ownership transferred to outbound pipeline:
            // DO NOT call response.release() in this callback.

            write.addListener(future -> {
                pendingResponseBytes -= n;
                if (!future.isSuccess()) {
                    future.channel().close();
                }
            });
        }

        @Override
        public void channelWritabilityChanged(
                ChannelHandlerContext ctx) {
            if (!ctx.channel().isWritable() && !pausedByWritability) {
                pausedByWritability = true;
                ctx.channel().config().setAutoRead(false);
            } else if (ctx.channel().isWritable()
                    && pausedByWritability) {
                pausedByWritability = false;
                ctx.channel().config().setAutoRead(true);
            }
            ctx.fireChannelWritabilityChanged();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Client failure: " + cause);
            ctx.close();
        }
    }
}
```

**Limitations of the example to understand clearly:**

1. `LengthFieldBasedFrameDecoder(MAX_FRAME, 0, 4, 0, 4)` reads a 4-byte big-endian length and strips the header from the inbound frame. `MAX_FRAME` includes header overhead; do not read an entire TCP stream as one request.
2. `SimpleChannelInboundHandler<ByteBuf>` defaults to **auto-releasing inbound** after `channelRead0`. `response` is a separate buffer handed off via `writeAndFlush`; do not manually release `response` after writing.
3. `pendingResponseBytes` counts **response payloads sent by the handler whose write Futures have not yet completed**, not actual allocated bytes, nor full pipeline/TLS/socket/kernel overhead.
4. `WriteBufferWaterMark` toggles `isWritable()` according to Netty's pending outbound state. The demo uses `setAutoRead(false)` to throttle incoming reads under outbound pressure; it does not stop the peer immediately or clear bytes already accepted by the kernel.
5. If another component also pauses input, having one handler toggle `autoRead(true)` like the demo is insufficient; you must **coordinate pause reasons**.
6. The demo chooses to **close the Channel when exceeding budget** instead of queueing pending requests. Production may return a busy code, shed load, or stream, while keeping the same memory bounds.
7. An allocation/OOM error or synchronous failure during outbound creation/writing needs proper error handling and cleanup; the sample focuses on normal paths and write Futures. **Do not treat this snippet as a hard cap on total RSS.**

### 9.2. When Should You Avoid Copying?

For pure echo, you could consider `input.retainedDuplicate()` handed outbound to avoid copying. However, that extends the inbound backing storage's lifetime until the write completes. With slow-reading peers or huge parent buffers, **avoiding a copy can cost heavy retention**. Compare based on:

- Payload size relative to backing allocation.
- Concurrent responses awaiting completion.
- Duration from read to write completion.
- Allocator/cumulation/composite characteristics.
- Copy CPU cost vs. memory residency, GC/direct memory pressure.

For tiny payloads, copying can free a large buffer region early. For large payloads transmitted immediately, a properly owned retained buffer can be more efficient. **No single choice is optimal for all workloads.**

## 10. Streaming and Chunking: Do Not Hold Entire Payloads in RAM

When handling file uploads, media streams, log replication, or large binary messages, holding one `ByteBuf` containing the whole payload can spike peak memory and worsen fragmentation. Streaming designs are usually better:

```mermaid
flowchart LR
    CLIENT["TCP client"] --> DEC["Framing / incremental decoder"]
    DEC --> CHUNK["Size-bounded chunk"]
    CHUNK --> GATE["Quota + bounded queue"]
    GATE --> IO["File/remote service worker"]
    IO --> DONE["Completion / capacity available"]
    DONE -. "resume read" .-> DEC
```

A streaming protocol needs:

1. Limits per chunk (e.g., a few KiB to tens of KiB depending on workload).
2. Limits on **concurrent chunks** and total retained bytes.
3. Checksums/sequences/offsets to detect missing, duplicate, or out-of-order chunks.
4. Resuming reads only when downstream finishes processing and capacity is free.
5. Clear distinction among complete, cancel, timeout, and client disconnect.
6. Explicit ownership per chunk; if offloading, copy/retain and release on every completion path.
7. An overall session deadline, not just a read-idle timeout.

**Fragmentation does not vanish just by chunking**, yet chunking reduces the need for giant contiguous regions and makes live memory easier to bound. Never create overly tiny chunks that inflate metadata, context switches, syscalls, and queue overhead. Choose chunk sizes by benchmarking.

### 10.1. ByteBufHolder and CompositeByteBuf

A `ByteBufHolder` can wrap a large payload; holding the holder normally keeps its backing `ByteBuf` alive. A `CompositeByteBuf` with multiple components can avoid copying at assembly time yet **keeps every unreleased component alive**.

Do not equate "zero-copy composite" with "less memory." Keeping a composite alive long-term for just a few bytes in one component can pin large backing memory. When only brief metadata is needed, extract a small snapshot so large components can return to the allocator early.

### 10.2. TLS and Auxiliary Buffers

`SslHandler` can allocate/retain buffers for TLS records, handshakes, encryption/decryption, and pending writes. Thus TLS connection memory **does not equal** raw application payloads alone. When estimating capacity, factor in TLS overhead, write buffering, and handshake concurrency.

Do not "optimize direct memory" by stripping TLS or touching `SSLEngine` directly outside the pipeline without understanding memory ownership. Prioritize proper TLS configuration, handshake/connection caps, and measuring the actual production pipeline.

## 11. Estimating Memory Budgets by Connection Count

A simple budgeting table helps avoid thinking "a 64 KiB max message is automatically safe."

Suppose a service has:

- 8,000 concurrent connections.
- Up to 256 KiB logical inbound/cumulation per connection.
- Up to 64 KiB logical pending outbound per connection.
- Up to 64 KiB payloads held in business jobs per connection.

When all three peak simultaneously:

```text
Per-connection application-controlled logical budget:
256 KiB + 64 KiB + 64 KiB = 384 KiB

8,000 × 384 KiB = 3,000 MiB ≈ 2.93 GiB
```

This **is not total RSS yet**: add size-class overhead, allocator cached chunks, heap wrappers, task queues, TLS buffers, kernel socket buffers, JVM, thread stacks, and burst headroom.

### 11.1. Operational Formula

An approximate model:

```text
PeakMemory ≈
  ActiveConnections × (
      InboundBudget
    + OutboundBudget
    + BusinessInFlightBudget
    + ProtocolOverhead
  )
  + PoolReservedOverhead
  + Heap/JVM/ThreadOverhead
  + KernelSocketMemory
  + BurstHeadroom
```

Do not treat this formula as an exact arithmetic measurement, because items may be accounted differently or overlap depending on tooling. Its goal is to **highlight memory consumers needing budgets and concurrency assumptions**.

### 11.2. Place Admission Control Before Large Allocations

When receiving a frame whose length is peer-declared, before creating a buffer of that size:

1. Verify the header/frame is valid per protocol.
2. Check max frame length and overall request limits.
3. Check remaining capacity in per-Channel/global budgets.
4. Only then allocate/copy/retain.
5. Return quota when the job completes or cancels **after the resource is actually freed**.

Even with a length-bounded decoder, account for buffers generated by TLS, aggregation, offloaded tasks, and outbound responses. "Validate after allocating" is a dangerous design when clients control the length field.

## 12. Metrics: Measuring the Allocator or Measuring Payloads?

Useful Netty observation APIs:

- `PooledByteBufAllocator.DEFAULT.metric()`: accesses allocator-related metrics.
- `PooledByteBufAllocatorMetric.usedDirectMemory()` and `usedHeapMemory()`: estimates/reported values of memory managed by the pooled allocator per metric contract.
- `numDirectArenas()`, `numHeapArenas()`, and cache/arena metrics: clarify pool configuration depending on version.
- `ByteBuf.refCnt()`: detects released messages or remaining references, **does not** measure memory size.
- `Channel.isWritable()`, `bytesBeforeWritable()`, and `bytesBeforeUnwritable()`: outbound flow-control signals, **do not** measure total direct memory.

### 12.1. Example Observing the Pooled Allocator

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

public final class AllocatorMetricsLab {
    public static void main(String[] args) {
        PooledByteBufAllocator pool = PooledByteBufAllocator.DEFAULT;
        PooledByteBufAllocatorMetric metric = pool.metric();

        print("before", metric);

        ByteBuf a = pool.directBuffer(1024);
        ByteBuf b = pool.directBuffer(2 * 1024 * 1024);

        try {
            a.writeZero(64);
            b.writeZero(64);
            print("while alive", metric);
        } finally {
            a.release();
            b.release();
        }

        print("after release", metric);
    }

    private static void print(
            String stage, PooledByteBufAllocatorMetric m) {
        System.out.printf(
            "%s: direct=%d heap=%d directArenas=%d heapArenas=%d%n",
            stage,
            m.usedDirectMemory(),
            m.usedHeapMemory(),
            m.numDirectArenas(),
            m.numHeapArenas());
    }
}
```

**Do not expect** `usedDirectMemory()` to drop by exactly `a.capacity() + b.capacity()` after release. The allocator may retain allocated chunks for reuse, and the rest of the system may share `DEFAULT` concurrently. Metrics are scoped to the allocator and implementation, **not** per-buffer counters, and do not replace Java heap/Native Memory Tracking/OS RSS or per-request accounting.

### 12.2. Four Metric Groups to Combine

| Group | Example Metrics | Question Answered |
| --- | --- | --- |
| **Application ownership** | In-flight payload bytes, retained buffer counts, task queue bytes | How much data is the application holding? |
| **Netty allocator** | Pooled used direct/heap, arenas/chunks, allocator caches | How much memory is the allocator holding/managing? |
| **Channel/I/O** | Active channels, pending writes, writability, read rates | Which connections drive I/O and queue pressure? |
| **JVM/OS** | Heap committed/used, GC, RSS, native memory, limits | Is total footprint near container/host limits? |

Compare values aligned to the same timestamps. For example, steady high RSS after traffic drops may be valid pool caching; RSS climbing steadily with request counts even as connections and in-flight work drop warrants investigating leaks/retention. Never conclude from a single snapshot.

### 12.3. Do Not Log Sensitive Payloads to Debug Memory

When instrumenting, log fields like Channel ID (in controlled logs), size class/buffer capacity, `readableBytes`, request phase, allocator type, retention duration, and last owner. Never log raw buffers, tokens, credentials, TLS secrets, or user payloads. Metric labels must have low cardinality; never turn each Channel ID into a Prometheus label.

## 13. Distinguishing Leaks, Retention, and Caching Experimentally

A controlled investigation procedure:

1. Generate a workload with known concurrency and frame size distribution.
2. Record **logical in-flight bytes** and reference-counted objects owned by the application.
3. Record allocator metrics and memory RSS periodically.
4. Stop accepting new requests and **drain** all tasks/Channels within a reasonable timeout.
5. Verify all Futures, cancellation paths, and cleanup callbacks have completed.
6. Record metrics again after draining; if pool memory stays high, run a second workload to verify whether memory is **reused** or continues growing.
7. Use leak detector/heap profilers/native memory tools when evidence points to a problem; never call `System.gc()` automatically and treat it as proof.

### 13.1. Leak Detection Helps, Yet Is Not a Fragmentation Meter

Netty offers `ResourceLeakDetector` and levels such as `advanced` for test environments:

```text
-Dio.netty.leakDetection.level=advanced
```

The leak detector helps uncover unreleased reference-counted buffers. However, for a **valid `retainedSlice` still held by a task**, the reference count is valid so a leak report will not necessarily fire. Nor will a leak report fire for cached pooled chunks once every buffer has been released.

Aggressive checking levels incur overhead, so match them to your environment and scope. Test both **premature release** (use-after-release) and **late release** (retention), because the leak detector does not replace ownership tests.

### 13.2. Quick Checklist When Memory Climbs

| Question | If "Yes" | Remedy |
| --- | --- | --- |
| `readableBytes` small yet capacity large? | Possibly holding oversized buffers | Copy a small snapshot or shrink initial capacity |
| Long-lived `retainedSlice`/`retainedDuplicate`? | May pin large backing allocations | Compare copy vs. retain; audit timers/tasks |
| In-flight bytes rise with load and do not fall? | Queues/backpressure/cleanup broken | Budget and ownership audit |
| All buffers released yet pool memory steady-high? | Likely caching/reuse | Measure post-warm-up; do not jump to calling it a leak |
| Active Channel count climbs continuously? | Possible session leak, missing timeouts | Idle/deadline/connection quotas |
| OOM occurs outside Java heap? | Direct/native memory pressure | Pool config, direct memory, RSS, container limits |
| Heavy fragmentation with mixed big/small sizes? | Differing lifetimes and size classes | Chunking and adjusting allocation patterns |
| Slow outbound peer? | Write queue inflating | `isWritable`, watermarks, producer throttling |

## 14. Testing with EmbeddedChannel

`EmbeddedChannel` tests handlers and `ByteBuf` ownership without opening real sockets. However, it **does not reproduce** pooled allocation under thousands of threads, kernel socket buffers, real-load TLS, or OS RSS.

### 14.1. Verifying Echo Handler Does Not Retain Inbound Buffers

The example below uses `MemoryBudgetEchoServer.BoundedEchoHandler` from Section 9 (placed in the same package with accessible visibility):

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.nio.charset.StandardCharsets;

public final class MemoryBudgetEmbeddedTest {
    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                4 + 64 * 1024, 0, 4, 0, 4),
            new LengthFieldPrepender(4),
            new MemoryBudgetEchoServer.BoundedEchoHandler()
        );

        try {
            byte[] body = "hello".getBytes(StandardCharsets.UTF_8);
            ByteBuf input = Unpooled.buffer(4 + body.length);
            input.writeInt(body.length);
            input.writeBytes(body);

            ch.writeInbound(input);
            ch.runPendingTasks();

            ByteBuf outbound = ch.readOutbound();
            if (outbound == null) {
                throw new AssertionError("Missing outbound frame");
            }

            try {
                int advertisedLength = outbound.readInt();
                String actual = outbound.toString(
                    StandardCharsets.UTF_8);

                if (advertisedLength != body.length
                        || !"hello".equals(actual)) {
                    throw new AssertionError("Wrong echo frame");
                }
            } finally {
                outbound.release(); // Test owns buffer from readOutbound.
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test illustrates valid frame paths and releasing the outbound buffer. It does not prove allocator memory footprint or that a real TCP peer receives every packet; real-socket integration tests are required for those properties.

### 14.2. Testing Slice Retention vs. Copy

Test design:

- Allocate a large parent buffer, create `retainedSlice(0, n)`, and release the parent. Assert the slice remains readable until the slice itself is released.
- In another branch, call `copy(0, n)`, release the parent, and assert the copy stays usable and independent of original contents.
- Assert **logical contents and ownership only**. Never write assertions expecting allocator metrics to drop immediately by `parent.capacity()`.
- Test cancellation before task execution and after a task has started: the owner must guarantee release after the consumer truly finishes, never prematurely.
- For `ByteBufHolder` or `CompositeByteBuf`, test releasing at the right owner rather than releasing both content and holder.

### 14.3. Testing Sizes and Quotas

Cases to include:

| Case | What to Verify |
| --- | --- |
| Frame right at the limit | Codec forwards valid frame, handler processes once |
| Frame exceeding `maxFrameLength` | Errors/closes per policy without allocating huge payloads |
| Many incomplete responses | Handler budget stays within configured logical limit |
| Channel unwritable | Inbound pauses/resumes appropriately, no busy-loop |
| Channel closes before write completion | Stops sending replies and cleans up state |
| Async task rejected | Copy/retained buffer does not leak |
| Late completion arrives | Does not touch closed Channel; full resource cleanup |
| Large parent buffer + tiny retained slice | Neither releases parent backing prematurely nor retains indefinitely |
| Multi-component composite | Releases each owner properly, no double-release |
| TLS handshake/idle timeout | Memory quotas/cleanup still apply on other event paths |

## 15. Workload-Driven Optimization Strategies

Never optimize a single buffer in isolation while ignoring the rest of the system. Decisions to weigh:

| Workload | Often Reasonable Choice | Conditions to Measure |
| --- | --- | --- |
| Many small, short TCP messages | Pooling and modest initial capacity | Allocation rate, cache footprint, latency |
| Small metadata extracted from large payload | Copy metadata into a small buffer/DTO | Parent lifetime, retained slice count |
| Large payload TCP echo/relay sent immediately | Retain/forward without copying when ownership is clean | Slow peers, outbound buffers, retention time |
| Large file uploads | Streaming chunks, bounded file executor | Peak memory, disk throughput, queue age |
| Assembling multiple segments before send | Composite + gathering writes when suitable | Component overhead, contiguous consolidation copies |
| Highly variable payload sizes | Quotas, adaptive capacity, size bucketing | Tail latency, fragmentation, OOM risk |
| TLS pipeline with many connections | Connection/handshake limits and buffer pressure | TLS overhead, direct memory, RSS |
| Business task holding buffers across threads | Snapshots or retains with an owner state machine | Cancellations, async completion, races |

### 15.1. Do Not Sacrifice Safety for Zero-Copy at All Costs

**Zero-copy is not a standalone goal.** If avoiding a 32-byte copy forces pinning a 4 MiB allocation for minutes, the memory cost vastly outweighs the negligible copy CPU cost. Conversely, repeatedly copying multi-MiB payloads on hot I/O paths can noticeably spike CPU, allocations, and latency. Sound decisions balance **memory residency, throughput, CPU, latency, and ownership complexity**.

### 15.2. Pragmatic Rules

- **Do not keep what you do not need:** detach small metadata from large buffers when storing long-term.
- **Do not allocate prematurely:** validate lengths and quotas before allocating/copying.
- **Do not queue unboundedly:** bound both task counts and retained bytes.
- **Do not equate release with instant RSS drop:** separate active memory from pool caches.
- **Do not block the EventLoop waiting for free memory:** use backpressure/admission control.
- **Do not skip error/cancel paths:** retained buffers must have release paths even if tasks never run.
- **Do not guess optimizations:** measure under production-like concurrency, payload distributions, and lifetimes.

## 16. Hands-On Exercises

**Exercise 1 — Capacity vs. readable.** Allocate a `ByteBuf` with capacity 4,096, write 200 bytes, and read 190 bytes. Compare `readableBytes()`, `capacity()`, and `maxCapacity()`; why does having only 10 readable bytes left not mean the allocation only consumes 10 bytes?

**Exercise 2 — Growth cost.** Allocate an initial 128-byte buffer and expand it via `ensureWritable` up to several MiB. Observe capacities and growth timing. Explain the risk when clients control unvalidated length fields.

**Exercise 3 — Slice vs. copy.** Using `BufferRetentionLab`, create a 32-byte retained slice from a 4 MiB parent. Hold the slice for 1 minute in a test and compare against copying 32 bytes. Why does memory retention happen even with accurate reference counts?

**Exercise 4 — Composite.** Assemble multiple components via `CompositeByteBuf` and keep a view holding small metadata. Track ownership of each component and when it is released. When should you consolidate/copy?

**Exercise 5 — Pool warm-up.** Read `PooledByteBufAllocatorMetric` before and after 10,000 small buffer alloc/release cycles. Why can pool memory end up higher than at the start even though every ref count was cleaned up?

**Exercise 6 — Direct vs. heap.** Compare direct and heap buffers on the same workload. Measure Java heap, direct allocator metrics, and RSS; do not declare one superior from a single reading.

**Exercise 7 — Per-Channel limit.** Add a `maxPendingResponseBytes` quota to an echo server. Have clients read slowly or stop reading; inspect write Futures, `isWritable`, and when the Channel is rejected/closed.

**Exercise 8 — Large frames.** Test valid 64 KiB requests and oversized requests; verify the decoder prevents clients from forcing huge buffer allocations. Distinguish *per-frame* limits from total *in-flight* limits.

**Exercise 9 — File offload.** Write an upload pipeline sending chunks to a bounded executor. Tabulate the owner of each chunk across queued/running/completed/cancelled states. Verify nothing is released before file APIs finish.

**Exercise 10 — Timeouts and lifetimes.** Hold a `retainedDuplicate` in a scheduled task. Cancel the task before the `Runnable` starts and verify the reference is released. Why does `finally` inside the `Runnable` fail to run here?

**Exercise 11 — Total budget.** With 12,000 Channels and explicit assumptions for inbound/outbound/business bytes, compute logical worst-case memory, then add headroom for pooling, TLS, and queues. Identify configurations that could exceed a container limit.

**Exercise 12 — Fragmentation or leak?** Create two workloads: (a) all buffers are released yet the pool retains chunks; (b) several large retained slices are held indefinitely. Compare metrics, lifetimes, and reuse; outline distinct investigation plans.

### Self-Check Questions

1. How do `readableBytes()` and `capacity()` differ?
2. Does `maxCapacity()` limit the server's total direct memory?
3. Why can a `ByteBuf` with `readableBytes()==0` still retain substantial memory?
4. How does internal fragmentation differ from external fragmentation?
5. Distinguish memory retention from leaks and pool caching.
6. Why can `retainedSlice(0, 32)` prevent a multi-MiB backing allocation from being reused?
7. When does `copy()` make more sense than `retainedSlice()`?
8. Does `PooledByteBufAllocatorMetric.usedDirectMemory()` equal the sum of `capacity()` across live buffers?
9. Why might allocator metrics or RSS fail to drop immediately after `release()`?
10. What overhead can `ensureWritable()` incur?
11. Why are `clear()` and `discardReadBytes()` not guarantees of freeing memory?
12. Composite cumulation may avoid copies, yet what costs can it increase?
13. Is limiting frame size enough to bound a Channel's total memory?
14. Does `isWritable()` measure outbound pressure or total direct memory?
15. What memory and latency consequences can arise if a Netty handler calls blocking `FileChannel.write` on the EventLoop?
16. When a task is cancelled before running, who must release the `ByteBuf` retained for it?
17. Why is a 32 B snapshot sometimes better than keeping a 4 MiB parent?
18. Can `EmbeddedChannel` tests replace load tests measuring pooled allocator fragmentation in production?

**Conclusion:** `ByteBuf` capacity, useful data volume, and memory retained by the allocator are **three related yet distinct quantities**. Pooling can reduce allocation overhead while leaving reserved memory; fragmentation lowers memory utilization efficiency; tiny retained slices can extend the lifetime of huge backing allocations. Resilient Netty designs need **framing limits + in-flight byte budgets + reference ownership + backpressure + layer-accurate metrics**, choosing **copy, retain, or streaming** from workload data rather than assuming "zero-copy is always best."

## References

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html)
- [Netty 4.1 API — ByteBufAllocator](https://netty.io/4.1/api/io/netty/buffer/ByteBufAllocator.html)
- [Netty 4.1 API — PooledByteBufAllocator](https://netty.io/4.1/api/io/netty/buffer/PooledByteBufAllocator.html)
- [Netty 4.1 API — PooledByteBufAllocatorMetric](https://netty.io/4.1/api/io/netty/buffer/PooledByteBufAllocatorMetric.html)
- [Netty 4.1 API — CompositeByteBuf](https://netty.io/4.1/api/io/netty/buffer/CompositeByteBuf.html)
- [Netty 4.1 API — ByteToMessageDecoder](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html)
- [Netty 4.1 API — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html)
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
