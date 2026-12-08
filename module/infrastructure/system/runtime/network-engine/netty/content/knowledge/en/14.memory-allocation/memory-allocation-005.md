# Heap Memory, Direct Memory, and Process Native Memory

## 1. Why Can a Netty Process Run Out of Memory While Heap Still Has Free Space?

A Netty TCP server runs inside a container limited to **1 GiB RAM**, with Java heap `-Xmx384m`. The JVM dashboard shows heap used is only around 250 MiB, yet the process is still terminated by the kernel or container runtime for exceeding its memory limit. This is not a contradiction: **the Java heap is only one part of process memory**.

The server may simultaneously use:

- **Heap memory** for POJOs, `String`, `byte[]`, tasks/queues, and some `ByteBuf` instances.
- **Direct memory** for byte payloads outside the Java heap, commonly used in network I/O via `ByteBuffer` or Netty direct `ByteBuf`.
- **Other native memory** for thread stacks, metaspace, JIT code cache, JVM runtime, OpenSSL/TLS, JNI/native transports, mapped files, and allocations from other libraries.
- **Kernel/cgroup memory** related to socket buffers, file cache, and container accounting, which may not appear under Java heap or process RSS in the way users expect.

**Direct memory is generally a subset of native/off-heap memory, not a completely separate third category to be double-counted on top of total native.** Terminology depends on the dashboard; always check metric definitions.

The lesson **"Heap Memory, Direct Memory, and Process Native Memory"** belongs to the **Memory Allocation** chapter of the **`RUNTIME_NETWORK_ENGINE_NETTY`** module. The module's goal is building asynchronous TCP/UDP clients/servers with `EventLoop`, `Channel`, `ChannelPipeline`, codecs, `ByteBuf`/reference counting management, backpressure, TLS, and `EmbeddedChannel` testing.

After this lesson, you should be able to distinguish allocation locations and buffer ownership, understand Netty pooling, measure RSS/direct/native properly, budget for containers, and diagnose when heap stays flat while the process still faces memory pressure.

## 2. JVM Process Memory Map and Measurement Types

### 2.1. Three Not-Mutually-Exclusive Perspectives

```mermaid
flowchart TB
    P["Java / Netty process"]
    P --> H["Java heap<br/>objects, byte[], heap ByteBuf"]
    P --> N["Off-heap / native userspace"]
    N --> D["Direct buffers<br/>NIO / Netty direct ByteBuf"]
    N --> T["Thread stacks"]
    N --> R["Metaspace, code cache,<br/>JVM runtime"]
    N --> X["TLS/OpenSSL, JNI,<br/>native transport, malloc"]
    N --> F["Mapped files and libraries"]
    P --> K["OS / cgroup resources"]
    K --> KB["Socket buffers, kernel memory,<br/>file cache, accounting"]
    K -. "Not synonymous with process RSS" .- N
```

The diagram above is a **conceptual model**, not an actual address-space layout. A tiny Java object can manage a huge direct region; its wrapper on the heap does not reflect the backing memory size. A native library can also allocate memory independently of Netty's allocator.

### 2.2. Heap Used, Committed, Reserved, and RSS Differ

| Concept | Meaning | Caution |
| --- | --- | --- |
| **Heap used** | Measured Java heap memory containing objects. | Not total process memory. |
| **Heap committed** | Portion of heap the JVM has committed for runtime. | Can exceed heap used. |
| **Heap max** | Maximum heap level per JVM policy. | Does not cap native allocations. |
| **Direct buffer capacity** | Total capacity of buffers tracked by a metric system. | Not necessarily equal to resident bytes. |
| **Pooled allocator used memory** | Bytes managed/allocated by Netty's allocator per metric definition. | Not synonymous with active payload bytes. |
| **Reserved virtual memory** | Pre-reserved virtual address space. | Not synonymous with actual physical RAM used. |
| **Committed native memory** | Memory committed by a subsystem per its mechanism. | Does not always equal RSS. |
| **RSS** | Resident pages accounted to the process. | May include shared/file-backed pages; do not add directly to NMT. |
| **Cgroup memory usage** | Accounting inside the memory cgroup. | May include file cache and kernel memory beyond process RSS. |

**Do not mechanically add** overlapping counters. For example, Netty direct memory may already be reflected in a native category or RSS; NMT committed and RSS are likewise not two independent sources to sum.

### 2.3. Why Is -Xmx Not the Maximum RAM Limit?

`-Xmx` primarily limits the Java heap. Beyond the heap, the JVM still has metaspace, code cache, stacks, direct buffers, memory mappings, native transports, and TLS. Thus configuring `-Xmx384m` neither guarantees the process uses at most 384 MiB of RAM nor ensures safe execution in a 384 MiB container.

A larger configured heap can leave **less headroom for native memory** under the same container limit. That is why arbitrarily raising `-Xmx` can trigger `OOMKilled` sooner.

## 3. Heap Memory: Java Data and Heap ByteBuf

### 3.1. What Resides in Heap in a Network Application?

Most Java objects are GC-managed in the heap. Examples: request/response POJOs, `String`, `byte[]`, JSON trees, request ID maps, task queues, decoder outputs, session state, and heap `ByteBuf` payloads.

```java
byte[] copy = new byte[8192]; // Byte payload resides in heap.

// Netty heap buffer:
ByteBuf heap = PooledByteBufAllocator.DEFAULT.heapBuffer(8192);
try {
    assert !heap.isDirect();
    heap.writeInt(42);
    heap.writeByte(7);
} finally {
    heap.release();
}
```

This snippet assumes `io.netty.buffer.ByteBuf` and `io.netty.buffer.PooledByteBufAllocator` are imported.

**Why must a heap `ByteBuf` still be released?** Because a Netty pooled heap buffer uses **reference counting** to return its region to the pool and reuse it with the right lifetime. GC manages heap objects, but **does not replace** Netty's buffer management contract.

### 3.2. Trade-offs of Heap Buffers

Heap has advantages for pure-Java processing and APIs expecting `byte[]`. However:

- Creating many large `byte[]` arrays or codec POJOs can raise allocation rate and GC pressure.
- Some native I/O paths may require direct/staging buffers depending on JDK, OS, and transport.
- Copying from direct to heap can keep **two live copies of the payload**.
- Heap allocation is often very fast thanks to JVM optimizations; **do not conclude direct is always faster**.

Distinguish allocation speed, throughput, CPU, copy count, GC pauses, p99 latency, and total RSS when choosing memory layout.

## 4. Direct Memory: Byte Payloads Outside the Java Heap

### 4.1. Direct ByteBuffer and Netty Direct ByteBuf

Java NIO provides `ByteBuffer.allocateDirect(...)`. Netty provides `ByteBufAllocator.directBuffer(...)`:

```java
import java.nio.ByteBuffer;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;

ByteBuffer nio = ByteBuffer.allocateDirect(4096);
nio.putInt(1234);

ByteBuf netty = PooledByteBufAllocator.DEFAULT.directBuffer(4096);
try {
    assert netty.isDirect();
    assert netty.refCnt() == 1;
    netty.writeInt(1234);
} finally {
    netty.release();
}
```

An NIO direct buffer has a Java wrapper on the heap and backing bytes off-heap. With Netty direct `ByteBuf`, payload lifetime typically ties to reference count/allocator. Some allocation paths can differ across JDKs and Netty versions, including using native/no-cleaner memory.

**Do not interpret "off-heap" as "free" or "GC doesn't matter."** Direct memory is still finite; wrapper/metadata objects may sit on the heap while backing memory may not appear in heap histograms.

### 4.2. Does Direct Memory Reduce Copies?

Direct memory can interface with native I/O more efficiently depending on the data path, yet **does not mean end-to-end zero-copy**:

- Encoders may convert `String`/JSON into bytes.
- TLS must process plaintext/ciphertext and records.
- The kernel/network stack still performs data movement steps.
- Handlers may call `copy()` or `getBytes()` to make heap copies.
- Pooled allocators incur cache/arena bookkeeping and fragmentation issues.

Actual benefit depends on payload, connection count, transport, TLS, OS, CPU cache, outbound queues, and JVM performance. **Measure on realistic workloads** instead of relying on slogans like "native is always fast."

### 4.3. Direct and Pooled Are Two Independent Axes

| Payload Type | Unpooled | Pooled |
| --- | --- | --- |
| **Heap** | Heap buffer not reused via Netty pool. | Heap buffer whose data region is reused via allocator. |
| **Direct** | Direct buffer allocated on demand, lifetime per allocator contract. | Direct buffer taken from pool; release may only return slot to pool. |

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.buffer.PooledByteBufAllocator;

ByteBuf h1 = Unpooled.buffer(1024);
ByteBuf d1 = Unpooled.directBuffer(1024);
ByteBuf h2 = PooledByteBufAllocator.DEFAULT.heapBuffer(1024);
ByteBuf d2 = PooledByteBufAllocator.DEFAULT.directBuffer(1024);
try {
    assert !h1.isDirect();
    assert d1.isDirect();
    assert !h2.isDirect();
    assert d2.isDirect();
} finally {
    h1.release();
    d1.release();
    h2.release();
    d2.release();
}
```

When a specific backing type is required, use `heapBuffer()` or `directBuffer()` and verify `isDirect()`. Do not rely on `ByteBufAllocator.DEFAULT`'s name to assume every version/transport picks the same type.

## 5. Native Memory Is Broader Than Direct Memory

### 5.1. Often-Overlooked Off-Heap Consumers

| Component | Examples | Why Monitor It? |
| --- | --- | --- |
| **Thread stacks** | EventLoop, worker executors, JVM internal threads. | Many threads consume stacks and scheduling overhead. |
| **Metaspace** | Class/classloader metadata. | Classloader leaks affect native footprint. |
| **JIT code cache** | Runtime-compiled machine code. | Does not belong to Java heap objects. |
| **Direct buffers** | Netty pooled direct, NIO direct. | I/O payloads across many connections. |
| **Native transport** | Epoll/KQueue I/O structures when used. | Memory behavior changes by transport/OS. |
| **Native TLS** | OpenSSL and corresponding provider buffers. | Handshake bursts can spike native usage. |
| **JNI/library memory** | `malloc`/native C allocations. | Not every allocation shows up in Java metrics. |
| **Mappings/shared libraries** | `mmap`, file-backed pages, loaded libraries. | Virtual/resident accounting differs. |
| **JVM runtime** | GC/native runtime metadata. | Needs headroom outside the heap. |

A TLS request can simultaneously hold Java POJOs, direct `ByteBuf`, native TLS buffers, and kernel socket buffers. Do not treat `ByteBuf.isDirect()==false` as proof that the whole request uses only heap.

### 5.2. TLS/Native Transports and Inference Limits

Switching from NIO to Epoll/KQueue or from JDK TLS to OpenSSL can alter footprint and throughput; **there is no default rule that "native is always faster / uses less RAM."** Valid comparisons must hold concurrency, message sizes, codecs, ciphers, EventLoop counts, allocators, queue limits, and runtime versions constant.

TLS handshake memory also differs from steady state: benchmarks measuring only idle connections can miss peaks when many clients connect and authenticate concurrently.

## 6. Netty PooledByteBufAllocator: Why Doesn't RSS Drop After Release?

### 6.1. The Pool Allocates for Reuse

`PooledByteBufAllocator` can manage arenas, chunks, pages/subpages, size classes, and thread-local caches (exact structure depends on version). Its goal is to lower `malloc`/allocation costs when the application creates millions of small buffers across network I/O.

```mermaid
flowchart TD
    A["Request directBuffer(4096)"] --> B["PooledByteBufAllocator"]
    B --> C{"Pool has suitable region?"}
    C -->|Yes| D["Take reusable region"]
    C -->|No| E["Allocate backing chunk"]
    E --> D
    D --> F["ByteBuf refCnt=1"]
    F --> G["Handler/codec/outbound"]
    G --> H["release → refCnt=0"]
    H --> I["Return region to pool/cache"]
    I --> C
    I -. "Backing pages may remain resident" .-> J["RSS has not dropped"]
```

**Releasing does not mean immediately returning memory to the OS.** A buffer region may no longer serve an active request, yet the chunk stays inside the pool to satisfy the next traffic wave. That is **valid pool retention**, not inherently a memory leak.

### 6.2. Active Payload Bytes Are Not Reserved Chunks

Hypothetical example: a pool has 64 MiB of backing chunks from a past traffic peak, while only 8 MiB of message payloads are currently in use. Depending on Netty allocator/version:

- Allocator used/direct metrics may still report close to the managed backing capacity.
- Active allocations may already have dropped substantially.
- RSS may retain pages that were previously touched.
- The next traffic wave can reuse them without spiking native allocations.

This illustrates separating **reserved/reusable** from **active/leaked**, not a fixed Netty ratio.

### 6.3. Comparing Retention, Fragmentation, Leaks, and Backlogs

| Phenomenon | Signal | Interpretation |
| --- | --- | --- |
| Pool retention | Active references drop; chunks keep getting reused. | Likely valid caching. |
| Fragmentation/size-class overhead | Backing exceeds total needed payload. | Measure sizing and allocation patterns. |
| Reference leak | Active references never drop; usage climbs long-term. | Inspect missing releases. |
| Work backlog | In-flight/queues rise with latency. | Memory has valid owners, yet pressure is too high. |
| Unbounded queues | Heap copies/retained direct buffers grow unchecked. | Missing admission control, not just allocator tuning. |

Creating too many EventLoop/worker threads can enlarge memory footprint via stacks and caches. Conversely, cutting threads too far can slow I/O and grow backlogs. Choose configuration via metrics rather than a rigid formula.

## 7. ByteBuf: Payload Location and Ownership Are Two Different Questions

### 7.1. isDirect and refCnt Answer Different Questions

- `buf.isDirect()`: does the buffer payload belong to direct memory as defined by Netty?
- `buf.refCnt()`: how many valid references are currently held?
- `buf.capacity()`: logical capacity of the `ByteBuf`.
- `buf.readableBytes()`: logical bytes written and not yet consumed.
- `buf.alloc()`: allocator attached to the buffer.

A `ByteBuf` with 4 MiB capacity and only 100 readable bytes does not mean it occupies only 100 bytes of backing allocation. Conversely, a small-capacity pooled `ByteBuf` can belong to a large shared chunk.

```java
ByteBuf direct = PooledByteBufAllocator.DEFAULT.directBuffer(32);
try {
    assert direct.isDirect();
    assert direct.refCnt() == 1;
    direct.writeBytes(new byte[] {1, 2, 3, 4});
    assert direct.readableBytes() == 4;
} finally {
    direct.release();
}
```

### 7.2. Methods for Creating Views and Copies

| API | Copies Bytes? | Increments Reference? | Consequence |
| --- | --- | --- | --- |
| `ByteBuf b = a` | No. | No. | Two variables, same owner/lifetime. |
| `slice()` | No. | No. | View sharing backing storage. |
| `duplicate()` | No. | No. | Separate indices, does not extend lifetime. |
| `retainedSlice()` | No. | Yes. | New consumer must release. |
| `retainedDuplicate()` | No. | Yes. | Shares data, adds reference. |
| `copy()` | Yes. | Copy has its own ownership. | Costs CPU/memory, independent data. |
| `nioBuffer()` | NIO view/representation per contract. | Does not grant a new Netty ownership. | Keep parent `ByteBuf` alive while using view. |

**Never use an NIO view after its parent `ByteBuf` has been released**. A pooled direct region can be reused for another connection. If a library consumes a `ByteBuffer` asynchronously, keep the parent reference alive until the library finishes or copy the payload per contract.

### 7.3. Do Not Assume Direct ByteBuf Has a Backing byte[]

```java
byte[] snapshot = new byte[buf.readableBytes()];
buf.getBytes(buf.readerIndex(), snapshot);
```

This snippet works for both heap and direct and produces an independent heap copy. Avoid calling `buf.array()` unchecked: direct buffers normally do not expose an array; even when `hasArray()` is true, you must account for `arrayOffset()` and `readerIndex()`.

## 8. Reference Counting in ChannelPipeline

### 8.1. SimpleChannelInboundHandler Auto-Releases Accepted Messages

`SimpleChannelInboundHandler<ByteBuf>` auto-releases accepted input after `channelRead0()` by default:

```java
public final class InspectHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        int size = msg.readableBytes();
        // Do not keep message after callback.
        recordSize(size);
    }

    private void recordSize(int bytes) {
        // Only update lightweight metrics.
    }
}
```

Do not call `msg.release()` manually here; the base handler does it. Messages **not matching the type** are forwarded automatically without auto-release there. With `ChannelInboundHandlerAdapter` overridden to consume without forwarding, the application must release.

### 8.2. Echoing the Same Direct ByteBuf Requires Retain

```java
public final class EchoHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ctx.writeAndFlush(msg.retain());
    }
}
```

The inbound reference is auto-released, while outbound owns the retained reference until writing/cleanup completes. Never release the same buffer again right after `writeAndFlush` once ownership has transferred to the pipeline.

If the TCP protocol requires a length prefix, add an outbound encoder in the right position; if TLS is used, ensure `SslHandler` sits on the outbound path. Valid ownership **does not prove** bytes reached the peer or that the peer application processed them.

### 8.3. Async Workers: Copy or Retain a Separate Reference

**Wrong:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    workers.execute(() -> process(msg)); // Input may already be auto-released.
}
```

**Copying to a heap snapshot:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot);

    try {
        workers.execute(() -> process(snapshot));
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        ctx.close();
    }
}
```

**Retaining direct memory without copying:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf owned = msg.retainedDuplicate();
    try {
        workers.execute(() -> {
            try {
                processReadOnly(owned);
            } finally {
                owned.release();
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        owned.release();
        ctx.close();
    }
}
```

`workers` is an application-provided bounded executor; `process(byte[])`/`processReadOnly(ByteBuf)` are illustrative methods. Production also needs cleanup when tasks are cancelled before running, timeouts, shutdown, and protecting data shared across threads.

**Copying raises heap pressure; retaining extends direct lifetime.** Both require bounding in-flight requests and queues to avoid memory exhaustion.

## 9. Memory Limits: Heap, JVM Direct, and Netty Allocator

### 9.1. Commonly Seen Settings

| Setting | Effective Scope | What Not to Misunderstand |
| --- | --- | --- |
| `-Xms` and `-Xmx` | Initial/maximum JVM heap. | Not a process-wide limit. |
| `-XX:MaxDirectMemorySize=...` | Budget for direct buffers under JVM/JDK mechanism. | Does not cap all native/JNI/TLS allocations. |
| `-Xss` | Stack size per Java thread. | Does not cap total thread count. |
| `-XX:MaxMetaspaceSize=...` | Metaspace cap if set. | Setting too low can trigger class metadata errors. |
| `-XX:NativeMemoryTracking=summary` | Enables HotSpot NMT summary for inspection. | Not a memory limit and carries runtime cost. |
| Netty system properties for allocator/direct memory | Affects certain Netty allocation paths. | Defaults and accounting depend on Netty/JDK/platform. |

**Illustrative** JVM startup example:

```bash
java \
  -Xms256m \
  -Xmx384m \
  -XX:MaxDirectMemorySize=256m \
  -XX:NativeMemoryTracking=summary \
  -jar netty-service.jar
```

Verify with your exact JDK, Netty version, transport, TLS provider, and environment memory limits. Do not copy these flags into production without budgeting the process.

### 9.2. Beware Netty Direct Memory Accounting

Not every Netty direct allocation is necessarily allocated/tracked identically to `ByteBuffer.allocateDirect()` across all versions. Some paths may use no-cleaner allocations or Netty's own tracking/limit mechanisms. Certain versions support properties such as `io.netty.maxDirectMemory`, yet **never assume** `-XX:MaxDirectMemorySize` strictly caps the combined memory of Netty, OpenSSL, and all JNI libraries.

Proper procedure:

1. Verify the Netty/JDK versions, OS, allocator, and native transport in use.
2. Verify effective JVM flags alongside applied Netty properties.
3. Observe Netty allocator, Java NIO direct pools, NMT, and RSS under the same workload.
4. Budget using **actual container/process limits**, leaving margin for native overhead.
5. Test how the system rejects/sheds load when hitting resource thresholds, rather than only bumping limits.

### 9.3. Example 1 GiB Container Budget

**Hypothetical planning table**, not automatic JVM limits enforced per region:

| Budget Item | Example Allocation |
| --- | ---: |
| Heap max | 384 MiB |
| Direct buffers / allocator backing budget | 256 MiB |
| Metaspace + code cache | 96 MiB |
| Thread stacks + JVM internal threads | 64 MiB |
| Native TLS/JNI/transport + other | 96 MiB |
| Reserve / OS / cgroup accounting margin | 128 MiB |
| **Total planned** | **1,024 MiB (1 GiB)** |

This is merely a **pre-measurement allocation plan**, not a guarantee that `memory.used` stays inside each cell. Thread counts, TLS handshake peaks, `mmap`, fragmentation, off-pool direct allocations, and cgroup kernel/file cache can invalidate estimates. With a 1 GiB limit, leave sufficient headroom after measuring at peak workload.

## 10. Heap OOME, Direct Allocation Error, and OOMKilled Differ

### 10.1. Three Symptom Groups

| Symptom | Possible Consequence | Diagnostic Path |
| --- | --- | --- |
| `OutOfMemoryError: Java heap space` | Heap cannot allocate more objects. | Heap dumps, GC, queue/POJO allocations. |
| `OutOfMemoryError: Direct buffer memory` | JDK direct buffer path hit limit or failed to allocate. | Direct buffer pool, JDK direct limit, RSS. |
| Netty direct allocation error | Direct allocator/path failed to allocate. | `refCnt`, active allocations, Netty limits, and pool metrics. |
| Process **OOMKilled**, no Java exception | Kernel/cgroup kill due to overall memory pressure. | cgroup `memory.events`, runtime/kernel logs. |
| Native `malloc` failure / JVM fatal error | Native allocations failed. | Fatal error logs, native libs, OS limits, NMT. |
| Heap stable while RSS keeps climbing | Direct pool, TLS/JNI, thread stacks, mappings, backlogs. | OS maps, NMT, allocator metrics, thread counts. |

**The same phrase "out of memory" does not share the same root cause.** Increasing `-Xmx` can fix a heap OOME when headroom exists, yet shrinks the remaining native memory available inside a fixed container.

### 10.2. Conclusions to Avoid

- Low heap used does not rule out native leaks, pool reservations, or `OOMKilled`.
- High RSS does not automatically prove a Netty reference-count leak.
- Low direct buffer pool metrics do not prove low native allocations.
- A long GC pause does not prove heap caused RSS growth.
- A high `MaxDirectMemorySize` does not make an unbounded worker queue safe.

## 11. Observing the Right Categories with the Right Tools

### 11.1. Heap/JVM Metrics

In environments with JMX/Micrometer/JFR, you can track:

- Heap used/committed/max; allocation rate, GC pauses.
- Metaspace/code cache, thread counts, and class loading.
- Java NIO direct buffer pools via `BufferPoolMXBean`.
- Netty allocator used heap/direct plus counters if supported by your version.
- Process RSS and container memory usage.
- Network in-flight work, pending outbound, decoder cumulation, and queue depths.

Example reading NIO `BufferPoolMXBean`:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "pool=%s count=%d capacity=%d used=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getTotalCapacity(),
        pool.getMemoryUsed()
    );
}
```

These numbers describe **the `BufferPoolMXBean` instances exposed by the JDK**. Some Netty no-cleaner/native allocations, TLS/OpenSSL, or JNI memory **are not necessarily counted completely**. Never treat this sum as "all native RAM used."

### 11.2. Netty Allocator Metrics

```java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

PooledByteBufAllocator allocator =
    PooledByteBufAllocator.DEFAULT;
PooledByteBufAllocatorMetric metric = allocator.metric();

long directBytes = metric.usedDirectMemory();
long heapBytes = metric.usedHeapMemory();

System.out.println("Netty direct allocator=" + directBytes);
System.out.println("Netty heap allocator=" + heapBytes);
System.out.println("direct arenas=" + metric.numDirectArenas());
System.out.println("heap arenas=" + metric.numHeapArenas());
```

This is a common Netty 4.1.x API; verify against your actual version. `usedDirectMemory()` is an **allocator metric** that can reflect chunks/capacity managed by the allocator, not the exact payload bytes held by business handlers. If the system creates multiple allocator instances, measuring a single allocator cannot represent the whole process.

When active allocation/caching metrics are available, correlate them with `refCnt` in code paths, connection counts, in-flight requests, and pending writes.

### 11.3. HotSpot Native Memory Tracking

When the application starts with NMT enabled (on supporting JVMs):

```bash
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
```

These commands are **diagnostic examples**, not steps executed by this lesson. NMT incurs overhead and only tracks allocations instrumented by HotSpot/JVM. It **does not guarantee** covering every `malloc()` from native libraries/JNI or all direct regions allocated by custom mechanisms.

### 11.4. Monitoring on Linux/Containers

```bash
# Process resident memory, virtual memory, and thread count.
ps -o pid,rss,vsz,nlwp,comm -p <pid>

# Aggregated view of process memory pages.
cat /proc/<pid>/smaps_rollup

# Example files when using cgroup v2.
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
```

Permissions, paths, units, and accounting vary across OS/cgroup/runtime. RSS is resident pages associated with the process; `memory.current` is cgroup usage that may include kernel memory/file cache. When a process is `OOMKilled`, **`memory.events` and kernel/container runtime logs** usually explain the cause far better than a heap graph.

### 11.5. Minimum Dashboard Checklist

| Group | Metrics | Question to Answer |
| --- | --- | --- |
| Heap/GC | used, committed, max, allocation rate, GC pauses | Is heap running out of headroom? |
| NIO direct | direct buffer count/capacity/used | What direct memory does the JDK see? |
| Netty allocator | used direct/heap, arenas/cache/active if available | Is the pool growing from traffic or held references? |
| Network | active/idle channels, pending outbound | Are slow consumers piling up buffers? |
| Application | in-flight, executor queues, payload sizes | Is copying/retaining happening unboundedly? |
| JVM native | thread count, NMT categories, metaspace | Where is off-heap memory other than direct sitting? |
| OS/cgroup | RSS, `memory.current`, `memory.events` | Is the process/container nearing its limit? |
| Quality | p50/p95/p99, successful throughput, timeouts | Are resources trading off against latency? |

## 12. TCP/UDP/TLS Create Different Memory Pressures

### 12.1. TCP Decoder Cumulation: Incomplete Data Still Must Be Retained

TCP is a **byte stream**; one read may receive half a frame. `ByteToMessageDecoder` can keep a cumulation `ByteBuf` until the frame is complete. If a peer advertises a 1 MiB frame yet sends only a few bytes, the decoder may continue holding the incomplete input for that connection.

With tens of thousands of slow-sending peers, **memory held by incomplete frames** can become an issue even at low application throughput. You need:

- Maximum frame length and validation before large allocations.
- Deadlines to receive complete header/body, plus idle policies.
- Limits on cumulation bytes, active connections, and in-flight requests.
- Observability for malformed/incomplete frames and timeouts.

`markReaderIndex()/resetReaderIndex()` ensures correctness when the parser lacks enough bytes, yet **does not enforce timeouts or shrink a slow peer's memory**.

### 12.2. UDP Packets Are Not TCP Frames

Netty UDP typically delivers a `DatagramPacket` containing `ByteBuf content()` to handlers. Each datagram preserves packet boundaries, yet UDP **does not guarantee delivery or ordering**.

`SimpleChannelInboundHandler<DatagramPacket>` auto-releases received packets after the callback by default; however, if the application copies every payload into an unbounded worker queue, the heap can still grow infinitely even without leaking direct packets.

UDP overload typically needs rate limiting, bounded queues, drop policies, and protocol feedback; TCP-style backpressure does not appear automatically on every UDP workload.

### 12.3. TLS Adds Multiple Buffering Layers

TLS uses both plaintext and ciphertext representations; `SslHandler` may need extra buffers. If choosing an OpenSSL provider, native allocations may sit outside Java heap and Netty direct allocator metrics. TLS handshake bursts also have a different footprint than steady state.

When measuring, hold constant ciphers, certificate verification, TLS provider, payloads, concurrent handshakes, timeouts, and connections. Never disable TLS validation to "save memory"; tune concurrency, queue/connection quotas, and capacity planning instead.

## 13. Backpressure: Properly Releasing Inbound Is Still Not Enough

### 13.1. When Clients Read Slowly

If a producer creates responses faster than a TCP client can read them, pending outbound bytes accumulate. Netty provides `isWritable()` and `channelWritabilityChanged()`; a TCP server can configure:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

These are **backpressure signal thresholds**, not a hard cap on total direct/heap/RSS. The application can still call write after the channel becomes unwritable, so bounded queues, producer throttling, and deadlines are needed.

```mermaid
flowchart LR
    A["TCP request"] --> B["Decoder / frame cap"]
    B --> C["Business handler"]
    C --> D["Bounded worker queue"]
    D --> E["Response producer"]
    E --> F["Netty outbound buffer"]
    F --> G["TCP socket / peer"]
    F -. "isWritable=false" .-> H["Pause/throttle producer"]
    H -. "Conditional resume" .-> E
    D -. "Overload" .-> I["Reject/timeout/admission control"]
```

### 13.2. Accounting Backlogs by Layer

| Backlog | Where Is Memory Held? | Bounding Mechanism |
| --- | --- | --- |
| Incomplete TCP frames | Decoder `ByteBuf`/cumulation. | Frame size, timeouts, connection caps. |
| Business in-flight | Heap metadata, copies/retained payloads. | Counts/bytes/deadlines. |
| Worker executor queue | Java task objects and captured data. | Bounded queue, rejection. |
| Netty outbound pending writes | Heap/direct buffers and outbound entries. | Watermarks + throttling. |
| TLS handshakes | Heap/direct/native per provider. | Concurrent handshake quotas and timeouts. |
| Kernel socket buffers | Kernel/cgroup memory. | Socket tuning per measurements, connection limits. |

`WriteBufferWaterMark` does not directly bound a pending-request map, nor does a bounded business executor queue cap direct memory if a single response is huge.

### 13.3. Do Not Block the EventLoop to "Wait for Free Memory"

`Thread.sleep()`, `Future.get()`, or `ChannelFuture.sync()` inside a handler can block the EventLoop shared across many Channels, delaying I/O and timeouts and worsening backlogs. Use listeners/events, bounded offloading, or lightweight scheduling; **never busy-wait** until `isWritable()==true`.

## 14. Capacity Estimation from Request Count and Memory per Request

### 14.1. Mental Model, Not a Hard Limit

A general model:

\[
M_{\text{process}} \approx M_{\text{heap}} +
M_{\text{direct backing}} +
M_{\text{other JVM native}} +
M_{\text{thread stacks}} +
M_{\text{TLS/JNI}} +
M_{\text{mappings and overhead}}
\]

This is a list of **conceptually distinct consumers**, not an invitation to add overlapping metrics (for instance, native tracking already includes part of direct buffers).

A retained payload estimate:

\[
M_{\text{payload in-flight}} \approx
N_{\text{in-flight}} \times
B_{\text{avg retained/request}}
\]

For example, 20,000 requests each retaining an 8 KiB heap snapshot yields around **156 MiB** of payload, excluding object metadata, queues, pooling, TLS, and OS overhead. If the original direct buffers are also retained concurrently, memory grows in both regions.

### 14.2. Little's Law and the Latency Chain Reaction

In a relatively steady state:

\[
L \approx \lambda W
\]

- \(L\): average number of requests in the system.
- \(\lambda\): arrival/completion rate in steady state, requests/second.
- \(W\): average time a request spends in the system, seconds.

At roughly 8,000 requests/s with 0.25 s average latency, roughly 2,000 requests are in-flight. When downstream slows to 2.5 s without reducing offered load, the number of requests holding buffers can surge dramatically.

**Do not rely on Little's Law to guarantee memory safety once the system is overloaded and queues become unstable.** Enforce admission control/in-flight caps before memory exceeds budget.

### 14.3. Memory per Channel Is a Distribution, Not a Constant

An idle TCP connection need not hold full-size buffers; yet the Channel, pipeline handlers, session/TLS state, timers, socket resources, and partial caches still exist. When connections become active or clients read slowly, memory can jump sharply.

Measure separately:

1. 50,000 idle connections with minimal traffic.
2. A set of active connections handling large payloads.
3. TLS handshake bursts.
4. Slow-reader/slow-sender workloads.
5. Recovery after a traffic peak when the pooled allocator retains reusable regions.

Multiplying one idle connection's memory by connection count is **insufficient** to estimate peak-throughput footprint.

## 15. Investigation Workflow: RSS Climbs While Heap Remains Steady

### 15.1. Systematic Order of Checks

1. **Confirm the symptom:** RSS/cgroup rises—what are Java heap used/committed doing? Did the JVM throw OOME or did the OS `OOMKilled` it?
2. **Compare against baseline:** when did it start? Did JDK, Netty, TLS, transport, connection count, queues, or payloads change?
3. **Measure Netty allocator:** used direct/heap, arenas/caches, active counts if available; compare across multiple load cycles.
4. **Measure JVM NIO direct:** `BufferPoolMXBean` and JDK direct memory settings.
5. **Measure remaining native:** NMT, thread count, metaspace, TLS/JNI, and OS mappings.
6. **Measure backlogs:** decoder cumulation, pending outbound bytes, in-flight requests, business queues.
7. **Audit ownership:** `retain()`/`release()`, failed writes, timeouts, cancellations, and channel close.
8. **Separate pool retention from leaks:** after draining, do active buffers return to zero? Is the pool reusing effectively?
9. **Make small, controlled changes:** frame caps, queue bounds, direct limits, thread counts, connection limits.
10. **Re-measure:** successful throughput, p99, heap/direct/native/RSS, timeouts/errors, and memory margin.

### 15.2. Common Symptom Table

| Signal | First Suspect | How to Verify |
| --- | --- | --- |
| Heap used climbs with RSS | Java objects/queue backlog or heap leak. | Heap dump, allocation profiler, GC logs. |
| Heap steady, direct allocator climbs with active buffers | Retained `ByteBuf`, pending writes, connection growth. | `refCnt` lifecycle, in-flight, outbound queues. |
| Direct metric high after peak, active allocations low | Pool retention/reuse. | Run several peak/drain cycles; check for plateau. |
| NIO direct metric low yet RSS high | Native paths outside JVM direct MXBean. | NMT, TLS/JNI, OS mappings, Netty allocator. |
| NMT does not explain full RSS | Untracked native `malloc`/file maps/shared pages. | OS/cgroup accounting, library profiling. |
| RSS spikes during TLS handshake bursts | Concurrent native TLS allocations. | Provider/concurrency/memory peaks. |
| `OOMKilled` with no Java OOME | cgroup memory usage hit limit. | `memory.events`, OS logs. |
| Direct OOME when clients read slowly | Producer not throttling, pending outbound grows. | `isWritable`, watermarks, queues. |
| Thread count spikes | Thread stacks/native overhead. | Thread dumps/executor configuration. |

### 15.3. Investigation Case

A server shows heap used ~250 MiB, Netty pooled direct climbing from 96 to 300 MiB, and RSS climbing from 550 to 850 MiB; connections rose from 5,000 to 25,000 while many clients read responses slowly.

**Do not immediately conclude "Netty leaked 204 MiB."** The pool may need extra chunks to serve load; pending outbound may also hold many validly owned buffers for too long. First check active allocations, request/backpressure metrics, and drain duration. If active allocations drop while the pool plateaus and reuses well, lean toward valid retention. If active references keep rising even with zero requests, hunt for missing releases.

## 16. Testing with EmbeddedChannel and Allocators

`EmbeddedChannel` verifies **lifetime and backing storage type**, not real native RSS/kernels or real TCP performance. The examples below use Netty 4.1.x and JUnit 5; each test class is standalone.

### 16.1. Test 1 — Heap and Direct Allocation

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class HeapDirectAllocationTest {
    @Test
    void allocatorCreatesHeapAndDirectData() {
        ByteBuf heap = PooledByteBufAllocator.DEFAULT.heapBuffer(128);
        ByteBuf direct = PooledByteBufAllocator.DEFAULT.directBuffer(128);
        try {
            assertFalse(heap.isDirect());
            assertTrue(direct.isDirect());
            assertEquals(1, heap.refCnt());
            assertEquals(1, direct.refCnt());

            heap.writeInt(123);
            direct.writeInt(123);
            assertEquals(heap.getInt(0), direct.getInt(0));
        } finally {
            heap.release();
            direct.release();
        }
    }
}
```

This test does not prove `release()` lowers RSS: a pooled allocator can retain backing chunks.

### 16.2. Test 2 — retainedDuplicate Keeps Direct Data Alive

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RetainedDirectBufferTest {
    @Test
    void viewSurvivesOriginalRelease() {
        ByteBuf original = Unpooled.directBuffer(16);
        original.writeBytes(new byte[] {10, 20, 30});
        ByteBuf view = original.retainedDuplicate();

        try {
            assertEquals(2, original.refCnt());
            original.release();

            assertEquals(1, view.refCnt());
            assertEquals(20, view.getUnsignedByte(1));
        } finally {
            view.release();
        }
        assertEquals(0, original.refCnt());
    }
}
```

`retainedDuplicate()` preserves lifetime, yet **does not copy the payload** and does not make shared memory thread-safe.

### 16.3. Test 3 — Auto-Releasing Direct Input

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class DirectAutoReleaseTest {
    @Test
    void inboundDirectBufferIsReleased() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    assertTrue(msg.isDirect());
                    assertEquals(3, msg.readableBytes());
                }
            }
        );

        ByteBuf input = Unpooled.directBuffer(3);
        input.writeBytes(new byte[] {1, 2, 3});
        try {
            ch.writeInbound(input);
            assertEquals(0, input.refCnt());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

With default `SimpleChannelInboundHandler<ByteBuf>`, the base class releases the received input after the callback; the test must not release the same input again.

### 16.4. Test 4 — Outbound Receives a Separate Reference

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class DirectOutboundOwnershipTest {
    @Test
    void retainedEchoLivesUntilOutboundRelease() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    ctx.writeAndFlush(msg.retain());
                }
            }
        );

        ByteBuf input = Unpooled.directBuffer(4);
        input.writeBytes(new byte[] {5, 6, 7, 8});

        try {
            ch.writeInbound(input);
            ByteBuf outbound = ch.readOutbound();
            assertNotNull(outbound);
            try {
                assertTrue(outbound.isDirect());
                assertEquals(1, outbound.refCnt());
                assertEquals(7, outbound.getUnsignedByte(2));
            } finally {
                outbound.release();
            }
            assertEquals(0, input.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

`EmbeddedChannel` stores outbound `ByteBuf` instances in an internal queue, so the test must release objects retrieved via `readOutbound()`. Do not use this test to conclude the TCP kernel received the bytes.

### 16.5. Test 5 — copy Creates Independent Data

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class DirectCopyTest {
    @Test
    void copyingPayloadSeparatesDataMutation() {
        ByteBuf original = Unpooled.directBuffer(4);
        original.writeBytes(new byte[] {1, 2, 3, 4});
        ByteBuf copy = original.copy();

        try {
            original.setByte(0, 99);
            assertEquals(99, original.getUnsignedByte(0));
            assertEquals(1, copy.getUnsignedByte(0));
        } finally {
            original.release();
            copy.release();
        }
    }
}
```

A `copy()` has an independent data region, though the specific heap/direct type of the copy depends on allocator/implementation; do not assume `copy` always moves bytes onto the heap.

### 16.6. Additional Integration/Load Tests

Tests needed beyond `EmbeddedChannel`:

1. TCP workloads comparing pooled direct vs. pooled heap with identical payload/transport.
2. 20,000+ idle connections compared against a set of active connections.
3. Slow-reading clients causing pending outbound bytes to grow.
4. TLS handshake bursts; comparing native providers where applicable.
5. Leak detector in an isolated test with an intentionally retained buffer, followed by fixing the release.
6. Multiple load-ramp/drain cycles: inspecting active allocations, pool reuse, and RSS.
7. Staging containers with limits close to production, observing `OOMKilled`.
8. NIO vs. native transports with identical thread count, TLS, allocator, and options.

Never run intentional leak experiments in production. Benchmarks must control offered load, p95/p99, success rate, and native metrics rather than measuring throughput for just a few seconds.

## 17. Anti-Patterns in Memory Allocation

| Anti-Pattern | Why Is It Wrong? | Remedy |
| --- | --- | --- |
| "Heap is 50% free, cannot OOM" | Ignores direct/native/cgroup. | Measure the whole process/container. |
| Raising `-Xmx` right up to the limit | Insufficient native headroom. | Budget and reserve headroom. |
| Raising direct limit to fix a leak | Leak/backlog persists; RSS may climb higher. | Fix ownership, enforce quotas. |
| Treating RSS not dropping immediately as a leak | Pool keeps chunks for reuse. | Measure active refs vs. pool reserved. |
| Treating Netty allocator metrics as all native | Misses TLS/JNI/stacks/mmap. | NMT/OS + provider metrics. |
| Treating `BufferPoolMXBean` as total Netty direct | Other allocation paths exist. | Cross-check Netty allocator/RSS. |
| Calling `System.gc()` instead of `release()` | Does not guarantee proper `refCnt`/native cleanup. | Explicit ownership. |
| Using `buf.array()` on direct buffers | May not expose an array. | Copy via `getBytes()` when needed. |
| Keeping an NIO view after releasing `ByteBuf` | Backing memory may be reused by pool. | Retain parent reference or copy. |
| Auto-releasing then offloading raw `ByteBuf` | Use-after-release. | Copy or retain with `finally` release. |
| Both `writeAndFlush` and releasing same reference | Double-release/use-after-free. | Transfer ownership cleanly. |
| Unbounded worker queue | Copies/retained payloads accumulate. | Bounded executor + deadlines. |
| TCP decoder without frame limits | Slow clients retain large cumulation. | Frame caps, timeouts. |
| Continuing to write despite `isWritable()==false` | Pending direct memory climbs. | Throttling and admission control. |
| Native/TLS tuning without measuring handshake peaks | Misses memory bursts. | Test peak concurrency. |

## 18. Hands-On Practice and Self-Check Questions

### 18.1. Exercise A — Categorizing Resources for a Request

Design a TCP+TLS server receiving length-prefixed JSON, decoding POJOs, calling a DB, and building a response. Document for each step: which heap/direct/native/kernel region holds data, who owns the buffer, when it is released, and which metrics are observable. Distinguish TLS plaintext/ciphertext, decoder cumulation, Java objects, worker tasks, and outbound buffers.

### 18.2. Exercise B — Pool Retention

In a bounded test, allocate many `PooledByteBufAllocator.DEFAULT.directBuffer(8192)` buffers, release them all, and observe `usedDirectMemory()` and RSS before/during/after. Repeat to observe pool reuse. Explain why RSS need not return to baseline and what signals actually suggest a leak.

### 18.3. Exercise C — Container Budget

Given a 1 GiB container, 384 MiB max heap, 10,000 TCP channels, TLS handshake bursts, and 200 MiB pending outbound. Propose connection caps, frame limits, bounded worker queues, timeouts, and native headroom. Use staging to measure `memory.current`, RSS, heap/direct, p99, and error rate, then refine the budget.

### 18.4. Exercise D — Reference Counting

Create an `EmbeddedChannel` verifying: direct input is auto-released; retained outbound buffers are released by the consumer; `retainedDuplicate` preserves lifetime; `copy` isolates data. Add executor rejection and timeouts to prove single-release cleanup.

### 18.5. Exercise E — High RSS, Steady Heap

Readings: heap used 220 MiB, Netty pooled direct 250 MiB, RSS 900 MiB, NMT tracked native 300 MiB, `BufferPoolMXBean` direct 20 MiB. Explain why **you cannot simply add** these values and outline an investigation plan for missing native memory, shared pages, TLS/JNI, pool retention, and in-flight buffers.

### 18.6. Self-Check Questions

1. Is direct memory completely separate from native memory?
2. Why does `-Xmx` not cap process RSS?
3. How do heap `ByteBuf` and direct `ByteBuf` differ?
4. Are pooled and direct the same property?
5. Does releasing a direct pooled `ByteBuf` force RSS to drop immediately?
6. How do active allocation, pool reservation, fragmentation, and reference leaks differ?
7. Does `MaxDirectMemorySize` block all OpenSSL/JNI `malloc` calls?
8. Why might NIO `BufferPoolMXBean` undercount Netty memory?
9. Does NMT guarantee tracking every `malloc` in native libraries?
10. Do RSS and cgroup `memory.current` share the same definition?
11. Why can increasing `-Xmx` trigger `OOMKilled` inside a container?
12. How do `ByteBuf.isDirect()` and `ByteBuf.refCnt()` answer different questions?
13. Why does `nioBuffer()` not grant a separate Netty reference for the view?
14. How do `copy()` and `retainedDuplicate()` differ regarding backing bytes?
15. When `SimpleChannelInboundHandler` echoes an input `ByteBuf`, where is `retain` needed?
16. How can a slow-reading TCP client cause direct memory to grow?
17. Why can UDP auto-released packets still trigger heap OOM with an unbounded queue?
18. How do TLS/OpenSSL and Epoll/KQueue affect off-heap footprint?
19. Why measure connections, in-flight work, pending bytes, and allocator memory together?
20. What can `EmbeddedChannel` verify, and what can it not verify regarding native RSS?
21. When a process is `OOMKilled` with no Java exception, where do you look for evidence?
22. When benchmarking heap vs. direct, which variables must be held constant?

**Conclusion:** Heap memory, direct memory, and native memory are **related perspectives on the same JVM/Netty process**; direct usually belongs to native/off-heap. Heap holds GC-managed Java objects, direct holds many off-heap I/O payloads, while native footprint also includes thread stacks, metaspace, JIT, TLS/JNI, native transports, and other components. To build a resilient system, **manage `refCnt` properly, understand that pooled allocators retain memory for reuse, bound backlogs, measure heap/direct/RSS/cgroup with accurate semantics, and leave native headroom**. Never look only at a heap dashboard or bump a memory limit and assume the issue is solved.
