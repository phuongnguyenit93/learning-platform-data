# Reducing Unnecessary Copies, Allocations, and Serialization

## Learning Objectives

After this lesson, learners can:

- Identify copy, allocation, and serialization points in a dataflow graph.
- Distinguish deep copy, shallow copy, reference sharing, and views/slices.
- Design buffer ownership and lifetimes to avoid redundant copies without introducing data races.
- Reduce object allocations, boxing, temporary collections, and closure captures on hot paths.
- Use batching and buffer reuse to lower per-record overhead.
- Understand benefits and risks of pooling, direct buffers, and off-heap memory.
- Select serialization formats and schemas suited to pipeline boundaries.
- Reduce repeated encode/decode cycles and avoid unnecessary in-process serialization between nodes.
- Evaluate trade-offs among compression, payload size, CPU, and latency.
- Use Java ByteBuffer to illustrate writing batches into a bounded buffer.
- Measure allocations, GC, memory bandwidth, serialization time, and throughput with appropriate tools.

In **Dataflow Programming**, data often crosses many nodes: sources, transforms, aggregates, queues, network boundaries, and sinks. Each node transition can allocate new objects, copy payloads, encode/decode data, or move bytes between heap and direct memory. Tiny per-record costs can become major bottlenecks when a pipeline processes millions of records per second.

Optimization aims to cut work that adds no value to the result: copying the same payload repeatedly, creating temporary wrappers, boxing primitives, serializing and immediately deserializing in the same process, or allocating fresh buffers per record. However, skipping copies is not always better. Copying is sometimes the simplest way to isolate ownership, prevent data races, and release large memory timely.

The guiding principle: **measure first, locate expensive boundaries, then reduce copies/allocations while keeping data ownership, lifetimes, and semantics explicit**.

## 1. Data Costs in a Pipeline

A record can traverse a chain like:

```mermaid
flowchart LR
    SRC["Source bytes"] --> DEC["Decode"]
    DEC --> OBJ["Objects / transformations"]
    OBJ --> Q["Queue / buffer"]
    Q --> ENC["Encode"]
    ENC --> NET["Network / disk"]
    NET --> DEC2["Decode downstream"]
    DEC2 --> SINK["Sink"]
```

At each boundary, the runtime may:

- Allocate objects or arrays.
- Copy fields/payloads to another representation.
- Convert primitives to wrappers or vice versa.
- Serialize into bytes.
- Compress or decompress.
- Copy among heap buffers, direct buffers, native buffers, and network buffers.
- Retain references longer, preventing garbage collection.

### 1.1. Cost Model

Total pipeline time can be dominated by multiple components:

\[
T \approx T_{compute}+T_{allocation}+T_{copy}+T_{serialization}+T_{I/O}+T_{queue}
\]

This is a mental model, not an exact additive formula for parallel pipelines since many costs overlap. When optimizing, examine throughput, tail latency, CPU, allocation rate, GC, and queue depth together.

### 1.2. Copies Multiply Across Stages

If a 1 KB payload is copied across 8 stages, memory traffic bytes can far exceed the input size. At 500,000 records/second, copying a 1 KB payload once equates to roughly 500 MB/second of payload written to a destination region. A copy typically reads the source region and writes the destination region, so the memory subsystem handles roughly 1 GB/second of read-plus-write traffic for that single operation alone—excluding cache behavior, object overhead, and other copies.

### 1.3. Allocations Cost More Than Object Creation

New objects consume memory, require zeroing/initialization, and must be tracked by the garbage collector. Many short-lived objects increase allocation rate and GC work. Longer-lived objects can promote to the old generation, raising heap management costs.

### 1.4. Serialization Is Not Just CPU

Serialization can involve reflection/schema lookup, object traversal, encoding/decoding, buffer resizing, copying, compression, and network transfer. A smaller wire format is not necessarily faster if encoding/decoding CPU cost is prohibitive.

## 2. Distinguishing Copies, References, and Views

| Transfer Mechanism | Copies Payload? | Ownership/Lifetime |
| --- | --- | --- |
| Pass object reference | Does not copy object graph at handoff | Receiver can observe sender's mutations |
| Shallow copy | Copies container/references, typically not child objects | Child objects remain shared |
| Deep copy | Copies object graph per defined semantics | Cleaner ownership isolation, higher CPU/memory cost |
| Array/ByteBuffer slice | Creates a view sharing backing storage | View depends on original buffer's lifetime and mutations |
| Immutable value | Usually safe to share references | No copies needed to prevent mutation if truly immutable |
| Serialized bytes | Typically creates a fresh byte representation | Isolates object graphs at encode/decode and buffer cost |

### 2.1. Reference Sharing

Passing references within the same process does not copy payloads. However, if the producer keeps mutating an object after putting it into a queue, the consumer may read mutated data.

Dangerous example:

```java
byte[] buffer = new byte[1024];
fill(buffer, firstRecord);
queue.put(buffer);

// Producer reuses the same array before consumer finishes.
fill(buffer, secondRecord);
```

The consumer may receive a reference to the same array and observe the second record's payload. Either transfer ownership explicitly, use immutable payloads, copy at the boundary, or use a pool with acquire/release protocols.

### 2.2. Shallow Copies Do Not Isolate Child Objects

Creating a new list from an existing list only copies element references. If elements are mutable, both lists still share mutable state.

### 2.3. Deep Copies Can Be Expensive

Deep copies are useful when independent snapshots or ownership transfers across untrusted components are needed. On hot paths, deep-copying entire object graphs can generate high allocations and memory traffic. Identify which data genuinely needs isolation.

### 2.4. Views and Slices

Views let multiple handles access the same memory region with separate position/limit cursors. This avoids copies but increases responsibility for lifetime and mutation control.

In Java NIO:

- duplicate() creates a buffer view with independent position/limit/mark while sharing content.
- slice() creates a view starting at the original buffer's remaining region while sharing content.
- asReadOnlyBuffer() creates a read-only view that still shares the backing storage.

A read-only view prevents writes through that view; it does not stop another reference from mutating the backing storage.

### 2.5. When Copying Is the Right Choice

Copying can be sensible when:

- Consumers must retain payloads beyond the producer buffer's lifetime.
- Immutable snapshots are needed to fan out to multiple consumers.
- A buffer pool will reuse the memory region before consumers finish.
- Untrusted data needs isolation.
- Payloads are small and copy cost is lower than lock/ownership coordination overhead.

Do not eliminate copies at all costs. Weigh total cost against ownership complexity.

## 3. Buffer Ownership and Lifetimes

Reducing copies requires defining who owns a buffer at every moment.

A simple ownership model:

1. Producer acquires a free buffer.
2. Producer writes the payload.
3. Producer publishes the buffer to the consumer and transfers ownership.
4. Consumer reads/writes within allowed bounds.
5. Consumer finishes I/O or processing.
6. Consumer releases the buffer back to the pool.

```mermaid
stateDiagram-v2
    [*] --> Free
    Free --> ProducerOwned: acquire
    ProducerOwned --> ConsumerOwned: publish
    ConsumerOwned --> Free: release
    ProducerOwned --> Free: abort / release
```

### 3.1. Do Not Reuse Too Early

If a producer returns a buffer to a pool immediately after issuing an asynchronous write, the network client may not have finished reading it yet. Writing the next record into the buffer corrupts the in-flight payload.

Release only after a completion signal confirms the consumer is done using the buffer.

### 3.2. Multi-Consumer Fan-Out

If the same buffer goes to multiple consumers, no consumer may release the buffer while others still use it. Depending on design, use reference counting, leases, or per-consumer copies.

### 3.3. Immutable Boundaries

A straightforward strategy is keeping data mutable within a single stage, then publishing immutable payloads across queues. Consumers can safely share payloads when nothing mutates the backing storage.

### 3.4. Thread Safety

ByteBuffer is not thread-safe for concurrent reads and writes. duplicate() gives separate position/limit cursors without making contents independent. Synchronization or exclusive ownership is still required.

### 3.5. Backpressure and Buffer Lifetimes

When downstream slows down, published buffers may be held longer than expected. A bounded-capacity pool caps memory; when exhausted, producers must wait, reduce demand, or reject per policy. Unbounded pools merely turn the problem into memory growth.

## 4. Reducing Object Allocations on Hot Paths

A transformation can allocate many temporary objects:

```java
List<String> normalized = records.stream()
    .map(record -> record.customerId().trim())
    .filter(id -> !id.isEmpty())
    .map(id -> id.toLowerCase())
    .toList();
```

This snippet can create intermediate strings and lists. The JIT may optimize away some allocations under certain conditions, yet you should not assume all objects vanish.

### 4.1. Avoid Unnecessary Wrappers and Boxing

Generic collections such as List<Integer> store references to Integer objects rather than contiguous int arrays. Under high volume, boxing/unboxing and wrapper objects increase allocations and pointer chasing.

For math-heavy workloads, consider:

- int[], long[], double[].
- Specialized primitive collections.
- Primitive batches rather than one wrapper per record.
- APIs accepting primitives instead of generic objects when design permits.

Do not convert everything to primitives if records require multiple related fields; choose representations based on workload and readability.

### 4.2. Avoid Temporary Collections

Instead of allocating multiple lists just to concatenate results, use an accumulator with expected capacity or process in batches. Note that a mutable accumulator shared across threads requires synchronization or partition-local state.

### 4.3. Pre-Size Collections

If element counts can be estimated, initialize collections with appropriate capacity to avoid repeated resizing and backing-array copies.

```java
List<Record> batch = new ArrayList<>(expectedBatchSize);
```

Do not over-allocate huge capacities from unreliable estimates; that wastes memory unnecessarily.

### 4.4. Selective Object Reuse

Reusing objects cuts allocations but introduces long-lived mutable state that can leak across records or threads. Prefer reusing large buffers with explicit ownership; avoid prematurely pooling small objects because the JVM garbage collector typically handles short-lived objects efficiently.

### 4.5. Lambdas and Closure Captures

A capturing lambda can retain references to outer objects longer than expected. If a closure is submitted to an executor or serialized in a distributed framework, the captured object graph can be huge.

Avoid capturing an entire service/context when only a small value is needed:

```java
String tenantId = request.tenantId();
CompletableFuture<Result> result =
    input.thenApplyAsync(
        value -> transform(tenantId, value),
        workerExecutor
    );
```

This snippet captures only tenantId. If the lambda captures a large request, connection, session, or multi-field object, the closure retains those resources until the stage completes.

### 4.6. Partition-Local Aggregation

In distributed pipelines, aggregating locally per partition before shuffling reduces record and network volume. Use local accumulators and merge results instead of updating a shared global map per record.

## 5. Batching to Cut Per-Record Overhead

Batching groups multiple records into one processing unit:

```mermaid
flowchart LR
    R1["Record 1"] --> B["Batch of N"]
    R2["Record 2"] --> B
    R3["Record 3"] --> B
    RN["Record N"] --> B
    B --> ENC["Encode once"]
    ENC --> SEND["Send batch"]
```

Benefits:

- Fewer API/driver/network calls.
- Amortized header and framing overhead.
- Higher compression efficiency.
- Lower scheduling/callback overhead.
- Enables vectorized processing.

### 5.1. Overly Large Batches

Large batches increase:

- Memory holding payloads.
- Latency waiting for a full batch.
- Cost of retrying a failed batch.
- Tail latency and GC time.
- Risk of one large record pushing a batch over its byte budget.

### 5.2. Batching by Count and Byte Size

Capping only record count may fall short when payload sizes vary. Enforce all three:

- Max records per batch.
- Max bytes per batch.
- Max wait time before flushing.

### 5.3. Flushing the Final Batch

When the source completes, flush the final partial batch exactly once. When the source fails, policies may flush, discard, or persist pending batches; define this per sink semantics.

### 5.4. Batch-Aware Backpressure

Subscribers can request items matching batch buffer capacity. Do not request unbounded counts and hoard everything in memory. Account for in-flight bytes, not just in-flight counts.

### 5.5. Choosing Batch Size by Measurement

Benchmark multiple batch sizes and measure throughput, p95/p99 latency, memory, and retry cost. The optimal batch size for a network sink may differ from the optimal batch size for CPU transformations.

## 6. Buffer Reuse, Pooling, and Direct Memory

### 6.1. Reusing Buffers Within One Worker

If a worker executes sequentially and finishes using a buffer before the next record, a fixed buffer can be reused:

```java
ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);

while (hasNextRecord()) {
    buffer.clear();
    encodeNextRecord(buffer);
    buffer.flip();
    writeSynchronously(buffer);
}
```

This is safe only if writeSynchronously consumes the buffer before returning. For asynchronous writes, retain the buffer until completion.

### 6.2. Buffer Pools

Pooling can help for large buffers, costly allocations, or direct memory. A pool needs:

- Bounded capacity.
- Explicit acquire/release.
- Resetting position/limit before reuse.
- Exception handling so buffers are not leaked.
- Tracking leaks and hold durations.
- Never returning buffers to the pool while I/O still uses them.

### 6.3. Pooling Risks

Pooling adds complexity:

- Use-after-release: consumer accesses a buffer after returning it to the pool.
- Double release: the same buffer is returned twice.
- Retention: the pool hoards excess idle memory.
- Cross-tenant data leak: buffer not cleared before reassignment to another consumer.
- Contention: multiple threads compete on acquire/release.

Pooling is not always faster than fresh allocation. Benchmark on the real workload.

### 6.4. Direct ByteBuffers

ByteBuffer.allocateDirect() allocates buffers outside the heap. Direct buffers can suit native I/O by skipping some copies along certain paths, however:

- End-to-end zero-copy is not guaranteed.
- Allocation and reclamation can be costlier than heap buffers.
- Direct memory has its own limit and must be monitored.
- Reclaiming direct memory does not necessarily occur immediately when references drop; allocation/reclamation pressure can build under continuous creation.
- Cannot be accessed via array() like heap buffers.
- Still requires ownership/lifetime management and synchronization.

### 6.5. Zero-Copy Is a Property of a Specific Path

Zero-copy does not mean zero copies occur anywhere in the system. The kernel, NIC, TLS, compression, serialization, or frameworks may still copy data. Profile and inspect the exact API and platform semantics before assuming zero-copy.

## 7. Reducing Serialization and Deserialization

Serialization is necessary at boundaries such as network, disk, brokers, checkpoints, or process boundaries. Within the same process, however, serializing and immediately deserializing between two operators is usually wasted work unless isolation or persistence is needed.

### 7.1. Keep Internal Representations Stable

Within an intra-process graph segment, pass immutable objects or typed records instead of encoding to bytes and decoding immediately. Serialize only when crossing a genuine boundary.

### 7.2. Encode Once, Fan Out Bytes

If multiple consumers receive identical byte payloads, encode once and share an immutable buffer/view. Ensure every consumer finishes before reusing or releasing the buffer.

### 7.3. Schema-Based Serialization

Common formats carry trade-offs:

| Format | Characteristics | When to Consider |
| --- | --- | --- |
| JSON | Human-readable, interoperable, usually more bytes and parse CPU than binary | APIs/debugging/config |
| Protocol Buffers | Schema-driven, compact binary, generated code | Schema-backed RPC/event contracts |
| Avro | Schema evolution and data-centric serialization | Event/data platforms |
| CBOR/MessagePack | JSON-like binary representation | Flexible, compact payloads |
| FlatBuffers | Direct access to selected fields from laid-out buffers | Read-heavy paths needing minimal-copy access |
| Custom binary | Can be tightly tuned to workload | Only with clear versioning, validation, and ownership |

Do not choose a format solely by payload size. Measure encode/decode CPU, allocations, compatibility, schema evolution, and tooling.

### 7.4. Avoid Java Native Serialization for New Data Contracts

Java Object Serialization couples data to class/object layouts and brings overhead plus compatibility and security risks. For long-lived message contracts or cross-service boundaries, schema-based formats are easier to govern.

### 7.5. Avoid Repeated Encode/Decode Cycles

A graph may inadvertently:

1. Encode an object to JSON.
2. Enqueue the JSON.
3. Parse JSON back into an object.
4. Re-encode to JSON for another service.

If boundaries do not require schema translation or trust isolation, keep a suitable representation across stages and encode only at the true send point.

### 7.6. Compression

Compression reduces bytes over network/disk at the cost of CPU and potentially higher latency. Measure:

- Payload size before/after compression.
- Compression/decompression time.
- CPU utilization.
- Throughput and p95/p99.
- Batch size and compressibility.

Tiny or already-compressed payloads may see little or negative benefit from compression. Compression can also reduce random-access efficiency.

## 8. Java 17: Writing Multiple Records into a ByteBuffer

The example below encodes a batch into a pre-allocated buffer. Each record holds a long ID and a long amount:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.List;

public class BatchEncoder {
    record Payment(long id, long amountMinor) {}

    static ByteBuffer encode(
        List<Payment> payments,
        ByteBuffer target
    ) {
        target.clear();
        target.order(ByteOrder.BIG_ENDIAN);

        int required = Math.multiplyExact(payments.size(), Long.BYTES * 2);
        if (target.remaining() < required) {
            throw new IllegalArgumentException("Buffer capacity is too small");
        }

        for (Payment payment : payments) {
            target.putLong(payment.id());
            target.putLong(payment.amountMinor());
        }

        target.flip();
        return target.asReadOnlyBuffer();
    }

    public static void main(String[] args) {
        ByteBuffer reusable = ByteBuffer.allocateDirect(64 * 1024);
        List<Payment> batch = List.of(
            new Payment(101, 1250),
            new Payment(102, 990)
        );

        ByteBuffer encoded = encode(batch, reusable);
        System.out.println("Encoded bytes = " + encoded.remaining());
    }
}
```

The output is 32 bytes for two records. asReadOnlyBuffer() returns a read-only view sharing content with reusable; it does not copy the payload. Therefore, the caller must finish sending/reading encoded before calling encode again on the same reusable buffer.

The example uses fixed-width fields, so the decoder must know the schema and byte order. Production formats need versioning, validation, framing, size limits, and malformed-data handling.

## 9. Java 17: Transferring Buffer Ownership Across Async Boundaries

This example shows a buffer being reused only after an asynchronous consumer completes:

```java
import java.nio.ByteBuffer;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public class AsyncBufferHandoff {
    interface AsyncSink {
        CompletionStage<Void> write(ByteBuffer data);
    }

    static CompletableFuture<Void> send(
        ByteBuffer reusable,
        byte[] payload,
        AsyncSink sink
    ) {
        reusable.clear();
        if (reusable.remaining() < payload.length) {
            return CompletableFuture.failedFuture(
                new IllegalArgumentException("Payload exceeds buffer capacity")
            );
        }

        reusable.put(payload);
        reusable.flip();

        // The read-only view shares the backing memory.
        ByteBuffer ownedView = reusable.asReadOnlyBuffer();

        // Do not modify/reuse reusable until this stage completes.
        return sink.write(ownedView).toCompletableFuture();
    }
}
```

Callers must serialize calls to send on the same reusable buffer or assign one buffer per in-flight operation. Issuing a second send before the first finishes can overwrite the first payload.

In production, a pool should issue an exclusive buffer per write; the completion callback releases it back to the pool. Even when the sink fails, release must occur in whenComplete/finally per the ownership contract.

## 10. Reducing Copies Across Dataflow Graph Patterns

### 10.1. Fuse Transformations When Appropriate

If multiple operators simply map/filter data in the same process, the runtime can pipeline/fuse them to eliminate intermediate collections or queues. Fusion lowers overhead but can affect isolation, scheduling, and backpressure. Fuse only when semantics and observability remain intact.

### 10.2. Combine Before Shuffle

For keyed aggregations, local pre-aggregation before shuffling cuts records sent over the network. This is map-side combining:

```mermaid
flowchart LR
    A["Partition A records"] --> CA["Local combine"]
    B["Partition B records"] --> CB["Local combine"]
    CA --> SH["Shuffle partial aggregates"]
    CB --> SH
    SH --> FINAL["Final combine by key"]
```

Apply this only if the aggregation merges properly, typically requiring an associative combine and compatible state. For floating-point numbers or order-dependent logic, results may vary.

### 10.3. Avoid Materializing Between Nodes

If a node merely forwards data, prefer streaming/batch handoffs rather than building full in-memory lists. Queues still require bounded capacity and backpressure.

### 10.4. Locality and Partitioning

Keeping data close to processing nodes reduces network transfers. Partitioning appropriately by key helps keyed operations avoid repeated data movement. However, poor partitioning can introduce skew and hot partitions.

### 10.5. CompletableFuture

Avoid extra wrapper stages when direct composition works. Yet avoid cramming everything into one giant hard-to-debug callback. Optimize stage counts only after measuring allocation and scheduling overhead.

### 10.6. Reactive Streams

Use demand and bounded buffers to cap retained payloads. Do not request Long.MAX_VALUE and dump everything into an unbounded queue; doing so eliminates internal backpressure.

## 11. Testing Correctness After Reducing Copies

Representation optimizations can introduce ownership, aliasing, and lifetime bugs.

### 11.1. Aliasing Tests

- Does mutating the original buffer alter the view?
- Can a consumer read data after the producer reuses the buffer?
- Can a read-only view change via another reference?
- Do slices have the correct offsets/limits?

### 11.2. Buffer Lifecycle Tests

- Acquire followed by exactly one release.
- No double releases.
- Exceptions do not leak buffers.
- Cancellation/timeout still frees buffers.
- Async completion precedes reuse.
- Exhausted pool triggers clear backpressure or timeout.

### 11.3. Serialization Round-Trip Tests

\[
decode(encode(x)) \equiv x
\]

Equality checks must follow exact semantics: floating-point tolerances, nulls/optionals, timestamp precision, field defaults, and unknown fields.

### 11.4. Schema Compatibility Tests

Verify:

- New readers reading old writer data.
- Old readers reading new writer data if required by contract.
- New fields with proper defaults.
- Unknown enum/union values.
- Payloads missing required fields.
- Unsupported schema versions.

### 11.5. Concurrency Tests

When buffers are shared, run multiple producers/consumers and check record IDs, checksums, ordering, and duplicates. Do not check only total byte counts.

## 12. Measuring Allocations, Copies, and Serialization

Do not optimize by intuition. Measure before and after each change on the same workload.

| Metric | What to Know |
| --- | --- |
| Allocation rate | Bytes/second or bytes/operation allocated |
| Objects per operation | Objects created per record/batch |
| GC frequency/pauses | How often and how long GC runs |
| CPU profile | Share of CPU spent in encode/decode, copies, compression |
| Memory bandwidth | Whether memory copy/read/write bandwidth is saturated |
| Serialization latency | Encode/decode duration |
| Payload bytes | Size before/after encoding/compression |
| Queue depth/in-flight | Number of retained payloads |
| Throughput | Records/second or bytes/second |
| Tail latency | End-to-end p95/p99 |
| Direct memory | Off-heap buffer usage |

### 12.1. Java Flight Recorder (JFR)

JFR observes allocations, GC, threads, locks, and I/O events in JVM applications. Record representative workloads to find top allocating classes and blocked threads.

### 12.2. async-profiler

async-profiler captures CPU and allocation profiles with low overhead suitable for profiling. Inspect flame graphs to spot hot encode/decode, object construction, copy loops, or compression paths.

### 12.3. JMH

JMH suits microbenchmarks for:

- Single-record encode/decode.
- Varying batch sizes.
- Heap buffers vs. direct buffers.
- Buffer reuse vs. per-call allocation.
- Primitive representations vs. boxed representations.

Benchmarks require warm-up, measurement iterations, and protection against dead-code elimination. Do not draw conclusions from a single System.nanoTime call inside a unit test.

### 12.4. End-to-End Load Tests

Microbenchmarks omit networks, brokers, backpressure, and sinks. Run end-to-end load tests to check whether local optimizations improve throughput/p99 or merely shift the bottleneck to another stage.

### 12.5. Environment Control

Compare under identical JDK, heap, GC, CPU quota, input distribution, batch size, concurrency, and network conditions. Record configuration so results are reproducible.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Copying payloads across every operator | Higher memory bandwidth and allocations | Keep suitable internal representations |
| Sharing mutable objects without ownership | Data races and overwritten payloads | Transfer ownership or copy at boundaries |
| Slicing then reusing the original buffer | Consumers read newer data instead of old | Hold buffer until completion |
| Assuming read-only views make backing immutable | Other references can still mutate data | Enforce ownership/immutability across all references |
| Unbounded pools | Retention and direct memory growth | Bound pools, track acquire/release |
| Double release/use-after-release | Corruption and races | Clear leases/states, test lifecycles |
| Pooling every tiny object | Adds complexity/retention | Measure first; let GC handle short-lived objects |
| Boxing primitives on hot paths | Extra allocations and pointer chasing | Use primitive arrays/collections where suitable |
| Capturing huge object graphs in lambdas | Retains resources long, bloats serialized closures | Capture only small required values |
| Overly large batches | Higher memory and tail latency | Bound records, bytes, and wait time |
| Failing to flush final batch | Loses trailing records | Flush on completion |
| Serializing and deserializing between internal nodes | Wasted CPU and allocations | Keep typed/immutable representations |
| Picking JSON/binary purely by payload size | Overlooks CPU/compatibility trade-offs | Benchmark encode/decode and schema evolution |
| Compressing tiny payloads | Higher CPU with negligible byte savings | Measure compression ratio and latency |
| Assuming direct buffers guarantee zero-copy | False expectations on I/O paths | Profile and verify actual APIs |
| Optimizing before measuring | Complex code with zero gain | Use JFR/async-profiler/JMH and load tests |

## 14. Optimization Workflow for a Dataflow Pipeline

1. **Measure baseline:** throughput, p95/p99, allocations, GC, CPU, queues, and bytes/record.
2. **Map the data path:** mark sources, operators, queues, network, disk, and sinks.
3. **Count representation changes:** object-to-bytes, bytes-to-object, copies, and compression.
4. **Find hot allocations:** which classes are allocated most and in which stage.
5. **Define ownership:** who writes, who reads, and how long buffers stay live.
6. **Eliminate redundant copies:** use references/views where lifetime and mutation are controlled.
7. **Cut temporary objects:** primitives, pre-sized collections, partition-local accumulators.
8. **Batch sensibly:** cap records, bytes, and wait time.
9. **Reuse carefully:** bounded buffer pools or worker-local buffers.
10. **Optimize serialization:** encode once at boundaries, clear schemas, and measured compression.
11. **Preserve backpressure:** bounded queues and in-flight byte limits.
12. **Test correctness:** aliasing, ordering, checksums, round-trips, and lifecycles.
13. **Re-profile:** verify the bottleneck shrank or shifted elsewhere.
14. **Benchmark end-to-end:** same workload and configuration for comparison.
15. **Document trade-offs:** memory retention, complexity, latency, and pool/format owners.

## 15. Practice Exercises

### Exercise 1: Copy Cost

A pipeline receives 400,000 records/second with an average payload of 2 KB. One stage copies the entire payload exactly once.

1. Estimate bytes copied per second.
2. Why isn't this figure the total memory traffic?
3. Name two ways to reduce copying.

### Exercise 2: Slices and Ownership

A producer creates a ByteBuffer, sends slice() to a consumer, then calls clear() and writes a new record.

1. Does slice copy the payload?
2. Which data might the consumer read?
3. How should ownership be fixed?

### Exercise 3: Direct Buffers

A team proposes converting every byte[] to a direct ByteBuffer believing it achieves zero-copy.

1. Why is that conclusion inaccurate?
2. What costs does direct memory carry?
3. Which metrics should be measured before deciding?

### Exercise 4: Allocations

A hot path uses List<Integer> to process 20 million numeric values.

1. What costs can arise from boxing?
2. When are int[] or primitive collections appropriate?
3. Why benchmark rather than assuming it is always faster?

### Exercise 5: Batching

A sink receives one request per record. Batch size increases from 1 to 1000.

1. Which overheads can decrease?
2. Which risks increase?
3. What criteria should bound the batch?

### Exercise 6: Async Buffer Reuse

An asynchronous network write has not finished yet, while the producer already reuses the buffer.

1. What bug can occur?
2. When can the buffer be released?
3. How can in-flight buffer counts be bounded?

### Exercise 7: Serialization

Two in-process operators serialize an object to JSON and the next operator parses it right back.

1. What wasted costs may occur?
2. When is serialization still necessary?
3. Propose how to structure the representation.

### Exercise 8: Measuring Performance

After an optimization, allocations drop 40% while p99 latency increases 20%.

1. Can the optimization be declared successful?
2. What causes could raise p99?
3. What additional measurements are needed?

### Reference Answers

- **Exercise 1:** If 2 KB means 2,000 bytes, 400,000 × 2,000 = 800 MB/second of payload copied to the destination region. Since copying typically reads the source and writes the destination, read-plus-write memory traffic is roughly 1.6 GB/second. If sized as 2 KiB, payload copied is 819.2 MB/second, or about 781.25 MiB/second. This excludes cache behavior, object overhead, and other copies. Options include immutable views/ownership transfer or batching/encoding once at boundaries.
- **Exercise 2:** slice shares backing storage and does not copy the payload. The consumer can observe new data after the producer overwrites it. Retain buffer ownership until the consumer finishes, or copy the payload before reuse.
- **Exercise 3:** Direct buffers can avoid certain copies only on certain I/O paths; TLS, kernel, frameworks, or serialization may still copy. Allocation/reclamation is costlier and consumes separate direct memory. Measure throughput, p99, CPU, allocations, GC, direct memory, and bytes copied on real workloads.
- **Exercise 4:** Boxing creates wrappers/references, pointer chasing, and potential allocations. int[]/primitive collections suit dense numeric math when representations can be separated into primitives. Benchmark with JMH and real workloads because layout/cache/access patterns can shift outcomes.
- **Exercise 5:** Request/header/callback/scheduling overhead can drop and compression efficiency can improve. Large batches raise memory, wait latency, retry costs, and tail latency. Bound record count, byte size, and max wait time.
- **Exercise 6:** The consumer may read overwritten payloads. Release the buffer upon async write completion or when the API confirms it is no longer accessed. Use bounded pools, semaphores, or in-flight operation caps.
- **Exercise 7:** Encode/decode CPU, allocations, string conversions, and buffer copies. Serialization is required at network/disk/broker/checkpoint/process boundaries. Keep typed immutable objects internally, serializing once when crossing a boundary.
- **Exercise 8:** Not yet, because p99 degraded. Possible causes include pool contention, batch wait, memory retention, direct memory, queueing, or higher CPU in another stage. Measure stage p50/p95/p99, queue depth, lock wait, GC, CPU, serialization time, and end-to-end throughput.

## Summary

Reducing copies, allocations, and serialization can boost throughput, cut GC, and lower memory traffic in dataflow graphs. Start by pinpointing where payloads are copied or converted across representations; then evaluate keeping typed/immutable data, using views, primitive layouts, batching, or buffer reuse. Views and direct buffers do not automatically guarantee zero-copy; buffer pools require explicit ownership/lifetimes to prevent use-after-release, double releases, and memory retention. Serialization should sit at genuine boundaries, with schemas and formats chosen for compatibility, CPU, and payload size. Batching cuts overhead but must cap records, bytes, and wait times. Finally, test aliasing, round-trips, lifecycles, and backpressure; measure allocations, GC, serialization, p99, and throughput using JFR, profilers, JMH, and load tests. Optimization only counts when end-to-end results improve while graph semantics stay intact.