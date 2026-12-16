# Off-Heap Storage Does Not Automatically Eliminate All Copy Costs

A service handling millions of sensor records, a game engine storing components in contiguous memory regions, or a networking system sending batched payloads can run into **too many Java objects, GC overhead, format conversions, and memory bandwidth limits**. One commonly suggested option is **off-heap storage**: using `ByteBuffer.allocateDirect`, native memory regions, or memory-mapped files instead of keeping all bytes inside ordinary Java heap objects/arrays.

Yet there is a dangerous misconception: **"Once data is off-heap, it goes straight to the device with no more copies."** In reality, a pipeline may still have to encode objects into bytes, copy from a Java array into a direct buffer, perform copies inside the kernel, decode at the receiver, or allocate new objects for consuming APIs. Even a direct `ByteBuffer` can be copied when coalescing buffers, batching, compressing, encrypting, swapping endianness, or taking snapshots.

**Storage location does not equal copy count.** To know real efficiency, trace the path of every byte and identify boundaries of ownership, representation, APIs, and devices. Only then decide whether to use heap arrays, direct buffers, shared views, memory mapping, SoA, or another optimization.

This lesson belongs to the **Memory Management** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Following Data Oriented Programming (DOP), we will specify clear data contracts, curb shared mutable state, separate processing from representation, and evaluate memory layouts, locality, ECS, batching, and SIMD via measurements rather than "zero-copy" slogans.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **Java heap**, **direct/off-heap memory**, **memory-mapped files**, and **memory managed by the OS or devices**.
2. Explain why direct buffers can avoid certain copies without guaranteeing **end-to-end zero-copy**.
3. Categorize costs of **serialization/encoding, copying, layout conversion, validation, kernel/user boundaries, DMA, and decoding/materialization**.
4. State the difference between `slice()`/`duplicate()` creating a **shared view** and `put(...)`/`get(byte[])` actually **transferring bytes**.
5. Design binary formats with explicit **endianness, length, stride, bounds, and versioning**.
6. Write Java 17 code using `ByteBuffer.allocateDirect`, reading/writing by offset, creating views, and verifying copy points.
7. Understand direct buffer lifecycles and ownership, native memory limits, GC/cleaner behavior, and cross-thread data sharing.
8. Distinguish heap allocation/GC pressure from native memory allocation/copy/pressure.
9. Choose batch sizes, compute tiles, SoA, or ECS based on workload and safety conditions.
10. Design benchmarks measuring the **entire pipeline**, including bytes copied, allocations, peak memory, throughput, P95/P99, and encode/decode costs.

## 2. Start From the Data Path

Suppose an application takes data as Java records, sends it to another service, and writes it to a file:

```text
Java records (heap)
       |
       |  encode / serialize
       v
byte[] or heap ByteBuffer
       |
       |  copy if creating a separate direct buffer
       v
Direct ByteBuffer (off-heap payload)
       |
       |  write via I/O API
       v
OS / kernel / socket buffers
       |
       |  hardware device and transport protocol
       v
Receiver
       |
       |  parse / decode / materialize
       v
Java objects / arrays (heap)
```

**Not every pipeline contains all of the arrows above.** Some APIs write from heap buffers or direct buffers along different optimized paths. Some I/O paths use memory mapping or `sendfile`-style mechanisms. However, the keyword **off-heap** alone never proves which arrows have been eliminated.

### 2.1. Three Distinct Questions

- **Where does the data live?** Heap, native allocation, mapped pages, or a device?
- **What representation does the data have?** Object graph, primitive arrays, interleaved structs, SoA columns, or wire-format bytes?
- **How does data move from producer to consumer?** Copy, move, encode, borrow/view, DMA, kernel mediation, or allocating new objects?

A good choice may change all three, yet they remain **three independent design dimensions**.

### 2.2. Define Boundaries Before Optimizing

Suppose a producer builds `List<Event>`, while the consumer requires `Map<ID,Event>`. Even if payloads sit in native memory, the caller may still have to build `Event` objects and the map to call the existing API.

If the goal is cutting objects in a hot loop, sometimes changing the **processing API** to a columnar scan loop suffices without moving everything off-heap.

## 3. What Are Java Heap and Off-Heap?

### 3.1. Java Heap

In Java 17:

```java
byte[] bytes = new byte[4096];
ByteBuffer heapBuffer = ByteBuffer.allocate(4096);
```

`byte[]` and the payload of `ByteBuffer.allocate` are managed on the Java heap. The garbage collector tracks the lifecycles of the involved objects.

Strengths:

- Familiar API ecosystem and GC.
- Bounds and type checks provided by the JVM.
- Integrates easily with ordinary Java objects/records and code.
- No custom native allocation/reclamation protocol required per array.

Trade-offs:

- Many objects and arrays can create GC pressure.
- Object-graph layouts differ from primitive arrays.
- Certain native/I/O APIs may need to stage or copy data before interacting with devices, depending on implementation.

### 3.2. Direct `ByteBuffer`

```java
ByteBuffer direct = ByteBuffer.allocateDirect(4096);
System.out.println(direct.isDirect()); // true
```

A direct buffer lets Java access a **memory region outside the ordinary Java heap** via a `ByteBuffer` object living in Java land. The native payload is not scanned by GC like ordinary objects.

However:

- **The `ByteBuffer` wrapper object still exists** and can be GC-managed.
- Native allocations carry their **own allocation/reclamation costs and limits**.
- Direct buffer reclamation via standard APIs ties to reachability/lifecycle, not a promise to "free immediately on scope exit."
- Buffer accesses still require managing position, limit, bounds, byte order, and ownership.
- **Direct buffers do not automatically create a zero-copy I/O path.**

### 3.3. Memory-Mapped Files

A file can be mapped into a process's address space via memory mapping. In Java, a familiar form is `FileChannel.map(...)` returning a `MappedByteBuffer`.

```text
File on storage
      |
      v
OS page cache / mapped virtual pages
      |
      v
Process virtual address space
      |
      v
MappedByteBuffer view
```

Memory mapping can skip certain copies between user buffers and traditional file I/O. Still, the OS must **bring data from storage into memory**, handle page faults, flush dirty pages, and synchronize state. It does not mean "no bytes are ever copied."

### 3.4. Native Memory via FFM/JNI

JNI or the Foreign Function & Memory API (FFM) lets code interact with native memory regions and libraries under explicit contracts.

**Version note:** the finalized FFM API appeared in **JDK 22**; on **Java 17**, related foreign-memory APIs were still incubating and lacked the same contracts and signatures as the finalized API. Therefore, the standalone runnable example in this lesson uses **Java 17 `ByteBuffer`**, without assuming every Java 17 project has finalized FFM.

Using low-level native memory expands optimization possibilities, while also expanding safety, lifecycle, and verification responsibilities.

## 4. Off-Heap Does Not Mean "Zero-Copy"

There are three levels of claims:

**"No copy at Step A."** E.g., taking a `slice()` of the same direct buffer without copying the payload.

**"Fewer copies than baseline on I/O Path B."** E.g., a specific API/channel avoids copying from heap into a temporary native staging buffer when handed a direct buffer.

**"End-to-end zero-copy."** A very strong claim: zero payload copies across the entire chain from producer to consumer under a defined model.

In practice, **zero-copy** is usually used in a scoped sense: *no payload copy through a user-space buffer at a particular step*, rather than guaranteeing zero data movement inside the kernel, caches, devices, or memory controller.

### 4.1. Which Copies Can Still Remain?

| Operation | What happens even with a direct buffer? |
| --- | --- |
| Turning Java objects into bytes | Still requires encoding or converting representation |
| `byte[]` → direct buffer | Must transfer/copy data if both representations are kept |
| Direct buffer → `byte[]` | Must copy if consumer requires a separate array |
| Direct buffer → another direct buffer | Usually still performs a payload copy |
| Creating `slice()`/`duplicate()` | **No payload copy**; creates a view over shared backing memory |
| `asReadOnlyBuffer()` | No payload copy; restricts access permissions on that view |
| Sending over a socket | Depends on API, JVM, OS, driver, and protocol |
| Writing a file | Depends on buffered I/O, mapping, and I/O path |
| Compression/encryption | Must compute and usually writes a distinct output representation |
| Deserializing to Java objects | Incurs parsing and materialization costs |
| Accessing via SIMD | SIMD speeds up parallel computation; does not eliminate copies by itself |

You cannot infer "no copies" merely from seeing `isDirect()==true`.

### 4.2. Trace the Byte Path on the **Actual Runtime**

A good analysis looks like:

```text
Source of truth:
  Java object graph

Boundary A:
  Encode object fields -> direct buffer

Boundary B:
  Direct buffer -> I/O API

Boundary C:
  Kernel -> remote endpoint

Boundary D:
  Parse bytes -> destination representation

Target:
  SoA columns used by hot consumer
```

At each boundary, ask:

1. Is a format conversion required?
2. Is an independent-lifetime copy mandatory?
3. Does the API accept a **view/borrowed buffer** instead of an owned copy?
4. Which thread writes and which reads?
5. Can two conversions be fused into one?
6. How many times does each byte cross RAM/cache?
7. Are these measured numbers or still assumptions?

## 5. Copying Bytes Differs From Encoding Data

A **pure copy** typically keeps the same representation in source and destination:

```java
byte[] destination = source.clone();
```

The destination holds the exact same bytes as the source, in a separate storage region.

**Encoding/serialization** transforms from one logical representation into another:

```text
Event(id=101, x=1.5, y=-2.25)
      |
      v
00...65 00... bytes per defined protocol
```

Encoding must specify:

- Fields and field ordering.
- Header and record lengths.
- Endianness.
- Integer/floating-point formats.
- Null/optional policy.
- Version/schema.
- Checksums/compression if any.
- Compatibility contract between producer and consumer.

Even when encoding **directly off-heap** without an intermediate `byte[]`, the CPU still must **read source values and write bytes into the target buffer**. That is real data movement and transformation work.

### 5.1. Two Different Strategies

**Two-step:**

```text
List<Event>
   -> serialize into byte[]
   -> copy into direct ByteBuffer
```

**One-step:**

```text
List<Event>
   -> serialize directly into direct ByteBuffer
```

The one-step strategy eliminates the **intermediate buffer**. It does not eliminate reading `Event` fields, encoding them, and writing bytes.

**Eliminating an intermediate step can matter far more than merely changing where the final buffer lives.**

## 6. `ByteBuffer`: Position, Limit, Capacity, and Byte Order

A buffer holds three positional properties:

| Property | Meaning |
| --- | --- |
| `capacity` | Fixed size of the buffer |
| `limit` | Current valid read/write boundary |
| `position` | Index of the next relative read/write |

Example:

```java
ByteBuffer buffer = ByteBuffer.allocateDirect(16);

buffer.putInt(42);
buffer.putLong(7L);
buffer.flip(); // position=0, limit=12

int a = buffer.getInt();
long b = buffer.getLong();
```

`flip()` switches from write mode to read mode by setting `limit` to the previous position and resetting position to 0. Forgetting `flip()` causes consumers to read the wrong region or think the buffer has no data.

### 6.1. `clear()` Does Not Wipe Bytes

```java
buffer.clear();
```

`clear()` **only resets position/limit/mark for writing**. It does not zero out bytes. If a buffer held sensitive data and is reused, apply an appropriate overwrite/clearing policy instead of trusting the method name `clear`.

### 6.2. `slice()` and `duplicate()` Have Independent Positions

Two views can share backing memory while owning **separate position, limit, and mark** state. This lets multiple consumers track independent cursors, yet **does not make payload immutable** and **does not guarantee thread safety** while any side writes.

### 6.3. Byte Order Is Part of the Contract

```java
buffer.order(ByteOrder.LITTLE_ENDIAN);
buffer.putLong(0x0102030405060708L);
```

If a consumer uses a different byte order, it decodes the exact same bytes into a different value. Never rely on CPU **native byte order** as a cross-system wire format.

**Choose endianness per protocol, document it, and test it.** Any newly created `ByteBuffer` view should explicitly set byte order if reading/writing multi-byte types.

## 7. Complete Java 17 Example: True Copies vs. Zero-Copy Views

Example using a simple binary format:

```text
Header:
  count      int32 (4 bytes)

Each record:
  id         int64 (8 bytes)
  x          float64 (8 bytes)
  y          float64 (8 bytes)

Record size: 24 bytes
Byte order: LITTLE_ENDIAN
Total: 4 + count * 24 bytes
```

The program:

- **Encodes directly** from a `List<Sample>` into a direct buffer.
- Reads numeric values directly from the buffer **without building `Sample` objects** in the hot scan.
- Decodes when the consumer truly requires `List<Sample>`, performing **materialization** there.
- Creates a view of the first record via `duplicate()+slice()`: **no payload copy**.
- Proves the view writes into shared backing memory by re-reading from the original buffer.
- Uses `get(byte[])` to **copy direct → heap**.
- Uses `put(byte[])` to **copy heap → direct**.
- Uses `put(ByteBuffer)` to **copy contents into a new direct buffer**.

**Scope:** this is a single-threaded demo whose buffers stay alive throughout `main`. It is not a pool manager, network protocol, or thread-safe synchronization mechanism—those are covered in later sections.

Save as `OffHeapCopyDemo.java`; run on **Java 17 or newer**:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class OffHeapCopyDemo {
    private OffHeapCopyDemo() {}

    private static final ByteOrder ORDER =
            ByteOrder.LITTLE_ENDIAN;

    private static final int RECORD_BYTES =
            Long.BYTES + 2 * Double.BYTES;

    public record Sample(long id, double x, double y) {
        public Sample {
            if (id <= 0
                    || !Double.isFinite(x)
                    || !Double.isFinite(y)) {
                throw new IllegalArgumentException(
                        "Invalid sample"
                );
            }
        }
    }

    // Encode directly into an off-heap buffer.
    public static ByteBuffer encodeDirect(
            List<Sample> samples
    ) {
        Objects.requireNonNull(samples, "samples");

        int payloadBytes = Math.multiplyExact(
                samples.size(), RECORD_BYTES
        );
        int totalBytes = Math.addExact(
                Integer.BYTES, payloadBytes
        );

        ByteBuffer output =
                ByteBuffer.allocateDirect(totalBytes)
                        .order(ORDER);

        output.putInt(samples.size());

        for (Sample sample : samples) {
            Objects.requireNonNull(sample, "sample");

            output.putLong(sample.id());
            output.putDouble(sample.x());
            output.putDouble(sample.y());
        }

        output.flip();
        return output;
    }

    // Protocol invariant: buffer starts at byte 0,
    // limit marks the exact byte length of the frame.
    private static int checkedCount(ByteBuffer reader) {
        if (reader.remaining() < Integer.BYTES) {
            throw new IllegalArgumentException(
                    "Missing header"
            );
        }

        int count = reader.getInt();

        if (count < 0
                || (long) count * RECORD_BYTES
                        != reader.remaining()) {
            throw new IllegalArgumentException(
                    "Invalid length or count"
            );
        }

        return count;
    }

    private static ByteBuffer reader(
            ByteBuffer source
    ) {
        Objects.requireNonNull(source, "source");

        ByteBuffer view = source.asReadOnlyBuffer();
        view.order(ORDER);
        view.position(0);
        return view;
    }

    // Do not allocate Sample objects per element.
    public static double sumXDirect(
            ByteBuffer packet
    ) {
        ByteBuffer input = reader(packet);
        int count = checkedCount(input);
        double sum = 0.0;

        for (int i = 0; i < count; i++) {
            input.getLong(); // Skip id.
            double x = input.getDouble();
            input.getDouble(); // Skip y.
            sum += x;
        }

        return sum;
    }

    // Convert bytes into new Java records.
    public static List<Sample> decode(
            ByteBuffer packet
    ) {
        ByteBuffer input = reader(packet);
        int count = checkedCount(input);
        List<Sample> result = new ArrayList<>(count);

        for (int i = 0; i < count; i++) {
            result.add(
                    new Sample(
                            input.getLong(),
                            input.getDouble(),
                            input.getDouble()
                    )
            );
        }

        return List.copyOf(result);
    }

    // View of the first record: no payload copy.
    public static ByteBuffer firstRecordView(
            ByteBuffer packet
    ) {
        ByteBuffer input = reader(packet);
        int count = checkedCount(input);

        if (count == 0) {
            throw new IllegalArgumentException(
                    "No records available"
            );
        }

        input.position(Integer.BYTES);
        input.limit(Integer.BYTES + RECORD_BYTES);

        ByteBuffer view = input.slice();
        view.order(ORDER);

        // reader() is read-only, so view is read-only too.
        return view;
    }

    // Copy all bytes from direct buffer into byte[].
    public static byte[] copyToHeap(ByteBuffer packet) {
        ByteBuffer input = reader(packet);

        byte[] result = new byte[input.remaining()];
        input.get(result); // Actual payload copy.
        return result;
    }

    // Copy heap byte[] into a new direct buffer.
    public static ByteBuffer copyToDirect(byte[] bytes) {
        Objects.requireNonNull(bytes, "bytes");

        ByteBuffer output =
                ByteBuffer.allocateDirect(bytes.length)
                        .order(ORDER);

        output.put(bytes); // Actual payload copy.
        output.flip();
        return output;
    }

    // Copy from one direct buffer into another.
    public static ByteBuffer copyDirectToDirect(
            ByteBuffer packet
    ) {
        ByteBuffer input = reader(packet);
        ByteBuffer output =
                ByteBuffer.allocateDirect(input.remaining())
                        .order(ORDER);

        output.put(input); // Copies bytes, does not create a view.
        output.flip();
        return output;
    }

    public static void main(String[] args) {
        List<Sample> originals = List.of(
                new Sample(101L, 1.5, -2.25),
                new Sample(202L, 3.0, 4.5)
        );

        ByteBuffer direct = encodeDirect(originals);

        int expectedLength = Integer.BYTES
                + 2 * RECORD_BYTES;

        if (!direct.isDirect()
                || direct.remaining() != expectedLength) {
            throw new AssertionError(
                    "Invalid buffer or frame size"
            );
        }

        // Scan off-heap without building new Samples.
        double totalX = sumXDirect(direct);
        if (totalX != 4.5) {
            throw new AssertionError("Wrong x sum");
        }

        // Three payload copy paths.
        byte[] heapCopy = copyToHeap(direct);
        ByteBuffer directCopy = copyToDirect(heapCopy);
        ByteBuffer secondDirectCopy =
                copyDirectToDirect(direct);

        if (!decode(directCopy).equals(originals)
                || !decode(secondDirectCopy).equals(originals)) {
            throw new AssertionError(
                    "Copy altered data"
            );
        }

        // Prove view does not copy payload.
        // Create a writable view from the original buffer.
        ByteBuffer writable = direct.duplicate();
        writable.order(ORDER);
        writable.position(Integer.BYTES);
        writable.limit(Integer.BYTES + RECORD_BYTES);

        ByteBuffer first = writable.slice();
        first.order(ORDER);

        if (!first.isDirect()
                || first.getLong(0) != 101L) {
            throw new AssertionError("Invalid view");
        }

        first.putDouble(Long.BYTES, 9.25);

        // Original buffer observes the change through shared memory.
        List<Sample> afterChange = decode(direct);

        if (afterChange.get(0).x() != 9.25
                || decode(directCopy).get(0).x() != 1.5
                || decode(secondDirectCopy).get(0).x() != 1.5) {
            throw new AssertionError(
                    "View and copy confused"
            );
        }

        // Read-only view rejects writes via the view API.
        ByteBuffer readOnly = firstRecordView(direct);
        if (!readOnly.isReadOnly()
                || readOnly.getDouble(Long.BYTES) != 9.25) {
            throw new AssertionError(
                    "Invalid read-only view"
            );
        }

        System.out.println(
                "Direct packet bytes: " + direct.limit()
        ); // 52

        System.out.println(
                "Total x before edit: " + totalX
        ); // 4.5

        System.out.println(
                "View sees new x: "
                        + afterChange.get(0).x()
        ); // 9.25

        System.out.println(
                "Copied buffer keeps old x: "
                        + decode(directCopy).get(0).x()
        ); // 1.5
    }
}
```

How to run:

```bash
javac OffHeapCopyDemo.java
java OffHeapCopyDemo
```

Expected key output:

```text
Direct packet bytes: 52
Total x before edit: 4.5
View sees new x: 9.25
Copied buffer keeps old x: 1.5
```

### 7.1. Explaining Every Point Where Data Moves

| Method | Where does allocation happen? | Payload copied? | Why? |
| --- | --- | --- | --- |
| `encodeDirect` | Direct payload, Java wrapper | **Yes, writes bytes from source data** | Direct serialization |
| `sumXDirect` | Small wrapper view on heap | **No payload copy** | Reads scalars from source region |
| `decode` | `Sample` and list on heap | **Yes, materialization** | Target API requires Java objects |
| `firstRecordView` | One view wrapper | **No** | Shares backing memory |
| `copyToHeap` | New `byte[]` | **Yes** | Independent byte snapshot needed |
| `copyToDirect` | New direct payload | **Yes** | Dedicated byte region needed |
| `copyDirectToDirect` | New direct payload | **Yes** | Copies bytes between two regions |

"Copy" in `encodeDirect` is not necessarily a pure `memcpy`: the CPU is **encoding each field into binary representation**. What matters is measuring **data movement/write work** and any avoidable intermediate copies.

### 7.2. Why Use `Math.multiplyExact`?

A large frame computes byte count as:

```text
totalBytes = 4 + count * 24
```

If `count` is too large, ordinary `int` multiplication can overflow into a negative or deceptively small number. `Math.multiplyExact` and `Math.addExact` catch overflow before allocating. Production code should also enforce a **contractual frame size limit** rather than relying solely on `int` bounds.

### 7.3. Why Must `checkedCount` Validate?

A packet with a forged header:

```text
count = 1_000_000_000
actual payload = 24 bytes
```

Trusting `count` and looping unchecked can read out of bounds or misinterpret data. The demo verifies `count >= 0` and checks that remaining bytes match `count * RECORD_BYTES` **exactly**.

**A `ByteBuffer` does not automatically validate business protocols.** API bounds checks guard memory bounds, not every domain invariant or logical access rule.

### 7.4. Read-Only Views Do Not Mean Immutable Backing Bytes

`firstRecordView` returns a read-only view, so calling `put` on that view fails. Yet the **original buffer** retains write permission; another writer can mutate backing memory and the read-only reader sees the new bytes.

For a true **immutable snapshot**, enforce phase-based ownership, or make an independent copy and prevent mutations for the snapshot's lifetime. "Read-only view" restricts writes on **one handle**, rather than freezing data.

### 7.5. Why Do Copies Preserve Old Values?

`directCopy` and `secondDirectCopy` are **new memory regions**; after copying, writes via views of the original buffer do not affect those two destination buffers.

This illustrates **intentional, valuable copying**: the consumer needs a stable snapshot unaffected by subsequent producer edits.

## 8. View, Borrow, and Copy: Choose by Lifecycle

There are three common strategies.

**View/borrow:**

```text
Owner retains backing buffer
Consumer borrows only a slice
No payload copy
```

Suitable when the consumer is guaranteed to only read within the owner's lifetime, no concurrent writer modifies it, and data does not outlive the source.

**Copy-on-boundary:**

```text
Owner holds mutable buffer
Consumer needs independent snapshot
-> copy bytes into consumer's buffer
```

Suitable for independent lifetimes, retries, immutable publication, or when components cannot safely coordinate ownership.

**Ownership transfer:**

```text
Producer finishes writing
        |
        v
Transfer exclusive buffer ownership to consumer
        |
        v
Consumer finishes
        |
        v
Release/recycle
```

Can avoid copies yet requires a strict protocol: after transfer, the producer **must not mutate** the buffer until ownership returns per contract.

### 8.1. Premature Reuse Bug

```text
Producer writes frame A into buffer
Producer sends view to async consumer
Producer calls clear() and writes frame B
Consumer reads view -> sees mixed A/B
```

This is a buffer lifecycle bug, **not a floating-point bug**. Direct memory does nothing to prevent torn data.

### 8.2. Tiny Slices Can Keep Huge Regions Alive

A `slice` only 100 bytes long still shares backing memory with a 100 MiB direct allocation. If a consumer retains that slice long-term, the parent region may remain uncollected even though 99.999% of bytes are unused.

This is a critical trade-off of "no copy": saving a 100-byte copy can cost **huge retained native memory**. Here, copying 100 bytes into a tiny dedicated buffer can **drop peak memory** dramatically.

## 9. I/O: At Which Boundaries Do Direct Buffers Help?

Many Java I/O APIs like `FileChannel` or `SocketChannel` accept `ByteBuffer`, both heap and direct. Direct buffers can align better with certain native I/O paths and reduce staging buffers under specific conditions.

Still, separate **three tasks**:

1. Preparing data into a frame of valid bytes.
2. Passing bytes from the application to the OS/API.
3. Moving data from the OS to a device or remote receiver.

Direct buffers primarily change **where the buffer sits** for step 2. They do not eliminate step 1, nor prove all data movement in step 3 vanishes.

### 9.1. `write` Can Write Fewer Bytes Than Remaining

A channel may consume only **part** of a buffer:

```java
int bytesWritten = channel.write(buffer);
```

Therefore check `buffer.hasRemaining()` until finished or follow async contracts.

With an **appropriate blocking channel**, pseudocode:

```java
while (buffer.hasRemaining()) {
    int written = channel.write(buffer);

    if (written < 0) {
        throw new IOException("Channel closed");
    }

    if (written == 0) {
        // Do not busy-spin indefinitely.
        // Inspect channel state or wait for readiness.
        break;
    }
}
```

Names like `channel`, `buffer`, and `IOException` are illustrative context, **not a standalone `main` program**.

With a **nonblocking `SocketChannel`**, `write` may return 0 frequently. Register for write readiness or schedule resumption properly; never spin the CPU continuously. On partial writes, **keep the remaining cursor and buffer ownership** rather than blindly resetting to offset 0 without handling duplication/contracts.

### 9.2. Proof Lies in the Specific I/O Path

Do not say:

> "`allocateDirect` guarantees zero-copy sockets."

A sounder statement:

> "On our target runtime/API/OS, direct buffers **may** cut certain staging copies compared to heap buffers. Measure bytes copied and throughput on the specific I/O path."

A benchmark on `FileChannel` does not automatically generalize to sockets, TLS, HTTP clients, or other native libraries.

## 10. TLS, Compression, and Protocol Conversion Still Cost Work

A pipeline sending encrypted data may look like:

```text
Java business records
       |
       v
Encode protocol frame
       |
       v
Compress (if enabled)
       |
       v
Encrypt / TLS
       |
       v
Socket I/O
```

Compression and encryption generally read source bytes, run algorithms, and fill or allocate an **output buffer**. In-place implementations exist under strict constraints, yet not every method supports them.

Even if you replace `byte[]` with a direct buffer at the pipeline's tail, these steps:

- Building JSON/Protobuf/other formats.
- Converting text to UTF-8.
- Computing checksums.
- Compressing.
- Encrypting.
- Framing headers and payloads.
- Parsing/validating on the receiving side.

still carry their own CPU and memory costs.

### 10.1. "No Copy" Does Not Mean "No Memory Reads/Writes"

Even an in-place cipher or view transform reads bytes, executes math, and writes results. It may skip **an independent duplicate**, yet **memory traffic** remains.

For bandwidth-bound workloads, what matters is total bytes moving across the memory hierarchy, not merely how often `System.arraycopy` is called.

### 10.2. TLS Paths Can Mask Direct I/O Gains

A direct socket buffer might help raw I/O while the TLS layer still encrypts records into its own buffers. If encryption or handshakes are the bottleneck, swapping one heap buffer to direct without restructuring the pipeline may barely move the needle.

**Microbenchmarking the lowest layer rarely predicts final API speed.**

## 11. Memory Mapping Is Not "Free RAM"

`FileChannel.map(...)` maps a file region into the process address space. Potential perks include convenient random access and skipping explicit `read`-into-array copies.

Yet costs remain:

- **Page faults:** first accesses require mapping/faulting pages in.
- **Page cache:** data passes through OS memory systems and competes for cache.
- **Dirty pages:** writes to mapped regions may need flushing to storage.
- **I/O latency:** touching non-resident pages can block.
- **Lifecycle management:** closing mappings and channels does not mean all pages free immediately.
- **File resizing:** mappings over invalidated ranges require careful handling.
- **Consistency:** multiple processes mapping the same file need synchronization protocols if writing.

### 11.1. Do Not Treat OS Page Cache Like an Application Buffer "Copy"

The OS keeps file pages in page cache to serve `mmap` and file I/O. That mechanism differs from application code calling `clone()` on a `byte[]`.

When evaluating zero-copy, state **which layer's copies you count**: user buffers, kernel buffers, device transfers, or bytes crossing the memory bus. A path avoiding user-space copies can still incur disk I/O or DMA transfers.

### 11.2. `transferTo` / `sendfile` Also Has Limits

APIs like `FileChannel.transferTo(...)` can exploit OS-optimized I/O paths, in some cases skipping copying file bytes into intermediate Java buffers.

However:

- Support depends on OS, filesystem, driver, and channel types.
- Each call may transfer only **part** of the requested bytes.
- TLS/encryption or transforms can make alternative paths more effective.
- The kernel or hardware still performs required data movement.
- It never replaces checking byte counts transferred, offsets, lengths, and resource lifetimes.

Thus "zero-copy `sendfile`" is normally the **name of an I/O path style**, not a literal guarantee that zero copy operations happen anywhere.

## 12. Native Memory Still Has Limits and Needs Management

Direct buffers avoid placing full payloads inside Java heap arrays, yet native memory is finite.

An application can experience:

```text
Java heap stays nearly flat
Direct/native memory climbs steadily
RSS climbs
Eventually direct buffer allocation fails
```

Setting `-Xmx` for the heap **does not cover total process memory**. Beyond heap, there are:

- Direct/native buffer payloads.
- Metaspace and JVM metadata.
- Thread stacks.
- JIT code cache.
- JNI/native allocations.
- OS page mappings.
- Native libraries and other runtime structures.

### 12.1. Direct Memory Limits

On HotSpot, depending on version and config, `-XX:MaxDirectMemorySize` can cap a subset of JVM-managed direct buffer capacity.

**Do not assume** this single flag caps total process RSS: JNI/native libraries, thread stacks, mappings, and other native allocations may have separate accounting.

Running out of native memory can trigger direct-buffer `OutOfMemoryError` or OS/native failures. Monitor **RSS/native allocations**, not heap usage alone.

### 12.2. Direct Buffer Lifecycles Are Not File `try-with-resources`

`ByteBuffer.allocateDirect` returns a `ByteBuffer`, not an `AutoCloseable` resource you can simply `close()` for immediate reclamation. Reclamation ties to reachability/cleaners in typical runtimes.

Never rely on `System.gc()` as a direct-memory lifecycle strategy. It provides no immediate release guarantee and can degrade throughput and latency.

If you need **more deterministic** native lifetimes, a scoped/arena memory API on a modern JDK or a dedicated library may fit better—respecting version and safety rules.

### 12.3. Retained Views Keep Resources Alive

When no direct reference points to the parent buffer yet a slice/view stays alive, the backing storage generally must remain retained so the view does not become invalid memory.

Track the lifetimes of **all views**, not just the initial `parent` variable.

## 13. FFM API and Ownership on Modern JDKs

Java offers structured off-heap management via the **Foreign Function & Memory API**, featuring `MemorySegment` and `Arena` on JDKs where the API is finalized.

Architectural idea:

```text
Arena / scope owner
       |
       +-- allocated memory segment
       |       |
       |       +-- slice / structured access
       |
       +-- lifetime rule
               |
               v
      close owner per contract
```

Unlike `allocateDirect`, explicit scopes/arenas clarify lifecycle responsibility. Still, they **do not make serialization, native calls, or copying disappear**.

### 13.1. What to Verify Before Adopting

- Which **JDK version** is the project running?
- Is the API finalized, preview, or incubator on that version?
- What thread-confinement or shared-access rules apply to the memory segment?
- Who closes the arena, and when?
- Can any view still be used after the owner closes?
- Are bounds, alignment, endianness, and access permissions checked?
- Is JNI or native-library interop needed?

This Java 17 lesson intentionally **omits newer FFM code from its `javac` examples** to avoid mixing APIs from JDKs with different contracts.

### 13.2. Clear Lifetimes Do Not Automatically Solve Concurrency

Even with a valid memory segment scope, two workers writing the same byte or struct still race. You still need ownership, synchronization, or partitioning just like with Java arrays.

**Controlling lifetimes and controlling concurrency are two separate problems.**

## 14. Copying to Guarantee Immutability Is Sometimes Necessary

In DOP, curbing mutable state does not mean **forbidding all copies**. A copy can buy essential business properties:

- Immutable snapshots for readers.
- Data safety when producers reuse buffers.
- Retry payloads protected against mutation between attempts.
- Tenant isolation or trust boundaries.
- Preventing sensitive data exposure through uncontrolled views.
- Canonical formatting prior to durable persistence.

Example:

```text
Producer mutable buffer
       |
       | copy-on-publish
       v
Immutable snapshot buffer
       |
       +-- Reader A
       +-- Reader B
       +-- Audit/replay
```

Copying here is the **price of buying independent ownership**. It is not an "optimization bug" simply because it moves memory.

### 14.1. Read-Only Views Do Not Replace Immutable Snapshots

```java
ByteBuffer readOnly = direct.asReadOnlyBuffer();
```

`readOnly` blocks writes through that handle, yet the original buffer or other views can still mutate backing memory. For an immutable snapshot **regardless of what writers do**, you must:

- Prevent writers from mutating the region during reader lifetimes.
- Transfer ownership.
- Or copy into an independent region with proper protection.

Nor does a read-only view **imply synchronized publication** across threads.

### 14.2. Copy a Small Region to Free a Large One

Suppose you hold a 64 MiB direct buffer and need to retain only a 96-byte header for auditing.

**Keeping a slice:** skips copying 96 bytes yet may pin the entire 64 MiB allocation alive.

**Copying the header:** pays a 96-byte copy while letting the huge region be reclaimed once other consumers finish.

Under tight memory budgets, **a small copy can beat a zero-copy view that pins large resources**.

## 15. Copy Cost by Payload Size and Batch Count

A preliminary model:

\[
T_{\text{copy}}(N)
\approx T_{\text{setup}}
+\frac{N}{B_{\text{effective}}}
\]

where:

- \(N\): bytes transferred.
- \(T_{\text{setup}}\): fixed overhead per call/copy setup.
- \(B_{\text{effective}}\): effective bandwidth, depending on CPU/cache/memory and system load.

This is a **directional model**, not an exact formula for all copies. Cache-resident data and cache-exceeding data behave differently; copies can bottleneck on CPU, NUMA, or multi-worker contention.

### 15.1. Estimation Example

Assume a hypothetical copy path has **10 GiB/s** effective bandwidth, ignoring setup:

```text
N = 100 MiB
T ~= 100 MiB / 10 GiB/s
T ~= 9.77 ms
```

If the same data is copied **three times** on the critical path, memory traffic can climb noticeably. Yet you cannot simply multiply time by three if steps overlap, stay cached, or use different copy paths.

**Never treat 10 GiB/s as a default spec of the learner's machine.** Measure on actual hardware.

### 15.2. Bandwidth Is a Shared Resource

Multiple workers copying huge buffers simultaneously contend for memory bandwidth. Adding threads does not guarantee linear throughput scaling.

A system with spare CPU yet saturated RAM bandwidth can benefit from **cutting one copy**, whereas a system bottlenecked on databases or encryption may notice no difference.

## 16. Peak Memory: Off-Heap Can Increase Total Memory

Suppose a batch involves:

```text
Source Java objects      20 MiB
Serialized heap byte[]   12 MiB
Direct staging buffer    12 MiB
Compression output       10 MiB
```

At one instant all regions may coexist, putting **peak live data** for these items alone around 54 MiB—excluding wrappers, metadata, GC overhead, thread stacks, other batches, and OS memory.

Encoding directly into the direct buffer without allocating the intermediate heap `byte[]` saves **one ~12 MiB intermediate region** in this illustration.

Yet switching to direct buffers while **still retaining the original heap arrays** can **raise**, not lower, peak memory.

### 16.1. In-Flight Batch Count

A model:

\[
M_{\text{pipeline}}
\approx M_{\text{fixed}}
+I(M_{\text{input}}+M_{\text{staging}}+M_{\text{output}})
\]

with \(I\) in-flight batches. Raising concurrency when each batch holds multiple payload copies multiplies peak memory by \(I\).

Example:

```text
4 in-flight batches
Each batch holds:
  8 MiB heap input
  8 MiB direct staging
  8 MiB output

Just those three regions:
  4 * 24 MiB = 96 MiB
```

These are illustrative numbers. For real workloads, measure live allocations and overlapping phases instead of merely adding theoretical capacities.

### 16.2. Bound by **Bytes**, Not Only Record Count

A batch of 100 100-byte items differs vastly from 100 10-MiB items.

Require:

- `maxItems`.
- `maxPayloadBytes`.
- `maxInFlightBytes`.
- Per-item size caps.
- Byte-bounded queues.
- Backpressure when consumers lag.

Off-heap does not make an unbounded queue safe.

## 17. Transport Batch Size Differs From Compute Tile Size

A pipeline optimization might:

- Send **1,000 records per I/O call** to amortize fixed call overhead.
- Compute on the CPU in **128-record tiles** to keep the working set inside cache.
- Store numbers in **SoA arrays** so kernels scan only needed columns.

```text
Transport batch: 1,000 records
          |
          +--> tile 0..127 -> compute
          +--> tile 128..255 -> compute
          +--> ...
          |
          v
       I/O sink
```

One `batchSize` does not have to fit every layer. Direct buffers may suit transport, while on-heap primitive arrays or native SoA suit compute, depending on target APIs and data shapes.

### 17.1. Coalescing Batches Can Introduce Copies

If a producer emits 100 tiny buffers while the backend requires one contiguous buffer, **coalescing** may copy fragments into a new region.

Options to weigh:

- Gathering writes if the API accepts multiple buffers.
- Encoding items directly into a pre-sized batch buffer.
- Rope/segmented layouts or view lists.
- Working with scatter/gather APIs.
- Accepting one copy if it slashes syscalls or simplifies ownership.

You cannot assume gathering writes always beat one large buffer: vector count limits, kernel overhead, fragment counts, and downstream handling can flip the winner.

### 17.2. Fewer Copies Does Not Mean Lower Latency

Accumulating fragments into giant batches cuts calls, yet the first item waits for batch fill and oversized batches cause **head-of-line blocking**.

Measure end-to-end:

```text
end-to-end latency =
  queue wait
  + batch fill wait
  + encode/transform
  + I/O service
  + decode/consume
```

Stages may overlap in async pipelines. Measuring `ByteBuffer.put()` speed alone does not answer user SLAs.

## 18. SoA, AoS, and Off-Heap Data

Entities can be represented as **Array of Structures (AoS)**:

```text
Entity(id, x, y, vx, vy)
Entity(id, x, y, vx, vy)
...
```

or **Structure of Arrays (SoA)**:

```text
ids[]  xs[]  ys[]  vxs[]  vys[]
```

SoA helps loops reading only a few columns, yet **does not require** storing columns off-heap:

```java
double[] xs = new double[count];
double[] vxs = new double[count];
```

are already contiguous primitive arrays on the Java heap.

### 18.1. Off-Heap AoS Can Still Over-Read Data

If a direct buffer stores:

```text
[id,x,y,vx,vy,descriptionOffset] * N
```

and a hot loop needs only `x` and `vx`, it still traverses wide multi-field records. Even off-heap, logical working set can lose to SoA.

### 18.2. On-Heap SoA May Be Enough

A `double[]` on the heap:

- Has no per-element Java object wrapper.
- Offers contiguous indexed access.
- Gives the JIT opportunities to optimize loops.
- Needs no separate native buffer lifecycle.
- Can fit CPU-bound workloads or hot scans well.

Without specific native I/O requirements, moving it into a direct buffer can even **add overhead** from `ByteBuffer` API calls, offset math, or view wrappers.

**Pick the layout first, storage location second—and measure both dimensions.**

### 18.3. Working Set Calculation Example

Four `double` columns for 500,000 entities:

```text
x, y, vx, vy:
500,000 * 4 * 8 = 16,000,000 bytes
```

This covers **primitive values only**, excluding array headers, indices, metadata, or other buffers. When comparing against an AoS object graph, measure real sizes and distributions before claiming how much is saved.

## 19. ECS and Component Buffer Ownership

In **Entity–Component–System (ECS)**, components can live in chunks/archetypes for batch processing. Off-heap becomes appealing when talking to native engines or hardware, yet never automatically solves:

- Synchronizing **entity ID ↔ chunk/slot**.
- Archetype migrations when adding/removing components.
- Lifetimes of views into chunks.
- Concurrent writers.
- System update ordering.
- Buffer management when uploading to network/GPU.

### 19.1. Cached Slots Can Go Stale

Suppose entity 101's view points to offset 240. Another system swap-removes and writes entity 202 into that offset. A reader still reading offset 240 sees the **wrong entity**.

No copy bug occurred; data sits cleanly in off-heap memory, yet the **mapping contract changed**.

Maintain stable logical IDs, layout versions, phase boundaries, or generational handles. Never let callers keep raw offsets/slots across uncontrolled layout mutations.

### 19.2. ECS With a GPU

A GPU buffer often requires:

```text
CPU representation
       |
       v
Staging/upload buffer
       |
       v
Device memory
       |
       v
Compute
```

Even when CPU-side data is off-heap, **uploading to device memory** still consumes bandwidth and transfers data. Some platforms support shared/unified memory or special mappings, yet never generalize that into "all GPU paths are copy-free."

Optimization may mean fewer uploads, keeping data resident on GPU across kernels, or matching buffer access patterns—problems of ownership and locality, not merely where `ByteBuffer` was allocated.

## 20. SIMD Does Not Erase Data Movement Costs

SIMD executes operations across multiple homogeneous lanes when supported by hardware/JIT/APIs. Example:

```java
for (int i = 0; i < count; i++) {
    xs[i] += vxs[i] * dt;
}
```

This **element-wise** loop over primitive arrays is vectorization-friendly. Still:

- SIMD does not remove copying during network encoding.
- Copying from heap arrays to direct buffers still moves bytes.
- Converting AoS to SoA can incur an upfront **repack/copy**.
- Native buffer accesses are not guaranteed to JIT-vectorize identically to heap arrays.
- Higher compute throughput can turn **memory bandwidth** into the bottleneck.

If data is scanned across many passes, paying a one-time AoS → SoA conversion can pay back. If scanned once and sent over the wire, repacking can cost more than it saves.

### 20.1. Calculating the Break-Even Point

A simple model:

```text
CostConvertThenCompute =
    layoutConversionCost
  + K * optimizedScanCost

CostDirect =
    K * originalScanCost
```

Suppose:

```text
Layout conversion:  12 ms
Old scan cost:       4 ms
New scan cost:       2 ms
```

We need:

```text
12 + 2K < 4K
=> K > 6
```

At least **7 scans** are required for lower total cost under these numbers alone. Reality also adds GC, allocations, caching, layout updates, and consumer latency.

## 21. Byte Order, Alignment, and Bounds

Off-heap introduces extra responsibility for **format and access**.

### 21.1. Byte Order

A 64-bit field orders bytes differently in little-endian vs. big-endian. Producer and consumer must obey the same contract.

**Never use `ByteOrder.nativeOrder()` as an implicit cross-platform protocol.** Pick an explicit endianness and test with values having distinct byte patterns.

### 21.2. Alignment

Some native libraries or device APIs impose alignment requirements. Interleaved layouts with awkward strides can degrade performance or violate API rules.

Java's `ByteBuffer.getLong` provides Java-level bounds checking, whereas native/JNI or FFM accesses require verifying specific alignment requirements for the region and access type.

### 21.3. Index and Offset Overflow

When computing:

```text
offset = headerBytes + index * strideBytes
```

never allow `int` multiplication/addition to overflow negative and pass as an offset.

A sketch:

```java
static int checkedOffset(
        int index,
        int count,
        int headerBytes,
        int strideBytes
) {
    if (index < 0 || index >= count
            || headerBytes < 0 || strideBytes <= 0) {
        throw new IllegalArgumentException("Invalid index/layout");
    }

    return Math.addExact(
            headerBytes,
            Math.multiplyExact(index, strideBytes)
    );
}
```

Additionally verify `offset + fieldSize <= buffer.limit()`. Larger buffers or `long`-indexed memory segments follow different contracts; never downcast unchecked to `int`.

### 21.4. Schema Evolution

A record format evolving from:

```text
v1: id, x, y
v2: id, x, y, timestamp
```

will misparse if a reader assumes a 24-byte stride while the producer writes 32 bytes. Off-heap gives no automatic version compatibility.

Include version/length headers, validate bounds, and define rules for handling new fields.

## 22. Concurrency: Direct Memory Is Not Safer Than Heap by Default

Two workers can concurrently read/write a direct buffer:

```text
Writer A: writes new id
Writer B: writes new x
Reader C: reads old id + new x
```

That is a consistency/race problem, unsolved by off-heap placement.

In Java, **direct `ByteBuffer` does not automatically publish a multi-field sequence atomically**. Depending on APIs, access semantics vary; never assume `putDouble`/`getLong` alone replaces a thread-safe protocol.

### 22.1. Three Design Models

**Single owner:** one thread owns the mutable buffer; other workers send commands or receive snapshots.

**Partitioned ownership:** each worker writes **disjoint** regions/chunks, synchronized at barriers upon publication.

**Immutable snapshot:** build a new buffer or transfer ownership, then publish a snapshot handle via a synchronized mechanism.

With multi-column data, guarantee readers never observe some columns from version N mixed with others from version N+1 if consistency is contracted.

### 22.2. Read-Only Views Are Not Locks

```java
ByteBuffer readOnly = direct.asReadOnlyBuffer();
```

The reader cannot call `put` through `readOnly`, yet a writer can still mutate `direct`. Distinguish **handle permissions**, **backing storage lifetime**, and **concurrency semantics**.

### 22.3. Publishing a Reference Does Not Make Contents Immutable

Even when publishing a handle via `AtomicReference<ByteBuffer>`, if the writer mutates underlying memory after publication, readers see the mutations. A true snapshot requires **forbidding mutations to backing bytes** after publication, or using proper synchronization.

## 23. Object Pooling and Buffer Reuse

Allocating large direct buffers per tiny message can be costly. A pool of preallocated buffers cuts native allocation overhead while adding obligations:

- Who borrows and returns buffers?
- Have async consumers finished?
- Must previous tenant data be wiped?
- When is a buffer large enough / properly aligned?
- Is total capacity capped?
- Can long-held buffers starve the pool?
- Do slices survive after parent release?

### 23.1. Pooling Is Not "Zero Copy"

Even when reusing the same direct allocation, the producer must still **write new data into it**. If source data sits in a heap array, `put(byte[])` is still a copy.

Pooling primarily cuts **allocation/reclamation cost**, not bytes moved.

### 23.2. Protocol-Level Use-After-Release Risk

A pool may reissue a buffer after `release` while another consumer still holds a view, causing that consumer to read bytes written for a new request.

In Java, direct `ByteBuffer` retains bounds checks, yet **bounds checks do not catch pool ownership violations**. At lower native levels, lifetime bugs carry even harsher consequences.

Use leases, reference counting, epochs, or explicit completion checks before recycling.

### 23.3. Pool vs. Fresh Allocation: Must Be Measured

Allocating tiny direct buffers via `ByteBuffer.allocateDirect` vs. pooling a few large buffers can show very different profiles. Still, oversized pools inflate RSS and retain memory during low load.

Never pool every buffer merely chasing "zero-copy." Measure allocation latency, fragmentation, retained capacity, and peak-hour P99.

## 24. Comparing Architectural Choices

| Option | Main strength | Cost/risk | When to consider |
| --- | --- | --- | --- |
| Heap `byte[]` | Simple, GC-managed | May need staging copy in specific APIs | Small/medium payloads, pure Java processing |
| Heap `ByteBuffer` | Cursor/byte-order API | Payload stays on heap | Encoding/parsing, simple code |
| Direct `ByteBuffer` | Fits certain native I/O paths | Native allocation/lifetime, API access | Large/repeated I/O, measured gains |
| Direct slice/view | Zero payload copy | Shared lifetime/mutation, retained parent | Short-lived consumer, strict ownership |
| Copy to independent buffer | Stable snapshot | Memory bandwidth and peak memory | Retries/async/isolation |
| Mapped file | File access via memory mapping | Page faults, flush/lifetime | Random access / file-backed data |
| Native/FFM memory | Flexible layout/lifetimes | API version, lifetime/thread safety | Native integration, specialized needs |
| On-heap SoA | Primitive locality, few objects/item | Maintain row alignment | CPU batch loops |
| Off-heap SoA | Native layout and contiguous columns | More complex, not automatically faster | Native/GPU/I/O boundaries, benchmarked |

**No single row wins everywhere.** A design might use records at API boundaries, on-heap SoA for compute, and direct buffers for transport—performing one deliberate encode at the boundary.

## 25. Benchmarking: Measure the Whole Pipeline, Not Just `put`

A microbenchmark measuring only:

```java
direct.put(bytes);
```

fails to answer:

- Where did the bytes originally come from?
- Did `bytes` require upfront creation/serialization?
- Was the direct buffer preallocated or freshly allocated each time?
- Was it subsequently copied into kernel or cipher buffers?
- Must the consumer decode back into objects?
- How many batches hold memory concurrently?
- Do error/retry rates extend buffer hold times?

### 25.1. Experiments to Separate

**A. Encode only:**

```text
Java records -> heap byte[]
Java records -> direct ByteBuffer
```

**B. Copy only:**

```text
heap byte[] -> heap byte[]
heap byte[] -> direct ByteBuffer
direct ByteBuffer -> heap byte[]
direct ByteBuffer -> direct ByteBuffer
```

**C. Read/compute only:**

```text
heap primitive arrays -> sum/filter
direct AoS frame -> sum/filter
direct SoA columns -> sum/filter
```

**D. End-to-end:**

```text
source -> encode -> queue -> I/O -> parse -> consume
```

Hold datasets and output semantics constant. **Never conflate measurement A with conclusions about D.**

### 25.2. Using JMH

JMH helps benchmark Java kernels with controlled warm-up, forks, and iterations. When setting up:

- Use representative inputs, not all zeros.
- Consume results to prevent dead-code elimination.
- Measure direct allocation separately from buffer reuse—they answer different questions.
- Sweep sizes like 1 KiB, 64 KiB, 1 MiB, and 16 MiB as budgets permit.
- Run multiple iterations; never conclude from one `System.nanoTime` timing.
- Track allocation rate and GC on heap paths.
- Never assume `gc.alloc.rate.norm` reflects **all native memory allocations**.

**JMH is an external library**, not part of standard `javac`. The Java 17 example in Section 7 runs without JMH; deeper benchmarks belong in a dedicated harness.

### 25.3. JFR and Native Memory Tracking

**JDK Flight Recorder (JFR)** helps inspect JVM allocations, GC, CPU, and other events depending on recording settings.

**Native Memory Tracking (NMT)** on HotSpot helps analyze JVM-tracked native memory categories. Still, never treat NMT as a **complete counter for every allocation across all native libraries/devices**; coverage and accounting vary by runtime.

Track:

| Metric | Meaning |
| --- | --- |
| Java heap used/committed | Heap/GC pressure |
| Direct buffer capacity/count | JVM-observed direct buffer volume |
| Process RSS/virtual memory | Overall memory usage indicator, interpreted per OS |
| Native memory categories | Where native memory grows if supported |
| Allocation rate and GC pauses | Object/GC overhead |
| Copy/encode throughput | Byte processing rate |
| I/O throughput and syscalls | Transport cost |
| CPU usage/cache misses | CPU/memory-hierarchy bottlenecks |
| P50/P95/P99 latency | End-to-end experience |
| Buffer lifetimes/in-flight bytes | Retained capacity and backpressure |

Never infer "zero native allocation" merely because Java heap stays flat.

### 25.4. Copy Count Is Not the Sole Metric

Measure:

```text
TimeTotal =
    SourceRead
  + Encode
  + Copy/Transform
  + Queue
  + I/O
  + Decode
  + Consume
```

Stages can overlap; total wall-clock time need not equal the sum of isolated stage timings. Still, breaking down stages helps find **real bottlenecks** so you optimize the right place.

## 26. Common Mistakes

**1 — "Off-heap equals zero-copy."** Storage location does not dictate the entire byte path.

**2 — "Direct buffers are never copied during I/O."** Depends on API/JVM/OS/driver and transformation layers.

**3 — "Converting `byte[]` to a direct buffer eliminates copies."** That conversion itself is usually **a copy**.

**4 — "`slice()` creates an immutable snapshot."** Slices share backing bytes and lifetimes with the source.

**5 — "`asReadOnlyBuffer()` freezes data."** Writers with other handles can still mutate the data.

**6 — "`clear()` wipes sensitive old data."** It resets cursor/limit only, without overwriting bytes.

**7 — "Lower heap means total RAM must drop."** Direct memory, copies, and RSS can still climb.

**8 — "`-Xmx` caps all process memory."** Heap is only one slice.

**9 — "GC is unrelated to direct buffers."** Wrapper reachability and reclamation mechanisms still tie to GC/runtime.

**10 — "Off-heap allocation is cheaper than every heap allocation."** Native allocation and cleanup can be expensive, especially for small buffers.

**11 — "A 100-byte slice retains only 100 bytes of RAM."** It can pin an entire huge parent allocation.

**12 — "`ByteBuffer` validates schema correctness automatically."** API bounds checks do not enforce business constraints.

**13 — "Native byte order is a sensible cross-system wire format."** Protocols must declare explicit endianness.

**14 — "Buffer pools eliminate copying new data."** Pools cut allocations, not bytes that must be written.

**15 — "Copying is always bad."** A copy may be essential for isolation, snapshots, retries, or freeing huge parents.

**16 — "Memory mapping causes no I/O or page faults."** The OS still manages pages, caches, and flushes.

**17 — "`transferTo` always transfers all bytes immediately."** Check transferred counts and handle partial transfers.

**18 — "SIMD needs no data movement."** Vector compute still drives memory traffic; repacking/encoding can copy.

**19 — "Two workers using separate views are thread-safe."** Sharing backing bytes still races when any worker writes.

**20 — "SoA requires off-heap."** Heap `int[]`/`double[]` already provide contiguous primitive layouts.

**21 — "Only benchmark raw copy speed."** End-to-end latency and encode/decode often dominate.

**22 — "JFR shows no objects so native memory is fine."** Heap allocation reports do not replace native memory accounting.

**23 — "FFM API has identical contracts across all JDKs."** Java 17 and modern JDKs differ in API status.

**24 — "No need to wait for views before returning parent to pool."** Views may still be in use; ownership must be strict.

**25 — "Increase batch size indefinitely to cut calls."** Memory peaks and batch-fill latency increase.

## 27. Practice Exercises

### 27.1. Exercise 1 — Tracing the Data Path

Given the pipeline:

```text
List<Measurement>
    -> JSON String
    -> UTF-8 byte[]
    -> direct ByteBuffer
    -> TLS socket
    -> server parses JSON
    -> List<Measurement>
```

1. Mark encode/decode steps.
2. Mark steps creating new buffers / potential copies.
3. Point out which steps **cannot be proven** zero-copy without implementation details.
4. Propose one way to reduce intermediate representations.
5. Explain why cutting intermediate buffers does not automatically eliminate JSON parsing costs.

### 27.2. Exercise 2 — Distinguishing Views From Copies

Given:

```java
ByteBuffer source = ByteBuffer.allocateDirect(16);
source.putInt(0, 10);

ByteBuffer view = source.duplicate();
ByteBuffer copy = ByteBuffer.allocateDirect(16);
copy.put(source.duplicate().clear());
```

Analyze:

1. Do `view` and `source` share backing memory?
2. Does `copy` hold an independent payload?
3. After `source.putInt(0, 20)`, what do `view.getInt(0)` and `copy.getInt(0)` return?
4. Does `clear()` here wipe bytes?
5. Why must `ByteBuffer` position/limit and order be checked on every read?

**Hint:** in Java 17, `clear()` returns the buffer for chaining without overwriting contents. When copying, ensure the source has position/limit spanning the intended data length.

### 27.3. Exercise 3 — Run and Modify the Java 17 Example

Starting from `OffHeapCopyDemo`:

1. Compile/run and verify output.
2. Add 100 `Sample`s with unique IDs.
3. Verify `totalBytes = 4 + 100*24`.
4. Use `firstRecordView` to read ID/x/y.
5. Write via a writable view of the original buffer and prove copied buffers keep old data.
6. Test a truncated packet missing one byte and check validation.
7. Test negative header count, oversized count, and a record with an invalid ID.

### 27.4. Exercise 4 — Calculating Peak Memory

A batch has:

```text
Java objects:          40 MiB
Serialized byte[]:     16 MiB
Direct staging:        16 MiB
Compression output:    12 MiB
```

Suppose all four regions coexist:

1. What is the total size of the listed data regions?
2. If you drop heap `byte[]` and encode directly into direct memory, what is the maximum model savings?
3. With three in-flight batches, what can the total of those regions reach?
4. Why can you not determine exact RSS just by summing these numbers?
5. Which metrics reveal rising direct capacity, heap, RSS, and native memory?

**Hint:** one batch is 84 MiB; three batches can total ~252 MiB across listed regions before other overheads.

### 27.5. Exercise 5 — Is a Zero-Copy View Always Better?

A 128 MiB direct buffer is used to parse a frame. A consumer needs to keep 64 bytes of metadata for 20 minutes, while the remaining payload can be discarded immediately.

1. If the consumer keeps a 64-byte `slice()`, what happens to the backing storage's lifetime?
2. If you copy the 64 bytes into a small independent buffer, what is the cost?
3. Which choice lowers retained memory?
4. When would a view beat copying?
5. How do you verify via memory metrics instead of guessing?

### 27.6. Exercise 6 — Socket With Partial Writes

A nonblocking socket needs to send 1 MiB, yet the first `write()` sends only 64 KiB and the next returns 0.

1. How many bytes remain in the buffer?
2. May you call `rewind()` and resend from byte 0?
3. When should you wait for readiness instead of busy-spinning?
4. Who owns the buffer while the write is incomplete?
5. If the producer reuses the buffer, what class of bug occurs?

**Hint:** 960 KiB remain; never reset cursor and resend duplicates unless a special protocol requires it.

### 27.7. Exercise 7 — Heap SoA vs. Direct AoS

One million entities each have `id`, `x`, `y`, `vx`, `vy`, `descriptionRef`. A kernel scans only `x` and `vx`.

1. Compare `List<Entity>`, heap SoA, and direct AoS.
2. Which approach best reduces irrelevant data touched in the hot loop?
3. Does off-heap automatically solve pointer chasing in direct AoS?
4. If choosing on-heap SoA, is direct memory required?
5. Propose a benchmark comparing two layouts with identical formulas and outputs.

### 27.8. Exercise 8 — ECS and Ownership

A physics worker reads a direct `Position` view; an entity-manager worker wants to swap-remove entities inside the same chunk.

1. What is the risk of cached slots?
2. Why does `ByteBuffer.isReadOnly()` fail to protect the view from another worker's swap-remove?
3. Choose among single-owner phases, immutable snapshots, or ownership transfer.
4. When slots change, what must happen to the `entityId -> slot` mapping?
5. If the same chunk is uploaded to a GPU, how should buffer lifecycles be managed?

### 27.9. Exercise 9 — Designing a Copy Experiment

Measure four paths:

```text
heap byte[] -> heap byte[]
heap byte[] -> direct
direct -> heap byte[]
direct -> direct
```

Requirements:

1. Test sizes 1 KiB, 64 KiB, 1 MiB.
2. Separate **allocation** time from **copy** time.
3. Verify copied contents.
4. Record throughput, P95 latency, heap allocations, and RSS/native memory.
5. Explain why an in-cache copy-loop benchmark does not prove network I/O became faster.

### 27.10. Exercise 10 — Deciding When to Copy

An API sends snapshots of mutable state to three consumers:

```text
Consumer A: reads immediately, retains nothing
Consumer B: reads after 5 seconds
Consumer C: keeps for 24-hour retries
```

Decide:

- Which consumer can use a borrowed view?
- Which consumers need independent snapshots or ownership transfer?
- How do you avoid pinning a 500 MiB direct parent via a tiny metadata view?
- What sensitive-data overwrite/clearing policy is needed?
- How do you measure memory cost for each option?

### 27.11. Exercise 11 — Layout Conversion Break-Even

A system has:

```text
Convert AoS -> SoA: 18 ms
Scan AoS:           5 ms / pass
Scan SoA:           2 ms / pass
```

1. At least how many scans make conversion worthwhile?
2. If the consumer must rebuild AoS at a cost of 9 ms, what is the new break-even point?
3. If 1,000 entities change slots per frame, what extra cost must be included?
4. Is off-heap mandatory for this optimization?
5. When is keeping both representations and paying sync cost worthwhile?

**Hint:** without reverse conversion, `18 + 2K < 5K`, so at least 7 passes. Adding 9 ms requires at least 10 passes.

## 28. Self-Check Questions

1. How does off-heap memory differ from the Java heap?
2. Does direct `ByteBuffer` mean its payload avoids heap-style GC scanning?
3. Where does a direct buffer wrapper live, and what is its lifecycle?
4. Why does off-heap not equate to zero-copy?
5. Does serializing Java objects directly into off-heap bytes still generate memory traffic?
6. How does `slice()` differ from `put(ByteBuffer)` regarding payload copying?
7. Does `asReadOnlyBuffer()` make backing memory immutable?
8. Why does `clear()` fail to wipe sensitive data?
9. Why must `flip()` be called when switching from writing to reading?
10. How does byte order affect parsed `long`/`double` values?
11. Why check `count * stride` for overflow?
12. Do direct buffers automatically make TLS data copy-free?
13. Does memory mapping still incur page faults and disk I/O?
14. Does `FileChannel.transferTo` always transfer all bytes at once?
15. Why can a small slice pin a large native allocation?
16. When can a small copy reduce peak memory?
17. Does `-Xmx` bound all native memory?
18. In which JDK did the finalized FFM API appear?
19. Does using a direct buffer automatically make two writers thread-safe?
20. What rule does ownership transfer require before a buffer is recycled?
21. Do direct buffer pools reduce allocations or eliminate all payload copies?
22. Can on-heap SoA improve locality without off-heap?
23. Why can direct AoS be slow for a kernel reading only a few columns?
24. Which invariant must ECS preserve when swap-removing an entity?
25. Does SIMD eliminate encoding/decoding and memory bandwidth costs?
26. Why separate transport batch size from compute tile size?
27. Does `gc.alloc.rate.norm` measure all native memory allocations?
28. Why does lower heap alone fail to prove an optimization succeeded?
29. When is a copy necessary for snapshots, retries, or isolation?
30. Which metrics determine the best choice for your workload?

## 29. Summary

**Off-heap storage does not automatically eliminate all copy costs**. It changes only where part of the data sits and can optimize **specific I/O/native boundaries** under particular conditions. Encoding, copying across independent-ownership boundaries, TLS/compression, kernel/device I/O, decoding, schema conversions, and snapshotting still require separate evaluation.

`ByteBuffer.allocateDirect` accesses payloads in native memory; `slice()`/`duplicate()` create views without copying payloads yet share backing storage and lifetimes; `get(byte[])`, `put(byte[])`, or `put(ByteBuffer)` perform **real copies**. Shared views do not replace immutable snapshots and can pin huge allocations alive. Direct memory must also be budgeted under **native memory/RSS** and governed by ownership, backpressure, capacity limits, and lifetime tests.

In the spirit of **Data Oriented Programming**, prioritize data contracts, consistent IDs/layouts, and owned mutations. Use **SoA, ECS, batching, SIMD, and off-heap** when they address a measured bottleneck. Start by **tracing the complete byte path**, separate encode/copy/I/O/decode costs, and benchmark throughput, P95/P99, peak heap/native memory, and correctness together. **Eliminating a copy only has value when the overall pipeline performs better while preserving contracts and data lifecycles.**
