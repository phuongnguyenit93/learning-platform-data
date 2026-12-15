# Heap, stack, metaspace, and native memory in the Java 27 JVM

An application can report `OutOfMemoryError: Java heap space` even when the machine still has free RAM. A Java process can be killed by the operating system for exceeding a container memory limit while the heap has not touched `-Xmx`. A system that dynamically generates many classes can exhaust **metaspace**, while an application opening too many platform threads or allocating too many direct buffers can run out of **native memory** even though heap graphs look normal.

These phenomena are not contradictory: **the memory of a JVM process is not just the Java heap**. To design and operate Java 27 properly, you must know where data and execution state live, which parts are managed by GC, which depend on the operating system, and what each observability tool actually measures.

This lesson belongs to the **JVM, memory, and garbage collection** chapter, within the scope of **Java 27 and currently applicable knowledge**. Examples and tools are based on Java SE 27 and the HotSpot JVM; when describing HotSpot-specific details, the text distinguishes them from general contracts of the Java language or JVM specification. Outdated memory models such as treating **PermGen** as the place for class metadata in modern HotSpot are not used.

## 1. The big picture: the Java heap is not all of the JVM's RAM

A Java process consumes multiple categories of memory. The diagram below illustrates **conceptual groupings**, not a fixed physical address map:

~~~~text
Operating system / container
┌───────────────────────────────────────────────────────────────────┐
│ JVM process (RAM and virtual address space)                       │
│                                                                   │
│  ┌───────────────────────────┐    ┌───────────────────────────┐   │
│  │ Java heap                 │    │ Native / non-heap         │   │
│  │                           │    │                           │   │
│  │ Object instances, arrays  │    │ Metaspace: class metadata │   │
│  │ Strings, collections      │    │ Code cache: JIT code      │   │
│  │ App-retained objects      │    │ GC/runtime internal data  │   │
│  │ Stack chunks for certain  │    │ Direct/mapped buffers     │   │
│  │ virtual threads           │    │ JNI/foreign/native malloc │   │
│  └───────────────────────────┘    └───────────────────────────┘   │
│                                                                   │
│  ┌───────────────────────────┐    ┌───────────────────────────┐   │
│  │ Platform thread stacks    │    │ Other components          │   │
│  │ Java call frames and      │    │ JVM structures, shared    │   │
│  │ active frame data         │    │ libraries, page mappings  │   │
│  └───────────────────────────┘    └───────────────────────────┘   │
│                                                                   │
└───────────────────────────────────────────────────────────────────┘
~~~~

**Do not mechanically add all boxes together into an exact RAM figure.** Some regions may be *reserved* in virtual address space without being *committed*; some may be file-mapped pages, shared pages, or OS-managed memory. Java monitoring tools, HotSpot NMT, and OS metrics have **different scopes**.

### 1.1. Quick classification table

| Region/group | What it typically holds | Primary lifecycle management | Observation/tuning |
| --- | --- | --- | --- |
| **Java heap** | Objects, Java arrays, certain virtual thread stack chunks | Garbage collector based on reachability | `-Xms`, `-Xmx`, `MemoryMXBean`, GC logs/heap dump |
| **Platform thread stacks** | Call frames, execution state, per-frame locals | Runtime and OS threads; reclaimed when thread exits | `-Xss`, thread dumps, NMT Thread category |
| **Metaspace** | Class/interface metadata and class loader structures in HotSpot | JVM class loading/unloading, native allocation | `-XX:MaxMetaspaceSize`, `jcmd VM.metaspace`, NMT |
| **Code cache** | JIT-compiled machine code and some JVM stubs | JVM/JIT | JFR, MemoryPoolMXBean, VM code commands |
| **Direct buffers** | I/O data outside the Java heap, with heap wrapper objects | JVM/JDK manages buffers and native memory; reclamation timing depends on mechanism | `BufferPoolMXBean`, `-XX:MaxDirectMemorySize` (HotSpot) |
| **Foreign memory** | Native `MemorySegment` and regions allocated via `Arena` | Chosen scope/arena; can be explicitly closed | `java.lang.foreign` API, native tools |
| **JNI/native libraries** | Native `malloc`/`mmap` from native code and system libraries | The library itself and the OS | Native profilers, OS metrics; not fully visible in NMT by default |
| **GC/runtime internals** | GC metadata, remembered sets, compiler, runtime bookkeeping | HotSpot | NMT, GC/JFR diagnostics |

**Important distinction:** "non-heap" in `MemoryMXBean.getNonHeapMemoryUsage()` refers to the **memory pools exposed by the JVM**; it **does not mean all off-heap memory or total RSS**. Direct buffers, thread stacks, native libraries, and memory-mapped pages are not automatically included in that MXBean's non-heap figure.

## 2. Java heap: where object data lives

### 2.1. Objects and Java arrays

Given the code:

~~~~java
import java.util.ArrayList;
import java.util.List;

record Customer(long id, String name) {
}

Customer customer = new Customer(101L, "Lan");
List<Customer> customers = new ArrayList<>();
customers.add(customer);
~~~~

Standard mental model:

- The `Customer` instance, `ArrayList`, the list's backing array, and `String` are **Java objects**, normally allocated on the heap.
- Variables `customer` and `customers` are **references** to objects; where a variable itself resides depends on context (local frame, field, or another structure).
- A local variable holding a reference does not mean **the entire object** is stored on the call stack.
- Two variables can reference the same object; setting one variable to `null` does not necessarily make the object unreachable if another reference remains.

Under HotSpot optimizations, the compiler can **eliminate allocations (scalar replacement), inline, or optimize object lifetimes** when it proves observable behavior does not change. Thus, "every `new` statement definitely creates a physical block on the heap" is a **simplified pedagogical model**, not a runtime optimization guarantee.

### 2.2. Primitive arrays and object arrays differ

~~~~java
int[] numbers = new int[1_000_000];
String[] names = new String[1_000_000];
~~~~

`numbers` represents an array of `int` values, whereas `names` represents an array of **references to Strings**. Creating the `names` array allocates only the array structure; it does not automatically create one million new String objects.

Objects also carry overhead such as headers, alignment, and padding, which vary by JVM, architecture, configuration, and active optimizations. Do not hardcode rules like "every object always has a 12-byte header" or "every reference is always 8 bytes." Java 27 includes HotSpot optimizations and options that keep these sizes **non-fixed across processes**.

### 2.3. GC cares about object *reachability*

Example:

~~~~java
import java.util.ArrayList;
import java.util.List;

List<byte[]> retained = new ArrayList<>();
retained.add(new byte[1024 * 1024]);

// The array is still reachable through retained.
retained.clear();

// If no other reference remains, the array may become
// eligible for GC reclamation.
~~~~

**GC is not required to reclaim immediately** after `clear()`, after a method returns, or after a variable is assigned null. "Eligible for reclamation" differs from "memory dropped on the chart in the next second." Moreover, the JVM may keep committed heap regions to **reuse** rather than immediately returning them to the OS.

Therefore:

- **Heap used** may drop after GC.
- **Heap committed** may not drop right away.
- **Process RSS** may stay high even after many objects are reclaimed.

Do not conclude "memory leak" solely because RSS does not drop after a `System.gc()` call.

### 2.4. What keeps objects alive unexpectedly?

| Reference holder | Example | Risk |
| --- | --- | --- |
| Long-lived collection | `static Map`, unbounded cache | Objects remain reachable |
| `ThreadLocal` | Large cache bound to long-lived threads | Data not released with request lifecycle |
| Listener/callback | Registered without unregistering | Object retained by publisher |
| Queue | Messages arrive faster than consumed | Payloads accumulate |
| Future/task | Callback or lambda capturing large data | Data lives until task/continuation is unreachable |
| Class loader | Class loader retains classes, resources, or object graphs | Class metadata and related objects may persist |
| Reference chain | Small object referencing a huge object graph | Retained size far larger than shallow size |

A **memory leak in Java** is usually not a "lost address that cannot be freed" as in native code, but **objects that remain reachable even though business logic no longer needs them**.

## 3. Heap organization and garbage collector boundaries

The heap is JVM-managed object space; region layout details depend on the **garbage collector** and configuration. Do not force a **Young/Eden/Survivor/Old** diagram onto every collector in Java 27:

- Some collectors are **generational**, distinguishing newly allocated objects from long-lived objects with corresponding collection policies.
- Some collectors organize the heap by **regions** or other internal structures; JMX-reported pool names may differ.
- Some collectors optimize for **pause latency**, while others prioritize **throughput**, footprint, or CPU cost.

Collectors such as G1, ZGC, Parallel GC, and Shenandoah differ in operational details and options. This lesson focuses on the **memory model**; choosing a collector should be based on the specific JDK/HotSpot build, workload, pause SLO, and empirical measurement rather than a fixed heap diagram.

### 3.1. `-Xms` and `-Xmx`

~~~~text
java -Xms256m -Xmx1g -jar app.jar
~~~~

- `-Xms` sets the **initial heap size** per HotSpot configuration.
- `-Xmx` sets the **maximum limit of the Java heap**.
- `-Xmx1g` does **not** limit the total RAM of the JVM process.
- Actual maximum heap size can also be affected by OS/container allocation limits, architecture, and other flags.

For example, `-Xmx1g` does not mean the process will use at most 1 GiB of RAM. Beyond the heap, there are stacks, metaspace, code cache, buffers, native libraries, GC internals, and other components.

### 3.2. Object lifetimes and GC frequency

An app creating many short-lived objects can run smoothly if GC reclaims them efficiently. Conversely, an app creating fewer objects while retaining a large graph in cache can keep the **live set** high and hard to reclaim.

When analyzing:

1. Check **post-GC live data**, not only peak heap used before GC.
2. Check **allocation rate** and which objects produce the most garbage.
3. Check long-lived object sets and **retained references**.
4. Correlate GC frequency/pauses with application response times and CPU.

Increasing `-Xmx` can help temporarily if the real workload genuinely requires a larger live set, but it **will not fix an unbounded collection**. Nor will it fix a native memory leak.

## 4. Stack and call frames: memory for method invocations

### 4.1. Each thread has its own execution context

A **stack frame** represents one method invocation's execution; it holds structures such as local variables, operand stack, and control information needed for execution per the JVM model.

~~~~java
static int doubleValue(int value) {
    int doubled = Math.multiplyExact(value, 2);
    return doubled;
}

static int calculate() {
    int input = 21;
    return doubleValue(input);
}
~~~~

When `calculate()` calls `doubleValue()`, there is a frame chain for the calls. When a method returns, its frame ends. **Where frames reside** and how frames are optimized are implementation details; the JVM is not required to place every local variable physically on a native stack block matching the diagram.

A reference-typed local variable can hold the logical address of a heap object; it **does not contain the whole object** simply because it sits in a frame.

### 4.2. Stack overflow

Recursion without a termination condition can leave the stack with no room for a new frame:

~~~~java
public class RecursionDemo {
    static void recurse() {
        recurse();
    }

    public static void main(String[] args) {
        // Illustrative only; do not invoke in a real application.
        // recurse(); // May throw StackOverflowError.
    }
}
~~~~

`StackOverflowError` typically reflects call depth exceeding the space available to the thread. It does not mean the Java heap is full. Common causes are infinite recursion, overly deep recursion, or abnormal call chains.

Prefer **fixing the algorithm**, adding base cases, or converting to an iterative traversal. Increasing stack size shifts the failure threshold without curing infinite recursion.

### 4.3. `-Xss` and platform thread limits

~~~~text
java -Xss1m -jar app.jar
~~~~

On HotSpot, `-Xss` configures the **Java thread stack size**; exact effect depends on OS/architecture and how the JVM implements threads. Do not treat it as the total memory allocated per thread. A thread also has JVM/OS structures, TLS, native library state, and other resources.

With many **platform threads**, stack costs and OS resources can become significant. If too many threads are created or the OS refuses stack/thread allocation, the JVM may encounter `OutOfMemoryError: unable to create native thread` (exact message may vary).

**Do not mechanically multiply** thread count by `-Xss` and call it exact RSS. A thread stack may reserve a large address range while committing only part of it; the OS also has guard pages, overcommit policies, and other memory areas.

### 4.4. Virtual threads in Java 27

Virtual threads became a **permanent feature in Java 21** and are present in Java 27. They do not hold a dedicated **native OS thread for their entire lifetime** like platform threads do. A virtual thread's stack can be represented by the JVM as **stack chunks managed on the Java heap**, especially when parked; while running, it mounts onto a carrier platform thread.

~~~~java
public class VirtualThreadExample {
    public static void main(String[] args) throws InterruptedException {
        Thread task = Thread.ofVirtual().start(() ->
                System.out.println(Thread.currentThread().isVirtual()));

        task.join(); // true is printed before main finishes.
    }
}
~~~~

Key points:

- A dedicated **fixed native OS stack** is not reserved per virtual thread as it is for a platform thread.
- Virtual thread stack chunks still **consume memory**, typically on the heap, and are still finite.
- Creating millions of virtual threads that each retain large object graphs or large `ThreadLocal`s can still exhaust resources.
- Virtual threads improve scalability for **I/O-bound waiting tasks**; they do not make CPU-heavy calculations run faster.

Do not use `-Xss` to estimate "each virtual thread takes 1 MiB of native stack"; virtual thread stacks differ fundamentally from platform thread stacks. Observe your actual workload and JVM.

## 5. Metaspace: class metadata in HotSpot

When the JVM loads and links classes, it stores structures representing **type definitions and class runtime metadata**: method and field descriptors, processed constant pools, and related VM metadata. In modern HotSpot, most of this class metadata is managed in **metaspace**, using native memory **rather than the Java heap**.

### 5.1. Metaspace differs from `Class<?>` objects

~~~~java
Class<?> type = String.class;
System.out.println(type.getName()); // java.lang.String
~~~~

`String.class` is a `java.lang.Class` object visible from Java, and this **Java object** follows corresponding object management rules. However, the **internal class metadata** HotSpot needs for execution is separate and resides in VM memory areas such as metaspace.

Do not equate these statements:

- "Every `Class<?>` object on the heap is the entirety of class metadata."
- "All class-related information lives off-heap."
- "Metaspace is where every instance of a class is created."

All three are wrong or misleading. Ordinary **object instances** belong to the heap; **HotSpot class metadata** belongs to metaspace; various other JVM structures have their own locations and lifecycles.

### 5.2. Is metaspace bounded?

HotSpot uses native memory to manage metaspace. That does not mean "infinite metaspace": it remains constrained by virtual address space, RAM, container, OS, and can be explicitly capped:

~~~~text
java -XX:MaxMetaspaceSize=256m -jar app.jar
~~~~

`-XX:MaxMetaspaceSize` sets HotSpot's maximum metaspace cap. **256 MiB is only an example**, not a universal default recommendation. If capped too low for class-heavy frameworks, the application may throw `OutOfMemoryError: Metaspace`.

Some HotSpot configurations also use **Compressed Class Space** for metadata associated with compressed class pointers when enabled, controlled by flags such as `-XX:CompressedClassSpaceSize`. **Do not mistake the reserved virtual address space of Compressed Class Space for actual RAM consumed.**

### 5.3. Class loading and unloading

A class can be loaded via a `ClassLoader`, and different class loaders can create distinct classes with the same binary name. The JVM can **unload classes** when reachability conditions and runtime rules are met; in many cases, the class loader and corresponding class graph must no longer be kept alive.

This does not happen the instant the last instance of a class disappears. If the application retains references to the `ClassLoader`, `Class<?>`, instances, threads/callbacks, or other structures, the class metadata must remain retained.

**Common sources of metaspace growth:**

- Frameworks generating dynamic classes, bytecode instrumentation, or proxies.
- Repeatedly creating new **ClassLoaders** per request/tenant/task without releasing them.
- Plugin/module redeploys where the old class loader is retained by caches, threads, listeners, or native resources.
- Large classpaths/modules where total loaded classes grow with functionality.

### 5.4. Example of an unintentionally retained class loader

~~~~java
import java.util.ArrayList;
import java.util.List;

final class LoaderRegistry {
    // Without an eviction policy, every added loader
    // remains reachable via this static collection.
    private static final List<ClassLoader> LOADERS = new ArrayList<>();

    static void register(ClassLoader loader) {
        LOADERS.add(loader);
    }
}
~~~~

This illustrates only the **reference retention pattern**; it does not create real class loaders or load classes. If the registry never removes old loaders, the JVM cannot treat those class loaders as unreachable. Yet a live loader **does not by itself prove a metaspace leak**: check loaded class counts, loader counts, footprint, and usage trends over time.

### 5.5. `PermGen` is historical knowledge, not current configuration

Very old Java documentation mentions `PermGen` or `-XX:MaxPermSize`. In **HotSpot Java 27**, those instructions are **not the modern way class metadata is managed**. Use metaspace, class-loading diagnostic tools, and current flags instead of trying to "increase PermGen."

## 6. Native memory: memory outside the Java heap

**Native memory** is a broad term covering memory regions allocated by the OS/HotSpot/libraries outside the Java heap, yet **not every region shares the same management API or release timing**.

### 6.1. Common native memory categories

| Category | Examples | What to observe |
| --- | --- | --- |
| JVM runtime | GC bookkeeping, compiler data, symbols, module structures | NMT / JFR / JVM tools |
| Class metadata | Metaspace and class space | Class loaders, VM.metaspace, NMT |
| Thread-related | Native stacks and OS thread structures | Platform thread count, NMT Thread, OS |
| Code cache | JIT-generated machine code | Code cache pools, JIT diagnostics |
| NIO buffers | `ByteBuffer.allocateDirect` | `BufferPoolMXBean`, direct memory limits |
| Memory-mapped files | `FileChannel.map` / file mappings | OS mappings, BufferPoolMXBean where applicable |
| Foreign memory | `Arena.allocate` | Scope/arena lifecycle and sizes |
| JNI/native libraries | `malloc`, C/C++ library structures | Native allocation profilers / OS |
| Shared libraries/mappings | Loaded library code and mapped pages | OS memory maps / RSS/PSS |

No single JDK metric automatically sums **every one** of these groups cleanly. A region may be counted differently across reporters or omitted by NMT if allocated outside HotSpot's internal tracking.

### 6.2. On-heap `ByteBuffer` vs. direct `ByteBuffer`

~~~~java
import java.nio.ByteBuffer;

ByteBuffer onHeap = ByteBuffer.allocate(1024);
ByteBuffer direct = ByteBuffer.allocateDirect(1024);

System.out.println(onHeap.isDirect()); // false
System.out.println(direct.isDirect()); // true

direct.putInt(0, 2026);
System.out.println(direct.getInt(0));  // 2026
~~~~

`ByteBuffer.allocate` uses a backing array **on the Java heap**, while `allocateDirect` creates a direct buffer whose backing storage usually resides in **native memory** off-heap. The `ByteBuffer` wrapper object itself remains a Java object whose reachability is managed by GC.

A direct buffer can benefit native I/O or avoid extra copies depending on driver, channel, and workload, yet it is **not automatically faster** for every operation. Allocating direct buffers can be more expensive, and reclaiming the backing memory follows its own mechanism/lifecycle.

### 6.3. `-XX:MaxDirectMemorySize` does not cap all native allocations

~~~~text
java -XX:MaxDirectMemorySize=256m -jar app.jar
~~~~

This HotSpot flag **caps a specific group of JDK direct-buffer memory allocations**. Do not rely on it as a total native memory limit for:

- Metaspace.
- Native thread stacks.
- Code cache or GC internal memory.
- Arbitrary JNI/C/C++ libraries.
- Foreign Memory API segments or mapped memory across all allocation paths.

When an app errors on direct buffer memory, inspect **buffer lifecycles, concurrent live buffer counts, buffer sizes, caches, or pooling**. Raising the limit without understanding retention patterns may only delay the crash.

### 6.4. Memory-mapped files

File-mapping APIs map file contents into the **process's address space**. This does not mean the entire file is immediately resident in RAM; the OS faults pages in on demand.

`FileChannel.map` and current mapping APIs have specific semantics for lifecycle, file modifications, access permissions, sync/flush, and OS limits. Do not add mapped file sizes into "heap used," and do not assume mapped size equals RSS at all times.

When diagnosing a process with **many mappings**, combine Java metrics with OS memory maps.

## 7. Foreign Function & Memory API: native allocation with explicit lifecycles

Java 27 includes the standard **Foreign Function & Memory API (FFM)** in package `java.lang.foreign`. Finalized in JDK 22, it models memory regions with `MemorySegment` and manages allocation/lifecycles via `Arena`. The example below covers **memory access** only, without calling functions from external native libraries.

### 7.1. A closeable `Arena`

Self-contained program, saved as `ForeignMemoryDemo.java`:

~~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class ForeignMemoryDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment data = arena.allocate(ValueLayout.JAVA_LONG);

            data.set(ValueLayout.JAVA_LONG, 0, 2026L);
            long value = data.get(ValueLayout.JAVA_LONG, 0);

            System.out.println(value); // 2026
            System.out.println(data.byteSize()); // 8
        }
        // Native regions managed by the arena are freed when
        // arena.ofConfined closes successfully.
    }
}
~~~~

**Benefit:** native regions have lifecycles **tied to a scope/arena**, rather than waiting for a wrapper object to be reclaimed by GC at an unspecified time. Inside `try-with-resources`, `Arena.close()` runs upon exiting the block.

Accessing a segment after its scope closes is invalid (typically throwing `IllegalStateException` per API contract). `MemorySegment` also performs bounds checks and access checks, eliminating many common native memory errors.

### 7.2. Four common arena types

| Arena | Lifecycle | Manual close? | Multi-thread access? |
| --- | --- | --- | --- |
| `Arena.ofConfined()` | Until closed; bound to owning thread | Yes | No, only the owning thread may access |
| `Arena.ofShared()` | Until closed | Yes | Yes, per shared scope contract |
| `Arena.ofAuto()` | Automatically reclaimed after unreachable, unspecified timing | No | Yes |
| `Arena.global()` | Unbounded; cannot be manually closed | No | Yes |

Do not use `Arena.global()` per large request expecting native regions to be reclaimed when the request completes: per API docs, memory allocated from the global arena **is never freed during the application's lifetime**. For data scoped to a defined task, prefer a closeable arena such as confined or shared depending on thread access.

### 7.3. `MemorySegment` does not automatically mean native

A `MemorySegment` can represent a **heap segment** backed by a Java array, or a **native segment** allocated via an arena. Example:

~~~~java
import java.lang.foreign.MemorySegment;

int[] values = {1, 2, 3};
MemorySegment heapSegment = MemorySegment.ofArray(values);

System.out.println(heapSegment.byteSize()); // 12
~~~~

`MemorySegment.ofArray(int[])` is **heap-backed**: it does not move the `int[]` array into native memory. To know where data resides, inspect how the segment was created and its properties/lifecycle, not just its class name.

### 7.4. Native allocations still need bounds

FFM provides lifecycle control and bounds checks; it **does not make native RAM infinite** or prevent exhaustion if an application allocates too many concurrent regions. Always:

- Bound byte counts allocated from untrusted input.
- Tie closeable arenas cleanly to request/task lifecycles.
- Never share a confined arena across threads.
- With shared arenas, synchronize concurrent reads/writes if mutating shared data.
- Track reachable segments and open native regions.
- When calling native functions, evaluate access permissions, ABI, and library lifecycles separately.

## 8. Code cache, class space, and other JVM structures

Beyond heap/stack/metaspace/direct memory, HotSpot requires regions for the compiler, GC, and runtime.

### 8.1. Code cache

HotSpot's JIT compiles hot methods into **machine code**. That machine code and associated execution structures reside in the **code cache**, not the ordinary Java heap.

A process with stable `heap used` whose code cache grows during warm-up is normal. If the code cache hits its limit, compilation/optimization performance can suffer; inspect JIT and code cache metrics rather than blaming the heap.

HotSpot flags can adjust code cache limits, but default caps should not be copied blindly across workloads. The JVM applies ergonomics per JDK/architecture and configuration; measure in your real environment.

### 8.2. Memory for GC and compiler

Garbage collectors need internal structures to manage the heap, such as card tables, remembered sets, and tracing metadata; the JIT compiler also needs working memory. These regions contribute to the **JVM's native memory footprint**, yet not all of them appear under JMX "non-heap used."

When total RSS far exceeds committed heap, inspect **GC internals, compiler, thread stacks, and native libraries**, rather than only raising/lowering `-Xmx`.

### 8.3. JNI and external libraries

Native libraries can call `malloc`, map files, spawn threads, or maintain C/C++ caches. Much of this allocation sits **outside HotSpot Native Memory Tracking**. Thus, a "flat" NMT report does not prove there is no native memory leak if the app uses JNI, FFM, or other native libraries.

In such cases, inspect **OS memory metrics**, memory maps, and appropriate native profilers. Do not substitute a Java heap dump when symptoms clearly lie off-heap.

## 9. Used, committed, reserved, max, and RSS: five distinct numbers

Misreading these five numbers causes many false diagnoses in JVM operations.

| Term | Approximate meaning | What **not** to infer |
| --- | --- | --- |
| **Used** | Memory currently occupied by objects/structures under a given metric | Not every byte is business-required live data |
| **Committed** | Capacity the JVM/OS has committed for use by that region | Does not mean all pages are resident in physical RAM |
| **Reserved** | Virtual address space set aside for potential future use | Does not mean RSS or memory quota has been consumed |
| **Max** | Configured/ergonomic ceiling for a region; may be undefined | Not a cap for the entire process |
| **RSS** | *Resident Set Size*: process pages resident in RAM according to the OS | Neither equal to heap used nor necessarily equal to total NMT committed |

Some tools also report **PSS** (*Proportional Set Size*) to apportion shared memory. In containers, **cgroup** memory accounting matters too: metrics may include page cache or shared pages depending on definitions and OS.

### 9.1. Example interpreting heap memory usage

Suppose JMX reports:

~~~~text
Heap:
  used      = 420 MiB
  committed = 768 MiB
  max       = 1024 MiB

OS:
  RSS       = 1.3 GiB
~~~~

Correct interpretation:

- The JVM measures roughly **420 MiB heap used** at sampling time.
- The heap has roughly **768 MiB committed** ready for allocations.
- Maximum heap limit is roughly **1 GiB**.
- The process has roughly **1.3 GiB of resident pages** per the OS RSS definition.
- The difference **cannot** immediately be blamed on metaspace or a leak: other regions, shared mappings, and measurement differences contribute.

**Do not calculate "RSS - heap used = native leak"** and close the ticket. Collect NMT, OS metrics, buffer pools, class loader, and thread stats to break it down further.

### 9.2. NMT `reserved` vs. `committed`

HotSpot can **reserve** a large virtual address range for the Java heap while **committing** only a smaller fraction for immediate use. In NMT reports, reserved and committed represent two distinct states. A multi-GiB reserved mapping **does not mean multi-GiB physical RAM is consumed**.

Similarly, class space may reserve a large range for address layout convenience while committed usage remains small. Inspect per-category committed values and growth trends rather than total reserved alone.

### 9.3. Memory budgeting for containers

Suppose a container has a **2 GiB** limit. An illustrative mental breakdown is:

~~~~text
Process / container limit
    |
    +-- Max heap, e.g. 1 GiB
    +-- Metaspace / class metadata
    +-- Platform thread stacks
    +-- Code cache and JIT
    +-- GC internals
    +-- Direct buffers, mapped memory
    +-- Native libraries / Foreign Memory
    +-- OS overhead and headroom
~~~~

Never set `-Xmx2g` in a 2 GiB container expecting everything else to cost zero memory. Nor is there a universal formula like "heap is always 70% of container" for every app. Measure representative load, peak memory, platform thread count, class loading, and direct memory to leave adequate headroom.

On modern HotSpot, container-aware ergonomics can size the heap from environment limits; if you set `-Xmx` explicitly, validate that choice with real metrics.

## 10. Common memory errors and areas to investigate

### 10.1. `OutOfMemoryError` has more than one form

Different error messages point to different areas. Never rely solely on an exact message string, as wording can vary by JDK, GC, OS, and failure context.

| Common symptom / message | Priority investigation path |
| --- | --- |
| `OutOfMemoryError: Java heap space` | Heap used/live set, retention via collections/caches, allocation rate, `-Xmx` |
| `OutOfMemoryError: GC overhead limit exceeded` | GC spending excessive effort reclaiming too little heap; depends on collector/flags |
| `OutOfMemoryError: Requested array size exceeds VM limit` | Requested array size exceeds VM execution limit, not just missing RAM |
| `OutOfMemoryError: Metaspace` | Class metadata, class loaders, dynamic class generation, metaspace cap |
| `OutOfMemoryError: Compressed class space` | Class space for compressed pointers if enabled |
| `OutOfMemoryError: Cannot reserve... / native allocation failed` | Virtual address space, RAM/container/OS limits, native malloc/mmap |
| `OutOfMemoryError: unable to create native thread` | Platform threads/OS resource limits, stack memory, process/thread quotas |
| `OutOfMemoryError: Cannot reserve ... direct buffer memory` | Direct buffer count and sizes, direct memory cap, lifecycle |
| `StackOverflowError` | Method call/recursion depth, stack size; not inherently heap exhaustion |
| Process killed by OS/container without Java OOME | Cgroup/RSS/OS OOM event, total footprint, kernel logs, native memory |

**Note:** `OutOfMemoryError` is an `Error` typically indicating the JVM lacks resources to continue normally. Avoid writing a broad `catch (OutOfMemoryError)` that "allocates more objects to log" or continues business transactions as if nothing happened; recoverability depends on real state and infrastructure.

### 10.2. Case 1: Heap used grows without recovering

Investigation steps:

1. Observe post-GC heap used across cycles, not just peaks between GCs.
2. Record allocation rate and traffic peaks.
3. Inspect class histograms/heap dumps in an authorized environment.
4. Trace **GC roots** and retention paths.
5. Focus on **retained size** of object graphs, not only shallow size of individual instances.

For instance, a few-KB `HashMap` can retain millions of large objects. A histogram shows which types occupy space, while tracing reference paths in a heap dump reveals **what keeps them alive**.

### 10.3. Case 2: Heap stable, RSS growing

Areas to check:

- Direct/mapped buffer pools and native allocations.
- Platform thread count and stack memory.
- Class loading/metaspace and code cache.
- Native library/FFM allocations.
- File mappings, page cache, shared mappings, and OS allocator behavior.
- Whether NMT committed is rising or flat.

If NMT shows no matching growth, investigate **allocations outside NMT's scope** and OS metrics. Knowing `-Xmx` is below RSS is not enough to identify the culprit.

### 10.4. Case 3: Metaspace grows after every redeploy

Check:

- Counts of new and old class loaders.
- Whether class unloading occurs.
- Threads, listeners, executors, or static caches retaining old class loaders.
- Whether `ServiceLoader`, plugin registries, framework proxies, or bytecode generators continuously create classes.
- Metaspace state **after class loaders become unreachable**, not merely during warm-up.

Do not assume raising `MaxMetaspaceSize` fixes a classloader leak: it may simply let the process run longer before hitting the same failure.

## 11. Observing memory with Java Management APIs

`java.lang.management` provides standard MXBeans to read metrics directly from **the running JVM itself**. These measurements work well for baseline telemetry, though they are not a full native profiler.

### 11.1. `MemoryMXBean`

~~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean bean = ManagementFactory.getMemoryMXBean();

MemoryUsage heap = bean.getHeapMemoryUsage();
MemoryUsage nonHeap = bean.getNonHeapMemoryUsage();

System.out.println("Heap used bytes: " + heap.getUsed());
System.out.println("Heap committed bytes: " + heap.getCommitted());
System.out.println("Heap max bytes: " + heap.getMax());
System.out.println("Non-heap used bytes: " + nonHeap.getUsed());
~~~~

`MemoryUsage` properties:

| Getter | Meaning |
| --- | --- |
| `getInit()` | Initial memory requested; may be undefined |
| `getUsed()` | Current amount used per the memory pool definition |
| `getCommitted()` | Amount committed for JVM use |
| `getMax()` | Maximum limit; may return **`-1`** if undefined |

**Do not graph max = -1 bytes** as an actual negative byte count. `-1` denotes "undefined" in memory management APIs.

### 11.2. `MemoryPoolMXBean`: individual JVM pools

~~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage usage = pool.getUsage();
    if (usage != null) {
        System.out.printf(
                "%s (%s): used=%d, committed=%d%n",
                pool.getName(),
                pool.getType(),
                usage.getUsed(),
                usage.getCommitted());
    }
}
~~~~

Pool names like "G1 Eden Space," "Metaspace," or "CodeHeap ..." **are not a portable contract** across all JVMs/collectors. To collect metrics, inspect pool types, runtime-exposed names, and environment config; avoid hardcoding pool names across arbitrary Java processes.

### 11.3. `BufferPoolMXBean`: direct and mapped buffers

~~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {

    System.out.printf(
            "%s: count=%d capacity=%d bytes used=%d bytes%n",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity(),
            pool.getMemoryUsed());
}
~~~~

`BufferPoolMXBean` can expose `direct` or `mapped` pools. `getMemoryUsed` is an **estimate**, may differ from `getTotalCapacity` due to alignment, allocators, or implementation traits, and can return `-1` if unavailable.

Do **not** interpret the sum of `getMemoryUsed` across buffer pools as total off-heap native usage. It does not sum FFM/JNI allocations, metaspace, stacks, and code cache.

### 11.4. `ThreadMXBean` and thread counts

~~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads = ManagementFactory.getThreadMXBean();
System.out.println("Live monitored threads: " +
        threads.getThreadCount());
~~~~

Traditional `ThreadMXBean` metrics are not guaranteed to reflect **all virtual threads** as you might expect. For virtual-thread-heavy workloads, add virtual-thread-aware tools and events such as `jcmd Thread.dump_to_file`, JFR, or scheduler management interfaces when appropriate.

## 12. Self-contained memory inspection program

The example below only reads metrics without forcing GC or allocating giant arrays. Save as `JvmMemoryOverview.java`:

~~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

public class JvmMemoryOverview {

    private static String mib(long bytes) {
        return bytes < 0
                ? "n/a"
                : String.format("%.1f MiB", bytes / 1_048_576.0);
    }

    private static void printUsage(String label, MemoryUsage usage) {
        System.out.printf(
                "%s: used=%s committed=%s max=%s%n",
                label,
                mib(usage.getUsed()),
                mib(usage.getCommitted()),
                mib(usage.getMax()));
    }

    public static void main(String[] args) {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();

        System.out.println("=== JVM memory snapshot ===");
        printUsage("Heap", memory.getHeapMemoryUsage());
        printUsage("Non-heap", memory.getNonHeapMemoryUsage());

        System.out.println("=== JVM memory pools ===");
        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {

            MemoryUsage usage = pool.getUsage();
            if (usage != null) {
                printUsage(pool.getName(), usage);
            }
        }

        System.out.println("=== Buffer pools ===");
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(
                        BufferPoolMXBean.class)) {

            System.out.printf(
                    "%s: count=%d used=%s capacity=%s%n",
                    pool.getName(),
                    pool.getCount(),
                    mib(pool.getMemoryUsed()),
                    mib(pool.getTotalCapacity()));
        }

        Runtime runtime = Runtime.getRuntime();
        System.out.println("=== Runtime ===");
        System.out.println("Heap max via Runtime: " +
                mib(runtime.maxMemory()));
    }
}
~~~~

Run the example (requires JDK 27 installed and on `PATH`):

~~~~text
javac JvmMemoryOverview.java
java -Xms128m -Xmx512m JvmMemoryOverview
~~~~

**Do not be surprised** if pool names/values differ across machines, runs, or collectors. Even `-Xmx512m` does not guarantee `getMax()` or the sum of pools equals one exact MiB figure after rounding and internal constraints.

### 12.1. Why not call `System.gc()` to "measure accurately"?

`System.gc()` is a **request** to the JVM to perform GC, not a guarantee that the heap will reach a desired state immediately upon return. The JVM/collector/flags may decide otherwise, and explicit GC calls can hurt production latency.

When gathering metrics for investigation, prefer **time series**, GC logs, and JFR rather than calling `System.gc()` repeatedly to decide whether a memory leak exists.

## 13. Monitoring HotSpot with `jcmd`, NMT, GC logs, and JFR

Java 27 provides official diagnostic tools. Pick the right tool for the question:

| Question | Appropriate tool |
| --- | --- |
| What are the current heap size and usage? | `jcmd <pid> GC.heap_info`, MXBeans |
| Which object types occupy the most heap? | `GC.class_histogram` or controlled heap dump |
| Why are objects still alive? | Heap dump + GC roots/retained paths analyzer |
| Which class loader is growing metaspace? | `VM.metaspace`, `VM.classloader_stats` |
| Which subsystem is growing HotSpot native memory? | NMT `summary` / `summary.diff` |
| Are there many platform/virtual threads? | `Thread.dump_to_file`, JFR, OS metrics |
| What are GC pauses and allocation rates? | Unified GC logging, JFR |
| RSS grows while NMT does not explain it? | OS/process memory maps, native profiler |

`jcmd` commands require appropriate permissions and normally must run in the **same host/container context** or an environment allowed to attach to the target JVM. Exact syntax can be checked via `jcmd <pid> help` and `jcmd <pid> help <command>`.

### 13.1. Finding the PID and checking the heap

~~~~text
jcmd -l
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
~~~~

`<pid>` in the docs is a placeholder to replace with the **real PID**. Do not paste `<` and `>` literally into the terminal. In containers, the host PID and container-namespace PID may differ.

Some diagnostic commands carry **Medium or High** impact, so evaluate carefully in production and never run them in unconstrained loops.

### 13.2. Inspecting metaspace and class loaders

~~~~text
jcmd <pid> VM.metaspace basic
jcmd <pid> VM.classloader_stats
~~~~

`VM.metaspace basic` reports basic metaspace stats. For deeper inspection, options like `show-loaders` exist; read `jcmd <pid> help VM.metaspace` to select precisely and evaluate command cost.

~~~~text
jcmd <pid> VM.metaspace show-loaders
~~~~

Note that "having many class loaders" does not automatically prove a leak. Compare across multiple timestamps and check which loaders are expected to stay alive over the application lifecycle. Framework, module, proxy, and application-server class loaders can be completely normal.

### 13.3. Native Memory Tracking (NMT)

**NMT** is a **HotSpot VM** feature for tracking JVM internal allocations. It must be enabled at JVM startup:

~~~~text
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~~

Or with finer detail:

~~~~text
java -XX:NativeMemoryTracking=detail -jar app.jar
~~~~

NMT is **off** by default. While running, inspect with:

~~~~text
jcmd <pid> VM.native_memory summary scale=MB
~~~~

Take a baseline and compare after a load interval:

~~~~text
jcmd <pid> VM.native_memory baseline

# Run controlled workload in an authorized environment.

jcmd <pid> VM.native_memory summary.diff scale=MB
~~~~

**Important NMT limitations:**

- Tracks **HotSpot/JVM** internals; does not cover all native allocations from code outside the JVM, such as many JNI libraries and native allocations in JDK class libraries.
- Does not replace OS-provided RSS/PSS metrics or memory maps.
- Does not report exact byte counts of a Java object graph; heap dumps and heap profilers suit that question better.
- Adds overhead. Oracle notes NMT can add roughly **5–10%** overhead depending on environment; use cautiously in production.
- Can be **turned off** via tooling, but cannot be enabled from an off state via `jcmd` on a process started without it.

`summary` breaks down categories like Java Heap, Class, Thread, Code, GC, Compiler, and Internal. `detail` adds call sites/regions at higher cost.

### 13.4. Reading an NMT report properly

**Illustrative example, not standard output from every JVM:**

~~~~text
Total: reserved=5000MB, committed=1000MB
  Java Heap  (reserved=3072MB, committed=600MB)
  Class      (reserved=1000MB, committed=100MB)
  Thread     (reserved=350MB, committed=50MB)
  Code       (reserved=250MB, committed=80MB)
  GC         (reserved=..., committed=...)
  ...
~~~~

Interpretation:

- "Java Heap reserved 3 GiB" **does not mean the heap uses 3 GiB of RAM**.
- "Class reserved 1 GiB" may include reserved class space; check committed and per-loader breakdown.
- "Thread reserved 350 MiB" does not mean 350 MiB of physical RAM is used for stacks.
- "Total committed 1 GiB" **is not** an exact equivalent of RSS.

Focus on **growth over time per category** correlated with workload events. Rapid growth in Class points to class loaders; growth in Thread points to thread lifecycles; flat NMT alongside rising RSS calls for investigating allocations outside NMT/OS mappings.

### 13.5. Java Flight Recorder (JFR)

**JFR** is a JDK profiling/diagnostics tool that captures events such as GC, allocation pressure, class loading, thread activity, and runtime behavior with configuration-dependent overhead.

Example bounded recording (run only on authorized JVMs):

~~~~text
jcmd <pid> JFR.start name=memory-check settings=profile duration=60s filename=memory-check.jfr
~~~~

Open the file in a JFR-capable analyzer such as **JDK Mission Control** or compatible readers. Specific events depend on recording configuration, JVM, and JDK build; do not assume every event type is recorded at the same granularity.

**JFR files can contain sensitive data**: class names, stack traces, file paths, and application metadata. Apply appropriate retention, access controls, and cleanup.

### 13.6. Unified GC logging

HotSpot supports tag/level-based logging. Example configuration for GC observation:

~~~~text
java -Xlog:gc*=info:file=gc.log:time,uptime,level,tags -jar app.jar
~~~~

This is a sample configuration, not a universal optimum. Log volume depends on tags and levels; overly verbose logging can create heavy file/I/O overhead. For long-running processes, configure rotation and retention per operational needs.

GC logs help answer:

- Does GC happen frequently?
- How do pre-GC and post-GC heap sizes trend?
- Are there long pauses or allocation pressure?
- Does post-GC live data climb across cycles under constant load?

GC logs **do not show reference chains** keeping objects alive; use heap dumps/heap profilers when investigating retained objects.

### 13.7. Histograms and heap dumps

~~~~text
jcmd <pid> GC.class_histogram
jcmd <pid> GC.heap_dump /secure-diagnostics/app-heap.hprof
~~~~

**Operational warnings:**

- `GC.class_histogram` has high impact and may coordinate with GC depending on options/implementation.
- `GC.heap_dump` has **High** impact; per Java 27 documentation, by default it may trigger a full GC before writing the dump unless `-all` is used. Consider latency and disk space.
- Heap dumps can be huge and contain **all object contents**: personal data, tokens, passwords, payloads, and secrets in the heap. Write only to secure locations.
- Never treat a heap dump as an "application backup" for restoring business state.

If the JVM was killed by the OS before producing a heap dump, also inspect container OOM events and OS metrics. Enabling failure diagnostics must align with operational permissions, disk quotas, and data policies.

### 13.8. Inspecting virtual threads

Java 27 `jcmd` can emit thread dumps including virtual threads:

~~~~text
jcmd <pid> Thread.dump_to_file -format=plain threads.txt
~~~~

For JSON output:

~~~~text
jcmd <pid> Thread.dump_to_file -format=json threads.json
~~~~

`Thread.print` emphasizes platform threads and mounted virtual threads, whereas `Thread.dump_to_file` provides a listing better suited for analyzing large numbers of virtual threads. With huge thread counts, output files can also be large and contain sensitive names/stack traces.

## 14. Example: observing how retaining data grows the heap

The small program below illustrates **retention** at the Java level. It intentionally allocates a **bounded** amount of data and then drops the references:

~~~~java
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;

public class HeapRetentionDemo {
    private static final List<byte[]> CACHE = new ArrayList<>();

    private static long heapUsed() {
        return ManagementFactory.getMemoryMXBean()
                .getHeapMemoryUsage()
                .getUsed();
    }

    public static void main(String[] args) {
        System.out.println("Before: " + heapUsed());

        for (int i = 0; i < 8; i++) {
            CACHE.add(new byte[1024 * 1024]);
        }

        System.out.println("Retained: " + heapUsed());
        System.out.println("Entries: " + CACHE.size()); // 8

        CACHE.clear();
        System.out.println("After clear: " + heapUsed());
    }
}
~~~~

Run in a test environment:

~~~~text
javac HeapRetentionDemo.java
java -Xmx128m HeapRetentionDemo
~~~~

**Do not expect** the three heap used values to rise/drop by exactly 8 MiB. The JVM holds other objects, and GC timing is non-deterministic. Key points of the exercise:

- While `CACHE` holds the arrays, they remain reachable.
- After `CACHE.clear()`, if no aliases remain, they become eligible for GC reclamation.
- Not seeing used/RSS drop immediately does not prove they are still reachable.
- If the application **keeps appending** to an unbounded static cache, the live set can grow continuously.

Do not call `System.gc()` in a production loop to force heap reduction after each request. Design caches with **size bounds, lifetimes, and eviction policies**, rather than relying on GC to manage business logic.

## 15. A practical step-by-step diagnostic workflow

Suppose an alert reports "container memory near 95%," while the heap chart sits around 60% of `-Xmx`.

### Step 1 — Classify the signals

Record:

- Actual JDK and JVM implementation/version.
- Container/VM memory limit, RSS, page cache, cgroup events.
- `-Xms`, `-Xmx`, `-Xss`, metaspace/direct-memory flags.
- Platform thread count, virtual threads (if observable), class loaders.
- Post-GC heap used/committed and GC behavior.

**Do not** raise `-Xmx` immediately when the alert is about total RSS/cgroup memory; growing the heap can get the process killed sooner.

### Step 2 — Check if heap limits are being hit

If post-GC heap approaches the ceiling and the live set grows, prioritize heap dumps/histograms and object reachability. If heap used/committed is flat, do not stop at heap analysis.

### Step 3 — Inspect NMT and native metrics

If NMT is enabled, collect `summary` and `summary.diff`. Compare Class/Thread/Code/GC and other categories against `BufferPoolMXBean` and OS metrics. If NMT is off, note this limitation and plan a controlled restart with NMT enabled if needed.

### Step 4 — Narrow down by subsystem

- Growing **Class** → class loaders, proxies/dynamic code, metaspace.
- Growing **Thread** → platform thread creation, executor lifecycles, and stacks.
- Growing **direct buffers** → I/O buffers, pooling, retained references, and caps.
- Growing **heap live set** → object graphs and GC roots.
- NMT does not explain RSS → JNI, FFM, native libraries, OS mappings/allocators.

### Step 5 — Form a testable hypothesis

For example: "Over 30 minutes, platform thread count rises from 100 to 2,000 alongside rising NMT Thread committed." That is testable via thread dumps, executor lifecycles, and simulated load.

Avoid vague hypotheses like "Java GC isn't working well" without supporting metrics.

### Step 6 — Test a change in a representative environment

Fix retention sources, close native resources, bound concurrency, or tune the right memory area, then rerun a comparable load test. Compare:

- Steady-state and peak memory footprint.
- Latency/pauses, CPU, and throughput.
- Live set and NMT/RSS trends.
- Open resource counts after load stops.

**The goal is not to force every memory chart back to 0**, but to verify memory and resources remain **bounded under load**, do not grow unboundedly, and stay within container budgets.

## 16. Getting the relationships between heap, stack, and metaspace right

### 16.1. Object, local variable, and static field example

~~~~java
import java.util.List;

public class ReferenceModel {
    private static List<String> catalog = List.of("A", "B");

    static void process() {
        String value = new String("item");
        printValue(value);
    }

    static void printValue(String text) {
        System.out.println(text);
    }
}
~~~~

**Explanation under the standard model:**

- `ReferenceModel` is loaded by the JVM; HotSpot stores **class metadata** in structures such as metaspace.
- `catalog` is a **static field** belonging to the class's state; its value references a `List` object. Do not conclude "static fields and the entire List live inside metaspace."
- `process()` creates a local reference `value`. The `String` object follows Java's object model; the runtime may optimize allocation when valid.
- `printValue(text)` receives a reference; it does not automatically clone the `String` before printing.
- When the frame exits, the frame's local reference no longer persists across that frame, yet the object may still be retained by **another reference**.

Under JIT optimization, the compiler can eliminate or transform unobservable allocations/frames, so do not infer exact physical byte placement from Java syntax.

### 16.2. Static fields can cause both a heap leak **and** indirect metaspace retention

If a `static List<ClassLoader>` retains every loaded loader, it can:

1. Consume **heap** for the collection and referenced objects.
2. Keep class loaders reachable.
3. Prevent corresponding class metadata from becoming **eligible for unloading**, keeping metaspace occupied.

Thus, rising heap and rising metaspace can share **the same root cause**: unmanaged class loader lifecycles. Trace root references rather than treating both areas as completely unrelated.

### 16.3. The stack is not "where all primitives live"

Simplified explanations sometimes say "primitives live on the stack, objects on the heap." That statement is **inaccurate**:

~~~~java
record Sample(int count, long total) {
}

Sample value = new Sample(3, 10L);
int[] counts = new int[] {1, 2, 3};
~~~~

The `int` and `long` fields reside inside the `Sample` object's data structure per the object model, while the array's `int` elements reside inside the **Java array**. They do not move onto the platform stack simply because they are primitives.

Stack frames hold **local/operand values** for method execution, which may be primitives or references. Actual storage for a variable may be optimized into registers or other structures by the JIT.

## 17. Testing and observing edge cases

### 17.1. Scenario table

| Scenario | What to observe | Valid conclusion |
| --- | --- | --- |
| Create many short-lived objects and discard | Heap allocation, GC logs | High allocation rate is not necessarily a leak |
| `static List` retains growing arrays | Post-GC heap, retained size | Leak risk from retained references |
| Increase `-Xmx` yet RSS still exceeds quota | OS/cgroup, NMT, pools | Quota too low or native usage needs analysis |
| Spawn many platform threads | Thread count, NMT Thread, OS quota | May exhaust OS threads/native stacks |
| Spawn many I/O-waiting virtual threads | Heap, virtual thread count, ThreadLocal objects | Virtual threads are cheaper, not free |
| Create many ClassLoaders and retain references | Metaspace, classloader stats | Metadata cannot unload |
| Allocate many direct buffers and retain references | BufferPoolMXBean, direct memory pressure | Heap wrapper size does not reflect backing size |
| Allocate many Arena.ofConfined and forget close | Native allocation trend | Must manage lifecycle and close |
| Allocate continuously with Arena.global | Native memory and process RSS | No explicit close mechanism to free those regions |
| Heap used drops after GC yet RSS stays flat | Heap committed, OS metrics | Does not prove a leak |
| NMT flat yet RSS grows | OS maps, third-party JNI, mapped memory | NMT does not cover all native sources |
| Java process killed by container with no Java exception | cgroup OOM event, kernel logs | Likely OS-level kill, not Java heap OOME |

### 17.2. Do not trigger OOME as a production exercise

To understand OOME, **there is no need** to run `while (true) { list.add(new byte[...]); }` on a real system. Lessons should prioritize **models and diagnostic tools**. If simulating in a classroom setting, use an isolated sandbox with small quotas, telemetry, and clear termination safeguards—never on production or critical machines.

### 17.3. Dump files carry security risks

Heap dumps, core dumps, JFR files, and some thread dumps can contain system details or personal data. Before creating one:

- Choose a path with sufficient space and permissions restricted to operators.
- Minimize tokens, secret keys, or user contents appearing in artifacts where possible.
- Never post raw dumps in public chat channels, unrestricted bug trackers, or source repositories.
- Establish retention, cleanup, and secure transfer procedures.

If a dump significantly impacts latency, weigh maintenance windows and performance budgets. Never run High-impact commands blindly in production merely because they appear in examples.

## 18. Common misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| `-Xmx` is total RAM the JVM can use | The JVM also uses stacks, metaspace, code cache, native memory | Budget for the entire process/container |
| Every primitive lives on the stack | Primitives can be fields/array elements on the heap | Distinguish local values from data structures |
| Every `new` must allocate a physical object on the heap | The JIT can optimize allocations away | Use the semantic model; measure at runtime |
| Setting a local reference to null frees the object instantly | Other aliases may exist or GC has not run | Consider reachability and GC lifecycles |
| When heap used drops, RSS must drop too | JVM/OS may retain committed pages | Distinguish used, committed, RSS |
| Compressed Class Space reserved 1 GiB means 1 GiB RAM used | Reserved is virtual address space | Inspect committed/used |
| Non-heap MXBean equals all native memory | Excludes allocations outside JVM memory pools | Combine NMT and OS metrics |
| NMT measures all JNI and native libraries | NMT tracks mainly HotSpot internals | Use native profilers and memory maps if needed |
| Metaspace holds all static objects | Static fields can reference objects on the heap | Separate class metadata from object graphs |
| Java 27 still needs `MaxPermSize` | PermGen is an obsolete HotSpot concept | Use modern metaspace |
| Many classes means a definite leak | Could be normal initialization | Watch trends and class loader lifecycles |
| Virtual threads use no stack memory | Stacks are managed differently from platform threads, not free | Track stack chunks and task-retained objects |
| `-Xss1m` means each virtual thread uses 1 MiB native RAM | Virtual threads do not hold dedicated OS stacks permanently | Do not estimate like platform threads |
| DirectByteBuffer has a heap wrapper so all data is on heap | Backing storage can be in native memory | Check BufferPoolMXBean and native usage |
| `MaxDirectMemorySize` limits all native memory | Governs only certain direct buffer allocations | Track FFM/JNI/stacks/metaspace separately |
| `Arena.global()` frees automatically when the method exits | Global arena has an unbounded lifetime | Use an appropriately scoped arena |
| `System.gc()` fixes memory leaks | Does not fix whatever retains the objects | Trace GC roots/retained paths |
| Heap dumps are always cheap and harmless | Can pause the app, produce huge files, and expose secrets | Assess impact and access controls |
| Raising memory limits always cures OOME | Leaks and other limits persist | Identify the right region and fix root cause |

## 19. Guide to selecting diagnostic steps

| Primary symptom | Priority steps |
| --- | --- |
| `Java heap space` | GC logs → histogram/heap dump → GC roots and cache lifecycle |
| `Metaspace` | `VM.metaspace` → `VM.classloader_stats` → classloader retention analysis |
| Native thread creation failure | Thread counts/dumps → executor lifecycle → OS/thread quotas |
| Direct buffer pressure | `BufferPoolMXBean` → I/O buffer lifecycle → direct memory cap |
| High RSS, stable heap | NMT + OS metrics → stacks, code, FFM/JNI, memory maps |
| High GC pauses | JFR/GC logs → allocation/live set → collector/workload tuning |
| Cgroup OOM kill | Container events + RSS + peak workload → process memory budget |
| Suspected mapped memory growth | Buffer pools + OS maps → file channel/mapping lifecycle |
| Many virtual threads | Thread dump/JFR → task lifecycle, ThreadLocal, request fan-out |

### Java 27 memory operations checklist

- [ ] Know the exact JVM implementation and JDK version running.
- [ ] Distinguish heap, native stacks, metaspace, code cache, and direct/foreign memory.
- [ ] Configure `-Xms` and `-Xmx` from process/container budgets, not guesswork.
- [ ] Set sensible bounds on platform threads, connection pools, queues, and buffer caches.
- [ ] Know how to read JMX `MemoryMXBean`, `MemoryPoolMXBean`, and `BufferPoolMXBean`.
- [ ] Do not treat `non-heap used` as total native RAM.
- [ ] Distinguish used/committed/reserved/max/RSS and track trends over time.
- [ ] Configure appropriate GC logging/JFR for the operating environment.
- [ ] When NMT is needed, **enable it at startup** and account for its overhead.
- [ ] Use `VM.metaspace` and classloader diagnostics when class metadata grows.
- [ ] Check platform thread counts and OS limits on native thread creation failures.
- [ ] For virtual threads, never assume fixed native stacks or zero memory cost.
- [ ] For direct buffers and FFM arenas, enforce lifecycle policies and allocation bounds.
- [ ] For native libraries, remember NMT may not capture all allocations.
- [ ] Do not rely on `System.gc()` to release business resources.
- [ ] Take dumps only on authorized processes and handle files under security policies.
- [ ] Base leak conclusions on **time-series data and retaining reference paths**, not one snapshot.

## 20. Official references

- [Java SE 27 — Java Virtual Machine / Troubleshooting Memory Leaks](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshooting-memory-leaks.html): memory error types, heap/metaspace, and investigation guides.
- [Java SE 27 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/27/vm/native-memory-tracking.html): NMT scope, reserved/committed, `summary`, `detail`, `baseline`, and tracking limits.
- [Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-Xms`, `-Xmx`, `-Xss`, metaspace/direct-memory flags, and unified logging.
- [Java SE 27 — The jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `GC.heap_info`, `GC.heap_dump`, `GC.class_histogram`, `VM.metaspace`, `VM.native_memory`, `Thread.dump_to_file`, and JFR.
- [Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): platform vs. virtual threads, carriers, diagnostics, and lifecycles.
- [Java SE 27 — MemoryMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryMXBean.html) and [MemoryUsage](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryUsage.html): heap/non-heap management metrics.
- [Java SE 27 — MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html): JVM-exposed memory pools.
- [Java SE 27 — BufferPoolMXBean](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/BufferPoolMXBean.html): direct/mapped buffer pool statistics.
- [Java SE 27 — ByteBuffer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/ByteBuffer.html): `allocate`, `allocateDirect`, and direct buffers.
- [Java SE 27 — Arena](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html): managing scope/lifecycle of memory segments.
- [Java SE 27 — MemorySegment](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html): heap/native segments, bounds/lifetime checks.

**Conclusion:** When analyzing the **Java 27** JVM, begin by **classifying memory regions** before adjusting flags. The **heap** holds most object data; the **stack** is tied to method execution and modeled differently between platform and virtual threads; **metaspace** stores HotSpot class metadata; and **native memory** covers buffers, code cache, GC/runtime structures, native stacks, and other off-heap allocations. The figures **used, committed, reserved, and RSS** are not interchangeable. Troubleshooting effectively requires combining GC/JMX/JFR, NMT, `jcmd`, and OS metrics, then fixing the **source of retention or excessive allocation** instead of merely raising `-Xmx`.
