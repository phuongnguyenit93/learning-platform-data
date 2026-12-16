# Alignment, Padding, and Layout Control Limits on the JVM

In **Data-Oriented Programming (DOP)**, a data structure is part of the processing contract: which field carries what meaning, who owns values, who may mutate them, and which transformations consume/return them. Yet when a pipeline processes millions of records, identical logical representations may not share **identical memory and CPU access costs**. Two classes with the same fields can carry headers, references, and alignment gaps; two threads writing independent values can still contend over the same cache line.

This lesson belongs to the **Memory Layout** chapter of module `DATA_ORIENTED_PROGRAMMING`. We will explore **alignment**, **padding**, object/array layout on the **JVM**, *false sharing* risk, and above all **the limits of what Java actually lets you control**. We then connect this to columnar structures (SoA), ECS, batch processing, and SIMD, without trading correctness for assumptions unguaranteed by the language or JVM.

After this lesson, you will be able to:

1. Distinguish domain data size from heap object size, including headers, references, and padding.
2. Explain why field declaration order does not equate to a guaranteed physical byte order.
3. Recognize intra-object/trailing padding and *false sharing* across multiple threads.
4. Separate Java's language contract from HotSpot or specific JVM implementation details.
5. Design compute kernels over primitive arrays with clear ownership, independent of internal object layouts.
6. Use layout inspection and benchmarking tools within their proper scope, avoiding assumptions like "optimizations are guaranteed faster."

## 1. What Are Alignment and Padding?

**Memory alignment** is the rule or property that a value sits at an address matching a given byte boundary. For instance, "8-byte alignment" means the starting address is a multiple of 8. Some architectures/instructions access data more efficiently when properly aligned; misaligned reads in other access paths may require extra work or face restrictions.

**Padding** consists of bytes that do not directly carry business field values, yet exist to satisfy alignment, metadata, or layout policies. It can appear:

- **Between fields:** so the next field starts at a suitable offset.
- **At the end of an object:** so total object size meets alignment/layout rules.
- **In intentionally padded structures:** to space apart fields written by multiple threads or separate regions along cache lines.
- **At the array/buffer level:** from headers, leading/trailing regions, or allocated capacity exceeding active elements.

### 1.1. A Byte Model to Understand Padding

Suppose a hypothetical structure contains `byte flag`, `long counter`, and `int status`, and *just for this diagram* assume `long` must start on a multiple of 8:

```text
Byte offset:  0       1 ... 7   8 ... 15     16 ... 19   20 ... 23
             +------+---------+------------+-----------+----------+
Content:     | flag | padding |  counter   |  status   | padding  |
             +------+---------+------------+-----------+----------+
Field sizes: 1 + 8 + 4 = 13 bytes.
Diagram size: 24 bytes due to 11 bytes of padding.
```

**Crucially:** this is **an illustrative diagram**, not the layout a JVM is forced to generate for a Java class with those three fields. Java objects also have headers; HotSpot can reorder fields, apply different alignment rules, or optimize allocations. Do not deduce "every object of this kind is 24 bytes long" from the diagram.

### 1.2. Java Specifies Primitive Widths, Not Every Address

Java specifies value domains and basic widths for numeric types like `byte` (8-bit), `short`/`char` (16-bit), `int`/`float` (32-bit), and `long`/`double` (64-bit). However, **Java object total size does not equal the sum of field widths**, and the language spec offers no standard function telling you "what is the address of the k-th field."

In particular, `boolean` is a logical type holding only `true/false`; you must not take "1 bit conceptually" to claim `boolean[]` or a `boolean` field always occupies one bit or one byte on every JVM.

## 2. Behind a Java Object

An ordinary object on a typical JVM has:

1. **Object metadata**, commonly called the *object header*: runtime data such as class identification and object state management; encoding depends on the JVM.
2. **Data fields** of primitive types or reference slots pointing to other objects.
3. **Padding/alignment gaps**, if needed by implementation policy.

For array objects, the runtime also manages **array length**; primitive array elements are not individual boxed objects. Below is a conceptual view:

```mermaid
flowchart LR
    subgraph A["Regular Object"]
      H["JVM Header"] --> F1["Primitive Fields"]
      F1 --> R["Reference Slot"]
      R --> PAD["Possible Padding"]
    end
    R -. "points to" .-> OTHER["Another Object in Heap"]
    subgraph B["int[]"]
      AH["Header + Length"] --> V["int Element Region"]
      V --> AP["Trailing Alignment if Needed"]
    end
```

Boxes in the diagram **do not represent Java-guaranteed offset order**. GC can relocate objects at certain points, JVMs can use different header formats, and the JIT can eliminate allocating an intermediate object when proving it need not exist physically.

### 2.1. 64-Bit HotSpot, Compressed References, and Object Headers

On many common 64-bit HotSpot configurations, **compressed ordinary object pointers** (*compressed oops*) allow reference slots to use fewer bytes than a full 64-bit pointer. Some configurations use 4-byte references instead of 8-byte ones; whether enabled depends on JVM version, heap size, startup policy, and architecture.

Likewise, object header size/format and class-pointer encoding can change across JDK releases and configurations (including header optimization efforts in newer JVMs). Thus claims like "an object header is always 12 bytes" or "Java references are always 8 bytes" are **not portable contracts**.

An illustrative example often used to catch estimation mistakes:

```java
final class Reading {
    byte quality;
    long timestampMillis;
    int count;
}
```

Total numeric payload is `1 + 8 + 4 = 13` bytes. Yet creating one million `Reading`s incurs real heap usage including metadata, alignment, reference arrays if stored in `Reading[]`, and memory-management overhead. **Never** multiply `13 × 1_000_000` and treat it as the total size of the object graph.

### 2.2. Field Declaration Order Is Not a Binary ABI

Example:

```java
final class Packet {
    byte type;
    long requestId;
    int payloadLength;
    boolean valid;
}
```

We can read the declaration order in source code, yet **must not use that order to infer real offsets** or send a Java object directly as raw network protocol bytes. The JVM may reorder fields to reduce padding; inheritance hierarchies and other optimizations can also influence layout.

If business logic requires exact binary layout on disk or wire, **define an explicit serialization format** (byte order, widths, offsets, version, padding if any) and encode/decode via an appropriate API such as `ByteBuffer`. Do not treat a Java object as a C `struct` with a stable ABI.

### 2.3. `record` Does Not Automatically Become an Inline Struct

Java `record`s are great for describing data and creating readable contracts:

```java
record Position(float x, float y) {}
Position[] positions = new Position[100_000];
```

In standard Java 17, `positions` is an **array of references to `Position` objects**, not a contiguous block directly embedding each `float` pair. Concise `record` syntax is not a guarantee about how object array elements are packed in the heap.

If you need `x` and `y` streams to actually be contiguous primitive arrays for arithmetic processing, use `float[] x` and `float[] y`. That is an **active structural data layout choice**, not asking the JVM to expose field offsets of a record.

## 3. How Does Padding Affect Memory and Caches?

Padding is not always bad: it can be the necessary price for the CPU or runtime to handle objects safely and efficiently. Yet with millions of small elements, **per-object overhead** can become most of the working set.

| Cost Region | When It Appears | Potential Impact |
| --- | --- | --- |
| Object header | Many small objects | Memory higher than payload; GC pressure. |
| Reference slot | `Reading[]` or `List<Reading>` | Must read reference before reading object fields. |
| Inter-/post-field padding | Implementation alignment policies | Object size can exceed sum of fields. |
| Spare capacity | `ArrayList` and growable structures | Allocated capacity can exceed logical element count. |
| Scattered heap layout | Objects allocated at different times | Lower locality when scanning values of the same kind. |
| Intentional anti-contention padding | Concurrent structures | Extra RAM to reduce cache-line ownership bouncing. |

### 3.1. Primitive Arrays Reduce *Per-Element* Overhead

An `int[]` of `N` elements has `4N` bytes of numeric payload, plus header/alignment of **a single array object**. A `long[]` has `8N` bytes of payload. That counts the data payload, not a promise on total `getObjectSize` across every JVM.

With `Integer[]`, each slot holds a reference; `Integer` objects live elsewhere if physically materialized. Cached wrappers or JIT optimizations can alter actual allocations. Still, for long-lived datasets of many distinct values, primitive arrays usually avoid substantial headers and pointer chasing.

**Scale example:** one million `int`s have roughly **4 MB** decimal payload (about **3.81 MiB**). Add one million `long`s and the two-column payload is **12 MB** before headers and management structures. Do not tack on a "standard header number" taken from another machine without measuring the running configuration.

### 3.2. Alignment and Physical Layout Are Not Always Jointly Optimal

A struct with many fields can cut padding by reordering, yet on the JVM **Java authors do not control that portably**. Even if a layout trick seems to reduce byte count, an algorithm can still run slower if:

- The main operation must read fields scattered across the heap.
- Too many AoS ↔ SoA conversions occur between processing layers.
- Threads writing to the same cache line cause contention.
- The working set fits in cache, making optimization overhead greater than code complexity.

What to measure is **throughput, latency, and allocated bytes across the full pipeline**, not only theoretical class size.

## 4. Cache Lines and False Sharing

A **cache line** is the data unit commonly transferred between cache levels and used in coherence protocols across many CPUs. **64 bytes** is common, though not a hardware invariant. Issues can arise even when two variables **belong to different objects** yet happen to sit close together inside the same cache line.

### 4.1. True Sharing and False Sharing Differ

- **True sharing:** multiple threads genuinely access the same shared value, especially with writes. Synchronization and cache coherence are required by program semantics.
- **False sharing:** multiple threads write **logically independent data locations** that happen to occupy the same cache line. The CPU may bounce line ownership back and forth even though there is no contention on any single domain variable.

```text
Illustrative cache line (64 bytes)
+--------------------------------------------------------------+
| counterA | counterB | ... other padding/fields ...           |
+--------------------------------------------------------------+
  Thread A     Thread B
  writes A     writes B

Two distinct addresses yet potentially the same coherence unit.
```

If Thread A and Thread B continuously update two counters on the same line, the cache line may bounce between cores. This is **false sharing cost**; it does not necessarily occur to the same degree on every CPU/JVM and must be measured.

### 4.2. Java Example: Two Independent Counters

```java
final class Counters {
    volatile long requestsA;
    volatile long requestsB;
}

// Suppose only thread A writes requestsA, and only thread B writes requestsB.
// This is an explanatory model, not a benchmark.
```

The two `volatile` fields define reads/writes under Java Memory Model visibility/ordering rules. They **do not guarantee the two fields share a cache line**; that requires inspection/measurement on the target JVM. Conversely, `volatile` **does not make `requestsA++` an atomic increment** if multiple writers increment the same field.

If each field has a single writer, the example can model layout effects. If multiple writers update one counter, you need **atomicity** via `AtomicLong`, locks, or a striped accumulator like `LongAdder` depending on requirements; padding **does not** replace synchronization.

### 4.3. `@Contended`, Manual Padding, and `LongAdder`

HotSpot has an internal annotation concept `@Contended` intended to help separate certain data regions to reduce false sharing. However:

- It is **not part of the portable Java SE API**, may require JVM flags / module opens, and has version-dependent restrictions.
- It does not guarantee a performance fix for every layout, CPU, or workload.
- Manually inserting dummy fields `long p1, p2, ...` is also **no guarantee** that the JVM will preserve field order, offsets, or spacing between critical fields.

When many threads increment a total counter, consider `LongAdder` from the standard library:

```java
import java.util.concurrent.atomic.LongAdder;

LongAdder completed = new LongAdder();
// Multiple threads can call completed.increment().
completed.increment();
long approximateNow = completed.sum();
```

`LongAdder` stripes contention across internal cells when needed and often helps under high write concurrency. However, `sum()` is **not an atomic snapshot** while threads are still updating. Do not use it in place of a transaction balance or counter requiring strict transactional precision. Choose structures based on **semantics and contention level**.

## 5. Java/JVM Limits You Must Understand Before "Tuning Layout"

### 5.1. What Java Guarantees vs. What the JVM Can Change

| Topic | Reliable in Java Code | Do Not Assume Portably |
| --- | --- | --- |
| Primitive types | Value domains and operators per spec | Objects containing those types always have a specific offset. |
| `int[]` | Logically contiguous indices, fixed length, default 0 | Byte address of the first element always has the same header offset on every JVM. |
| `Object` / `record` | Field and access behavior per language rules | Declaration order equals physical order; record is an inline struct. |
| `Integer[]` | Elements are references or `null` | Each wrapper sits right next to its reference slot or has a universal fixed size across JVMs. |
| `volatile` | Visibility/ordering rules of the Java Memory Model | Automatic padding, atomic increment, or zero false sharing. |
| `synchronized` / `AtomicLong` | Synchronization/atomic semantics per API | Locks are cheap, contention-free, or object layout is fixed. |
| `ByteBuffer` | Read/write bytes by chosen position and byte order | Default byte order matches wire format; heap object fields correspond to byte offsets. |
| JVM GC/JIT | Java behavior remains faithful to language spec | A given object always stays physically at the same address throughout program execution. |

The Java specification defines **observable behavior**, whereas layout is an implementation privilege within the bounds of preserving that behavior. Measurements on a developer machine's 64-bit HotSpot are useful data, **not an ABI that other JVM versions must obey**.

### 5.2. Why Reflection Cannot Return Standard Offsets

Reflection can read metadata such as field names and types, yet there is no general Java SE API turning "field `counter`" into a reliable fixed address across all JVMs. `VarHandle` accesses variables under specific memory ordering modes; it too is **not an arbitrary object-layout design API**.

Internal mechanisms like `Unsafe` may offer offset-access primitives on some JVMs, subject to version/module restrictions, potential deprecation/removal, memory-safety risks, and implementation changes. They do not turn object layout into a portable contract; avoid using them merely to optimize a domain class.

### 5.3. Do Direct Buffers Allow More Control?

`ByteBuffer.allocateDirect` creates a buffer for byte access in direct memory, suitable for native/I/O interop. It allows **application-defined offsets** to serialize data independently of Java object field ordering.

In Java 17 you can use `alignedSlice(unitSize)` on `ByteBuffer` to obtain a view starting at an address aligned to the requested boundary, when API and memory conditions permit:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

ByteBuffer raw = ByteBuffer.allocateDirect(96);
ByteBuffer aligned = raw.alignedSlice(Long.BYTES)
    .order(ByteOrder.LITTLE_ENDIAN);

if (aligned.capacity() < 2 * Long.BYTES) {
    throw new IllegalStateException("Insufficient aligned buffer space");
}
aligned.putLong(0, 123456L);
aligned.putLong(Long.BYTES, 789L);

System.out.println(aligned.getLong(0)); // 123456.
System.out.println(aligned.alignmentOffset(0, Long.BYTES)); // 0.
```

Contract explanation:

- `alignedSlice(8)` requests a slice whose starting address is a multiple of 8 when supported; leading/trailing parts of the original buffer may be skipped. Do not infer that heap Java objects are aligned the same way.
- `ByteOrder.LITTLE_ENDIAN` is set **explicitly** so code does not depend on `ByteBuffer`'s default; file/network encodings must state byte order.
- `raw` and `aligned` **share backing memory**; this is not a deep copy. Never mutate via one view while another view is active without an ownership contract.
- Direct memory has its own lifecycle/management; do not allocate a large direct buffer per tiny record without resource management. Some alignment capabilities or unit-size limits vary by implementation, so handle exceptions and test on the target platform.

**Do not equate an aligned address with binary protocol correctness.** Byte order, numeric widths, format version, buffer bounds, and validation must still be defined.

### 5.4. Native Memory and Newer APIs

Off-heap or foreign memory APIs in newer JDKs can provide memory segments, scoped lifetimes, and more explicit layouts than ordinary Java objects. **Availability and syntax must be verified against the target JDK version**; never drop a newer-API snippet into a Java 17 app assuming it exists. Managing native memory also demands attention to ownership, bounds, and synchronization, not just alignment.

## 6. Designing Around Layout Instead of Forcing Field Offsets: AoS and SoA

To reduce reliance on object layout, a practical approach is changing the **unit of stored data** in the compute core while keeping contracts unchanged at boundaries.

### 6.1. AoS at the Java Object Level

```java
record Sample(int sensorId, long epochMillis, Integer count) {}

Sample[] samples = {
    new Sample(11, 1700000000000L, 12),
    new Sample(11, 1700000001000L, null),
    new Sample(12, 1700000001000L, 0),
};
```

Each `Sample` is an object referenced by the `Sample[]` array. `Integer count` allows missing state, though it brings wrapper and unboxing concerns; `null` differs from `0`. When iterating the array, the CPU may follow references to objects and then to wrappers.

Advantage: readable record representation, easy to pass across APIs or domain layers. Downside at large scale: potential headers, references, and extra memory loads.

### 6.2. SoA Using Primitive Arrays and a Validity Bitmap

Instead of each object carrying every field, place parallel columns:

```text
sensorIds[]     = [11, 11, 12]
epochMillis[]   = [t0, t1, t1]
counts[]        = [12,  0,  0]
presentBits     = [ 1,  0,  1]
```

Position `counts[1] = 0` **is not a measurement of 0** because `presentBits[1] = 0`. Meanwhile, `counts[2] = 0` is a real reading because its presence bit is 1. SoA lets loops interested only in `counts[]` skip reading `sensorIds[]` and `epochMillis[]` when unneeded.

**Mandatory condition:** all columns and the bitmap must use **the same row index**. Deleting, filtering, or permuting one column without doing the same to all others pairs counts with the wrong sensors. That is a data-contract bug, not merely an optimization bug.

## 7. Complete Java 17 Example: Columnar Snapshot Independent of Object Offsets

This example accepts a `List<Sample>` at the domain boundary, validates it, and captures a snapshot into primitive arrays. It does not rely on fixed object sizes or field offsets.

**Data contract:**

1. `sensorId` and `epochMillis` are non-negative, typed as `int` and `long` respectively.
2. `count` may be `null` (missing data) or a non-negative integer; **0 is a valid measurement**.
3. The input is not mutated elsewhere **while the snapshot is reading**. `List` alone does not guarantee this; the adapter or source owner must ensure it.
4. The snapshot owns its `sensorIds`, `timestamps`, `counts` arrays and a `BitSet` marking presence.
5. Never return internal buffers directly; callers only read or receive copies.
6. Summation uses `long` with overflow checking; it sums only elements actually present.

### 7.1. Standalone Runnable Java Code

```java
import java.util.ArrayList;
import java.util.BitSet;
import java.util.List;
import java.util.Objects;
import java.util.OptionalInt;

public final class LayoutAwareBatchDemo {
    record Sample(int sensorId, long epochMillis, Integer count) {}

    static final class Batch {
        private final int[] sensorIds;
        private final long[] timestamps;
        private final int[] counts;
        private final BitSet present;

        private Batch(int[] ids, long[] times, int[] values, BitSet bits) {
            sensorIds = ids;
            timestamps = times;
            counts = values;
            present = bits;
        }

        static Batch snapshot(List<Sample> source) {
            Objects.requireNonNull(source, "source");
            int size = source.size();
            int[] ids = new int[size];
            long[] times = new long[size];
            int[] values = new int[size];
            BitSet bits = new BitSet(size);

            for (int i = 0; i < size; i++) {
                Sample row = Objects.requireNonNull(
                    source.get(i), "sample[" + i + "]");
                if (row.sensorId() < 0 || row.epochMillis() < 0) {
                    throw new IllegalArgumentException(
                        "Invalid sensorId/timestamp at " + i);
                }
                ids[i] = row.sensorId();
                times[i] = row.epochMillis();

                Integer number = row.count();
                if (number != null) {
                    if (number < 0) {
                        throw new IllegalArgumentException(
                            "Negative count at row " + i);
                    }
                    values[i] = number; // Unbox after null check.
                    bits.set(i);
                }
            }
            return new Batch(ids, times, values, bits);
        }

        int size() {
            return counts.length;
        }

        OptionalInt countAt(int index) {
            Objects.checkIndex(index, size());
            return present.get(index)
                ? OptionalInt.of(counts[index])
                : OptionalInt.empty();
        }

        int presentCount() {
            return present.cardinality();
        }

        long sumPresent() {
            long total = 0L;
            for (int i = 0; i < counts.length; i++) {
                if (present.get(i)) {
                    total = Math.addExact(total, (long) counts[i]);
                }
            }
            return total;
        }

        int[] sensorIdsCopy() {
            return sensorIds.clone();
        }

        long[] timestampsCopy() {
            return timestamps.clone();
        }
    }

    public static void main(String[] args) {
        List<Sample> input = new ArrayList<>(List.of(
            new Sample(11, 1700000000000L, 12),
            new Sample(11, 1700000001000L, null),
            new Sample(12, 1700000001000L, 0),
            new Sample(12, 1700000002000L, 7)
        ));

        Batch batch = Batch.snapshot(input);
        input.set(0, new Sample(11, 1700000000000L, 999));

        System.out.println(batch.size());         // 4.
        System.out.println(batch.presentCount()); // 3.
        System.out.println(batch.sumPresent());    // 19.
        System.out.println(batch.countAt(0));     // OptionalInt[12].
        System.out.println(batch.countAt(1));     // OptionalInt.empty.
        System.out.println(batch.countAt(2));     // OptionalInt[0].

        int[] copiedIds = batch.sensorIdsCopy();
        copiedIds[0] = -1; // Does not mutate internal snapshot.
        System.out.println(batch.sensorIdsCopy()[0]); // 11.
    }
}
```

This is an **application-level structural organization choice**: instead of depending on per-`Sample` padding, compute-core data goes into primitive arrays owned by `Batch`. Arrays are still Java objects with headers/alignment, yet **overhead no longer repeats per record as a separate object graph**.

### 7.2. Payload Estimation Without Assuming Object Layout

For `N` rows in `Batch`:

- `sensorIds`: `4N` payload bytes.
- `timestamps`: `8N` payload bytes.
- `counts`: `4N` payload bytes.
- Presence bitmap: roughly at least `N/8` bytes of bit payload if distribution/capacity is managed compactly, plus `BitSet` metadata/actual capacity.

Thus **core data payload** is near `16N + N/8` bytes, excluding array object headers, `BitSet` overhead, and other structures. For `N = 1,000,000`, the estimate is roughly **16.125 MB** decimal for payload and presence bits. This is not an exact heap measurement; `BitSet` and arrays have overhead, trailing missing values can affect capacity, and the input `List<Sample>` still occupies memory if retained.

More accurate comparisons should also measure **peak heap**, not only the snapshot after freeing the source list: during conversion, there can be a moment when **both AoS and SoA coexist**.

### 7.3. When Should This Pattern Not Be Used As-Is?

- If batches hold only dozens of elements, `List<Sample>`'s simplicity can outweigh a multi-column structure.
- If domain logic requires many per-record updates without columnar scans, SoA can raise complexity.
- If data arrives continuously, allocating a brand-new snapshot every time can create allocation pressure; consider bounded batches, exclusively owned reusable buffers, or partially shared immutable structures.
- If multithreaded processing is needed, do not let two threads arbitrarily write two columns of the same row just because the arrays are distinct; ownership, publication, and synchronization models are still required.
- If writing to a fixed-layout binary format, serialize explicitly; arrays inside `Batch` do not automatically form one contiguous byte block with a wire schema.

## 8. Connecting ECS, Batching, SIMD, and Ownership

### 8.1. ECS: Aligning Data to What Systems Actually Read

In an **Entity Component System (ECS)**, a position-updating system may need only `Position` and `Velocity`. Storing components in dense columns or chunks allows loops to access more sequentially than traversing a large object graph.

However, "ECS = all data is automatically aligned and optimal" is false. You must determine:

- Which components does each chunk hold, and what is its size/density?
- How do entities migrate across archetypes, and could that desynchronize indexes?
- Must other entities be accessed by random ID inside hot loops?
- Which two systems read and write the same component—is there a schedule or double buffering?
- Which data needs snapshotting to protect inter-frame contracts?

When systems write in groups, caches can be utilized and memory scattering reduced. Yet there is no **specific alignment guarantee** for Java arrays just because we call it ECS.

### 8.2. Batching Reduces Work Fragmentation, Not Alignment Guarantees

Batch processing lets us:

1. Normalize/validate data at boundaries, catching errors before publishing results.
2. Pack needed fields into columns or chunk groups.
3. Iterate contiguously, limiting boxing and unnecessary object accesses.
4. Keep working sets bounded and cut per-item I/O or dispatch overhead.
5. Manage per-batch private buffers so other threads never silently mutate data being read.

Very large batches can raise peak memory, latency, and GC pressure. High sequential read speed does not make the whole pipeline fast if data is copied repeatedly or too much data sits queued for processing.

### 8.3. SIMD and Alignment Are Related, Not Synonymous

**SIMD** uses vector operations to process multiple elements with one instruction group when hardware and JIT support it. Contiguous primitive data helps the CPU read in simple patterns, yet:

- Depending on architecture, vector instructions may or may not support unaligned loads at equal cost.
- Writing a Java loop over `float[]` **does not guarantee** the JIT will vectorize.
- Branches checking missing data, gather/scatter, or loop-carried dependencies can restrict vectorization.
- Converting values to `float` solely to vectorize easily can violate precision for currency or other sensitive calculations.

Thus alignment is **one performance factor to examine**, not a promise that "using SoA gives an X-fold speedup." Benchmark each CPU/JDK configuration and weigh against pipeline copy, validation, and GC costs.

## 9. Measuring Object Layout and Performance on the JVM

### 9.1. Measuring Layout: JOL, Instrumentation, and Limits

**Java Object Layout (JOL)** is a tool/library commonly used to inspect layout on a specific JVM. It can display field offsets, headers, padding, and object graph characteristics per the tool's methodology. That is **diagnostics of the current setup**, not making observed offsets a Java standard.

Questions to record alongside JOL output:

- What are the JDK, JVM build, 32/64-bit architecture, and GC configuration?
- Are compressed references / class pointers or header variants enabled?
- What is the current object alignment policy?
- Are we measuring **one standalone object** (*shallow size*) or all objects reachable from it (*retained/graph size*)?
- Could the object be optimized away by JIT or cached/shared?

`Instrumentation.getObjectSize` can provide an **implementation-dependent shallow size estimate** when the app runs with an appropriate agent; it does not automatically measure an entire object graph or native/direct memory. `Runtime.totalMemory() - freeMemory()` before/after a small allocation is also easily skewed by GC, TLABs, and concurrent allocations, so do not treat it as a standard "sizeof."

**No need to run JOL inside this lesson:** in practice, configure JOL per library docs in an appropriate project and record exact JVM/version details. No universal Java SE `sizeof` API replaces all cases.

### 9.2. Measuring Speed: JMH and Profilers

A sound benchmark must compare **the same business work**, e.g., summing counts across 1,000,000 rows, rather than comparing a validated version against one stripped of validation.

| What to Measure | Tool / Approach | Notes |
| --- | --- | --- |
| Loop throughput and latency | JMH with warm-up, multiple iterations/forks | Avoid JIT dead-code elimination and keep setup outside measurement where appropriate. |
| Allocated bytes, object count | JFR, allocation profiler, JMH GC profiler | Separate conversion allocations from processing allocations. |
| Object size / field padding | JOL or matching runtime info | Tied to specific JDK, JVM, and flags. |
| Cache misses / false sharing | Hardware performance counters when supported | Counters vary by CPU, OS; requires controlled experiments. |
| GC pauses, peak heap | GC logs, JFR, realistic load observation | Do not optimize one metric while worsening system tail latency. |
| Data correctness after optimization | Unit/integration/property tests | Check null, zero, row keys, overflow, and ownership. |

### 9.3. Designing a False Sharing Experiment

If you suspect two counters contend for a cache line:

1. Create two threads, each **writing only its own counter**, with explicit operation counts and workload.
2. Compare the current storage layout against a variant separated into distinct cache lines / sharded appropriately.
3. Use a JMH `@Group` benchmark or equivalent measurement, repeating on the target JVM/CPU.
4. Observe throughput and, if possible, cache coherence traffic.
5. Verify counter correctness; if both threads write the same variable, the primary issue is synchronization, no longer pure false sharing.

**Do not assert that adding a few padding fields guarantees improvement.** JIT, CPU scheduler, actual cache layout, and memory all affect results. For a single variable with many writers, try `LongAdder`/sharding instead of merely forcing alignment.

### 9.4. When Should You Optimize?

Prioritize fixing **incorrect data models or uncontrolled mutable aliases** before tuning layout. Consider structural changes only with evidence:

- Dataset is large enough that per-object overhead is genuinely significant.
- Hot loops mainly read a few fields across very many records.
- Allocation/GC or cache misses account for a major share of cost.
- Ownership and inter-column relationships can be defined cleanly without bugs.
- End-to-end improvement outweighs conversion, copying, and code-maintenance costs.

## 10. Common Misconceptions About Alignment and Padding

| Misconception | Issue | Correct Understanding |
| --- | --- | --- |
| "A class with three fields totaling 13 bytes uses 13 bytes." | Ignores headers, padding, and references. | Measure actual layout; 13 bytes is only the typed field payload. |
| "Fields are placed in the order I declared them." | Java does not promise physical offsets. | Never treat field order as a binary ABI. |
| "All 64-bit HotSpots have identical headers and pointers." | Compressed references/header settings vary. | Tie measurements to specific versions and flags. |
| "A Java record is an inline struct in an object array." | `Record[]` on Java 17 holds references. | Use primitive columns when contiguous data streams are needed. |
| "`volatile` automatically prevents false sharing." | Visibility/order differs from cache-line layout. | Measure layout and contention; synchronize data separately. |
| "Manual padding always stays in place." | The JVM may reorder fields and change strategies. | Do not treat dummy fields as a standard alignment tool. |
| "Using `@Contended` is portable Java." | Internal annotation, JVM/config-dependent. | Consider standard solutions first; check JVM version. |
| "Direct buffer = Java object with stable offsets." | Native byte buffers differ from heap objects. | Use byte offsets and explicit serialization formats. |
| "Numeric arrays automatically use SIMD." | JIT and hardware decide. | Benchmark, checking vectorization limits and precision. |
| "Adding padding always lowers memory stalls." | Can increase working set, bandwidth, and cache misses. | Measure RAM, GC, and speed on real workloads. |
| "Array index is a stable entity ID." | Deletions/permutations change indexes. | Use IDs/handles and lookup maps when needed. |
| "One JOL output is a contract for every JDK." | Layout is an implementation detail. | Record versions/config and re-measure on upgrades. |

## 11. Testing Invariants When Changing Memory Layout

Layout optimization easily introduces bugs because data is no longer grouped inside one object. Test **before and after** conversion:

1. Given the same inputs, AoS and SoA computations produce equivalent values.
2. `null` differs from `0`; the validity bitmap is preserved through conversion and filtering.
3. All columns share the same row count and index mapping rules.
4. Sorting/filtering by a key applies the identical permutation to all related columns.
5. Modifying the source list after taking a snapshot does not mutate published results.
6. Getters do not expose mutable arrays, buffers, or `BitSet`s if the contract is read-only.
7. Edge values, invalid negative numbers, overflow, zero-length arrays, and `null` inputs are handled per contract.
8. No two systems or workers write the same data region outside defined access schedules.

### 11.1. Properties That Must Always Hold

```text
Output row count == valid input row count per policy.
Each row i has sensorId, timestamp, and count from the same source record.
present[i] = false => position i has no data, never treated as count = 0.
present[i] = true  => counts[i] is a real value, even when 0.
All computations have explicit units and overflow checks.
No external writable references exist into internal snapshot buffers.
When layout changes, logical outputs stay unchanged per test rules.
```

These invariants are **requirements testable independently of layout**. They must remain true even if the JIT changes strategy, GC relocates objects, or a JDK adopts different alignment.

## 12. JVM Layout Decision Template

Before optimizing, fill out:

```text
Business values and units:
Type/domain invariants, null policy, and valid ranges:
Current structure: object graph, list, array, AoS, SoA, or buffer:
Fields actually read/written inside hot loops:
Data/working set size and current object count:
Estimated or measured header, reference, and padding costs:
JDK/JVM/architecture/flags used during measurement:
Limits of shallow-size vs. full object-graph measurements:
Sequentiality, cache lines, TLB, and false-sharing likelihood:
Ownership, snapshot timing, and risk of writable aliases:
Whether fixed binary layout is needed for I/O or only heap optimization:
AoS <-> SoA conversion cost, allocation/GC, and peak heap:
Need for synchronization, AtomicLong/LongAdder, or sharding:
Whether SIMD/ECS/batching genuinely fit the primary computation:
JMH/JFR/JOL experiments and end-to-end metrics to check:
Test cases proving correctness after layout changes:
Conditions requiring re-measurement after JVM upgrade or hardware change:
```

**Applied exercise.** A telemetry system ingests one million `{deviceId, timestampMillis, count?}` records per minute, where `count?` may be missing yet `0` is valid. Do the following:

1. Design two representations: `List<Sample>` and three primitive columns with a validity bitmap. State the contract keeping `deviceId`, timestamp, and value in the same row.
2. Estimate column payloads for the chosen types, clearly noting costs that **cannot be determined precisely without knowing the JVM**.
3. Use a layout inspection tool to examine an example class on the target JVM; compare with your estimate, **without turning observed offsets into an API**.
4. Suppose two threads continuously write two independent counters; explain when false sharing occurs and propose a measurement separating true contention from false sharing.
5. Design a binary codec via `ByteBuffer` with explicit byte order, offsets, and version. Contrast this with "reading raw bytes of a Java object."
6. When moving to SoA or ECS, write test cases proving row order and relationships remain intact, and measure both conversion time and peak heap.

**Conclusion:** Alignment and padding explain why **logical size does not equal physical cost** and why two independent values can still contend for the same cache line. Yet on the JVM, field offsets, headers, and many layout details are **implementation choices, not portable Java contracts**. Effective DOP design keeps data and ownership transparent, then chooses primitive arrays, SoA, ECS, batching, or explicitly formatted buffers where appropriate. Verify correctness first, measure performance on the real JVM second, and optimize only when whole-system gains outweigh memory, conversion, and complexity costs.
