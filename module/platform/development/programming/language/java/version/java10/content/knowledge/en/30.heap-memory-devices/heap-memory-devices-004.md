# Distinguishing the Object Heap from Off-Heap Memory When Placing the Java Heap on a Memory Device (Java 10+)

## 1. Core question: does a Java heap on another device become "off-heap"?

**No.** In HotSpot, the **Java object heap** is defined by its **memory management role**: the place holding most Java objects managed by the JVM's garbage collector (GC). Moving the **physical location of that heap** to another type of memory device does not convert it into "off-heap" memory.

That is the key to understanding **JEP 316 — Heap Allocation on Alternative Memory Devices**, implemented in **Java 10**. With the HotSpot option `-XX:AllocateHeapAt=<path>`, the JVM can use memory mapping to place the **Java object heap** on a memory device exposed by the operating system through a filesystem, such as an **NV-DIMM** region supporting memory-style access.

That does **not** mean:

- every JVM memory region moves to that device together;
- Java objects become raw bytes manually freed by the developer;
- the garbage collector is bypassed;
- `new` automatically allocates off-heap in the sense of `ByteBuffer.allocateDirect`;
- object data can be directly recovered after a restart like a database;
- `-Xmx` stops limiting the object heap.

Conversely, **off-heap memory** (*off-heap* in application architecture terms) generally refers to byte/native allocations **outside the Java object heap**, such as the backing contents of direct NIO buffers, memory allocated via the Foreign Function & Memory API, or file-mapped regions. This is a **different classification axis** from "DRAM vs. alternative memory device".

### Lesson objectives

After this lesson, you will be able to:

1. Distinguish **Java object heap**, **JVM non-heap memory**, **native/off-heap memory**, and **memory-mapped files**.
2. Explain accurately that JEP 316 changes **where the object heap is placed** while preserving GC and `-Xmx`.
3. Know which parts of the JVM **remain outside the object heap**, such as metaspace, code cache, and thread stacks.
4. Analyze the differences among `byte[]`, `ByteBuffer.allocate`, `ByteBuffer.allocateDirect`, and `MappedByteBuffer`.
5. Avoid confusing `MemoryMXBean.getNonHeapMemoryUsage()` with **all native memory**.
6. Use `BufferPoolMXBean`, `jcmd VM.native_memory`, GC logs, and RSS/container metrics for diagnosis.
7. Understand lifecycle, reclamation, quotas, OOME errors, and limits of using off-heap memory.
8. Run a Java 17+ example using standard APIs without needing real NV-DIMM hardware.
9. Avoid deprecated APIs or outdated tricks per the Special Note; use only still-current mechanisms.

## 2. Two classification axes that must be kept separate

### Axis A: **Who manages the memory region and by what mechanism?**

- **Java object heap (GC-managed):** The JVM allocates objects and frees unreachable objects according to the GC algorithm.
- **JVM non-heap memory:** Regions needed for VM execution that are not the object heap, typically **metaspace/class metadata** and **code cache/JIT-compiled code**.
- **Off-heap/native memory:** Regions allocated outside the Java object heap, such as data backing direct buffers or allocations managed by native libraries.
- **Mapped file memory:** Virtual address regions mapping files; residency and file-sync rules follow OS/file-mapping semantics.

### Axis B: **Where is the physical data placed?**

- Regular DRAM.
- An **alternative memory device** with the semantics needed to act as memory.
- A file-mapped region via a special filesystem, such as a device with **DAX** (*direct access*) when supported.
- Pages distributed/swapped/mapped by the OS according to system policy.

**JEP 316 primarily changes Axis B for the Java object heap**, without redefining Axis A. A `Customer` object created with `new Customer(...)` remains a **GC-managed Java object**, even when the physical pages backing the heap are mapped to an alternative memory device.

### Conceptual diagram

```text
                      A HotSpot JVM process
+--------------------------------------------------------------+
| Java object heap                                             |
|   new Order(...)  /  new byte[...]  /  String / wrapper...   |
|   Tracked and reclaimed by GC                                |
|   Can be placed on alternative memory device (JEP 316)       |
+--------------------------------------------------------------+
| JVM non-heap structures                                      |
|   class metadata / metaspace, code heap, runtime metadata    |
|   Do NOT automatically move to device via AllocateHeapAt     |
+--------------------------------------------------------------+
| Native and other process memory                              |
|   native stacks, JNI/native allocations, direct-buffer data  |
|   mapped files, allocator overhead, VM internal data         |
|   Do NOT automatically belong to Java object heap            |
+--------------------------------------------------------------+
                Linux/OS virtual memory mappings
                  DRAM / file backing / device
```

The diagram only separates **roles** and does not represent every internal mapping accurately. Metrics from Native Memory Tracking, OS process memory, and the Java Management API **do not necessarily share the same boundaries or add up directly**.

## 3. What is the Java object heap?

The Java object heap is the region serving **Java object allocations** and managed by the JVM/GC. Typical related examples:

```java
record Item(String name, int quantity) {}

Item item = new Item("pen", 3);
byte[] bytes = new byte[1024];
String text = "Java";
```

This is an **illustrative snippet**, not a standalone program. The corresponding Java objects are managed under Java heap semantics. The JVM may apply escape analysis, scalar replacement, or other optimizations so an object is not physically allocated the way one might imagine; that does not change Java reference semantics into raw off-heap pointers.

### 3.1. Management characteristics

- Objects are accessed through **Java references**, not native addresses that ordinary Java code increments/decrements manually.
- **GC** identifies the reachable object graph and reuses space from objects no longer needed.
- GC may **move or compact** objects, depending on collector and phase.
- There is no standard API requiring developers to call `free(Object)` to release Java objects.
- **Heap limits** relate to `-Xmx`/`-XX:MaxHeapSize`; heap size does not include all native costs of the process.

### 3.2. What does `-Xmx` limit?

```bash
java -Xms64m -Xmx512m MyApplication
```

`MyApplication` here is an **illustrative** main class name. Meaning:

- `-Xms64m`: specifies the initial/minimum heap size per the launcher contract.
- `-Xmx512m`: sets the maximum limit of the **Java object heap** at around 512 MiB.
- **Metaspace, code cache, native stacks, and direct-buffer contents** do not consume from the `-Xmx` limit.

Do not conclude "`-Xmx512m` means process RSS cannot exceed 512 MiB". A JVM process has many other memory regions, mappings, and overhead.

### 3.3. When placing the object heap on another device

With `-XX:AllocateHeapAt`, `-Xmx` and conventional GC flags **continue to apply** to the object heap. The collector still determines live/dead objects and uses heap regions just like a regular Java heap; changing where backing memory resides **does not grant Java classes raw memory access**.

If GC reports `java.lang.OutOfMemoryError: Java heap space`, increasing **native direct memory** should not be viewed as a direct fix, because the two regions have separate limits and management mechanisms.

## 4. JEP 316 (Java 10): object heap on an alternative memory device

### 4.1. Purpose and mechanism

**JEP 316 — Heap Allocation on Alternative Memory Devices** gives HotSpot the ability to allocate the **Java object heap** on a memory device chosen by the operator, such as an NV-DIMM when it meets the requirements of directly accessible memory.

The flag in current JDK launcher documentation still exists:

```text
-XX:AllocateHeapAt=<path>
```

It accepts a **filesystem path** that the JVM uses to create a memory mapping for the object heap on a suitable device. Some filesystems expose non-DRAM memory with **DAX** so memory mappings can access the device directly and avoid passing through the conventional page cache.

**Foundational requirement:** the memory device must provide DRAM-like semantics needed for the object heap, including *atomic operations* and appropriate memory access. This is **not** merely a matter of having a fast disk or a writable directory.

### 4.2. Is this option still supported?

**Oracle Java SE 27 — The java Command** documentation still describes `-XX:AllocateHeapAt=path`, its meaning of mapping the heap onto an alternative memory device, and emphasizes that structures such as code heap, metaspace, and thread stacks remain in DRAM.

Therefore, since the knowledge **still applies**, distinguish:

- **Current mechanism/flag:** launcher documentation still describes it.
- **Availability on a specific machine:** depends on OS, HotSpot build, filesystem, DAX/device, permissions, and deployment.
- **Practical utility:** requires benchmarking latency/bandwidth/GC on target hardware; do not assume it is better than DRAM by default.
- **Hardware product lifecycle:** do not teach JEP 316 by telling readers to buy an old NV-DIMM line if their infrastructure does not support it.

### 4.3. What remains in DRAM?

Launcher documentation states explicitly: when moving the **object heap** to an alternative device, remaining structures such as:

- **code heap / JIT code cache**;
- **metaspace / class metadata**;
- **thread stacks**;

remain in DRAM in the described model. There are also other native/VM regions. The flag **does not move the entire JVM process** onto the device.

This is the most common source of confusion: the word "heap" in `AllocateHeapAt` means the **Java object heap**, not a switch for "everything called a heap by native allocators".

### 4.4. Do not confuse an alternative heap with heap persistence

Even though **NV-DIMM is non-volatile technology**, HotSpot does not automatically turn Java objects into a persistent database:

- The object graph has headers, references, and GC structures tied to a running JVM session.
- Java references are not designed as durable addresses that can be arbitrarily restored after a restart.
- Heap memory mapping serves **runtime allocation**, not a transaction/serialization/consistency contract.
- A new JVM cannot by default "reattach" an old object heap as a valid Java heap.
- Handling crash recovery, transaction logs, persistence schemas, flush/ordering, and retention security are **separate problems**.

**Do not use `-XX:AllocateHeapAt` to replace a database, object serialization, or a dedicated persistent-memory data structure system.**

### 4.5. Do not test on a regular directory pretending it is NV-DIMM

Configuration syntax on already-prepared infrastructure:

```bash
java -Xms2g -Xmx2g -XX:AllocateHeapAt=/mnt/pmem \
     -XX:+UseG1GC com.example.Main
```

This is an **illustrative command**, valid only when `/mnt/pmem` is genuinely the mount point of a HotSpot- and OS-supported device/filesystem with sufficient capacity and permissions. Do not run the exact command on a learning machine with a regular disk and claim you tested NV-DIMM; nor create files/directories recklessly on a host in place of real hardware.

The `-Xms`, `-Xmx`, and `-XX:+UseG1GC` flags remain meaningful; **changing memory backing** does not eliminate GC.

### 4.6. What to check before deploying JEP 316

1. Is there genuinely suitable hardware/an alternative memory device?
2. Does the kernel/filesystem/DAX mode support the right memory mapping/atomic operation semantics?
3. Does the HotSpot JDK vendor/version/architecture support the flag on that OS?
4. Does the path genuinely point to the right mount, with sufficient capacity and permissions?
5. Are there container mount namespace/SELinux/AppArmor policies involved?
6. How much backing memory does the `-Xmx` heap need; is there enough headroom?
7. If the device has different bandwidth/latency from DRAM, how do GC pauses, allocation latency, and application throughput change?
8. Are there policies for cleanup, access control, and data security on the device after shutdown/crash?
9. Is there a clear fallback/rollout/rollback plan if the mapping is unavailable?
10. Do native structures remaining in DRAM have sufficient memory budget?

Do not write a benchmark concluding "NV-DIMM is always faster than DRAM" without running on real hardware. In many workloads, moving the object heap to slower memory can **worsen latency**.

## 5. What does "off-heap" actually encompass in Java?

The term **off-heap** is commonly used in application architecture to refer to memory **outside the Java object heap**. However, it is not a single region with a single allocator or garbage collector.

### 5.1. Comparison table of common regions

| Region / resource | Belongs to Java object heap? | Who manages it? | Prominent observation method |
| --- | --- | --- | --- |
| `new byte[SIZE]` | **Yes**, in Java semantics | JVM/GC | Heap MXBean, GC/heap dump |
| `new Order(...)`, `String` | **Yes**, in Java semantics | JVM/GC | Heap profiling, MemoryMXBean |
| `ByteBuffer.allocate(SIZE)` | **Non-direct**; usually backed by heap array | JVM/GC | `isDirect=false`, heap metrics |
| **Contents** of `ByteBuffer.allocateDirect(SIZE)` | Usually **outside object heap** | HotSpot native allocator; lifecycle tied to buffer/cleaner | `BufferPoolMXBean("direct")`, native metrics |
| Wrapper object of a **direct ByteBuffer** | **Yes**, it is a Java object | JVM/GC | Heap profiling |
| `FileChannel.map` / `MappedByteBuffer` | File mapping **outside object heap** | OS mapping; lifecycle tied to buffer/mapping | `BufferPoolMXBean("mapped")`, OS mapping |
| **Metaspace/class metadata** | **No** | VM/native memory allocator | Non-heap MXBean, NMT `Class` |
| **JIT code cache** | **No** | VM/native code cache | Non-heap/code-cache pool, NMT `Code` |
| **Java thread native stacks** | **No** | OS/JVM thread stacks | NMT `Thread`, OS thread count |
| **JNI/native library allocations** | **No** | Native code and its allocator | OS tools, native profiler, partial NMT |
| **FFM `Arena` / `MemorySegment`** (JDK 22+) | Native segment can be off-heap | Arena/lifetime scope per API | API scope, native/process metrics |
| Java object heap on **`AllocateHeapAt` device** | **Yes**, still the **Java heap** | JVM/GC | Heap MXBean, GC logs, OS mappings |

A **ByteBuffer wrapper object** and the **byte region it represents** can belong to **two different management regions**. This is the clearest example of why you should not label an entire object solely by where its backing content resides.

### 5.2. JVM "non-heap" differs from "all off-heap"

`ManagementFactory.getMemoryMXBean().getNonHeapMemoryUsage()` aggregates the **non-heap memory pools** exposed by the Java management API, such as regions related to class metadata and code cache.

**It is not** a sum of all of:

```text
direct buffers + JNI malloc + thread stacks + mmap + allocator overhead
```

There are native regions outside the MXBean non-heap pools. Therefore:

> "`nonHeapMXBean.used` is only 60 MiB, so total native/off-heap memory of the process is only 60 MiB"

is a **false** conclusion.

To pinpoint the source of growing resident memory, combine **multiple observation layers** instead of relying solely on `MemoryMXBean`.

## 6. `ByteBuffer.allocate` vs. `ByteBuffer.allocateDirect`

### 6.1. Non-direct buffers are usually based on a heap array

```java
byte[] bytes = new byte[1024];
ByteBuffer heapBuffer = ByteBuffer.wrap(bytes);
```

Both `byte[]` and the `ByteBuffer` wrapper are Java objects. `ByteBuffer.wrap` creates a non-direct buffer backed by the provided Java array.

```java
System.out.println(heapBuffer.isDirect()); // false
System.out.println(heapBuffer.hasArray());  // true
```

In this example, `hasArray()` is true because the buffer is backed by an accessible array. **Do not treat `hasArray()` as the absolute definition of "on heap" across all `ByteBuffer` variants**, as read-only buffers or subclasses may restrict backing array access.

### 6.2. Direct buffers use native backing memory

```java
ByteBuffer direct = ByteBuffer.allocateDirect(1024);
System.out.println(direct.isDirect()); // true
System.out.println(direct.hasArray()); // false on typical HotSpot
```

The `ByteBuffer` Javadoc explains that direct buffers can help native I/O avoid intermediate copies, though allocation/deallocation can be more expensive and the content memory **may reside outside the normal GC heap**, making the footprint less obvious in heap metrics.

**Key distinctions:**

- `direct` **is a Java object reference**; the wrapper object is managed by GC.
- The **byte data** behind the wrapper on HotSpot typically resides in native memory outside the Java heap.
- The JVM/cleaner can free backing memory when no longer in use, **but reclamation timing depends on lifecycle/GC**; do not assume immediate release when a local variable leaves scope.
- `-Xmx` is not a cap on total native memory; `-XX:MaxDirectMemorySize` has its own meaning for NIO direct-buffer allocations.

### 6.3. What does `-XX:MaxDirectMemorySize` limit?

```bash
java -Xmx256m -XX:MaxDirectMemorySize=64m MyApp
```

The `MaxDirectMemorySize` flag limits **HotSpot's NIO direct-buffer allocations governed by this option**, not the total native cost of the entire JVM.

Do not conclude that with `-Xmx256m` and `MaxDirectMemorySize=64m`, the process cannot exceed 320 MiB. Metaspace, code cache, stacks, native libraries, and many other mappings also consume memory.

### 6.4. Direct buffers are not automatically persistent memory

`ByteBuffer.allocateDirect` allocates a conventional native memory region; it does **not** mean:

- NV-DIMM is always used;
- bytes survive across restarts;
- transactions or fsync are performed;
- allocation comes from the device specified by `-XX:AllocateHeapAt`.

Likewise, enabling `AllocateHeapAt` does not automatically move direct-buffer allocations to the Java heap's device. The two options belong to **two separate allocation scopes**.

### 6.5. Ownership and lifecycle

A common bug when using direct buffers is retaining references to a buffer or view longer than intended. When that happens:

- backing native memory stays held;
- heap usage may appear quite low;
- process RSS keeps growing or hits native limits;
- the direct pool capacity grows even though heap GC does not look "full".

With direct buffers, bound the total number of buffers, reuse them where beneficial, and design a clear lifecycle. **Do not use `System.gc()` as a guaranteed direct-memory release mechanism**, and do not rely on `sun.misc.Unsafe` or internal cleaners without a stable contract in new application code.

## 7. File-backed mapping: `MappedByteBuffer` differs from the Java object heap

`FileChannel.map` creates a `MappedByteBuffer` representing a file region mapped into memory:

```java
// Illustration inside a method with FileChannel opened in the proper mode.
MappedByteBuffer mapped = channel.map(
        FileChannel.MapMode.READ_WRITE, 0, 4096);
mapped.put(0, (byte) 7);
mapped.force();
```

This **is not a standalone program**: `channel` must be declared/initialized and proper imports added. `MappedByteBuffer` is a type of **direct buffer**, but its backing resides in a **file mapping** rather than simply a direct allocation like `allocateDirect`.

### 7.1. Lifecycle and content modification

Current Javadoc states that the mapped region is tied to the lifetime of the mapped buffer, and the file may be modified/truncated while the mapping remains active. Accessing a truncated file region can trigger errors of unspecified timing/type; another thread modifying the file can affect contents being read.

Do not equate `mapped.force()` with "making every Java object on the heap persistent data". `force()` applies to **that file mapping** under the specific guarantees of the API and OS.

### 7.2. `MappedByteBuffer` is not `-XX:AllocateHeapAt`

Both mechanisms involve **memory mapping**, but their scopes differ:

| Aspect | `MappedByteBuffer` | `-XX:AllocateHeapAt` |
| --- | --- | --- |
| Who chooses the file/region? | Java code via `FileChannel.map` | JVM via startup flag |
| Mapped contents | Bytes of the mapped file | **The entire Java object heap** of the VM |
| Does GC manage content bytes as Java objects? | **No** | **Yes**: remains the object heap |
| Is there a `force` API for the region? | `MappedByteBuffer.force` | No API turning the object heap into a file database |
| Does it change the meaning of `new Object()`? | No | No; only changes the heap's backing location |
| Requires a special memory device? | Not necessarily | Requires platform/device meeting the flag's requirements |

Key takeaway: **"both use mmap" does not mean the two memory regions share the same ownership, persistence, or GC semantics**.

## 8. Metaspace, code heap, and thread stacks

### 8.1. Metaspace

Metaspace stores **class metadata** required for class loading and runtime execution. It is not where regular Java objects live, even though Java code can reference `Class<?>` objects representing classes at the API level.

- Metaspace resides outside the Java object heap.
- `-Xmx` does not directly cover all of metaspace.
- It can be managed/measured using **non-heap `MemoryPoolMXBean`s**, Native Memory Tracking, and related tools.
- `-XX:MaxMetaspaceSize` is a flag still documented by the JVM, though it should only be tuned when truly needed.

**Do not refer to "PermGen" as part of HotSpot's current memory design**: PermGen was replaced in Java 8 and does not align with the Special Note.

### 8.2. Code cache / code heap

The JIT compiler can generate **native machine code** and store it in code heaps/code cache. This is not a heap holding objects like `new byte[]`, despite having "heap" in the name.

**Do not confuse "code heap" with the Java object heap**, and do not expect `AllocateHeapAt` to automatically move JIT code to an alternative memory device.

### 8.3. Thread stacks

Each platform thread typically uses a native stack/thread resources managed by the OS/JVM. Java local references may live in stack frames, while the **referenced objects** retain Java heap allocation semantics unless optimized away otherwise.

`-Xss` relates to thread stack size configuration; it **does not cap all native memory** and does not mean every thread always commits the full `Xss` bytes in a simple additive sum.

For workloads with many platform threads, native stacks can contribute significantly to memory footprint; `AllocateHeapAt` does not automatically put them on the object heap's device.

## 9. Java heap, JVM non-heap, off-heap, and total process memory

### 9.1. Do not use `-Xmx` as a total RSS limit

A JVM can use:

```text
Java object heap committed
+ native code cache, class metadata, thread stacks
+ NIO direct buffers / mapped files
+ JNI/native library memory
+ garbage collector and compiler bookkeeping
+ C/C++ allocator overhead
+ other OS mappings and shared libraries
```

The list above is a **breakdown of contributors**, not an exact additive equation because different metrics can overlap and use different units (virtual/reserved/committed/resident).

**RSS** is the amount of resident pages charged to the process by the OS; **virtual memory size** includes non-resident mappings as well. **Heap used** is the object memory the JVM reports as in use, which differs from **heap committed**, and is even farther from total process memory footprint.

### 9.2. Container memory limits

Inside a Linux container, `memory.max` (cgroups v2) or the corresponding v1 controller can limit overall cgroup memory. A process can be **OOM-killed** by the kernel/container runtime even when the Java heap still has free space if total footprint nears the hard limit.

Hypothetical example:

```text
Container memory limit:      512 MiB
Java -Xmx:                  384 MiB
Native + stacks + metadata:  150 MiB
Total demand:                >512 MiB
```

These numbers only illustrate that `-Xmx` does not reserve headroom for native regions. Actual decisions must account for committed heap, direct/mapped buffers, native categories, OS page accounting, file cache, and specific runtime behavior.

**Do not advise** setting `-Xmx` to 100% of the container memory limit while ignoring other regions.

### 9.3. Does placing the Java object heap on another device eliminate native costs?

No. Under JEP 316, even if the object heap is placed on alternative memory, **metaspace, code heap, stacks, and native allocations** remain part of the process footprint. They may be allocated in DRAM per the documented JDK/OS model, yet OS measurements of "less RAM used" will not necessarily drop by exactly the heap size due to page mappings and infrastructure policies.

You must inspect **both memory device usage and DRAM/RSS/cgroup metrics**, not `MemoryMXBean` alone.

## 10. Using `MemoryMXBean` for Java heap and non-heap metrics

Management API in `java.management`:

```java
MemoryMXBean mx = ManagementFactory.getMemoryMXBean();

MemoryUsage heap = mx.getHeapMemoryUsage();
MemoryUsage nonHeap = mx.getNonHeapMemoryUsage();
```

This is illustrative code **inside a method**, requiring corresponding imports.

A `MemoryUsage` has four values:

- `init`: requested initial size; may be `-1` if undefined.
- `used`: capacity currently reported as used by the pools.
- `committed`: capacity committed/ready for use by the JVM in the API sense.
- `max`: available limit if known; may be `-1`.

### 10.1. `getHeapMemoryUsage()`

Reflects the JVM's Java heap pools for object allocations. When moving the object heap to another device via JEP 316, **semantics remain Java heap**, so continue using the **heap** metric group to monitor GC-managed objects.

It **does not** tell you which exact physical device backs each page; OS/device metrics must be added.

### 10.2. `getNonHeapMemoryUsage()`

Reflects the VM's **non-heap memory pools**. **Not synonymous with total native allocations**; direct buffers, JNI allocations, and thread stacks may not be fully accounted for in this figure.

This is a key distinction when troubleshooting:

> Heap used is stable, non-heap used is stable, yet RSS grows.

You cannot rule out a memory leak: investigate direct buffers, native libraries, mappings, and OS accounting.

### 10.3. Metrics are point-in-time

Memory usage changes due to GC, class loading, compilation, caching, and other threads. Do not write tests expecting `heap.used == 1048576` right after `new byte[1048576]`:

- object headers/alignment exist;
- background allocations occur;
- GC may run;
- the JVM may optimize allocations;
- committed size differs from used size.

Use **qualitative data and measured trends**, or assertions wide enough for the specific objective.

## 11. `BufferPoolMXBean` for NIO direct/mapped buffers

To observe NIO buffer pools, Java provides a standard API:

```java
List<BufferPoolMXBean> pools =
    ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class);
```

Metrics:

- `getName()`: typically `direct` and `mapped` on HotSpot;
- `getCount()`: estimated number of buffers in the pool;
- `getTotalCapacity()`: estimated total capacity of the buffers;
- `getMemoryUsed()`: estimated memory used by the VM, which **can differ from total capacity** due to alignment/allocator overhead or be `-1` if an estimate is unavailable.

**Warning:** `BufferPoolMXBean` does not measure every allocation made by JNI, native libraries, or the Foreign Memory API. It tracks pools exposed by the JVM through this interface.

### 11.1. Do not blindly add buffer pool stats to `MemoryMXBean.nonHeap`

The measurements come from **different measurement interfaces with different scopes**. Adding all figures as if they shared one reference frame can omit or double-count native components. `getMemoryUsed()` is also an estimate, not RSS.

### 11.2. Distinguish capacity from memory used

A direct buffer with `capacity=2 MiB` does not prove exact physical allocation of 2 MiB, due to alignment/memory allocator overhead and page residency. `BufferPoolMXBean` exposes two separate metrics to avoid conflating the two concepts.

Do not use `bufferPool.getTotalCapacity()` as an exact measure of resident DRAM.

## 12. Runnable Java 17+: heap-backed buffer and direct off-heap data

The example uses stable Java SE APIs and **does not require NV-DIMM/DAX**. It compares a `byte[]`-backed heap buffer with a direct buffer, while checking the presence of heap/non-heap MXBeans and the direct buffer pool.

**Save file `HeapAndOffHeap373.java`:**

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.nio.ByteBuffer;

public final class HeapAndOffHeap373 {
    public static void main(String[] args) {
        byte[] payload = new byte[1024 * 1024];
        ByteBuffer heapView = ByteBuffer.wrap(payload);
        ByteBuffer directView = ByteBuffer.allocateDirect(2 * 1024 * 1024);

        heapView.putInt(0, 17);
        directView.putInt(0, 42);

        System.out.println("heapViewDirect=" + heapView.isDirect());
        System.out.println("heapViewHasArray=" + heapView.hasArray());
        System.out.println("directViewDirect=" + directView.isDirect());
        System.out.println("directViewHasArray=" + directView.hasArray());
        System.out.println("heapValue=" + heapView.getInt(0));
        System.out.println("directValue=" + directView.getInt(0));
        System.out.println("heapPayloadMiB=" + (payload.length / (1024 * 1024)));
        System.out.println("directCapacityMiB=" + (directView.capacity() / (1024 * 1024)));

        MemoryMXBean bean = ManagementFactory.getMemoryMXBean();
        boolean heapUsageValid = bean.getHeapMemoryUsage().getUsed() >= 0
                && bean.getHeapMemoryUsage().getCommitted() >= 0;
        boolean nonHeapUsageValid = bean.getNonHeapMemoryUsage().getUsed() >= 0
                && bean.getNonHeapMemoryUsage().getCommitted() >= 0;
        System.out.println("heapMXBeanValid=" + heapUsageValid);
        System.out.println("nonHeapMXBeanValid=" + nonHeapUsageValid);

        boolean directPoolDetected = ManagementFactory
                .getPlatformMXBeans(BufferPoolMXBean.class).stream()
                .filter(pool -> pool.getName().equals("direct"))
                .anyMatch(pool -> pool.getTotalCapacity() >= directView.capacity());
        System.out.println("directPoolDetected=" + directPoolDetected);

        System.out.println("java17OrNewer=" + (Runtime.version().feature() >= 17));
    }
}
```

### 12.1. Compile

```bash
javac --release 17 -encoding UTF-8 HeapAndOffHeap373.java
```

### 12.2. Run with illustrative limits

```bash
java -Xms32m -Xmx128m -XX:MaxDirectMemorySize=16m HeapAndOffHeap373
```

**Exact stdout verified on OpenJDK 24.0.2:**

```text
heapViewDirect=false
heapViewHasArray=true
directViewDirect=true
directViewHasArray=false
heapValue=17
directValue=42
heapPayloadMiB=1
directCapacityMiB=2
heapMXBeanValid=true
nonHeapMXBeanValid=true
directPoolDetected=true
java17OrNewer=true
```

### 12.3. Interpretation

- `heapViewDirect=false`: the buffer backed by `payload` is **non-direct**, with contents held by a Java array.
- `heapViewHasArray=true`: in this example there is an accessible backing array.
- `directViewDirect=true`: `allocateDirect` allocates a direct buffer; on HotSpot, backing content is usually native memory.
- `directViewHasArray=false`: direct buffers do not expose a Java backing array via `array()`.
- `heapValue` and `directValue` show both buffer types support reading/writing numeric data.
- `heapPayloadMiB=1` and `directCapacityMiB=2` are **requested data sizes**, not measured heap used or RSS.
- `heapMXBeanValid`, `nonHeapMXBeanValid` only verify that the management API returns non-negative values, **not which exact physical device holds the 1 MiB and 2 MiB**.
- `directPoolDetected=true`: HotSpot JDK 24.0.2 exposes a pool named `direct` with capacity of at least 2 MiB. Pool names/sets can depend on implementation; do not require every Java VM to print true.
- `java17OrNewer=true` when running on a Java 17+ environment.

**Important:** do not take the demo's output to claim `AllocateHeapAt` was tested. It **was not enabled** and there is no real alternative device; the demo only verifies the difference between **heap-backed vs. direct buffers** and management categories.

### 12.4. Why not print "exact" heap used numbers?

Because `heap.used` and `nonHeap.used` vary with startup/JIT/class loading/GC, and object size includes more than just payload bytes. Using hardcoded figures in a lesson can mislead learners. For monitoring, inspect **actual metrics at runtime**, and do not equate `new byte[1 MiB]` with heap usage rising by exactly 1 MiB.

### 12.5. Practicing with `MaxDirectMemorySize`

You can study the effect of creating multiple direct buffers under a small direct-memory limit in a **controlled lab**. We do not instruct causing OOMs/killing production containers "just to see the error clearly"; first use `BufferPoolMXBean` and test under safe bounded memory.

If direct allocations exceed the applicable limit, HotSpot may throw `OutOfMemoryError` with a message related to `Direct buffer memory`. That is a **different type of pressure** from `Java heap space`; classify it before adjusting flags.

## 13. Native Memory Tracking and `jcmd`

HotSpot supports **Native Memory Tracking (NMT)** to show native memory usage categories of the VM.

Enable at **JVM startup**:

```bash
java -XX:NativeMemoryTracking=summary -Xmx512m com.example.Main
```

`com.example.Main` is an illustrative class; replace it with the actual main class. Once the JVM is running, from an appropriately privileged process:

```bash
jcmd <pid> VM.native_memory summary
```

`<pid>` is an illustrative PID. To see changes between two points in time:

```bash
jcmd <pid> VM.native_memory baseline
# Run a representative workload and measure after an interval.
jcmd <pid> VM.native_memory summary.diff
```

NMT breaks down categories such as Java Heap, Class, Thread, Code, GC, Compiler, Internal, etc., depending on the JDK.

### 13.1. Reserved, committed, and resident differ

- **Reserved virtual memory:** virtual address space set aside in advance; **does not necessarily have physical pages**.
- **Committed memory:** memory committed by the VM for use per its management mechanism; should not be equated by default with RSS.
- **Resident memory (RSS):** physical memory pages currently resident that the OS charges to the process.
- **Heap used:** object memory reported by the JVM as used, including objects not yet reclaimed by GC.

An NMT output saying `reserved=4 GiB` does not prove the OS has used 4 GiB of DRAM. Distinguish the units and measurement methods.

### 13.2. Limits of NMT

NMT **does not track every byte from every native library**. It tracks allocation paths instrumented by HotSpot/NMT at `summary` or `detail` level; memory managed by external libraries may not fully appear.

Additionally, NMT incurs CPU/memory/tracking overhead. Do not enable `detail` by default on every production JVM just for extra numbers. Enable it purposefully during investigations and pair with OS/native profilers when needed.

### 13.3. Choosing the right measurement tool for the question

| Question | Usually suitable tools |
| --- | --- |
| How much Java heap is used? | `MemoryMXBean.getHeapMemoryUsage()`, GC logs, `jcmd GC.heap_info` |
| What about VM non-heap pools? | `MemoryMXBean.getNonHeapMemoryUsage()`, `MemoryPoolMXBean` |
| Are direct/mapped NIO buffers growing? | `BufferPoolMXBean` |
| Where is native memory of HotSpot subsystems growing? | NMT `VM.native_memory summary/diff` |
| How much is the process actually resident? | OS process RSS/PSS, `/proc/<pid>/smaps` on Linux |
| Is the container hitting its memory limit? | cgroup `memory.current`/`memory.max`, runtime metrics |
| Is the alternative memory device actually used? | JVM startup/logs, OS mappings, device/DAX metrics |
| Is there an object leak in the Java heap? | Heap dump/JFR/profiler, GC roots |
| Is there a native/JNI leak? | Appropriate NMT, native profilers, and allocator tools |

**No single tool replaces all the others.**

## 14. Memory errors: classify before "increasing `-Xmx`"

### 14.1. `OutOfMemoryError: Java heap space`

This usually indicates the object heap is insufficient for the current object graph/allocation demand. Inspect heap size, GC, memory retention, allocations, and whether it is truly a leak or a workload spike.

`MaxDirectMemorySize` **does not** directly expand the Java heap. If `AllocateHeapAt` is used, the heap on the device still has `-Xmx` and GC, so diagnosing heap pressure remains semantically similar.

### 14.2. `OutOfMemoryError: Direct buffer memory`

This indicates NIO direct-buffer allocation ran out of resources or exceeded the direct memory limit. Investigation steps:

- count of direct buffers and total capacity;
- whether `ByteBuffer` references are retained too long;
- whether there are too many per-request direct allocations;
- whether pool reuse/lifecycle is appropriate;
- whether `MaxDirectMemorySize` reflects the workload;
- whether OS/container memory has enough headroom.

Do **not** blindly increase `-Xmx` just because Java heap usage is low; inspect direct/native memory.

### 14.3. `OutOfMemoryError: Metaspace`

May be caused by too many class metadata/classloaders, hot deployment/classloader retention, or a metaspace limit. Inspect classloader metrics, metaspace usage, class loading/unloading behavior, and whether the app creates excessive classloaders.

Do **not** confuse this with Java heap exhaustion, and do not claim a Metaspace error is fixed by increasing `MaxDirectMemorySize`.

### 14.4. Unable to create native thread

An `OutOfMemoryError` related to creating native threads can stem from OS thread/process limits, native stack memory, address space, or container constraints. It is **not necessarily** caused by a full Java object heap.

Use thread dumps, OS process limits, and native memory metrics. Do not automatically raise the heap if the cause is too many platform threads.

### 14.5. Kernel/container OOM kill

A container can be killed by the kernel when memory limits are breached, **without the JVM necessarily having time to throw a Java OOME or write a heap dump**. Investigate cgroup OOM counters, container exit reasons, kernel logs, and process memory trends.

Do not assume "no Java OOME" means there is no memory problem.

## 15. Memory lifecycle and access safety

### 15.1. Java heap: GC and reachability

Java objects are managed by GC. Once no longer reachable, an object **may** be reclaimed at a time chosen by the collector. You do not call `free` on Java objects.

A local reference leaving a block **is not** a guarantee that heap memory is immediately reclaimed. GC may keep heap committed for reuse and not immediately return RSS to the OS.

### 15.2. Direct buffer: wrapper vs. backing memory

A direct buffer has a Java wrapper and native backing content. Reclamation lifecycle is typically tied to buffer reachability/Cleaner and the JVM implementation, rather than a universal public `close()` method on every `ByteBuffer`.

Do not:

- rely on `finalize()` or `System.runFinalization()` (deprecated/removed in newer JDKs);
- call `sun.misc.Unsafe` or internal cleaners to force unmap/free without a stable contract;
- assume native content vanishes within the same millisecond the wrapper object is GC'd;
- retain references/views/slices too long while forgetting the backing allocation stays held.

**For new code**, prefer APIs with explicit lifecycle management when deterministic allocation/freeing is needed.

### 15.3. Java 22+: Foreign Function & Memory API has explicit lifetime

**JEP 454** standardized the **Foreign Function & Memory (FFM) API** in **JDK 22**. Where appropriate, `Arena` and `MemorySegment` enable allocating native memory with an explicit lifecycle scope:

```java
// JDK 22+ illustrative snippet, NOT part of the Java 17+ program above.
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment nativeBlock = arena.allocate(1024);
    // Access through appropriate MemorySegment APIs.
} // arena.close(): ends the lifetime of segments in the arena.
```

This is a current option for managing native memory regions with clear scope. However, **not every application needs to migrate from direct ByteBuffers to FFM**; the choice depends on I/O, JNI/native integration, performance, and lifecycle needs.

**Do not confuse** a native `MemorySegment` with the entire Java object heap, and **do not** use legacy `jdk.incubator.foreign` packages in new Java code: the standard API has been in `java.lang.foreign` since Java 22.

### 15.4. Alternative heap devices and sensitive data

Data on the Java object heap can contain tokens, keys, PII, or business data. If backing memory is a device with different data-retention characteristics from DRAM, operations teams must evaluate:

- filesystem/device access controls;
- clearing/cleaning up mappings and leftover files per policy;
- memory cleanup after crashes/restarts;
- integrity and potential data leakage on the device;
- encryption, isolation, and data retention requirements.

Do **not** assume GC reclamation or JVM exit means "securely wiping all bytes at the device layer". That is a data/OS/hardware security policy independent of Java GC semantics.

## 16. QA checklist for systems using multiple memory types

**Group A — Object heap**

- Identify `-Xms`, `-Xmx`, and the GC collector.
- Measure heap `used/committed/max` and old-gen/live set.
- Analyze heap dumps when retention/leaks are suspected.
- If using `AllocateHeapAt`, verify the exact memory device and GC throughput/latency.

**Group B — JVM non-heap**

- Inspect metaspace/class metadata and classloader behavior.
- Inspect code cache, JIT, and thread stacks.
- Check `-XX:MaxMetaspaceSize` only if genuinely needed.
- Remember that `MemoryMXBean.nonHeap` **is not total native memory**.

**Group C — Off-heap/native**

- Collect `BufferPoolMXBean` for direct/mapped buffers.
- Check `MaxDirectMemorySize` and long-lived buffer counts.
- Enable NMT purposefully to view native categories.
- Investigate JNI/native libs with suitable tools if NMT does not cover them.
- Inspect OS RSS/PSS and cgroup memory utilization.

**Group D — Alternative memory device**

- Confirm hardware/mount/DAX semantics and the exact JDK build.
- Place the heap only on supported devices, not simulated with an arbitrary directory.
- Verify mapping, permissions, capacity, and crash behavior.
- Benchmark on representative workloads, including allocations, GC pauses, and tail latency.
- Define cleanup/data-retention/security policies without assuming object persistence.

**Group E — Release/monitoring**

- Record JDK version, VM flags, container image digest, and OS/kernel version.
- Distinguish virtual/reserved/committed/resident metrics.
- Collect a baseline before changing configurations and compare after deployment.
- Do not compare "heap used" of one JVM session against "RSS" of another and conclude an off-heap leak.

## 17. Common misconceptions

**Misconception 1 — "Heap on NV-DIMM means objects are now off-heap."**  
False. `AllocateHeapAt` changes the backing location, but the data remains the GC-managed **Java object heap**.

**Misconception 2 — "Everything in the JVM moves to the device when using `AllocateHeapAt`."**  
False. Metaspace, code heap, thread stacks, and other native structures do not automatically move along.

**Misconception 3 — "NV-DIMM is non-volatile, so Java objects automatically recover after a crash."**  
False. JEP 316 does not turn the object graph into a persistent transactional store.

**Misconception 4 — "`-Xmx` limits total process memory."**  
False. It limits the Java object heap; native allocations, stacks, metaspace, and mappings still exist.

**Misconception 5 — "`MemoryMXBean.nonHeap` measures all off-heap memory."**  
False. It aggregates the JVM's **non-heap memory pools**, not all native allocations.

**Misconception 6 — "A direct ByteBuffer resides completely off-heap."**  
Inaccurate: the wrapper is a Java object, while backing content usually resides in native memory.

**Misconception 7 — "`MaxDirectMemorySize` caps all native memory."**  
False. It applies to the JVM's direct-buffer allocation scope, not JNI/mapped files/stacks.

**Misconception 8 — "`getHeapMemoryUsage().used` must increase by the exact byte count of a newly allocated array."**  
False. Object headers, GC, runtime background activity, and optimizations mean measurements are not that simple.

**Misconception 9 — "`ByteBuffer.hasArray() == false` proves all data is off-heap."**  
False. Read-only/access restrictions can also prevent backing array access; use `isDirect` to determine directness per the API.

**Misconception 10 — "Memory-mapping a file with `MappedByteBuffer` is the same as allocating the entire Java heap on a device."**  
False. One maps bytes of a single file; the other changes the backing of the JVM object heap.

**Misconception 11 — "Just setting `AllocateHeapAt=/tmp` benchmarks NVM."**  
False. An ordinary directory does not prove hardware/filesystem DAX semantics.

**Misconception 12 — "Once a Java object loses reachability, RSS drops immediately."**  
False. GC may keep the heap committed, and the OS has its own memory mapping/page residency mechanisms.

**Misconception 13 — "NMT tracks all native allocations of every library."**  
No. NMT primarily tracks allocations instrumented by HotSpot; additional tools are needed for JNI/native libs.

**Misconception 14 — "`finalize()` can be used to free direct memory promptly."**  
False and outdated. Finalization is no longer a sound lifecycle strategy for new applications.

**Misconception 15 — "PermGen is still the main non-heap area in HotSpot JDK 27."**  
False. Use the current metaspace concept.

**Misconception 16 — "Since the heap is on another device, GC no longer needs to run."**  
False. GC manages object reachability per Java heap semantics, regardless of backing device.

**Misconception 17 — "Without a Java `OutOfMemoryError`, the container cannot run out of memory."**  
False. A kernel/cgroup OOM kill can occur before the JVM prints an error.

**Misconception 18 — "Off-heap is always faster than on-heap."**  
False. Native allocations have overhead, access patterns, page faults, and CPU/GC trade-offs; benchmark on real workloads.

## 18. Self-check questions

**Question 1.** What does `-XX:AllocateHeapAt` do?  
**Answer:** Instructs HotSpot to use memory mapping to place the **Java object heap** on a specified alternative memory device when supported by the platform.

**Question 2.** Are Java objects on a JEP 316 heap still managed by GC?  
**Answer:** Yes. Changing backing memory does not change the object management mechanism.

**Question 3.** When the heap is placed on NV-DIMM, do code heap/metaspace/stacks automatically move to the device?  
**Answer:** No. Launcher documentation states these structures remain in DRAM under the supported model.

**Question 4.** Can JEP 316 be used as an object database that automatically recovers after a restart?  
**Answer:** No. There is no persistence/transaction/recovery contract for the Java object graph.

**Question 5.** What does `ByteBuffer.wrap(new byte[1024]).isDirect()` return?  
**Answer:** `false`, because it is a non-direct buffer backed by a heap array.

**Question 6.** What does `ByteBuffer.allocateDirect(1024).isDirect()` return?  
**Answer:** `true`. On HotSpot, backing bytes usually reside in native memory outside the normal Java heap.

**Question 7.** Why do direct buffers still incur Java heap usage?  
**Answer:** Because the Java wrapper/metadata object is still managed by GC, even though the backing content lies outside the object heap.

**Question 8.** Does `MemoryMXBean.getNonHeapMemoryUsage()` count every JNI allocation?  
**Answer:** No. It reports non-heap pools exposed through the Java management API.

**Question 9.** Which standard API shows the amount of direct/mapped buffers?  
**Answer:** `BufferPoolMXBean` via `ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)`.

**Question 10.** Does `BufferPoolMXBean.getMemoryUsed()` always equal `getTotalCapacity()`?  
**Answer:** No. Alignment/allocator overhead and implementation can cause them to differ; `memoryUsed` can also be `-1`.

**Question 11.** Does `-Xmx512m` cap process RSS at 512 MiB?  
**Answer:** No. Native stacks, metaspace, direct buffers, code cache, and other regions still consume memory.

**Question 12.** Does `-XX:MaxDirectMemorySize=64m` cap JNI `malloc` at 64 MiB?  
**Answer:** No. It is not a general native memory cap.

**Question 13.** Does calling `System.gc()` guarantee direct memory is freed immediately?  
**Answer:** No. Explicit GC should not be used as a lifecycle strategy.

**Question 14.** Which tool shows HotSpot native memory by category?  
**Answer:** Enable `-XX:NativeMemoryTracking=summary` and run `jcmd <pid> VM.native_memory summary`.

**Question 15.** Why does RSS grow when heap used is stable?  
**Answer:** Possibly due to direct/native buffers, stacks, class metadata, mappings, JNI, or OS accounting; more data is needed before jumping to conclusions.

**Question 16.** When upgrading JDK/OS/memory devices, should you assume `AllocateHeapAt` behaves identically?  
**Answer:** No. Re-verify support, mapping, and re-benchmark.

**Question 17.** Which explicit-lifecycle native memory management API was standardized in JDK 22?  
**Answer:** The Foreign Function & Memory API with `Arena` and `MemorySegment`.

**Question 18.** Why does the lesson's Java 17+ demo not prove NV-DIMM support?  
**Answer:** It only creates heap-backed and direct buffers; it neither enables `AllocateHeapAt` nor uses a real DAX device.

## 19. Takeaways

1. **"Java object heap" is an object/GC semantics concept**, not synonymous with "must reside only in DRAM".
2. **Java 10/JEP 316** lets HotSpot place the object heap on an alternative memory device with `-XX:AllocateHeapAt` when platform-supported; **the heap remains GC-managed**.
3. **Metaspace, code heap, and thread stacks** do not automatically move to the alternative device merely because the object heap moves.
4. **Native/off-heap memory** is a different set of concepts: direct buffers, mapped files, native libraries, stacks, and JVM regions outside the object heap.
5. **A direct `ByteBuffer` wrapper is a Java object**, while backing data may reside in native memory. `ByteBuffer.isDirect` indicates the direct property.
6. `-Xmx` governs the **object heap** limit, and `-XX:MaxDirectMemorySize` relates to direct-buffer allocations; **neither flag caps total RSS**.
7. `MemoryMXBean.getNonHeapMemoryUsage()` measures VM non-heap pools, **not total off-heap/native memory**.
8. Use `BufferPoolMXBean`, NMT, `jcmd`, and OS/cgroup metrics for **multi-region** memory diagnostics.
9. **Do not confuse DAX/mmap with automatic persistence of Java objects**; crash recovery and data retention are separate problems.
10. For new code, use supported standard APIs; **do not recommend PermGen, finalizers, internal Unsafe/cleaners, or the outdated incubator FFM API**.

## Still-applicable official documentation

- **OpenJDK JEP 316 — Heap Allocation on Alternative Memory Devices**, delivered in JDK 10: https://openjdk.org/jeps/316
- **Oracle Java SE 27 — The java Command**, options `-XX:AllocateHeapAt`, `-Xmx`, `MaxDirectMemorySize`, `NativeMemoryTracking`: https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html
- **Java SE 26 API — `ByteBuffer`**, direct and non-direct buffers: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html
- **Java SE 26 API — `MappedByteBuffer`**, mapping and `force`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/MappedByteBuffer.html
- **Java SE 26 API — `MemoryMXBean`**: https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html
- **Java SE 26 API — `BufferPoolMXBean`**: https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/BufferPoolMXBean.html
- **Java SE 26 API — `MemoryUsage`**, `used/committed/max`: https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryUsage.html
- **Oracle Java SE 27 — jcmd command**, `VM.native_memory` and GC diagnostics: https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html
- **OpenJDK JEP 454 — Foreign Function & Memory API**, finalized in JDK 22: https://openjdk.org/jeps/454
- **Oracle Java SE 26 — Foreign Function & Memory API**, `Arena` and `MemorySegment`: https://docs.oracle.com/en/java/javase/26/core/foreign-function-and-memory-api.html
