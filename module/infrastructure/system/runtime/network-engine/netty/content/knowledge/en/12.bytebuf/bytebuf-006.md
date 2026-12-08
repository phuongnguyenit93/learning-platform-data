# Capacity Expansion and Copy Overhead

## 1. A Small Packet Can Force the Server to Allocate and Copy Repeatedly

A Netty TCP gateway receives binary messages with a leading length field. Most messages are a few hundred bytes long, yet occasionally a device sends a payload close to 1 MiB. If the decoder or handler always starts with a 16-byte `ByteBuf` and repeatedly writes more data, the buffer may have to **expand capacity** multiple times. Depending on the buffer type and allocator, expansion may require allocating a larger memory region, moving valid data into the new region, and releasing the old one.

Under high load, this cost is not just a few method calls: it can increase copied byte volume, processing latency, memory pressure, and response-time variance. Conversely, always allocating a 1 MiB buffer up front for every connection leaves large amounts of memory unused when actual payloads are only a few hundred bytes.

The question is not simply "should we allocate huge or tiny?", but rather:

- What do `capacity`, `maxCapacity`, and `writerIndex` constrain?
- What does `ensureWritable(...)` do, and when must storage expand?
- Which operations **copy bytes**, and which merely create a **view** over existing data?
- When optimizing with `slice`, `duplicate`, or `CompositeByteBuf`, who owns the memory?
- How do you stop large inputs from causing memory exhaustion or breaking backpressure?

The lesson **"Capacity Expansion and Copy Overhead"** belongs to the **ByteBuf** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. This knowledge applies when building asynchronous clients/servers, structuring `EventLoop` and `ChannelPipeline`, designing TCP/UDP codecs, managing reference counting, TLS, backpressure, and testing with `EmbeddedChannel`.

**Core principle:** expanding a buffer, copying data, and transferring ownership are three separate things. Optimizing properly requires measuring them separately, understanding each API's limits, and controlling `ByteBuf` lifecycles.

## 2. ByteBuf Is Storage Paired with Two Logical Pointers

Unlike a raw byte array, `ByteBuf` maintains indices and bounds for continuous reading and writing:

- `readerIndex`: start index of unread data.
- `writerIndex`: index immediately after the last written byte.
- `capacity()`: number of bytes the buffer can currently hold.
- `maxCapacity()`: maximum permitted capacity limit.
- `readableBytes()`: readable byte count, equal to `writerIndex - readerIndex`.
- `writableBytes()`: bytes writable **immediately without expanding**, equal to `capacity - writerIndex`.
- `maxWritableBytes()`: upper limit of bytes appendable from `writerIndex` up to `maxCapacity`.

Key invariant:

```text
0 <= readerIndex <= writerIndex <= capacity <= maxCapacity

|<-------- current capacity ---------->|
+----------------+----------------+----+
| read / skipped |   unread       | unwritten |
+----------------+----------------+----+
0          readerIndex       writerIndex capacity
           <--- readableBytes ---><-- writableBytes -->

                           maxCapacity
                               |
                               v
                   can expand further if needed
```

`readerIndex` and `writerIndex` are **logical indices**, not memory addresses. Relative reads such as `readByte()` advance `readerIndex`, while `writeByte()` advances `writerIndex`. Absolute-access methods like `getByte(index)` and `setByte(index, value)` do not move these indices automatically.

Example:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

ByteBuf buf = Unpooled.buffer(8, 64);
try {
    buf.writeBytes(new byte[] {10, 20, 30, 40, 50});

    System.out.println(buf.readerIndex());   // 0
    System.out.println(buf.writerIndex());   // 5
    System.out.println(buf.readableBytes()); // 5
    System.out.println(buf.writableBytes()); // >= 3 if capacity >= 8

    byte first = buf.readByte();              // 10
    System.out.println(buf.readerIndex());   // 1
    System.out.println(buf.readableBytes()); // 4
} finally {
    buf.release();
}
```

With `Unpooled.buffer(8, 64)`, the first argument requests an initial 8-byte capacity and the second caps maximum capacity at 64 bytes. Never mistake `maxCapacity=64` for Netty having already allocated 64 bytes up front.

## 3. Three Ways ByteBuf Changes Capacity

### 3.1. Automatic Expansion on Write

Many `ByteBuf` implementations can expand up to `maxCapacity`. Relative writes such as `writeByte(...)` or `writeBytes(...)` require sufficient writable space; Netty may ensure free space beforehand, meaning it can increase `capacity` if current space is insufficient.

```java
ByteBuf buf = Unpooled.buffer(4, 16);
try {
    int before = buf.capacity();
    buf.writeBytes(new byte[] {1, 2, 3, 4, 5, 6, 7, 8});

    // Do not assume it always doubles or lands on exactly 8 bytes.
    assert buf.capacity() >= 8;
    assert buf.capacity() <= buf.maxCapacity();
    assert buf.capacity() >= before;
    assert buf.writerIndex() == 8;
} finally {
    buf.release();
}
```

**Do not depend on a fixed growth factor.** Netty computes new capacities differently depending on version, allocator, and buffer type. Applications should rely on the contracts `capacity >= requiredBytes` and `capacity <= maxCapacity`, not exact post-expansion values.

### 3.2. Proactively Calling ensureWritable

When preparing to write a large chunk of data, you can call:

```java
buf.ensureWritable(payloadLength);
buf.writeBytes(payload);
```

`ensureWritable(int minWritableBytes)` checks remaining writable space and attempts to grow `capacity` if necessary, within `maxCapacity`. If the request exceeds limits, standard overloads can throw `IndexOutOfBoundsException`. Use this method to declare space needs upfront, **not as a guarantee against all copying**.

```java
ByteBuf buf = Unpooled.buffer(4, 16);
try {
    buf.writeInt(123);
    buf.ensureWritable(8);
    buf.writeLong(456L);

    System.out.println(buf.writerIndex()); // 12
    System.out.println(buf.capacity());    // >= 12, <= 16
} finally {
    buf.release();
}
```

If you subsequently call `writeLong(...)` again, 20 total bytes exceed `maxCapacity=16`. Being expandable does not mean a buffer is unbounded.

### 3.3. Explicitly Setting capacity(int)

`capacity(int newCapacity)` changes the current capacity when the implementation allows it:

```java
ByteBuf buf = Unpooled.buffer(8, 64);
try {
    buf.writeBytes(new byte[] {1, 2, 3, 4});

    buf.capacity(32);
    System.out.println(buf.capacity()); // 32

    // Avoid shrinking eagerly after every single read:
    // buf.capacity(4); // may allocate/copy and truncate data.
} finally {
    buf.release();
}
```

Manual expansion or shrinking can trigger allocation, copying, or index adjustments. When shrinking `capacity` below `writerIndex`, bytes beyond the new bound become inaccessible; reader/writer indices may be clamped to satisfy the invariant.

**Never use `capacity(int)` as an arbitrary way to "clear a buffer".** Distinguish reclaiming memory from resetting indices. Be especially cautious if any `slice`/`duplicate` shares the underlying data.

## 4. How Can Expansion Incur Copy Overhead?

Suppose a buffer holds 8 KiB of data and needs 1 more byte while `writableBytes() == 0`. For an implementation backed by contiguous memory, expansion can proceed as:

```mermaid
flowchart TD
    A["Old capacity is full"]
    B["Compute new capacity <= maxCapacity"]
    C["Find / allocate larger memory region"]
    D["Copy retained bytes into new region"]
    E["Update buffer structure, offsets, and pointers"]
    F["Write new bytes"]
    A --> B --> C --> D --> E --> F
```

**Important costs:**

| Cost | Why it arises | Potential consequence |
| --- | --- | --- |
| Reallocating/selecting memory | Larger capacity needed | Latency, heap/direct memory usage |
| Copying old data | Must preserve valid bytes | Memory bandwidth and CPU usage |
| Touching fresh memory | New region must be accessed | Cache misses, cache pressure |
| Temporarily holding old and new | Moving data in some implementations | Peak memory can exceed final capacity |
| GC or pool management | Old region must be freed/reused | Affects latency and memory accounting |

Not every `ByteBuf` or every resize executes those exact steps. A pooled buffer may reuse allocated blocks, or a composite buffer may append another component instead of copying all bytes. **This is a cost model**, not a fixed algorithmic description for every Netty version.

### 4.1. Why Can Many Small Expansions Be Expensive?

Suppose a 256 KiB frame is written across hundreds of tiny chunks. If the buffer must grow repeatedly and relocate existing data each time, the total bytes copied can be substantially larger than 256 KiB.

```text
Step 1: copy existing data → larger region
Step 2: copy existing data → even larger region
Step 3: ...
By the end: older bytes have been moved multiple times
```

However, allocators rarely grow by just one byte at a time: growth policies reduce the number of resizes. Therefore, do not deduce real-world complexity solely from `writeByte` counts; measure bytes moved, resize counts, and allocation paths under realistic workloads.

### 4.2. Avoiding Over-Allocation Matters Too

If every 200-byte request allocates a 1 MiB buffer:

- Large amounts of reserved memory sit empty of useful data.
- Pools may retain allocated regions for future reuse; memory utilization/footprint must be monitored.
- With thousands of concurrent connections or requests, peak memory can exceed JVM/container budgets.

The usual solution is **bounded size estimation**, allocating close to typical sizes and expanding only when needed; for protocols with known lengths, allocating to the validated length avoids unnecessary resizes.

## 5. maxCapacity and Payload Bounds Against Memory Exhaustion

`maxCapacity` bounds a single buffer; it **does not automatically substitute for protocol limits**. A sender can declare a gigantic length or stream indefinitely without a delimiter to make the decoder buffer unbounded data if the application fails to enforce quotas.

### 5.1. Setting Bounds Per Protocol Contract

Example:

```java
private static final int MAX_PAYLOAD_BYTES = 1024 * 1024;

public static ByteBuf encodeFrame(
        ByteBufAllocator alloc,
        byte[] payload) {

    if (payload == null || payload.length > MAX_PAYLOAD_BYTES) {
        throw new IllegalArgumentException("Invalid payload length");
    }

    int frameSize = Integer.BYTES + payload.length;

    // MAX_PAYLOAD_BYTES checked above, so frameSize cannot overflow.
    ByteBuf out = alloc.buffer(frameSize, frameSize);
    try {
        out.writeInt(payload.length); // 4-byte big-endian length prefix.
        out.writeBytes(payload);      // Copy byte[] into buffer once.
        return out;                   // Caller owns returned ByteBuf.
    } catch (RuntimeException | Error error) {
        out.release();
        throw error;
    }
}
```

The code requires importing `io.netty.buffer.ByteBuf` and `ByteBufAllocator`. This function sizes the buffer to the known frame length, avoiding growing step-by-step from 16 bytes to over 1 MiB.

`frameSize = 4 + payload.length` is safe because `MAX_PAYLOAD_BYTES` caps payload at 1 MiB. For unvalidated payloads, **check for integer overflow before adding**, and never use untrusted length fields to size buffer allocations.

### 5.2. The Decoder Must Also Bound Frames

For a 4-byte length-prefix protocol, you can use:

```java
int maxFrameLength = 4 + MAX_PAYLOAD_BYTES;

ch.pipeline().addLast(
    new LengthFieldBasedFrameDecoder(
        maxFrameLength, // Includes the length field itself.
        0,              // offset of length field.
        4,              // length field is 4 bytes.
        0,              // length adjustment.
        4               // Strip 4-byte prefix from emitted frame.
    )
);
```

Import `io.netty.handler.codec.LengthFieldBasedFrameDecoder`. Bounding in the decoder prevents unbounded inbound accumulation caused by a single oversized frame. Even then, add connection limits, rate limits, timeouts, and quotas for many clients concurrently sending near-limit frames.

If writing a custom decoder, handle partial reads, negative/oversized lengths, EOF, and `ByteBuf` ownership. In most common cases, prefer built-in decoders that already handle cumulation and framing well.

## 6. Once Data Is Read, Can You Reuse the Front of the Buffer?

Suppose a buffer has `capacity=16`, `writerIndex=12`, and `readerIndex=8`. At this point:

- Only 4 unread bytes remain.
- 4 writable bytes remain at the end.
- 8 bytes before `readerIndex` have been logically consumed.

A natural question: can those 8 read bytes be "reclaimed" to write more?

### 6.1. clear() Only Resets Indices

```java
ByteBuf buf = Unpooled.buffer(16);
try {
    buf.writeBytes(new byte[12]);
    int oldCapacity = buf.capacity();

    buf.clear();

    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 0;
    assert buf.capacity() == oldCapacity;
} finally {
    buf.release();
}
```

`clear()` **does not erase physical data, does not release the buffer, and does not necessarily shrink capacity**. It only resets `readerIndex` and `writerIndex`. Old data can remain in memory, so never use `clear()` as a way to wipe sensitive data.

Call `clear()` only when all old bytes are no longer needed. If unread bytes remain, `clear()` destroys logical data boundaries.

### 6.2. discardReadBytes() Compacts Unread Data to the Front

```java
ByteBuf buf = Unpooled.buffer(8, 32);
try {
    buf.writeBytes(new byte[] {1, 2, 3, 4, 5, 6});
    buf.skipBytes(4);       // Read 1,2,3,4.

    buf.discardReadBytes();  // Move bytes 5,6 to the front of read region.
    assert buf.readerIndex() == 0;
    assert buf.writerIndex() == 2;
    assert buf.readUnsignedByte() == 5;
    assert buf.readUnsignedByte() == 6;
} finally {
    buf.release();
}
```

This is a form of **compaction**: the unread portion is kept, and indices are rearranged. For many buffer types, this operation may **shift/copy bytes** within the same memory region; it is not guaranteed to be free.

`discardSomeReadBytes()` can reduce excessive compaction by deciding whether to actually compact according to implementation policy. Never assume this method always compacts or always leaves the buffer untouched.

### 6.3. Avoid Compacting on Every Single Read

Suppose TCP delivers one byte at a time and the handler immediately calls `discardReadBytes()` while an incomplete frame remains. Even though only one new byte arrived, shifting unread data repeatedly moves older bytes over and over.

A better design:

1. Use a framing decoder that accumulates data efficiently.
2. Compact only once a substantial prefix has been consumed or when writable space is genuinely needed.
3. Bound frame size and retained byte counts.
4. Avoid compacting while views/slices over the same memory still require stable contents.

**Warning:** `slice`/`duplicate` share underlying storage. If the parent executes `discardReadBytes()` or mutates content, views can observe different bytes than before. Reference counting guarantees memory lifetime, **not that contents are an immutable snapshot**.

## 7. Which Operations Copy Bytes, and Which Only Create Views?

This is the core reference table when optimizing `ByteBuf`:

| Operation | Copies bytes? | Characteristics / risks |
| --- | --- | --- |
| `writeBytes(byte[])` | **Yes**, transfers bytes from source array into destination buffer | May have to expand destination buffer first |
| `writeBytes(ByteBuf)` | **Yes**, transfers bytes between buffers | Some overloads advance `readerIndex` of source |
| `readBytes(byte[])` | **Yes**, copies data into destination array | Advances `readerIndex` |
| `copy()` / `copy(index, length)` | **Yes**, creates an independent container | Data no longer aliases the source |
| `slice(...)` | Normally **no** | View sharing storage; does not automatically increment reference count |
| `retainedSlice(...)` | Normally **no** | View + extra reference for lifetime management |
| `duplicate()` | Normally **no** | View sharing storage with independent reader/writer indices |
| `retainedDuplicate()` | Normally **no** | Duplicate + extra reference |
| `readSlice(n)` | Normally **no** | Creates view of n bytes and advances source `readerIndex` |
| `readRetainedSlice(n)` | Normally **no** | Like `readSlice`, but retained |
| `CompositeByteBuf.addComponents(...)` | **Not necessarily** copying payload immediately | Joins multiple components; carries own metadata and ownership |
| `capacity(newCapacity)` / expansion | **May** copy/move data | Depends on implementation/allocator and reuse capability |
| `discardReadBytes()` | **May** move bytes | Compaction, not a memory-release command |

"No" on view operations means **not copying content when creating the view under standard semantics**, not an absolute end-to-end zero-copy guarantee across the whole network path. Codecs, TLS, the kernel, and type conversions elsewhere may still copy.

### 7.1. copy: Independent Data, With Memory Cost

```java
ByteBuf original = Unpooled.wrappedBuffer(
    new byte[] {10, 20, 30, 40});

ByteBuf independent = original.copy(1, 2);
try {
    original.setByte(1, 99);

    // Copy contents remain [20,30].
    assert independent.getUnsignedByte(0) == 20;
    assert original.getUnsignedByte(1) == 99;
} finally {
    original.release();
    independent.release();
}
```

`copy` incurs allocation and copy cost, yet fits when you need an **independent snapshot**, especially when source data will be mutated, compacted, or released by another handler.

### 7.2. retainedSlice: Shared Data, Managed Lifetime

```java
ByteBuf source = Unpooled.wrappedBuffer(
    new byte[] {10, 20, 30, 40});

ByteBuf view = source.retainedSlice(1, 2);
try {
    source.setByte(1, 99);

    // View sees the mutation because it shares backing bytes.
    assert view.getUnsignedByte(0) == 99;

    // Retained view holds an additional valid reference.
    assert source.refCnt() >= 2;
} finally {
    source.release(); // Source's ownership.
    view.release();   // retainedSlice's ownership.
}
```

`retainedSlice` is convenient when a handler wants to pass a byte segment downstream without copying. However, the view is **not content-independent**; do not mutate the source and expect the view to remain an immutable copy.

`slice` does not retain like `retainedSlice`. If the source is released before the view finishes being used, operations on the view can fail because the memory is no longer valid. Thus, when transferring ownership across callbacks or async boundaries, `retainedSlice`/`copy` are far clearer than plain `slice`.

## 8. ReaderIndex, WriterIndex, and Views That Can Mislead

A `ByteBuf` view typically has its **own `readerIndex`/`writerIndex`** yet **shares backing storage** with its parent. Distinguish these effects:

```java
ByteBuf src = Unpooled.wrappedBuffer(
    new byte[] {1, 2, 3, 4, 5});
ByteBuf part = src.retainedSlice(1, 3);
try {
    // part sees [2,3,4].
    assert part.readUnsignedByte() == 2;

    // Reading part does not automatically advance src's readerIndex.
    assert src.readerIndex() == 0;

    // Mutating part still affects the shared bytes.
    part.setByte(0, 99);
    assert src.getUnsignedByte(1) == 99;
} finally {
    part.release();
    src.release();
}
```

With `readRetainedSlice(n)`, the source **advances `readerIndex`** by the extracted byte count. This is convenient for decoders, though forgetting it can lose frame boundaries in a state machine.

Never alter `writerIndex` to "invent" valid data in an unwritten region, and never treat `setByte` as if it advances `writerIndex`. Many codec bugs arise from writing bytes via absolute methods and forgetting which portion is actually declared readable.

## 9. CompositeByteBuf: Joining Multiple Fragments Without Copying Everything Up Front

Suppose you need to send a frame consisting of **4 length bytes + payload**. The straightforward way is allocating a new buffer of total size, writing the prefix, and copying the payload into the same region.

In certain situations, Netty lets you combine existing `ByteBuf` instances using `CompositeByteBuf` to expose one logical contiguous byte region across multiple physical components.

```mermaid
flowchart LR
    H["Header ByteBuf<br/>4 bytes"]
    B["Body ByteBuf<br/>n bytes"]
    C["CompositeByteBuf<br/>4+n logical bytes"]
    H --> C
    B --> C
    C --> T["Outbound pipeline / transport"]
```

### 9.1. Code Demonstrating Joining Two Components

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.CompositeByteBuf;

// Runs inside a scope with controlled ownership.
ByteBufAllocator alloc = ctx.alloc();
ByteBuf header = alloc.buffer(4, 4);
ByteBuf payload = alloc.buffer(3, 3);
CompositeByteBuf composite = alloc.compositeBuffer(2);

header.writeInt(3);
payload.writeBytes(new byte[] {7, 8, 9});

// addComponents(true, ...) advances composite's writerIndex.
// Ownership of components transfers to composite upon successful add.
composite.addComponents(true, header, payload);

// From here, DO NOT manually release header or payload separately.
try {
    assert composite.readableBytes() == 7;
    assert composite.getInt(0) == 3;
    assert composite.getUnsignedByte(4) == 7;
} finally {
    composite.release(); // Releases components owned by composite.
}
```

This is a **happy-path snippet explaining ownership**. In production code, handle exceptions at each creation step (`header`/`payload`/`composite`) and when adding components; if ownership transfer fails midway, clean up only components not yet transferred. Never apply a mechanical `finally` releasing all objects after a successful add, or you risk double-release.

If `composite` is sent via `ctx.writeAndFlush(composite)`, ownership transfers onward to the outbound pipeline. In that case, **do not** call `composite.release()` in the producer once Netty accepts ownership; Netty is responsible for releasing the message on write completion or failure.

### 9.2. CompositeByteBuf Is Not "Free"

Joining components can skip one payload copy, in exchange for:

- Maintaining component metadata.
- Arbitrary-offset reads potentially having to locate the component holding a given byte.
- APIs requiring contiguous data potentially triggering **consolidation/copying**.
- Too many components increasing management overhead or complicating gathering I/O.
- Certain transports/codecs/TLS stages requiring transformation into another memory region even if the payload was assembled zero-copy earlier.

Never append tens of thousands of components unboundedly just to avoid copying. Choose a reasonable component limit and measure real load. `CompositeByteBuf` shines when you already have several `ByteBuf` instances to transmit together without allocating a fresh array.

## 10. How Heap, Direct, Pooled, and Unpooled Affect Cost

`ByteBuf` has multiple implementations and allocators, typically along two axes:

- **Heap vs. direct:** storing bytes on the Java heap or in off-heap/direct memory.
- **Pooled vs. unpooled:** reusing pre-allocated regions/buckets vs. allocating individually per request.

| Type / choice | Potential strengths | Costs or limitations |
| --- | --- | --- |
| Heap `ByteBuf` | Convenient Java array access for types with `hasArray()` | May incur copies when I/O paths require direct/native buffers |
| Direct `ByteBuf` | Convenient for some I/O paths and avoids certain intermediate copies | Direct memory management overhead; normally no `array()` |
| Pooled allocator | Can cut repeated allocation costs when workloads reuse sizes | Pool holds memory, adds management overhead, requires footprint monitoring |
| Unpooled buffer | Simple for examples, tests, or light workloads | Frequent allocations can get expensive under heavy load |

**Never conclude "direct is always faster than heap" or "pooled is always better"**. Results depend on read/write ratios, message sizes, transport, TLS, allocator, JVM environment, and hardware.

Inside handlers, the common idiom is using the context's allocator:

```java
ByteBuf out = ctx.alloc().buffer(expectedBytes, maxBytes);
```

Handlers should avoid calling `Unpooled.buffer(...)` for every message: `ctx.alloc()` uses the allocator configured for the Channel, unifying memory allocation across the application.

### 10.1. hasArray Is Not Always True

```java
if (buf.hasArray()) {
    byte[] array = buf.array();
    int offset = buf.arrayOffset() + buf.readerIndex();
    int length = buf.readableBytes();
    // Use [offset, offset + length) within buf's lifetime.
} else {
    // Direct/composite buffers may have no backing array to access.
    byte[] data = new byte[buf.readableBytes()];
    buf.getBytes(buf.readerIndex(), data); // Copy when an array is required.
}
```

Never call `buf.array()` unconditionally. Even when a backing array exists, it can still be **shared mutable memory**; do not keep a reference past buffer reuse or mutation.

`buf.nioBuffer()` can provide a `ByteBuffer` view where supported, though composite or non-contiguous buffers may need conversion/copying. Never assume adapting to Java NIO is zero-copy along every path.

## 11. TCP Cumulation and Decoders: Let Netty Manage Partial Data

TCP is a **byte stream** that does not preserve per-write boundaries. One application frame may span one, many, or part of a `channelRead`. Manually concatenating every fragment by repeatedly allocating new arrays and copying prior bytes easily creates unnecessary copy passes.

```text
Network read #1: [4-byte length][payload bytes 1..20]
Network read #2: [payload bytes 21..100]
Network read #3: [payload bytes 101..N]

Decoder must assemble a complete N-byte logical frame,
with no requirement that "each read is one frame".
```

Netty provides `ByteToMessageDecoder` to handle cumulation, emit messages once complete, and manage much of the buffer complexity. Built-in decoders such as `LengthFieldBasedFrameDecoder` and `LineBasedFrameDecoder` should be preferred whenever they fit.

### 11.1. A Bounded Length-Prefixed Decoder

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.TooLongFrameException;
import java.util.List;

public final class BoundedLengthDecoder extends ByteToMessageDecoder {
    private static final int MAX_PAYLOAD_BYTES = 1024 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {

        if (in.readableBytes() < Integer.BYTES) {
            return; // Insufficient 4 length bytes.
        }

        in.markReaderIndex();
        int length = in.readInt();

        if (length < 0 || length > MAX_PAYLOAD_BYTES) {
            throw new TooLongFrameException(
                "Invalid payload length: " + length);
        }

        if (in.readableBytes() < length) {
            in.resetReaderIndex(); // Frame incomplete, await next read.
            return;
        }

        // Pass downstream a retained view of the payload.
        out.add(in.readRetainedSlice(length));
    }
}
```

Netty accumulates bytes for the decoder and passes messages placed in `out` to subsequent inbound handlers. When `length` is too large, the decoder rejects it instead of allocating an unbounded buffer for a client-declared size.

**Limitation:** this snippet illustrates framing and retention, not comprehensive security/robustness testing; production code must consider error handling, Channel closing, zero-length frames, fragmentation, and timeout bounds. When a built-in `LengthFieldBasedFrameDecoder` fits, it eliminates manual state management.

### 11.2. Cost Relationship Between Cumulation and Retained Slices

A retained slice shares bytes with the cumulation buffer. If consumers hold slices too long, the decoder/allocator may be unable to reuse memory as intended; in some cases, new copies or new cumulation buffers are needed to keep reading. Thus, **zero-copy in one step can increase memory pressure or copying in a later step**.

A crucial design decision is the downstream lifetime of frames:

- If a handler consumes and releases immediately, a retained slice is usually convenient.
- If a payload must stay in a cache or worker queue for a long time, copying a small portion and releasing the cumulation region early may be better.
- If the consumer only needs a few fields, parse them into a small object rather than holding the entire frame.
- Never push decoder `ByteBuf` instances into an unbounded queue and expect the pool to clean them up automatically.

## 12. Reference Counting Determines Memory Retention Cost

Netty's `ByteBuf` generally uses reference counting. Copying, slicing, and forwarding messages across the pipeline require knowing who owns each reference.

### 12.1. New ByteBuf Created by a Handler

```java
ByteBuf out = ctx.alloc().buffer(128, 4096);
try {
    out.writeBytes(new byte[] {1, 2, 3, 4});
    // Process or use within this scope.
} finally {
    out.release();
}
```

When a buffer has **not had ownership transferred** to another component, releasing in `finally` is the right pattern.

### 12.2. ByteBuf Sent Into the Outbound Pipeline

```java
ByteBuf out = ctx.alloc().buffer(4, 4);
out.writeInt(42);

// From here ownership of out transfers to outbound once write
// is accepted. Do not release right after the call.
ctx.writeAndFlush(out)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
```

When following Netty's contract, outbound messages are handled/released by the write path upon completion or failure. **Never release that same reference again** in the caller's callback. If code creates a buffer and hits an error **before calling write**, the caller itself must release it.

### 12.3. SimpleChannelInboundHandler and Retained Views

`SimpleChannelInboundHandler<ByteBuf>` automatically releases accepted messages after `channelRead0` by default. To keep data past the callback, retain a reference or copy:

```java
public final class EchoBytes
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf inbound) {
        // Retain so outbound survives inbound's auto-release.
        ByteBuf response = inbound.retainedDuplicate();
        ctx.writeAndFlush(response)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
```

If you pass `inbound.duplicate()` or `inbound.slice(...)` without retaining to outbound, the callback may auto-release the original buffer before outbound finishes. Conversely, retaining without releasing keeps memory pinned.

**Rule:** a view and its parent can share memory; reference counts govern lifetime, while business logic must manage content, indices, write permissions, and multi-threaded access.

## 13. Backpressure: Capacity Is Not the Whole Memory Story

Even if each buffer has `maxCapacity=1 MiB`, a server with 10,000 connections holding multiple buffers each can still run out of memory. Moreover, after writing, payloads can pile up in outbound queues because clients read slowly.

```mermaid
flowchart LR
    I["Inbound frames<br/>maxFrameLength"]
    A["Handler / async queue<br/>per-connection quota"]
    O["Netty outbound writes<br/>pending bytes"]
    K["Kernel send buffer"]
    C["Slow-reading client"]
    I --> A --> O --> K --> C
```

Netty provides `Channel.isWritable()`, `channelWritabilityChanged(...)`, and `WRITE_BUFFER_WATER_MARK` for applications to observe backpressure state. Yet a writable Channel **does not** mean writing arbitrarily many bytes is safe; watermarks are advisory signals that can flip after a producer sends more.

Example configuring pending write limits:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

The classes belong to `io.netty.channel`. The 32/64 KiB values are illustrative; choose based on frame size, throughput, latency, memory, and real traffic patterns.

Distinguish budget layers:

| Layer | Controls |
| --- | --- |
| Single frame | `maxFrameLength`, payload validation |
| Single `ByteBuf` | `capacity` / `maxCapacity` |
| Single Channel | Pending frame count, byte quota, write-buffer watermarks |
| Application | Total connections, total memory, queue/executor capacity |
| JVM/container | Heap, direct memory, cgroup/OS limits |
| Peer and network | Client read speed, TCP/UDP behavior, timeouts |

**Never solve backpressure by raising `maxCapacity`.** That only lets a single buffer grow larger without making the client read any faster. When a peer is slow, throttle producers, batch with bounds, return errors, or close connections per policy.

## 14. How TLS, UDP, and FileRegion Affect Copying

### 14.1. TLS Changes the Byte Processing Path

With `SslHandler`, application data must be encrypted into TLS records. Assembling a `CompositeByteBuf` or creating a `retainedSlice` at the application layer **does not guarantee end-to-end zero-copy**, because encryption may need to read, transform, and write bytes into another memory region.

Choosing pooled/direct allocators and batching can help performance in some workloads, though it must be benchmarked with the exact TLS provider, cipher suite, message size, and transport.

### 14.2. UDP Preserves Datagram Boundaries

Netty's `DatagramPacket` holds a payload `ByteBuf` and address metadata. Sending a packet via `writeAndFlush` still requires managing buffer ownership. UDP has no byte-stream boundary ambiguity like TCP, yet oversized payloads can be rejected, fragmented at the IP layer, or hurt network reliability; never grow capacity indiscriminately just to push huge datagrams.

### 14.3. File Transfers and Kernel-Level Zero-Copy

Netty provides `FileRegion`, such as `DefaultFileRegion`, for certain cases of transferring file contents over a socket without passing everything through a Java heap `byte[]`. However, this optimization depends on OS/transport support and generally **does not apply directly when application-layer TLS encryption is required**.

Never say "Netty always sends files zero-copy": identify the actual file path, transport, TLS setup, codecs, and real-world compatibility.

## 15. Testing with JUnit 5 and EmbeddedChannel

The tests below primarily verify **`ByteBuf` contracts and ownership**, not fixed copy counts of internal allocation algorithms. To evaluate actual latency or copying, use profiling and benchmarks in a suitable environment.

### 15.1. Capacity Expands Without Exceeding maxCapacity

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ByteBufGrowthTest {
    @Test
    void growsWithinMaximumAndRejectsOversizedWrite() {
        ByteBuf buf = Unpooled.buffer(4, 16);
        try {
            buf.writeBytes(new byte[12]);

            assertTrue(buf.capacity() >= 12);
            assertTrue(buf.capacity() <= 16);
            assertEquals(12, buf.writerIndex());
            assertEquals(12, buf.readableBytes());

            // 12 written bytes + 5 new bytes > maxCapacity 16.
            assertThrows(IndexOutOfBoundsException.class,
                () -> buf.writeBytes(new byte[5]));

            assertEquals(12, buf.writerIndex());
        } finally {
            buf.release();
        }
    }

    @Test
    void clearResetsIndicesWithoutFreeingCapacity() {
        ByteBuf buf = Unpooled.buffer(8, 32);
        try {
            buf.writeBytes(new byte[10]);
            int before = buf.capacity();

            buf.clear();

            assertEquals(0, buf.readerIndex());
            assertEquals(0, buf.writerIndex());
            assertEquals(before, buf.capacity());
        } finally {
            buf.release();
        }
    }
}
```

Do not assert that capacity equals exactly 12 or 16 after expansion. Assert API contract guarantees rather than tying tests to one Netty version's growth algorithm.

### 15.2. View and Copy Differ in Content Independence

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ByteBufViewTest {
    @Test
    void retainedSliceSharesBytesButCopyIsIndependent() {
        ByteBuf root = Unpooled.wrappedBuffer(
            new byte[] {10, 20, 30, 40});
        ByteBuf view = root.retainedSlice(1, 2);
        ByteBuf copy = root.copy(1, 2);

        try {
            root.setByte(1, 99);

            assertEquals(99, view.getUnsignedByte(0));
            assertEquals(20, copy.getUnsignedByte(0));
            assertEquals(2, root.refCnt());
            assertEquals(0, root.readerIndex());
        } finally {
            root.release();
            view.release();
            copy.release();
        }
    }
}
```

This test demonstrates **aliasing** of a zero-copy view vs. independent memory of a copy. It does not measure bytes copied by the allocator in other internal optimizations.

### 15.3. EmbeddedChannel Testing Framing Across Multiple Chunks

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class LengthFrameTest {
    @Test
    void waitsForCompleteFrameBeforePublishingPayload() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                1024, 0, 4, 0, 4)
        );

        try {
            ByteBuf first = Unpooled.buffer();
            first.writeInt(5);
            first.writeBytes(new byte[] {1, 2});

            // EmbeddedChannel takes ownership of first.
            assertFalse(ch.writeInbound(first));
            assertNull(ch.readInbound());

            ByteBuf second = Unpooled.wrappedBuffer(
                new byte[] {3, 4, 5});
            assertTrue(ch.writeInbound(second));

            ByteBuf payload = ch.readInbound();
            try {
                assertNotNull(payload);
                assertEquals(5, payload.readableBytes());
                for (int expected = 1; expected <= 5; expected++) {
                    assertEquals(expected, payload.readUnsignedByte());
                }
                assertNull(ch.readInbound());
            } finally {
                if (payload != null) {
                    payload.release();
                }
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

The test verifies that the 5-byte frame is emitted **only after all required bytes arrive**. It does not prove the kernel will split TCP into the exact two reads used in the test; split data is injected manually to simulate the scenario the decoder must handle.

### 15.4. Recommended Test Matrix

| Scenario | Expectation |
| --- | --- |
| Writing past `capacity` but under `maxCapacity` | Expands as needed, preserves valid data |
| Writing past `maxCapacity` | Clean rejection without corrupting indices per contract |
| `clear()` after reading | Resets reader/writer indices; capacity does not necessarily shrink |
| `discardReadBytes()` after consuming prefix | Unread bytes preserved in exact order |
| `slice`/`retainedSlice` | Shares bytes; retained reference has proper lifetime |
| `copy` | Mutating source leaves copy unchanged |
| `CompositeByteBuf` | Logical content correct; components released per ownership |
| Partial TCP frame across multiple inbound chunks | Decoder emits payload only once frame is complete |
| Frame with over-limit length | Decoder rejects without allocating arbitrary-length buffer |
| Channel closes while outbound is pending | Buffers released per ownership; future completes appropriately |
| Slow-reading client | Queue does not grow unboundedly; backpressure/quotas apply |
| TLS pipeline | Correct output despite additional encryption transforms/copies |

## 16. How to Measure Performance and Copy Overhead?

A good benchmark measures the **real-world impact of buffer choices**, not merely comparing the single-call timing of `slice()` vs. `copy()`.

Metrics to consider:

| Metric | What to observe |
| --- | --- |
| Throughput | Messages/bytes processed per second |
| Latency p50/p95/p99 | Tail-latency variance during expansion/compaction or allocation |
| Allocation rate | Newly allocated heap/direct bytes per second |
| Heap/direct memory footprint | Memory retained by allocators and application |
| GC pauses | Impact of heap allocation and object churn |
| Pending outbound bytes | Data waiting for client reads, not just `ByteBuf` capacity |
| EventLoop lag | Whether handlers stay occupied too long copying or GC'ing |
| Composite component count | Whether metadata/gathering I/O overhead grows unreasonable |
| Buffer leak warnings | Whether retained views are released on time |

For microbenchmarks, use JMH with warm-ups, varied allocation configurations, and realistic payload sizes. For end-to-end Netty applications, run load tests over real TCP/UDP/TLS paths and avoid letting loggers or test harnesses introduce greater bias than the cost being measured.

### Cases to Compare

1. `alloc.buffer(16, limit)` expanding repeatedly vs. pre-allocating near known payload sizes.
2. `copy(index, length)` vs. `retainedSlice(index, length)` when downstream consumes immediately.
3. Long-lived `retainedSlice` vs. small `copy` followed by early cumulation release.
4. Joining header + payload in one contiguous buffer vs. `CompositeByteBuf`.
5. Pooled/direct vs. alternative allocator configurations on the same Netty version and transport.
6. With TLS vs. without TLS; with backpressure vs. without backpressure.

**Never publish a fixed speedup factor** without measuring the actual workload. Fewer copies at step A does not always make the overall system faster; holding views too long or managing many components also carries costs.

## 17. Common Design Mistakes

**Mistake 1 — Caring only about `capacity`, forgetting `maxCapacity`.** Decoders can expand buffers on malicious input. Enforce protocol frame limits and per-connection quotas.

**Mistake 2 — Writing byte-by-byte into a tiny buffer and concluding every `writeByte` is slow.** Most cost may come from repeated expansions; use size estimation and measure properly.

**Mistake 3 — Allocating 1 MiB for every 200-byte request.** Wastes memory footprint; size buffers according to payload distributions and acceptable limits.

**Mistake 4 — Calling `clear` to "free" or erase sensitive data.** `clear` only changes indices; it neither releases memory nor zeroes bytes.

**Mistake 5 — Calling `discardReadBytes` on every read.** Can cause frequent data movement; design an appropriate compaction policy.

**Mistake 6 — Believing `slice` is an independent copy.** Slices share bytes; mutating/compacting the source changes what the view observes.

**Mistake 7 — Using a regular `slice` when the parent is about to be released.** The view can touch invalid memory; use `retainedSlice`/`copy` with clear ownership.

**Mistake 8 — Retaining without releasing.** Pooled/direct memory remains pinned, leading to leaks and OOM even when Java heap looks fine.

**Mistake 9 — Releasing the same `ByteBuf` after handing it to outbound.** Causes double-release or `IllegalReferenceCountException`.

**Mistake 10 — Appending too many components to `CompositeByteBuf`.** Metadata, lookup, and consolidation costs can outweigh copy avoidance.

**Mistake 11 — Thinking direct `ByteBuf` always has `array()` and every NIO conversion is zero-copy.** Check `hasArray()`, `nioBufferCount()`, and actual processing paths.

**Mistake 12 — Thinking Netty `flush` means the peer received the data.** The write future is local completion, not a business ACK; copies and outbound queues do not provide application-level reliability.

**Mistake 13 — Optimizing copies while ignoring TLS.** Encryption can require additional transforms; measure on the actual TLS-enabled pipeline.

**Mistake 14 — Holding payloads too long in unbounded async queues.** Retained buffers prevent early memory reuse; enforce timeouts, quotas, cancellation, and releases.

## 18. Self-Check Questions

1. How do `capacity()`, `maxCapacity()`, and `writableBytes()` differ?
2. Why does `writerIndex == capacity` not necessarily mean no more bytes can be written?
3. What does `ensureWritable(1024)` do when a buffer has only 128 writable bytes left? Does it guarantee a single allocation or a specific final capacity?
4. A decoder knows a payload is 200 KiB. Why can allocating to the validated length cost less than expanding from 16 bytes?
5. Why does `clear()` neither release memory nor erase physical data in a `ByteBuf`?
6. When can `discardReadBytes()` trigger a copy? Why should it not be called continuously?
7. How do `copy()` and `retainedSlice()` differ in aliasing, memory, and reference counting?
8. Why does a retained slice not automatically guarantee an "immutable data snapshot"?
9. What effect does `readRetainedSlice(n)` have on the source's `readerIndex`?
10. How can `CompositeByteBuf` reduce copying, and why must component count still be bounded?
11. Why is `ctx.alloc()` usually preferred over calling `Unpooled.buffer()` arbitrarily inside handlers?
12. When should you use heap `ByteBuf` vs. direct `ByteBuf`? Should you claim one is always faster?
13. How must a `SimpleChannelInboundHandler<ByteBuf>` handle reference counts to echo an inbound message asynchronously?
14. When a client reads slowly, why does increasing `maxCapacity` not replace backpressure?
15. Why can enabling TLS still introduce additional copies along an application-layer "zero-copy" path?
16. What can `EmbeddedChannel` verify about fragmented frames, and what still requires real TCP load testing?
17. Why is a 1 MiB limit **per buffer** insufficient to protect a server with many thousands of connections?
18. When deciding between `retainedSlice` and `copy`, how must the lifetime of decoder cumulation be factored in?

**Hands-on exercise:** Build an encoder for a length-prefixed protocol with a 1 MiB limit, comparing `buffer(16, max)` followed by incremental writes against `buffer(frameSize, frameSize)` for known frame lengths. Write JUnit tests for capacity bounds, `clear`, `discardReadBytes`, `copy`, and `retainedSlice`. Use `EmbeddedChannel` to feed one frame across two `writeInbound` calls; verify the decoder emits the message only when sufficient bytes arrive and releases the `ByteBuf` afterward. Finally, run benchmarks with and without TLS against a slow-reading client, monitoring pool usage, direct memory, pending writes, and p99 latency before choosing optimizations.

## 19. Key Takeaways

**Expanding `ByteBuf` capacity may require memory allocation and data copying; avoid both excessive small expansions and huge over-allocation up front.** `capacity` is current capacity, `maxCapacity` is the ceiling, and `readerIndex`/`writerIndex` define only the logical data regions. `ensureWritable` and write methods can expand capacity within bounds; `clear` does not release memory; `discardReadBytes` may move data. `copy` produces independent contents, while `slice`/`duplicate`/`retainedSlice` share storage and demand proper lifetime management; `CompositeByteBuf` reduces certain copies but is not free. When deploying in Netty, always combine frame limits, `ByteBuf` reference counting, backpressure, pipeline/codecs, and TLS, and measure on real workloads before settling on an optimization strategy.
