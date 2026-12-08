# Distinguishing Buffers Still in Use from Memory Retained by the Pool for Reuse

## 1. An Easily Misunderstood Phenomenon: Everything Was Released, Yet Direct Memory Remains High

A Netty gateway receives heavy TCP traffic during peak hours. In the handlers, the team called `release()` properly or used `SimpleChannelInboundHandler<ByteBuf>` to auto-release inputs. Once traffic subsides, active connections and in-flight requests return to low levels, yet the process memory chart stays elevated.

The question arises: **is this a memory leak, or is this how Netty retains memory for reuse?**

Either can happen. However, a common mistake is conflating three distinct things:

1. **A buffer still being used by the application:** there is still a valid data owner or an unreleased reference.
2. **Memory returned to the allocator/pool:** the application no longer owns that buffer, yet the allocator may keep the physical memory region to serve future allocation requests.
3. **Memory returned to the JVM, native allocator, or OS:** the memory may no longer sit inside pool structures, yet RSS/committed metrics still depend on multiple layers.

These three events **do not occur simultaneously under a single guarantee**.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, this lesson belongs to the **Memory Allocation** chapter. When building asynchronous clients/servers with Netty, understanding `EventLoop`, `Channel`, codecs, TCP/UDP, `ByteBuf`, reference counting, backpressure, and TLS is essential—but you also need to read memory metrics accurately: has the buffer returned ownership, how much is the pool holding, and how many resources is the process consuming?

**Takeaway to remember from the start:** `refCnt() == 0` means the reference-counted buffer's usage rights have ended per Netty's contract; it **does not force** the allocator to immediately return that region to the OS. Conversely, high memory does not automatically prove a leak, nor does it excuse skipping leak investigation.

## 2. Four Memory Layers That Must Be Kept Separate

To diagnose accurately, look at memory from the application down to the operating system:

```mermaid
flowchart TB
    A["Netty application<br/>ByteBuf with active owner, pending messages, queues"]
    B["ByteBufAllocator / PooledByteBufAllocator<br/>allocation and reuse structures"]
    C["JVM heap / direct and related native memory"]
    D["Process and operating system<br/>RSS, virtual memory, container limit"]
    A --> B --> C --> D
```

| Observation Layer | Key Question | What Must Not Be Inferred |
| --- | --- | --- |
| **Application** | How many messages/bytes truly need to be kept right now? | Cannot infer the pool returned all regions |
| **Reference counting** | Is the reference still valid, and who must release? | `refCnt=0` does not mean RSS drops |
| **Allocator/pool** | How much memory/chunks/caches are managed by the allocator? | Not all of those bytes are live payloads |
| **JVM/OS/container** | How much memory is the process retaining/committing/touching? | Cannot attribute all RSS to Netty `ByteBuf` |

One application may have **few active buffers**, while the allocator retains memory used during prior traffic bursts. Another application may have **many buffers held in unbounded queues**, raising both pool memory and RSS. Both cases show similar total memory graphs, yet require completely different fixes.

### 2.1. "In-Use" Memory Has Multiple Definitions

- **Logical bytes:** sum of `readableBytes()` across messages or payloads currently held.
- **Buffer capacity:** containers accessible to one or more `ByteBuf` instances; capacity can exceed logical bytes.
- **Live allocation:** resources still belonging to allocations not yet freed per the allocator.
- **Pooled retained memory:** memory held by the allocator for reallocation, even when no application buffer currently uses that portion.
- **Process resident memory (RSS):** pages resident in RAM for the process, also including heap, thread stacks, JVM code, native libraries, and many other items.

Do not lump all these quantities under a single "used memory" label. When building dashboards or writing reports, name each metric and measurement source precisely.

## 3. ByteBuf Lifecycle: Live, Released, and Reusable

`ByteBuf` typically implements `ReferenceCounted`. A freshly obtained buffer from an allocator normally has `refCnt() == 1`. An owner can `retain()` to create an additional usage right or `release()` to return the reference it holds.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;

PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
ByteBuf payload = allocator.directBuffer(256, 4096);

try {
    assert payload.refCnt() == 1;

    payload.writeInt(123);
    payload.writeBytes(new byte[] {1, 2, 3});
    // Application still owns payload.
} finally {
    payload.release();
}

// Do not read/write payload after releasing to 0.
assert payload.refCnt() == 0;
```

After the final `release()`:

- That buffer reference is **no longer valid for reading or writing**.
- With a pooled allocator, the backing memory region can be **placed back into reuse structures** instead of being freed immediately to the OS.
- A subsequent allocation may reuse the memory region returned to the pool.
- Never keep a released `ByteBuf` as an application cache "for next time"; caching memory regions is the allocator's job, not the application's via expired references.

### 3.1. Reference Count Is Not Java Variable Count

```java
ByteBuf a = allocator.directBuffer(64);
ByteBuf b = a;

assert a == b;
assert a.refCnt() == 1; // Two Java variables, still only one ownership reference.

a.release();
// b still points to the same wrapper, but must not be used further.
```

Putting a buffer into a `List`, `Map`, or capturing it in a lambda **does not automatically call `retain()`**. If ownership transfers to another consumer, track the exact reference handed over and where its final release occurs.

### 3.2. Retained Views Keep Backing Memory Alive

```java
ByteBuf parent = allocator.directBuffer(1024);
ByteBuf fragment = parent.retainedSlice(0, 128);

parent.release(); // Return parent's reference.

// Backing storage is still kept alive by the retained slice.
assert fragment.refCnt() == 1;

// Consumer uses fragment then returns the final reference.
fragment.release();
```

Once `parent` is released, **do not use `parent` further**. The retained slice owns the lifetime of the shared memory region. A small slice can keep a larger backing allocation from being reused, especially if a consumer holds the slice for a long time.

This is a case where **memory still has a valid owner**, completely different from memory released back to the pool that the pool has not returned to the OS.

## 4. Why Does PooledByteBufAllocator Retain Memory Regions?

Allocating and freeing memory for every packet incurs overhead: OS or runtime allocation, metadata updates, GC pressure, and cross-thread contention. `PooledByteBufAllocator` organizes memory into structures serving multiple allocations so it can be reused instead of continually requesting and returning new regions.

In Netty 4.x, commonly referenced concepts include:

- **Arena:** structure managing allocations in groups, with separate types for heap and direct memory.
- **Chunk:** larger memory region that can be subdivided to serve multiple buffers.
- **Size class / subpage:** way of serving small allocation sizes per internal policy.
- **Thread-local cache:** memory/entries held close to a thread to reduce repeated allocation costs or contention.
- **Allocator metadata:** structures tracking allocations, deallocations, and reuse.

Details of size classes, internal structures, cache settings, chunk size, and arena selection **depend on the Netty version and runtime options**. Never write business logic relying on a fixed chunk layout.

```mermaid
flowchart LR
    A["Allocator issues ByteBuf"]
    B["Available region in cache / arena"]
    C["Backing memory managed by Netty"]
    D["ByteBuf used by application<br/>refCnt = 1+"]
    E["release final reference<br/>refCnt = 0"]
    F["Region reclaimed<br/>for allocator reuse"]
    G["Next allocation<br/>may reuse old region"]
    A --> B
    B --> C --> D --> E --> F --> G
    G --> D
```

**Crucial point:** when the application finishes releasing, the allocator may keep a whole chunk even if only a small slice of it was just freed. Thus, a drop in live buffers **need not produce** a corresponding drop in lower-level memory metrics.

### 4.1. Retaining Memory Is Not a Bug by Default

Pools retain resources to:

1. Avoid repeated allocation overhead when traffic rises again.
2. Reuse memory regions of matching sizes.
3. Reduce contention on allocation paths in multi-event-loop environments.
4. Maintain steady performance under continuous workloads.

Released memory still managed by the pool is a **resource reserved for reuse**, not a live `ByteBuf` the application is permitted to access.

### 4.2. No Guarantee the Pool Returns Memory to the OS When Traffic Drops

Even when a region serves no buffers, returning it to the OS depends on the allocator, how it was allocated, the OS, and fragmentation/retention state. Therefore:

- Do not demand `usedDirectMemory()` drop to 0 immediately after every `release()`.
- Do not demand RSS snap back to pre-peak levels immediately.
- Do not rely on a single `System.gc()` call to judge whether a pool is leaking.
- Do not assume a drop in connection count frees all arenas/chunks.

However, if footprint grows unboundedly across multiple identical load cycles, you must **investigate**, rather than dismissing everything as "normal pooling."

## 5. Heap, Direct, Pooled, and Unpooled: Four Distinct Concepts

Two independent classification axes:

1. **Backing memory location:** Java heap or direct/native.
2. **Allocation management:** pooled or unpooled.

| Allocation Style | Primary Memory Region | Can Released Regions Be Reused? | What to Monitor |
| --- | --- | --- | --- |
| Pooled heap `ByteBuf` | JVM heap | Yes, per pool mechanism | Heap occupancy, GC, and allocator heap metrics |
| Pooled direct `ByteBuf` | Direct/native | Yes, per pool mechanism | Direct memory, RSS, pool metrics |
| Unpooled heap `ByteBuf` | JVM heap | Not via Netty's pool policy | Heap allocation/GC and ownership |
| Unpooled direct `ByteBuf` | Direct/native | Not via Netty's pool policy | Direct allocation cost, lifetime, and memory cleanup |

Example calls:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.Unpooled;

ByteBufAllocator pooled = PooledByteBufAllocator.DEFAULT;

ByteBuf a = pooled.heapBuffer(256, 4096);
ByteBuf b = pooled.directBuffer(256, 4096);
ByteBuf c = Unpooled.buffer(256, 4096);
ByteBuf d = Unpooled.directBuffer(256, 4096);

try {
    // Each buffer has its own owner/lifetime.
    a.writeInt(1);
    b.writeInt(2);
    c.writeInt(3);
    d.writeInt(4);
} finally {
    a.release();
    b.release();
    c.release();
    d.release();
}
```

**Do not equate "direct" with "pooled."** A direct buffer can be unpooled, and a heap buffer can be pooled. Nor should you assume one is always faster: the choice depends on transport, payload size, TLS, codecs, allocation frequency, and container memory limits.

### 5.1. Why Does RSS Not Equal Direct Memory Metrics?

Process RSS comprises many components:

- Touched Java heap.
- Direct buffers and other native regions.
- Thread stacks of event loops and auxiliary threads.
- JIT code cache, class metadata, native libraries.
- TLS providers, native transport libraries, and allocations outside `PooledByteBufAllocator`.
- How the OS manages memory pages, mappings, and reclamation.

Hence, Netty's `usedDirectMemory()` figure **is not** total RSS and is not the sum of all JVM native allocations.

## 6. Live Buffer Bytes vs. Allocated/Retained Pool Bytes

Suppose an application handles 1,000 frames, each with a 256-byte payload. Logical payload is only part of the picture:

- Each `ByteBuf` may have a capacity larger than `readableBytes()`.
- Framing decoders may keep cumulation across multiple TCP reads.
- Encoders/TLS may create intermediate buffers.
- The allocator may round allocations to size classes.
- The pool may retain chunks/caches after all buffers have released.

This is why **you cannot calculate "real memory" merely by summing `readableBytes()` across messages**.

### 6.1. Byte Types That Should Be Tracked Separately

| Label | Practical Definition | Measurement Method |
| --- | --- | --- |
| `inflight_payload_bytes` | Business bytes currently awaiting processing | Counter incremented/decremented by app on request arrival/completion |
| `inflight_write_bytes` | Estimated outbound payload not yet completed | Tracked at write call and future completion |
| `live_buffer_owners` | Number of owners holding `ByteBuf` per app policy | Instrumentation at ownership boundaries |
| `allocator_direct_bytes` | Direct memory metric per allocator | `PooledByteBufAllocatorMetric.usedDirectMemory()` |
| `allocator_heap_bytes` | Heap memory metric per allocator | `PooledByteBufAllocatorMetric.usedHeapMemory()` |
| `process_rss_bytes` | Resident memory of the whole process | OS/container monitoring |

Do not **add** these metrics together to get "total memory": several entries represent overlapping regions. For example, pending outbound data may already live inside memory reported by allocator metrics.

### 6.2. Example of the Same Graph with Two Different Causes

**Case A — pool retaining for reuse:**

- Outstanding requests drop back to baseline.
- Handlers/timers/queues hold no references to completed payloads.
- Associated `ByteBuf` instances were released per contract.
- Allocator-managed memory stays high or drops slowly.
- Subsequent similar load cycles do not grow footprint unboundedly.

**Case B — application still holding buffers:**

- Pending request queues or maps grow steadily.
- `retainedSlice`, `ByteBuf`, or `DatagramPacket` instances lack cleanup on timeout/close.
- Outstanding references or payload bytes climb alongside memory.
- Traffic returns to baseline, yet references remain held.
- Over multiple cycles, footprint keeps climbing and leak detector warnings may appear.

Looking at a direct memory graph alone is **insufficient** to tell Case A from Case B.

## 7. Reading PooledByteBufAllocatorMetric Properly

In Netty 4.x, `PooledByteBufAllocator` provides aggregate metrics via `PooledByteBufAllocatorMetric`. Example:

```java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

public final class AllocatorMemorySnapshot {
    public static void print(PooledByteBufAllocator allocator) {
        PooledByteBufAllocatorMetric metric = allocator.metric();

        System.out.println(
            "allocator.usedDirectMemory = " + metric.usedDirectMemory());
        System.out.println(
            "allocator.usedHeapMemory = " + metric.usedHeapMemory());
        System.out.println(
            "allocator.numDirectArenas = " + metric.numDirectArenas());
        System.out.println(
            "allocator.numHeapArenas = " + metric.numHeapArenas());
        System.out.println(
            "allocator.numThreadLocalCaches = " + metric.numThreadLocalCaches());
    }
}
```

Each question requires its own interpretation:

| Metric | Useful Meaning | What It Is Not |
| --- | --- | --- |
| `usedDirectMemory()` | Estimated direct memory managed/reported by the allocator per implementation | Sum of `readableBytes` of live `ByteBuf`s |
| `usedHeapMemory()` | Estimated heap memory managed/reported by the allocator | Total live Java heap objects in the process |
| `numDirectArenas()` | Number of arenas dedicated to direct allocations | Number of connections/clients |
| `numHeapArenas()` | Number of arenas dedicated to heap allocations | Number of busy threads |
| `numThreadLocalCaches()` | Number of recorded thread-local caches | Number of unreleased `ByteBuf`s |

Be careful: **exact semantics, precision, and potential unsupported sentinels** depend on Netty version/implementation. Usage figures from allocator metrics can include memory held by the pool, including reusable regions; they **are not application-level ownership counters**. Some metric APIs may return a sentinel like `-1` when unsupported.

### 7.1. Taking a Snapshot in a Netty Process

```java
PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;

AllocatorMemorySnapshot.print(allocator);

ByteBuf buffer = allocator.directBuffer(1024, 4096);
try {
    buffer.writeInt(42);
    AllocatorMemorySnapshot.print(allocator);
} finally {
    buffer.release();
}

AllocatorMemorySnapshot.print(allocator);
```

**Do not assert that the post-`release()` snapshot must equal the pre-allocation snapshot.** The pool might allocate a new chunk or reuse an existing region; metrics may stay flat, rise, or shift depending on implementation logic. What you can assert is that **the just-released buffer reference is no longer valid**.

In real applications, collect snapshots from a managed metrics system at reasonable intervals; never log continuously inside `channelRead()`, as logging adds overhead and can stall event loops.

### 7.2. Arena-Level Metrics Can Add Context

Arena, chunk, and allocation-size metric APIs can supply extra insight into allocation/reuse activity in a specific Netty version. However:

- **Active allocations** do not equal connection count.
- **Active bytes** per arena metrics do not necessarily equal total application readable payload.
- Do not depend on fixed size-class names or chunk formulas across versions.
- A snapshot at time T may be mutating concurrently across active event loops.

Good analysis requires **time series and accompanying workload metrics**, not printing one metric line when an RSS spike is spotted.

## 8. Properly Released Yet Retained by the Pool: Illustrative Timeline

Suppose at process start the allocator has not yet claimed a region needed for a certain allocation size. During a traffic surge, it allocates additional memory to serve many `ByteBuf` instances. Once traffic drops, buffer ownership is returned, yet backing regions stay managed by the pool.

```mermaid
sequenceDiagram
    participant A as Application
    participant P as PooledByteBufAllocator
    participant M as Backing memory
    A->>P: directBuffer(size)
    P->>M: Request or reuse matching region
    P-->>A: ByteBuf refCnt=1
    A->>A: Process request / response
    A->>P: release final reference
    Note over A: Must not use released buffer
    P->>M: Return block to reuse structure
    Note over P,M: Region may remain held by pool
    A->>P: next directBuffer(size)
    P->>M: May select block returned to pool
    P-->>A: Valid new ByteBuf
```

Two observations can both be true simultaneously:

- `oldBuffer.refCnt() == 0`.
- Allocator memory metrics or process RSS **have not dropped**.

That **is not proof** that `oldBuffer` is still being used by the application.

### 8.1. Why Must You Not Keep a Reference to the Old Buffer?

Once released, a pooled buffer can be reset and reused for another allocation. If the application tries to read the released buffer, its contents may no longer be the old payload, or Netty may throw `IllegalReferenceCountException`.

```java
ByteBuf old = allocator.directBuffer(8);
old.writeLong(123L);
old.release();

// NEVER DO THIS:
// long value = old.readLong();

// Allocate anew, using only the newly returned ByteBuf.
ByteBuf fresh = allocator.directBuffer(8);
try {
    fresh.writeLong(456L);
} finally {
    fresh.release();
}
```

Pool memory reuse is an internal optimization; it **does not grant permission to reuse an expired object reference**.

## 9. A Tricky Case: Small Slice Pinning a Large Allocation

Imagine a decoder holding a `ByteBuf` backed by a 1 MiB frame. A business handler only needs a 32-byte header for later processing, and creates:

```java
ByteBuf header = frame.retainedSlice(0, 32);
frame.release();
```

Even though `header` only has `readableBytes() == 32`, it can still keep a much larger backing allocation alive via its reference count. Meanwhile, if the application has many similar requests, total retained memory can greatly exceed 32 bytes × request count.

This is **not the pool holding memory after full release**: a retained view is still a valid owner, so the backing storage cannot yet be freely reused by the pool.

### 9.1. Copy When Keeping a Small Segment

```java
ByteBuf frame = allocator.directBuffer(1024 * 1024);
try {
    // Frame already has data at the front, e.g., a 32-byte header.
    frame.writeZero(32);

    ByteBuf headerCopy = frame.copy(0, 32);
    try {
        // Can retain the independent copy within request lifetime bounds.
        consumeSmallHeader(headerCopy);
    } finally {
        headerCopy.release();
    }
} finally {
    frame.release();
}
```

`consumeSmallHeader` is an application-defined method; the snippet assumes real header data was fully written before copying. The key point: **the small copy has an independent lifetime** and avoids pinning the large backing frame.

In exchange, `copy()` incurs allocation and copy costs. There is no universal best choice; weigh source size, kept portion, retention duration, traffic rate, and pooling behavior. For inputs that do not need raw bytes kept, decoding into a small Java object makes ownership even clearer.

### 9.2. When Does retainedSlice Make Sense?

A retained slice usually makes sense when:

- The consumer uses it promptly in the next callback and releases it early.
- The backing region is not disproportionately large compared to the kept data.
- Avoiding copies has measured benefits, especially for large payloads.
- There are clear owners, deadlines, and quotas.
- No operations mutate or compact the shared byte region unexpectedly.

Conversely, holding a 16-byte retained slice for minutes to "save a copy" can prevent a large backing region from returning to the allocator. **"Zero-copy" does not automatically mean "less memory."**

## 10. Buffers Still Alive Because the Application Holds Ownership: Common Sources

Places where `ByteBuf` instances are easily retained unintentionally:

- Unbounded asynchronous processing queues.
- Pending request maps missing cleanup on timeout or channel close.
- Scheduled task/heartbeat lambdas capturing a `ByteBuf`.
- Per-channel handlers storing `ByteBuf` without releasing in `channelInactive` or `handlerRemoved`.
- `SimpleChannelInboundHandler<ByteBuf>` calling `retain()` to keep output without a matching release.
- Decoders holding cumulation because frames never complete or lack `maxFrameLength`.
- `ChannelGroup`/registries and business state holding references to channels or sessions containing buffers.
- Pending outbound writes caused by slow-reading clients.

These issues involve **ownership, lifecycles, and backpressure**. If live `ByteBuf` counts or outstanding bytes keep rising, simply calling it "pool retention" hides the bug.

### 10.1. Has a Queue Been Drained and Released?

Suppose a handler receives a buffer and sends it to an executor:

```java
ByteBuf owned = msg.retain();
queue.add(owned);
```

A proper `retain()` creates an extra holding right. If the queue is never drained or fails to release on cancellation, the buffer stays live. Once the queue takes ownership, the enqueueing caller must not release `owned` elsewhere unless it retained its own separate reference.

**Must design for:** who releases when the task succeeds, fails, is rejected by the executor, times out, the channel goes inactive, and at shutdown? If unanswered, a queue holding `ByteBuf` instances is a risk even without `static` fields or leak warnings.

### 10.2. Decoder Cumulation Is Not "Free" Data

In TCP, a frame can split across multiple reads. `ByteToMessageDecoder` may hold a cumulation `ByteBuf` until enough data arrives. That memory has not been released because it is **still needed to assemble the logical frame**, not because the pool retained freed memory.

Use bounded framing decoders, such as `LengthFieldBasedFrameDecoder(maxFrameLength, ...)`, timeouts for clients sending partial frames, and caps on total connections. Do not confuse the `refCnt()` of live cumulation with free chunks in a pool.

## 11. Backpressure: A Live Queue Is Not a Free Cache

Suppose a server streams data to a slow client. Code calls `writeAndFlush()` continuously; Netty holds many pending outbound entries. In that case:

- Messages transferred ownership to the outbound pipeline.
- Several write futures have not yet completed.
- Backing `ByteBuf` memory must remain valid until the write finishes or is discarded.
- The pool **cannot reuse regions belonging to pending writes as free blocks**.

If pending outbound bytes grow, the root cause may be a client failing to keep up rather than the pooled allocator "refusing to free memory."

### 11.1. Managing Writability

```java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

This is an illustrative configuration for `ServerBootstrap` child channels. `ChannelOption` and `WriteBufferWaterMark` reside in `io.netty.channel`.

Handlers can observe:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        resumeProducerFor(ctx.channel());
    } else {
        pauseProducerFor(ctx.channel());
    }

    ctx.fireChannelWritabilityChanged();
}
```

`resumeProducerFor` and `pauseProducerFor` are application-defined policies, not built-in Netty APIs. `isWritable()` is a status signal, **not a replacement for a pending-bytes quota**.

**Do not raise `maxCapacity` or arena counts to fix an unbounded producer.** Backpressure requires bounding production/queues, not letting the allocator grab more memory.

## 12. Instrumentation: Measuring Live Workload at the Application Layer

Allocator metrics are helpful, yet knowing which "buffers are still in use" requires metrics from business code.

For example, a channel can track outbound bytes submitted whose write futures have not yet reached a terminal state:

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;

public final class InflightWriteBudget {
    private long inflightBytes;

    // Call these methods only on the executor owning the channel.
    public void send(Channel channel, ByteBuf payload) {
        long bytes = payload.readableBytes();
        inflightBytes += bytes;

        ChannelFuture write = channel.writeAndFlush(payload);
        write.addListener(done -> {
            inflightBytes -= bytes;
            if (!done.isSuccess()) {
                // Observe error; payload ownership transferred outbound.
                done.channel().close();
            }
        });
    }

    public long inflightBytes() {
        return inflightBytes;
    }
}
```

This is an **illustrative metric skeleton**: callbacks and sends must be serialized on the same executor; production requires handling boundary exceptions before the write actually receives ownership, quotas, negative-value guards, channel close, pending futures, and shutdown branches per API contract. Do not drop it into production as an untested throttle.

What it measures is **submitted bytes without terminal write futures**, not actual direct memory bytes allocated by the allocator and not bytes held by the kernel.

### 12.1. Counters Attached to Ownership Points

To track live buffers yourself:

- Increment the counter where the application actually takes an extra ownership to retain.
- Decrement the counter when the application returns that ownership via release or contractual transfer.
- Do not double-count the same `ByteBuf` just because it passes through two handlers.
- When using retained views, track both **retained reference count** and **estimated backing allocation size** if possible; a view's `readableBytes` does not reflect full backing memory.
- When using pooled memory, keep pool metrics separate from application in-flight counters.

Instrumentation adds overhead; place it at clean lifecycle boundaries rather than scanning every buffer across every event loop.

## 13. Experimental Example: Comparing Live References with Allocator Metrics

This lab uses `PooledByteBufAllocator.DEFAULT` to observe three points in time:

1. Before creating the buffer.
2. While the buffer is still owned by the application.
3. After releasing the final reference.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

public final class PoolRetentionDemo {
    private static void snapshot(
            String label, PooledByteBufAllocator alloc) {
        PooledByteBufAllocatorMetric m = alloc.metric();
        System.out.printf(
            "%s: direct=%d heap=%d caches=%d%n",
            label,
            m.usedDirectMemory(),
            m.usedHeapMemory(),
            m.numThreadLocalCaches()
        );
    }

    public static void main(String[] args) {
        PooledByteBufAllocator alloc = PooledByteBufAllocator.DEFAULT;

        snapshot("before", alloc);

        ByteBuf buffer = alloc.directBuffer(1024, 8192);
        try {
            buffer.writeInt(42);
            System.out.println("live refCnt=" + buffer.refCnt());
            snapshot("during", alloc);
        } finally {
            buffer.release();
        }

        System.out.println("released refCnt=" + buffer.refCnt());
        snapshot("after", alloc);

        // Do not expect "after.direct == before.direct".
        // The allocator may retain backing memory for reuse.
    }
}
```

**How to read the results accurately:**

- `live refCnt=1` indicates the application owns the buffer during the `during` phase.
- `released refCnt=0` indicates that reference is no longer valid.
- `metric.usedDirectMemory` may not change on every small allocation/release because the allocator may reuse an existing region or keep chunks.
- This result **does not prove** the presence or absence of memory leaks from a single run. Repeat under controlled workloads across multiple cycles and compare against active owners/pending requests.

### 13.1. Do Not Use a Single Snapshot to Compare Pooled and Unpooled

In a long-running app, the default allocator may already hold memory from prior requests. A `directBuffer(1024)` call might not bump metrics; that does not mean "allocation is free."

Conversely, creating a brand-new allocator may require allocating initial backing memory, causing metrics to jump sharply for a tiny buffer. Do not call it a "memory leak" when a chunk is allocated during warm-up.

### 13.2. Do Not Construct a Separate Allocator per Request

Repeatedly creating new allocators destroys reuse benefits and complicates footprint management. In Netty apps, typically use the allocator configured on the channel/context:

```java
ByteBuf payload = ctx.alloc().buffer(expectedBytes, maxBytes);
```

If the system configures `PooledByteBufAllocator`, this routes the handler through a consistent allocator policy. Do not assume every `ctx.alloc()` is pooled: configuration can be overridden, and tests can inject a different allocator.

## 14. EmbeddedChannel: Testing Ownership, Not Forcing Pool Metrics to 0

`EmbeddedChannel` is especially well suited for testing handler release rules. However, tests should not assert that after `finishAndReleaseAll()`, all pooled allocator memory metrics must equal 0.

### 14.1. Testing Input Release After Consumer Finishes

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PooledBufferLifecycleTest {
    @Test
    void consumerReleasesInputOwnershipButPoolMayRetainMemory() {
        ByteBuf input =
            PooledByteBufAllocator.DEFAULT.directBuffer(4, 4);
        input.writeInt(123);

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    assertEquals(123, msg.readInt());
                    // Default autoRelease=true.
                }
            }
        );

        try {
            assertFalse(channel.writeInbound(input));
            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }

        // DO NOT assert PooledByteBufAllocator.DEFAULT
        //     .metric().usedDirectMemory() == 0.
    }
}
```

The test proves the **input ownership contract**. It does not prove the pool reclaimed every chunk or returned direct memory to the OS.

### 14.2. Testing Outbound Ownership

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OutboundOwnershipTest {
    @Test
    void testConsumesOutboundBufferAfterWriteAndFlush() {
        EmbeddedChannel channel = new EmbeddedChannel();
        ByteBuf payload =
            PooledByteBufAllocator.DEFAULT.directBuffer(4, 4);
        payload.writeInt(456);

        try {
            assertTrue(channel.writeOutbound(payload));

            ByteBuf actual = channel.readOutbound();
            assertNotNull(actual);
            try {
                assertEquals(456, actual.readInt());
            } finally {
                actual.release(); // Test is the final consumer.
            }

            assertEquals(0, payload.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

In the test, `writeOutbound` moves `payload` into the outbound pipeline/queue, then the test reads the output and releases it. Over real TCP, the transport manages the outbound reference it received when writing or discarding the message. Never release the caller's buffer after putting it outbound.

### 14.3. Matrix of Good Tests vs. Bad Assertions

| Check | Should You Assert? | Reason |
| --- | --- | --- |
| `refCnt()==0` after final consumer | **Yes** in ownership tests | Confirms reference was returned |
| `refCnt()>0` while retained view has owner | **Yes** | Confirms lifetime remains valid |
| Output `ByteBuf` readable before release | **Yes** | Verifies proper encoding/forwarding |
| `usedDirectMemory()==0` after release | **No** | Pool may retain memory regions |
| RSS drops immediately after `finishAndReleaseAll()` | **No** | Multiple layers manage memory |
| Memory climbs unboundedly across steady load cycles | **Investigate** | Potential leak, queue backlog, or retention/config issue |
| No leak warnings means zero leaks for sure | **No** | Leak detector has sampling and timing limits |

### 14.4. Using EmbeddedChannel Together with an Allocator

`EmbeddedChannel` runs the pipeline in memory and lets you test `ByteBuf` ownership. It does not faithfully simulate TCP sockets, native transports, real TLS handshakes, slow-reading clients, or allocator behavior across thousands of event loops. Therefore, most conclusions about **actual footprint** must come from integration/load tests using production-like allocators and runtimes.

## 15. Thread-Local Caches and EventLoop Lifecycle

Netty typically serves many channels with a finite number of event loops. Memory in thread-local caches helps an event loop repeat small allocations with lower overhead.

Things to understand:

- Caches belong to allocator/executor mechanics, **not a list of `ByteBuf` instances handlers are still using**.
- Closing one connection does not close the event loop thread, because the loop serves many other connections.
- A cache can outlive a single channel and enable reuse across many channels.
- Trimming/cache cleanup behavior depends on version, allocator config, and thread lifecycle.

An easy-to-follow example:

```text
EventLoop-1:
    Channel A arrives → needs buffer X → releases X
    Channel A closes
    Channel B arrives → allocator may reuse X's region
    EventLoop-1 remains active

There is no requirement that X's memory vanish from the process
at the exact moment Channel A closes.
```

### 15.1. Do Not Use Application ThreadLocal to Hold Per-Connection ByteBufs

One event loop serves multiple channels, so carelessly using `ThreadLocal<ByteBuf>` can cross-contaminate state across connections and prolong memory lifetime uncontrolled.

Allocator caches are specialized allocation structures; they **are not equivalent** to an application-created `static ThreadLocal<ByteBuf>`.

### 15.2. Tuning the Allocator Requires Evidence

Some Netty versions allow tuning arenas, chunks, cache sizes, trim intervals, and pooled allocation parameters. However, changing them can:

- Reduce retention in irregular workloads.
- Increase allocation overhead during peak hours.
- Alter performance when multiple worker threads contend.
- Impact memory footprint and p99 latency unpredictably.

Never recommend "always disable caches for speed" or "increase arenas without limit." Benchmark on your actual Netty and JDK versions while monitoring thread counts, traffic patterns, RSS, direct memory, and allocator metrics.

## 16. What the Leak Detector Catches, and What Falls Outside It

Netty provides `ResourceLeakDetector` to help detect reference-counted objects that were not released per contract. Example enabling diagnostic level:

```bash
java -Dio.netty.leakDetection.level=advanced -jar app.jar
```

When you see a warning like:

```text
LEAK: ByteBuf.release() was not called before it's garbage-collected
```

there may be a buffer once owned by the application/framework that was not properly released. However:

- Detection depends on sampling/configuration and GC activity.
- Buffers still reachable from queues/maps will not yet be caught this way.
- A properly released buffer whose backing memory stays in the pool **is not a leak**.
- Absence of warnings is **not enough** to prove the absence of memory leaks.
- Heavy leak detection levels add overhead; choose levels suited to test/staging.

You can call `ReferenceCountUtil.touch(msg, "after-decoder")` at ownership handoff points to aid tracing in diagnostic runs if supported by your detector version/config. `touch()` does not change the reference count and does not release.

### 16.1. Leak Detector Does Not Replace Dashboards

If direct memory graphs stay high with zero leak logs, still check:

1. Active connections and pending requests.
2. Queue sizes, retained buffer counts, and retention durations.
3. Pending outbound bytes when peers are slow.
4. Allocator metrics and growth across multiple cycles.
5. Heap/direct/RSS/container pressure.
6. Thread/cache counts and traffic topology changes.

Only by placing these figures side by side can you classify "pool retained memory" versus "live references being held."

## 17. A Systematic Production Diagnostic Workflow

When Netty memory does not drop after a peak, proceed step by step.

### Step 1 — Identify Which Metric Is High

Is it the allocator's `usedDirectMemory()`, `usedHeapMemory()`, Java heap, RSS, or container working set? Record measurement source, units, timestamps, and runtime versions.

### Step 2 — Compare Against Actual Load

Plot memory alongside requests/sec, active connections, message sizes, pending outbound bytes, executor queues, and TLS sessions. If load is climbing, rising memory may be a natural consequence of live data.

### Step 3 — Audit Ownership

Focus on `retain()`, `retainedSlice()`, `copy()`, async queues, error paths, `channelInactive`, and `handlerRemoved`. Look for missing release/cleanup paths or duplicate releases.

### Step 4 — Observe When Load Drops

Once requests finish, check whether outstanding operations and application queues return to baseline. Do not force allocator metrics or RSS back to their exact initial values.

### Step 5 — Repeat Load Cycles

A pool may grow during peak workload and then settle onto a steady plateau. If repeated similar cycles cause memory and live references to keep climbing unboundedly, investigate leaks or misconfiguration.

### Step 6 — Separate Workload Data from Pool Retention

If application-level outstanding bytes are low while allocator metrics remain high, it may be pool retention, fragmentation, or accounting behavior. If outstanding bytes remain large, prioritize checking backlogs and owners holding the data.

### Step 7 — Inspect Systems Outside the Allocator

Do not overlook TLS native libraries, direct `ByteBuffer`s from other libraries, thread stacks, metaspace, heap, and application maps/lists. High RSS **does not prove** pooled `ByteBuf` is the culprit.

### Step 8 — Measure the Impact of Changes

If you decide to alter allocator settings, run A/B benchmarks with a rollback plan; check throughput, p99 latency, peak memory, reuse rate, and stability under fluctuating traffic.

## 18. Real-World Scenario: Gateway with Bursty Traffic

Suppose an IoT gateway serves thousands of devices. During a 20-minute peak, concurrent devices and frame sizes surge. The allocator allocates extra backing memory to keep up. After the peak:

- Active device sessions drop.
- Pending requests finish processing.
- Handlers release buffers.
- `usedDirectMemory()` remains higher than at startup.

This **may be** normal retention: the pool warmed up under the prior workload and retains memory to avoid reallocating. Still, verify using independent signals.

| Observation | Reasonable Explanation |
| --- | --- |
| Outstanding payload bytes drop to baseline; pool metrics high yet steady | Likely retention for reuse |
| Pending RPC queue grows even as new traffic drops | Live requests/buffers remain; check timeouts and cleanup |
| Many small retained slices pinning large backing frames | Ownership still alive; consider copying small portions |
| Memory rises after each similar peak cycle | Possible leak, fragmentation, or shifting cache/allocation patterns; investigate |
| Direct memory steady while RSS climbs | Check heap, TLS, other native allocations, thread count |
| Leak warning appears in a specific handler | Inspect retain/release, exception, and close paths per log |

**Never apply one fixed RSS threshold across all gateways.** Capacity and headroom must account for frame sizes, connection concurrency, allocator config, event loop count, TLS, memory limits, and burst profiles.

### 18.1. Fix the True Cause

If caused by **unbounded pending queues**, fix quotas, backpressure, and timeouts. If caused by **retained views pinning large regions**, consider copying the needed portion. If caused by **valid pool retention within overly tight container limits**, tune pool/caches and memory budgets, benchmarking before rollout.

**Never fix everything by raising `-Xmx` or `MaxDirectMemorySize`.** That only postpones hitting OOM without fixing broken ownership or unbounded backlogs.

## 19. JVM, Containers, and Native Memory Monitoring

A Java app in a container faces multiple limits:

- Java heap budget, usually tuned via `-Xmx` or container-aware heap sizing.
- Direct/native memory tied to `ByteBuf` and other components.
- Thread stacks and native runtime memory.
- cgroup/container memory limits and system OOM policies.

For holistic memory diagnostics:

- Observe heap usage/GC via JVM metrics.
- Observe Netty allocator via `PooledByteBufAllocatorMetric` where applicable.
- Observe RSS/working set and container OOM events.
- When needed, use JVM tools like Native Memory Tracking (NMT) **if enabled and supported by the runtime**; do not treat NMT numbers as a direct counter for all Netty pooled allocations.
- Align all values to the same timestamps and traffic workloads.

### 19.1. An Example of Asking the Right Operational Question

Instead of asking "Why didn't RSS drop immediately when the channel closed?", ask:

> "After the channel closed, were all pending buffers belonging to the channel released by their owners? Have pool metrics reached a steady plateau across load cycles? Is RSS growing from another component?"

Framing the question this way distinguishes **application lifecycle bugs** from **valid allocator memory retention**.

## 20. Common Misconceptions

**Misconception 1 — `release()` means `malloc`/`free` returns to the OS immediately.** No. Release ends reference ownership; pooled backing memory may be retained.

**Misconception 2 — `usedDirectMemory()` equals total live `ByteBuf` payload bytes.** No. It is an implementation-specific allocator metric, not business readable bytes.

**Misconception 3 — RSS not dropping after a peak means a leak.** Insufficient conclusion. Check application ownership, queues, pool retention, and other native allocations.

**Misconception 4 — No leak detector warnings means zero leaks.** No. The detector uses sampling/timing and does not replace tracking outstanding references.

**Misconception 5 — A small `retainedSlice` only keeps the slice's byte count.** It can keep a much larger backing storage alive.

**Misconception 6 — Pool retention means the application can reuse old `ByteBuf`s after release.** No. An expired buffer reference is invalid even if backing memory has not returned to the OS.

**Misconception 7 — Increasing `maxCapacity` solves memory pressure.** No. It raises a single buffer's ceiling without fixing queues or slow-reading clients.

**Misconception 8 — Creating a new allocator per request guarantees clean memory.** That destroys reuse benefits and complicates accounting.

**Misconception 9 — Heap `ByteBuf`s do not need `release()`.** Both heap and direct require adhering to ownership if reference-counted.

**Misconception 10 — Application `ThreadLocal<ByteBuf>` equals an allocator cache.** No. It can hold out-of-scope state and mix data across channels.

**Misconception 11 — `EmbeddedChannel.finishAndReleaseAll()` forces allocator metrics to 0.** It cleans up messages owned by the embedded channel; it does not force the pool to free all backing memory.

**Misconception 12 — Zero-copy views always save memory.** No. Views can pin large backing allocations longer than a small copy would.

**Misconception 13 — JVM heap, allocator direct memory, and RSS can be summed.** No. They measure different layers and can overlap.

**Misconception 14 — Raising memory limits whenever direct memory looks high without finding the owner.** Can hide real leaks or producers outpacing downstream consumers.

## 21. Self-Check Questions and Exercises

1. What does `ByteBuf.refCnt()==0` prove, and what does it **not** prove about backing memory?
2. Why can a pool retain memory after every reference in a group of `ByteBuf`s has been released?
3. What are the differences among logical payload bytes, capacity, live allocations, allocator memory, and process RSS?
4. Why cannot `usedDirectMemory()` be used to count unreleased `ByteBuf` instances?
5. How can a `retainedSlice(0, 16)` of a 1 MiB frame affect memory footprint?
6. When is `copy(0, 16)` better than a retained slice despite requiring a copy?
7. Why is reading/reusing an old pooled `ByteBuf` object invalid after release?
8. How do heap `ByteBuf` and direct `ByteBuf` differ? Are pooled/unpooled on the same classification axis as heap/direct?
9. Why might a chunk remain held by the allocator when only part of it is used or freed?
10. Why is `numThreadLocalCaches()` not the connection count?
11. An async queue holds many retained `ByteBuf`s with valid ref counts; why can it still cause OOM?
12. When a TCP client reads slowly, how do incomplete write futures relate to live `ByteBuf`s?
13. Why can `SimpleChannelInboundHandler<ByteBuf>` auto-release properly while RSS stays high?
14. Why is `System.gc()` not a tool to prove a pooled allocator has no leaks?
15. When load drops, which metrics would you monitor to separate pool retention from pending request leaks?
16. If memory grows across multiple identical load cycles, which causes must be investigated?
17. Why might Netty's leak detector miss buffers retained inside a static map?
18. Why is asserting `refCnt()==0` valid in `EmbeddedChannel` whereas asserting `usedDirectMemory()==0` is brittle and flawed?
19. In a Kubernetes environment, why shouldn't all memory working set be blamed on Netty direct buffers?
20. What trade-offs in throughput, p99 latency, and footprint can changing arena/cache counts create?

**Exercise A — Observing release and pool retention:** run `PoolRetentionDemo`, capture snapshots before/while owning/after release. Confirm `refCnt` drops to 0, yet **do not assume** allocator direct memory must return to its prior value.

**Exercise B — Comparing data retention strategies:** create a large frame, then retain 32 bytes via `retainedSlice` or `copy`. Calculate logical bytes needed, release owners properly, and measure memory across many concurrent requests. Ensure tests verify aliasing and lifetime, not just RSS.

**Exercise C — Gateway diagnosis:** build a workload test going idle → burst → idle → burst; measure pending requests, pending outbound bytes, `PooledByteBufAllocatorMetric`, and process RSS. Intentionally hold a `ByteBuf` in a queue without cleanup to contrast its behavior against properly released buffers with pool-retained chunks.

**Exercise D — Backpressure:** use a TCP integration test with a very slow-reading client, throttling producers via writability and quotas. Observe write futures; verify requests enforce timeouts/cleanup and do not retain unbounded `ByteBuf`s when the channel closes.

## 22. Key Takeaways

**Buffers still in use and memory regions retained by the pool for reuse are two distinct states.** `refCnt()>0` indicates valid reference ownership remains; `refCnt()==0` marks the end of the buffer's access lifecycle, yet `PooledByteBufAllocator` may retain backing memory to serve new allocations. Consequently, `usedDirectMemory()` and RSS are not live `ByteBuf` counters and are not required to drop immediately after `release()`.

To diagnose accurately, combine **ownership and cleanup**, pending request/message counts, allocator metrics, heap/direct memory, RSS, and load cycles. Use `EmbeddedChannel` to verify reference counting; use integration/load tests to evaluate pooling, TLS, TCP/UDP, and backpressure. Do not label every memory retention a leak, nor ignore unbounded memory growth simply because the allocator uses pooling. Separating **live data**, **regions returned to the allocator**, and **process-held memory** is what lets you optimize Netty effectively without sacrificing correctness.
