# Impact of Fragmentation, Zero-Copy, and Direct Memory

RSocket is built on asynchronous transports such as TCP and WebSocket. In RSocket Java, Netty typically handles I/O and buffer management; data travels through multiple layers from Java objects, codecs, `Payload`, and RSocket frames down to the transport. Performance and memory consumption depend on allocation counts, copying, how payloads are split, the allocator, and buffer lifecycles.

The three concepts in this lesson are related yet not synonymous:

- **Fragmentation:** can refer to splitting a single payload into multiple RSocket frames, or to a memory region becoming divided into blocks that are hard to reuse effectively.
- **Zero-copy:** reducing or eliminating byte copying between buffers/layers when parties can share the same memory region.
- **Direct memory:** native/off-heap memory that Java can access via `ByteBuffer` or Netty `ByteBuf`.

Direct memory does not automatically yield zero-copy; zero-copy also does not eliminate the need for ownership management. Optimizing RSocket requires looking at the entire data path and measuring real costs rather than simply picking an API named "direct" or "slice".

## 1. Data Path in RSocket Java

A request can pass through the following general steps:

```text
Java Object / DTO
      |
      v
Message encoder / codec
      |
      v
Payload (data + metadata)
      |
      v
RSocket frame encoder
      |
      v
Netty ByteBuf
      |
      v
TCP or WebSocket transport
```

On the receiving side, the steps happen in reverse: the transport receives bytes, Netty creates/reads buffers, RSocket decodes frames, the runtime constructs a payload, and the Spring codec may decode it into a Java object.

Even a small payload can trigger multiple allocations or copies if the application passes through `byte[]`, `String`, JSON, `ByteBuffer`, and `ByteBuf` across layers. Conversely, using direct buffers or slices only eliminates copies at certain boundaries; encoders, TLS, compression, or consumers may still need to allocate new buffers.

When optimizing, identify specifically which copy is occurring: copying from heap to native I/O buffer, copying during codec serialization, copying when assembling components, copying during decompression, or copying when the application builds new DTOs.

## 2. Two Types of Fragmentation to Distinguish

The term "fragmentation" is commonly used for two distinct phenomena.

| Type | Where does it occur? | Main consequence |
|---|---|---|
| Protocol/frame fragmentation | A large payload is split into multiple RSocket frames. | Increases frame count, headers, reassembly state, and temporary memory. |
| Memory allocator fragmentation | Heap or native memory becomes split into blocks of varying sizes/locations. | Total free capacity may remain, yet large contiguous blocks are hard to allocate or unused space stays retained. |

Additionally, TCP splits byte streams into segments and IP has network-layer fragmentation under certain conditions. These are separate from fragmentation performed by the RSocket runtime. Applications must not treat TCP segment boundaries as RSocket message boundaries.

## 3. Payload Fragmentation at the RSocket Layer

An RSocket frame has a size limit governed by transport/runtime configuration. When a payload exceeds the allowed frame size, RSocket can split the payload into multiple fragments. Fragment frames carry information indicating the payload continues; the `FOLLOWS` flag marks parts that are not the final fragment.

```text
Logical payload: [---------------- 900 KB ----------------]

RSocket frames:
  Frame 1: [fragment A] [FOLLOWS]
  Frame 2: [fragment B] [FOLLOWS]
  Frame 3: [fragment C] [FOLLOWS]
  Frame 4: [fragment D] [last fragment]

Receiver:
  receive fragments -> reassemble -> deliver complete payload
```

Fragment size and reassembly behavior depend on configuration and implementation. The purpose of fragmentation is to allow large payloads to cross frame limits, not to turn one large payload into multiple independent business messages.

### Cost of Frame Fragmentation

- Each fragment carries its own frame header and encode/decode cost.
- The receiver must retain state and fragment data until the payload is complete.
- Many fragments can increase per-frame processing and scheduling overhead.
- Reassembly can hold buffers for a long time if a fragment arrives late or the connection stalls.
- Large payloads increase peak memory, especially when many streams send large payloads concurrently.

Smaller fragments reduce per-write size yet increase frame count and overhead. Larger fragments reduce frame count yet can create larger buffers and higher burst memory. No single size is optimal for every workload.

### Fragmentation Does Not Replace Streaming

If the business logic can process data incrementally, `requestStream` or `requestChannel` is usually more suitable than sending a huge payload and waiting for full reassembly. Streaming lets the consumer process piece by piece, apply backpressure, and bound retained data.

For instance, instead of sending an entire telemetry list in a single payload, the client can emit bounded batches. The server processes a batch and then pulls the next part on demand. This lowers peak memory and bounds processing time per chunk.

## 4. Memory Fragmentation: Internal and External Fragmentation

Memory allocators allocate regions using their own sizes and structures. As regions are allocated and freed over time, two forms of fragmentation can arise:

**Internal fragmentation:** the allocator assigns a block larger than the application requested due to rounding up to size classes, pages, or management units. The unused difference inside the block goes unused by the application.

**External fragmentation:** total free space may be large enough, yet split across non-contiguous regions. A request needing a large contiguous block may fail to fit into a single region.

```text
An initial memory region:
┌────────────────────────────────────────────────────┐
│                    free space                       │
└────────────────────────────────────────────────────┘

After many allocate/release cycles:
┌────────┬───────┬────────┬──────┬────────┬───────────┐
│ live A │ free  │ live B │ free │ live C │   free    │
└────────┴───────┴────────┴──────┴────────┴───────────┘

Total free space may suffice, yet no single contiguous block may be large enough.
```

Modern allocators use pools, arenas, and size classes to cut allocation cost and control fragmentation. In exchange, the allocator may keep regions for reuse rather than returning them immediately to the operating system.

## 5. Heap Memory and Direct Memory

Java can use heap-backed buffers or off-heap direct memory regions.

| Characteristic | Heap buffer | Direct buffer |
|---|---|---|
| Memory region | Heap managed by JVM | Native/off-heap memory |
| Lifecycle | Object managed by GC | Buffer object managed by GC; native memory freed via JVM/allocator mechanisms |
| Access from Java | Can access backing array if API permits | No standard Java backing array |
| Native I/O | May require copying to a suitable native region | Allows native I/O to access the memory region directly |
| Allocation cost | Usually lower and easily reclaimed by GC | Allocation/reclamation usually costlier; better suited for reuse |
| Memory observation | Heap metrics and GC | Direct/native memory must be monitored separately |

`ByteBuffer.allocate(...)` creates a heap buffer; `ByteBuffer.allocateDirect(...)` creates a direct buffer. Netty `ByteBuf` can also be backed by heap or direct memory.

Direct memory is beneficial when passing data to native I/O because it can avoid a copy from heap to native buffer. However, direct memory is not free: allocating many small, short-lived direct buffers can cost more than pooling; data can still be copied inside codecs, TLS, or intermediate layers.

## 6. Netty ByteBuf and Allocators

In Netty, `ByteBuf` provides a byte read/write API with `readerIndex`, `writerIndex`, capacity, and reference counting. It abstracts whether the buffer lives on the heap, in direct memory, or in allocator-managed memory.

```java
ByteBuf buffer = allocator.directBuffer(1024);
try {
    buffer.writeBytes(payloadBytes);
    // encode or pass buffer to the next owning component
} finally {
    buffer.release();
}
```

This snippet illustrates allocating and releasing an application-owned buffer. In the RSocket runtime, ownership can be transferred to another component; never release a buffer after transferring ownership per the API contract.

### Pooled Allocator

Netty provides a pooled allocator to reuse memory instead of repeatedly invoking the native allocator. Pooled implementations typically organize memory into arenas, chunks, pages, and smaller size classes. Reuse cuts allocation/reclamation cost and eases allocator pressure under high load.

Pooling also carries trade-offs:

- Capacity allocated to the pool may remain retained for reuse.
- Arenas or thread-local caches may hold regions not immediately in active use.
- A chunk holding a few live allocations may not yet be completely reclaimed.
- Workloads with wildly varying buffer sizes may leave gaps that are hard to reuse.

Consequently, RSS or direct memory not dropping immediately after releasing payloads is not necessarily a memory leak. Distinguish memory retained by pools for reuse from leaked references.

### Unpooled Allocator

Unpooled allocation can suit workloads with infrequent allocations or short-lived buffers, but typically raises allocation overhead at high operation counts. Do not switch the whole system to pooled or unpooled based on one small benchmark; measure with realistic payload size distributions, concurrency, and transport.

## 7. What Does Zero-Copy Mean?

Zero-copy is a way of organizing the data path to avoid copying bytes whenever the same memory region can be shared, or allowing native subsystems to transfer data directly between compatible regions.

In Netty/RSocket applications, zero-copy is commonly used in a narrower sense: creating views/slices of a buffer, assembling multiple components, or passing buffers across layers without copying all bytes. It does not guarantee that the entire journey from Java object to NIC and back involves zero copies anywhere.

Example path where copies may still occur:

```text
DTO -> JSON encoder -> byte[] -> ByteBuf -> TLS buffer -> socket
       copy/encode       copy      wrap/copy?   copy/transform
```

A more optimized path can eliminate some steps:

```text
ByteBuf-backed payload -> frame encoder -> transport buffer -> socket
       shared view          may encode header/metadata separately
```

Even on the second path, frame headers, TLS encryption, compression, or transport implementations can still allocate new buffers. State precisely which copies were eliminated rather than calling the whole pipeline zero-copy.

## 8. `slice()`, `duplicate()`, and `copy()`

Netty `ByteBuf` provides methods for creating views or copies:

| API | Copies bytes? | Indices | Reference count/lifetime |
|---|---:|---|---|
| `slice()` | No | View with independent reader/writer indices for a subregion | Shares reference count and lifetime with source buffer; does not retain. |
| `duplicate()` | No | Independent indices viewing the same content | Shares reference count and lifetime with source buffer; does not retain. |
| `retainedSlice()` | No | View of a subregion | Increments reference count to keep memory alive for one more reference. |
| `retainedDuplicate()` | No | View of entire buffer with independent indices | Retains one additional reference. |
| `copy()` | Yes | New buffer with copied contents | Independent ownership/lifetime. |

Example creating a slice for synchronous processing:

```java
ByteBuf view = source.slice(offset, length);
decodeSynchronously(view);
// Do not release view as an independent allocation.
// Owner of source releases only after decodeSynchronously finishes.
```

`slice()` does not keep the parent alive. If the component owning `source` releases it before `decodeSynchronously` finishes, the view becomes invalid as well.

To retain data across an asynchronous boundary, use a retained view and release the retained reference:

```java
ByteBuf retained = source.retainedSlice(offset, length);
source.release(); // only when current method owns the initial reference

return asyncProcessor.process(retained)
    .doFinally(signal -> retained.release());
```

This example assumes `asyncProcessor.process(...)` does not retain `retained` past publisher termination and publisher creation does not throw synchronously. In production code, ensure the retained reference is released even if task initialization fails; use a resource operator or cleanup helper. Every `retain()` needs exactly one matching `release()`.

`copy()` creates a true duplicate. It consumes CPU and memory bandwidth, yet is useful when independent lifetimes are required, bytes must be modified without affecting the source, or scattered regions must be merged into a single contiguous buffer.

## 9. CompositeByteBuf and Assembling Multiple Regions

`CompositeByteBuf` can present multiple `ByteBuf` instances as one logical buffer by maintaining a list of components, avoiding copying all contents merely to join headers and bodies.

```text
Logical composite buffer
┌──────────────┬───────────────────┬──────────────┐
│ header bytes │ body component A  │ body B       │
└──────────────┴───────────────────┴──────────────┘
       |                |                 |
       +----------------+-----------------+
               referenced components
```

When the consumer can read across components, this logical assembly avoids copying. However, if a consumer demands a single contiguous memory region, a coalesce/consolidate operation or downstream codec may have to copy.

Composite buffers also complicate ownership: components may be managed as part of the composite. Read the contract of the `addComponent(s)` API being used and clarify who is responsible for releasing the composite and its components; do not guess retain/release behavior.

## 10. Direct ByteBuffer and NIO Views

Netty can expose an NIO `ByteBuffer` view of `ByteBuf` data via APIs like `nioBuffer()`. For a contiguous buffer, the view can share underlying memory rather than copying bytes. However, with composite buffers or cases requiring multiple NIO buffers, behavior depends on layout and the specific API; never assume every `nioBuffer()` call is zero-copy.

An NIO `ByteBuffer` view also does not extend the original `ByteBuf`'s lifetime. If Netty memory is released while other code continues reading the NIO view, behavior is unsafe. Retain ownership of the backing buffer or make an independent copy per the contract.

Direct `ByteBuffer` fits when native APIs require a direct memory address. Still, converting a heap `byte[]` to `ByteBuffer.allocateDirect(...)` and copying bytes into it remains a copy. To cut copies, eliminate copying at earlier boundaries rather than merely swapping buffer types at the end of the pipeline.

## 11. Direct Memory Does Not Equal Zero-Copy

These two decisions address different problems:

| Decision | Effect | What it does not guarantee |
|---|---|---|
| Using direct memory | Can reduce copies between heap and native I/O; eases some heap GC pressure. | Does not guarantee zero copies in codecs, TLS, or application code. |
| Using slice/duplicate | Creates views over shared memory, avoiding byte copies for that step. | Does not retain lifetime by itself or make data immutable. |
| Using retained slice | Shares memory while retaining an extra reference. | Not free; must be released and may keep large regions alive longer. |
| Using composite buffer | Joins components logically without immediate copying. | Final consumer may still require contiguous memory and trigger a copy. |
| Using pooled allocator | Reuses memory regions, lowering allocation cost. | Does not guarantee immediate RSS drops or zero fragmentation. |

A system can use direct memory and still copy many times. Conversely, a heap-based pipeline can use slices to avoid some copies. Measure actual bytes copied and allocation rates.

## 12. How TLS, Compression, and Codecs Affect Zero-Copy

Security and serialization layers commonly transform byte contents:

- **TLS:** encrypts/decrypts records; typically requires dedicated buffers and processing steps, reducing opportunities for end-to-end buffer sharing.
- **Compression:** reads input data and produces compressed/decompressed output, usually allocating new buffers.
- **JSON/CBOR codecs:** convert Java objects to bytes and back; this is encode/decode work that cannot be bypassed simply by using direct memory.
- **WebSocket framing:** adds or processes frame headers/masks per client/server role; transport may allocate intermediate buffers.
- **Logging/tracing:** converting payloads to strings or copying content for logging can add substantial allocations and CPU.

Zero-copy optimizes certain byte-transfer paths, yet does not eliminate data-transformation costs. For sensitive payloads, avoid logging full contents solely to debug performance.

## 13. Managing Reference Counts When Using Views

Netty `ByteBuf` and many RSocket `Payload` implementations use reference counting. When the reference count reaches `0`, the memory may no longer be accessed. The garbage collector does not replace the duty to release reference-counted buffers.

Practical rules:

1. Each component releases only references it owns.
2. Once transferring ownership to the runtime or a subscriber, do not release again on the transferring side.
3. Plain `slice()`/`duplicate()` share the source's lifetime; never use them past the source's lifetime.
4. `retainedSlice()`/`retain()` add a reference; each must be released exactly once.
5. `copy()` allocates a new buffer with independent ownership.
6. Cleanup must run across complete, error, and cancellation paths.

Example holding a dedicated view from a `Payload` containing data:

```java
ByteBuf dataView = payload.data().retainedSlice();
payload.release(); // only when the handler owns the input payload

return processAsync(dataView)
    .doFinally(signal -> dataView.release());
```

This snippet shows the ownership boundary: the retained view outlives the released original payload. If `processAsync` can throw synchronously before returning a publisher, release `dataView` in that error path. If the framework or codec already owns the payload, do not release the payload from a handler that lacks ownership under the contract.

## 14. Direct Memory and Garbage Collection

Direct memory resides outside the Java heap and is not fully reflected in heap-used metrics. An application with ample free heap can still hit direct-buffer allocation errors if direct memory hits its limit or native memory comes under pressure.

Consumers to monitor separately:

- JDK-allocated direct `ByteBuffer` instances.
- Direct `ByteBuf` instances managed by Netty allocators.
- Pooled chunks and thread-local caches.
- Memory mappings if the application uses mapped buffers.
- Native memory from TLS, compression, or other native libraries.

`-XX:MaxDirectMemorySize` can cap JVM-managed direct buffers per its mechanism. It does not cap total process RSS and does not cover every third-party native allocation. Understand your runtime and Netty version before changing limits.

Do not increase `MaxDirectMemorySize` merely to mask `OutOfMemoryError: Direct buffer memory`. First determine whether buffers are legitimately retained, pools are holding regions for reuse, or references are leaking.

## 15. Pooled Allocators and Memory That Does Not Shrink

A pooled allocator can hold onto chunks after buffers are released to serve future allocations. Therefore:

- Direct memory usage may stay elevated after load drops.
- RSS does not necessarily fall immediately after a request finishes.
- Arenas/caches may hold private memory regions to minimize contention.
- A single surviving allocation can prevent part of a chunk from being reused or returned to the OS.

To distinguish pool retention from leaks, observe trends over time:

| Observation | Possible interpretation |
|---|---|
| Usage rises with load and then stabilizes at a plateau | Pool likely expanded to meet peak and is reusing memory. |
| Usage climbs steadily across load cycles without stabilizing | Possible leak, queues retaining buffers, or unreleased workload. |
| Heap stays stable while direct memory rises | Inspect Netty `ByteBuf`, direct `ByteBuffer`, and native allocations. |
| Released yet RSS stays high | Pool/native allocator may retain memory; inspect allocator metrics and process memory. |
| Leak detector reports unreleased allocations | Trace stack frames and reference ownership. |

Do not use RSS alone to conclude a memory leak; equally, do not invoke pool retention to ignore leak detector warnings.

## 16. Backpressure and Memory Bounds

Backpressure throttles the number of items a subscriber requests from a publisher. It regulates pacing between producer and consumer, yet does not automatically cap the byte size of each payload.

For example, `requestStream` might emit one item per demand, yet if a single payload carries hundreds of MB, peak memory remains huge. Likewise, `flatMap` with high concurrency can hold many payloads/inner requests concurrently.

Combined safeguards:

- Bound payload and metadata sizes.
- Split large data into size-controlled batches/streams.
- Size concurrency and prefetch to downstream capacity.
- Bound queues/buffers at producer and consumer.
- Cancel unneeded streams and release buffers per ownership.
- Monitor pending payloads, retained bytes, and active streams.

Backpressure governs item send/receive rate; size limits govern bytes per message; allocator/ownership rules govern how memory is allocated and reclaimed. All three layers are needed.

## 17. Choosing Payload and Batch Sizes

Payloads that are too small increase frame count, headers, scheduler, and call overhead. Payloads that are too large increase latency before the consumer gets complete data, peak memory, reassembly overhead, and retry cost.

| Size / data pattern | Considerations |
|---|---|
| Small, high-frequency messages | Reduce allocations and codec overhead; avoid unnecessary small object/buffer churn. |
| Moderate batches | Balance frame count, throughput, and peak memory; usually easier to backpressure. |
| Very large payloads | Consider streaming/chunking, size limits, and cursor-based processing. |
| Long-lived streams | Control demand, queues, and per-item buffer lifetimes. |
| Large metadata | Keep metadata compact; do not abuse metadata as a substitute for large data payloads. |

Optimal batch size depends on payload schema, network latency, codec, TLS, transport, and server capacity. Benchmark with realistic data instead of applying one fixed number across all routes.

## 18. Measuring Direct Memory and Allocator Metrics

The JVM provides `BufferPoolMXBean` to inspect buffer pools such as `direct` and `mapped`, accessible via `ManagementFactory`:

```java
List<BufferPoolMXBean> pools =
    ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class);

for (BufferPoolMXBean pool : pools) {
    log.info("bufferPool={} count={} used={} capacity={}",
        pool.getName(),
        pool.getCount(),
        pool.getMemoryUsed(),
        pool.getTotalCapacity());
}
```

`getMemoryUsed()` and `getTotalCapacity()` can return `-1` if undefined. This reports on direct/mapped `ByteBuffer` pools, though it is not a full accounting of every native allocation.

Netty `PooledByteBufAllocator` also exposes allocator metrics depending on version, potentially covering used heap/direct memory, arena count, and thread-local caches. Extract metrics from the active allocator and export them to monitoring. Do not instantiate a separate allocator just to read metrics, or you will measure the wrong pool.

Track concurrently:

- Heap used, GC frequency, and pause duration.
- Direct/mapped buffer pool usage.
- Netty pooled allocator metrics.
- Process RSS and native memory if supported by the environment.
- Live buffers/payloads, active streams, and queue depth.
- Allocation rate and bytes copied if observable via profilers.
- p50/p95/p99 latency, throughput, and CPU.

## 19. Detecting Leaks and Ownership Bugs

Netty `ResourceLeakDetector` helps catch certain cases where reference-counted resources go unreleased. In dev or test environments, you can raise the detection level:

```text
-Dio.netty.leakDetection.level=advanced
```

Higher detection levels increase overhead. `paranoid` suits isolated tests or controlled investigations, not casual enablement in high-load production.

Symptoms to distinguish:

| Bug | Typical symptom |
|---|---|
| Memory leak | Direct memory climbs steadily, leak detector warns, buffers go unreleased. |
| Double release | `IllegalReferenceCountException` or invalid reference count. |
| Use-after-release | Accessing a buffer after reference count reaches 0. |
| Pool retention | Allocator retains memory for reuse even after buffers are released. |
| Fragmentation | Total free memory does not guarantee a contiguous block matching the allocation request. |

When encountering `OutOfMemoryError: Direct buffer memory`, check leaks, peak concurrency, payload sizes, allocator pools, and direct-memory limits. Do not merely raise heap size, since heap and direct memory are separate spaces.

## 20. Benchmarking Zero-Copy and Direct Memory Properly

A microbenchmark showing `slice()` is faster than `copy()` does not prove the entire RSocket application will run faster. You must measure the end-to-end path under realistic workloads.

### Variables to Vary

- Heap buffers vs. direct buffers.
- Pooled vs. unpooled allocators.
- Copy vs. slice/retained slice/composite buffer.
- Payload and metadata sizes.
- Single payload vs. fragmentation.
- TCP vs. WebSocket.
- TLS on/off if production uses TLS.
- Concurrency levels and connection counts.
- `requestResponse`, `requestStream`, `requestChannel`, and fire-and-forget.
- Actual codecs and compression.

### Metrics to Measure

- Throughput (messages/s and bytes/s).
- p50, p95, and p99 latency.
- CPU and memory bandwidth.
- Allocation rate and GC pauses.
- Direct memory, heap, and RSS.
- Live buffer count and leak detector warnings.
- Frames per payload and reassembly duration.
- Timeout, cancellation, and transport error rates.

### Procedure

1. Use JMH for narrow measurements such as copy, slice, encode, or decode.
2. Use integration/load tests over real RSocket transports to capture frame, TLS, and scheduler overhead.
3. Warm up JVM and allocators before recording metrics.
4. Keep data, concurrency, and run duration identical across alternatives.
5. Measure both steady state and burst/peak load.
6. Run long enough to observe pool growth, GC, and behavior after load subsides.
7. Compare p99 and memory footprint, not just mean throughput.
8. Repeat multiple times and document JVM, Netty, Spring, and hardware versions.

An optimization is only worthwhile if it improves target objectives without degrading tail latency, memory footprint, or stability.

## 21. When to Use Direct Memory, Pooling, and Zero-Copy

| Condition | Direction to consider |
|---|---|
| High-throughput network I/O, reusable buffers | Direct `ByteBuf` and pooled allocator can help; monitor allocator metrics. |
| Small, short-lived, low-volume buffers | Heap buffers may be simpler and plenty fast. |
| Passing a synchronous subregion | `slice()`/`duplicate()` avoid copying if source lifetime is guaranteed. |
| Keeping a view across an async boundary | `retainedSlice()`/`retain()` with explicit cleanup, or copy if independent ownership is needed. |
| Joining components where consumer reads sequentially across regions | `CompositeByteBuf` can avoid copying upon assembly. |
| Consumer requires one contiguous region | Consolidation/copying may be required; benchmark before optimizing. |
| Large payloads and long streams | Batching/streaming, backpressure, and byte limits. |
| Unbounded native memory growth | Check ownership, leaks, pool retention, concurrency, and direct-memory limits. |

Do not force zero-copy at all costs. A controlled copy is sometimes better than complex buffer sharing that extends lifetimes or causes contention. Copying can also reduce coupling between components and simplify ownership.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming direct memory is always faster than heap | Increases allocation cost or native memory without cutting real copies. | Benchmark against workload and buffer lifecycle. |
| Equating direct memory with zero-copy | Misses copies in codecs, TLS, compression, and transport. | Audit every copy boundary. |
| Using `slice()` after parent release | View points to invalid memory. | Keep parent alive or use retained views properly. |
| Calling `retain()` without `release()` | Retains buffers and grows direct memory. | Pair every retain with a release on complete/error/cancel paths. |
| Releasing payload after transferring ownership | Runtime or subscriber may access freed memory. | Follow RSocket API ownership contracts strictly. |
| Using `copy()` for every small operation | Increases CPU, memory bandwidth, and allocation rate. | Use views when lifetimes allow; copy when independence is needed. |
| Assuming `CompositeByteBuf` never copies | Consumers may require contiguous memory and trigger a copy. | Measure the entire consumer path. |
| Checking only heap to diagnose OOM | Misses direct/native memory. | Monitor `BufferPoolMXBean`, Netty metrics, and RSS. |
| Treating pool retention as a leak | Mis-tuning allocators or raising churn needlessly. | Watch trends, live references, and leak detector. |
| Treating all unreturned OS memory as pool retention | Overlooks real leaks. | Combine allocator metrics, leak detector, and load-cycle tests. |
| Sending huge payloads relying on fragmentation | Peak memory/reassembly can spike severely. | Use streaming/chunking and size limits. |
| Benchmarking only micro-operations | Results ignore TLS, transport, and real concurrency. | Complement with end-to-end load tests. |

## 23. RSocket Memory Path Optimization Checklist

Before altering allocator or buffer strategies, answer:

- Which layers encode/decode payloads and where do copies happen?
- Does a large payload truly need to be a single message, or can it stream in batches?
- Are frame size and fragmentation tuned to the workload?
- Does direct memory actually eliminate copies on the I/O path, or just shift where memory is allocated?
- How much heap/direct memory is the pooled allocator retaining?
- Which buffers are shared via slice/duplicate and who owns their lifetimes?
- Does every `retain()` have a matching `release()` across complete/error/cancel?
- Do consumers consolidate composite buffers into contiguous memory?
- Do backpressure, concurrency, prefetch, and queues cap retained bytes?
- Are heap, direct memory, RSS, GC, and allocator metrics monitored separately?
- Are there tests for leaks, use-after-release, and peak load?
- Do benchmarks include transport, TLS, codecs, payload sizes, and p99 latency?

## Conclusion

Payload fragmentation at the RSocket layer increases frame count and reassembly overhead; allocator fragmentation leaves memory harder to reuse effectively. Direct memory can eliminate certain copies between heap and native I/O, while zero-copy via views or composite buffers can avoid copies at specific boundaries. Both carry trade-offs around allocation, pooling, lifetimes, and ownership. In RSocket Java, understand `ByteBuf`/`Payload` reference counting, distinguish direct memory from zero-copy, enforce size and concurrency limits, track heap/direct/native memory separately, and benchmark over real transports. An optimized pipeline is one that cuts real copies and allocations while keeping buffer lifecycles safe, backpressure stable, and latency predictable.
