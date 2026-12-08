# PooledByteBufAllocator and UnpooledByteBufAllocator

## 1. Why Does Netty Have Two Memory Allocation Strategies?

A Netty server handles thousands of TCP connections, reading and writing hundreds of thousands of messages per second. Each message typically passes through one or more **`ByteBuf`** instances: socket receive regions, decoder cumulation buffers, frame payloads, TLS-encrypted data, and pending outbound buffers. If the application continuously creates and discards these memory regions, the costs of **allocation, deallocation, GC pressure, direct memory, and fragmentation** can significantly impact throughput and p95/p99 latency.

Netty provides the **`ByteBufAllocator`** interface with two key implementations:

- **`PooledByteBufAllocator`:** attempts to **reuse** allocated memory regions through pools and caches, reducing repeated allocation overhead in workloads with many `ByteBuf` instances.
- **`UnpooledByteBufAllocator`:** allocates buffers on demand **without using `PooledByteBufAllocator`'s pooling mechanism**; suited to scenarios where simplifying retained memory management is preferred or where the workload does not benefit from pooling.

Both allocators can allocate **heap `ByteBuf`** and **direct `ByteBuf`**. Therefore, **pooled/unpooled** and **heap/direct** are **two distinct decision axes**; never treat "pooled = direct" and "unpooled = heap."

The lesson **"PooledByteBufAllocator and UnpooledByteBufAllocator"** belongs to the **Memory Allocation** chapter in the **`RUNTIME_NETWORK_ENGINE_NETTY`** module. The module scope covers building asynchronous network clients/servers with **`EventLoop`**, **`Channel`**, **pipeline handlers**, **codecs**, and TCP/UDP transports; managing **`ByteBuf`**, reference counting, backpressure, TLS, testing with **`EmbeddedChannel`**, and avoiding blocking the EventLoop. This lesson focuses on how the allocator affects performance, memory, and data ownership across those components.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **`ByteBufAllocator`**, **`PooledByteBufAllocator`**, **`UnpooledByteBufAllocator`**, and the **`Unpooled`** utility class.
2. Independently explain the two choices **heap/direct** and **pooled/unpooled**, along with characteristics of memory pools, arenas, and thread-local caches.
3. Allocate `ByteBuf` instances using **`ctx.alloc()`**, **`channel.alloc()`**, **`heapBuffer()`**, **`directBuffer()`**, and **`ioBuffer()`** without creating a new allocator per request.
4. Explain why **`release()`** returns ownership while memory retained in the pool can still appear in metrics.
5. Configure **`ChannelOption.ALLOCATOR`** for accepted TCP Channels and measure memory footprint under realistic workloads.
6. Test both allocators with JUnit 5 and `EmbeddedChannel`; detect leaks, double releases, and queue accumulation caused by backpressure.

## 2. ByteBufAllocator: Common API, Different Strategies Behind It

**`io.netty.buffer.ByteBufAllocator`** is the abstraction for creating `ByteBuf` instances. Important methods include:

| API | Caller Intent | Notes |
| --- | --- | --- |
| **`buffer()`** | Create a `ByteBuf` using the allocator's preferred memory type | May be heap or direct depending on configuration/implementation |
| **`buffer(initialCapacity, maxCapacity)`** | Create a `ByteBuf` with initial size and upper bound | Must distinguish capacity from readable bytes |
| **`heapBuffer(...)`** | Request a `ByteBuf` storing data in heap memory | May still be pooled |
| **`directBuffer(...)`** | Request a `ByteBuf` using direct memory | May still be pooled or unpooled |
| **`ioBuffer(...)`** | Request a buffer suitable for I/O | Tends to prefer direct in supporting configurations; verify implementation |
| **`compositeBuffer(...)`** | Create a `CompositeByteBuf` from multiple components | Does not mean components are automatically released correctly |
| **`calculateNewCapacity(...)`** | Assist in calculating capacity when expansion is needed | Does not replace protocol size validation |
| **`isDirectBufferPooled()`** | Indicate whether the allocator pools direct buffers | Does not describe how an individual `ByteBuf` is currently used |

Normal application code should obtain the allocator from the **Channel's context**:

~~~java
ByteBufAllocator allocator = ctx.alloc();
ByteBuf response = allocator.ioBuffer(256);
~~~

Inside a Netty handler, **`ctx.alloc()`** references the allocator associated with the Channel. Using it ensures code respects the allocation policy chosen when configuring the Channel.

### Easily Confused Names

| Name | Role |
| --- | --- |
| **`ByteBufAllocator`** | Common interface/API |
| **`PooledByteBufAllocator`** | Pooled implementation |
| **`UnpooledByteBufAllocator`** | On-demand allocation implementation without arena pooling like `PooledByteBufAllocator` |
| **`Unpooled`** | Static utility class to create/wrap/copy buffers; not itself an allocator |
| **`ByteBufUtil`** | Utility class for `ByteBuf`; does not replace the ownership protocol |

**`Unpooled.wrappedBuffer(byte[])`** can share the underlying array's data instead of copying; **`Unpooled.copiedBuffer(...)`** creates a copy. Do not infer "pooled" or "unpooled" behavior across the entire system merely from a utility call in one place.

## 3. First Axis: Heap Memory vs. Direct Memory

### Heap ByteBuf

A **Heap `ByteBuf`** stores its contents in JVM-managed heap memory. Some implementations can expose the Java array via **`hasArray()/array()`**, but **not every `ByteBuf` has a direct array**, and some `ByteBuf` instances are wrappers or composites.

Possible advantages:

- Easy to work with Java APIs that use **`byte[]`**.
- Does not consume the same direct memory budget as direct allocations.
- Heap memory falls under JVM heap sizing and GC processes.

Possible costs:

- For some native I/O paths, heap data may need to be copied to a region suitable for kernel operations.
- Creating many separate heap buffers can increase allocation rate and GC pressure.

### Direct ByteBuf

A **Direct `ByteBuf`** places its data in memory outside the Java heap; its wrapper object and metadata still reside on the heap. Transports can leverage direct buffers to reduce certain copies on the I/O path.

Possible advantages:

- Useful when workloads perform heavy network I/O operations.
- Can avoid intermediate copies between the Java heap and native regions on some transport paths.

Constraints:

- Direct memory is still a finite resource. Pressure on it can lead to Netty's **`OutOfDirectMemoryError`** or direct-buffer-related **`OutOfMemoryError`**, depending on the allocation mechanism.
- Individual direct allocations/frees can be costly; pooling is often helpful when buffer creation frequency is high.
- Cannot assume **`array()`** works on direct buffers; **`hasArray()`** is usually false.

### Two Independent Choices

~~~text
                 Memory Type
                  HEAP            DIRECT
                  ────            ──────
POOLED         pooled heap     pooled direct
UNPOOLED       unpooled heap   unpooled direct
~~~

**`PooledByteBufAllocator`** supports both heap and direct; **`UnpooledByteBufAllocator`** does as well. Choosing an allocator is not synonymous with choosing the buffer type.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.UnpooledByteBufAllocator;

ByteBufAllocator pooled = new PooledByteBufAllocator(true);
ByteBufAllocator unpooled = new UnpooledByteBufAllocator(true);

ByteBuf a = pooled.heapBuffer(128);
ByteBuf b = pooled.directBuffer(128);
ByteBuf c = unpooled.heapBuffer(128);
ByteBuf d = unpooled.directBuffer(128);
try {
    System.out.println(a.isDirect()); // false
    System.out.println(b.isDirect()); // true
    System.out.println(c.isDirect()); // false
    System.out.println(d.isDirect()); // true
} finally {
    a.release();
    b.release();
    c.release();
    d.release();
}
~~~

In the example, the **`true`** parameter requests preferring direct for default-choice methods like **`buffer()`**. That **does not turn `heapBuffer()` into direct** or alter explicit `directBuffer()` requests.

## 4. Second Axis: Pooling vs. Unpooled Allocation

### Unpooled

When using **`UnpooledByteBufAllocator`**, a new request typically goes through an allocation path for that specific buffer. When the reference count reaches zero, the memory is returned according to the corresponding heap/direct and JVM/Netty mechanism. This **does not mean process RSS drops immediately**, because GC, the JVM allocator, or the OS may retain memory pages.

### Pooled

With **`PooledByteBufAllocator`**, Netty manages larger memory regions and distributes smaller slices according to appropriate **size classes**. When a `ByteBuf` is released to a reference count of zero, the memory region can become **available for reuse** inside the pool rather than being immediately returned to the operating system.

~~~mermaid
flowchart TD
    A["ctx.alloc().ioBuffer(512)"] --> B{"Allocator"}
    B -->|Pooled| C["Find matching memory region in pool/cache"]
    C --> D["ByteBuf issued to pipeline"]
    D --> E["release() to refCnt=0"]
    E --> F["Region returns where it can be reused"]
    F --> C
    B -->|Unpooled| G["Allocate buffer on demand"]
    G --> H["ByteBuf issued to pipeline"]
    H --> I["release() to refCnt=0"]
    I --> J["GC / native freeing per active mechanism"]
~~~

The diagram is a **conceptual model**. Implementations may have unpooled branches for special sizes, different fallbacks, or more complex cache-reclaim mechanisms. Do not assert that every pooled buffer always returns to the exact same thread-local cache.

### Primary Goal of a Pool

A pool does not shrink the bytes of a message. It aims to **reduce repeated allocation/deallocation overhead** and in many workloads can improve throughput or reduce latency variance.

In return, the pool requires **metadata, reserved memory regions, cache management, and synchronization**. Consequently, **memory retained for reuse** can exceed the active payload at any given moment.

## 5. Inside PooledByteBufAllocator: Arena, Page, Chunk, Cache

Details of **arena/chunk/page/subpage/size classes** and thread-cache policies are implementation-specific and can change across Netty versions. This is a useful mental model for **Netty 4.1.x**, not a guarantee that every 4.1.x release or Netty 4.2+ shares the exact same internal structure.

### Arena

An **arena** manages a set of resources within the pool. `PooledByteBufAllocator` can contain **heap arenas** and **direct arenas**. The purpose of multiple arenas is to support concurrent allocations across multiple threads, reducing contention at certain management points.

The number of arenas is neither the number of Channels nor the number of live `ByteBuf` instances. One allocator can manage multiple arenas accessed by multiple threads. Increasing arenas by habit does not guarantee higher throughput; each arena can hold reserved resources, increasing memory footprint.

### Chunk, Page, and Size Class

Conceptually, a pool divides large resources into smaller portions suited to allocation sizes. A 300-byte request does not necessarily consume an exact 300-byte physical unit; the pool may **round/normalize the size** to a size class.

This creates two categories of overhead:

1. **Internal fragmentation:** the size allocated by the pool may be larger than the payload byte count.
2. **Reserved but not currently used memory:** the pool retains partially free chunks/pages to serve upcoming allocations.

Do not use payload byte counts to infer how many bytes Netty will retain in direct memory.

### Thread-Local Cache

To avoid hitting shared arena coordination paths for every small allocation, the implementation can use a **thread-attached cache**. In a Netty server, worker **`EventLoop`** threads are long-lived, so they can benefit from caching when handling many connections.

However:

- Each thread/cache can retain its own portion of memory.
- Sharp increases in EventLoop or business threads using the allocator can increase cache count and memory footprint.
- Caches have threshold, trimming, and return policies; exact behavior depends on version and configuration.
- A warm cache does not guarantee another workload running on a different thread enjoys the same hit rate.

**Do not create a new `PooledByteBufAllocator` inside every `ChannelInitializer`, every handler, or every request.** Doing so can create numerous independent pools/arenas/caches and defeat service-wide reuse benefits.

### Difference Between "Buffer Released" and "Memory Returned to OS"

~~~text
Phase A — in use:
  ByteBuf refCnt=1
  Memory region is actively serving payload

Phase B — release:
  ByteBuf refCnt=0, must not be accessed further
  Memory region may be reused by the pool

Phase C — pool reuse:
  Another buffer may receive the corresponding region

Must NOT infer:
  release() ==> RSS drops immediately
  release() ==> old memory was securely wiped
~~~

The distinction between **object lifetime** and **lifetime of pool-reserved memory** is foundational to interpreting memory metrics in long-running Netty services.

## 6. UnpooledByteBufAllocator: Simpler, Yet Not Free

**`UnpooledByteBufAllocator`** bypasses `PooledByteBufAllocator`'s arena/chunk/cache model when allocating `ByteBuf` instances. It can be a reasonable choice when:

- The workload performs very few allocations and creates buffers infrequently.
- The application has a small number of large, long-lived buffers that gain no clear benefit from size classes/caches.
- Measurements show that pooling retains too much memory relative to provisioned container/host resources.
- A baseline is needed to evaluate the true benefit of pooling.

However, "unpooled" **does not mean**:

- No wrappers/metadata on the Java heap.
- No direct memory usage.
- No need to call `release()`.
- Allocations are always faster than pooled.
- Memory is always reclaimed by the OS immediately upon `release()`.

In workloads allocating millions of short-lived `ByteBuf` instances, unpooled can incur significant native allocation or GC cost. This **must be measured**, not concluded from the class name.

### Unpooled Utility Is Not UnpooledByteBufAllocator

These two lines have different meanings:

~~~java
ByteBuf a = Unpooled.wrappedBuffer(existingArray);
ByteBuf b = new UnpooledByteBufAllocator(true).directBuffer(256);
~~~

**a** can **wrap an existing array** and share contents with the array; it does not necessarily perform a new payload allocation. **b** requests a direct `ByteBuf` via an unpooled allocator. Distinguish clearly:

- **Wrap**: creates a view/wrapper per contract.
- **Copy**: creates an independent data copy.
- **Allocate**: obtains a capacity region for new writes.

In production code, avoid creating **`new UnpooledByteBufAllocator(...)`** repeatedly; an allocator can be kept and reused as a shared configuration component even though it does not pool memory in the same sense.

## 7. Comparison Table: Pooled vs. Unpooled

| Criterion | **`PooledByteBufAllocator`** | **`UnpooledByteBufAllocator`** |
| --- | --- | --- |
| Primary mechanism | Reuses memory regions via pools/size classes/caches | Allocates on demand, without arena pooling like pooled allocator |
| Heap buffers | Yes | Yes |
| Direct buffers | Yes | Yes |
| `refCnt` and `release` | Still must be accurate | Still must be accurate |
| Repeated allocation cost | Can be lower with good reuse | Can be higher under frequent allocations |
| Memory retained after release | May retain substantial memory for reuse | Not held in `PooledByteBufAllocator` pool; JVM/OS may still retain |
| Thread-local cache | May be used depending on configuration | Does not use the same pool caching mechanism |
| Fragmentation/metadata | Overhead from size classes, arenas, caches | Overhead from underlying allocator, objects, and memory manager |
| Observability via memory metrics | Metrics for pools, arenas, and reserved memory | May expose allocation metrics, but lacks pooled arena structure |
| Potential workloads | Long-lived I/O with many short-lived, repeated `ByteBuf` instances | Few allocations, simple needs, baseline testing/footprint tuning |
| Leak causes | Missing release or retention in queues | Missing release or retention in queues |
| Final decision | Benchmark realistic load/latency/memory budget | Benchmark realistic load/latency/memory budget |

**There is no absolute rule that "pooled is always faster" or "unpooled always saves more RAM."** Outcomes depend on buffer size, lifetime, allocation frequency, thread count, direct/heap, CPU, GC, TLS, and kernel/network behavior.

## 8. Default Configuration and Choosing an Allocator for Channels

### Do Not Guess Defaults for a Netty Version

In common Netty 4.1 releases, the framework's default allocator is usually **pooled**, though this can be altered by system properties or versions. Certain buffer-creation paths may also explicitly use a different implementation.

**Do not rely on the framework name to conclude every `ByteBuf` in the application is pooled.** Inspect the actual **Channel allocator**, codec code, and specific factory calls in the deployed version.

~~~java
ByteBufAllocator allocator = channel.alloc();
System.out.println(allocator.getClass().getName());
System.out.println(allocator.isDirectBufferPooled());
~~~

**`isDirectBufferPooled()`** describes a property of the allocator; it does not say every buffer created via **`Unpooled`**, **`wrappedBuffer`**, or third-party libraries uses this allocator.

### Specifying an Allocator for Accepted Channels

For TCP **`ServerBootstrap`**:

~~~java
ByteBufAllocator sharedAllocator = new PooledByteBufAllocator(true);

ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.ALLOCATOR, sharedAllocator)
    .childHandler(childInitializer);
~~~

**`childOption(ChannelOption.ALLOCATOR, ...)`** applies to **accepted child Channels**. Calls to **`ctx.alloc()`** in the child pipeline use that Channel's allocator. Codecs usually use the context's allocator when creating buffers, though a handler can intentionally use another allocator; you must read the actual code for full analysis.

To configure the allocator for the **parent `ServerChannel`** itself, the right API is **`option(...)`**, not `childOption(...)`. For TCP client or UDP Channel **`Bootstrap`**, use **`option(ChannelOption.ALLOCATOR, ...)`** for the bootstrapped Channel.

### Use One Reasonable Shared Instance

~~~text
GOOD:
  One service-scoped allocator
      -> Child Channel A -> ctx.alloc()
      -> Child Channel B -> ctx.alloc()
      -> Child Channel C -> ctx.alloc()

BAD:
  Per request -> new PooledByteBufAllocator()
  Per handler -> new PooledByteBufAllocator()
  Per Channel -> new PooledByteBufAllocator()
~~~

The chosen allocator is part of the **service's resource configuration**, not an object to instantiate over a short request lifecycle. If using Netty's default shared allocators, there is no need to instantiate extra ones just to "enable pooling."

## 9. Practical Allocation APIs Inside a Handler

Inside a handler, common calls are:

~~~java
ByteBuf heap = ctx.alloc().heapBuffer(128);
ByteBuf direct = ctx.alloc().directBuffer(128);
ByteBuf io = ctx.alloc().ioBuffer(128);
~~~

Every created buffer must have a **valid ownership path**:

~~~java
ByteBuf response = ctx.alloc().ioBuffer(256);
try {
    response.writeByte(0x01);
    response.writeInt(42);
    // Compute checksum or encode data...
} finally {
    response.release(); // Only when ownership is not transferred.
}
~~~

If sending a response:

~~~java
ByteBuf response = ctx.alloc().ioBuffer(64);
response.writeByte(0x01);
response.writeInt(42);
ctx.writeAndFlush(response)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
// DO NOT release(response): ownership has transferred to outbound pipeline.
~~~

These two snippets represent **two alternative journeys**, not sequential steps on the same `ByteBuf`. A buffer handed over to the outbound pipeline is managed under Netty's write/flush/failure contract. **Do not manually release inside a `Future` listener** for ownership already transferred.

### Pre-allocating When Payload Size Is Known

For length-prefixed protocols, you can request a buffer large enough for both header and payload:

~~~java
int payloadBytes = payload.length;
if (payloadBytes < 0 || payloadBytes > MAX_PAYLOAD_BYTES) {
    throw new IllegalArgumentException("Payload too large");
}

ByteBuf frame = ctx.alloc().ioBuffer(Integer.BYTES + payloadBytes);
frame.writeInt(payloadBytes);
frame.writeBytes(payload);
ctx.writeAndFlush(frame);
~~~

This snippet assumes **`payload`** and **`MAX_PAYLOAD_BYTES`** are already defined in the handler. Checking limits **before allocation** matters far more than picking a "fast" allocator to accept unbounded payloads.

### Setting Reasonable initialCapacity and maxCapacity

**`capacity`** is currently available capacity, **`writerIndex`** is the written range, and **`readerIndex`** is the unread range. A buffer with large capacity does not mean all its bytes are valid payload.

**`maxCapacity`** caps growth of that `ByteBuf`; it does not limit pending message count or total service direct memory. Enforcing **message size limits** and **concurrent live buffer counts** must still be done at the application layer.

## 10. Netty TCP Example: Switching Pooled/Unpooled While Keeping the Protocol Identical

The server in this example receives TCP frames formatted as **4-byte payload length (big-endian) + payload**, and returns the same payload in a new frame. The goal is to vary **allocation strategy** without changing framing, codec, or request-response behavior.

On the command line:

~~~text
java -Ddemo.allocator=pooled   AllocatorEchoServer
java -Ddemo.allocator=unpooled AllocatorEchoServer
~~~

These commands illustrate JVM syntax. When an application uses Gradle/Maven or dependency jars, run with the project's classpath/build. Run only **one server at a time** on port **127.0.0.1:9000**.

### AllocatorEchoServer.java

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.ByteBufAllocatorMetric;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;
import io.netty.buffer.UnpooledByteBufAllocator;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import java.net.InetSocketAddress;
import java.util.Locale;

public final class AllocatorEchoServer {
    static final int MAX_PAYLOAD = 4096;
    static final int MAX_FRAME = Integer.BYTES + MAX_PAYLOAD;

    // New handler per Channel, no shared state.
    static final class FrameEchoHandler
            extends SimpleChannelInboundHandler<ByteBuf> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf payload) {
            int size = payload.readableBytes();
            // Frame decoder already bounds size, but re-checking
            // preserves the contract at the business boundary.
            if (size > MAX_PAYLOAD) {
                ctx.close();
                return;
            }

            // Do not keep payload past callback auto-release.
            // Allocate an independent response from child Channel's allocator.
            ByteBuf reply = ctx.alloc().ioBuffer(Integer.BYTES + size);
            try {
                reply.writeInt(size);
                // Overload with srcIndex: does not alter payload's readerIndex.
                reply.writeBytes(payload, payload.readerIndex(), size);
            } catch (RuntimeException failure) {
                reply.release(); // Not yet transferred to outbound.
                throw failure;
            }

            // Reply ownership transfers to outbound pipeline.
            ctx.writeAndFlush(reply)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Connection error: " + cause);
            ctx.close();
        }
    }

    static ByteBufAllocator createAllocator(String mode) {
        switch (mode.toLowerCase(Locale.ROOT)) {
            case "pooled":
                return new PooledByteBufAllocator(true);
            case "unpooled":
                return new UnpooledByteBufAllocator(true);
            default:
                throw new IllegalArgumentException(
                    "demo.allocator must be pooled or unpooled");
        }
    }

    static void printAllocatorMetrics(ByteBufAllocator alloc) {
        ByteBufAllocatorMetric metric;
        if (alloc instanceof PooledByteBufAllocator) {
            PooledByteBufAllocatorMetric pooled =
                ((PooledByteBufAllocator) alloc).metric();
            metric = pooled;
            System.out.println("Heap arenas=" +
                pooled.numHeapArenas() +
                ", direct arenas=" + pooled.numDirectArenas());
        } else if (alloc instanceof UnpooledByteBufAllocator) {
            metric = ((UnpooledByteBufAllocator) alloc).metric();
        } else {
            System.out.println("No allocator-specific metric");
            return;
        }

        System.out.println("Allocator-reported heap bytes=" +
            metric.usedHeapMemory());
        System.out.println("Allocator-reported direct bytes=" +
            metric.usedDirectMemory());
    }

    public static void main(String[] args) throws InterruptedException {
        String mode = System.getProperty("demo.allocator", "pooled");
        // Single allocator shared across all child Channels in the demo.
        ByteBufAllocator allocator = createAllocator(mode);
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.ALLOCATOR, allocator)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frameDecoder",
                                new LengthFieldBasedFrameDecoder(
                                    MAX_FRAME, 0, Integer.BYTES,
                                    0, Integer.BYTES))
                            .addLast("echo", new FrameEchoHandler());
                    }
                });

            Channel listening = bootstrap.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync() // Only main thread awaits bind.
                .channel();

            System.out.println("Allocator mode=" + mode);
            printAllocatorMetrics(allocator);
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
            printAllocatorMetrics(allocator);
        }
    }
}
~~~

### What Actually Changes?

- **Protocol unchanged:** TCP frames still have a 4-byte length prefix and payload.
- **Frame decoder unchanged:** one TCP read may hold only a partial frame; the decoder emits a message once enough bytes arrive.
- **Business handler unchanged:** simply reads the decoded `ByteBuf` and allocates a response `ByteBuf`.
- **Allocator differs:** each accepted Channel is configured with the same pooled or unpooled allocator; **`ctx.alloc().ioBuffer(...)`** goes through that allocator.
- **Reference counting unchanged:** inbound decoders/buffers follow the contract; **`FrameEchoHandler`** auto-releases inbound, while the outbound pipeline receives ownership of the reply.

### Why Not Create the Reply via Unpooled.copiedBuffer?

If the handler always writes:

~~~java
ByteBuf reply = Unpooled.copiedBuffer(bytes);
~~~

then tests toggling **`ChannelOption.ALLOCATOR`** will no longer reflect the handler's outbound allocations. Allocating through **`ctx.alloc()`** lets the Channel-level allocator policy take effect. That does not forbid `Unpooled` when there is a specific reason, but it must be recognized as an explicit opt-out.

### Test Client with Java Socket

A simple client using standard TCP sockets, sending three bytes `"HEY"`:

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class AllocatorEchoClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9000)) {
            socket.setSoTimeout(3000);
            DataOutputStream out =
                new DataOutputStream(socket.getOutputStream());
            DataInputStream in =
                new DataInputStream(socket.getInputStream());

            byte[] request = "HEY".getBytes(StandardCharsets.UTF_8);
            out.writeInt(request.length); // 4-byte big-endian.
            out.write(request);
            out.flush();

            int length = in.readInt();
            if (length < 0 || length > 4096) {
                throw new IllegalStateException("Invalid length: " + length);
            }
            byte[] response = new byte[length];
            in.readFully(response);
            System.out.println(
                new String(response, StandardCharsets.UTF_8));
            // HEY
        }
    }
}
~~~

**Limitations:** This example only binds loopback and does not enable TLS/authentication, bound connection count or request rate, or implement full graceful draining/timeouts. It is suitable for studying allocators and framing, not as a production server.

## 11. Testing with JUnit 5: Both Pooled and Unpooled Behave Correctly

The allocator affects **how memory is obtained**, not **protocol contents** or ownership contracts. Running the same test suite against both allocators is a good way to ensure handler code does not rely on a specific implementation.

### 11.1. Verifying Heap, Direct, and Reference Count

**AllocatorBasicsTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.UnpooledByteBufAllocator;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AllocatorBasicsTest {
    private static ByteBufAllocator[] allocators() {
        return new ByteBufAllocator[] {
            new PooledByteBufAllocator(true),
            new UnpooledByteBufAllocator(true)
        };
    }

    @Test
    void bothAllocatorsProvideHeapAndDirectBuffers() {
        for (ByteBufAllocator allocator : allocators()) {
            ByteBuf heap = allocator.heapBuffer(16, 16);
            ByteBuf direct = allocator.directBuffer(16, 16);
            try {
                assertFalse(heap.isDirect());
                assertTrue(direct.isDirect());

                heap.writeInt(12345);
                direct.writeInt(12345);
                assertEquals(12345, heap.readInt());
                assertEquals(12345, direct.readInt());
            } finally {
                heap.release();
                direct.release();
            }
            assertEquals(0, heap.refCnt());
            assertEquals(0, direct.refCnt());
        }
    }

    @Test
    void retainedViewCanOutliveOriginalOwnership() {
        for (ByteBufAllocator allocator : allocators()) {
            ByteBuf parent = allocator.buffer(16, 16);
            ByteBuf view = null;
            boolean originalOwned = true;
            try {
                parent.writeBytes(new byte[] {1, 2, 3, 4});
                view = parent.retainedSlice(1, 2);
                parent.release(); // Return parent's ownership.
                originalOwned = false;

                assertEquals(2, view.readableBytes());
                assertEquals(2, view.readUnsignedByte());
                assertEquals(3, view.readUnsignedByte());
            } finally {
                // If an exception occurs before returning parent ownership.
                if (originalOwned) {
                    parent.release();
                }
                if (view != null) {
                    view.release();
                }
            }
            assertEquals(0, parent.refCnt());
        }
    }
}
~~~

**What to understand:** Both pooled and unpooled buffers are used through the `ByteBuf` API and require releasing ownership. **`retainedSlice`** is a shared-data view carrying a valid reference; never use a plain `slice` after the source region may have reached `refCnt=0`.

The **`originalOwned`** flag tracks the parent reference still held by the test; the view's reference always has its own release path. The goal is to illustrate API correctness and the meaning of reference counts; do not use **`refCnt() > 0`** as an ownership detector in ordinary business logic.

### 11.2. EmbeddedChannel Verifying Child Pipeline with Both Allocators

**AllocatorEchoServerTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.UnpooledByteBufAllocator;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class AllocatorEchoServerTest {
    @Test
    void sameFrameRoundTripWorksWithBothAllocators() {
        ByteBufAllocator[] allocators = {
            new PooledByteBufAllocator(true),
            new UnpooledByteBufAllocator(true)
        };

        for (ByteBufAllocator allocator : allocators) {
            EmbeddedChannel channel = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                    AllocatorEchoServer.MAX_FRAME,
                    0, Integer.BYTES, 0, Integer.BYTES),
                new AllocatorEchoServer.FrameEchoHandler());
            // Channel config determines ctx.alloc() in the handler.
            channel.config().setAllocator(allocator);

            ByteBuf input = channel.alloc().ioBuffer(8, 8);
            ByteBuf output = null;
            try {
                input.writeInt(4);
                input.writeBytes(
                    "PING".getBytes(StandardCharsets.UTF_8));

                channel.writeInbound(input); // Transfers input ownership.
                output = channel.readOutbound();
                assertNotNull(output);
                assertEquals(4, output.readInt());
                assertEquals("PING",
                    output.toString(StandardCharsets.UTF_8));
                assertNull(channel.readOutbound());
            } finally {
                if (output != null) {
                    output.release(); // Test owns buffer from readOutbound.
                }
                channel.finishAndReleaseAll();
            }
            assertEquals(0, input.refCnt());
        }
    }
}
~~~

**Ownership analysis in the test:**

1. The test creates the `input` `ByteBuf` via **`channel.alloc()`**.
2. **`writeInbound(input)`** transfers processing ownership to the pipeline.
3. The frame decoder emits the payload `ByteBuf`; **`FrameEchoHandler`** reads and auto-releases the payload via **`SimpleChannelInboundHandler`**.
4. The handler creates a separate `reply` `ByteBuf` via **`ctx.alloc()`** and transfers it outbound.
5. **`readOutbound()`** hands reply ownership to the test; the test must release it after assertions.
6. **`finishAndReleaseAll()`** cleans up any remaining messages if present.

**`EmbeddedChannel` does not perform real socket I/O**, so this test verifies framing, allocator selection, and ownership at the handler level; it does not prove one allocator delivers higher throughput or lower CPU in production.

### 11.3. Timing a Few Allocations Is Not a Benchmark

Creating a few dozen buffers in a test and timing them with **`System.nanoTime()`** may only measure JIT warm-up, GC, scheduling, or incidental work rather than allocator differences. If comparison is needed, run a benchmark with warm-up, repetitions, a well-defined workload, and multiple metrics; a later section proposes an appropriate process.

## 12. Reading Allocator Metrics Without Misinterpreting Them

### Direct Metrics from Netty

**`PooledByteBufAllocator.metric()`** returns metrics for the pooled allocator. In Netty 4.1.x APIs, useful observations include:

- **`usedHeapMemory()`**, **`usedDirectMemory()`**: amount of memory reported by the allocator according to how it manages it.
- **`numHeapArenas()`**, **`numDirectArenas()`**: number of configured arenas.
- Additional metrics related to caches or arenas may exist depending on version.

**`UnpooledByteBufAllocator.metric()`** provides corresponding allocation details supported by the implementation, but has no pooled arena structure to interpret like the pooled allocator.

**Important:** allocator-reported memory **does not mean "total payload bytes currently with `refCnt>0`."** The pool may hold free regions for reuse. Nor do the metrics necessarily cover total **RSS**, kernel socket memory, thread stacks, native TLS, JIT, code cache, direct memory allocated outside this allocator, or memory held by other libraries.

### An Observation Example

~~~text
T0: Service just started, pool is cold.
T1: Load rises, many ByteBufs are allocated.
T2: Connections drop, all requests have completed.

At T2:
  refCnt of every request buffer was returned properly,
  yet usedDirectMemory() and RSS may still be higher than T0.

This may be the pool retaining memory for reuse, not automatically
proving a leak. Further observation over time is needed.
~~~

### Three Different Metric Groups

| Group | Examples | Question Answered |
| --- | --- | --- |
| **Allocator / pool** | `usedDirectMemory`, arena count | How many resources has the pool reserved/managed? |
| **JVM and process** | heap used/committed, GC pauses, process RSS, native memory | How much memory pressure does the entire process face? |
| **Application / protocol** | Channel count, pending outbound bytes, queued tasks, frames/s, payload distribution | How much work and how many buffers are still referenced? |

Do not directly add all values from the three groups as if they were disjoint memory blocks: some metrics can **double-count memory regions** or reflect different concepts of reserved vs. used.

### Additional Operational Tools

Depending on the JVM and deployment, you can use **JFR**, **`jcmd`**, **Native Memory Tracking** (if enabled), container memory stats, OS RSS, GC logs, and allocator metrics. **`BufferPoolMXBean`** metrics have scope dependent on the JVM and allocation paths; do not assume they accurately count every direct memory region managed by Netty or native libraries.

## 13. Why Can Direct Memory Still Rise Even When Releasing Properly?

There are distinct causes that need classification:

### 13.1. Pool Expanding to Workload Equilibrium

Load grows from 1,000 to 20,000 connections, the size mix broadens, and new threads begin allocating. The pool may reserve more resources to preserve reuse capacity. After load drops, these regions might not be returned immediately.

**Signals to check:** allocator-reported memory rises during warm-up and stabilizes across multiple load cycles, while outstanding messages/queues return to low levels.

### 13.2. Outstanding ByteBufs Truly Still Alive

When clients read slowly, **`ChannelOutboundBuffer`** or business queues hold incomplete `ByteBuf` instances. Buffers cannot be released simply because memory appears high. This is **backpressure-induced retention**, not necessarily "forgetting to call release."

**Signals:** pending outbound bytes and unfinished write futures grow over time; some clients become non-writable.

### 13.3. Reference Count Leaks

An inbound handler drops a `ByteBuf` without releasing it; an async task retains it but fails to release on timeout; an outbound handler rejects a write without returning ownership; or a `ByteBufHolder` stays stored in a `Map`.

**Signals:** memory and held reference counts grow even after traffic stops, resource leak detector may warn, tests show `refCnt` failing to reach zero after all branches finish.

### 13.4. Multiple Allocators or Many Caches

Code creates **`new PooledByteBufAllocator(...)`** per connection or task. Each allocator can establish its own metadata/arenas and caches, inflating footprint even when every buffer is released properly.

**Signals:** many allocator instances appear in profilers/heap dumps or code review; fix via a shared allocator and explicit Channel configuration.

### 13.5. Non-ByteBuf Memory

Memory growth may come from **JVM heap**, **TLS state**, **thread stacks**, **other `ByteBuffer`s**, mmap, native libraries, socket buffers, or business caches. Checking only pooled metrics while ignoring other sources leads to wrong conclusions.

## 14. Reference Counting Is the Same for Pooled and Unpooled

Both allocators return **`ByteBuf` instances governed by Netty's reference counting contract**. Having pooled memory reuse does not permit skipping `release()`.

### Reading and Forwarding Inbound

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (msg instanceof ByteBuf) {
        recordSize(((ByteBuf) msg).readableBytes());
    }
    ctx.fireChannelRead(msg); // Transfers ownership to the next handler.
    // Do not call release(msg) after forwarding.
}
~~~

### Consuming a ByteBuf in a Handler

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (isUnsupported(msg)) {
        ReferenceCountUtil.release(msg);
        return;
    }
    ctx.fireChannelRead(msg);
}
~~~

The snippet assumes **`recordSize(...)`** and **`isUnsupported(...)`** are application methods. Whether the buffer is pooled or unpooled, the **forward-or-consume** rule remains unchanged.

### SimpleChannelInboundHandler Auto-Release

~~~java
final class EchoBuffer
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // The base class releases inbound msg after the callback.
        // Outbound needs its own valid reference.
        ctx.writeAndFlush(msg.retainedDuplicate())
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

**Do not call `msg.release()` inside `channelRead0`** because **`SimpleChannelInboundHandler`** manages inbound auto-release by default. **`retainedDuplicate()`** holds the ownership needed for outbound while the inbound reference is returned after the callback.

### Keeping a Buffer Across an Async Boundary

~~~java
ByteBuf retained = msg.retainedDuplicate();
try {
    boundedExecutor.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException reject) {
    retained.release();
}
~~~

This pattern assumes **`msg`**, **`boundedExecutor`**, and **`process`** already exist in context; the executor has bounded threads and queue. If an accepted task can be cancelled before running, production code also needs cleanup for **tasks removed from the queue**. **`retain()` keeps memory alive; it does not make a `ByteBuf` thread-safe** when multiple threads mutate data concurrently.

### When writeAndFlush Returns a ChannelFuture

~~~java
ChannelFuture future = ctx.writeAndFlush(buffer);
future.addListener(done -> {
    if (!done.isSuccess()) {
        logWriteFailure(done.cause());
    }
    // Do not call release(buffer) here: ownership transferred to outbound.
});
~~~

**Future success** reports the outcome of the local write operation per Netty/transport, not an application ACK. **Pooled** and **unpooled** do not alter `ChannelFuture` semantics.

## 15. Backpressure Often Matters More Than Micro-Optimizing Allocations

Suppose a Netty server receives 100,000 requests/s and writes 100,000 responses/s, while a group of clients reads slowly. Even if the pooled allocator allocates very quickly, responses can still pile up in the outbound queue.

~~~mermaid
flowchart LR
    A["Producer 100k msg/s"] --> B["ctx.writeAndFlush"]
    B --> C["Outbound pending queue"]
    C --> D["Slow-reading client"]
    C --> E["Many ByteBufs validly owned"]
    E --> F["Direct/heap memory increases"]
~~~

**Pooling optimizes allocation; it does not create network bandwidth capacity.** If message production rate exceeds consumption rate, queues grow unless throttled.

You need:

- **`WriteBufferWaterMark`** and **`Channel.isWritable()`** to monitor writability state.
- **`channelWritabilityChanged(...)`** to consider resuming producers when capacity returns.
- Bounded queues at the application layer, limiting outstanding bytes/messages.
- Throttling/rejecting/pausing incoming reads when appropriate, with explicit resume conditions.
- Timeouts and policies for excessively slow clients to avoid holding Channels and buffers indefinitely.

**Do not "fix" an outbound queue by manually calling `release()` on a `ByteBuf` still owned by the pipeline.** Doing so causes use-after-release bugs. Throttling the producer and closing/completing work per contract is the right path.

## 16. How Do TLS and Codecs Affect Allocator Choice?

### TLS

**`SslHandler`** creates and manages buffers for TLS handshakes and encryption/decryption per its API. If production uses TLS, the allocation workload differs significantly from plaintext TCP echo: record sizes, handshake bursts, internal buffers, and encryption CPU all change.

A non-TLS benchmark is **insufficient** for choosing pooled/unpooled for a production TLS server. Likewise, **TCP accept/connect success does not prove TLS handshake success**; track handshakes separately.

### Codecs and Framing

**`ByteToMessageDecoder`** may hold a cumulation across multiple TCP reads. Frame decoders may create **`retainedSlice`** or copies; **`StringDecoder`** converts `ByteBuf` to `String`; encoders produce output `ByteBuf` instances. Each handler has a distinct allocation pattern.

When comparing allocators, hold constant:

- Protocol and decoder/encoder implementations.
- Payload distribution, frames/s, and frame fragmentation rate.
- TLS/compression enabled or disabled.
- Number of Channels/EventLoops and business concurrency.
- Warm-up state and memory limits.

**Buffers created outside `ctx.alloc()`** are not necessarily affected by `ChannelOption.ALLOCATOR`. If a decoder explicitly calls **`Unpooled.buffer(...)`**, changing the Channel option may not alter that buffer.

### UDP

UDP typically receives **`DatagramPacket`** whose **`content()`** is a `ByteBuf`. You can create outbound datagrams with:

~~~java
ByteBuf bytes = ctx.alloc().ioBuffer(payload.length);
bytes.writeBytes(payload);
DatagramPacket packet = new DatagramPacket(bytes, recipient);
ctx.writeAndFlush(packet);
~~~

This snippet assumes **`payload`** is a `byte[]`, **`recipient`** is a valid `SocketAddress`, and the pipeline/Channel is UDP. `DatagramPacket` is a reference-counted **`ByteBufHolder`**; after `writeAndFlush`, ownership transfers to outbound. If an inbound handler receives `DatagramPacket` through **`SimpleChannelInboundHandler`**, the base class auto-releases the inbound packet; when reusing contents for outbound, retain or copy appropriately.

UDP `writeFuture` success also **does not prove the datagram reached the peer**. Pooling, reference counts, and network delivery are separate concerns.

## 17. A Reliable Benchmark Process for Pooled vs. Unpooled

### Step 1 — Set Goals and Scope

Example system target:

- 10,000 concurrent TCP connections, 40% idle.
- 80,000 messages/s at steady state.
- 99% of payloads under 512 bytes, 1% between 4–16 KiB.
- TLS enabled, length-prefixed codec, p99 latency within product SLO.
- Container provisioned with specific CPU quota and memory limit.

These numbers are **workload description examples**, not configuration recommendations for every app.

### Step 2 — Hold Everything Constant Except the Allocator

Keep identical Java/JDK, Netty version, transport, TLS, serializer, number of EventLoops, CPU quota, heap/direct memory settings, client load generator, and SLO.

Choose two variants:

~~~text
A: childOption(ChannelOption.ALLOCATOR, one shared PooledByteBufAllocator)
B: childOption(ChannelOption.ALLOCATOR, one shared UnpooledByteBufAllocator)
~~~

These two lines are **configuration notation for the experiment**, not full copy-pasteable Java statements; complete code for **`ChannelOption.ALLOCATOR`** appears in Sections 8 and 10.

### Step 3 — Warm Up Sufficiently

The pool can build arenas/caches and retain memory across multiple cycles. The JVM also warms up JIT, GC, and socket paths. Do not mix the initial phase with final decision data. Run repeated measurements and consider reversing the A/B order to avoid bias from time, host state, or load generator effects.

### Step 4 — Measure Multiple Metrics Simultaneously

| Metric | Why It Matters |
| --- | --- |
| **Successful throughput** | Useful messages/requests processed, not total attempts including errors |
| **p50/p95/p99 latency** | Tail latency can degrade even when averages look good |
| **CPU utilization and GC pauses** | Allocation/reclamation cost and CPU contention |
| **Process RSS / container memory** | Actual process memory budget |
| **Allocator `usedDirectMemory` / `usedHeapMemory`** | Reserve/usage level per allocator |
| **Pending outbound bytes / writable state** | Slow clients can mask allocator effects |
| **Active Channels, frame size distribution** | Load context for comparing two runs |
| **Leak detector / `refCnt` checks** | Lifecycle correctness, independent of performance |
| **Error rate, timeouts, disconnects** | High throughput with many errors is not an improvement |

### Step 5 — Decide Based on SLO and Memory Headroom

If pooled improves p99 and throughput while memory remains within budget, it may be worth using. If unpooled significantly reduces footprint but increases CPU/GC and breaks the SLO, that choice may be unsuitable. Conversely, if the workload has few allocations and pooling holds too much memory, unpooled may be better.

**Do not use a socketless microbenchmark as the final decision for a TCP/UDP service with TLS.** Unit tests verify correctness; load tests measure operational behavior.

### *Simulated* Data Table for Practicing Analysis

The following table contains **simulated illustrative numbers**, not an actual benchmark run:

| Variant | Useful Throughput | p99 | Process RSS | GC Pause | Remarks |
| --- | ---: | ---: | ---: | ---: | --- |
| Pooled direct | 80,000 msg/s | 18 ms | 1.4 GiB | Low | Good potential reuse, higher footprint |
| Unpooled direct | 76,000 msg/s | 25 ms | 1.0 GiB | Higher | Lower footprint, higher CPU/reclaim cost |
| Pooled heap | 77,000 msg/s | 22 ms | 1.3 GiB | Differs | Impact depends on GC and I/O path |

**Do not draw universal conclusions from a simulated table.** In practice, numbers can flip depending on allocator configuration, GC, kernel, direct memory limits, and message patterns.

## 18. Sizing and Resource Constraints

### Pooled Memory Is Not Total Process Memory

A Netty service may use:

1. JVM heap: objects, decoder state, collections, wrappers, business caches.
2. Direct/native memory managed by the allocator.
3. TLS/native libraries and other direct allocations.
4. EventLoop and business thread stacks.
5. Kernel socket buffers, file descriptors, and OS resources.

These values can show up in metrics with differing scopes, so **do not blindly sum** all figures as if they were disjoint. Use **RSS/container memory** as an overall sanity check, then analyze individual sources to locate root causes.

### Direct-Memory Limits and Container Limits

The JVM provides options like **`-XX:MaxDirectMemorySize`** to cap corresponding direct memory mechanisms. Netty may have native/no-cleaner allocation options and internal settings depending on version; limit/OOM behavior should not be inferred from a single JVM flag. Check **JDK, Netty version, container memory limit**, and metrics in real deployments.

**Do not increase the direct memory limit just to mask an unbounded queue or reference-count leak.** If valid payloads can be very large, add message limits, per-Channel limits, and concurrency caps. If a load generator is filling downstream queues, fix flow control instead of supplying unbounded memory.

### Multiple EventLoops and Allocator Caches

The number of EventLoops affects how many threads can allocate, cache sizes, and contention levels. **Connection count does not equal thread count**, and raising worker count too high can increase footprint/CPU context switching without improving throughput.

When benchmarking allocators, **keep EventLoop count fixed**. Changing both EventLoop count and allocator simultaneously obscures where performance changes come from.

## 19. Common Mistakes and How to Handle Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking "pooled means direct" | Wrong buffer type choice | Distinguish pooled/unpooled and heap/direct independently |
| Thinking `UnpooledByteBufAllocator` needs no release | Reference-counted `ByteBuf` leaks | Always track owner and release properly |
| Creating `PooledByteBufAllocator` per request | Many independent pools/caches, large overhead | Use shared allocator per service/Channel policy |
| Using `ctx.alloc()` in one place and `Unpooled.buffer()` elsewhere unnoticed | Uncontrolled allocator benchmarks | Audit actual allocation call sites |
| Reading/writing a buffer after releasing it | `IllegalReferenceCountException`/use-after-release | Transfer ownership cleanly, never use freed objects |
| Forwarding and also releasing the same buffer | Double release or downstream crash | When forwarding, do not release transferred ownership |
| Using `SimpleChannelInboundHandler` but forgetting auto-release | Using buffer after callback | Retain/copy before offloading or forwarding outbound |
| Sending a `ByteBuf` and releasing in the write listener | Double release | Outbound pipeline owns the received message |
| Pool memory stays high after traffic drops, assuming leak immediately | Misdirected investigation | Distinguish reserved pool, outstanding queues, and leaks |
| Pooled metrics steady while RSS climbs | Ignoring heap/TLS/threads/sockets/other native | Combine multiple observation sources |
| Benchmarks look only at average throughput | Misses p99, errors, and footprint | Measure SLO, CPU, GC, RSS, memory, and queues |
| Raising memory to cope with slow-reading clients | Queues keep expanding | Backpressure and limits |
| Reading `ByteBuf` after `refCnt=0` because "the pool still holds the memory" | Invalid ownership access; data may be reused | Never use a released `ByteBuf` |
| Treating `clear()` as wiping secrets | Data may remain in memory | Dedicated secret-handling policy |

### A Short Procedure to Track Down Memory Leaks

1. Identify the **actual allocator** and whether buffers are allocated through the Channel or `Unpooled`.
2. Identify the **buffer types**: heap/direct, pooled/unpooled, derived views, `ByteBufHolder`.
3. Map **ownership** across inbound decoders, business handlers, outbound encoders, and async tasks.
4. Check **success, failure, timeout, rejection, close, and shutdown** paths for balanced releases.
5. Monitor **pending queues, allocator metrics, RSS, and GC** under steady load.
6. Use **`EmbeddedChannel`** to isolate handlers; use integration/load tests with real sockets to verify pressure and lifecycle.

### Leak Detection

Netty includes **`ResourceLeakDetector`**, e.g., JVM configuration for tests:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Higher tracking levels help locate leaks but incur overhead; do not enable arbitrarily in production. The leak detector can sample and will not immediately catch cases where a `ByteBuf` stays referenced indefinitely in a queue, because the object has not yet become eligible for GC.

### Reusing Pooled Memory Does Not Erase Sensitive Data

When memory returns to the pool, it may be issued to another request or Channel. **Do not assume `release()` ever zero-fills or securely erases sensitive data.** Avoid logging/dumping secret payloads; for highly sensitive data, establish an explicit policy for retention scope, overwriting/clearing owned regions before release when appropriate, and auditing remaining copies. Operations like **`clear()`** or advancing `readerIndex` only alter indices, not physical bytes.

## 20. Hands-On Exercises

### Exercise A — Four-Choice Matrix

Create four `ByteBuf` instances: pooled-heap, pooled-direct, unpooled-heap, unpooled-direct. Print **`isDirect()`**, **`capacity`**, **`maxCapacity`**, **`readerIndex`**, **`writerIndex`**, and **`refCnt`** before and after writing 8 bytes. Release all buffers and explain why every variant requires proper ownership.

### Exercise B — Channel Configuration

Switch the `AllocatorEchoServer` example from **`childOption(ChannelOption.ALLOCATOR, pooled)`** to **`unpooled`**. Keep framing, EventLoop count, connection count, and data constant. Log the actual allocator type in the child handler. Point out what **should not change** in the protocol and `ChannelFuture`.

### Exercise C — Metric Analysis

A pool reports **`usedDirectMemory=512 MiB`** after traffic ends. Meanwhile, active Channels and pending messages have dropped near zero and RSS is stable. State at least three possible explanations and additional metrics to collect before concluding there is a leak.

### Exercise D — Retained View Through a Decoder

Write a **`ByteToMessageDecoder`** using **`readRetainedSlice(length)`** to emit payloads. Test with `EmbeddedChannel`: send a frame in three chunks, emit exactly one message, read output, and release it. Try substituting **`readSlice(length)`** and explain the risk when cumulation is discarded.

### Exercise E — Slow Client

A pooled-direct TCP server produces 40,000 responses/s, while a group of clients reads only 500 responses/s. Explain why memory still grows despite fast allocation. Design **`WriteBufferWaterMark`**, **`isWritable`**, bounded queues, and timeout/close policies, and define evaluation metrics.

### Exercise F — Controlled Benchmark

Plan a benchmark comparing pooled/unpooled on the same JVM, Netty version, CPU/memory quota, EventLoop count, and protocol. Include three payload distributions: very small, medium, and rarely very large. Measure p50/p95/p99, useful throughput, CPU, GC pauses, RSS, `usedDirectMemory`, and errors. Explain why warm-up matters.

### Exercise G — Ownership Review

Given the handler snippet:

~~~java
ByteBuf out = ctx.alloc().ioBuffer(64);
out.writeBytes(payload);
ctx.writeAndFlush(out).addListener(f -> out.release());
~~~

Find the bug and fix it. Then write another variant in which the buffer is created but **never transferred** outbound because validation fails; indicate the proper release point.

### Self-Check Questions

1. How does **`ByteBufAllocator`** differ from the **`Unpooled`** utility?
2. Why are pooled/unpooled and heap/direct two independent axes?
3. Where does **`ctx.alloc()`** obtain its allocator?
4. Does **`childOption(ChannelOption.ALLOCATOR, ...)`** apply to the parent or accepted children?
5. What memory might a pool retain after every `ByteBuf` has been released?
6. What problem do arenas and thread-local caches solve, and what overhead do they introduce?
7. Why can increasing EventLoop count affect cache memory?
8. Is it valid to keep reading a pooled buffer at `refCnt=0` because the chunk is still in the pool?
9. Does `UnpooledByteBufAllocator` support direct buffers?
10. Does **`usedDirectMemory()`** equal total payload bytes currently being processed?
11. Why shouldn't an allocator be evaluated by timing `System.nanoTime` a few times?
12. When `EmbeddedChannel`'s **`readOutbound()`** returns a `ByteBuf`, who releases it?
13. Does pooling solve backlogs when clients read slowly?
14. What can Netty's defaults vary with?
15. Why must production TLS and codecs be included when comparing allocators?
16. When direct memory grows, what sources outside the `ByteBuf` allocator must also be checked?

**Completion criteria:** The learner accurately distinguishes **pooled/unpooled** from **heap/direct**, knows how to attach an allocator at Channel scope, preserves `ByteBuf` ownership from inbound to outbound, tests the same code with both allocators, interprets metrics within their true scope, and makes decisions from benchmarks/SLOs rather than class names.

## 21. Reference Documentation

- **Netty 4.1 — ByteBufAllocator:** https://netty.io/4.1/api/io/netty/buffer/ByteBufAllocator.html — `buffer`, `ioBuffer`, `heapBuffer`, `directBuffer`, and allocation methods.
- **Netty 4.1 — PooledByteBufAllocator:** https://netty.io/4.1/api/io/netty/buffer/PooledByteBufAllocator.html — pooling and configuration.
- **Netty 4.1 — UnpooledByteBufAllocator:** https://netty.io/4.1/api/io/netty/buffer/UnpooledByteBufAllocator.html — unpooled allocator.
- **Netty 4.1 — PooledByteBufAllocatorMetric:** https://netty.io/4.1/api/io/netty/buffer/PooledByteBufAllocatorMetric.html — arenas, `usedHeapMemory`, and `usedDirectMemory`.
- **Netty 4.1 — ByteBufAllocatorMetric:** https://netty.io/4.1/api/io/netty/buffer/ByteBufAllocatorMetric.html — general allocator metrics.
- **Netty 4.1 — ByteBuf:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html — reference counting, direct/heap, and indices.
- **Netty 4.1 — ChannelOption:** https://netty.io/4.1/api/io/netty/channel/ChannelOption.html — `ChannelOption.ALLOCATOR`.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — testing handlers without sockets.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — TCP framing.
- **Netty Reference counted objects:** https://netty.io/wiki/reference-counted-objects.html — ownership and release.
