# ByteBuf-Level Zero-Copy and Its Practical Limitations

**Zero-copy** is an approach to reducing the number of payload copies between memory regions or processing layers. In Netty, `ByteBuf.slice()` can create a view without copying bytes; `CompositeByteBuf` can join a header and payload into a single logical sequence without forcing a copy into one contiguous array; `FileRegion` can leverage OS-assisted file transfer paths. However, **none of these techniques automatically guarantees that the entire path from NIC to application, through TLS, and back to the NIC is zero-copy**.

This lesson belongs to the **Memory Allocation** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module: building asynchronous network clients/servers with Netty, understanding `EventLoop`, `Channel`, pipelines and codecs for TCP/UDP, managing `ByteBuf`/reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the EventLoop. The focus here is **ByteBuf-level zero-copy and its practical limits**, including hidden costs in lifetime, memory retention, and copies that still occur at other layers.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **non-copying payload views**, **gathering I/O**, and **OS `sendfile`-style zero-copy**.
2. Choose among `slice`, `readSlice`, `retainedSlice`, `readRetainedSlice`, `duplicate`, `retainedDuplicate`, and `copy`.
3. Explain why views can share storage while maintaining separate `readerIndex`/`writerIndex` cursors.
4. Use `CompositeByteBuf` to assemble headers/payloads, and understand when ownership transfers to the composite.
5. Understand how `Unpooled.wrappedBuffer` differs from `Unpooled.copiedBuffer` and what happens to wrapped Java arrays.
6. Know why `nioBuffer()` may return a view or a copy, and when `nioBuffers()` is helpful.
7. Write a TCP decoder using `readRetainedSlice` without leaking or prematurely freeing buffers.
8. Analyze limitations introduced by TCP cumulation, allocators, TLS, compression, file transfers, sockets, and slow clients.
9. Write `EmbeddedChannel` tests for framing and `ByteBuf` aliasing/lifetime checks.
10. Evaluate zero-copy via throughput, CPU, GC, direct memory, retained bytes, and p95/p99 instead of merely counting `copy` calls.

**Prerequisites:** Java NIO, `ChannelPipeline`, `ByteToMessageDecoder`, TCP streams, `ByteBuf`, and `refCnt/retain/release`. Examples use Netty 4.x APIs; tests use JUnit 5.

## 2. Three Levels of Zero-Copy That Must Not Be Equated

| Level | Representative API/Technique | Copy Avoided | What Remains Unproven |
| --- | --- | --- | --- |
| **View over existing memory** | `slice`, `duplicate`, `retainedSlice` | No payload copy when creating the view | Bytes may have been copied earlier |
| **Joining multiple regions** | `CompositeByteBuf`, `nioBuffers()` | Avoids always concatenating components into one large buffer | Transports, TLS, or other consumers may still copy |
| **OS-assisted I/O** | Gathering write, `FileRegion`/`sendfile` | May reduce copies/intermediate steps on write | Does not mean the NIC reads directly from `ByteBuf` or all platforms behave identically |

~~~mermaid
flowchart LR
    NIC["Kernel / socket"] --> Transport["Netty transport"]
    Transport --> Cumulation["TCP cumulation"]
    Cumulation --> Frame["retainedSlice<br/>frame view"]
    Frame --> App["Business handler"]
    App --> Composite["CompositeByteBuf<br/>header + payload"]
    Composite --> Write["Transport write"]
    Write --> Network["Kernel / NIC"]
~~~

Arrows in the diagram depict **logical data flow** only. Copies may occur inside transport, cumulation, codecs, TLS, or the kernel. During design reviews, state *"reduced copying when slicing frames out of cumulation"* rather than claiming *"achieved NIC-to-NIC zero-copy"* without proof.

### 2.1. Zero Payload Copy Does Not Mean Zero Object Allocation

`slice()` may allocate a wrapper object with its own indices; `CompositeByteBuf` creates component metadata; `retainedSlice()` manages/transfers ownership. Those operations carry small costs yet still consume allocations and CPU. **Zero-copy payload** is not synonymous with **zero allocation**.

### 2.2. When Copying Can Be Better

Copying is often the better choice when:

- A tiny frame must live long-term while pinning a large pooled parent buffer.
- An async task needs an independent snapshot with simple cancellation/timeout handling.
- The protocol must transform bytes via TLS, compression, charsets, or serialization.
- A consumer only supports a single contiguous memory region.
- A composite has too many tiny components, making lookups and gathering I/O CPU-heavy.
- A single copy simplifies ownership and eliminates use-after-release bugs.

Real benefits must be measured via latency, throughput, memory, and correctness.

## 3. ByteBuf: Readable Region vs. Backing Memory

`ByteBuf` uses two independent indices instead of a single `position`/`limit` like Java NIO `ByteBuffer`:

~~~text
0 <= readerIndex <= writerIndex <= capacity

|---- read bytes ----|---- readable ----|---- writable ----|
0               readerIndex       writerIndex         capacity

readableBytes() = writerIndex - readerIndex
writableBytes() = capacity - writerIndex
~~~

A `ByteBuf` can use a heap array, direct memory, pooled storage, or multiple components. When creating a **derived buffer/view**, the new `ByteBuf` may share **backing memory** while keeping separate indices.

~~~text
Parent ByteBuf:  A B C D E F G
index:           0 1 2 3 4 5 6

slice(2,3):          C D E
view index:          0 1 2

View has its own offset, yet bytes C D E remain on parent's storage.
~~~

Byte mutations through the view can show up in the parent. Conversely, advancing the view's `readerIndex` normally does not advance the parent's index.

## 4. slice and retainedSlice: Same Storage, Different Ownership

### 4.1. `slice(index, length)` Is a Non-Copying View

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

public final class SliceViewDemo {
    public static void main(String[] args) {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDEFG", StandardCharsets.US_ASCII);
        try {
            ByteBuf view = parent.slice(2, 3); // "CDE"
            System.out.println(view.toString(
                StandardCharsets.US_ASCII));

            view.setByte(0, 'X');
            System.out.println(parent.toString(
                StandardCharsets.US_ASCII)); // ABXDEFG

            view.readByte();
            System.out.println(view.readerIndex());   // 1
            System.out.println(parent.readerIndex()); // 0
        } finally {
            parent.release();
        }
    }
}
~~~

`slice` is not a copy. It also typically **does not increment `refCnt` to create independent ownership**. If `parent` is released to 0, accessing `view` afterward is invalid even though you still hold a Java reference to `view`.

### 4.2. `retainedSlice` Adds Ownership

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFG", StandardCharsets.US_ASCII);

// Keep an ownership right for the child view.
ByteBuf child = parent.retainedSlice(2, 3);
parent.release(); // Release original owner.

try {
    System.out.println(child.toString(
        StandardCharsets.US_ASCII)); // CDE
} finally {
    child.release(); // Release child's owner.
}
~~~

`retainedSlice` creates a view without copying payload bytes, while retaining additional ownership so the view can outlive the parent owner releasing its reference. Exactly how `refCnt` is stored across derived buffers can depend on implementation; **the primary contract is that every ownership must be released once**.

### 4.3. Selection Table

| API | Copies Bytes? | Advances Parent `readerIndex`? | New Ownership? |
| --- | --- | --- | --- |
| `slice(index, length)` | No | No | Does not auto-retain |
| `readSlice(length)` | No | Yes | Does not auto-retain |
| `retainedSlice(index, length)` | No | No | Yes |
| `readRetainedSlice(length)` | No | Yes | Yes |
| `duplicate()` | No | No | Does not auto-retain |
| `retainedDuplicate()` | No | No | Yes |
| `copy(index, length)` | **Yes** | No | Independent new buffer |

**Rule:** If the consumer finishes using data while the original owner remains alive, an unretained view may suffice. If handing the frame off to another handler or async task, retention or copying is required per the ownership contract.

## 5. duplicate and copy: Two Ways to Solve Different Problems

`duplicate()` shares bytes with the parent while maintaining separate read/write cursors:

~~~java
ByteBuf a = Unpooled.copiedBuffer(
    "PING", StandardCharsets.US_ASCII);
try {
    ByteBuf b = a.duplicate();
    b.readByte();

    assert a.readerIndex() == 0;
    assert b.readerIndex() == 1;

    b.setByte(0, 'R');
    assert a.getByte(0) == 'R'; // Shared storage.
} finally {
    a.release();
}
~~~

`copy()`, on the other hand, creates a snapshot with independent storage:

~~~java
ByteBuf source = Unpooled.copiedBuffer(
    "PING", StandardCharsets.US_ASCII);
ByteBuf snapshot = source.copy();
try {
    source.setByte(0, 'R'); // Source becomes "RING".
    assert "PING".equals(
        snapshot.toString(StandardCharsets.US_ASCII));
} finally {
    snapshot.release();
    source.release();
}
~~~

### 5.1. Trading Fewer Copies for Tighter Lifetime Coupling

A `duplicate` or `slice` saves memory at creation time, yet is **not independent** of the parent. Across async tasks, cancellations, pooled allocators, or complex ownership graphs, lifetime management overhead can outweigh the cost of copying a small payload.

Conversely, `retainedDuplicate` adds an owner while still sharing storage, so it is not an isolated snapshot. If data must not be mutated by another producer, you need immutability by design or a copy.

## 6. CompositeByteBuf: Logically Joining Header and Payload

Suppose a TCP protocol has the structure `[4-byte big-endian length][payload]`. If header and payload already sit in separate buffers, instead of copying both into a larger buffer, you can construct a `CompositeByteBuf`.

~~~text
header ByteBuf:     [00 00 00 04]
payload ByteBuf:    [P I N G]

CompositeByteBuf:
logical bytes:      [00 00 00 04 | P I N G]

Storage:
  component 0 -> header memory
  component 1 -> payload memory
~~~

### 6.1. Code Joining Two Components

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.CompositeByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

public final class CompositeFrameDemo {
    public static void main(String[] args) {
        ByteBuf header = Unpooled.buffer(4).writeInt(4);
        ByteBuf payload = Unpooled.copiedBuffer(
            "PING", StandardCharsets.US_ASCII);

        CompositeByteBuf frame = Unpooled.compositeBuffer(2);

        // Once addComponents succeeds, composite takes ownership
        // of both header and payload.
        frame.addComponents(true, header, payload);

        try {
            System.out.println(frame.numComponents()); // 2
            System.out.println(frame.readInt());       // 4
            System.out.println(frame.toString(
                frame.readerIndex(), frame.readableBytes(),
                StandardCharsets.US_ASCII));           // PING
        } finally {
            frame.release(); // Releases component ownerships.
        }
    }
}
~~~

The `true` argument updates `writerIndex` for the added components. **Once ownership has transferred successfully to the composite, never release `header` and `payload` separately**; the composite handles releasing them when done. Production code must also clean up if allocation or `addComponents` fails *before* ownership transfers, not only on the demo's happy path.

### 6.2. Is Composite Truly Copy-Free?

**At composite creation time**, Netty manages components via metadata without copying payload bytes. However:

- Consumers may require one contiguous region and force consolidation/copying.
- `getByte(index)` may have to search which component holds `index`, costing more than contiguous indexing.
- TLS or compression generally must produce a new representation.
- Transports may use NIO gathering writes or coalesce due to OS limits.
- Too many tiny components bloat metadata and I/O vector count.

| Criterion | Contiguous ByteBuf | CompositeByteBuf |
| --- | --- | --- |
| Payload storage | Single region | Multiple logical regions |
| Joining existing header/body | May copy | Can avoid copying during assembly |
| Random access | Usually simple | Extra component lookup |
| `nioBuffers()` | Usually fewer buffers | May return multiple buffers |
| Single backing array? | Implementation-dependent | Must not be assumed |
| Lifetime | Release buffer | Release composite and owned components |

**Do not assert composite is always faster**: benchmark with representative payload sizes and fragmentation.

## 7. Unpooled.wrappedBuffer and copiedBuffer

`Unpooled.wrappedBuffer(byte[])` generally creates a `ByteBuf` **sharing the Java array** rather than copying to a new array:

~~~java
byte[] raw = {10, 20, 30};
ByteBuf wrapped = Unpooled.wrappedBuffer(raw);

try {
    raw[1] = 99;
    assert wrapped.getUnsignedByte(1) == 99;

    wrapped.setByte(2, 77);
    assert raw[2] == 77;
} finally {
    wrapped.release();
}
~~~

`Unpooled.copiedBuffer(byte[])` creates an independent buffer; editing the source array afterward does not alter the copied data.

**Important caveat:** Wrapping avoids copying bytes at creation, yet the Java array can still be mutated by code holding `raw`. Once the buffer is handed outbound, if the producer keeps modifying the array without proper synchronization/ownership, outgoing contents can change mid-flight. That is **aliasing**, not a free optimization.

| API | Copies at Call Time? | Characteristic |
| --- | --- | --- |
| `wrappedBuffer(byte[])` | No | Shares source array |
| `copiedBuffer(byte[])` | Yes | Independent snapshot |
| `slice` / `duplicate` | No | Shared-storage view |
| `retainedSlice` | No | Shared storage plus extra ownership |
| `copy` | Yes | New storage |
| `CompositeByteBuf.addComponents` | No payload copy during assembly | Ownership transfers to composite per contract |

## 8. Converting ByteBuf to Java NIO ByteBuffer

Netty provides:

- `nioBuffer()` and `nioBuffer(index, length)` to obtain an NIO `ByteBuffer` for a data range.
- `nioBuffers()` to describe a `ByteBuf` range that may span multiple segments.
- `nioBufferCount()` indicating how many NIO buffers certain access paths require.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.ByteBuffer;

ByteBuf netty = Unpooled.wrappedBuffer(
    new byte[]{1, 2, 3, 4});

try {
    int before = netty.readerIndex();
    ByteBuffer nio = netty.nioBuffer(
        netty.readerIndex(), netty.readableBytes());

    assert (nio.get() & 0xFF) == 1;
    assert netty.readerIndex() == before;
} finally {
    netty.release();
}
~~~

### 8.1. Three Things Never to Assume

1. **`nioBuffer` is not always zero-copy.** For composites or non-contiguous implementations, requesting a single `ByteBuffer` can trigger a copy.
2. `ByteBuffer.position()` and `ByteBuf.readerIndex()` **do not stay synchronized automatically**. Reading the NIO view does not mark bytes consumed on the Netty `ByteBuf`.
3. An NIO view **does not keep the backing `ByteBuf` alive**. If passed to an async library, ensure the `ByteBuf` retains a valid owner throughout usage, or create a snapshot.

An API accepting `ByteBuffer[]` can leverage multiple regions and avoid application-layer merging, yet does not prove the kernel avoids copying.

## 9. Heap, Direct, and Pooled Do Not Guarantee Absolute Zero-Copy

| Type | Property | Limitation |
| --- | --- | --- |
| **Heap `ByteBuf`** | Memory on Java heap, may expose array | Not every heap `ByteBuf` supports `array()` |
| **Direct `ByteBuf`** | Direct/native memory region, helpful for some I/O | Direct does not guarantee NIC zero-copy |
| **Pooled `ByteBuf`** | Reuses memory, reduces allocations | Must `release` properly; pool may retain RAM |
| **Unpooled `ByteBuf`** | Separate allocation/wrap/copy | Not guaranteed cheaper than pooled under heavy load |
| **`CompositeByteBuf`** | One logical sequence over multiple components | Metadata/index overhead, may copy later |

### 9.1. Allocator from Channel

~~~java
ByteBuf buf = ctx.alloc().buffer(1024);
boolean handedOff = false;
try {
    buf.writeInt(42);
    // Only illustrates ownership of the newly allocated outbound buffer.
    ctx.writeAndFlush(buf);
    handedOff = true;
} finally {
    if (!handedOff) {
        buf.release();
    }
}
~~~

This is an illustrative skeleton placed **inside a callback with a valid `ctx`**, not a complete handler; you must still manage inbound `msg` separately. Once outbound receives ownership, do not release the same reference again.

### 9.2. Capacity Expansion Can Copy

A `ByteBuf` can expand `capacity()` up to `maxCapacity()`, yet growing capacity may require larger backing storage and copying. Over-allocating upfront inflates memory footprint; under-allocating and expanding repeatedly increases copy overhead. Composite is one option, not the automatic default.

## 10. TCP Decoder: readRetainedSlice Only Avoids Copying at Output

TCP is a byte stream with no request boundaries. `ByteToMessageDecoder` can cumulate multiple chunks and emit a frame once header + payload are complete.

~~~mermaid
sequenceDiagram
    participant TCP as TCP Socket
    participant Cum as Netty cumulation
    participant Decoder as Frame decoder
    participant Handler as Business handler
    TCP->>Cum: 00 00 (half header)
    Cum->>Decoder: Less than 4 bytes
    Decoder-->>Cum: return, non-blocking
    TCP->>Cum: 00 03 C A T
    Cum->>Decoder: Complete header + payload
    Decoder->>Handler: readRetainedSlice(3) → "CAT"
    Note over Handler: Consume and release,<br/>or forward ownership
~~~

### 10.1. Complete Decoder for Fixed length32 Framing

Wire format: `[4-byte big-endian length][N-byte payload]`, `0 <= N <= 65536`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.List;

public final class RetainedFrameDecoder
        extends ByteToMessageDecoder {

    private static final int MAX_BODY_BYTES = 64 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < Integer.BYTES) {
            return;
        }

        int size = in.getInt(in.readerIndex());
        if (size < 0 || size > MAX_BODY_BYTES) {
            throw new CorruptedFrameException(
                "Invalid frame size: " + size);
        }

        // No overflow because size is already bounded.
        if (in.readableBytes() < Integer.BYTES + size) {
            return;
        }

        in.skipBytes(Integer.BYTES);
        ByteBuf frame = in.readRetainedSlice(size);
        frame.touch("stage=frame-decoded");
        out.add(frame);
    }
}
~~~

**Why not use `readSlice(size)`?** The decoder may release or adjust cumulation after the callback; non-retained output may lose valid backing memory. `readRetainedSlice(size)` creates new ownership so downstream can release once processing finishes.

**This is only zero-copy at frame-view creation.** Earlier TCP data may already have been copied when appended into cumulation.

### 10.2. Two Cumulation Strategies

| Strategy | Model | Trade-off |
| --- | --- | --- |
| `MERGE_CUMULATOR` | Merges new bytes into cumulation | May copy payload as TCP fragments arrive |
| `COMPOSITE_CUMULATOR` | Keeps multiple chunks in a composite | May cut some copies, adds lookup/component overhead |

Netty exposes these strategies on `ByteToMessageDecoder`. Never switch to COMPOSITE solely because of the "zero-copy" name: test on your exact Netty version, transport, allocator, and frame sizes.

### 10.3. Do Not Treat Every Raw ByteBuf as a Frame

~~~java
// Protocol bug: these are just bytes from a single read.
// A TCP request can be split or coalesced.
ByteBuf frame = input.readSlice(input.readableBytes());
ctx.fireChannelRead(frame);
~~~

Use a proper framing decoder or state machine. Zero-copy does not replace checking message boundaries, max frame lengths, and incomplete reads.

## 11. Where Can Copies Still Occur When Using ByteBuf?

| Pipeline Stage | Can Copy Occur? | Reason |
| --- | --- | --- |
| Socket/kernel → transport buffer | Yes | Depends on OS, allocator, native transport |
| TCP fragments → cumulation | Yes | `MERGE` strategy, capacity growth |
| `slice`/`retainedSlice` | No payload copy at view step | Shared storage |
| `CompositeByteBuf` logical sequence | No data copy at assembly step | Transport may consolidate later |
| `ByteBuf.copy()` | **Yes** | Independent snapshot |
| `StringDecoder`/`StringEncoder` | Transforms/allocates | UTF-8 bytes ↔ `String` |
| JSON/Protobuf codecs | Possibly | Deserializes/serializes new representation |
| Compression | Possibly | Payload is transformed |
| TLS `SslHandler` | Usually allocates new output buffer | Plaintext → ciphertext |
| `nioBuffer()` on composite | Possibly | Needs one contiguous NIO region |
| Gathering write | May reduce user-space copies | No guarantee of kernel/NIC zero-copy |

**Intermediate takeaway:** To call part of a pipeline "zero-copy," specify *from where to where*, rather than just pointing at `readRetainedSlice()`.

## 12. Gathering Writes and Transport Limitations

With a composite holding header/payload in two separate regions, Netty can expose the data as multiple NIO `ByteBuffer`s and issue a **gathering write** on supporting transports.

~~~text
header: [H H H H]
body:   [B B B B B B]

NIO buffers: [header view, body view]
        |
        v
gathering write / native transport
        |
        v
kernel socket
~~~

Gathering I/O can avoid **copying manually in Java** to merge the two regions. However:

- There is no guarantee a single `writeAndFlush` becomes a single syscall or single TCP packet.
- There is no guarantee the kernel avoids copying from user space.
- Non-blocking I/O may transfer only part of the data, requiring Netty to continue flushing.
- Operating systems cap `iovec` counts; too many components may be split into batches or coalesced.
- TLS may need to encrypt each record into ciphertext buffers.

**Component count is a performance parameter.** A 2-region large composite behaves very differently from 1,000 tiny components of a few bytes each.

### 12.1. write, flush, and Lifetime

| API / State | Meaning |
| --- | --- |
| `ctx.write(msg)` | Submits message to outbound pipeline, does not force flush |
| `ctx.flush()` | Requests flushing pending writes |
| `ctx.writeAndFlush(msg)` | Writes then flushes from current context |
| `ChannelFuture` | Tracks write operation outcome per Netty contract |
| `Channel.isWritable()` | Signal of outbound write capacity/backpressure |

A successful write **is not** a business-level ACK from the peer. A `ByteBuf` waiting due to a slow-reading client still consumes memory even when created without copying payloads.

## 13. FileRegion and sendfile: OS-Level Zero-Copy

Netty provides `FileRegion` and `DefaultFileRegion` for sending a file range across supporting Channels/transports. Under suitable configurations, the OS can use a **`sendfile`-style transfer**, reducing steps that pull the entire file into user space before writing back to the socket.

~~~text
Sending a file via application buffers:
  file -> read chunk into app buffer -> socket write

Sending a file via OS file-region path (when supported):
  file / kernel-managed pages -> kernel socket send path
~~~

This is a **different** optimization from `ByteBuf.slice()`: `sendfile` targets the file-to-socket path, whereas `slice` only creates a view over in-memory application data.

### 13.1. FileRegion Usage Skeleton

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.DefaultFileRegion;
import io.netty.channel.FileRegion;
import java.nio.channels.FileChannel;

// FileChannel opened and prepared outside the EventLoop,
// with clear file-closing and error-handling policies.
FileChannel file = ...;
long bytes = file.size();

FileRegion region = new DefaultFileRegion(file, 0, bytes);
ChannelFuture transfer = channel.writeAndFlush(region);

// After outbound receives region, do not release the same ownership.
// Manage FileChannel lifetime via transfer outcome,
// cleaning up across success, failure, and Channel close.
~~~

This is an **architectural skeleton**, not a standalone runnable Java class: `file`/`channel` are provided by the app and closing/error handling must be implemented. Never open files or perform blocking filesystem I/O directly on the EventLoop; prepare resources via appropriate offloading/async mechanisms and send via the Channel.

### 13.2. FileRegion Limitations

| Condition | Consequence |
| --- | --- |
| Plaintext TCP + supporting transport | Can leverage file-region/`sendfile` path |
| TCP/TLS through standard `SslHandler` | Cannot default to direct plaintext `sendfile` because encryption is required |
| Compression or byte-level transform needed | Must generally process content in application |
| Platform does not support `FileRegion` | Falls back to chunked reading |
| Very slow-reading client | Needs backpressure/file handle lifetime management |
| Very large file | Send non-blockingly, monitor completion and errors |

With TLS, you typically need an appropriate chunked write mechanism, such as `ChunkedWriteHandler` and a matching input source, so `SslHandler` can process plaintext bytes and encrypt them. `FileRegion` cannot be treated as a universal solution for every file transfer path.

## 14. TLS and Compression: Data Must Be Transformed

TLS encrypts plaintext into ciphertext, while compression transforms payloads into a compressed representation. This is no longer "pointing a view at the same bytes" like `slice`.

~~~mermaid
flowchart LR
    Business["Business reply"] --> Encoder["Message encoder"]
    Encoder --> Plain["Plaintext ByteBuf"]
    Plain --> SSL["SslHandler<br/>Encrypt"]
    SSL --> Cipher["Ciphertext ByteBuf"]
    Cipher --> Socket["Transport"]
~~~

A composite can reduce copies **before** reaching `SslHandler`, yet TLS still has to produce encrypted output data. Never advertise "zero-copy to the NIC" solely from plaintext-side logical components.

TLS also complicates observing `ByteBuf`: inbound ciphertext buffers and outbound/inbound plaintext buffers may be separate resources. `channelActive` also does not confirm TLS handshake completion; use `SslHandler.handshakeFuture()` or related events.

## 15. Hidden Cost: Retained Slice Keeping Parent Storage Alive

A tiny retained view can keep an entire large memory region alive:

~~~text
Parent pooled/direct buffer: 1 MiB
  |
  +--> retainedSlice(16 bytes) -> held by task for 5 minutes
  |
  +--> original owner releases

View still has a valid owner, so the backing storage cannot yet
be reclaimed/reused under the reference-counting lifecycle.
~~~

This is **memory retention**, distinct from a confirmed leak. Actual retained memory depends on the allocator and implementation. If a task needs 16 bytes for several minutes, **copying 16 bytes** can outperform holding a reference to a huge region.

### 15.1. Do Not Forward and Then Release

~~~java
@Override
public void channelRead(
        ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // WRONG: ownership already transferred.
}
~~~

When forwarding, ownership of the reference-counted message passes to the next handler; the preceding handler must not release that same ownership.

### 15.2. SimpleChannelInboundHandler Auto-Releases

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.writeAndFlush(msg.retain());
}
~~~

With `SimpleChannelInboundHandler<ByteBuf>` auto-releasing by default, `retain()` adds an ownership for outbound. Without `retain()`, the buffer may be auto-released after the callback while outbound is still using it.

### 15.3. Async Tasks Need a Cancellation Policy

If an executor task must hold a `ByteBuf` past the callback, you can:

- **Copy bounded data** into a `byte[]` or independent `ByteBuf`.
- Use `retainedSlice`/`retainedDuplicate` while releasing along all success, exception, rejection, timeout, cancellation, shutdown, and Channel close paths.

**Pitfall:** if a queued task is cancelled before executing, `finally` inside the `Runnable` **does not run**. Ownership must be managed at the task lifecycle level, not solely inside `run()`.

## 16. Backpressure Remains Mandatory with Zero-Copy

When clients read slowly, buffers sent using composites or retained views can still queue up outbound. Avoiding copies does not mean avoiding memory consumption.

~~~text
Producer -> encoder -> outbound pending queue -> slow client
    ^                         |
    |                         v
    +---- pause/resume <- Channel.isWritable()
~~~

Required policies:

1. Limit frame sizes and in-flight request counts.
2. Use bounded queues before enqueueing responses/tasks.
3. Monitor `Channel.isWritable()`, `channelWritabilityChanged()`, and `WriteBufferWaterMark`.
4. When unwritable, throttle/pause producers; never busy-spin on the EventLoop.
5. When disabling `AUTO_READ`, ensure a clear path calls `read()` once resuming is allowed.
6. Clean up outstanding retained buffers on timeout, cancellation, or Channel close.
7. Track bytes **held by views**, not just new allocations.

`ByteBuf.isWritable()` describes the *buffer*'s memory room, completely distinct from `Channel.isWritable()` describing the *Channel*'s write readiness.

## 17. Unit Tests: Views, Ownership, Composites, and Framing

`EmbeddedChannel` and JUnit 5 are well suited to verifying correctness deterministically. They **do not prove** the kernel uses zero-copy syscalls.

### 17.1. Testing Aliasing and Lifetime

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ZeroCopyViewTest {

    @Test
    void sliceSharesDataButHasItsOwnReaderIndex() {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDE", StandardCharsets.US_ASCII);
        try {
            ByteBuf view = parent.slice(1, 3); // BCD
            view.setByte(0, 'X');

            assertEquals('X', parent.getUnsignedByte(1));
            view.readByte();
            assertEquals(1, view.readerIndex());
            assertEquals(0, parent.readerIndex());
        } finally {
            parent.release(); // View has no independent ownership.
        }
    }

    @Test
    void retainedSliceOutlivesParentOwner() {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDE", StandardCharsets.US_ASCII);
        ByteBuf child = parent.retainedSlice(1, 3);
        parent.release();

        try {
            assertEquals("BCD",
                child.toString(StandardCharsets.US_ASCII));
            assertTrue(child.refCnt() > 0);
        } finally {
            child.release();
        }
        assertEquals(0, child.refCnt());
    }

    @Test
    void copyIsIndependent() {
        ByteBuf parent = Unpooled.copiedBuffer(
            "ABCDE", StandardCharsets.US_ASCII);
        ByteBuf snapshot = parent.copy(1, 3); // BCD
        try {
            parent.setByte(1, 'Z');
            assertEquals("BCD",
                snapshot.toString(StandardCharsets.US_ASCII));
        } finally {
            snapshot.release();
            parent.release();
        }
    }

    @Test
    void wrappingAnArraySharesItsStorage() {
        byte[] bytes = {1, 2, 3};
        ByteBuf wrapped = Unpooled.wrappedBuffer(bytes);
        try {
            bytes[0] = 9;
            assertEquals(9, wrapped.getUnsignedByte(0));
            wrapped.setByte(2, 7);
            assertEquals(7, bytes[2]);
        } finally {
            wrapped.release();
        }
    }
}
~~~

### 17.2. Testing CompositeByteBuf

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.CompositeByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CompositeFrameTest {

    @Test
    void headerAndPayloadFormOneLogicalFrame() {
        ByteBuf header = Unpooled.buffer(4).writeInt(3);
        ByteBuf payload = Unpooled.copiedBuffer(
            "CAT", StandardCharsets.US_ASCII);

        CompositeByteBuf frame = Unpooled.compositeBuffer(2);
        frame.addComponents(true, header, payload);
        // Composite now owns both components.

        try {
            assertEquals(2, frame.numComponents());
            assertEquals(7, frame.readableBytes());
            assertEquals(3, frame.readInt());
            assertEquals("CAT", frame.toString(
                frame.readerIndex(), frame.readableBytes(),
                StandardCharsets.US_ASCII));
        } finally {
            frame.release();
        }

        assertEquals(0, header.refCnt());
        assertEquals(0, payload.refCnt());
    }
}
~~~

This test verifies the logical frame and ownership-based component release; it **does not** prove copy counts inside socket I/O.

### 17.3. Testing EmbeddedChannel with RetainedFrameDecoder

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RetainedFrameDecoderTest {

    @Test
    void fragmentedInputProducesOneOwnedFrame() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new RetainedFrameDecoder());

        try {
            assertFalse(ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{0, 0})));
            assertNull(ch.readInbound());

            assertFalse(ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{0, 3, 'C'})));
            assertNull(ch.readInbound());

            assertTrue(ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{'A', 'T'})));

            ByteBuf frame = ch.readInbound();
            assertNotNull(frame);
            try {
                assertEquals("CAT",
                    frame.toString(StandardCharsets.US_ASCII));
                assertTrue(frame.refCnt() > 0);
            } finally {
                frame.release(); // Test owns output.
            }
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void twoFramesInOneBufferYieldTwoOutputs() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new RetainedFrameDecoder());
        try {
            ByteBuf input = Unpooled.buffer(16)
                .writeInt(2).writeBytes(new byte[]{'O', 'K'})
                .writeInt(3).writeBytes(new byte[]{'Y', 'E', 'S'});

            assertTrue(ch.writeInbound(input));
            ByteBuf first = ch.readInbound();
            ByteBuf second = ch.readInbound();
            assertNotNull(first);
            assertNotNull(second);

            try {
                assertEquals("OK",
                    first.toString(StandardCharsets.US_ASCII));
                assertEquals("YES",
                    second.toString(StandardCharsets.US_ASCII));
            } finally {
                first.release();
                second.release();
            }
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

In this test:

- `writeInbound` returns `false` while the decoder has not emitted a message into the inbound queue.
- `readRetainedSlice` transfers ownership of the output frame; the test must release buffers retrieved via `readInbound()`.
- The input `ByteBuf` handed to the decoder via `writeInbound` must not be released again by the test.
- `finishAndReleaseAll()` cleans up messages remaining in the queues, not buffers already pulled out by the test.
- The test verifies splitting/coalescing at the API level; it **cannot prove how many TCP packets the kernel sends**.

## 18. Measuring Actual Impact Instead of Just Reading Code

A meaningful measurement plan should include:

1. **Baseline:** identical Netty/JDK/OS, allocator, connection count, payload sizes, and TLS settings.
2. **Profiling:** allocation rate, GC pauses, CPU, direct memory, heap memory, event loop lag, component counts, and pending outbound bytes.
3. **Change one piece:** e.g., switch frame output from `copy()` to `readRetainedSlice()`.
4. **Preserve correctness:** test frame splitting/coalescing, timeouts, cancellations, closes, and `ByteBuf` `refCnt`.
5. **Re-measure:** throughput, p50/p95/p99 latency, CPU, and memory footprint.
6. **Compare trade-offs:** fewer copies paired with higher memory retention or worse p99 signals an unfavorable design trade-off.
7. **State exact scope of conclusions:** e.g., "reduced allocations inside the decoder," not "end-to-end zero-copy."

| Metric | Role |
| --- | --- |
| Allocations/s and GC | Measures copy/object reduction |
| Direct/pooled memory usage | Identifies retained storage and pool footprint |
| Composite component count | Spots fragmentation overhead |
| p95/p99 latency | Measures behavior under heavy load |
| Throughput bytes/s, requests/s | Confirms processing speed |
| EventLoop lag | Spots blocking callbacks/CPU spikes |
| `Channel.isWritable()`, pending outbound bytes | Tracks slow consumers |
| TLS on/off | Checks encryption impact on copy counts |
| Leak warnings and `refCnt` tests | Avoids optimizations introducing memory bugs |

`ADVANCED`/`PARANOID` leak detectors also add overhead; performance benchmarks must use identical instrumentation levels across runs.

## 19. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Slice unreadable after callback | Parent auto-released | Retained view or copy |
| `IllegalReferenceCountException` on echo | Inbound not retained before outbound | `msg.retain()` per ownership |
| Memory grows despite zero copies | Retained slice pins large parent buffer | Small snapshot, bound lifetime |
| Composite reads corrupted data | Separately released component already owned by composite | Release via composite |
| Composite missing data | `writerIndex` not updated | `addComponents(true, ...)` and test |
| CPU climbs from component count | Too many tiny regions | Controlled consolidation |
| Consumer demands contiguous NIO buffer | Multi-region composite | `nioBuffers()` or suitable copy |
| TCP requests split across chunks | Missing framing | Size-bounded decoder |
| TLS raises copy counts | Ciphertext differs from plaintext | Accept transformation, benchmark TLS |
| `FileRegion` fails on TLS path | Transport lacks direct encrypted `sendfile` | Chunked fallback |
| Slow client fills outbound queue | Missing backpressure | Bound queues / pause producers |
| Leak when async task cancelled | Retained owner never released | Cleanup on cancel/shutdown |
| Benchmark shows no gain | Bottleneck in TLS/DB/CPU, not copying | Re-profile time-consuming stages |
| Calling `slice` and claiming OS zero-copy | Conflates levels | Describe exact optimized stage accurately |

## 20. Hands-On Exercises

**Exercise A — Aliasing.** Create a `ByteBuf` holding `"ABCDEFG"`; take `slice(2, 3)` and mutate its first byte. Verify the parent changes too. Use `copy(2, 3)` and prove the snapshot is independent.

**Exercise B — Ownership.** Keep a `retainedSlice`, release the parent, and read the view. Then release the child. Explain why `slice` is usually insufficient when the view outlives the old owner.

**Exercise C — Composite.** Join `[length32][payload]` from two `ByteBuf`s. Verify `numComponents()==2` and wire bytes. Release the composite and confirm both components were released.

**Exercise D — TCP framing.** Feed a header in two pieces and payload in two pieces into `EmbeddedChannel`. Decoder must not emit early. Feed two frames in one `ByteBuf` and verify two properly owned outputs.

**Exercise E — Retention.** A 1 MiB parent buffer has a 16-byte `retainedSlice` used by a five-minute task. Compare the retained view against a 16-byte snapshot across CPU, memory, and cleanup complexity.

**Exercise F — TLS.** Sketch inbound/outbound paths with `SslHandler`. Separate non-copying view steps from encryption steps that must allocate ciphertext. Can you claim end-to-end zero-copy?

**Exercise G — FileRegion.** Compare sending large files via `DefaultFileRegion` vs. streaming chunks under TLS. State OS/transport conditions, resource lifecycle, backpressure, and fallback.

**Exercise H — Benchmarking.** Compare frame encoders using a 2-component composite, a 128-component composite, and copying into a contiguous buffer. Measure allocations, CPU, throughput, and p99 across multiple payload sizes.

**Exercise I — Async ownership.** A worker holds `retainedDuplicate` while the task gets cancelled before running. Design a single-release mechanism covering success, exception, rejection, cancellation, shutdown, and close.

## 21. Zero-Copy Review Checklist

- [ ] Distinguish `ByteBuf` view zero-copy, gathering I/O, and `sendfile`.
- [ ] Never claim end-to-end zero-copy without measurements.
- [ ] Use `slice/duplicate` only while the original owner stays alive.
- [ ] Ensure `retainedSlice/readRetainedSlice` has matching owner and release.
- [ ] Consider `copy` when small snapshots need to live long-term.
- [ ] Verify `CompositeByteBuf` ownership and `writerIndex` handling.
- [ ] Never release individual components after handing them to a composite.
- [ ] Do not assume `nioBuffer()` always returns a non-copying view.
- [ ] Ensure TCP has a decoder handling partial frames and length bounds.
- [ ] Decoders never arbitrarily release cumulation or block EventLoops.
- [ ] Manage pooled/direct memory with `refCnt`.
- [ ] Factor in TLS/compression/charsets when counting copies.
- [ ] Use `FileRegion` only on supporting transport paths with explicit fallback.
- [ ] Enforce bounded outbound queues, backpressure, and timeouts.
- [ ] Clean up async tasks on reject/cancel/shutdown.
- [ ] Test aliasing, framing, and ownership with `EmbeddedChannel`.
- [ ] Benchmark performance on realistic workloads rather than just counting copy calls.

## 22. References

- [Netty ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html) — `slice`, `retainedSlice`, `duplicate`, `copy`, `nioBuffers`.
- [Netty CompositeByteBuf API](https://netty.io/4.1/api/io/netty/buffer/CompositeByteBuf.html) — components, ownership, and `addComponents`.
- [Netty Unpooled API](https://netty.io/4.1/api/io/netty/buffer/Unpooled.html) — `wrappedBuffer`, `copiedBuffer`.
- [Netty ByteBufAllocator API](https://netty.io/4.1/api/io/netty/buffer/ByteBufAllocator.html) — heap/direct/composite allocation.
- [Netty ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — cumulation and decoding.
- [Netty FileRegion API](https://netty.io/4.1/api/io/netty/channel/FileRegion.html) — file transfer path.
- [Netty DefaultFileRegion API](https://netty.io/4.1/api/io/netty/channel/DefaultFileRegion.html) — file region implementation.
- [Netty ChunkedWriteHandler API](https://netty.io/4.1/api/io/netty/handler/stream/ChunkedWriteHandler.html) — chunked streaming.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — pipeline unit testing.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — ownership, retain/release.
- [Java GatheringByteChannel API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/GatheringByteChannel.html) — gathering writes.

**Conclusion:** `ByteBuf`-level zero-copy helps **create views and join multiple data regions without necessarily copying payloads at that step**; it does not guarantee the entire TCP/TLS/socket path is copy-free. `slice`, `retainedSlice`, and `CompositeByteBuf` help when data is large enough and lifetimes are well managed, yet decoders can copy during cumulation, TLS must transform plaintext, transports/OSes impose limits, and slow clients still hold outbound memory. Prioritize correctness, reference counting, backpressure, and benchmarking before concluding an approach is faster. Examples follow Netty 4.x APIs; specialized Content QA and integration testing belong to later workflow steps.
