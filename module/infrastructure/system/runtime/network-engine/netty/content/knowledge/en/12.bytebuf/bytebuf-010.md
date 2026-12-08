# copy and Independently Copied Data

> **Chapter:** ByteBuf  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients and servers with Netty, understanding `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; managing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the `EventLoop`.

A Netty handler can receive a `ByteBuf` and then pass the data to an asynchronous task, write a response, or retain it for later processing. The catch is that **the original buffer does not necessarily remain alive after the callback returns**. With `SimpleChannelInboundHandler<ByteBuf>` by default, Netty automatically releases the input reference after `channelRead0`. With `slice()` or `duplicate()`, data can still **share the same memory** as the original buffer; if another party modifies bytes, the view observes the change too.

`ByteBuf.copy()` solves a specific problem: **it creates a buffer holding a copy of the data in independent storage**, decoupling the copy from byte mutations and memory releases on the source. In exchange, copying must allocate and copy bytes, and the copy **has its own lifecycle and reference count to manage**. Do not blindly replace every `slice()` or `retain()` with `copy()` without understanding the trade-offs.

This lesson focuses on the independence of **byte contents, ownership, and lifecycle**, copy variants, easily confused APIs, cross-thread handoffs, and Netty 4.x examples and tests.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how `ByteBuf.copy()` and `copy(index, length)` copy data.
2. Distinguish an **independent copy** from a **shared-memory view** created by `slice()`, `duplicate()`, `retainedSlice()`, or `retainedDuplicate()`.
3. Predict how `readerIndex` and `writerIndex` determine the copied data region.
4. Understand why mutating the source does not alter the copy, mutating the copy does not alter the source, and releasing the source does not invalidate a valid copy.
5. Manage the reference count of each `ByteBuf` after copying, forwarding, writing outbound, or passing to a worker thread.
6. Choose among `copy()`, `getBytes(...)` into a new array, `readBytes(...)`, and zero-copy views in real scenarios.
7. Write code resilient against use-after-release, double release, leaks, and excessive memory retention when async queues back up.
8. Implement a Netty 4.x TCP server replying with a `copy()` of framed payloads.
9. Test content independence, indices, and `refCnt` with JUnit/`EmbeddedChannel`, and understand the limits of simulated tests.
10. Evaluate copy overhead, pooling, direct memory, TLS, and backpressure by workload rather than assuming "fewer copies is always better".

## 2. What Is ByteBuf and Why Does Ownership Matter?

`ByteBuf` is Netty's byte-management abstraction, potentially backed by heap or direct memory and allocated by an allocator/pool. A typical `ByteBuf` has:

- **Byte storage region**: not guaranteed to be a directly accessible Java array.
- **`capacity()`**: current maximum addressable capacity.
- **`readerIndex()`**: next read position for sequential read methods.
- **`writerIndex()`**: end of data considered written.
- **`readableBytes() = writerIndex() - readerIndex()`**: number of bytes currently ready to read.
- **Reference counting**: many `ByteBuf` implementations maintain `refCnt()` to determine when memory can be freed or returned to the pool.

```text
capacity = 12
+------------------------------------------------+
| byte 0 | byte 1 | byte 2 | byte 3 | ... | byte 11 |
+------------------------------------------------+
         ^ readerIndex=1            ^ writerIndex=8
         └──── readable bytes: [1, 8) ──────────┘
```

Per Netty's contract, readable data spans **`[readerIndex, writerIndex)`**, while absolute-index methods enforce their own bounds. Not every byte within `capacity()` belongs to a received message.

### Ownership Is Not "Who Created the ByteBuf?"

When a handler receives a message:

- If it **only inspects and calls `ctx.fireChannelRead(msg)`**, it forwards usage rights to the next handler; it must not also release it.
- If it **consumes** the `ByteBuf` without forwarding, it normally must release when finished, unless a base handler auto-releases.
- If it **passes to a worker** or holds past the callback, it must retain long-lived access: either an independent copy or a reference properly retained per contract.
- If it **creates an outbound `ByteBuf` and hands it off** via `ctx.writeAndFlush`, Netty takes over ownership along the write path; do not call `release()` again after a successful handoff.

Copying does not exempt you from any of the rules above; it simply creates **a new data-owning entity**.

If a handler must consume a message that may implement `ReferenceCounted`, `ReferenceCountUtil.release(msg)` safely releases per message type. Use it only while the handler **still owns** the message; never release after calling `ctx.fireChannelRead(msg)` or handing off outbound.

## 3. `copy()`: Copying Bytes into Independent Memory

Two core APIs:

```java
ByteBuf snapshot = source.copy();
ByteBuf region = source.copy(index, length);
```

Semantics:

- `copy()` copies the **currently readable data region**, i.e., from `source.readerIndex()` up to (excluding) `source.writerIndex()`.
- `copy(index, length)` copies the **exact region specified by absolute indices**, independent of the current `readerIndex` aside from valid bounds checks.
- The result has **independent byte contents** from the source; mutating bytes on one side never affects the other.
- The copy has its own buffer lifecycle; releasing the source does not release the copy, and vice versa.
- `copy()` is not a sequential `readBytes(...)` operation: it **does not advance `source`'s `readerIndex`**.
- On typical non-empty buffers, the new copy starts with `readerIndex = 0` and `writerIndex = length copied`. Do not assume internal allocator/pool implementation details, especially for zero-length buffers; rely on data semantics.

```mermaid
flowchart LR
    S["Source ByteBuf<br/>reader=2, writer=7<br/>memory region A"] -->|"copy()"| C["Copied ByteBuf<br/>reader=0, writer=5<br/>memory region B"]
    S -. "no shared bytes" .- C
```

### Example: Mutating Source After Copy

```java
ByteBuf original = Unpooled.copiedBuffer(
    "HELLO", StandardCharsets.US_ASCII);
ByteBuf copied = original.copy();

try {
    original.setByte(0, 'X');
    copied.setByte(1, 'Y');

    // original = "XELLO"
    // copied   = "HYLLO"
} finally {
    original.release();
    copied.release();
}
```

Required imports: `io.netty.buffer.ByteBuf`, `io.netty.buffer.Unpooled`, `java.nio.charset.StandardCharsets`.

In the example, `setByte` modifies the byte at the specified index **without moving `readerIndex`/`writerIndex`**. The diverging contents prove the copy shares no observable data storage.

**Key point:** "independent copy" means **copying contents at a point in time**, not automatically tracking source updates like a view and not copy-on-write linkage.

## 4. Independent Copy vs. Shared-Data slice/duplicate

Methods with similar names behave fundamentally differently:

| API | Copies bytes to independent space? | Shares content with source? | Read/write indices | Ownership relationship |
| --- | --- | --- | --- | --- |
| `copy()` | **Yes** | **No** | Copy buffer has its own indices, typically starting at 0 / copied length | Independent copy lifecycle |
| `copy(index,length)` | **Yes** | **No** | Copied region becomes its own buffer | Independent copy lifecycle |
| `slice(index,length)` | No | **Yes** | View of selected region, independent indices | Usually shares reference count with source; must keep source alive |
| `duplicate()` | No | **Yes** | View with independent indices initialized from source | Usually shares source lifecycle/`refCnt` |
| `retainedSlice(...)` | No | **Yes** | View of region | Retains reference to extend memory lifetime; does not create independent data |
| `retainedDuplicate()` | No | **Yes** | View with independent indices | Retains reference; still shares bytes |
| `asReadOnly()` | No | **Yes** | View forbidding writes through that view | Not a data snapshot |
| `nioBuffer()` | Not guaranteed to copy | May share backing memory | `ByteBuffer` with separate indices | Does not turn data into an independently owned copy |

**Technical note:** Derived/pooled buffers may wrap reference counts differently across implementations. Still, `slice/duplicate/retainedSlice/retainedDuplicate` **share physical data** and lack `copy`'s byte independence. Retaining keeps memory alive, **it does not stop another party from mutating bytes**.

### When Should You Use `slice`?

A frame has a header and a payload. You only want to process the payload immediately inside the callback without keeping it afterward; a view avoids copying. If a downstream handler keeps the view past the callback, memory must stay alive via proper retain/ownership rules.

### When Should You Use `copy`?

You need a stable snapshot to:

- Hand off to a worker for processing after the inbound handler returns;
- Keep an inspected payload to compare against later arrivals;
- Prevent the source creator/owner from mutating bytes while you process;
- Reuse data after the source buffer is released/returned to a pool;
- Extract a small slice of bytes from a huge buffer to avoid keeping the entire large allocation alive.

`copy` does not prevent multiple workers from **mutating the copy itself concurrently**; sharing a copy across threads still requires immutable usage or synchronization.

## 5. Experimenting with the Difference Between Copy and View

Run the following code to observe the distinction directly:

```java
ByteBuf original = Unpooled.copiedBuffer(
    "ABC", StandardCharsets.US_ASCII);
ByteBuf view = original.slice(0, 3);
ByteBuf snapshot = original.copy();

try {
    original.setByte(0, 'X');

    // view sees modifications to the original memory.
    assertEquals((int) 'X', (int) view.getUnsignedByte(0));

    // snapshot retains data from the time of copy.
    assertEquals((int) 'A', snapshot.getUnsignedByte(0));

    original.setByte(1, 'Y');
    assertEquals((int) 'Y', (int) view.getUnsignedByte(1));
    assertEquals((int) 'B', snapshot.getUnsignedByte(1));
} finally {
    // Unretained view: DO NOT release separately after original.
    original.release();
    snapshot.release();
}
```

`assertEquals` here is a JUnit assertion. `view` is an **unretained** slice. Releasing `original` first and still using `view` makes `view` invalid. Never call `view.release()` separately in this example, because the same underlying reference count would be decremented twice.

### Does `retainedSlice` Turn Into a Copy?

No. Consider:

```java
ByteBuf retainedView = original.retainedSlice(0, 3);
```

It actively retains lifetime for the shared data region, yet:

- Mutating `original` while both remain valid still makes `retainedView` observe the new bytes.
- Mutating `retainedView` can affect the source's bytes.
- You must release the **retained reference** per ownership.
- Retaining does **not** solve concurrent mutation.

If changes must not be observed, choose `copy` or copy into an immutable array/object.

## 6. How Does `copy()` Depend on readerIndex and writerIndex?

This is the most important practical distinction when programming protocol decoders.

```java
ByteBuf original = Unpooled.copiedBuffer(
    "HEADpayload", StandardCharsets.US_ASCII);

original.readerIndex(4);
// original.readableBytes() == 7; readable region is "payload".

ByteBuf readableCopy = original.copy();
ByteBuf headerCopy = original.copy(0, 4);

try {
    assertEquals("payload",
        readableCopy.toString(StandardCharsets.US_ASCII));
    assertEquals("HEAD",
        headerCopy.toString(StandardCharsets.US_ASCII));

    assertEquals(4, original.readerIndex());
    assertEquals(0, readableCopy.readerIndex());
    assertEquals(7, readableCopy.writerIndex());

    // copy(index,length) does not shift readerIndex.
    assertEquals(4, original.readerIndex());
} finally {
    original.release();
    readableCopy.release();
    headerCopy.release();
}
```

`readableCopy` only copies bytes from index 4 through 10. `headerCopy` copies indices 0–3 even though the header sits before `original`'s `readerIndex`; that range remains valid while the buffer is alive and has not been discarded/compacted.

**Never assume `copy()` copies the entire `capacity()`.** When `capacity` exceeds `writerIndex`, unwritten bytes do not belong to the readable message. To copy a specific range, call `copy(index, length)` and enforce valid boundaries per protocol.

### Copy Does Not Move Source Indices

A decoder can call `copy()` to capture an analysis snapshot while continuing to process `source` as before. Conversely, `readBytes(length)` is a sequential read API that **advances the source's `readerIndex`**. Confusing the two can make a parser skip fields or decode twice.

## 7. Easily Confused Data-Copy APIs

| API | Creates independent data? | Affects source `readerIndex` | Result / ownership |
| --- | --- | --- | --- |
| `source.copy()` | Yes | No | A new `ByteBuf` requiring release |
| `source.copy(index,len)` | Yes | No | A new `ByteBuf` for the exact region |
| `source.readBytes(length)` | Yes, with a newly allocated destination buffer | **Yes**, advances by `length` | Returns a new `ByteBuf` requiring release |
| `source.getBytes(index, byte[])` | Yes, if target array is dedicated and unshared | No | Data in `byte[]`, GC-managed |
| `source.readBytes(byte[])` | Yes, copies into target array | **Yes** | Array managed by application |
| `source.slice(index,len)` | No | Does not alter source index | Shared-data view |
| `source.readSlice(length)` | No | **Yes** | Shared-data view, not auto-retained |
| `source.readRetainedSlice(length)` | No | **Yes** | Retained view; recipient must release ownership |
| `source.duplicate()` | No | Does not alter source index | View with independent indices |
| `source.retainedDuplicate()` | No | Does not alter source index | Retained view, yet still shares bytes |

### Extracting an Independent Byte Array

```java
byte[] snapshot = new byte[source.readableBytes()];
source.getBytes(source.readerIndex(), snapshot);
```

This pattern is very useful when handing data to standard Java libraries, storing in DTOs/objects, or letting the **Netty `ByteBuf` be released early**. There is no new `ByteBuf` to `release()`; the `snapshot` array is reclaimed by the JVM once unreachable.

However, `byte[]` is still **mutable**. If shared across threads, never let one thread mutate it while another reads. To achieve API-level immutability, encapsulate it without leaking mutable references, or use controlled value objects/snapshots.

### `ByteBuffer` Is Not Always a Copy

`source.nioBuffer(...)` can return a `java.nio.ByteBuffer` viewing the same storage. Never send it out past a callback thinking the memory is now independent. To make a copy, explicitly allocate and copy bytes, or call `ByteBuf.copy()` and convert per appropriate ownership.

### Avoid Unchecked `array()` Calls

Not every `ByteBuf` has a Java backing array; direct buffers usually have `hasArray() == false`. Even when an array exists, `array()` may return a shared backing array, **not a copy**. To produce independent data, `getBytes` into a fresh array is far easier to verify.

## 8. Copy and Reference Counting: Two Separate Lifecycles

Suppose input is a `ByteBuf` with `refCnt == 1`. Calling `copy()` produces a second `ByteBuf`; afterward there are **two objects with independent data lifecycles**:

```text
Source ByteBuf ── backing memory A ── source refCnt
       │
       └── copy()
               │
               ▼
Copied ByteBuf ── backing memory B ── copy refCnt
```

For normal non-empty buffers, both typically start at `refCnt() == 1`. Releasing `source` leaves `copied` readable while unreleased. Releasing `copied` does not affect `source`.

```java
ByteBuf source = Unpooled.copiedBuffer(
    "NETTY", StandardCharsets.US_ASCII);
ByteBuf copied = source.copy();

source.release();

try {
    // source is no longer valid; do not access source contents.
    assertEquals("NETTY",
        copied.toString(StandardCharsets.US_ASCII));
} finally {
    copied.release();
}
```

Never test "whether a released buffer still holds old bytes" by reading it: that is use-after-release, its behavior is invalid, and it can throw `IllegalReferenceCountException`.

### Copy Is Not Retain

- `retain()` **increases the hold on existing memory**, without copying data.
- `copy()` **creates dedicated data**, without extending the original memory's lifetime.
- `retainedDuplicate()`/`retainedSlice()` still share data with the source, despite holding a reference.
- After `copy()`, if the source is no longer needed, the source must still be released by its original owner. Copying does not auto-release the source.

### Auto-Release in SimpleChannelInboundHandler

`SimpleChannelInboundHandler<ByteBuf>` auto-releases accepted input after `channelRead0` completes by default. Thus:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf snapshot = msg.copy();

    try {
        inspect(snapshot);
    } finally {
        snapshot.release(); // Copy is owned by the current handler.
    }

    // Do not release msg again: base handler auto-releases it.
}
```

This snippet assumes `inspect` is application-defined and does not keep `snapshot` past the call. If the handler **hands `snapshot` off to Netty outbound or a worker**, it must not release on the same path as if it still owned it (see next section).

## 9. Why Is Copy Especially Useful When Offloading Work to Another Thread?

One EventLoop serves many Channels; avoid running blocking JDBC, slow file I/O, or long heavy CPU work on I/O callbacks. The standard solution is offloading jobs to another executor and posting results back to the EventLoop afterward.

### Classic Bug: Holding an Inbound ByteBuf Without Retaining or Copying

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    businessExecutor.execute(() -> process(msg)); // WRONG.
    // channelRead0 returns: msg may be auto-released.
}
```

The worker may run only after `msg` has already been released. With pooled direct buffers, the memory block may even have been recycled for another connection's data. This bug surfaces under high load and may not reproduce in trivial tests.

### Safer: Copy and Transfer Ownership to the Worker

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    final ByteBuf snapshot = msg.copy();

    try {
        businessExecutor.execute(() -> {
            try {
                process(snapshot);
            } finally {
                snapshot.release(); // Worker owns snapshot after submit.
            }
        });
    } catch (RejectedExecutionException rejected) {
        // Submit failed: worker never received ownership.
        snapshot.release();
        ctx.close(); // Illustrative overload policy.
    }

    // Original msg is auto-released by SimpleChannelInboundHandler.
}
```

The snippet assumes `businessExecutor` is a bounded executor and `process` is defined and **does not retain `snapshot` after returning**. If `process` throws, `finally` still releases the copy. If the executor rejects the task, the caller thread releases the copy immediately. If the executor shuts down and drops **accepted-but-unstarted** tasks, the system still needs a cleanup policy for snapshots sitting in the queue; simply calling `shutdownNow()` and ignoring returned `Runnable`s will leak memory.

### Copying Does Not Make a ByteBuf Automatically Thread-Safe

If worker A and worker B hold **the same snapshot** and both mutate bytes, a data race still occurs. Copy independence only isolates from the **source buffer** and views not sharing storage with the copy. Options:

- Give each worker its own copy if independent byte mutations are truly needed.
- Have only one worker own the snapshot, transferring ownership cleanly via a queue.
- Convert into an immutable DTO or contractually read-only `byte[]`; avoid sharing mutable references.
- Use `retain` on a shared read-only buffer when aliasing is acceptable and lifetime is properly managed.

## 10. Small Snapshot from a Large Buffer: Memory Retention Trade-Offs

Suppose a decoder receives a large 1 MiB buffer, from which you only need a 32-byte header for auditing or passing to a worker.

```java
ByteBuf smallView = bigBuffer.retainedSlice(headerOffset, 32);
ByteBuf smallCopy = bigBuffer.copy(headerOffset, 32);
```

Both represent 32 bytes, yet differ in memory ownership:

- **`retainedSlice`** can keep `bigBuffer`'s large backing allocation alive until the view is released. No bytes are copied and view creation is cheap; suitable when lifetimes are short and buffer size is not an issue.
- **`copy`** allocates a small new 32-byte region, allowing the source's large backing storage to be released on its own lifecycle. It pays a 32-byte copy cost, yet avoids pinning a large allocation.
- With pooled/direct allocators, memory can remain inside pool chunks after release; "the source can be released" **does not mean** the OS immediately gets all memory back, nor does it mean sensitive bytes are wiped.

### Why Does Copying Not Always Reduce Peak Total Memory Early?

If a queue holds 100,000 snapshots of 4 KiB each, total snapshot memory is still huge even though sources were released early. You need **bounds on queued jobs/bytes**, timeouts, and cancellation handling. Copying only changes ownership shape; it does not create backpressure by itself.

### Quick Selection Rules

| Scenario | Usually sensible choice |
| --- | --- |
| Parse frame synchronously inside callback | Use current buffer; avoid copying if unnecessary |
| Split header/body for immediate processing | `slice`/`readSlice` with explicit ownership |
| Send a 16-byte snapshot to a slow worker | `copy(index, 16)` or an independent `byte[]` |
| Retain a small record from a huge buffer | `copy` to avoid pinning large backing memory |
| Pass large read-only payload with controlled lifetime | Retain / retained view may be faster, provided no concurrent mutation occurs |
| Need to mutate payload without changing source data | `copy` |
| Need to call a library accepting `byte[]` | Create a separate array via `getBytes` |
| Message already converted to an immutable DTO | Pass the DTO; avoid pointless `ByteBuf` copies |

## 11. Netty 4.x TCP Example: Echoing With a ByteBuf Copy

The server below uses a **4-byte big-endian length-prefix** protocol. Each inbound frame has a length header and payload. `LengthFieldBasedFrameDecoder` extracts frames, after which `CopyEchoHandler` creates a `copy()` of the payload and writes the copy outbound. `LengthFieldPrepender` prepends a fresh header for the response.

The example does not offload to a thread pool because echoing is non-blocking; the goal is to demonstrate that **inbound `source` is auto-released while the outbound copy stays valid**.

### 11.1. Protocol Convention

```text
Client request:
+-------------------------+----------------------------+
| 4-byte payload length BE| N bytes arbitrary payload  |
+-------------------------+----------------------------+

Server response:
+-------------------------+----------------------------+
| 4-byte payload length BE| Exact copy of payload      |
+-------------------------+----------------------------+
```

The payload is **arbitrary bytes**, not required to be UTF-8. If the client sends `00 00 00 04 50 49 4E 47`, the server returns those exact eight bytes. Header length counts **bytes**, not Java `String.length()`.

### 11.2. Complete Server Code

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

public final class CopyEchoServer {
    private static final int MAX_PAYLOAD_BYTES = 8192;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installChildPipeline(ch.pipeline());
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Copy echo TCP server on port 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // Each child owns a stateful frame decoder.
    static void installChildPipeline(ChannelPipeline p) {
        p.addLast("frameDecoder",
                 new LengthFieldBasedFrameDecoder(
                     MAX_PAYLOAD_BYTES + 4,
                     0,  // lengthFieldOffset
                     4,  // lengthFieldLength
                     0,  // lengthAdjustment
                     4)) // initialBytesToStrip
         .addLast("lengthPrefixEncoder",
                 new LengthFieldPrepender(4))
         .addLast("echo", new CopyEchoHandler());
    }

    static final class CopyEchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf frame) {
            // Allocate a buffer owning independent data.
            // The copy is currently owned by the handler.
            ByteBuf independentCopy = frame.copy();

            // Hand off copy to outbound pipeline.
            // DO NOT release independentCopy after write handoff.
            ctx.writeAndFlush(independentCopy)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            // Original frame is auto-released by SimpleChannelInboundHandler
            // when channelRead0 returns. Copy remains alive in outbound.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Demo: close child on frame/transport error.
            System.err.println("Client failed: " + cause);
            ctx.close();
        }
    }
}
```

### 11.3. Why Must LengthFieldPrepender Be Placed Before EchoHandler?

Inbound flows from **HEAD → TAIL**:

```text
TCP transport bytes → LengthFieldBasedFrameDecoder → CopyEchoHandler
```

Outbound initiated by `CopyEchoHandler` calling `ctx.writeAndFlush(ByteBuf)` starts **before the current context** and travels backward toward HEAD:

```text
CopyEchoHandler
       ↓ ctx.writeAndFlush(independentCopy)
LengthFieldPrepender(4)
       ↓ prefix + payload
TCP transport
```

If the encoder were placed after `CopyEchoHandler`, `ctx.writeAndFlush` would bypass it. That mistake causes responses to lack headers even though the handler copied the payload properly.

### 11.4. What Gets Released?

- Input `frame` was handed by the framing decoder to `SimpleChannelInboundHandler<ByteBuf>`.
- When `channelRead0` ends, the base handler auto-releases input `frame` per contract.
- `independentCopy` has unaliased contents from `frame`; when the handler calls `ctx.writeAndFlush`, ownership of the copy transfers to Netty outbound.
- The handler **does not** call `independentCopy.release()` after `writeAndFlush`.
- If a test reads a `ByteBuf` from `EmbeddedChannel`'s outbound queue, **the test** must release that buffer after checking it.

This echo server copies every payload, incurring O(N) cost per message. In a throughput-optimized echo server, you might forward/retain inbound properly instead of copying, provided you measure and understand decoder/outbound interactions.

## 12. EmbeddedChannel: Testing That Copy Survives Source Release

`EmbeddedChannel` runs the exact decoder/handler/encoder logic in memory without real TCP sockets. The test below uses `CopyEchoServer`'s pipeline configuration and a fragmented payload.

### 12.1. Full Pipeline Test with Fragmented Payload

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class CopyEchoServerTest {
    @Test
    void sourceCanBeReleasedWhileOutboundCopyStaysValid() {
        EmbeddedChannel ch = new EmbeddedChannel();
        CopyEchoServer.installChildPipeline(ch.pipeline());

        try {
            // First two header bytes: frame incomplete.
            ByteBuf part1 = Unpooled.wrappedBuffer(
                new byte[] {0, 0});
            ch.writeInbound(part1);
            assertNull(ch.readOutbound());

            // Remainder: length = 4 and payload "PING".
            ByteBuf part2 = Unpooled.wrappedBuffer(
                new byte[] {0, 4, 'P', 'I', 'N', 'G'});
            ch.writeInbound(part2);

            ByteBuf reply = ch.readOutbound();
            try {
                assertNotNull(reply);
                assertEquals(4, reply.readInt());
                assertEquals("PING",
                    reply.toString(StandardCharsets.UTF_8));
            } finally {
                if (reply != null) {
                    reply.release();
                }
            }

            // Business handler consumed the inbound message.
            assertNull(ch.readInbound());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

The test proves that after the input frame passes through decoder/handler and is released per contract, the response copy remains safely in the outbound queue for the test to read and inspect. The test does **not** prove the kernel sent TCP packets or verify memory pool reclamation timing.

### 12.2. Unit Test: Copy Does Not Alias Content or refCnt

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ByteBufCopyIndependenceTest {
    @Test
    void copiedBufferSurvivesSourceRelease() {
        ByteBuf source = Unpooled.copiedBuffer(
            "ABC", StandardCharsets.US_ASCII);
        ByteBuf copied = source.copy();

        try {
            assertEquals(1, source.refCnt());
            assertEquals(1, copied.refCnt());

            source.setByte(0, 'X');
            assertEquals("XBC",
                source.toString(StandardCharsets.US_ASCII));
            assertEquals("ABC",
                copied.toString(StandardCharsets.US_ASCII));

            copied.setByte(1, 'Y');
            assertEquals("AYC",
                copied.toString(StandardCharsets.US_ASCII));
            assertEquals("XBC",
                source.toString(StandardCharsets.US_ASCII));

            source.release();

            assertEquals(0, source.refCnt());
            assertEquals(1, copied.refCnt());
            assertEquals("AYC",
                copied.toString(StandardCharsets.US_ASCII));
        } finally {
            if (source.refCnt() > 0) {
                source.release();
            }
            if (copied.refCnt() > 0) {
                copied.release();
            }
        }
    }

    @Test
    void copyUsesReadableRegionAndDoesNotMoveReaderIndex() {
        ByteBuf source = Unpooled.copiedBuffer(
            "HEADbody", StandardCharsets.US_ASCII);
        source.readerIndex(4);

        ByteBuf readable = source.copy();
        ByteBuf header = source.copy(0, 4);

        try {
            assertEquals(4, source.readerIndex());
            assertEquals("body",
                readable.toString(StandardCharsets.US_ASCII));
            assertEquals("HEAD",
                header.toString(StandardCharsets.US_ASCII));
            assertEquals(0, readable.readerIndex());
            assertEquals(4, readable.writerIndex());
        } finally {
            header.release();
            readable.release();
            source.release();
        }
    }
}
```

Note: checking `refCnt` after release in tests only verifies lifecycle; **never access the data of a released buffer**. Each copy must be released separately because it is independent of the source.

### 12.3. Test Comparing slice and copy

```java
@Test
void sliceSharesBytesButCopyDoesNot() {
    ByteBuf original = Unpooled.copiedBuffer(
        "HELLO", StandardCharsets.US_ASCII);
    ByteBuf view = original.slice(0, 5);
    ByteBuf copy = original.copy();

    try {
        original.setByte(0, 'Z');
        assertEquals((int) 'Z', (int) view.getUnsignedByte(0));
        assertEquals((int) 'H', (int) copy.getUnsignedByte(0));
    } finally {
        // view is not retained; do not release view separately.
        original.release();
        copy.release();
    }
}
```

This is a standalone test method; place it in a test class with the appropriate JUnit/Netty imports. It does not prove every pooled derived buffer type shares identical `refCnt` numbers, but it does prove **content aliasing** of `slice` vs. **content independence** of `copy`.

### 12.4. When Do Tests Require Real TCP Sockets?

`EmbeddedChannel` does not faithfully simulate:

- NIO selector/epoll/kqueue and callback timing across multiple EventLoops;
- Kernel send/receive buffers, packetization, and partial writes;
- Interactions among slow consumers, backpressure, and pending writes;
- TLS handshakes, encryption/decryption, and extra copy steps;
- GC/pool/NUMA behavior under high load.

Therefore, add integration tests with real TCP servers/clients, binary and Unicode payloads, fragmented client sends, slow-reading clients, many concurrent connections, and shutdowns while writes are pending.

## 13. Full Ownership Offload Pattern: snapshot → worker → EventLoop

For CPU-intensive work or blocking I/O, the safe handling pattern is **copying input before the callback ends**, handing copy ownership to the worker, releasing the copy inside the worker, and **posting an independent result** back to the EventLoop. Below is a class ready to plug into a pipeline configured with framing and a length encoder.

Use a bounded-queue `ThreadPoolExecutor` to avoid keeping unbounded snapshots. Example task: the worker sums unsigned byte values of a frame and replies with `SUM:<number>` as a length-prefixed UTF-8 payload.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;

public final class AsyncSnapshotSumHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private final ThreadPoolExecutor workers;

    public AsyncSnapshotSumHandler(ThreadPoolExecutor workers) {
        this.workers = workers;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                ByteBuf frame) {
        // Inbound frame is auto-released after callback.
        ByteBuf snapshot = frame.copy();

        try {
            workers.execute(() -> {
                final long sum;
                try {
                    long accumulator = 0;
                    int start = snapshot.readerIndex();
                    int len = snapshot.readableBytes();

                    for (int i = 0; i < len; i++) {
                        accumulator +=
                            snapshot.getUnsignedByte(start + i);
                    }
                    sum = accumulator;
                } finally {
                    // Worker finished using the copied memory.
                    snapshot.release();
                }

                // String result uses no reference counting.
                final String response = "SUM:" + sum;
                try {
                    ctx.executor().execute(() -> {
                        if (!ctx.channel().isActive()) {
                            return;
                        }

                        ByteBuf bytes = Unpooled.copiedBuffer(
                            response, StandardCharsets.UTF_8);

                        // LengthFieldPrepender must precede this handler
                        // in the child pipeline.
                        ctx.writeAndFlush(bytes).addListener(
                            ChannelFutureListener.CLOSE_ON_FAILURE);
                    });
                } catch (RejectedExecutionException stopping) {
                    // EventLoop may be shutting down.
                    // Snapshot already released; String left to GC.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            // Not enqueued => worker never received ownership.
            snapshot.release();
            ctx.close(); // Example overload policy.
        }
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx,
                                Throwable cause) {
        ctx.close();
    }
}
```

**Intentional limitations of the example:**

- Initialize a **bounded** `ThreadPoolExecutor` and pass it into the constructor when adding the handler to child pipelines; never use an unbounded-queue executor.
- This demonstrates `ByteBuf.copy()` in a worker; using a `ByteBuf` just to sum bytes is not mandatory. An independent `byte[]` via `getBytes` can be simpler when the worker does not need Netty APIs.
- If worker logic throws during computation, `finally` still releases `snapshot`, yet the example **does not implement an error response for failed jobs**; production applications need explicit completion/error policies and metrics.
- If `shutdownNow()` returns unstarted `Runnable`s, you must **cancel and release every snapshot held by those tasks**, or design worker tasks with idempotent cleanup. Never drop queued tasks silently and leak direct memory.
- Job completed after Channel closed before reply: the callback checks `isActive()`; `snapshot` is already released and `response` `String` is managed by GC.
- If the EventLoop rejects completion due to shutdown, avoid allocating the outbound `ByteBuf` before entering the callback; this prevents rejection paths from holding unhanded buffers.
- Response ordering is not guaranteed when multiple workers finish out of request order. Protocols requiring ordering need request IDs, serialized queues, or bounded reordering.
- If the executor rejects due to a full queue, closing the Channel is merely a demo policy. Production systems may return an overload error, pause reads, enforce timeouts, or throttle producers per contract.

### Thread Ownership Still Matters

`copy()` guarantees independent bytes, but **does not make handler state thread-safe**. The worker here only reads `snapshot` and computes the sum. It never mutates mutable `Channel`/session state; checking active state and writing the response happen on `ctx.executor()`.

For handlers with a custom `EventExecutorGroup`, `ctx.executor()` may differ from `channel.eventLoop()`. Dispatch state updates to the executor that actually owns the callback/state rather than assuming any `EventLoopGroup.next()` will do.

## 14. Choosing Copy by Buffer Type and Allocator

Netty commonly uses a `ByteBufAllocator` such as `PooledByteBufAllocator` to manage memory, capable of allocating heap or direct buffers. Example:

```java
ByteBuf direct = ctx.alloc().directBuffer(1024);
ByteBuf heap = ctx.alloc().heapBuffer(1024);
```

`ctx` is assumed inside a Netty handler. Both buffers must be released if code still owns them without handing them off. `copy()` returns a new `ByteBuf` per the implementation/allocator semantics; **never assume the copy's heap/direct or pooled/unpooled kind always follows a fixed rule across all sources and versions**. If memory kind is a strict technical requirement, verify `isDirect()` and allocate explicitly via the appropriate allocator before copying bytes.

### Why Can Copy Cost More Than a View?

Copying usually involves:

1. Allocating another buffer or obtaining a free block from the pool.
2. Reading the bytes to copy.
3. Writing the bytes into the destination region.
4. Managing a new reference count and metadata.
5. Releasing the copy at the appropriate time afterward.

For a payload of size N, copying content scales as O(N). A `slice`/`duplicate` avoids copying payload bytes and usually only creates view metadata; however, it couples backing-storage lifetime to shared data.

### Direct Memory and Copying

A copy can avoid pinning a large backing allocation, yet it also adds pressure to direct memory / pooled allocators. Failing to release properly causes direct memory growth and can trigger `OutOfDirectMemoryError` or other allocation failures, even while Java heap looks healthy.

Never conclude "using direct `ByteBuf` gives zero-copy" across the whole system. TLS, compression, serialization, JNI, or heap/direct conversions can introduce other copies. `copy()` explicitly performs a **memory copy**, distinct from zero-copy techniques aimed at reducing copies.

## 15. Performance: Measuring When Copying Makes Sense

The practical question is not whether "copy is fast or slow" in the abstract, but **whether content/lifetime independence is needed**, and if so, where to copy.

| Workload | May fit best with | What to measure |
| --- | --- | --- |
| Synchronous short request parsing | No copy; read frame directly | CPU/allocations and EventLoop latency |
| Auditing a 32-byte header off-thread | `copy(index, 32)` or small array | Allocation cost, queue memory |
| Sending large files/streams | Controlled retained views/transfers when appropriate | Memory retention, throughput, TLS |
| Worker needs to read 4 KiB payload post-callback | `copy()` or fresh array | Throughput, CPU, GC/direct mem |
| Worker mutates payload independently of socket buffer | `copy()` | Correctness, copy cost |
| Many workers reading the same large payload | Read-only retain or immutable snapshot per ownership | Contention, memory hold time, cancellation |
| Slow connection, large outbound queue | Backpressure first, then copy optimization | Pending bytes, p99, max memory |

### Controlled Benchmarking

1. Build representative payloads: 64 B, 1 KiB, 8 KiB, 64 KiB; specify heap/direct and pooled/unpooled.
2. Measure at least two semantically sound policies: `copy` and `retainedSlice` when shared read-only is allowed; never compare two options that are **not equivalently safe** as direct substitutes.
3. Observe throughput, p95/p99 latency, user/system CPU, allocations, direct memory, GC, queue depth, and `refCnt` errors.
4. Measure both with fast workers and slow workers: **source lifetime** can dominate total memory footprint more than copy cost.
5. Hold Channel count, rate, frame size, TLS, and allocator settings constant; run multiple iterations after warm-up.
6. Ensure tests close Channels, release buffers, and never leak; a fast benchmark with broken ownership is not an optimization.

### Never Conclude From Copy Count Alone

An application that trims copies from 2 to 1 per message yet pins a 1 MiB buffer in a queue for several seconds can consume far more memory than copying a 32-byte snapshot and releasing the source early. Conversely, copying every 1 MiB payload just to read a checksum wastes memory bandwidth and CPU unnecessarily. Decide based on **size, retention duration, and immutability needs**.

## 16. TLS, UDP, and Data Safety

### TLS on a TCP Pipeline

If the child pipeline includes `SslHandler`, encrypted TCP data is decrypted into plaintext `ByteBuf` instances before passing to application decoders. Copying plaintext to pass to a worker produces an independent snapshot, yet **that snapshot contains real sensitive data**.

- Limit what you copy; avoid copying tokens/passwords unnecessarily.
- Never dump entire copied `ByteBuf` payloads into logs.
- After release, pooled memory can be reused; **release does not equate to secure zeroization**.
- TLS record boundaries do not match application message boundaries. Still use framing when required by the protocol.
- An application-layer copy does not eliminate TLS encryption/decryption cost or secure plaintext sitting in caches/audit queues.

### UDP and DatagramPacket

UDP delivers bounded datagrams, typically as a `DatagramPacket` holding a `ByteBuf` content plus sender/recipient addresses. To keep the payload after an inbound handler returns:

```java
ByteBuf independentPayload = packet.content().copy();
```

`packet` here is the `io.netty.channel.socket.DatagramPacket` received by the handler; `copy()` applies only to the **content bytes**, without copying address/timestamp metadata or creating a new `DatagramPacket`. Save needed sender/recipient metadata separately.

`DatagramPacket` is reference-counted through its content; if the handler releases the packet after copying, `independentPayload` still holds its data, yet must be released later by its owner. UDP has no TCP receive-window flow control; queues failing to drain quickly can cause packet drops.

### A Data Snapshot Does Not Guarantee Business Integrity

An independent copy protects against **unintended mutation via buffer aliasing**, yet does not:

- Validate or authenticate incoming data;
- Provide checksums or signatures;
- Guarantee thread safety if multiple threads mutate the copy itself;
- Guarantee a response reached the client;
- Encrypt data residing in RAM or queues.

Sensitive data requires dedicated retention and erasure policies beyond `ByteBuf.release()` semantics.

## 17. Backpressure: Copying Does Not Bound Pending Data

Suppose each request has an 8 KiB payload and each is `copy()`'d into a worker queue. With 10,000 queued jobs, the snapshots alone occupy roughly **80,000 KiB (~78 MiB)**, before counting allocator overhead, objects, executor overhead, and other queues. This is only nominal payload math, not actual measured memory.

```mermaid
flowchart LR
    K["TCP receive buffer"] --> D["Netty framing decoder"]
    D --> C["copy() snapshot"]
    C --> Q["Bounded worker queue"]
    Q --> W["Worker processes + releases"]
    W --> E["EventLoop response"]
    E --> O["Outbound buffer / slow peer"]
```

You need at minimum:

- Frame bounds (`LengthFieldBasedFrameDecoder` or equivalent).
- Per-Channel / per-user / server-wide in-flight work limits.
- Bounded `ThreadPoolExecutor`/business queues or bounded async pipelines.
- Explicit **snapshot cleanup** on reject/timeout/cancel branches.
- `AUTO_READ=false` or pause/resume policies when downstream runs out of capacity, without assuming one `read()` produces only one request.
- Monitoring `Channel.isWritable()` and `WRITE_BUFFER_WATER_MARK` for outbound; this signal is separate from business queue capacity.
- Never keeping `ByteBuf` instances indefinitely inside stalled tasks after client disconnect.

### Two Kinds of Leaks to Distinguish

**Reference-count leak:** A snapshot is never released after nobody needs it, preventing memory from returning to the allocator on time.

**Valid yet excessive retention:** Snapshots remain properly owned inside a queue, yet the queue grows huge. Leak detectors may report zero warnings because reference counts are valid; the system can still run out of memory.

Both must be monitored. Simply fixing `release()` calls does not fix excessive queue retention.

## 18. Common Mistakes

| Mistake | Why is it wrong? | Fix |
| --- | --- | --- |
| Thinking `slice()` is a copy | `slice` shares bytes with source | Use `copy()` when an independent snapshot is needed |
| Thinking `retainedSlice()` is a snapshot | Retain preserves lifetime, not data isolation | Distinguish ownership from byte immutability |
| Thinking `copy()` copies all of `capacity()` | It copies the current readable region | Use `copy(index, length)` for an explicit range |
| Thinking `copy()` advances `readerIndex` | It is not a sequential read | Use `readBytes(length)` to consume source |
| Using `array()` as an independent array | May return shared backing array or throw | Create a fresh `byte[]` via `getBytes` |
| Holding inbound `ByteBuf` for worker post-callback | Auto-release invalidates the buffer | Copy or retain with clear ownership |
| Copying and forgetting to release | The copy has its own lifecycle | Release in `finally` or transfer ownership properly |
| Releasing copy right after `ctx.writeAndFlush(copy)` | Netty took over outbound ownership | Never release after handoff |
| Releasing both source and unretained slice view | May decrement the same `refCnt` twice | Release only valid owners/references |
| Thinking a copy is immutable | The copy can still be mutated | Do not share mutable copies across threads |
| Using `retainedDuplicate` then letting another thread mutate bytes | Both views still alias content | Create a separate copy if mutation is needed |
| Copying every frame before synchronous parsing | Wastes CPU and allocations | Copy only at lifetime or mutation boundaries |
| Closing worker pool via `shutdownNow()` and ignoring queued tasks | Snapshots in unstarted tasks leak | Drain/clean up queued task ownership on cancellation |
| Enabling TLS then logging plaintext snapshots | Leaks sensitive data | Minimize collection, forbid logging secrets |
| Limiting only frame size, not copy count | Queues can still exhaust memory | Bound in-flight count, queues, and bytes |
| Using `EmbeddedChannel` to prove TCP delivery | No real socket exists | Add integration tests |
| Expecting `release` to zeroize memory | Release makes no secret-erasure contract | Use dedicated sensitive-data handling policies |

### Short Decision Table

| Question | If "yes" | Design choice |
| --- | --- | --- |
| Need data after source callback finishes? | Yes | Copy or retain per ownership |
| Could one party mutate data while another reads it? | Yes | **Copy** before sharing |
| Need only a tiny range from a large source? | Yes | Consider `copy(index, length)` |
| External Java software expects a Java array? | Yes | Separate `byte[]` via `getBytes` |
| Data only read transiently on the same EventLoop? | Yes | Usually no copy needed |
| Payload very large, read-only, short lifetime? | Yes | Consider retained view and measure memory |
| Can worker queue fill up or cancel jobs? | Yes | Release copy on reject/cancel/cleanup |
| Must result be sent after source is released? | Yes | Copy or transfer valid ownership |

## 19. Practice Exercises

### Exercise A — Predict Indices

A buffer contains `"HEADpayload"` with `readerIndex=4` and `writerIndex=11`.

1. What string does `source.copy()` contain?
2. What string does `source.copy(0, 4)` contain?
3. Does `copy()` modify the source's `readerIndex`?
4. How does `readBytes(4)` differ from `copy(0, 4)`?
5. After releasing `source`, which copies remain usable?

Write concrete tests using `Unpooled.copiedBuffer` to verify.

### Exercise B — Compare Views

Create `original` from `"NETTY"`. Create `slice(1, 3)`, `retainedSlice(1, 3)`, and `copy(1, 3)`. Mutate byte index 1 of `original` while all objects remain valid, then describe:

- Which objects observe the change?
- Which objects hold independent bytes?
- Which references must be released and which must never be double-released?
- Why does a retained view not guarantee an "immutable snapshot"?

Practice with separated cleanup, never accessing views after backing storage is released.

### Exercise C — Safe Offload

Write a `SimpleChannelInboundHandler<ByteBuf>` that sends each payload to a worker to compute a checksum. Try three approaches:

1. Hand `msg` directly to the worker (intentionally broken in a test);
2. `retain()` source and release on the worker;
3. `copy()` and release the copy on the worker.

Compare lifetimes, cross-thread mutation risks, and leak hazards. Use the broken approach only in an isolated test, never in production.

### Exercise D — Test Snapshot After Source Release

Using `ByteBufCopyIndependenceTest`:

- Mutate source and verify copy is unchanged.
- Mutate copy and verify source is unchanged.
- Release source, read copy successfully.
- Release copy; verify cleanup.
- Test `copy(index, length)` with valid indices and out-of-bounds cases.

### Exercise E — Memory Retention

Create a large buffer and hold 32 bytes of it via `retainedSlice` inside an async task. Repeat the logic using `copy(index, 32)`. Collect memory metrics with direct/pooled buffers while varying queue wait time. Explain why a tiny slice can keep a large backing block alive while copying shifts the memory profile.

### Exercise F — TCP Integration and Backpressure

Using `CopyEchoServer`, open multiple TCP clients sending 8 KiB payloads, including slow-reading or mid-stream closing connections. Measure:

- Throughput and p95/p99 latency;
- Pending outbound bytes and `isWritable()`;
- Direct memory, GC, and leak detection;
- Successfully decoded frames and closed connections;
- Difference when replacing `copy` with safe ownership transfer.

Never draw conclusions from throughput alone; verify response byte correctness and zero buffer leaks.

### Self-Check Questions

1. Which part of the source does `ByteBuf.copy()` copy?
2. Does `copy(index, length)` depend on the current `readerIndex`?
3. Does `copy()` advance the source's `readerIndex`?
4. How do `slice` and `copy` differ in content and memory ownership?
5. Can `retainedDuplicate` stop the source from mutating content?
6. Why is `source.array()` not a universal snapshot solution across all `ByteBuf` types?
7. How does `getBytes` into a new `byte[]` differ from `readBytes(byte[])`?
8. After releasing the source, why does the copy normally remain valid?
9. Why must the copy be released separately?
10. With `SimpleChannelInboundHandler<ByteBuf>`, what normally happens to input when the callback returns?
11. When transferring a copy to a worker, who is responsible for releasing it?
12. Why can `shutdownNow()` cause leaks when queued tasks hold snapshots?
13. When does `retainedSlice` save more than copying? Why can it pin large memory longer?
14. Why does copying not solve multiple workers concurrently mutating the copy itself?
15. What does `EmbeddedChannel` prove, and what real TCP/TLS aspects can it not test?
16. Once an outbound write accepts a copy, may the handler release it immediately?
17. Why are TLS plaintext snapshots sensitive data requiring protection?
18. What limits should be enforced before copying thousands of frames into a business queue?

## 20. Key Takeaways

**`ByteBuf.copy()` creates independent byte data from the readable region; `copy(index, length)` creates an independent copy of the specified range.** The copy does not alias the source, has its own managed lifecycle, and normally leaves the source's `readerIndex` unchanged. Conversely, `slice`, `duplicate`, and `retained` variants share backing bytes; retaining manages lifetime, **it does not create a data snapshot**. Copying fits when you need stable content across callbacks, source releases, or handoffs to workers requiring unaliased data, at the cost of allocation and byte copying. Correct Netty designs enforce **ownership and release on every branch**, bound queues/in-flight work, avoid blocking the EventLoop, test contents/`readerIndex`/`refCnt` with `EmbeddedChannel`, and verify real transports with integration tests.
