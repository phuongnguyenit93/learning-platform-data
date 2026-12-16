# Copying, Sharing, and Reusing Memory

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish **a logical value flowing across a graph edge** from the **physical memory** holding that value in a dataflow system.
- Explain the three strategies—**copy**, **share**, and **reuse**—and their trade-offs in cost and correctness.
- Analyze **ownership**, **lifetime**, **aliasing**, and risks of races, data overwrites, and use-after-return on buffers.
- Design fan-out/fan-in, asynchronous pipelines, and stateful nodes with explicit contracts on mutability and memory release timing.
- Apply immutable data, defensive copies, copy-on-write, read-only views, and buffer pools with accurate semantics.
- Connect memory management to `CompletableFuture`, Reactive Streams, backpressure, checkpoints, and distributed data transfer.

In **Dataflow Programming**, we view a program as a graph of transformations: a node receives tokens or records, processes them, and passes results to the next node. A logical diagram simply draws an edge `A → B`, yet real execution raises another question: **does A pass the value to B by copying bytes, transferring ownership of a memory region, or giving B a reference to shared memory?** This choice affects latency, throughput, memory consumption, and safe parallelism.

## 1. A Data Edge Does Not Imply a Data Copy

Consider an image-processing pipeline:

```mermaid
flowchart LR
    SOURCE["Read image"] --> DECODE["Decode to pixels"]
    DECODE --> RESIZE["Resize"]
    RESIZE --> ANALYZE["Analyze"]
    ANALYZE --> STORE["Store result"]
```

At the **logical** level, the edge `Decode → Resize` means `Resize` requires the output of `Decode`. At the **physical** level, that data might be a `byte[]` array, a `ByteBuffer`, native memory, a GPU memory block, or an object referenced by multiple nodes.

An edge can use any of these handoff modes:

| Handoff mode | What happens to the data | Example |
| --- | --- | --- |
| **Copy** | Allocates separate memory and copies contents | `byte[] next = payload.clone()` |
| **Share** | Multiple nodes reference existing memory | Two branches read the same immutable snapshot |
| **Move/transfer ownership** | Right to use the memory moves to the receiving node | Upstream stops touching the buffer after sending |
| **Reuse/in-place** | Once old data is no longer needed, reuse memory for new data | Filter node reuses a private buffer |
| **Copy-on-write** | Shared while read-only; copied when mutation is needed | Multiple readers; mutating branch makes a private copy |

A DAG diagram **does not dictate** which mode is chosen. Runtime and operator contracts determine whether data is copied. A streaming library may pass **Java object references** across multiple operators in the same JVM; when crossing a network or another process, data must typically be **encoded and transmitted as bytes** under a protocol.

### A Fan-Out Example

An event record is sent to two independent branches:

```mermaid
flowchart LR
    INPUT["Frame F"] --> SPLIT["Fan-out"]
    SPLIT --> A["Branch A: inspect"]
    SPLIT --> B["Branch B: statistics"]
    A --> JOIN["Combine results"]
    B --> JOIN
```

If both branches are **read-only**, sharing immutable memory avoids creating two copies. However, if branch A mutates `Frame F` directly while branch B reads it, branch B's outcome can depend on execution order. Because dataflow allows A and B to run concurrently, this risk becomes pronounced.

## 2. Memory Contracts: Who Owns, Who Mutates, Who Releases?

For data to flow safely through a graph, each operator needs a **memory contract** alongside its schema and data contract.

A contract can answer five questions:

1. **Ownership:** at the current point, who owns the buffer or controls its lifecycle?
2. **Mutability:** may the receiver read, mutate, or access only through an immutable interface?
3. **Aliasing:** which branches or objects still hold references to the same memory?
4. **Lifetime:** until what point does the memory remain valid, especially when callbacks or futures run later?
5. **Release:** who closes, returns to the pool, or frees the memory, and what must finish before release?

| Contract pattern | Producer's rights after sending | Consumer's rights | Safety condition |
| --- | --- | --- | --- |
| **Independent copy** | May keep/mutate original per contract | Owns its copy | Data needing isolation must actually be copied |
| **Immutable share** | May continue reading | Reads same value | No party mutates backing memory while shared |
| **Ownership transfer** | Must no longer access buffer | Owns and may mutate if permitted | Only one valid owner at any time |
| **Borrow for read** | Retains ownership; does not mutate during borrow | Temporary read access | Consumer finishes before lender mutates/frees |
| **Reference-counted buffer** | Transfers or retains a counted ownership share | Each branch owns one reference count | Increment/decrement counts accurately; no use after release |

Here **ownership** is a **design convention/contract**. Java lacks a static ownership checker equivalent to languages with a borrow checker; thus immutable objects, encapsulation, tests, and lifecycle-management libraries are used to enforce the contract.

### 2.1. Reference Aliasing

Two variables `left` and `right` can point to **the same array**:

```java
byte[] left = {1, 2, 3};
byte[] right = left;

right[0] = 9;
System.out.println(left[0]); // 9: same memory region
```

`right = left` copies only the **reference value**, not the elements. In a pipeline, passing `byte[]` to another operator without copying has the same effect. If operators run concurrently and write, synchronization, ownership transfer, or data separation is required.

### 2.2. Safe Sharing Usually Relies on Immutability

A Java `record` fixes field references, but does not automatically make data **inside** immutable:

```java
record Frame(String id, byte[] bytes) {}

byte[] source = {1, 2, 3};
Frame frame = new Frame("F-01", source);
source[0] = 9;             // Mutated via external reference
frame.bytes()[1] = 8;     // Mutated via record accessor
```

If you need a value object owning an independent copy, defensively copy both **on input** and **when returning the array**:

```java
import java.util.Objects;

public record SafeFrame(String id, byte[] bytes) {
    public SafeFrame {
        Objects.requireNonNull(id);
        bytes = Objects.requireNonNull(bytes).clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
```

This example guarantees **callers cannot mutate internal data via arrays passed in or returned out**, though every call to `bytes()` creates a copy, which carries cost. For large payloads with multiple read-only branches, consider a more immutable data representation to minimize copies, or expose a read interface with an explicitly managed lifecycle.

**Note:** `List.copyOf(sourceList)` creates a list where elements cannot be added or removed via the new reference, but it does not deep-copy **mutable elements** inside. Container immutability does not automatically make an entire object graph immutable.

## 3. Copying Data: When Is It Needed and What Does It Cost?

**Copying** creates separate memory with the same logical content, letting producer and consumer evolve independently. It is a straightforward way to prevent one branch from accidentally mutating data another branch is using.

Example:

```java
byte[] original = {10, 20, 30};
byte[] forTransform = original.clone();

forTransform[0] = 99;
System.out.println(original[0]);    // 10
System.out.println(forTransform[0]); // 99
```

Copying is particularly useful when:

- One branch needs an **in-place** transformation while another still needs the original data.
- An external API or library **has permission to mutate** input objects you do not control.
- You want a **snapshot** at a point in time for comparison, replay, or debugging.
- Data crosses a process boundary, requiring serialization, encoding, or separate memory lifecycles.
- Exclusive access to a memory region cannot be proven.

### 3.1. Cost of Copying

Copying consumes memory for the new buffer, plus CPU and memory bandwidth for reading and writing. With large buffers, allocation and garbage collection can also be significant.

Suppose a source generates **1,000 frames/second**, each **64 KiB** long. Payload throughput from the source is roughly:

\[
1000 \times 64\ \mathrm{KiB/s} = 62.5\ \mathrm{MiB/s}
\]

If each frame is **fully copied three times** into three new buffers, the copies alone allocate roughly **187.5 MiB/s of new data** (excluding object headers, metadata structures, fragmentation, and the original buffer). Depending on the JVM and runtime, this can increase GC pressure and lower throughput.

These numbers illustrate **allocation traffic caused by copying**, not a performance prediction for a specific machine; copies also require memory reads and writes, and runtimes optimize differently.

### 3.2. Shallow Copy vs. Deep Copy

```java
List<byte[]> original = new ArrayList<>();
original.add(new byte[] {1, 2});

List<byte[]> shallow = new ArrayList<>(original);
shallow.get(0)[0] = 9;

System.out.println(original.get(0)[0]); // 9
```

This is a **shallow copy**: the new list differs from the old list, yet the `byte[]` element is still the same object. **Deep copy** copies inner data as required, such as iterating elements and calling `clone()` on each array.

Deep copying is not always needed. If elements are `String`, `Long`, or genuinely immutable types, copying the containing list can suffice. Identify **which object classes can be mutated** rather than mechanically deep-copying the entire system.

## 4. Sharing Data: Zero-Copy Does Not Mean Automatic Safety

**Sharing** lets multiple consumers use a single memory region. For data that is **never mutated** while shared, this avoids repeated allocations and byte transfers.

```mermaid
flowchart LR
    PRODUCER["Producer"] --> IMM["Immutable snapshot"]
    IMM --> READ1["Consumer A: read-only"]
    IMM --> READ2["Consumer B: read-only"]
    IMM --> READ3["Consumer C: read-only"]
```

Benefits can include:

- Fewer copies for fan-out and multicast within the same memory space.
- Lower allocation/GC pressure for large payloads.
- Allowing multiple computations to share normalized data without re-decoding.
- Supporting caching and reuse of pure results when inputs and processing versions are unchanged.

However, **zero-copy** must be understood with respect to a specific boundary: avoiding copies between two operators inside the same JVM does not mean there are no copies during deserialization, socket writes, kernel transfers, or GPU transfers. Never label an entire pipeline zero-copy just because one segment shares references.

### 4.1. `ByteBuffer`, Views, and Backing Data

Java NIO provides views over the same memory region:

```java
import java.nio.ByteBuffer;

ByteBuffer source = ByteBuffer.allocate(8);
source.putInt(0, 123);

ByteBuffer readerA = source.asReadOnlyBuffer();
ByteBuffer readerB = source.asReadOnlyBuffer();

System.out.println(readerA.getInt(0)); // 123
System.out.println(readerB.getInt(0)); // 123

source.putInt(0, 456);
System.out.println(readerA.getInt(0)); // 456
```

`asReadOnlyBuffer()` forbids writes **through the view** and maintains separate position/limit cursors per view, yet **does not freeze the underlying memory**. While `source` remains writable, values read through views can still change. `duplicate()` and `slice()` also share backing contents. Never let multiple branches read a mutable `ByteBuffer` and assume safety solely because they call `asReadOnlyBuffer()`.

To guarantee a truly immutable snapshot, control write access across **every reference** to the backing buffer, or copy when you cannot.

### 4.2. Copy-on-Write (COW)

**Copy-on-write** allows multiple consumers to share reads and allocates a copy only when a consumer needs to mutate. Example:

```mermaid
flowchart LR
    SRC["Snapshot S"] --> FORK["Fan-out"]
    FORK --> A["Reader A: uses S"]
    FORK --> B["Reader B: uses S"]
    FORK --> COW["Writer C: copies S to S'"]
    COW --> WR["Writer C: mutates S'"]
```

A COW system must know **when data is still shared**, typically via ownership or reference counting, so a copy is split off before writing. If two branches write into a shared snapshot without splitting, it is no longer true COW. COW suits **read-heavy, write-rare** workloads; if nearly every branch mutates, copy overhead remains high.

## 5. Reusing Memory: Optimizing via Lifetime Knowledge

**Reuse** differs from sharing: after old data is no longer needed, the memory can hold **new data**. For instance, a stream of fixed-size image frames can reuse a pool of `byte[]` arrays to avoid continuous allocations.

To reuse safely, you must prove:

1. No consumer is still reading or writing the old data.
2. No pending future/callback holds a reference that will run later.
3. No fan-out node, checkpoint, or buffer needs the old data for replay.
4. The reusing party holds **exclusive** ownership, or appropriate synchronization exists.
5. New data is initialized across the proper bounds so leftover bytes from a previous turn are never misread.

A typical lifecycle looks like:

```mermaid
stateDiagram-v2
    [*] --> Available
    Available --> Leased: borrow()
    Leased --> InUse: read / write
    InUse --> Waiting: hand off to async task
    Waiting --> Leased: all consumers finish
    InUse --> Leased: sync processing done
    Leased --> Available: return()/close()
```

This diagram is a **lifecycle contract**. An implementation may merge `Leased` and `InUse`; the critical rule is that a buffer **must never return to the pool before all consumers finish using it**.

### 5.1. Why Fan-Out Complicates Reuse

```mermaid
flowchart LR
    PROD["Producer creates buffer B"] --> A["Branch A: fast processing"]
    PROD --> C["Branch B: slow processing"]
    A --> END1["A finishes"]
    C --> END2["B finishes"]
    END1 -.-> GATE["Return B only after both A and B"]
    END2 -.-> GATE
```

If the producer sees branch A finish and reuses `B` while branch B is still reading, branch B's data can be overwritten. **Last-use timing** must consider **every branch with access**, including queued work.

For finite DAGs, a runtime can use lifetime/liveness analysis to check whether a buffer still has consumers. However, DAG topology alone is insufficient when nodes spawn callbacks, store references in state, or launch untracked work outside the graph.

### 5.2. Buffer Pool

A **buffer pool** pre-allocates a number of buffers and supports borrow/return. Under high demand, pooling can reduce allocations and GC, at the cost of managing capacity and lifetimes.

Java 17 example illustrating **a single owner borrowing a buffer at a time**:

```java
import java.util.concurrent.ArrayBlockingQueue;

public class BufferPoolDemo {
    static final class BufferPool {
        private final ArrayBlockingQueue<byte[]> available;

        BufferPool(int capacity, int bufferSize) {
            if (capacity <= 0 || bufferSize <= 0) {
                throw new IllegalArgumentException("Positive sizes required");
            }
            available = new ArrayBlockingQueue<>(capacity);
            for (int i = 0; i < capacity; i++) {
                available.add(new byte[bufferSize]);
            }
        }

        Lease borrow() throws InterruptedException {
            return new Lease(available.take());
        }

        final class Lease implements AutoCloseable {
            private byte[] buffer;

            private Lease(byte[] buffer) {
                this.buffer = buffer;
            }

            byte[] bytes() {
                if (buffer == null) {
                    throw new IllegalStateException("Lease already closed");
                }
                return buffer;
            }

            @Override
            public void close() {
                if (buffer != null) {
                    byte[] released = buffer;
                    buffer = null;
                    if (!available.offer(released)) {
                        throw new IllegalStateException("Pool capacity exceeded");
                    }
                }
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BufferPool pool = new BufferPool(2, 1024);

        try (BufferPool.Lease lease = pool.borrow()) {
            byte[] buffer = lease.bytes();
            buffer[0] = 42;
            System.out.println(buffer[0]); // 42
        } // Buffer is returned to pool after use
    }
}
```

Run:

```bash
javac BufferPoolDemo.java
java BufferPoolDemo
```

**Example limitations:** `bytes()` returns the underlying array reference, so Java cannot stop callers from retaining that reference and **using it after `close()`**. `Lease` also demonstrates single-owner usage obeying the contract and is not designed for concurrent threads calling `close()`/`bytes()`. Production pools may restrict raw access, use reference counting, detect double-releases, and track leaks. When a buffer is re-borrowed, old bytes **remain** unless overwritten/cleared; sensitive data requires explicit zeroing rules.

### 5.3. Warning with `CompletableFuture`

This is a common lifetime bug:

```java
// Pseudocode: WRONG, because lease closes before the future is guaranteed to finish.
try (var lease = pool.borrow()) {
    CompletableFuture.runAsync(() -> process(lease.bytes()), executor);
}
```

The task may still be reading when `close()` returns the buffer to the pool for the next turn to overwrite. **Tie release to the completion of every branch using the buffer**:

```java
// Pseudocode: lifetime is held until all branches complete.
var lease = pool.borrow();
try {
    var left = CompletableFuture.runAsync(
        () -> inspect(lease.bytes()), executor);
    var right = CompletableFuture.runAsync(
        () -> checksum(lease.bytes()), executor);

    CompletableFuture.allOf(left, right).join();
} finally {
    lease.close();
}
```

Additional conditions: both branches are **read-only** while sharing the buffer, functions do not retain references for use after futures complete, and no external consumer exists outside the two futures. If mutation is required, use private copies, ownership transfer, or buffers with exclusive write rights. `CompletableFuture.allOf(...).join()` handles completion dependencies of the two futures, and does not automatically prove side activities inside a task stopped if a task spawned detached unawaited work.

## 6. In-Place Reuse and Last-Use Analysis

A transformation can write **directly into its input buffer** to save allocating another buffer:

```text
decode(input) -> normalize(buffer) -> encode(buffer)
```

Suppose `normalize` updates bytes in place. If the buffer has **one owner**, no consumer needs pre-normalized data, and no overlapping reads exist, in-place reuse can fit well. However, in this graph:

```mermaid
flowchart LR
    INPUT["Original buffer"] --> HIST["Compute histogram"]
    INPUT --> NORMAL["Normalize in-place"]
    HIST --> JOIN["Combine results"]
    NORMAL --> JOIN
```

`Normalize` **must not** mutate shared memory while `Histogram` needs the original values. Options include:

- Giving a **copy** to `Normalize` and preserving original data for `Histogram`.
- Running `Histogram` to completion first, then handing exclusive ownership to `Normalize`, if that ordering fits requirements and introduces no deadlock-causing false dependencies.
- Computing `Histogram` from a snapshot or immutable representation so it can run in parallel with the transform.

In-place decisions must rest on **the dependency graph and mutation contracts**, not merely seeing two operators adjacent along a path.

### 6.1. Reference Counting for Fan-Out

One lifetime-management technique is **reference counting**:

1. When a buffer is handed to two independent consumers, increment valid ownership counts per contract.
2. Each consumer decrements its count when finished, including on error/cancellation paths.
3. Only when the final ownership share is released can the buffer be reused.

Common pitfalls: if a branch calls `release()` twice, or forgets to call it, this causes **use-after-release** or a **leak**, respectively. Under concurrent access, count updates must be thread-safe. Reference counting also does not by itself prevent **memory from being mutated** while multiple readers exist; ownership/lifetime and mutability are separate issues.

In systems with cyclic object graphs, pure reference counting can suffer from retention cycles and needs suitable lifecycle/collection policies. This is a runtime implementation detail, not a mandate for every dataflow application to write its own reference counter.

## 7. Relation to Asynchronous Processing Models

### 7.1. `CompletableFuture`: Futures Do Not Manage Ownership for You

`CompletableFuture` expresses dependencies among asynchronous results. It supports `thenApply`, `thenCombine`, `allOf`, and DAG composition, yet **does not automatically copy input data** or stop two callbacks from mutating the same array.

A safer example with two branches reading an immutable list:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ImmutableFanOut {
    record Order(String id, List<Long> pricesInCents) {
        Order {
            pricesInCents = List.copyOf(pricesInCents);
        }
    }

    record Quote(String id, long subtotal, long shipping, long total) {}

    static long subtotal(Order order) {
        long sum = 0;
        for (long price : order.pricesInCents()) {
            sum = Math.addExact(sum, price);
        }
        return sum;
    }

    static long shipping(Order order) {
        return order.pricesInCents().size() >= 3 ? 0 : 1_500;
    }

    public static void main(String[] args) {
        Order order = new Order("O-101", List.of(2_500L, 3_000L));
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<Long> price = CompletableFuture.supplyAsync(
                () -> subtotal(order), executor);
            CompletableFuture<Long> delivery = CompletableFuture.supplyAsync(
                () -> shipping(order), executor);

            CompletableFuture<Quote> result = price.thenCombine(delivery,
                (sub, ship) -> new Quote(
                    order.id(), sub, ship, Math.addExact(sub, ship)));

            System.out.println(result.join());
            // Quote[id=O-101, subtotal=5500, shipping=1500, total=7000]
        } finally {
            executor.shutdown();
        }
    }
}
```

Both branches share `Order`, whose list contains immutable `Long` elements fixed via `List.copyOf`. Copying the entire list per future is unnecessary. Note that this is a small-data example to clarify contracts and **does not prove** parallel execution is always faster than sequential processing.

### 7.2. Reactive Streams: Backpressure Manages In-Flight Element Counts

In Reactive Streams, a `Publisher → Processor → Subscriber` chain lets consumers signal demand via `Subscription.request(n)`. This bounds how many undelivered elements upstream may emit under the contract, helping control **tokens currently in processing or waiting**.

However:

- `request(n)` **does not release** a `ByteBuffer` or prevent a payload from being mutated after emission.
- A processor may hold buffers inside a window/join, so requested count does not always equal total buffers retained across the pipeline.
- With fan-out, a slow branch can extend a buffer's lifetime even after a fast branch releases its reference.
- A runtime may copy, share, or buffer in its own way; check the contracts of the framework and operators in use.

```mermaid
flowchart LR
    PUB["Publisher: produces frame"] --> PROC["Processor: transform"]
    PROC --> SUB["Subscriber: sink"]
    SUB -.->|"demand request(n)"| PROC
    PROC -.->|"upstream demand"| PUB
```

Some libraries use **pooled/reference-counted buffers** requiring users to call `release`; others rely on GC or immutable objects. Do not infer memory-management strategy solely from the fact that a system uses the Reactive Streams API.

### 7.3. Backpressure and Queued Memory

Suppose each frame occupies **128 KiB**, and at peak load **2,000 frames** sit in queues or operator state. Payloads alone occupy roughly:

\[
2000 \times 128\ \mathrm{KiB} = 250\ \mathrm{MiB}
\]

This excludes wrapper objects, join keys, metadata, caches, and copies. If downstream stays slower than upstream over time, pools can exhaust buffers or heap usage can climb continuously. Combine **bounded queues, demand/backpressure, timeouts, concurrency limits, and overload policies**. A pool only reuses already-allocated buffers; it creates no extra processing capacity and does not eliminate bottlenecks on its own.

## 8. Distributed Data: In-Process Sharing vs. Network Transmission

When two operators run in the same JVM, they can exchange object references if the contract allows. When they live in **different OS processes or machines**, memory addresses in process A have no direct meaning in process B. This typically requires:

1. Converting data to a transferable representation (**serialization/encoding**).
2. Transmitting over network, IPC, or structured shared memory.
3. Reconstructing readable views or memory on the receiving side (**deserialization/decoding**).

```mermaid
flowchart LR
    A["Worker A: object/buffer"] --> SER["Encode / serialize"]
    SER --> NET["Network / transport"]
    NET --> DES["Decode / deserialize"]
    DES --> B["Worker B: object/buffer"]
```

Some network stacks support *zero-copy* along part of the path, yet claims of "zero copies" must specify **which layer avoids copying** (application, native buffer, kernel, device). There is no default guarantee that end-to-end data involves zero copies.

In systems with checkpoints, replay, and stateful operators, buffers may also need to be **retained** or durably persisted until a checkpoint finishes. Returning a buffer to a pool too early can overwrite state or unacknowledged messages. Conversely, keeping every buffer unboundedly for replay increases memory consumption.

### 8.1. Physical Copy vs. Logical Value Reconstruction

When a record is serialized and sent to another machine, the receiver obtains an **independent data representation**. It may carry the same **logical value** while occupying a different object and memory region. When designing data contracts, separate:

- **Content preservation:** do fields and values match schema, version, and types?
- **Ownership preservation:** who is responsible for freeing buffers on each machine?
- **Order/turn preservation:** are tags, keys, or sequences present for accurate joins?
- **Consistency preservation:** can failures be replayed/retried without duplicate side effects?

Using `byte[]`, `ByteBuffer`, or a fast serializer addresses only part of these requirements.

## 9. Designing Per-Node Memory Contracts

Consider an image ingestion pipeline with parallel branches:

```mermaid
flowchart LR
    SRC["Source: receive frame"] --> DECODE["Decode"]
    DECODE --> FEATURE["Extract features"]
    DECODE --> THUMB["Make thumbnail"]
    FEATURE --> JOIN["Join by frameId"]
    THUMB --> JOIN
    JOIN --> STORE["Store result"]
```

One viable contract design:

| Node | Input | Memory rights | Lifecycle rule |
| --- | --- | --- | --- |
| Source | Bytes from network | Owns receive buffer | Return to pool only after downstream takes ownership or finishes reading |
| Decode | Received buffer | Reads input, creates pixel snapshot | Close input per contract after decoding |
| Extract features | Pixel snapshot | Read-only | Release read access when future completes |
| Make thumbnail | Pixel snapshot | Reads snapshot only; creates new output | Never mutate shared snapshot |
| Join | Two results for same `frameId` | Holds small objects or needed handles | Timeout/close once both branches arrive or on error |
| Store | Complete result | Performs I/O side effect | Commit/rollback per write and idempotency policy |

If `Make thumbnail` needs to mutate pixels **in-place**, it must receive a **copy** or exclusive ownership after all other readers finish. If `Extract features` retains an asynchronous reference, wait for it to finish before reusing the old buffer.

### 9.1. Checklist for Every Data Edge

1. **Is data passed by value or reference?** In Java, passing an object reference does not copy object contents.
2. **Will any fan-out branch mutate the input?** If so, split a copy or schedule explicit ownership transfer.
3. **Are there asynchronous or stateful consumers?** If so, lifetimes must extend until consumers genuinely finish.
4. **Who is responsible for releasing?** Avoid both sides releasing or neither side releasing.
5. **Are snapshots needed for replay/checkpoint?** If so, never overwrite backing memory before snapshots are durable.
6. **Are in-flight buffers bounded?** Without bounds, backpressure may not stop accumulation on a branch.
7. **Is the data sensitive?** If so, apply appropriate zeroing/clearing and access controls.

### 9.2. Choosing a Strategy by Requirement

| Scenario | Starting strategy | What to verify |
| --- | --- | --- |
| Small, easily mutable data | Copy/defensive copy | Is allocation cost actually significant? |
| Many branches reading large payloads | Share immutable/read-only contract | Do all references forbid writing to backing memory? |
| One branch mutates while others only read | Copy-on-write or private copy | When copies occur; who retains ownership? |
| Sequential steps, single owner | In-place reuse | Have all reads of old data genuinely finished? |
| High-rate stream, stable buffer size | Bounded buffer pool | Pool limits, pool exhaustion handling, release on error |
| Heavy async and large fan-out | Reference counting/runtime leases | Cancellations, retries, double release, final lifetime |
| Cross-process/cross-machine communication | Serialization or dedicated transport | Boundaries, formats, lifetimes, checkpoints, actual cost |

Practical principle: **prefer clear contracts and immutable data at uncontrolled boundaries**, then benchmark to see whether reducing copies justifies the complexity of ownership/pooling. Optimizing memory without preserving correctness causes far harder-to-reproduce bugs than the allocation savings are worth.

## 10. Practice Exercises

### Exercise 1: Spotting Aliasing

Given:

```java
byte[] input = {1, 2, 3};
byte[] a = input;
byte[] b = input;
a[1] = 99;
System.out.println(b[1]);
```

1. What value is printed?
2. If two branches call `a[1] = 99` and `sum(b)` concurrently, what can `sum` depend on?
3. Give two fixes so the summing branch always reads the original data.

### Exercise 2: Lifetime with Futures

A producer borrows buffer `B` from a pool, launches two `CompletableFuture`s for image processing and checksum calculation, and returns `B` before waiting for results. Explain the bug that can occur and write the proper return rule. If image processing mutates pixels, can both branches share `B`?

### Exercise 3: Memory Capacity Calculation

Each buffer takes **256 KiB**. The pipeline allows at most **64 borrowed buffers** and has allocated the entire pool.

1. How many MiB do the pool's payloads alone occupy?
2. If 128 additional unreturned 256 KiB frames exist **outside the pool** at the same time, how many MiB of additional payload is that?
3. Why does increasing pool size not solve a sink that is persistently slower than the source?

### Exercise 4: Choosing a Strategy

A frame has two consumers: `Histogram` is read-only and `Blur` wants to write pixels directly. Propose a strategy allowing them to run concurrently while preserving original data for `Histogram`. If **allocating a copy is forbidden**, how must execution order and ownership change?

### Reference Answers

- **Exercise 1:** Prints `99` because `a`, `b`, and `input` point to the same array. Under concurrency, the sum can observe pre- or post-mutation data depending on access order and synchronization. Fix by copying `input` for the mutating branch, or forcing the read branch to complete before handing write ownership to branch A.
- **Exercise 2:** The buffer can be re-borrowed and overwritten while futures are still reading, causing wrong results or races. Return only after **all using branches finish** and no references remain in use; use `allOf(...).join()` with `finally`, or framework reference counting/leases. If one branch mutates pixels, give it a separate copy or do not overlap the two operations on the same buffer.
- **Exercise 3:** `64 × 256 KiB = 16 MiB`. Adding `128 × 256 KiB = 32 MiB` outside the pool gives `48 MiB` of payloads mentioned, excluding metadata. A larger pool only holds backlog longer when the source continuously outpaces the sink; backpressure, in-flight limits, or faster sink capacity is needed.
- **Exercise 4:** Give a copy to `Blur` and keep an immutable original snapshot for `Histogram`; both can run in parallel. If copying is disallowed, run `Histogram` to completion first, then transfer exclusive ownership of the frame to `Blur`, provided no other consumer still needs the original.

## Summary

In dataflow, **copy** gives branches independent memory, **share** reduces cost when branches read data under an immutability contract, and **reuse** lowers allocations by recycling memory after last use. No choice is safe by DAG shape or async APIs alone: **ownership, mutability, aliasing, lifetime, and release** must be defined on every edge. With fan-out, futures, Reactive Streams, state, checkpoints, or distributed execution, lifecycle rules matter even more. Clear contracts combined with backpressure and buffer bounds form the foundation for optimizing performance while preserving pipeline correctness.
