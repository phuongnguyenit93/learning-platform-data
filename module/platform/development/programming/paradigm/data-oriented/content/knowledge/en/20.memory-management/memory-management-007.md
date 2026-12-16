# On-Heap and Off-Heap Memory: Ownership and Deallocation Responsibility

## Learning Objectives

After this lesson, you can:

- Distinguish **on-heap**, **off-heap/native memory**, **JVM non-heap memory**, and memory-mapped files without conflating them into a single category.
- Explain that the Java garbage collector (GC) manages heap objects, yet is not a mechanism for immediate reclamation of every external resource referenced by Java objects.
- Compare **`byte[]`**, **`ByteBuffer.allocateDirect`**, **Foreign Function & Memory (FFM) `Arena`**, memory mapping, JNI/native memory, and buffer pools.
- Identify **who allocates, who may read/write, who frees, when deallocation occurs**, and which views or handles become invalid afterward.
- Recognize memory leaks, use-after-free, double free, use-after-return, dangling views, and torn writes under concurrent processing.
- Choose layouts and lifecycles suited to **AoS, SoA, ECS, chunk/batch processing, and SIMD** based on actual access patterns.
- Measure **Java heap, direct-buffer usage, native memory, RSS, GC**, and end-to-end performance before deciding to optimize.

This lesson belongs to the **Memory Management** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Data-centric thinking emphasizes verifiable contracts, eliminating unowned mutable state, separating processing from representation, and balancing locality against management cost. **Moving data off the heap does not automatically make a program faster or safer**; deallocation responsibilities must be stated all the more precisely.

## 1. Scenario: Java Heap Is Low Yet the Process Still Runs Out of Memory

A Java service ingests millions of sensor records. The team switches payloads from **`byte[]`** to **`ByteBuffer.allocateDirect(...)`** to relieve heap pressure. After the change:

- **Java heap used** charts look lower and steadier.
- **RSS** or process memory metrics still climb.
- Direct buffer allocations occasionally fail even though heap has not reached **`-Xmx`**.
- After a batch finishes, native regions may remain pinned by slices, queues, or buffer pools.

There is no contradiction here: **native/off-heap memory still consumes system resources**, yet that payload is not accounted for in the same way as objects inside the Java heap. Furthermore, different APIs use different deallocation mechanisms.

When encountering any memory region, do not merely ask "is it on the heap?". Ask:

1. Which API allocated the byte region?
2. Who is the **owner**?
3. Who holds references, views, pointers, or handles?
4. Who may mutate it, and during which phase?
5. Who has authority to free it; is it reclaimed by GC or via `close`/`free`?
6. Have asynchronous tasks finished using the memory?
7. On error, timeout, or cancellation, who reclaims it?
8. Which metric reports its actual capacity?

These are the central questions of this lesson.

## 2. Memory Map From the JVM Perspective

~~~text
                     JVM Process
  +-------------------------------------------------+
  | Java heap (GC-managed)                          |
  |   objects, primitive arrays, byte[], wrappers   |
  |   ByteBuffer / MemorySegment wrapper objects    |
  +-------------------------------------------------+
  | JVM regions outside Java heap                   |
  |   metaspace, code cache, thread stacks, ...     |
  +-------------------------------------------------+
  | Native / off-heap payload                       |
  |   direct ByteBuffer backing storage             |
  |   FFM native MemorySegment                      |
  |   malloc from native libraries                  |
  |   memory-mapped regions                         |
  +-------------------------------------------------+
                       |
                       v
            OS virtual memory / physical pages
~~~

This diagram groups regions **by usage type and management model**, rather than depicting the physical layout of a specific process.

### 2.1. Java Heap

~~~java
int[] scores = new int[1_000_000];
byte[] payload = new byte[4096];
Student student = new Student("S-01");
~~~

Ordinary Java objects and arrays are **GC-managed**. Once unreachable from GC roots, they become eligible for collection. That does not mean an object is collected immediately when a method returns, nor must the JVM immediately return every heap region to the OS.

An **`int[]`** stores primitive values inline within the array payload, whereas **`Integer[]`** stores references to wrapper objects. This difference can impact footprint, cache behavior, and GC.

### 2.2. Off-Heap / Native Memory

In Java contexts, **off-heap** typically refers to payloads stored **outside the GC-managed Java heap**, such as memory backing a direct `ByteBuffer`, an FFM `Arena`, or a native library.

A **`ByteBuffer`** remains a Java object, yet the backing storage of a **direct `ByteBuffer`** can reside outside the Java heap. The **descriptor object** and the **bytes it describes** need not live in the same region.

Not all off-heap memory is freed by explicit `free` calls from application code. Direct `ByteBuffer` lifetimes tie to runtime GC/cleanup mechanisms, whereas closing an `Arena` or calling native `free` follows different models.

### 2.3. JVM Non-Heap Differs From Off-Heap Payload

JVM monitoring tools report **heap** and **non-heap memory usage**. JVM non-heap regions like metaspace and code cache do **not** equal the total of all native memory used by the application, libraries, devices, and OS.

Therefore, never conclude:

> "Heap used + JVM non-heap used = exact process memory."

RSS, memory mappings, thread stacks, reserved memory, and committed memory each carry their own meaning.

### 2.4. Do Not Equate Off-Heap With the Stack

Local primitive variables have no contract forcing them onto the stack: the JVM/JIT can place them in registers or elsewhere. Objects can also be optimized away if they do not need independent identity. **Ownership questions** are far more useful than memorized slogans like "primitives on stack, objects on heap."

## 3. Who Is Responsible for Deallocation?

| Allocation mechanism | Payload region | Owner / lifecycle | How it is reclaimed |
|---|---|---|---|
| **`new byte[n]`** | Java heap | Java object and GC | GC once unreachable |
| **`ByteBuffer.allocate(n)`** | Java heap | `ByteBuffer` and backing `byte[]` | GC |
| **`ByteBuffer.allocateDirect(n)`** | Native / direct | Runtime ties backing storage to buffer | GC/cleanup; no standard public `ByteBuffer.close` in JDK 17 |
| **`Arena.ofConfined().allocate(...)`** | Native in FFM examples | `Arena` and scope | `Arena.close`, typically via `try-with-resources` |
| **`malloc(n)` in C/JNI** | Native | Party specified by the native API | Matching `free` or release call |
| **`FileChannel.map(...)`** | OS mapping | Mapping and view managed by runtime | No standard direct `unmap`/`close` on `MappedByteBuffer` in JDK 17 |
| Buffer from a **pool** | Heap or native depending on pool | Pool owns block; client borrows | Client returns; pool frees when needed |

The `ByteBuffer` examples below use standard Java 17 APIs. The FFM example uses **`java.lang.foreign`** from **JDK 22**, where the FFM API was finalized. Earlier incubator/preview JDK releases may have different packages, flags, and API signatures; verify against your actual JDK.

### 3.1. Why GC Cannot Replace Every `close`

For heap objects, applications rarely call free manually. However, a Java object can hold a **file descriptor, socket, native address, memory mapping**, or other external resource. Those resources often require deterministic release at specific business boundaries.

A Java object becoming unreachable is merely a condition that may eventually trigger collection—**not a guaranteed deadline** for releasing an off-heap resource.

### 3.2. Owner, Borrower, and Lease

Contracts should define:

- **Owner:** party bearing ultimate responsibility for the resource.
- **Borrower:** party granted temporary use, forbidden from freeing unless explicitly authorized.
- **Reader:** party permitted to read during a stable data phase.
- **Writer:** party permitted to mutate a specific region/phase.
- **Lease/scope:** interval during which access rights remain valid.
- **Release/return:** act of ending usage rights or returning the resource.

~~~text
BatchOwner holds Block X
    |
    +--> Parser reads temporarily
    +--> Validator reads temporarily
    +--> Worker A writes [0, B/2)
    +--> Worker B writes [B/2, B)
    |
    v
Workers finish; no views remain in use
    |
    v
Owner returns Block X / closes arena
~~~

A region can have many readers, yet **deallocation responsibility must be unambiguous**. If ownership transfers to a consumer, the producer must not return or free the resource before the consumer finishes.

### 3.3. Questions Missing From a Bare `process(data)` Signature

A bare **`process(data)`** signature fails to express lifecycle rules:

1. May the function retain `data` after returning?
2. Is `data` passed as a copy or a view sharing backing storage?
3. Does it grant write access or read-only access?
4. Does work finish synchronously or get enqueued asynchronously?
5. Does an exception automatically release `data`?
6. When the caller returns the buffer to a pool, are any borrowers still running?

DOP components should make these contracts explicit instead of leaving layers to guess.

## 4. On-Heap `ByteBuffer` and Direct `ByteBuffer` in Java 17

Java NIO offers two common allocation methods:

~~~java
ByteBuffer heapBuffer = ByteBuffer.allocate(4096);
ByteBuffer directBuffer = ByteBuffer.allocateDirect(4096);
~~~

With a heap buffer, the payload resides in a backing array on the Java heap. With a direct buffer, the payload is managed as direct/native memory by the runtime; the `ByteBuffer` wrapper object still exists as a Java reference.

### 4.1. Runnable Example

File **`HeapAndDirectDemo.java`**:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

public final class HeapAndDirectDemo {
    static void writeFloats(ByteBuffer buffer, float[] values) {
        int bytes = Math.multiplyExact(values.length, Float.BYTES);
        if (buffer.capacity() < bytes) {
            throw new IllegalArgumentException("Buffer capacity insufficient");
        }
        for (int i = 0; i < values.length; i++) {
            int byteOffset = Math.multiplyExact(i, Float.BYTES);
            buffer.putFloat(byteOffset, values[i]);
        }
    }

    static float sumFloats(ByteBuffer buffer, int count) {
        if (count < 0 ||
                Math.multiplyExact(count, Float.BYTES) > buffer.capacity()) {
            throw new IllegalArgumentException("Invalid element count");
        }
        float total = 0.0f;
        for (int i = 0; i < count; i++) {
            int byteOffset = Math.multiplyExact(i, Float.BYTES);
            total += buffer.getFloat(byteOffset);
        }
        return total;
    }

    public static void main(String[] args) {
        float[] source = {1.0f, 2.5f, 3.75f, 4.25f};
        int bytes = Math.multiplyExact(source.length, Float.BYTES);

        ByteBuffer heap = ByteBuffer.allocate(bytes)
            .order(ByteOrder.nativeOrder());
        ByteBuffer direct = ByteBuffer.allocateDirect(bytes)
            .order(ByteOrder.nativeOrder());

        writeFloats(heap, source);
        writeFloats(direct, source);

        if (heap.isDirect() || !direct.isDirect()) {
            throw new AssertionError("Incorrect buffer classification");
        }
        float heapSum = sumFloats(heap, source.length);
        float directSum = sumFloats(direct, source.length);
        if (Float.compare(heapSum, directSum) != 0) {
            throw new AssertionError("Results do not match");
        }

        System.out.println("Data: " + Arrays.toString(source));
        System.out.println("Sum: " + directSum);
    }
}
~~~

With JDK 17:

~~~text
javac HeapAndDirectDemo.java
java HeapAndDirectDemo
~~~

This snippet serves to **demonstrate and verify correctness**, not as a benchmark claiming direct buffers are always faster than heap buffers.

### 4.2. Byte Order Is Part of the Data Contract

When writing **`float`, `int`, `long`**, byte order affects the values read back. `ByteBuffer` defaults to **`BIG_ENDIAN`**; the example chooses **`ByteOrder.nativeOrder()`** to match the host machine's native endianness.

When writing files or exchanging data across systems, **`nativeOrder` is not a stable cross-platform storage format**. Specify `BIG_ENDIAN` or `LITTLE_ENDIAN`, schema version, and field widths explicitly in the contract.

### 4.3. Byte Offsets Differ From Element Indices

For 4-byte `float32` values:

\[
\operatorname{offset}(i)=i\times4.
\]

**`putFloat(int index, float value)`** takes a byte index, not a float element index. A common bug is calling **`putFloat(i, value)`** instead of **`putFloat(i * Float.BYTES, value)`**.

**`Math.multiplyExact`** in the example catches integer overflow when computing lengths/offsets. For very large buffers, you must also account for `ByteBuffer`'s **`int` capacity** limit.

### 4.4. `clear()` Does Not Wipe Data or Free Memory

A `ByteBuffer` tracks **position, limit, mark**. **`clear()`** resets cursor state to prepare for rewriting; it neither zeroes payload bytes nor frees native memory.

**`flip()`** sets the boundary for reading bytes written via relative puts. **`rewind()`** resets position/mark to re-read; it does not free memory either.

In the example, **`getFloat(offset)`** and **`putFloat(offset)`** are absolute operations independent of the current position.

### 4.5. Direct Buffer Reclamation in Java 17

**`ByteBuffer.allocateDirect`** provides no standard public **`close()`** in Java 17 letting the application decide the exact instant native memory is freed.

Backing memory is reclaimed by the runtime via mechanisms tied to reachability and buffer/view cleanup. **Do not rely on `System.gc()` or reflective calls to internal `Cleaner` classes** as a production lifecycle strategy: that is neither an explicit, stable, nor portable deallocation contract.

When deterministic deallocation timing is needed, consider an API with an **explicit scope/close**, such as FFM `Arena` on an appropriate JDK, or a native library with a documented release contract.

## 5. Views and Aliases: One Memory Region, Multiple Access Windows

`ByteBuffer` supports **`duplicate()`**, **`slice()`**, and **`asReadOnlyBuffer()`**:

~~~java
ByteBuffer owner = ByteBuffer.allocateDirect(16);
owner.putInt(0, 123);

ByteBuffer secondView = owner.duplicate();
ByteBuffer readOnly = owner.asReadOnlyBuffer();

secondView.putInt(0, 456);
System.out.println(owner.getInt(0));   // 456.
System.out.println(readOnly.getInt(0)); // 456.
~~~

### 5.1. `duplicate`/`slice` Do Not Copy Payload

**`duplicate()`** creates independent position/limit cursors while sharing backing bytes. **`slice()`** creates a view over a contiguous subrange of the original buffer, also sharing backing bytes.

Neither creates an independent **snapshot** or **new buffer**.

### 5.2. A Read-Only View Does Not Mean Immutable

**`asReadOnlyBuffer()`** blocks writes through that view, yet another owner handle can still mutate the data. The reader can observe those changes:

~~~text
Owner buffer     [A B C D]
                    |
               shared backing
                    |
Read-only view   [A B C D]
~~~

A **read-only API** restricts operations through a single reference; an **immutable snapshot** requires guaranteeing the source does not change during reading, or using an independent copy/version.

### 5.3. Views Extend Data Lifetimes

A slice pushed onto an async queue can keep the backing memory alive. Never assume memory has no remaining users merely because the function that created the buffer returned.

With an explicit-close API, closing the owner/scope too early invalidates active views. With a pool, returning a block early lets views read data from a different batch.

**Sound reasoning must account for every active borrower**, not just the initial reference.

## 6. FFM API: Structured Native Memory Lifecycles

The **Foreign Function & Memory (FFM) API** models memory segments and native interop. As of **JDK 22**, **`java.lang.foreign`** became finalized with types such as:

- **`Arena`**: manages the lifecycle of memory segments allocated from it.
- **`MemorySegment`**: describes a memory region and access scope.
- **`ValueLayout`**: describes how to read/write a data type at an offset.

JDK releases prior to JDK 22 had incubator/preview variants with differing packages, flags, and signatures. Do not try running JDK 22 code on JDK 17 assuming a module flag is enough.

### 6.1. Complete Java 22 Example

File **`FfmArenaDemo.java`**:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class FfmArenaDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment memory =
                arena.allocate(ValueLayout.JAVA_INT);

            memory.set(ValueLayout.JAVA_INT, 0L, 123);
            int answer = memory.get(ValueLayout.JAVA_INT, 0L);
            System.out.println("Value: " + answer);
        } // close arena: native memory allocated by arena becomes invalid.
    }
}
~~~

Compile and run with an appropriate **JDK 22**:

~~~text
javac FfmArenaDemo.java
java FfmArenaDemo
~~~

With the finalized API in JDK 22, this example does not require **`--enable-preview`** just to use those FFM types.

### 6.2. The `Arena` Owns Allocations

~~~text
Arena.ofConfined()   [OPEN]
     |
     +-- allocate --> Segment A
     +-- allocate --> Segment B
     |
     v
arena.close()        [CLOSED]
     |
     +-- A and B may no longer be accessed
~~~

In the example above, the **arena** owns native memory lifecycles. `MemorySegment` is not an independent per-view **`free`** command. Once the arena closes, segments allocated from it are no longer valid; FFM enforces scope and liveness checks on access.

### 6.3. Confined, Shared, and Automatic Arenas

- **`Arena.ofConfined()`:** designed for access confined to the owning thread, ideal for single-threaded synchronous processing.
- **`Arena.ofShared()`:** accessible across multiple threads, though concurrent writes to the same offset are **not automatically safe or atomic**.
- **`Arena.ofAuto()`:** automatically managed lifecycle; does not offer the same explicit `close` control as a closeable arena.

A confined arena's segment must not be handed off to another worker and used as if thread confinement did not apply.

With a shared arena, wait for all workers to finish before closing, and ensure disjoint write regions or proper synchronization.

### 6.4. `MemorySegment` Is Not Necessarily Off-Heap

FFM can also wrap Java-managed memory, such as via APIs creating segments over arrays. The type name **`MemorySegment`** alone does not prove native backing.

In **`arena.allocate(ValueLayout.JAVA_INT)`**, the arena allocates native memory; inspect the creation API to know what kind of memory backs a segment.

### 6.5. `close()` Does Not Replace I/O Protocols

**`arena.close()`** ends memory access rights. It does not automatically:

- Commit a database transaction.
- Flush/sync file data per durability rules.
- Wait for a GPU, NIC, or async native library to finish touching an address.

If a receiver keeps a segment after a call returns, the owner must wait for a valid **completion signal** before closing or transfer ownership properly.

## 7. JNI and Native `malloc`/`free`

A native library might allocate memory in C:

~~~c
#include <stdint.h>
#include <stdlib.h>

uint8_t *allocate_bytes(size_t size) {
    return (uint8_t *)malloc(size);
}

void release_bytes(uint8_t *ptr) {
    free(ptr);
}
~~~

This is a **C-side illustration**, not a complete JNI binding. If Java calls these functions, the binding must explicitly specify address passing, sizes, allocation failures, and release authority.

### 7.1. Who Calls `free`?

A bare native pointer carries no ownership metadata. Specify:

1. Does the native library **transfer ownership** to the caller or merely lend a pointer?
2. If release is required, **which function** frees it?
3. May release be called more than once?
4. May the caller retain the pointer after the function returns?
5. May multiple threads access it?
6. Which allocator, alignment, and ABI does the buffer follow?

Never call **`free`** arbitrarily on memory allocated by a different API or merely borrowed from a library.

### 7.2. Dangerous Bug Classes

| Bug | Description |
|---|---|
| **Memory leak** | Allocated but never freed |
| **Double free** | Freeing the same region twice |
| **Use-after-free** | Accessing an address after the region was freed |
| **Out-of-bounds** | Reading/writing past allocated bounds |
| **Mismatched allocator** | Freeing with an API incompatible with the allocator |
| **Dangling view** | View/handle persists after backing memory is no longer valid |

Native bugs can cause crashes, data corruption, or security vulnerabilities; the JVM cannot guard every raw pointer access the way it bounds-checks Java arrays.

### 7.3. RAII and `try-with-resources`

In C++, **RAII** ties resource lifetimes to owner objects, releasing via destructors/smart pointers. In Java, **`AutoCloseable` + `try-with-resources`** provides structured cleanup when an API exposes explicit `close`.

While not identical mechanisms, both serve the same goal: **an explicit owner and a guaranteed release path even when exceptions occur**.

## 8. Memory-Mapped Files

**`FileChannel.map(...)`** in Java 17 creates a **`MappedByteBuffer`** representing a file region mapped through OS facilities.

~~~text
File on disk
       |
       v
OS memory mapping / page cache
       |
       v
Java MappedByteBuffer view
~~~

Memory mapping can suit large file datasets, particularly for regional or random access. However:

- Page faults can occur when pages are not yet resident.
- Mappings are OS-related resources, not Java heap arrays.
- **`FileChannel.close()` does not immediately unmap `MappedByteBuffer`** in Java 17.
- `MappedByteBuffer` has no standard public **`unmap()`/`close()`** in Java 17 for immediate application-driven unmapping.

### 8.1. `force()` Does Not Create a Transaction

**`MappedByteBuffer.force()`** requests that modifications to the mapping be written to the storage device per the API contract and mapped range.

However, `force()` does not automatically make multi-record updates **atomic** or preserve cross-region consistency across crashes. Applications still need format design, versioning, and commit protocols.

### 8.2. A Large Mapping Does Not Mean Everything Is in RAM

Reserving a large virtual address space does not mean all pages are resident in RAM. Conversely, touching mapped regions can raise resident pages and page cache usage.

Thus, comparing **mapping size**, **RSS**, and **Java heap used** requires understanding each metric rather than adding them into one naive sum.

### 8.3. When Is Mapping Worth Testing?

- Accessing scattered regions inside large files.
- Sharing file-backed data via OS-supported mechanisms.
- Avoiding certain intermediate I/O buffer copies.

For a small file read sequentially once, **`Files.readAllBytes`** or ordinary streaming I/O can be simpler and sufficient.

## 9. Arenas and Pools: Group-Level Lifecycle Management

### 9.1. Arena for a Processing Phase

A batch creates multiple temporary buffers that all expire together:

~~~text
Begin batch
     |
     +--> temp A
     +--> temp B
     +--> temp C
     |
     v
process/validate/publish
     |
     v
close arena once all borrowers are done
~~~

An arena expresses a clear reclamation boundary, yet forbids async workers from keeping segments past arena close. Closing the arena before async workers complete is premature.

### 9.2. Pool for Reused Buffers

A pool manages reusable blocks:

~~~text
Pool:
  Block 0 [available]
  Block 1 [leased to batch A]
  Block 2 [leased to batch B]
  Block 3 [available]
~~~

Pool contract:

1. **checkout:** issue a lease, mark block in use.
2. **use:** borrower accesses only within lease scope.
3. **return:** borrower relinquishes usage rights.
4. **reuse:** pool may hand block to another borrower.
5. **shutdown:** pool releases resources it owns.

### 9.3. Use-After-Return: An Especially Dangerous Bug

~~~text
Batch A checks out Block X
    |
    +--> creates slice X1 and sends to worker A
    |
    +--> returns X to pool too early
                    |
                    v
Batch B checks out X and writes new content
                    |
                    v
Worker A reads X1 and sees Batch B's data
~~~

The block may not have been **`free`**d, yet the lease lifecycle was violated. This is **use-after-return**; data gets silently overwritten.

Protections:

- Never let views escape the lease scope without separate ownership.
- Wait for all tasks using views to complete before returning.
- Use reference counting or lease protocols when sharing is needed.
- Use **(index, generation)** handles to detect reused slots.
- Copy whenever a receiver must retain data longer than the source.

### 9.4. Pools Are Not Free

A pool can retain hundreds of MiB after load subsides. Without limits, peak memory or waiting leases can grow unchecked.

Pool design needs **max blocks, max bytes, lease timeouts, exhaustion policy, idle block reclamation, and active-borrower metrics**. For small, infrequent data, normal heap allocation can outperform a complex pool.

## 10. Memory Management Selection Guide

| Workload | Option worth testing | Benefits | Costs/risks |
|---|---|---|---|
| Small data, pure Java | **`byte[]`/`int[]`** | Simple, GC and bounds checks | Heap/GC pressure at large scale |
| I/O with reused large buffers | **Direct `ByteBuffer` + bounded pool** | Can avoid certain copy paths | Non-immediate cleanup, lease and native budgets |
| Many native buffers sharing request lifetime | **FFM `Arena`** on suitable JDK | Explicit close | Must guard scope and thread access |
| C/C++ library allocating resources | Native binding/release contract | Matches target API | Double-free, use-after-free, ABI |
| Large file accessed regionally | Memory mapping | Leverages OS page management | Page faults, mapping lifetime, crash safety |
| Many same-sized buffers reused constantly | Pool | Amortizes allocation | Retained memory, stale views, contention |
| Many numbers scanned by column | Primitive arrays/SoA, on-heap or off-heap | Locality, avoids wrappers | Keeping columns and ID mappings aligned |

Note: **SoA and off-heap are orthogonal axes.** You can use **`float[]` on the heap** in SoA layout and still gain contiguous sequential access. Conversely, a native region can exhibit terrible locality if data is linked scatteredly or accessed randomly.

## 11. Size, Capacity, Reserved, Committed, and RSS

When stating "how much memory is used," specify the metric:

- **Logical size:** valid data bytes the application actively uses.
- **Capacity:** byte space the buffer can hold before reallocation.
- **Reserved virtual memory:** reserved address space; not equivalent to physical RAM.
- **Committed memory:** memory committed by JVM/OS per allocation mechanisms.
- **RSS (Resident Set Size):** physical memory resident for the process as reported by the OS.

Example:

~~~text
Direct buffer capacity = 128 MiB
Valid payload          =  35 MiB
Java heap used         = 256 MiB
Process RSS            = depends on heap/native/stacks/code/mappings/OS
~~~

You cannot just add 128 + 256 and claim that is exact RSS. Mappings may have untouched pages; native regions carry overhead; the JVM uses other regions; and pages may be shared depending on the platform.

### 11.1. `-Xmx` Does Not Cap Total Native Memory

**`-Xmx`** caps the Java heap per JVM configuration—it does not cap total process RSS.

One HotSpot option for bounding direct-buffer memory:

~~~text
-XX:MaxDirectMemorySize=512m
~~~

This is a **JVM-specific option**; it does not impose a global ceiling across JNI, FFM, thread stacks, or memory mappings.

Hence a process can exceed container memory limits even while heap used stays well below `-Xmx`.

### 11.2. Do Not Confuse Storage Size With Bytes Read

A 1 GiB off-heap region does not force the CPU to read all 1 GiB on every pass. Access patterns determine which cache lines load. Conversely, a smaller object structure full of pointers can cause heavy cache misses.

**Memory footprint**, **memory bandwidth**, and **access latency** must be analyzed separately.

## 12. Observing Direct Buffers With `BufferPoolMXBean`

Java provides **`BufferPoolMXBean`** to inspect runtime-tracked buffer pools, such as direct or mapped pools on supported runtimes.

Java 17 example:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public final class BufferPoolsDemo {
    public static void main(String[] args) {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(
                    BufferPoolMXBean.class)) {
            System.out.println(
                pool.getName()
                + ": count=" + pool.getCount()
                + ", capacity=" + pool.getTotalCapacity()
                + ", used=" + pool.getMemoryUsed()
            );
        }
    }
}
~~~

- **`getCount()`:** buffer count as tracked by the runtime pool.
- **`getTotalCapacity()`:** total capacity in the pool.
- **`getMemoryUsed()`:** estimated memory used by the pool; not guaranteed equal to capacity.

These metrics **do not cover every `malloc` from native libraries**. Never use them as a total measure of all off-heap allocations.

### 12.1. Why Direct Capacity May Fail to Drop

Common reasons:

- Queues hold views or `ByteBuffer`s longer than expected.
- Pools retain blocks for reuse.
- GC/cleanup has not run yet.
- Async tasks have not completed.
- Another service holds a cache or reference.

Never invoke **`System.gc()`** as a periodic memory-freeing strategy. Fix lifetimes, limit concurrent buffers, and track reference holders first.

## 13. Native Memory Tracking and Other Diagnostic Tools

### 13.1. Native Memory Tracking (HotSpot)

Some HotSpot builds support **Native Memory Tracking (NMT)**. Example launch and inspection:

~~~text
java -XX:NativeMemoryTracking=summary ...
jcmd <pid> VM.native_memory summary
~~~

NMT incurs overhead and requires appropriate permissions and tools to run **`jcmd`**. It tracks JVM-accounted allocation categories and **may not track all `malloc` calls inside independent native libraries**. Never equate NMT reserved/committed numbers with RSS.

### 13.2. Java Flight Recorder and Profilers

**Java Flight Recorder (JFR)** and profilers help identify Java allocations, GC pauses, CPU hot paths, and runtime events. A heap allocation profile does not prove all native memory is accounted for.

If JNI/native libraries own large regions, collect library-specific metrics or use native memory profilers.

### 13.3. Operating System and Containers

Monitor:

- Process RSS / working set.
- Container / cgroup memory limits.
- Thread counts and thread stacks.
- Mappings, page faults, and I/O where relevant.
- Native memory growth relative to active batches/leases.

An application can be killed by the OOM killer even when the heap is not full, because total process/container memory breached its limit.

### 13.4. Investigating a Suspected Native Leak

1. Check if heap used **after GC** climbs steadily.
2. Check **direct/mapped buffer count, capacity, and `memoryUsed`**.
3. Compare JVM/NMT memory against RSS, distinguishing reserved from committed.
4. Count incomplete batches, held leases, and queue backlogs.
5. Audit allocation sites, release paths, and still-reachable slices.
6. Check whether pools retain peak capacity after traffic drops.
7. Hunt native library allocations if JVM metrics leave the growth unexplained.
8. Only then tune GC, pools, direct-memory limits, or layouts.

Stable heap alongside rising RSS is **insufficient proof** that GC is broken; nor is it proof of a native leak if memory mappings or pools intentionally hold capacity by design.

## 14. When Does Off-Heap Truly Pay Off?

### 14.1. Allocation Cost

Allocating an ordinary **`byte[]`** is simple and heavily optimized by the JVM. Continuously allocating small direct buffers can incur native setup and tracking overhead.

For many small buffers, **one large region + slice/offset allocation** or pooling can cut allocation calls, while increasing ownership responsibilities.

### 14.2. Locality and Caching

A Java primitive array already holds uniform, contiguous data. Moving it off-heap **does not automatically improve** locality if read/write patterns stay identical.

If a system currently uses a scattered object graph, moving to contiguous AoS or columnar SoA can deliver gains **even before choosing heap vs. off-heap**.

### 14.3. I/O and Native Interop

Direct buffers or native segments can help certain I/O APIs skip copying from the Java heap into native-accessible regions.

Still, **zero-copy** must be defined along the data path: which boundary copy is skipped, vs. whether the entire pipeline is copy-free? The OS, drivers, serialization, or hardware may still copy.

### 14.4. Deterministic Lifetimes

When a batch creates many temporary regions that all expire together after a phase, a **closeable arena** makes the contract clearer than waiting for GC/cleanup.

In return, if views live long-term, timely closing forces strict tracking of every borrower. Safety comes not from native addresses, but from **controlled usage scopes**.

### 14.5. Layout Conversion Costs

If every call requires:

~~~text
Java objects -> copy to native SoA -> native processing
             -> copy back to Java objects -> release
~~~

total copy and allocation cost may exceed kernel gains. Measure the **entire cycle**, not just compute time on pre-staged bytes.

## 15. SoA, ECS, Batching, and SIMD: Data Problem First, Address Second

### 15.1. AoS and SoA

In **Array of Structures (AoS)**:

~~~text
[id0 | x0 | y0 | vx0 | vy0 | name0]
[id1 | x1 | y1 | vx1 | vy1 | name1]
[id2 | x2 | y2 | vx2 | vy2 | name2]
~~~

In **Structure of Arrays (SoA)**:

~~~text
id[]  [id0 id1 id2 ...]
x[]   [x0  x1  x2  ...]
y[]   [y0  y1  y2  ...]
vx[]  [vx0 vx1 vx2 ...]
vy[]  [w0  w1  w2  ...]
~~~

`MovementSystem` needs only `x, y, vx, vy`. SoA lets it scan hot columns without loading unused name or metadata fields.

**These arrays can live on the heap or in native regions.** SoA is a layout choice; off-heap is a payload-management choice.

### 15.2. SoA Invariants

- Columns maintain identical logical length per contract.
- Index `i` across all related columns belongs to the **same entity**.
- Insert/delete/sort must update all columns in lockstep.
- **`entity ID → position`** mappings must update whenever elements move.

If a native buffer has contiguous columns yet misaligned IDs, data is **semantically corrupt** even without memory-access faults.

### 15.3. ECS and Chunk Ownership

In an Entity-Component-System (ECS):

~~~text
World
  |
  +--> Archetype Position + Velocity
  |        +--> Chunk 0: owned buffer A
  |        +--> Chunk 1: owned buffer B
  |
  +--> Archetype Position + Health
           +--> Chunk 2: owned buffer C
~~~

Chunks can serve as units of allocation and phase-based write rights. When entities change archetypes or chunks compact/reuse slots, old physical offsets can become invalid.

Use logical IDs, mappings, or generational handles; never retain stale native addresses long-term if data can relocate.

### 15.4. Batches as Units of Time and Resources

If a batch uses its own arena:

~~~text
Input batch B
    |
    v
Allocate owned segments
    |
    v
Validate -> transform -> publish
    |
    v
Workers/readers confirm completion
    |
    v
Close arena
~~~

Never close the arena at the end of the **task-submission function** while tasks run asynchronously. Release must tie to **actual completion**, not task creation.

### 15.5. Off-Heap Does Not Automatically Enable SIMD

SIMD requires suitable data types and operations, multi-lane-friendly layouts, and runtime support. A **heap `float[]`** can be JIT-vectorized; a native buffer holding scattered records may see no benefit.

When aiming for SIMD, measure layout impact, bytes touched, load/store costs, and memory bandwidth ceilings.

## 16. Concurrency: Memory Ownership Does Not Mean Thread Safety

### 16.1. Partitioning Write Rights by Region

~~~text
Buffer of N floats:
  [0 ........ B) [B ........ 2B) [2B .... N)
      Worker A        Worker B       Worker C
~~~

If each worker writes only its disjoint slice while read inputs remain stable, per-element locks can be avoided. Still, a reader scanning the whole buffer can see a **half-old, half-new** state without a barrier.

### 16.2. `ByteBuffer.duplicate` Is Not Thread-Safe

Two duplicates have separate positions/limits yet share the same payload. If two workers both write offset 0, `duplicate` does not prevent a data race. Partition write regions or synchronize.

### 16.3. Shared Arenas Do Not Make Operations Atomic

**`Arena.ofShared()`** permits multi-threaded access within API scope, yet does not replace locks, atomic operations, or disjoint write partitioning when the same variable is updated.

### 16.4. Double Buffering

When readers need a consistent version:

~~~text
Frame R:
  Reader reads buffer A
  Writer updates buffer B

After workers finish and data is published:
  New readers use buffer B

Reclaim A only after all old readers finish.
~~~

Swapping a reference alone does not solve all visibility/ownership details. Use publication and lifecycle mechanisms matching the concurrency model.

### 16.5. False Sharing and Memory Bandwidth

Two workers modifying distinct variables on the same cache line can suffer **false sharing**, even without a data race. Workers can also saturate RAM bandwidth so adding more threads stops improving throughput.

Pick chunk sizes, boundaries, and reduction strategies by measuring rather than padding everything blindly.

## 17. Lifecycle Bugs and How to Guard Against Them

### 17.1. Memory Leak

Allocating native blocks without releasing, or holding buffers/pools/views unexpectedly long.

**Protection:** explicit ownership, `try-with-resources`/`finally` when closeable, lease tracking, pool bounds, and retained-byte metrics.

### 17.2. Double Free

Two components both think they own a native region and both call free/release.

**Protection:** single owner responsible for release, explicit ownership transfer protocols, idempotent release only when guaranteed by the API.

### 17.3. Use-After-Free or Use-After-Close

A worker keeps a native address or segment after the owner freed/closed it.

**Protection:** prevent views from escaping scope, await completion, use lifetime-checked APIs like FFM where suitable.

### 17.4. Use-After-Return in Pools

A block returns to the pool and goes to another batch while the previous borrower still holds a view.

**Protection:** exclusive leases, reference counting if needed, generation/epoch checks, and never returning early.

### 17.5. Out-of-Bounds / Wrong Offset

Confusing element indices with byte offsets, or computing sizes without overflow checks.

**Protection:** specify stride, alignment, endianness, schema version, bounds checks, and use `Math.multiplyExact` for `int` byte calculations.

### 17.6. Retaining Tiny Slices Pins Huge Backing Regions

A cache needs only 64 bytes yet keeps a slice of a multi-hundred-MiB buffer. The huge backing region may stay alive.

**Protection:** copy the 64 bytes into a small independent buffer if its lifetime is longer; free/return the large buffer once borrowers finish.

### 17.7. Closing Native Memory Before Devices Finish

A library or device is performing async I/O against an address while the caller closes the arena.

**Protection:** release only after completion signals confirm all users have stopped.

### 17.8. Missing Cleanup on Exception Paths

A validation step throws, skipping release or publishing partial invalid output.

**Protection:** `try/finally` or `try-with-resources`, unpublished staging buffers, and explicit rollback/partial-success rules.

## 18. Measuring Performance and Correctness

A sound experiment isolates variables:

1. Baseline **`byte[]`**/heap `ByteBuffer` with identical data.
2. Direct `ByteBuffer`, identical transformation.
3. Direct `ByteBuffer` with pooling/reuse if workload spans many batches.
4. FFM `Arena` when explicit close/native interop is needed.
5. An on-heap SoA/chunk layout to test **layout gains independently** from off-heap.

### 18.1. Metrics to Report

| Category | Metrics |
|---|---|
| Throughput | Elements/s, bytes/s, batches/s |
| Latency | p50, p95, p99, batching wait time |
| Heap/GC | Live heap, allocation rate, GC pauses |
| Native | Direct pool count/capacity/used, native allocations if measurable |
| OS | RSS, container memory, page faults where relevant |
| CPU/cache | CPU time, cache misses, memory bandwidth |
| Lifecycle | Open leases, buffer hold durations, close/release failures |
| Correctness | Byte order, bounds, checksum/result equality, post-close errors |

### 18.2. Benchmark the Right Scope

If the real app must **copy data into a direct buffer and copy back out**, benchmarking only the native kernel is insufficient to prove a win.

Conversely, if a buffer is allocated once and reused thousands of times, including allocation inside every measured iteration misrepresents production.

For JVM, use warm-up, multiple iterations, representative data, and tools like JMH for microbenchmarks, alongside **end-to-end** tests in realistic environments.

### 18.3. Lifecycle Test Cases

- Empty, tiny, huge, and capacity-boundary buffers.
- First/last indices and offsets not divisible by stride.
- Two views sharing backing memory, mutating through one.
- Read-only views observing or not observing backing mutations.
- Borrower still running when owner attempts release.
- Exceptions mid-batch.
- Double-returning the same block; stale handles/generations.
- Multiple workers writing overlapping vs. disjoint regions.
- Accessing an arena after close.
- Unexpected file/mapping modifications and matching error handling.

Never treat "ran once without crashing" as proof against use-after-return or data races. Such bugs often appear only under heavy load and shifted scheduling.

## 19. Practical Design Process

1. **Specify data layout:** types, byte widths, stride, byte order, alignment, IDs, schema version.
2. **Identify the hot access path:** numeric scans, file reads, network I/O, or native exchange?
3. **Pick a simple baseline:** heap arrays or heap `ByteBuffer` when sufficient.
4. **Measure the bottleneck:** GC, memory bandwidth, copy cost, native interop, or I/O.
5. **Optimize layout first:** SoA, hot/cold separation, chunks, or batching.
6. **If off-heap is needed, pick the right API:** direct `ByteBuffer`, arena, mapping, or native library.
7. **Define ownership:** owner, borrower, writer, lease, close/return.
8. **Define concurrency:** write partitions, readers, barriers, completion, multi-threaded scopes.
9. **Design error cleanup:** `try-with-resources`/`finally`, timeouts, cancellation, shutdown.
10. **Set budgets:** heap, direct/native, pools, container limits, and headroom.
11. **Test boundaries:** overflow, stale views, aliases, leaks, double-release.
12. **Benchmark end-to-end:** latency, throughput, heap, RSS, direct pools, GC, and CPU.
13. **Monitor in production:** lease counts, buffer age, native growth, queue backlogs.
14. **Document conditions:** JDK/JVM, runtime, workload, measurements, and when to re-benchmark.

A change that only lowers **heap used** does not prove total resource usage dropped or lifecycle bugs were eliminated.

## 20. Common Misconceptions

### "Off-heap means GC is not involved"

False. Java wrappers can still be GC-managed; direct buffers also rely on object-lifetime-linked cleanup. Off-heap does not banish GC from the application.

### "`-Xmx` limits total process RAM"

False. `-Xmx` caps the Java heap; native allocations, stacks, and mappings can add huge memory on top.

### "`ByteBuffer.clear()` frees native memory"

False. It only updates the buffer's position/limit state.

### "In Java 17, just call `directBuffer.close()`"

False. Java 17 `ByteBuffer` has no standard public `close()` to immediately free direct backing storage.

### "`slice()` or `duplicate()` creates an independent copy"

False. They share backing bytes. Perform a real snapshot/copy for independent ownership.

### "A read-only view is an immutable snapshot"

False. Another writer can still mutate the backing memory, and the view reflects those changes.

### "FFM shared arena solves concurrency"

False. A shared arena does not make concurrent writes to the same offset atomic or allow closing before workers finish.

### "A memory address tells you who may free it"

False. An address carries no ownership, allocator, size, alignment, or lifetime information.

### "Off-heap is always zero-copy and always fast"

False. It may skip one specific copy while introducing setup, other copies, lifecycle management, and bandwidth costs.

### "Buffer pools cannot cause memory leaks"

False. Pools can retain peak RAM indefinitely or borrowers may fail to return blocks.

## 21. Practice Exercises

### Exercise 1. Classifying Memory

An application has **`byte[] payload`**, **`ByteBuffer.allocateDirect(64 * 1024)`**, and **`Arena.ofConfined().allocate(...)`**.

**Question:** Which payload lives on the Java heap? Which region supports explicit `close`?

**Hint:** `byte[]` lives on the heap; direct buffer uses native backing with runtime cleanup; confined arena supports explicit close.

### Exercise 2. Calculating Data Size

Two columns **`x`** and **`velocity`**, each with 2,000,000 `float32` values.

**Answer:** \(2\times2{,}000{,}000\times4=16{,}000{,}000\) bytes, about **16 MB**, excluding overhead.

### Exercise 3. Does `clear()` Wipe Data?

~~~java
ByteBuffer b = ByteBuffer.allocateDirect(1024);
b.putInt(0, 42);
b.clear();
~~~

**Answer:** No. `clear()` only resets position/limit; it neither zeroes bytes nor frees native backing memory.

### Exercise 4. Byte Order

A file stores `int32` in **little-endian**, while `ByteBuffer` uses its default order.

**Hint:** Default is `BIG_ENDIAN`; set **`ByteOrder.LITTLE_ENDIAN`** per schema before reading.

### Exercise 5. Slice Lifetimes

A function pushes a slice of a direct buffer onto an async queue and returns.

**Question:** Does returning from the function mean no users remain for that memory?

**Hint:** No. Workers reading from the queue may hold the view; backing memory must stay alive long enough.

### Exercise 6. Arenas and Workers

A segment from **`Arena.ofConfined()`** is passed to another worker after the owner exits `try-with-resources`.

**Question:** Which contracts are violated?

**Hint:** Confined scope restricts access to the owning thread; after close the segment is invalid. Choose an appropriate scope and wait for workers to finish before closing.

### Exercise 7. Choosing Arena vs. Pool

System A creates many temporary regions expiring together per request. System B repeatedly uses identically sized buffers all day.

**Hint:** Per-request arena for A; bounded pool with lease/return for B if measurements confirm reuse pays off.

### Exercise 8. Use-After-Return

Batch A returns a block to the pool while a worker still holds a slice; Batch B checks out the block and overwrites it.

**Hint:** This is use-after-return / stale view. Return only after all borrowers finish, or copy/retain with explicit control.

### Exercise 9. `-Xmx` and Direct Memory

A JVM runs with **`-Xmx512m`** and also allocates large native buffers.

**Question:** Is total process memory capped at 512 MiB?

**Answer:** No. `-Xmx` does not cap all native memory or RSS.

### Exercise 10. Investigating Rising RSS

Heap after GC is stable, yet RSS and direct pool capacity grow alongside stalled batches.

**Hint:** Inspect queues, views, leases, retained buffer counts, pool retention, direct pool metrics, and NMT/OS data.

### Exercise 11. Native Pointers and `free` Authority

A native library returns a pointer and size without documenting ownership.

**Question:** Should Java call `free` on that pointer itself?

**Answer:** Not without an explicit allocator/release contract. Confirm the owner and the proper release function first.

### Exercise 12. Duplicates and Concurrency

Two workers use two `ByteBuffer` duplicates of the same buffer and both write offset 0.

**Hint:** `duplicate` separates only position/limit, not backing memory. Partition write regions or synchronize.

### Exercise 13. Memory Mapping

`FileChannel.map` creates a `MappedByteBuffer`; the app calls `channel.close()`.

**Question:** Is the mapping guaranteed to unmap immediately?

**Answer:** No. Closing `FileChannel` is not equivalent to explicitly unmapping `MappedByteBuffer` in Java 17.

### Exercise 14. ECS and Stale Handles

An entity switches archetypes, the old chunk is reused, and a system retains an offset into the old component.

**Hint:** It may read wrong data or invalid memory; use IDs/generations and maintain mappings instead of holding stale physical offsets long-term.

### Exercise 15. Is Zero-Copy Real?

A pipeline copies `byte[]` into a direct `ByteBuffer`, deserializes to Java objects, and re-serializes on response.

**Hint:** You cannot call the whole pipeline zero-copy. Trace the data path and specify exactly which copy, if any, was avoided.

### Exercise 16. When Not to Use Off-Heap

An endpoint processes a few hundred bytes per request; most latency is spent waiting on the database.

**Hint:** No justification to switch to native memory. Simple `byte[]` is usually sensible; optimize the measured bottleneck.

### Exercise 17. Fair Performance Measurement

A team reports "30% lower heap" after switching to direct buffers.

**Question:** What else must be measured?

**Hint:** RSS, native allocations, direct pools, GC pauses, latency, throughput, peak memory, copy counts, lease retention, and errors under heavy load.

### Exercise 18. Snapshots When Multiple Workers Write

`MovementSystem` writes `Position` by chunk in a native buffer; `Renderer` reads the whole set concurrently.

**Hint:** Disjoint worker writes alone do not create a consistent snapshot. Use a barrier or double buffering, publish only after the entire phase finishes, and release only after readers finish.

## Summary

**On-heap** and **off-heap** differ primarily in **allocation mechanism, lifecycle, and deallocation responsibility**, not merely where bytes sit. Java arrays are managed by GC; direct `ByteBuffer` has native backing without a standard public `close` in JDK 17; FFM `Arena` on suitable JDKs reclaims native memory via explicit scopes; JNI, memory mapping, and pools follow their own protocols.

**The owner must define who allocates, who reads/writes, which views remain alive, when all borrowers finish, and who releases.** Native buffers do not automatically provide thread safety, snapshots, transactions, or file durability. Closing prematurely causes use-after-free/use-after-return, while forgetting release causes leaks and rising RSS even while heap stays flat.

In **DATA_ORIENTED_PROGRAMMING**, start with data contracts and access patterns. Optimize SoA/ECS/chunks, batching, or SIMD where beneficial, and only then choose heap, direct buffers, arenas, or native interop to fit actual needs. **Keep deallocation responsibility verifiable, measure both heap and native/RSS, and retain optimizations only when end-to-end performance improves without compromising correctness.**
