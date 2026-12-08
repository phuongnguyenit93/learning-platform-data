# Heap Buffers, Direct Buffers, and Accessing the Backing Array

In Netty, data received from TCP/UDP and data prepared to be sent over the network are typically represented as a `ByteBuf`. This same API can represent byte regions in the **Java heap** or in **off-heap direct memory**. The difference does not lie in how you call `readBytes()` or `writeBytes()`, but primarily in where bytes reside, whether a backing `byte[]` array is accessible, the cost of interoperating with other libraries, and memory lifecycle management.

A common mistake is writing `byte[] payload = buf.array()` on any `ByteBuf`: the program may work in tests using heap buffers yet throw `UnsupportedOperationException` in production when receiving direct buffers. Even when `array()` succeeds, the array may contain bytes **outside** the valid payload. Misusing `arrayOffset()`, `readerIndex()`, or `readableBytes()` can cause misparsed messages, extra trailing bytes sent over the wire, or unintended data exposure.

This lesson belongs to the **ByteBuf** chapter in module `RUNTIME_NETWORK_ENGINE_NETTY`. The goal is to distinguish heap vs. direct buffers, use `hasArray()` and `arrayOffset()` accurately, handle views/slices/composites, allocate and release under reference counting, and demonstrate a Netty 4.x pipeline with `EmbeddedChannel` tests.

## 1. ByteBuf Abstracts Byte Operations, Without Guaranteeing a byte[]

`ByteBuf` provides reader/writer indices, capacity, index-based read/write operations, and data views. It **does not promise** every implementation exposes a Java array directly.

~~~text
                          ByteBuf (API)
                               |
               +---------------+---------------+
               |                               |
          Heap-backed                     Direct memory
          Java heap                       off-heap/native
               |                               |
        byte[] may exist                No ordinary Java
        and be accessible               backing byte[]
               |                               |
        Unpooled / pooled               Unpooled / pooled
               |                               |
               +---------------+---------------+
                               |
                      slice / duplicate /
                      composite / wrapper
              may alter access semantics
                      and data lifetime
~~~

| Aspect | Heap buffer | Direct buffer |
| --- | --- | --- |
| Storage location | Java heap | Memory outside the Java heap |
| `isDirect()` | Typically `false` | `true` |
| `hasArray()` | **May** be `true` if an accessible backing array exists | Typically `false` |
| `array()` | Only call when `hasArray()` returns `true` | Must not assume an array exists |
| Fit for APIs accepting only `byte[]` | Can access array in a controlled way or copy | Usually copy to `byte[]` or use APIs taking `ByteBuffer` |
| I/O interaction | May have to copy into transport-friendly memory | Can be favorable for certain native/NIO I/O paths |
| Resource management | Heap incurs GC pressure; buffers can still be reference-counted | Direct memory has its own limit; pooling and releasing are critical |
| Performance | Depends on workload, codecs, and allocator | Not faster by default in every scenario |

**Two separate questions:** `isDirect()` asks about the memory storage type; `hasArray()` asks whether a Java backing array is accessible. Never deduce `hasArray() == true` merely because `isDirect() == false`: a `CompositeByteBuf` or wrapper may not expose a single backing array.

Do not couple handlers to concrete classes like `UnpooledHeapByteBuf` or `PooledUnsafeDirectByteBuf`. Properly designed handlers operate through the **`ByteBuf` contract**, unless a specific measured optimization is strictly bounded.

## 2. First Understand readerIndex, writerIndex, and capacity

In `ByteBuf`, the readable data region is the interval **`[readerIndex(), writerIndex())`**, not the entire storage.

~~~text
capacity = 12 bytes

byte index:     0   1   2   3   4   5   6   7   ... 11
              [ ? ][ ? ][ P ][ I ][ N ][ G ][ ? ][ ? ] ...
                         ^               ^
                    readerIndex=2   writerIndex=6

readableBytes() = writerIndex - readerIndex = 4
valid payload   = PING, not the entire 12-byte capacity
~~~

| API | Meaning | Modifies index? |
| --- | --- | --- |
| `capacity()` | Current `ByteBuf` capacity | No |
| `readerIndex()` | Position of next byte to read | Getter: no |
| `writerIndex()` | Next position for sequential writes | Getter: no |
| `readableBytes()` | Bytes between reader and writer index | No |
| `getByte(index)` and `getBytes(index,...)` | Read at specified index | **No** |
| `readByte()` and `readBytes(...)` | Read sequentially and consume data | **Yes**, advances reader index |
| `setByte(index,value)` | Write at specified index | Does not advance writer index |
| `writeByte(value)` and `writeBytes(...)` | Write sequentially | **Yes**, advances writer index |

A newly created buffer can have a large allocated capacity yet `writerIndex() == 0`, meaning **zero readable bytes exist**. Once a buffer is partially consumed, `readerIndex() > 0`; the prefix in storage no longer belongs to the active payload.

Therefore, never use `buf.array().length` or `buf.capacity()` as message length. Bytes outside the readable region may be stale data, unwritten space, or memory used for another purpose.

## 3. Checking Backing-Array Accessibility with hasArray

Here is the fundamental check pattern before passing a `ByteBuf` to an API taking `byte[]` with offset and length:

~~~java
import io.netty.buffer.ByteBuf;

void consumeReadableArray(ByteBuf buf) {
    if (!buf.hasArray()) {
        // Must take another path; never call buf.array().
        return;
    }

    byte[] underlying = buf.array();
    int offset = buf.arrayOffset() + buf.readerIndex();
    int length = buf.readableBytes();

    // API processes synchronously while buf remains alive.
    consumeBytes(underlying, offset, length);
}
~~~

`consumeBytes` here is an application method (not a Netty API). For a buffer with a backing array:

- `array()` returns a **reference** to the array; it does not create a copy.
- `arrayOffset()` tells where byte index 0 of the **current `ByteBuf` view** sits inside the backing array.
- `readerIndex()` marks the start of the readable segment within the view.
- `readableBytes()` specifies the valid segment length.

The formula you must use:

~~~text
start = buf.arrayOffset() + buf.readerIndex()
length = buf.readableBytes()

Array slice to process: underlying[start ... start + length - 1]
~~~

### Why Can You Never Omit arrayOffset?

A `ByteBuf` can be a slice of another buffer.

~~~text
Original array:
index   0   1   2   3   4   5   6   7   8
       [x] [x] [H] [E] [L] [L] [O] [y] [y]
               |------- slice -------|

Slice from parent.slice(2, 5):
index   0   1   2   3   4
       [H] [E] [L] [L] [O]

slice readerIndex = 0
slice readableBytes = 5
slice arrayOffset may equal 2
~~~

If a developer calls `buf.array()` and reads from `buf.readerIndex()` while ignoring `arrayOffset()`, the slice above yields `xx` instead of `HELLO`. This bug is easily missed when tests only build buffers starting at index 0.

Never manually calculate an offset from a parent when handed a slice. Query `arrayOffset()` on the **exact `ByteBuf` the handler holds**.

## 4. Writing Safe Read Helpers for Both Heap and Direct Buffers

A helper converting only the readable byte segment into a `String` can leverage the array when available and perform an explicit copy when not:

~~~java
import io.netty.buffer.ByteBuf;
import java.nio.charset.StandardCharsets;

public final class SafeByteBufText {
    private SafeByteBufText() {}

    public static String readableUtf8(ByteBuf buf) {
        int index = buf.readerIndex();
        int length = buf.readableBytes();

        if (buf.hasArray()) {
            return new String(
                    buf.array(),
                    buf.arrayOffset() + index,
                    length,
                    StandardCharsets.UTF_8);
        }

        byte[] copy = new byte[length];
        buf.getBytes(index, copy);
        return new String(copy, StandardCharsets.UTF_8);
    }

    public static byte[] copyReadable(ByteBuf buf) {
        byte[] copy = new byte[buf.readableBytes()];
        buf.getBytes(buf.readerIndex(), copy);
        return copy;
    }
}
~~~

**Three things to verify in the code:**

1. It never calls `array()` on a direct buffer or a `ByteBuf` lacking a backing array.
2. It reads only `readableBytes()` bytes, starting at `readerIndex()` and adding `arrayOffset()` when accessing the array.
3. `getBytes(index, copy)` does not advance `readerIndex()`. The resulting `String` or copied array has a lifetime independent of the original buffer.

If you want to **consume** the bytes and advance the reader index, choose `readBytes(byte[])` instead of `getBytes(...)`. Do so deliberately: other codecs and handlers in the pipeline may depend on the current indices.

This code assumes the bytes are valid UTF-8. Java may emit replacement characters for malformed byte sequences; protocols requiring strict UTF-8 should use `CharsetDecoder` with `CodingErrorAction.REPORT` or equivalent validation.

### When Is Always Copying the Better Choice?

For APIs that retain data, pass it to worker threads, or process it after the Netty callback returns, `copyReadable(buf)` is usually a cleaner and safer contract. It returns a Java array **owned by the application**, decoupled from the pooled buffer's lifecycle.

If an API only **reads synchronously** inside the callback and does not keep the array, the `hasArray()` branch can avoid copying. However, such optimizations should be backed by real profiling; touching the backing array directly increases coupling between application logic and storage details.

## 5. Cases Where Calling array() Is Wrong or Dangerous

| Scenario | Issue | Safe approach |
| --- | --- | --- |
| `buf.isDirect() == true` | No Java backing array compatible with `array()` | Use `getBytes(...)`, `ByteBuf` APIs, or NIO views |
| `buf.hasArray() == false` | `array()` may throw `UnsupportedOperationException` | Check `hasArray()` and implement intentional fallback |
| Heap slice with non-zero offset | Reads from wrong starting position if offset is omitted | `arrayOffset() + readerIndex()` |
| Partially read buffer | `readerIndex() > 0` | Exclude consumed bytes from payload |
| Buffer with unwritten capacity | Array is longer than the readable region | Never send the entire backing array |
| `CompositeByteBuf` | Not guaranteed to have a single `byte[]` | `getBytes(...)` or `nioBuffers(...)` |
| Pooled buffer after release | Backing array may be reused | Copy before release if data must be kept |
| Another API retains `byte[]` reference | May read after storage mutates or gets reused | Provide a dedicated copy with its own ownership |
| Handler holds `ByteBuf` past async callback | Inbound buffer may be auto-released | `retain()/release()` or copy into a DTO |

**Do not assume `hasArray() == true` means exclusive ownership of the array.** `buf.array()` might be the exact array provided by another caller via `Unpooled.wrappedBuffer(byte[])`; mutating through one side affects the other.

Example:

~~~java
byte[] bytes = new byte[] {'P', 'I', 'N', 'G'};
ByteBuf wrapped = Unpooled.wrappedBuffer(bytes);

try {
    bytes[0] = 'S';
    // wrapped observes the change on the same storage.
    // Do not use wrapped as an immutable data snapshot.
} finally {
    wrapped.release();
}
~~~

To obtain an independent snapshot from a source `byte[]`, choose `Unpooled.copiedBuffer(...)` or copy explicitly.

## 6. Allocating Heap and Direct Buffers via ByteBufAllocator

`ByteBufAllocator` lets you request the desired buffer type. Inside handlers, use `ctx.alloc()` to follow the Channel's configured allocator.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;

// Example inside a handler with ChannelHandlerContext ctx.
ByteBufAllocator allocator = ctx.alloc();

ByteBuf heap = allocator.heapBuffer(256);
ByteBuf direct = allocator.directBuffer(256);

try {
    heap.writeBytes(new byte[] {1, 2, 3});
    direct.writeBytes(new byte[] {4, 5, 6});

    System.out.printf("heap direct=%b hasArray=%b%n",
            heap.isDirect(), heap.hasArray());
    System.out.printf("direct direct=%b hasArray=%b%n",
            direct.isDirect(), direct.hasArray());
} finally {
    // We allocated them and did not hand off ownership elsewhere.
    heap.release();
    direct.release();
}
~~~

| Allocation method | Meaning | Notes |
| --- | --- | --- |
| `ctx.alloc().heapBuffer(n)` | Requests a heap buffer | Do not assume array access without calling `hasArray()` |
| `ctx.alloc().directBuffer(n)` | Requests a direct buffer | Do not rely on `array()` |
| `ctx.alloc().buffer(n)` | Lets the allocator pick its default type | Concrete type depends on allocator configuration |
| `ctx.alloc().ioBuffer(n)` | Requests a buffer suited for I/O | May prefer direct depending on platform conditions |
| `Unpooled.heapBuffer(n)` | Heap buffer without pooled allocator | Convenient for tests and examples |
| `Unpooled.directBuffer(n)` | Direct buffer without pooled allocator | Frequent native allocations should generally be avoided |
| `Unpooled.wrappedBuffer(array)` | Wraps an existing array without copying payload | Shares memory with the original array |
| `Unpooled.copiedBuffer(array)` | Copies data into a new buffer | Adds a copy but eliminates aliasing |

Netty typically uses `PooledByteBufAllocator` to reuse memory regions, reducing repeated allocation costs. However, pooling makes **use-after-release** bugs harder to spot: the memory block may be recycled for another message. Both pooled heap and pooled direct buffers must obey the `refCnt()/retain()/release()` contract in Netty.

Do not allocate and skip releasing simply because a buffer is heap-backed; conversely, never release a buffer after ownership has been transferred to Netty via `writeAndFlush`.

## 7. Direct Buffers Do Not Automatically Mean Faster or Zero-Copy

Direct memory can reduce data-transfer overhead on certain I/O paths because direct `ByteBuffer` instances interact smoothly with native transports. However, end-to-end efficiency depends on the entire pipeline:

~~~text
Application payload
      |
      +--- heap ByteBuf -------> codec / transport ---> socket
      |                            |                  /
      +--- direct ByteBuf ---------+-----------------+
                                   |
                           copies may still occur
                      TLS / charset / frame / NIO / OS
~~~

Consider these scenarios:

- If application logic always calls `getBytes(...)` to build a `byte[]` before decoding, direct buffers still incur a copy in the business layer.
- If payloads travel over TLS, encryption and TLS record framing may require additional processing/copy steps.
- If unpooled direct buffers are allocated and freed very frequently, allocation overhead can outweigh benefits.
- If algorithms primarily manipulate Java arrays without direct I/O, heap buffers may be the better fit.
- If pooled direct buffers are leaked without release, off-heap pressure can climb even while Java heap has ample free space.

**Never call direct buffers "zero-copy from application to NIC".** `isDirect() == true` alone does not prove zero copying across codecs, SSL, transport, or the kernel.

The right way to decide is to **measure on the actual workload**: throughput, p95/p99 latency, CPU, allocation rate, heap GC, direct memory, retained buffer counts, EventLoop time, and pending write volume.

## 8. Integrating with Java NIO ByteBuffer

When an external library accepts `java.nio.ByteBuffer`, you can use the NIO view API instead of forcing conversion to `byte[]`:

~~~java
import io.netty.buffer.ByteBuf;
import java.nio.ByteBuffer;

// source is a ByteBuf with valid ownership.
ByteBuffer nioView = source.nioBuffer(
        source.readerIndex(),
        source.readableBytes());

// Call API accepting ByteBuffer while source stays alive.
// Never keep nioView after source memory is released.
~~~

Points to note:

- The NIO view **may** share storage with the `ByteBuf`. Once `source` is released, do not assume the view remains accessible.
- `nioBuffer(...)` on complex implementations may have to allocate/copy; do not assume every case is zero-copy.
- `ByteBuffer.array()` also has restrictions: direct or read-only buffers may not expose an array.
- `nioBuffers(...)` can return multiple `ByteBuffer` views when data is composite, fitting scatter/gather APIs.
- Never let an NIO view live across callbacks without establishing ownership and data synchronization.

If the receiver must retain an independent copy, `SafeByteBufText.copyReadable(source)` remains an explicit choice despite copy cost.

## 9. Composite, Slice, Duplicate, and Reference Counting

A logical buffer can be assembled from non-contiguous parts: `CompositeByteBuf` can join header and payload. It still supports `getByte`, `getBytes`, and readable indices, yet may **lack a single backing `byte[]` array**. Therefore, `isDirect() == false` is no proof that `hasArray() == true`.

Other views also interact with ownership:

| API | Shares storage? | Retains an extra reference? |
| --- | --- | --- |
| `slice(index,length)` | Yes | No |
| `readSlice(length)` | Yes, and advances `readerIndex` | No |
| `retainedSlice(index,length)` | Yes | Yes |
| `duplicate()` | Yes, independent indices | No |
| `retainedDuplicate()` | Yes, independent indices | Yes |
| `copy()` | No; creates independent data copy | Copy carries its own ownership |

**Independent indices do not mean independent storage.** If view A and view B share bytes, writing to one view can change the data observed from the other.

~~~text
Parent ByteBuf, refCnt = 1
       |
       +--- slice() ----------> same storage, no retain
       |
       +--- retainedSlice() --> same storage, increments reference
       |
       +--- copy() -----------> independent storage

release parent:
  unretained slice may become invalid;
  retainedSlice stays valid while it still holds a reference;
  copy does not depend on parent's reference count.
~~~

A `SimpleChannelInboundHandler<ByteBuf>` auto-releases messages after `channelRead0()` by default. If a handler hands the buffer to a future or delayed callback, **copy the data** or `retain` before the callback returns, then `release` properly once the work completes. If simply forwarding via `ctx.fireChannelRead(msg)`, ownership flows down the pipeline; do not release that same message locally.

## 10. Netty Server Example: Echoing Payload Regardless of Heap or Direct

The following TCP server uses **4-byte big-endian length + payload** framing with a 64 KiB payload cap. The handler never calls `array()`, so it works on buffers from any transport/decoder regardless of backing-array support.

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

public final class ByteBufEchoServer {
    private static final int LENGTH_BYTES = 4;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    private ByteBufEchoServer() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            Channel listening = new ServerBootstrap()
                    .group(bossGroup, workerGroup)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            configurePipeline(ch.pipeline());
                        }
                    })
                    .bind("127.0.0.1", 9000)
                    .sync() // Wait only on the main thread.
                    .channel();

            System.out.println("ByteBuf echo on 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    static void configurePipeline(ChannelPipeline p) {
        // TCP data may split/coalesce; decoder accumulates full frames.
        p.addLast("frameIn", new LengthFieldBasedFrameDecoder(
                MAX_PAYLOAD_BYTES + LENGTH_BYTES,
                0, LENGTH_BYTES, 0, LENGTH_BYTES));

        // Outbound calls from EchoPayloadHandler travel back through encoder.
        p.addLast("frameOut", new LengthFieldPrepender(LENGTH_BYTES));
        p.addLast("echo", new EchoPayloadHandler());
    }

    static final class EchoPayloadHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf payload) {
            // SimpleChannelInboundHandler will auto-release payload.
            // Outbound needs its own reference valid until write finishes.
            ctx.writeAndFlush(payload.retainedDuplicate())
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Production: controlled logging and cleanup.
            ctx.close();
        }
    }
}
~~~

**Points to note:**

1. `LengthFieldBasedFrameDecoder` splits messages per protocol; it does not assume one `channelRead()` equals one TCP message.
2. `EchoPayloadHandler` relies strictly on the `ByteBuf` contract. It does not branch on `heap/direct` or attempt to call `array()`.
3. `retainedDuplicate()` shares bytes while incrementing the reference count so outbound still owns the data after the inbound handler auto-releases the original buffer.
4. `LengthFieldPrepender` prepends the length field on write. Because outbound flows from the handler back toward head, the encoder must be added **before** the handler in `addLast` order.
5. `writeAndFlush` is asynchronous and the listener handles write failures without blocking the `EventLoop`. I/O completion does not mean the peer has processed the business message.

Never mutate `payload` after transferring ownership outbound; `retainedDuplicate` does **not** make an independent copy. When using TLS, add `SslHandler` before the inbound decoder and ensure the outbound pipeline passes through TLS. Even with pooled direct buffers, backpressure is still needed when peers read slowly.

## 11. Testing Array Accessibility for Heap and Direct Buffers

Tests using only `Unpooled.wrappedBuffer(byte[])` easily miss bugs on direct buffers. Always test **heap**, **direct**, and **slices with non-zero array offsets**.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class SafeByteBufTextTest {

    @Test
    void docHeapVaDirectKhongThayReaderIndex() {
        ByteBuf heap = Unpooled.heapBuffer(16);
        ByteBuf direct = Unpooled.directBuffer(16);

        try {
            heap.writeByte('X');
            heap.writeBytes("PING".getBytes(StandardCharsets.UTF_8));
            heap.readByte();

            direct.writeByte('X');
            direct.writeBytes("PING".getBytes(StandardCharsets.UTF_8));
            direct.readByte();

            assertTrue(heap.hasArray());
            assertFalse(direct.hasArray());
            assertTrue(direct.isDirect());

            assertEquals("PING", SafeByteBufText.readableUtf8(heap));
            assertEquals("PING", SafeByteBufText.readableUtf8(direct));
            assertEquals(1, heap.readerIndex());
            assertEquals(1, direct.readerIndex());
        } finally {
            heap.release();
            direct.release();
        }
    }

    @Test
    void sliceLayDungArrayOffset() {
        ByteBuf parent = Unpooled.wrappedBuffer(
                "xxHELLOyy".getBytes(StandardCharsets.UTF_8));
        try {
            ByteBuf slice = parent.slice(2, 5);
            assertTrue(slice.hasArray());
            assertEquals("HELLO", SafeByteBufText.readableUtf8(slice));
            // slice() does not retain: do not release slice separately.
        } finally {
            parent.release();
        }
    }
}
~~~

The helper's `getBytes` call does not advance `readerIndex()`. The resulting `String` has its own lifetime, so the test never retains `array()` or an NIO view after releasing the buffer. In real pooled allocator tests, check for memory leaks and verify reference counts on failure paths.

## 12. Testing the Pipeline with EmbeddedChannel

`EmbeddedChannel` tests pipeline/framing behavior without opening sockets. The test sends header and payload in three fragments to verify the handler neither relies on a backing array nor depends on TCP read boundaries.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ByteBufEchoServerTest {

    @Test
    void echoDungKhiFrameDenTungManh() {
        EmbeddedChannel ch = new EmbeddedChannel();
        ByteBufEchoServer.configurePipeline(ch.pipeline());

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 0}));
            assertNull(ch.readOutbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {0, 4, 'P'}));
            assertNull(ch.readOutbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                    new byte[] {'I', 'N', 'G'}));

            ByteBuf response = ch.readOutbound();
            assertNotNull(response);
            try {
                assertEquals(4, response.readInt());
                assertEquals("PING",
                        response.toString(StandardCharsets.UTF_8));
            } finally {
                // readOutbound transfers buffer ownership to the test.
                response.release();
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

This test verifies framing, outbound pipeline behavior, and ownership; it does not prove direct vs. heap performance differences over real sockets, TLS, backpressure, or scaling to thousands of connections. Integration and load tests with a real NIO transport and production allocator configuration are still required.

## 13. Security, Memory Management, and Backpressure

When handling buffers directly in production applications, additional risks exist beyond `array()` errors:

- **Sensitive data lingering in pooled storage:** never assume `release()` wipes contents. Minimize unnecessary copies, never log sensitive payloads, and apply secret-protection policies.
- **Direct memory leaks:** reference-counted buffers can stay retained after a request or Channel closes. Release on every error path, especially when retaining for async callbacks.
- **Oversized frames:** always enforce bounds in frame decoders; a client can send a header claiming a gigantic payload to force unbounded data accumulation.
- **Slow-reading peers:** `WriteBufferWaterMark` and `Channel.isWritable()` signal outbound acceptance capacity; applications must pause/throttle producers rather than allocating ever more direct buffers.
- **Never block the EventLoop:** parsing or copying huge payloads, heavy CPU work, or synchronous I/O inside a handler stalls other Channels on the same EventLoop. Offload when necessary, while copying/retaining data with clear ownership.
- **NIO views after release:** never let an asynchronous library retain a `ByteBuffer` sharing storage with an already-released `ByteBuf`.
- **`ByteBuf` leak detection:** leverage leak detection and appropriate metrics in test/production environments, without treating sampling leak detectors as proof that every release path is bug-free.

### Checklist Before Optimizing Backing-Array Access

| Question | Right decision |
| --- | --- |
| Does `ByteBuf` have `hasArray() == true`? | If not, take the fallback or NIO API path |
| How many bytes should be read? | Use `readableBytes()`, not `capacity` |
| Where in the array does data start? | `arrayOffset() + readerIndex()` |
| Is the buffer a slice or composite? | Do not assume zero offset or a single array |
| Does the callee keep the array after returning? | If yes, copy into independent storage |
| Is there an async callback after the handler? | Copy DTO/byte array or retain/release properly |
| Who owns the outbound buffer? | Once handed off to write, never release again arbitrarily |
| Are frame/in-flight and pending-write limits enforced? | Design bounds before scaling load |
| Is direct truly better than heap for this workload? | Measure with realistic data, including TLS and GC costs |

## 14. Real-World Scenario: Integrating a Decoder That Only Accepts byte[]

A Netty gateway receives data from 20,000 devices. The binary protocol uses length prefixes with varied message sizes; an internal decode module only exposes `decode(byte[] bytes, int offset, int length)`. In tests, buffers are typically heap-backed, whereas in production the allocator and transport may supply direct buffers.

**Proper handling flow:**

1. `LengthFieldBasedFrameDecoder` extracts and bounds frames before passing them to the handler.
2. The handler checks `hasArray()`. If true and the decoder **reads strictly synchronously**, it can pass the array/offset/length of the readable region.
3. If there is no array, or the decoder accepts data for async processing, copy `readableBytes()` into a fresh array. Never keep a borrowed array from a pooled buffer past the callback.
4. The business service returns a DTO or completion stage without holding raw `ByteBuf` instances for indefinite lifetimes.
5. When sending responses, use the Channel's `ByteBuf` allocator/pipeline with proper ownership and monitor write futures. If peers read slowly, throttle producers based on `isWritable()`.
6. Monitor direct memory, heap/GC, EventLoop lag, in-flight requests, and leak metrics to locate true bottlenecks. Never choose heap vs. direct on assumptions alone.

### Self-Check Questions

1. **Are `isDirect()` and `hasArray()` synonymous?** No. One describes storage type; the other describes whether a Java backing array is accessible.
2. **Does `!isDirect()` guarantee `hasArray()`?** No; composites or wrappers may lack a single backing array.
3. **How do you obtain exact readable bytes from an array?** `buf.array()` with offset `buf.arrayOffset() + buf.readerIndex()` and length `buf.readableBytes()`, after verifying `hasArray()`.
4. **Why not use `buf.array().length` when sending a message?** It can include bytes outside the payload and unwritten capacity.
5. **Does `getBytes(index,...)` change `readerIndex()`?** No.
6. **Does `slice()` create an independent data copy?** No, it usually shares storage and reference count; `copy()` creates an independent copy.
7. **What is `retainedDuplicate()` used for in echoing?** Retaining an additional reference for outbound after inbound is auto-released.
8. **Do direct buffers always achieve zero-copy?** No; codecs, TLS, OS, and business-layer APIs can still copy.
9. **Can you keep a pooled `ByteBuf`'s backing array after `release()`?** No, the memory region may be reused.
10. **Why test heap, direct, and slices?** To catch broken assumptions about array access, offsets, and readable regions.

**Key takeaway:** `ByteBuf` provides a unified abstraction over heap and direct memory. **`hasArray()` is the condition for accessing a backing `byte[]`; `isDirect()` cannot substitute for it.** Always pair `arrayOffset() + readerIndex()` with `readableBytes()`, copy deliberately when data needs an independent lifetime, and enforce `retain/release`, frame limits, and backpressure in every Netty handler.
