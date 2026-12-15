# JVM Regions That Remain Separately Allocated When Moving the Java Heap to Another Memory Device (Java 10+)

## 1. Core idea

Java 10 introduced **JEP 316 — Heap Allocation on Alternative Memory Devices**: allowing HotSpot to place the **Java object heap** on a non-DRAM memory device via memory mapping (`memory mapping`) to a suitable filesystem path, such as an NV-DIMM memory-class device supporting DRAM-equivalent semantics.

Configuration syntax:

```bash
java -XX:AllocateHeapAt=/mnt/pmem-javaheap -Xms256m -Xmx512m -jar app.jar
```

This is an **illustrative command on HotSpot/Linux configured with a compatible mount and device**, not a command meant to run on an ordinary laptop; `/mnt/pmem-javaheap` is an example of a suitable mount point, **not** every disk directory meets memory device requirements.

The most important point of this topic:

> **Only the object heap is moved to the alternative memory region.** Other regions serving the JVM, such as the **JIT code heap/code cache, Metaspace, and native platform-thread stacks**, **remain separately allocated**; JEP 316 does not automatically place them into the alternative heap region.

The `java` command documentation for **Oracle Java SE 26** still describes `-XX:AllocateHeapAt=path` and clearly states that other memory regions remain in **DRAM**, even when the object heap is allocated on another device. Therefore, this is **not** a feature that disappeared with Java 10.

### A diagram worth remembering

```text
                A HotSpot JVM process
+----------------------------------------------------------------+
|                                                                |
|    Java OBJECT HEAP (Java objects/arrays)                      |
|    +------------------------------------------------------+    |
|    | Mapped to a suitable alternative memory device       |    |
|    | via -XX:AllocateHeapAt=<path>                        |    |
|    | Young / old regions per GC; -Xms/-Xmx still apply    |    |
|    +------------------------------------------------------+    |
|                                                                |
|    OTHER components, separately allocated:                     |
|    +------------------------------------------------------+    |
|    | Metaspace: class/method metadata                     |    |
|    | Code Heap / Code Cache: JIT-compiled machine code    |    |
|    | Platform-thread stacks / VM service-thread stacks    |    |
|    | GC structures, runtime internals, and C/C++ native   |    |
|    | NIO direct buffers, JNI/library allocations*         |    |
|    +------------------------------------------------------+    |
|                                                                |
|    * Third-party native allocations have their own mechanisms; |
|      -XX:AllocateHeapAt does not control them by default.      |
+----------------------------------------------------------------+
```

The diagram describes **boundaries by JVM allocation mechanism**, not a map of the physical location of every byte. An actual process also has shared libraries, CDS/AOT mappings, file-backed pages, and kernel structures with their own accounting.

**Do not conclude:** "Just moving the heap to PMEM frees all DRAM RAM of the process." Metaspace, JIT, thread stacks, GC structures, JNI, and other parts **still require resources**.

## 2. Learning objectives

After this lesson, you will:

1. Explain the exact scope of `-XX:AllocateHeapAt=path`.
2. Distinguish the **Java object heap** from the **native heap**, **Metaspace**, **Code Cache**, and **thread stacks**.
3. Understand why "heap on alternative device" does not mean every `new` in C/C++ or all process memory moves along.
4. Distinguish **class metadata** from the Java objects representing classes.
5. Know that JIT-compiled code resides in a separate code cache, not the object heap.
6. Know that native stacks of platform threads differ from heap chunks of modern virtual threads.
7. Distinguish `ByteBuffer.allocateDirect(...)` from `byte[]`.
8. Understand that GC and runtime structures can consume DRAM separately even when the object heap moves.
9. Know that heap flags `-Xms`/`-Xmx` and GC options retain their meaning.
10. Recognize device requirements: memory-mapped, load/store, atomic semantics, OS/JVM support.
11. Use `MemoryMXBean`/`MemoryPoolMXBean` to observe the heap and non-heap boundary.
12. Use `BufferPoolMXBean` for direct/mapped buffer metrics tracked by the JDK.
13. Enable `Native Memory Tracking` (NMT) and `jcmd VM.native_memory` to investigate many JVM-native allocations.
14. Know the limits of NMT: it does not cover every native library/JNI allocation.
15. Distinguish `reserved`, `committed`, `used`, and process RSS; avoid double-counting.
16. Recognize that a Java heap OOME can still occur while DRAM still has free space.
17. Know the risk of running out of DRAM for native allocations even when alternative memory still has space.
18. Operate and benchmark with controls, rather than assuming PMEM is faster than DRAM.
19. Test a portable Java 17+ program without needing an NV-DIMM device to learn JVM memory pool boundaries.
20. Know how to also inspect **OS mappings and hardware** to prove true placement.
21. Avoid using legacy examples or flags as recommendations for modern JDKs.

## 3. Where is the boundary of `-XX:AllocateHeapAt`?

When HotSpot is configured on a supported platform:

```text
-XX:AllocateHeapAt=/mnt/pmem-javaheap
```

HotSpot uses a filesystem path to place the **backing memory of the object heap** on the region mapped by the operating system to that device.

This is a **VM launcher configuration**, not a Java source code call. The application keeps creating objects normally:

```java
record Order(int id, String product) {}

Order order = new Order(42, "SSD");
int[] counters = new int[1000];
```

This snippet is an **abbreviated example** inside a Java method with a suitable `Order` declaration. `Order` and `int[]` remain objects on the Java heap under Java semantics. Whether the heap is backed by DRAM or the chosen device is handled by **HotSpot/OS mapping**, not by `new` syntax.

### The flag does not replace the Java Memory Model

The target device must have **DRAM-like memory semantics**, including appropriate atomic operations. Java concurrency, `volatile`, locks, `VarHandle`, and object operations must still obey the Java Memory Model.

Configuring `AllocateHeapAt` **does not** turn Java objects into durable records, provide transactions, or guarantee `persist` across power loss. Hardware persistence capabilities and correctness of data formats after JVM exit are **separate issues**.

### The flag does not control `malloc` of every library

If a JNI library calls `malloc`, or a networking library allocates direct memory, there is no contract that `-XX:AllocateHeapAt` directs them to the same device. Those allocations use **separate native allocators or system calls**.

Therefore, changing `AllocateHeapAt` does not automatically drop native RAM metrics to 0.

## 4. "Heap" in memory region names is not always the same heap

There are at least three ways people use the word **heap**:

| Term | Contents | Does `-XX:AllocateHeapAt` target it? |
| --- | --- | --- |
| **Java object heap** | Java instances and arrays, managed by GC | **Yes** |
| **Code heap / Code Cache** | Code blobs and machine code compiled/recompiled by JIT | **No** |
| **C/C++ native heap** | Allocated by native runtime, VM implementation, or libraries | **No** |

"The heap being moved" in JEP 316 always refers to the **Java object heap**; not every region with the word `heap` in its name.

### Do not infer metadata location from Java class names

When the JVM loads `class Customer`:

- **Java objects** such as `new Customer()` reside on the **Java heap**.
- **Metadata** describing the class, methods, runtime constant pool, and class-management structures is kept by HotSpot in **Metaspace/non-heap**.
- A `java.lang.Class` object can be referenced and managed as a Java object, but that **does not** put all class metadata into the Java heap.

Saying "a class lives on the heap" is too ambiguous. Ask whether you mean **class metadata** or the **class instance/reference object**.

## 5. Metaspace remains separately allocated

**Metaspace** is the area where HotSpot manages various kinds of metadata for loaded classes: type information, methods, and structures used for linking and runtime execution.

Phenomena that cause Metaspace to grow:

- Loading more classes and dependencies.
- Frameworks generating or loading proxy classes.
- Plugin systems and long-lived class loaders.
- Dynamic code generation creating more class metadata.
- Classloader retention preventing release of unneeded class metadata.

If the object heap moves to another device, **Metaspace does not automatically move with it**. It still uses its separate memory region per HotSpot's design.

### `-Xmx` does not limit Metaspace

```bash
java -Xmx512m -XX:MaxMetaspaceSize=192m -jar app.jar
```

In the example:

- `-Xmx512m` is the **Java object heap** limit.
- `-XX:MaxMetaspaceSize=192m` sets a separate limit for Metaspace (when supported by HotSpot).
- The two limits are **different**, not two names for one region.
- Setting metaspace too low can trigger `OutOfMemoryError: Metaspace`, even when the heap still has free space.

`MaxMetaspaceSize` is not a "lower is always better" value. Measure actual class metadata usage; do not configure it too small just to force the JVM to save DRAM.

### Compressed Class Space

In certain HotSpot configurations with compressed class pointers, **Compressed Class Space** is an area related to class type metadata. It **does not** turn into the Java object heap when `AllocateHeapAt` is active.

Do not hardcode an assumption that every JVM always has a memory pool named literally `Compressed Class Space`: pool names and existence depend on the VM, architecture, and flags.

## 6. Code heap / Code Cache remains in a separate place

HotSpot uses **Just-in-Time (JIT) compilation** to turn bytecode of frequently executed methods into machine code executed directly by the CPU.

Machine code and code blob data are typically stored in **Code Cache** (also referred to by implementation structure as code heaps/code cache segments).

```text
Bytecode (class file)
      |
      v
JIT compiler (native VM component)
      |
      v
Machine code / compiled nmethods
      |
      v
Separate CODE CACHE, NOT the Java object heap
```

A JVM may have multiple code heaps/segmented code caches such as `CodeHeap 'non-nmethods'`, `profiled nmethods`, and `non-profiled nmethods`. **Names are not a portable API**; they depend on the HotSpot release and flags.

### Code Cache quotas differ from Heap quotas

Related HotSpot options:

```bash
java -Xmx512m -XX:ReservedCodeCacheSize=128m -jar app.jar
```

Meaning:

- `ReservedCodeCacheSize` configures **code cache capacity**.
- It is not a byte limit for Java objects.
- It does not cause `-XX:AllocateHeapAt` to move code cache automatically.
- Making it too small can affect JIT, throughput, and compilation behavior.

A common operational mistake is increasing `-Xmx` when seeing VM warnings that the code cache is nearly full. **Increasing the Java heap does not directly increase Code Cache** when it has a separate limit; inspect the right memory pool and root cause.

## 7. Native stacks of platform threads remain an independent region

Each **platform thread** uses a corresponding OS thread for its lifetime. The OS/JVM allocates a **native thread stack** for call frames, local variables, and runtime invocation state as appropriate.

In terms of memory budget:

```text
Java object heap may reside on an alternative device
Native platform-thread stacks remain separately allocated
```

When many platform threads coexist, total native stack reservations/commits can be substantial, even if the Java heap holds only a few objects.

Depending on VM/OS, `-Xss` can adjust thread stack size:

```bash
java -Xmx512m -Xss1m -jar app.jar
```

Do not multiply **thread count × `-Xss`** to get exact RSS: stacks may only commit pages actually touched, and OS accounting varies. Still, it is an **important upper-bound/budget risk**.

### Why don't stacks belong to the Java heap?

Java stack frames represent thread execution state, not ordinary `new` objects managed by GC like a list on the object heap. Code can reference objects on the heap, but the native stack memory itself for platform threads has its own lifecycle and management mechanism.

`-XX:AllocateHeapAt` does not place every native stack onto the alternative device.

## 8. Modern Java nuance to understand: virtual threads

**Virtual threads**, standardized in Java 21, have a lightweight lifecycle and do not own a dedicated OS thread for their entire existence. When unmounted, virtual thread stack frames can be stored as **stack chunk objects on the Java heap**.

This introduces a nuance that Java 10-era lessons on JEP 316 did not address:

- **Native stacks of platform/carrier threads:** do not belong to the Java object heap and do not automatically move via `AllocateHeapAt`.
- **Virtual thread stack chunks when stored by the JVM on the Java heap:** are **Java heap objects** per the relevant implementation mechanism, so they can use the heap backing like other objects.
- You should neither claim "every stack in Java 26 resides completely outside the heap" nor "every virtual thread has its own native stack".

Java 21+ example creating a virtual thread:

```java
Thread worker = Thread.ofVirtual().start(() -> {
    System.out.println("virtual");
});
worker.join();
```

This is illustrative code for **Java 21+**, **not part of the Java 17+ program** in Section 18. It demonstrates the public virtual thread API, not physical stack placement of a specific JVM.

**The core thesis of this lesson remains true:** `AllocateHeapAt` documentation states **thread stacks** continue to be allocated separately under the native/OS thread infrastructure scope of JEP 316. With modern virtual threads, distinguish which kind of memory is being discussed instead of applying a single oversimplified rule to all stacks.

## 9. GC metadata and internal VM structures do not reside wholly inside the object heap

Garbage collectors need additional structures to operate, such as:

- Card tables / remembered sets or reference-tracking tables.
- Mark bitmaps or structures serving marking.
- Data structures for GC workers, queues, and task coordination.
- Metadata helping HotSpot load classes, identify roots, and process references.
- Bookkeeping for heap regions, object headers, or runtime state.

**Not all of these structures live outside the heap**: some metadata is attached to objects or implemented using Java objects, depending on collector/JDK. However, **many parts are allocated natively on their own** and will not automatically be governed by `AllocateHeapAt`.

### Why does "a larger heap" not automatically guarantee enough DRAM?

Suppose a 16 GiB object heap is mapped onto a suitable device. The JVM still needs DRAM for tasks such as:

- JIT compilation and code cache.
- Metaspace for loaded classes.
- Native stacks and GC worker threads.
- Native GC allocations.
- JNI/direct buffers and system libraries.

If DRAM runs short for these structures, a process can still hit native allocation errors, fail to create threads, or crash due to out-of-memory conditions **even though the alternative device still has free heap capacity**.

This is critical for systems designed "to offload DRAM": reducing **object heap placement** does not eliminate HotSpot's DRAM requirements.

## 10. Direct buffers: an off-heap case often overlooked

Java NIO provides:

```java
ByteBuffer direct = ByteBuffer.allocateDirect(1024 * 1024);
```

Typically on HotSpot, the **payload region** of a direct buffer is allocated in **native/off-heap memory**. The `ByteBuffer` object managing it remains a Java object tracked by GC.

Distinguish:

| Allocation method | Where do the data bytes primarily reside? |
| --- | --- |
| `new byte[1024 * 1024]` | **Java object heap** |
| `ByteBuffer.allocate(1024 * 1024)` | Backing array / Java heap (typically) |
| `ByteBuffer.allocateDirect(1024 * 1024)` | Native direct memory separate from the object heap |

Therefore, `-XX:AllocateHeapAt` **does not mean direct-buffer payloads are mapped to the alternative heap device as well**.

### What does `BufferPoolMXBean` show?

`ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)` exposes certain buffer pools such as `direct` or `mapped`, if provided by the VM.

Metrics such as:

- `getCount()`: number of tracked buffers.
- `getMemoryUsed()`: memory used as reported by the buffer pool.
- `getTotalCapacity()`: total capacity.

These are **management metrics**, not a physical memory map. Do not use `getMemoryUsed()` to claim all native library allocations have been measured.

### Do not confuse direct memory with memory-mapped files

`MappedByteBuffer` can represent a **file mapping**; the source of bytes and accounting depend on the OS, file-backed pages, and mapping mode. It differs from a direct buffer created by a native allocator. Neither is automatically pulled into the object heap merely by `-XX:AllocateHeapAt`.

## 11. JNI, C/C++ native allocations, and runtime services

The JVM executes a lot of native code:

- C++ components of HotSpot itself.
- Threading, synchronization, and memory management internals.
- File/network I/O in JDK native libraries.
- JNI/JVMTI agents.
- Third-party native libraries such as codecs, cryptography, and machine learning.

A native call allocating with `malloc` can place memory into the process's **native heap**, rather than going through Java `new`.

```text
new Object()                -> Java object heap (HotSpot GC)
ByteBuffer.allocateDirect() -> native/off-heap payload (typical HotSpot)
JNI malloc()                -> native library's allocator
JIT compiled code           -> Code Cache
Class metadata              -> Metaspace
Platform-thread call stack  -> native thread stack
```

There is no simple rule that "every non-heap byte always sits in one easily measured DRAM budget": OS page policies, NUMA, shared libraries, and file mappings all have effects. What JEP 316 establishes is that **the flag moving the object heap does not simultaneously move all other structures**.

### CDS/AOT is also a separate scope

Class Data Sharing archives or AOT caches on modern JDKs can be **memory-mapped** from files, with shared pages and their own mechanisms. Using `-XX:AllocateHeapAt` **does not automatically turn these file mappings into the Java object heap**.

Do not take the size of `.jsa`/`.aot` files, add it directly to maximum heap, and treat that as guaranteed RSS; check OS mapping/accounting and actual resident pages.

## 12. `-Xms`, `-Xmx`, and GC options still apply

A common misconception is "once the heap is placed on another device, the JVM no longer controls heap size". In fact, JDK 26 `java` documentation explicitly states **heap-related flags and GC-related flags continue to work as before** within the supported implementation scope.

Example:

```bash
java \
  -XX:AllocateHeapAt=/mnt/pmem-javaheap \
  -Xms256m -Xmx512m \
  -jar app.jar
```

Here:

- `-XX:AllocateHeapAt`: selects the **backing device** for the object heap.
- `-Xms`: sets initial heap sizing.
- `-Xmx`: limits the **maximum Java object heap**.
- The collector continues managing allocations and GC via its mechanism.

The `-Xmx512m` flag **does not** place an upper bound on Metaspace, code heap, native stacks, or JNI memory; they have their own conditions and management options.

### Do not assume every collector and every platform supports the combination

A JDK can have multiple collectors and differing platform constraints. Launcher documentation describes the flag's purpose, but does not guarantee that **every combination of `-XX:AllocateHeapAt` with every collector, architecture, page size, or OS** is supported or performs identically.

Before deploying:

1. Check documentation for the **exact HotSpot build**.
2. Check whether the flag is recognized by the JVM.
3. Check that the mount point has the required semantics.
4. Run collector and workload validation/stress tests.
5. Observe memory placement, GC logs, native memory, and latency.

### Device capacity does not replace process capacity

If a heap device has 32 GiB, yet process address space, container accounting, or other DRAM is insufficient, the JVM can still fail. Do not compute `-Xmx` solely from device capacity; account for all OS/container limits and JVM native resources.

## 13. Map of allocations and appropriate measurement tools

| Component | Belongs to object heap? | Commonly used tools | Notes |
| --- | --- | --- | --- |
| Java objects and arrays | Yes | `MemoryMXBean`, GC logs, heap dumps | This is the scope of `AllocateHeapAt` |
| Metaspace | No | `MemoryPoolMXBean`, NMT `Class` | Remains separate |
| Code Cache | No | `MemoryPoolMXBean`, NMT `Code` | Remains separate |
| Native platform-thread stacks | No | NMT `Thread`, OS thread metrics | Committed differs from reserved |
| Native GC/runtime structures | Not wholly | NMT `GC`/`Internal`, JVM logs | Collector-dependent |
| Direct buffers | Payload usually native | `BufferPoolMXBean`, NMT/OS | Java wrapper on heap |
| Third-party JNI allocations | Usually no | Native profiler, OS, library metrics | NMT has limits |
| CDS/AOT file-backed maps | Not by default | `pmap`, `/proc/<pid>/maps`, `smaps` | May be shared/mapped |
| OS RAM / cgroup charge | Not a JVM pool | `/proc`, cgroup metrics | Not replaced by heap used |

**Important warning:** `MemoryPoolMXBean` classifies by **logical JVM memory management**; it **does not return physical addresses** or DRAM/PMEM devices. To know the actual heap backing, also inspect OS/device mappings and the environment.

## 14. NMT and the true meaning of `reserved`/`committed`

HotSpot **Native Memory Tracking (NMT)** helps track many internal allocations and virtual-memory regions inside the JVM.

Enable NMT at startup:

```bash
java -XX:NativeMemoryTracking=summary \
     -XX:AllocateHeapAt=/mnt/pmem-javaheap \
     -Xms256m -Xmx512m -jar app.jar
```

From another terminal on the machine with JDK tools and appropriate permissions:

```bash
jcmd <pid> VM.native_memory summary
```

`<pid>` is a placeholder that must be replaced with the actual PID (e.g., from `jcmd -l` or OS tools). Do not type literal angle brackets `<pid>` into a Linux terminal as a PID.

### Reading an NMT report properly

A report may categorize `Java Heap`, `Class`, `Thread`, `Code`, `GC`, `Internal`, and other sections depending on the JDK build.

NMT typically reports:

- **Reserved**: virtual address space set aside or assigned to a subsystem; **not synonymous** with all of it being physical RAM.
- **Committed**: memory committed under its memory management mechanism, **not to be automatically equated with private resident RSS**.
- **Malloc**: native allocator allocations tracked by NMT.
- **Mmap**: memory mapping regions within tracking scope.

`Java Heap` in NMT is a **logical JVM category** that can show reserved/committed heap size, but **does not prove the physical location of the backing device** without cross-checking maps and mounts.

### NMT does not measure everything

NMT can miss memory allocated outside JVM subsystems, such as third-party JNI code and some JDK/native library components. Nor does it **replace** OS RSS/PSS, cgroup accounting, or tools inspecting memory-mapped files.

If NMT reports quite low total native usage while RSS is large, check:

- Memory-mapped file pages.
- Third-party native libraries.
- Direct buffers and JDK allocations depending on how they are tracked.
- Shared memory, page cache, and GC heap residency.
- Overlap across metrics.

Do not take `NMT total reserved + NMT total committed` as total RAM: those are two views of the same memory regions, not two disjoint groups.

## 15. Observing changes over time with `jcmd`

Once NMT is enabled, you can establish a baseline and inspect deltas:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

Suggested workflow:

1. Start the workload and let the system finish warming up.
2. Establish a baseline.
3. Run a workload with a well-defined profile.
4. Run `summary.diff` to see which JVM categories are growing.
5. Classify growth as coming from `Class`, `Thread`, `Code`, `GC`, or another subsystem.
6. Compare against application traffic and OS RSS/PSS.

If you want deeper visibility, HotSpot has `NativeMemoryTracking=detail` and `VM.native_memory detail.diff` on supported builds. Detail mode has higher overhead; use it only when needed.

### Why can't NMT alone answer "which region resides in PMEM?"

NMT knows how the JVM laid out/organized memory, but has no standard contract requiring it to map each page to a DIMM name, NUMA node, or device mount path. OS tools (such as `/proc/<pid>/maps`, `smaps`/`pmap`, mount info, and NUMA/device inspection tools) are still needed to confirm placement on Linux properly.

## 16. Distinguishing `used`, `committed`, and `max` at the Java layer

`Runtime` and `MemoryMXBean` provide useful information, but **do not indicate physical placement**:

```java
Runtime runtime = Runtime.getRuntime();

long maxHeap = runtime.maxMemory();
long currentHeap = runtime.totalMemory();
long freeInCurrentHeap = runtime.freeMemory();
long usedEstimate = currentHeap - freeInCurrentHeap;
```

`Runtime.maxMemory()` is the **Java heap** upper bound; `totalMemory() - freeMemory()` estimates used heap space.

Example with `MemoryMXBean`:

```java
var bean = ManagementFactory.getMemoryMXBean();
var heap = bean.getHeapMemoryUsage();
var nonHeap = bean.getNonHeapMemoryUsage();

System.out.println(heap.getUsed());
System.out.println(heap.getCommitted());
System.out.println(nonHeap.getUsed());
```

This snippet is **illustrative** inside a class importing `java.lang.management.ManagementFactory`; numeric output varies by runtime, workload, and timing.

The two numbers:

- `heap.getUsed()`.
- `nonHeap.getUsed()`.

are two categories described separately by the Java Memory Management API; they are **not** physical addresses and do not fully represent all JNI/native/process allocations.

### `MemoryPoolMXBean` reveals logical partitioning

`ManagementFactory.getMemoryPoolMXBeans()` returns the pools. Each pool has `getType()`:

- `MemoryType.HEAP`: heap memory pools.
- `MemoryType.NON_HEAP`: non-heap memory pools.

You can identify Metaspace/CodeCache pools by name on **an actual HotSpot VM**, though the list and pool names **are not part of a fixed contract across all JVMs**.

## 17. A memory budget example: only the object heap moves

Suppose an application has **illustrative, not physically measured** requirements:

| Component | Assumed (MiB) | Scope |
| --- | ---: | --- |
| Java object heap | 512 | Backed on a suitable alternative device |
| Metaspace | 80 | Separate region |
| Code Cache | 64 | Separate region |
| Native thread stacks | 48 | Separate region |
| Direct buffers | 40 | Separate region |
| Other JVM/native | 100 | Separate region |
| **Total of non-overlapping items** | **844** | Multiple memory allocation types |
| **Portion outside object heap** | **332** | Still requires separate resources |

Calculation:

```text
80 + 64 + 48 + 40 + 100 = 332 MiB
512 + 332 = 844 MiB
```

Meaning:

- If the object heap moves to an alternative memory device, **332 MiB in the model** remains as allocations required separately.
- Never claim the JVM needs 0 MiB of DRAM after moving the heap.
- Additional OS mappings/caches/native allocations and container charges outside the table may still exist.

**Methodological warning:** the entries in the table form a **hypothetical budget defined to be non-overlapping**. In real metrics, `RSS` may already include resident heap pages; adding RSS to heap used will **double-count**. Nor should NMT reserved/committed be unconditionally added to cgroup `memory.current`.

### What if the heap is 4 GiB?

Even if the heap device still has 4 GiB available, an application with thousands of platform threads or large native buffers can run out of DRAM. **Heap capacity and DRAM headroom are two different questions**.

## 18. Standalone Java 17+ program: proving pools are managed separately

Create the file **`SeparateJvmMemoryAreasDemo.java`**:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryType;
import java.lang.management.MemoryUsage;
import java.lang.ref.Reference;
import java.nio.ByteBuffer;
import java.util.List;
import java.util.Locale;

public final class SeparateJvmMemoryAreasDemo {
    private static final long MIB = 1024L * 1024L;

    record MemoryModel(int heapMiB, int metaspaceMiB, int codeMiB,
                       int threadStacksMiB, int directMiB, int otherNativeMiB) {
        int separateMiB() {
            int one = Math.addExact(metaspaceMiB, codeMiB);
            int two = Math.addExact(threadStacksMiB, directMiB);
            return Math.addExact(Math.addExact(one, two), otherNativeMiB);
        }
        int combinedMiB() {
            return Math.addExact(heapMiB, separateMiB());
        }
    }

    public static void main(String[] args) {
        // Numbers in the model are ASSUMED, not hardware measurements.
        MemoryModel model = new MemoryModel(512, 80, 64, 48, 40, 100);
        System.out.println("modelHeapMiB=" + model.heapMiB());
        System.out.println("modelMetaspaceMiB=" + model.metaspaceMiB());
        System.out.println("modelCodeMiB=" + model.codeMiB());
        System.out.println("modelStacksMiB=" + model.threadStacksMiB());
        System.out.println("modelDirectMiB=" + model.directMiB());
        System.out.println("modelOtherNativeMiB=" + model.otherNativeMiB());
        System.out.println("modelSeparateMiB=" + model.separateMiB());
        System.out.println("modelCombinedMiB=" + model.combinedMiB());

        List<MemoryPoolMXBean> pools = ManagementFactory.getMemoryPoolMXBeans();
        boolean heapPool = pools.stream()
                .anyMatch(p -> p.getType() == MemoryType.HEAP);
        boolean nonHeapPool = pools.stream()
                .anyMatch(p -> p.getType() == MemoryType.NON_HEAP);
        boolean metaspace = pools.stream()
                .anyMatch(p -> p.getType() == MemoryType.NON_HEAP
                        && p.getName().toLowerCase(Locale.ROOT)
                                .contains("metaspace"));
        boolean codeCache = pools.stream()
                .anyMatch(p -> p.getType() == MemoryType.NON_HEAP
                        && p.getName().toLowerCase(Locale.ROOT)
                                .contains("code"));

        MemoryUsage heap = ManagementFactory.getMemoryMXBean()
                .getHeapMemoryUsage();
        MemoryUsage nonHeap = ManagementFactory.getMemoryMXBean()
                .getNonHeapMemoryUsage();

        ByteBuffer direct = ByteBuffer.allocateDirect(1024 * 1024);
        direct.putInt(0, 123456);
        boolean directPayloadOk = direct.getInt(0) == 123456;
        BufferPoolMXBean directPool = ManagementFactory
                .getPlatformMXBeans(BufferPoolMXBean.class).stream()
                .filter(p -> "direct".equals(p.getName()))
                .findFirst().orElseThrow();

        System.out.println("heapPoolPresent=" + heapPool);
        System.out.println("nonHeapPoolPresent=" + nonHeapPool);
        System.out.println("metaspacePoolPresent=" + metaspace);
        System.out.println("codeCachePoolPresent=" + codeCache);
        System.out.println("heapMaxWithin128MiB="
                + (Runtime.getRuntime().maxMemory() > 0
                && Runtime.getRuntime().maxMemory() <= 128L * MIB));
        System.out.println("heapUsedWithinCommitted="
                + (heap.getUsed() >= 0
                && heap.getUsed() <= heap.getCommitted()));
        System.out.println("nonHeapUsedWithinCommitted="
                + (nonHeap.getUsed() >= 0
                && nonHeap.getUsed() <= nonHeap.getCommitted()));
        System.out.println("directMemoryAtLeastOneMiB="
                + (directPool.getMemoryUsed() >= MIB));
        System.out.println("directPayloadOK=" + directPayloadOk);
        Reference.reachabilityFence(direct);
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 -encoding UTF-8 SeparateJvmMemoryAreasDemo.java
java -Xms32m -Xmx128m SeparateJvmMemoryAreasDemo
```

**Exact stdout verified on HotSpot JDK 24:**

```text
modelHeapMiB=512
modelMetaspaceMiB=80
modelCodeMiB=64
modelStacksMiB=48
modelDirectMiB=40
modelOtherNativeMiB=100
modelSeparateMiB=332
modelCombinedMiB=844
heapPoolPresent=true
nonHeapPoolPresent=true
metaspacePoolPresent=true
codeCachePoolPresent=true
heapMaxWithin128MiB=true
heapUsedWithinCommitted=true
nonHeapUsedWithinCommitted=true
directMemoryAtLeastOneMiB=true
directPayloadOK=true
```

### What does the demo prove?

**Model group:**

- `modelHeapMiB=512`: assumed Java heap.
- `modelMetaspaceMiB=80`, `modelCodeMiB=64`, `modelStacksMiB=48`, `modelDirectMiB=40`, `modelOtherNativeMiB=100`: separate allocations.
- `modelSeparateMiB=332`: assumed total outside the object heap.
- `modelCombinedMiB=844`: total of non-overlapping items.

**MXBean group:**

- `heapPoolPresent=true`: HotSpot reports one or more memory pools of type `HEAP`.
- `nonHeapPoolPresent=true`: `NON_HEAP` memory pools exist.
- `metaspacePoolPresent=true` and `codeCachePoolPresent=true`: pool names in **JDK 24** contain `metaspace` and `code`.
- `heapMaxWithin128MiB=true`: the lab was run with `-Xmx128m`.
- `heapUsedWithinCommitted=true` and `nonHeapUsedWithinCommitted=true`: accounting relationships at the snapshot point.

**Direct buffer group:**

- `directMemoryAtLeastOneMiB=true`: the program allocated a 1 MiB direct buffer and the `direct` pool tracks the memory.
- `directPayloadOK=true`: reading/writing buffer bytes works.
- `Reference.reachabilityFence(direct)` keeps the `direct` object reachable until the end of the observation period.

### What the demo does NOT prove

The QA machine **lacked a DRAM-equivalent alternative memory device configuration to test `-XX:AllocateHeapAt`**. Thus the booleans only test **logical boundaries and JVM memory management APIs**; they do **not** prove the Java heap is mapped to NV-DIMM.

To confirm physical placement, you must run on **HotSpot/Linux with a real mount/device** and use the OS tools in Section 20.

Pool names and buffer tracking may differ on non-HotSpot JVMs. The program is written to be runnable on Java 17+, yet the **17 lines of stdout are the exact output QA'd on HotSpot JDK 24**; do not assume every JVM implementation must expose a pool named `Metaspace` or `CodeHeap`.

## 19. Mistakes when reasoning from Java metrics reports

### Mistake A: "`getNonHeapMemoryUsage` is the sum of all memory outside the heap"

Incorrect. It measures JVM-managed memory categories exposed via MXBeans; many native allocations, JNI libraries, and OS mappings are not fully represented.

### Mistake B: "`heap.getCommitted` shows the Java heap is in DRAM"

No. It describes commitment under JVM accounting, not the backing device.

### Mistake C: "`heap.getUsed + nonHeap.getUsed` equals total process RSS"

Not necessarily. Native structures, shared/file mappings, and how the OS counts resident pages differ; the sum is only meaningful across **two logical MXBean categories**.

### Mistake D: "The name `CodeHeap` proves code cache lives inside the Java heap"

No. Code heap is the separate **Code Cache** structure.

### Mistake E: "Having a direct buffer means a Java byte array resides on the alternative heap device"

No. A `allocateDirect` payload usually resides in native memory; the `ByteBuffer` wrapper may still be on the object heap.

### Mistake F: "`ThreadMXBean.getThreadCount` times `-Xss` is exact RSS"

No. Stack reservations/commits and touched page levels differ; there are also native VM threads and virtual thread semantics.

### Mistake G: "NMT reports only 1 GiB, so process RSS is definitely 1 GiB"

No. NMT does not cover all allocations and uses its own reserved/committed semantics.

### Mistake H: "PMEM has plenty of capacity, so `OutOfMemoryError` can never happen"

False. The heap has its own `-Xmx`, native memory can run out, and OS/devices can fail.

## 20. Verifying alternative memory placement on Linux

This is a **practical procedure for environments with suitable hardware and filesystems**, not commands to run in every container or laptop.

### Step 1 — verify the device and filesystem

Questions to answer:

1. Does the device support **memory-mapped load/store** with DRAM-equivalent semantics?
2. Is the filesystem configured/mounted properly so the JVM can map directly into the device's memory region?
3. Does `/mnt/pmem-javaheap` exist and is it writable by the account running the JVM?
4. Does the mount have enough capacity for the required reserved/committed heap and VM-created files?
5. Does the JDK build/OS/architecture support the flag on this platform?

Environment-reading commands:

```bash
mount | grep -E 'dax|pmem|/mnt/pmem'
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS
df -h /mnt/pmem-javaheap
```

These provide only **device, mount, and capacity** info; seeing `pmem` in a mount name **is not enough to prove** the device has the right semantics. Check hardware/filesystem/OS documentation and configuration.

### Step 2 — run an application using the appropriate path

```bash
java -XX:AllocateHeapAt=/mnt/pmem-javaheap \
     -Xms256m -Xmx512m \
     -XX:NativeMemoryTracking=summary \
     -Xlog:gc=info \
     -jar app.jar
```

If `app.jar` requires options/arguments, append them after the JAR filename. Ensure all JVM flags precede `-jar`.

### Step 3 — inspect the right JVM process

```bash
jcmd -l
jcmd <pid> VM.native_memory summary
jcmd <pid> GC.heap_info
```

These commands show object heap and native subsystem categories; **do not call this complete proof of where backing physical pages reside**.

### Step 4 — cross-check OS mappings

Once you know the PID, on Linux:

```bash
cat /proc/<pid>/maps
cat /proc/<pid>/smaps
pmap -x <pid>
```

`<pid>` is a placeholder that must be replaced with the actual PID. In `maps`/`smaps`, match the mapping backed by the expected device/filesystem, its size, permission flags, and actual memory residency.

If NUMA/device-level verification is needed, use tools supported by the corresponding **kernel/driver/device**. Do not infer a virtual address in `maps` to be a DRAM/PMEM physical address without verification.

**Measure the right question:** seeing a device file mapping once is only the first step; confirm it is genuinely used by the JVM as the **object heap** rather than another library or file mapping.

### Step 5 — verify app data and performance

Compare two configurations:

- Baseline: normal heap backing on that runtime.
- Alternative: heap backing via `-XX:AllocateHeapAt`.

Use the **same JDK build, classpath, GC, heap settings, and workload**. Measure startup, throughput, GC pauses, tail latency, process DRAM usage, and device telemetry. Do not merely time one `java -version` run and draw conclusions about transaction performance.

## 21. Configuration errors and limits to check

### 21.1. JVM reports unrecognized option

```text
Unrecognized VM option 'AllocateHeapAt'
```

The runtime/VM/platform may not support it. Check the specific implementation (HotSpot vs. another JVM), JDK build, OS, architecture, and version. Do **not** work around it by adding a legacy flag found on an old blog.

### 21.2. Mount path invalid or not writable

The mount point must exist, have appropriate permissions, and map backing memory per contract; a wrong path, read-only filesystem, or low capacity can cause the VM to fail at startup or allocation.

### 21.3. Choosing a regular filesystem instead of a memory-class device

A `/tmp/heap` path on an ordinary disk does not automatically create a **DRAM-equivalent alternative memory device**. The JVM might mmap a file, yet that does not deliver the characteristics JEP 316 aims for.

Avoid putting production into a mapping setup whose correctness/latency/atomic operations have not been verified; do not assume all block storage is suitable.

### 21.4. Device large enough, yet DRAM still runs out

The object heap may use the alternative region, while Metaspace, Code Cache, native thread stacks, and VM allocations still need their corresponding resources. You can encounter `OutOfMemoryError: Metaspace` or native allocation failures even when the heap still has plenty of space.

### 21.5. `-Xmx` too small

`AllocateHeapAt` does not remove the heap limit; if the live Java object graph exceeds the maximum, the application can still receive `OutOfMemoryError: Java heap space`.

### 21.6. Checking only Java heap used

Low heap used does not prove code cache, metaspace, thread stacks, or direct memory are low. Measure native pools, OS RSS, and device/cgroup accounting too.

### 21.7. Using heap mapping as persistent data storage

An object heap is GC-managed and contains pointers/runtime metadata. Do **not** assume you can restart the JVM and read back the old process's object graph like a database file merely because the physical memory is persistent. For persistence, use a database, file format/serialization, or a purpose-built engine.

### 21.8. Copying NMT reserved into "DRAM used"

Reserved can be much larger than committed/resident. Do not sum virtual reservations and claim physical DRAM is exhausted.

### 21.9. Misinterpreting "all other memory structures remain DRAM"

This statement describes the **scope of JEP 316**: it does not govern structures outside the object heap. It is **not** a claim that the OS never maps shared files, NUMA allocations, library device memory, or virtual thread stack chunks on the heap.

## 22. The DRAM budgeting problem after moving the heap

For a high-load application, build two separate budget tables:

**A. Object heap backed on the alternative device**

- `-Xms` / `-Xmx` and maximum heap.
- GC overhead related to objects inside the heap.
- Device, filesystem/mapping capacity/headroom, and allocation failure handling.
- GC/heap latency differences when using the alternative device.

**B. DRAM/non-heap/native portions that must still be allocated**

- Class metadata and Metaspace structures.
- JIT Code Cache and compiler internals.
- Platform thread stacks, native VM/service/GC threads.
- JNI/direct buffers and native allocations.
- OS mappings, libraries, page cache, and other processes per administrative scope.
- Cgroup/container limits or OS overcommit/NUMA constraints.

**Do not use the rule `DRAM need = -Xmx × 0%`.** To determine minimum DRAM, measure **committed/resident native-related memory under a real workload**, add an appropriate safety margin, and avoid overlapping measurement scopes.

### A planning formula, not an OS measurement

```text
Alternative-device capacity budget
    >= object heap max (per supported level) + device-level margin

Separate DRAM/non-heap budget
    >= JIT + Metaspace + native stacks + GC/VM native
       + JNI/direct buffers + OS/shared mappings + safety margin
```

This is a mental model. Some allocations may use different OS policies and accounting or reside inside the heap; avoid double-counting and verify with measurements.

## 23. GC does not collect all JVM memory

The **Garbage Collector** primarily manages the lifecycle of **Java objects and arrays** on the object heap.

That does **not** mean GC plays no indirect role in class unloading or cleaning up resources with Java wrappers. However:

- GC does not manage every `malloc` in JNI the way it manages `new Object()`.
- Code Cache has its own compiled-method/code-sweeper management mechanism.
- Metaspace is tied to class loader lifecycles/class unloading.
- Native thread stacks are allocated/freed per platform thread lifecycles.
- Direct memory has its own cleanup mechanism, which may involve reference processing yet sits outside the object heap limit.

Therefore, calling `System.gc()` is not a strategy to fix "DRAM is full even though the heap moved to PMEM". You may need to fix native leaks, bound thread counts, direct buffers, or classloader retention.

### Different OOME errors

| Error/symptom | Likely area | Fixable merely by increasing `-Xmx`? |
| --- | --- | --- |
| `OutOfMemoryError: Java heap space` | Insufficient object heap | Possibly if live-set is reasonable and device/cgroup permits, though investigation is needed |
| `OutOfMemoryError: Metaspace` | Class metadata | **Not directly** |
| `OutOfMemoryError: Direct buffer memory` | Native/direct buffers | **Not directly** |
| `OutOfMemoryError: unable to create native thread` | Native stacks/resources/OS limits | **Not directly** |
| JVM fatal native allocation failure | C/C++ allocator or OS | **Not directly** |
| Kernel OOM-kill of container/process | Total memory charges/OS policy | **Not directly**; raising heap can worsen it |

Do not treat all OOMEs as having the same cause. Read the exact message, logs, and metrics.

## 24. Very common misconceptions

### Misconception 1 — "JEP 316 puts the entire JVM on non-DRAM memory"

False: only the object heap; Metaspace, code heap, stacks, and many native allocations remain separate.

### Misconception 2 — "Metaspace is a subdirectory of the alternative heap"

False: Metaspace is a non-heap metadata memory region managed separately by HotSpot.

### Misconception 3 — "Once the heap moves, Code Cache moves along too"

False: JIT machine code is stored in separate code cache/code heaps.

### Misconception 4 — "Using PMEM means class metadata persists across reboots"

No. Metadata belongs to the runtime process and is designed for the JVM lifecycle, not database persistence.

### Misconception 5 — "All thread stacks turn into Java heap objects"

No for native stacks of platform threads. Modern virtual threads have stack chunks on the heap; distinguish the thread types.

### Misconception 6 — "A direct buffer is a Java byte array"

No. A direct buffer's payload usually resides in native memory, while the wrapper is a Java object.

### Misconception 7 — "`-Xmx` specifies the JVM's maximum DRAM RAM"

No. `-Xmx` limits the **object heap**; native/non-heap and OS mappings still use separate memory.

### Misconception 8 — "Low non-heap in JMX means total native memory is low"

No. `MemoryMXBean` does not cover all native/JNI allocations.

### Misconception 9 — "`jcmd VM.native_memory` lists every native byte of every library"

No. NMT tracks JVM allocations within its scope, not every third-party native allocator.

### Misconception 10 — "Reserved equals physical RAM currently in use"

No. Reserved is usually just virtual address space; committed/resident are different concepts.

### Misconception 11 — "An ordinary `/tmp` path is definitely NV-DIMM"

No. Verify hardware, filesystem, mount, and semantics.

### Misconception 12 — "PMEM is larger, so Java performance is definitely better"

No. Latency/bandwidth/NUMA/GC and workload can differ; benchmark.

### Misconception 13 — "GC can reclaim code cache, Metaspace, and JNI just like the object heap"

No. Subsystems have their own management mechanisms, and some actions depend on lifecycle/cleanup.

### Misconception 14 — "`MemoryPoolMXBean` reports physical DIMM addresses"

No. It is a logical JVM pool management API.

### Misconception 15 — "Without a PMEM device, you cannot learn anything about separate JVM regions"

No. You can use `MemoryPoolMXBean`, `MemoryMXBean`, and `BufferPoolMXBean` to observe boundaries, though they cannot prove device placement.

### Misconception 16 — "All JDK 10 flags behave identically on JDK 26 and every OS"

No. Check JDK build and platform documentation; `AllocateHeapAt` specifically remains documented today, with environmental limits.

## 25. Operational procedure when a real alternative heap is needed

1. **State the reason:** do you need to expand object heap capacity, optimize cost/DRAM, or have a matching data problem?
2. **Verify HotSpot/JDK:** supported build, OS/architecture, and GC strategy.
3. **Verify the device:** DRAM-equivalent memory semantics, atomic operations, mapping, and filesystem.
4. **Ensure permissions:** mount path, read/write/execute per security policy, device resource limits.
5. **Run baseline:** without `-XX:AllocateHeapAt`, record startup/throughput/GC/heap/native.
6. **Run alternative:** with `-XX:AllocateHeapAt` using the same `-Xms`/`-Xmx` and workload.
7. **Verify mappings:** OS files `maps`/`smaps`/`pmap` alongside mount/device information.
8. **Measure Java heap:** GC logs, `MemoryMXBean`, peak memory.
9. **Measure Metaspace/Code Cache:** `MemoryPoolMXBean`, NMT `Class`/`Code`.
10. **Measure stacks/native:** thread count, NMT `Thread`/`Internal`, OS RSS.
11. **Measure direct/JNI:** `BufferPoolMXBean`, library-native profiling as needed.
12. **Check limits:** device capacity, cgroups, host RAM, process virtual address space.
13. **Measure under spikes:** class-loading bursts, many threads, JNI buffers, GC pressure.
14. **Check SLAs:** p95/p99 latency, throughput, GC tail pauses; do not measure once and conclude.
15. **Prepare rollback:** when the device is unavailable or performance is insufficient.
16. **Monitor security/data sanitization:** device memory persistence does not imply a durable data format.
17. **Re-test on every JDK/OS/hardware upgrade**, because advanced JVM flags are not a portable Java SE API.
18. **Document decisions in a runbook:** rationale for heap device, flags, native DRAM requirements.

## 26. Self-check exercises

**Question 1.** Which HotSpot region is `-XX:AllocateHeapAt` designed to move?

**Question 2.** Does Metaspace follow the object heap to the alternative memory device?

**Question 3.** Does the JIT code cache reside inside the Java object heap or is it allocated separately?

**Question 4.** Is `-Xmx512m` a hard limit for the entire HotSpot process?

**Question 5.** Do native platform-thread stacks automatically move to the alternative heap device?

**Question 6.** When using virtual threads on Java 21+, why is the statement "all stack frames are outside the Java heap" no longer accurate?

**Question 7.** How does `new byte[4096]` differ from `ByteBuffer.allocateDirect(4096)`?

**Question 8.** Does `BufferPoolMXBean` report which physical DIMM a direct buffer resides on?

**Question 9.** What information does `ManagementFactory.getMemoryPoolMXBeans()` provide?

**Question 10.** Can `getNonHeapMemoryUsage()` be treated as the total RSS of all JNI libraries?

**Question 11.** If an app receives `OutOfMemoryError: Metaspace`, does increasing `-Xmx` directly resolve it?

**Question 12.** Does Native Memory Tracking `reserved` equal physical RAM currently used?

**Question 13.** Is a device that supports mmap without guaranteeing DRAM-like atomic semantics suitable for JEP 316's goal?

**Question 14.** Does JEP 316 guarantee Java objects remain recoverable from PMEM after the JVM exits?

**Question 15.** What should you inspect to verify the heap is actually mapped to the intended device?

**Question 16.** Why can you not claim "DRAM usage = 0" after moving the heap?

**Question 17.** Do `-Xms`, `-Xmx`, and GC flags still have meaning?

**Question 18.** In the hypothetical budget 512 + 80 + 64 + 48 + 40 + 100 MiB, what are the total and the portion outside the heap?

**Question 19.** Why does adding NMT reserved to RSS produce an incorrect report?

**Question 20.** Does `-XX:AllocateHeapAt` directly affect `malloc` inside every native library?

**Question 21.** Can the JVM run out of native memory even while the alternative device still has free heap space?

**Question 22.** Should performance be compared using different workloads/JDKs/GCs between baseline and alternative?

**Question 23.** Is `MemoryPoolMXBean` a logical classification or a hardware-placement API?

**Question 24.** Without an NV-DIMM, what does the lesson's Java 17+ program prove?

**Answers:**

1. **Java object heap**; it does not automatically move the entire process.
2. No. Metaspace remains separately allocated.
3. Separate Code Cache/code heaps, not inside the Java object heap.
4. No. It sets the maximum object heap; native/non-heap regions are separate.
5. No. Native stacks of platform threads are separately allocated.
6. Virtual threads can store stack chunks on the Java heap, rather than one native OS stack per thread.
7. `byte[]` is on the object heap; a direct buffer payload is usually native/off-heap.
8. No; it is management accounting, not hardware mapping.
9. Logical heap/non-heap pools, types, and usage per the API.
10. No; many JNI allocations are not covered by this MXBean.
11. Not directly; inspect class metadata/classloaders and metaspace sizing.
12. No; reserved is a virtual address reservation.
13. No; the target device needs DRAM-like memory/atomic semantics.
14. No. The Java heap does not become a persistent database.
15. OS mappings/mount/device information plus heap/JVM logs and the right process.
16. Code Cache, Metaspace, native stacks, GC/JNI, and other runtime components still need memory.
17. Yes; heap sizing and GC options remain effective where supported by the JVM.
18. Total **844 MiB**, outside object heap **332 MiB**.
19. The two figures have different scopes/definitions and can overlap.
20. No. Native code has its own allocators.
21. Yes. Native resource exhaustion is independent of heap capacity.
22. No; baseline and alternative must be sufficiently comparable.
23. Logical JVM memory pools.
24. Heap/non-heap classification and direct memory monitoring; **does not prove device placement**.

## 27. Final summary

- **JEP 316 / Java 10** allows HotSpot to map the **Java object heap** onto an alternative memory device with DRAM-equivalent semantics via `-XX:AllocateHeapAt=path`.
- **Oracle Java SE 26 still documents this option**, so this knowledge remains applicable in current runtimes when device and platform support it.
- **Only the Java object heap moves via the flag.** Metaspace, JIT Code Cache, native platform-thread stacks, and VM native allocations **remain separately allocated**.
- **Names like "code heap" or "native heap" are not the Java object heap.**
- **Direct-buffer payloads** and JNI/native memory do not automatically move with the flag.
- **Virtual threads** are a nuance to understand in modern Java: their stack chunks can reside on the object heap, unlike native stacks of platform threads.
- `-Xms`/`-Xmx` and GC flags still govern the heap/collector; they do not cap all native memory.
- **NMT, `MemoryMXBean`, and `BufferPoolMXBean`** are tools for observing logical JVM subsystems; **OS mappings** form part of the evidence of backing device location.
- **Reserved ≠ committed ≠ used ≠ RSS**; do not double-count or misattribute them to physical locations.
- **OOM and latency** must be checked across both the object heap and native/non-heap sources.
- Alternative heap configurations should only be adopted when suitable hardware, realistic workloads, correctness verification, benchmarks, and safe operations are in place.

## 28. Official, still-applicable references

1. [Oracle Java SE 26 — The java Command, `-XX:AllocateHeapAt`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html#advanced-runtime-options-for-java): option still supported per HotSpot docs, object heap mapped into alternative memory, **code heap/Metaspace/thread stacks remain in DRAM**.
2. [OpenJDK JEP 316 — Heap Allocation on Alternative Memory Devices](https://openjdk.org/jeps/316): technical foundation of the Java 10 feature.
3. [Oracle Java SE 26 — MemoryMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html): meaning of JVM heap/non-heap.
4. [Oracle Java SE 26 — MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html): managing memory pools/`MemoryType`, logical rather than physical placement.
5. [Oracle Java SE 26 — MemoryUsage](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryUsage.html): `init`, `used`, `committed`, `max`.
6. [Oracle Java SE 26 — BufferPoolMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/BufferPoolMXBean.html): VM direct/mapped pools.
7. [Oracle Java SE 26 — The jcmd Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html): `VM.native_memory summary`/`summary.diff` and `GC.heap_info`.
8. [Oracle Java — Native Memory Tracking](https://docs.oracle.com/en/java/javase/26/vm/native-memory-tracking.html): NMT tracking scope, configuration, and native memory limits.
9. [Oracle Java SE 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html): platform vs. virtual threads.
10. [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): carrier threads/stack chunks model of virtual threads.
11. [Oracle Java SE 26 — Troubleshooting Guide](https://docs.oracle.com/en/java/javase/26/troubleshoot/): OOME, native-memory issues, and diagnostics.
12. [Oracle JVM Performance — Introduction to Memory Pools](https://ops.java/performance/jvm/articles/memory-pools/): separating Java Heap, Metaspace, Code Cache, and native memory.
