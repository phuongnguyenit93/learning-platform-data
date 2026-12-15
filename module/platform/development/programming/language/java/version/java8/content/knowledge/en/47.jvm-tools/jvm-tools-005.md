# Distinguishing Heap from Native Class Memory in the JVM

**Topic:** Java 8 → JVM and Tools → Distinguishing heap from native class memory.

When a class is loaded into the JVM, several kinds of data coexist yet **do not all reside in the Java heap**. An object instantiated from a class, the `java.lang.Class` object representing the class, the class loader, metadata describing the class, machine code compiled by the JIT, and memory regions used by native libraries each have different lifecycles and management mechanisms.

In modern HotSpot, at least three concepts must be distinguished:

- **Java heap:** region where objects and arrays are allocated; GC manages object lifecycles.
- **Metaspace / Compressed Class Space:** native memory regions HotSpot uses to manage class metadata.
- **Other native areas:** thread stacks, code cache, GC structures, direct buffers, JNI/native allocations, and operating system resources.

An easy-to-miss point: **the `Class<?>` object representing a class resides on the heap, whereas internal metadata describing the class resides in HotSpot's Metaspace**. The two are related, but they are not the same memory block.

This article distinguishes the JVM's abstract contract from HotSpot's implementation, then walks through measuring heap, Metaspace, direct memory, and native memory using current JDK tools. Examples run on Java 17+; HotSpot-specific tools like NMT and `jcmd VM.metaspace` must be verified on the exact JDK/vendor in operation.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain what the Java heap stores and how GC manages this area.
2. Distinguish object instances, arrays, class mirrors (`java.lang.Class`), and class metadata.
3. Explain how Method Area in the JVM Specification differs from Metaspace in HotSpot.
4. Understand that class metadata is allocated in native memory starting from HotSpot JDK 8 onward.
5. Distinguish Metaspace from Compressed Class Space.
6. Know where static fields, instance fields, and field-describing metadata differ in HotSpot.
7. Distinguish non-heap memory in JMX from total process native memory.
8. Recognize Code Cache, thread stacks, direct buffers, GC structures, and JNI allocations.
9. Understand `reserved`, `committed`, `used`, and why they differ from RSS.
10. Read `MemoryMXBean`, `MemoryPoolMXBean`, `BufferPoolMXBean`, and `ClassLoadingMXBean`.
11. Use Native Memory Tracking (NMT) and `jcmd` to find sources of growing native memory.
12. Distinguish `OutOfMemoryError: Java heap space`, `Metaspace`, `Compressed class space`, and native allocation failures.
13. Understand that class unloading depends on class loader reclaimability.
14. Identify class-loader leaks caused by plugins, application redeploys, ThreadLocals, thread context class loaders, or static caches.
15. Choose the right tool for heap leaks, Metaspace growth, and native memory leaks.
16. Avoid tuning `-Xmx` as a cure-all for every memory issue.

## 2. Overview model

A Java process can use the following areas simultaneously:

~~~text
                 JAVA PROCESS
┌──────────────────────────────────────────────────────────┐
│                                                          │
│  JAVA HEAP                                                │
│  ├── object instances                                    │
│  ├── arrays                                              │
│  ├── java.lang.Class objects (class mirrors)             │
│  ├── ClassLoader objects                                 │
│  ├── static field storage in class mirror (HotSpot)      │
│  └── direct-buffer wrapper objects                       │
│                                                          │
│  HOTSPOT NATIVE MEMORY                                    │
│  ├── Metaspace: class metadata                           │
│  ├── Compressed Class Space: a type of Klass metadata    │
│  ├── Code Cache: machine code compiled by JIT            │
│  ├── Thread / native stacks                              │
│  ├── GC structures                                       │
│  ├── Compiler / Symbol / Internal                        │
│  └── other native JVM areas                              │
│                                                          │
│  OTHER NATIVE / OS MEMORY                                 │
│  ├── DirectByteBuffer data                               │
│  ├── JNI / FFM / native libraries                        │
│  ├── memory-mapped files                                 │
│  ├── native libraries                                    │
│  └── OS thread, socket, and process resources            │
│                                                          │
└──────────────────────────────────────────────────────────┘
~~~

This diagram is a practical view for HotSpot. Exact boundaries and allocation details can differ across JVM implementations, GCs, operating systems, and JDK versions.

**Do not add up all rows in the diagram as if they were completely independent pools.** For instance, NMT has a `Java Heap` category in its summary report even though heap is not native metadata; some native regions are memory-mapped; direct memory can be measured via a separate buffer pool.

## 3. What is the Java heap?

According to the JVM Specification, the heap is the runtime data area from which memory for **all class instances and arrays** is allocated. The heap is shared among all JVM threads. Object memory is reclaimed by an automatic storage management system, typically a garbage collector.

Example:

~~~java
Customer customer = new Customer();
byte[] payload = new byte[1024];
List<String> names = new ArrayList<>();
~~~

Objects/arrays created by these expressions belong to Java's heap allocation model.

Heap characteristics:

- Main runtime region holding objects and arrays.
- GC determines which objects remain reachable from GC roots.
- Objects no longer reachable can be reclaimed.
- The heap can expand/shrink depending on configuration and implementation.
- `-Xms` controls initial heap size; `-Xmx` sets the maximum heap limit.
- `OutOfMemoryError: Java heap space` occurs when an object cannot be allocated in the heap under current conditions.

### 3.1. Heap holds objects, not just objects written directly with `new`

In addition to objects created by application code, the heap also holds many runtime objects:

- Strings and wrapper objects.
- Collections, maps, queues, and internal nodes.
- Reflection objects such as `Method`, `Field` when created.
- Class mirrors, which are `java.lang.Class` objects.
- Objects representing class loaders.
- Direct buffer wrappers, even though direct buffer data resides off-heap.
- Virtual thread stack chunks in modern implementations such as HotSpot.

### 3.2. GC manages objects, not every byte of the process

GC primarily manages objects/arrays in the Java heap. GC does not directly reclaim every native allocation created by JNI or external libraries.

A Java object may merely wrap a native memory region. When the wrapper becomes unreachable, the library/runtime's cleanup mechanism can free the native region later; reclamation timing is not necessarily immediate. Therefore, **a drop in heap usage does not guarantee process RSS drops immediately**.

### 3.3. `-Xmx` is not the total process memory limit

Example:

~~~bash
java -Xms512m -Xmx2g -jar app.jar
~~~

`-Xmx2g` limits maximum heap to 2 GB. The process still needs memory for Metaspace, code cache, thread stacks, GC, direct buffers, native libraries, memory-mapped regions, and other structures.

A container with a 3 GB limit cannot be assumed safe to run just because `-Xmx` is 2 GB. Headroom must be reserved for native memory and OS/runtime overhead.

## 4. Class mirrors and class metadata are two different things

When a class is loaded by the JVM, two aspects must be distinguished:

1. **Class mirror:** the Java object of type `java.lang.Class<?>`, accessible via `MyType.class`.
2. **Class metadata:** the JVM's internal structure describing the class: name, superclass, interfaces, field/method descriptors, runtime constant pool, and metadata serving linking, dispatch, and reflection.

Example:

~~~java
Class<?> type = String.class;
System.out.println(type.getName());
System.out.println(type.getClass().getName());
~~~

- `type` references a `java.lang.Class` object — the class mirror.
- `type.getClass()` returns the class of the mirror object, which is `java.lang.Class`.
- Internal metadata describing `String` is managed separately by the JVM.

In HotSpot, the class mirror is a Java object on the heap. Internal metadata of the class is managed in Metaspace native memory.

**Do not confuse `String.class` with all of `String`'s metadata.** `String.class` is the representative object; it is not a copy of the entire class metadata.

## 5. Method Area in the JVM Specification vs. Metaspace in HotSpot

This is the most important point of this article.

### 5.1. Method Area is an abstract JVM concept

The JVM Specification defines the **Method Area** as a runtime area shared among all JVM threads. It stores per-class structures, for example:

- Runtime constant pool.
- Field and method data.
- Information used for class/interface initialization.
- Structures related to methods and constructors.

The specification describes the Method Area as **logically part of the heap**, but does not require implementations to place it at a specific address or physical region. Location and management policies are decided by the JVM implementation.

### 5.2. Metaspace is HotSpot's implementation of class metadata

In modern HotSpot, class metadata is allocated from **native memory**, managed by Metaspace. This is a HotSpot implementation detail, not a memory region name mandated across every JVM.

Since HotSpot JDK 8, metadata moved to native memory; the previous PermGen region was removed. Therefore:

- For modern HotSpot, `Metaspace` is the native region managing class metadata.
- Metaspace should not be treated as the Java object heap.
- You should not take the abstract Method Area description in the JVMS and infer physical metadata placement across all JVMs.
- Do not apply old PermGen configuration guides to modern JDKs.

### 5.3. Relationship among the concepts

| Concept | Nature | Location in modern HotSpot |
|---|---|---|
| Java heap | Region allocating objects and arrays | Heap |
| Method Area | Abstract runtime area per the JVMS | Decided by JVM implementation |
| Metaspace | HotSpot's class metadata manager | Native memory |
| Class mirror | `java.lang.Class` object representing a class | Java heap |
| Compressed Class Space | Region for a kind of class metadata when using compressed class pointers | Native virtual memory |

**Method Area and Metaspace are not synonyms at the specification level.** Metaspace is how HotSpot implements the corresponding class metadata portion.

## 6. What does class metadata in Metaspace contain?

Metadata describes a class and supports the JVM in executing it. Depending on HotSpot/JDK, structures may include:

- Metadata describing the class/interface.
- Class name and linking structures.
- Field metadata: name, type, modifiers, and layout.
- Method metadata: name, descriptor, modifiers, and dispatch structures.
- Runtime constant pool and related data.
- Metadata about interfaces, superclass, annotations, and generic signatures.
- Auxiliary structures for verification, linking, reflection, and runtime.

This is metadata describing **the structure and behavior of the class**. It is not all the data values held by instances.

Example class:

~~~java
public class Account {
    private long id;
    private String owner;

    public String displayName() {
        return owner + "#" + id;
    }
}
~~~

We can distinguish:

- Metadata records that `Account` has field `id` of type `long`, field `owner` of type `String`, method `displayName()`, and corresponding method descriptors.
- Each `Account` object holds its own instance's `id` value and `owner` reference.
- The String object referenced by `owner` is a heap object.
- Metadata describing fields/methods is managed by HotSpot in Metaspace.

**Metaspace is not where every value of every object of that class lives.**

## 7. Where do static fields and instance fields reside?

We must separate **metadata describing a field** from **the value of the field**.

| Component | Modern HotSpot |
|---|---|
| Metadata describing field name/type/modifiers | Metaspace |
| Instance field value | Inside the object instance on the heap |
| Object referenced by an instance field | Heap |
| Class mirror (`java.lang.Class`) | Heap |
| Static field value of a Java class | Stored in the class mirror on the heap in HotSpot |
| Object referenced by a static reference field | Heap |

Storing static field values inside the class mirror is a **HotSpot implementation detail**, not a physical layout mandated by the JVMS for every JVM.

Example:

~~~java
public class ClassMirrorDemo {
    static class SampleType {
        static final byte[] CACHE = new byte[1024];
        private final byte[] payload = new byte[2048];
    }

    public static void main(String[] args) {
        Class<?> mirror = SampleType.class;
        SampleType instance = new SampleType();

        System.out.println("mirror="
                + mirror.getName());

        System.out.println("staticPayload="
                + SampleType.CACHE.length);

        System.out.println("instancePayload="
                + instance.payload.length);
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ClassMirrorDemo.java
java ClassMirrorDemo
~~~

Stdout:

~~~text
mirror=ClassMirrorDemo$SampleType
staticPayload=1024
instancePayload=2048
~~~

Explanation:

- `mirror` is a reference to the `Class` object on the heap.
- `SampleType.CACHE` is a static reference field. In HotSpot, this reference value resides in the class mirror; the `byte[]` array it points to resides on the heap.
- `instance.payload` is an instance field of the `SampleType` object; the `byte[]` array it points to also resides on the heap.
- Metadata describing `CACHE`, `payload`, names, and methods of `SampleType` resides in Metaspace.

The program demonstrates accessing data and the class mirror. Java provides no standard API to print physical addresses of individual fields or assert exact byte layouts of objects.

### 7.1. String literals and the runtime constant pool

Do not confuse the runtime constant pool with all String objects.

- Class metadata/constant-pool structures are managed by the JVM alongside class metadata.
- `String` objects used by the application remain Java objects on the heap.
- The String intern table and how string references are managed are separate runtime details; do not describe all String literals as “living in Metaspace”.

## 8. What is Compressed Class Space?

On 64-bit HotSpot, the JVM can use **compressed class pointers** to represent class metadata pointers as 32-bit offsets within a reserved address region.

The address region reserved for this mechanism is called **Compressed Class Space**.

Points to remember:

- Only one kind of class metadata (`Klass` metadata) resides in compressed class space.
- Other class metadata continues to reside in Metaspace.
- The compressed class space region is reserved at JVM startup and committed gradually as needed.
- `-XX:CompressedClassSpaceSize` adjusts the size of this region.
- `-XX:UseCompressedClassPointers` controls the compressed class pointers mechanism in HotSpot.
- `-XX:MaxMetaspaceSize` limits total committed metadata per HotSpot rules, including compressed class space and remaining metadata regions.

**Compressed Class Space is not the Java heap and is not a copy of all of Metaspace.**

### 8.1. Distinguishing `OutOfMemoryError: Metaspace` and `Compressed class space`

The two errors are related but point to different pools:

- `OutOfMemoryError: Metaspace`: unable to allocate further class metadata in Metaspace under current limits/configuration.
- `OutOfMemoryError: Compressed class space`: the region reserved for compressed class metadata has exhausted its allocation capacity.

Oracle's HotSpot troubleshooting guide distinguishes `Klass` metadata from other metadata; only `Klass` metadata belongs to the compressed class space region.

Do not blindly raise both flags before determining which pool is growing. Inspect `VM.metaspace`, `VM.native_memory`, and class-loader statistics reports first.

## 9. How is Metaspace allocated and reclaimed?

HotSpot manages Metaspace using native memory regions/chunks:

1. The JVM requests memory regions from the operating system.
2. Metaspace manages acquired regions as chunks.
3. Class loaders allocate metadata from chunks associated with the loader.
4. When classes are unloaded, corresponding metadata can be freed.
5. Chunks are reused or returned to the OS depending on allocator state and implementation.

Metadata lifetime is generally tied to the **class loader that defined the class**. Thus, applications that create many dynamic class loaders and keep them alive indefinitely can cause Metaspace to grow over time.

### 9.1. Reserved, committed, used

These three metrics are not the same:

| Term | Meaning |
|---|---|
| **Reserved** | Virtual address space reserved by the JVM |
| **Committed** | Memory region committed by the JVM for use |
| **Used** | Portion actually in use by the allocator for corresponding metadata/objects |

For example, a Metaspace region can reserve a large amount yet commit only a small portion. Do not look at reserved numbers and conclude that full amount is occupying physical RAM.

Process RSS/Working Set also does not exactly equal `committed`: the OS has its own paging, memory mapping, and page-sharing policies.

### 9.2. `-XX:MetaspaceSize` and `-XX:MaxMetaspaceSize`

- `-XX:MetaspaceSize` is an initial threshold/high-water mark related to when GC is triggered to reclaim class metadata.
- `-XX:MaxMetaspaceSize` is the upper limit on native metadata that HotSpot is permitted to commit per configuration.
- `-XX:CompressedClassSpaceSize` adjusts the compressed class space region.

**`MetaspaceSize` is not the maximum Metaspace limit.** To cap total capacity, understand `MaxMetaspaceSize` and compressed class space.

Do not raise flags by guesswork. If class count grows continuously due to a class loader leak, raising limits only delays failure.

## 10. Other native areas outside Metaspace

JVM native memory is broader than class metadata memory.

| Area | Typical contents | How to monitor |
|---|---|---|
| Metaspace | Class metadata | MemoryPoolMXBean, `jcmd VM.metaspace`, NMT |
| Compressed Class Space | Compressed `Klass` metadata | MemoryPoolMXBean, NMT |
| Code Cache | Native machine code compiled by JIT | CodeHeap pools, `jcmd Compiler.codecache`, NMT |
| Thread | Thread structures, platform thread stacks, and related resources | NMT, thread dumps, OS tools |
| GC | Card tables, GC structures, collector auxiliary regions | NMT, GC logs |
| Compiler | Memory used by JIT/compiler | NMT |
| Direct buffer | Data of direct/mapped buffers | BufferPoolMXBean |
| JNI / native library | `malloc`, C/C++ allocations, native handles | OS tools or native profilers |
| Memory-mapped file | Mapping files into virtual address space | BufferPoolMXBean if via mapped buffer, OS tools |
| Native library / OS | Shared libraries, socket buffers, and process resources | OS monitoring |

### 10.1. Code Cache is not Metaspace

The JIT compiler can compile methods into native machine code and store it in the **Code Cache**.

- Metaspace stores metadata describing classes/methods.
- Code Cache stores compiled machine code.
- Neither region is the Java object heap.
- Code Cache may have different code heaps/pools depending on HotSpot.

Do not diagnose a Metaspace leak solely because Code Cache is growing.

### 10.2. Thread stacks and native stacks

Platform threads are typically implemented bound to an OS thread; OS threads have their own native stacks and resources. A large number of platform threads can significantly increase native memory.

Since Java 21, **virtual threads** are a kind of `Thread` managed by the runtime and not permanently bound one-to-one with OS threads. Stack chunks of virtual threads are stored on the heap; carrier platform threads still use corresponding OS/native resources.

Consequently, do not multiply the number of virtual threads by native stack size to estimate total native stack usage. Distinguish platform/carrier thread count from virtual thread count.

### 10.3. DirectByteBuffer: wrapper on heap, data off-heap

~~~java
ByteBuffer direct = ByteBuffer.allocateDirect(1024 * 1024);
~~~

- The `ByteBuffer`/wrapper object is a Java object on the heap.
- The data region of the direct buffer is allocated off-heap.
- `BufferPoolMXBean` can show `direct` and `mapped` pools.
- Native data may remain retained until appropriate cleanup/GC runs; do not rely on GC timing to manage critical resources.

Do not confuse `ByteBuffer.allocate(...)` with `ByteBuffer.allocateDirect(...)`: the first uses a heap buffer; the second uses direct memory.

## 11. Heap, non-heap, and native memory are not three interchangeable names

In the Java Management API:

- `MemoryMXBean.getHeapMemoryUsage()` reports Java heap usage.
- `MemoryMXBean.getNonHeapMemoryUsage()` reports usage of memory pools classified as non-heap.
- `MemoryPoolMXBean` gives per-pool metrics, such as Metaspace, Compressed Class Space, CodeHeap.
- `BufferPoolMXBean` reports direct/mapped buffer pools.

**Non-heap in JMX is not synonymous with total process native memory.** For instance, JNI native allocations, many native libraries, and OS-level regions do not necessarily appear in `getNonHeapMemoryUsage()`.

Similarly, `Runtime.totalMemory()`, `freeMemory()`, and `maxMemory()` are Java heap-related metrics; they are not measurements of total RSS.

### 11.1. Tool comparison table

| API/tool | What it measures | What NOT to conclude from it |
|---|---|---|
| `MemoryMXBean` | Heap and non-heap usage | Total process native memory |
| `MemoryPoolMXBean` | Usage of each pool exposed by the JVM | All JNI/native allocations |
| `BufferPoolMXBean` | Direct/mapped buffer pools | All other native memory |
| `ClassLoadingMXBean` | Currently loaded classes, total loaded/unloaded | Exact Metaspace bytes |
| `jcmd VM.metaspace` | Metaspace/class loader statistics | Total process RSS |
| NMT | Internal HotSpot native allocations by category | All allocations outside the JVM |
| Heap dump | Objects and reference graph in the Java heap | Native allocations with no corresponding Java object |
| OS tools | RSS, virtual memory map, process-level memory | Java object/class semantics from total numbers alone |

## 12. Java demo: measuring heap, non-heap, Metaspace, direct buffers, and class loading

The program below uses standard management APIs to inspect the pools exposed by the JVM.

Save as **`MemoryAreaProbe.java`**:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;
import java.nio.ByteBuffer;
import java.util.List;

public class MemoryAreaProbe {
    private static void printUsage(
            String label, MemoryUsage usage) {

        if (usage == null) {
            System.out.println(label + "=unavailable");
            return;
        }

        System.out.println(label + ".used=" + usage.getUsed());
        System.out.println(label + ".committed="
                + usage.getCommitted());
        System.out.println(label + ".max=" + usage.getMax());
    }

    public static void main(String[] args) {
        MemoryMXBean memory =
                ManagementFactory.getMemoryMXBean();

        printUsage("heap", memory.getHeapMemoryUsage());
        printUsage("nonHeap", memory.getNonHeapMemoryUsage());

        System.out.println("-- memory pools --");

        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {

            MemoryUsage usage = pool.getUsage();

            if (usage != null) {
                System.out.println(
                        "pool=" + pool.getName()
                        + ",type=" + pool.getType()
                        + ",used=" + usage.getUsed()
                        + ",committed=" + usage.getCommitted());
            }
        }

        // Keep reference alive while reading buffer pools.
        ByteBuffer direct =
                ByteBuffer.allocateDirect(1024 * 1024);

        System.out.println("-- buffer pools --");

        List<BufferPoolMXBean> buffers =
                ManagementFactory.getPlatformMXBeans(
                        BufferPoolMXBean.class);

        for (BufferPoolMXBean buffer : buffers) {
            System.out.println(
                    "buffer=" + buffer.getName()
                    + ",count=" + buffer.getCount()
                    + ",capacity=" + buffer.getTotalCapacity()
                    + ",used=" + buffer.getMemoryUsed());
        }

        ClassLoadingMXBean classes =
                ManagementFactory.getClassLoadingMXBean();

        System.out.println("classes.loaded="
                + classes.getLoadedClassCount());

        System.out.println("classes.totalLoaded="
                + classes.getTotalLoadedClassCount());

        System.out.println("classes.unloaded="
                + classes.getUnloadedClassCount());

        System.out.println("direct.capacity="
                + direct.capacity());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 MemoryAreaProbe.java
java MemoryAreaProbe
~~~

**Example output shape** (byte counts, pool names, and class counts vary by JDK, GC, provider, and runtime):

~~~text
heap.used=<value>
heap.committed=<value>
heap.max=<value>
nonHeap.used=<value>
nonHeap.committed=<value>
nonHeap.max=<value>
-- memory pools --
pool=Metaspace,type=Non-heap memory,used=<value>,committed=<value>
pool=Compressed Class Space,type=Non-heap memory,used=<value>,committed=<value>
pool=CodeHeap ...,type=Non-heap memory,used=<value>,committed=<value>
...
-- buffer pools --
buffer=direct,count=1,capacity=1048576,used=<value>
buffer=mapped,count=0,capacity=0,used=0
...
classes.loaded=<value>
classes.totalLoaded=<value>
classes.unloaded=<value>
direct.capacity=1048576
~~~

Do not compare output numbers between two machines as a fixed test. Use the program to identify which pools are present and observe trends across multiple samples.

### 12.1. Why doesn't the demo print “exactly how much native memory Metaspace uses”?

`MemoryPoolMXBean` reports usage of the Metaspace pool exposed by HotSpot. This is a useful metric for class metadata, but does not represent every native allocation of the process.

To observe Thread, Code, GC, Compiler, Internal, and other categories as well, use NMT.

## 13. Native Memory Tracking (NMT)

**Native Memory Tracking** is a HotSpot tool used to track JVM internal native memory allocations.

NMT has two levels:

- `summary`: aggregated by category.
- `detail`: more detailed allocation/call-site info.

NMT is disabled by default. It must be enabled when starting the JVM:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Or:

~~~bash
java -XX:NativeMemoryTracking=detail -jar app.jar
~~~

Then use `jcmd` with the matching PID and user running the JVM:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Create a baseline after the application warms up:

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

Read growth since the baseline:

~~~bash
jcmd <pid> VM.native_memory summary.diff
~~~

If more detailed allocation sites are needed and the JVM was started with `detail`:

~~~bash
jcmd <pid> VM.native_memory detail
jcmd <pid> VM.native_memory detail.diff
~~~

### 13.1. What categories does NMT classify?

Common categories in HotSpot reports:

| Category | Contents |
|---|---|
| Java Heap | Heap objects/arrays |
| Class | Class metadata, Metaspace, and class space |
| Thread | Thread structures, stacks, and related resources |
| Code | Native code cache |
| GC | Structures supporting the garbage collector |
| Compiler | Memory for compilers |
| Internal | Other internal JVM memory |
| Other | Uncategorized items |
| Symbol | Symbol metadata |
| Native Memory Tracking | Memory used by NMT itself |
| Arena Chunk | Arena chunks |
| Logging / Arguments / Module | Corresponding auxiliary structures |

Categories can change across HotSpot versions. Read the actual output of the running JDK rather than relying on a rigid table from an older version.

### 13.2. NMT has limitations

NMT:

- Only tracks HotSpot internal native memory within the tool's supported scope.
- Does not fully track allocations made by JNI code/external native libraries outside the JVM.
- Does not provide complete memory info for CDS archives.
- Has overhead: Oracle notes roughly a 5–10% performance impact in diagnostic docs; weigh the trade-off when enabling in production.
- NMT itself uses some memory for tracking.

Therefore, **NMT does not replace OS/native profiling tools** when JNI libraries or C/C++ code are suspected of leaking.

## 14. Current `jcmd` commands for diagnosing class memory

Useful commands on modern HotSpot JDKs:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.metaspace
jcmd <pid> VM.metaspace show-loaders=true
jcmd <pid> VM.classes
jcmd <pid> GC.class_histogram
~~~

Meaning:

- `VM.native_memory`: view native memory by category.
- `VM.classloader_stats`: statistics per class loader.
- `VM.metaspace`: view Metaspace statistics.
- `VM.metaspace show-loaders=true`: view usage per loader.
- `VM.classes`: list currently loaded classes.
- `GC.class_histogram`: statistics of object types in the Java heap.

These commands are HotSpot diagnostic commands, not portable Java APIs for every JVM. Run `jcmd <pid> help` on the actual runtime to see supported commands/options.

### 14.1. When a class loader is suspected of retaining Metaspace

You can start with:

~~~bash
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.metaspace show-loaders=true
jcmd <pid> VM.native_memory summary
~~~

Monitor:

- Number of class loaders.
- Number of currently loaded classes.
- Metadata bytes per loader.
- Metaspace used/committed/reserved.
- The `Class` category in NMT across multiple baselines.

If one loader or a group of loaders keeps growing without unloading, investigate the lifecycle of plugins/redeploys/frameworks generating dynamic classes.

### 14.2. When a heap leak is suspected

Use heap tools:

~~~bash
jcmd <pid> GC.class_histogram
jcmd <pid> GC.heap_dump heap.hprof
~~~

A heap dump can be large and affect performance/latency. Store it securely because dumps can contain tokens, personal data, temporary passwords, request payloads, or sensitive information.

Heap dumps do not contain all off-heap native memory.

## 15. Class unloading and Metaspace lifecycle

A class is defined by a specific class loader. In HotSpot, metadata for classes managed by a loader has a lifecycle tied to the loader data.

The JLS allows the JVM to unload classes when **the defining class loader can be reclaimed by the garbage collector**. This means:

- As long as the class loader is reachable, its classes cannot be unloaded.
- An unreachable loader is a necessary condition; actual unloading is decided by the implementation/GC.
- There is no guarantee a class is unloaded immediately when a reference disappears.
- Classes defined by the bootstrap loader are not unloaded.
- After class unloading, Metaspace chunks may be reused or returned to the OS depending on the allocator.

### 15.1. Where does the ClassLoader object reside?

A custom `ClassLoader` object is a Java object, residing on the heap.

However, metadata of classes defined by that loader is managed by HotSpot in Metaspace.

This is a common pair encountered when debugging:

~~~text
Heap:
  CustomClassLoader object
       |
       | manages / defines
       v
Native memory:
  Class metadata in Metaspace
~~~

If a heap dump reveals many live classloader objects, there may be a link to Metaspace growth. However, check reference paths and classloader statistics before concluding.

### 15.2. `URLClassLoader.close()` is not synonymous with unloading classes

`URLClassLoader.close()` closes resources/JARs opened by the loader. It does not automatically unload classes.

For classes to be unloadable:

1. Stop running work inside the plugin.
2. Release references to plugin classes and instances.
3. Clean up ThreadLocals/static caches/registrations.
4. Handle thread context class loaders and plugin-created threads.
5. Close the loader if using URLClassLoader.
6. Ensure no GC root retains the loader.
7. Give GC a chance to reclaim the loader and class metadata.

**There is no public `ClassLoader.unload()` method to force class unloading.** `System.gc()` is only a request/hint; it does not guarantee class unload timing.

### 15.3. Sources that unintentionally keep class loaders alive

- Static maps in a parent class loader holding `Class<?>`, `Method`, `ClassLoader`, or plugin instances.
- Thread pools using a plugin's thread context class loader.
- ThreadLocals holding objects belonging to the plugin.
- Plugin executors/threads not yet stopped.
- JDBC drivers, logging handlers, MBeans, or callbacks not yet deregistered.
- JNI global references holding objects/classes.
- Framework caches or serialization/reflection holding metadata references.
- Shutdown hooks or listeners still registered.

While the class loader remains alive, metadata for its classes can continue occupying Metaspace.

## 16. Example: measuring class loading counts

`ClassLoadingMXBean` reports currently loaded classes, total classes ever loaded, and unloaded class count.

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassLoadingProbe {
    public static void main(String[] args) {
        ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        System.out.println("loaded="
                + bean.getLoadedClassCount());

        System.out.println("totalLoaded="
                + bean.getTotalLoadedClassCount());

        System.out.println("unloaded="
                + bean.getUnloadedClassCount());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ClassLoadingProbe.java
java ClassLoadingProbe
~~~

Stdout has the form:

~~~text
loaded=<current-loaded-class-count>
totalLoaded=<total-ever-loaded-class-count>
unloaded=<total-unloaded-class-count>
~~~

Counts depend on the application and runtime. `loaded` is currently loaded; `totalLoaded` is cumulative; `unloaded` is total classes unloaded since JVM startup.

**Increasing class count does not automatically prove a leak.** Frameworks may generate valid proxies/generated classes. Monitor trends and classloader ownership.

## 17. Example: plugin and class loader lifecycle

The snippet below illustrates the idea of checking a loader with `WeakReference`. This snippet requires replacing the plugin name and JAR with real fixtures and is not a standalone program.

~~~java
static WeakReference<ClassLoader> loadPlugin(Path jar)
        throws Exception {

    URLClassLoader loader = new URLClassLoader(
            new URL[] { jar.toUri().toURL() },
            ClassLoader.getPlatformClassLoader());

    try {
        Class<?> entry = Class.forName(
                "example.plugin.Entry",
                true,
                loader);

        entry.getDeclaredConstructor().newInstance();

        return new WeakReference<>(loader);
    } finally {
        loader.close();
    }
}
~~~

After the method finishes, if no other strong reference remains to the loader or plugin classes, the loader may become eligible for GC reclamation.

To observe:

~~~java
WeakReference<ClassLoader> ref = loadPlugin(pluginJar);

// Check after a period of time and appropriate GC cycles.
System.out.println(ref.get() == null);
~~~

**Do not write tests requiring `System.gc()` to make `ref.get()` become null immediately.** GC may ignore the request, JIT/runtime may still keep a local reference on the stack frame, or the plugin may be referenced elsewhere. Use this test as a lifecycle observation tool, not a deterministic unload-timing assertion.

## 18. Distinguishing OutOfMemoryError types

| Message | Typical problem area | Investigation direction |
|---|---|---|
| `Java heap space` | Java heap | Heap usage, GC, heap dump, retaining paths |
| `GC overhead limit exceeded` | Heap/GC pressure | Live set, allocation rate, GC logs |
| `Metaspace` | Class metadata in Metaspace | Class count, class loaders, NMT, `VM.metaspace` |
| `Compressed class space` | Compressed `Klass` metadata | Compressed Class Space usage and class loading |
| `Direct buffer memory` | Direct buffer/native memory budget | BufferPoolMXBean, direct-buffer lifecycle |
| `unable to create native thread` | OS threads/resources/native memory | Thread count, stack reservation, OS limits |
| `Out of swap space?` / native allocation failure | Native allocation or OS memory | NMT, OS memory maps, native profiler |

An OOME does not automatically mean a memory leak. It can result from limits configured too low, increased workload, excessive thread counts, or exhausted native resources.

### 18.1. Full heap and full Metaspace are two different problems

- Full heap: too many live objects, overly large object allocations, or heap max too small.
- Full Metaspace: class metadata requires more than the current limit/capacity.
- Class loader leak: loader is kept alive, preventing class metadata from unloading.
- Native allocation failure: JNI/native library or JVM subsystem cannot obtain memory.

Increasing `-Xmx` does not directly solve `OutOfMemoryError: Metaspace`.

### 18.2. Native thread exhaustion

A process can run out of resources to create OS threads before the heap fills up.

Investigate:

- Number of platform threads.
- Thread stack size.
- OS process/thread limits.
- Container PID limit.
- Whether thread pools are growing unboundedly.
- Whether JNI/native code creates its own threads.

With virtual threads, distinguish virtual thread count from carrier/platform thread count. Millions of virtual threads do not mean the process must create millions of OS threads.

## 19. Distinguishing heap leaks, Metaspace leaks, and native memory leaks

| Symptom | Possible cause | Next check |
|---|---|---|
| Heap used/live set grows across multiple GCs | Object retention | Heap dump, JFR, GC logs |
| Loaded classes grow continuously | Uncontrolled class loading | `ClassLoadingMXBean`, `VM.classes` |
| Metaspace used grows along with classloader count | Class loaders retaining class metadata | `VM.classloader_stats`, `VM.metaspace` |
| Direct buffer capacity grows | Direct buffer retention | BufferPoolMXBean, buffer lifecycle |
| RSS grows while JMX heap/non-heap are stable | Native allocations, memory maps, OS libraries | NMT, OS tools, native profiler |
| Thread count grows | Thread leak or unbounded pool | Thread dump, NMT Thread category |
| Code Cache grows | JIT compilation activity | CodeHeap pools, `Compiler.codecache` |

### 19.1. Recommended investigation workflow

1. Identify the OOME message or which metric is growing.
2. Measure heap and individual memory pools via JMX.
3. Measure direct/mapped buffers via BufferPoolMXBean.
4. If using HotSpot, enable NMT on the next startup.
5. Take an NMT baseline after warm-up.
6. Run a steady workload and collect `summary.diff`.
7. If the `Class` category grows, check `VM.classloader_stats` and `VM.metaspace show-loaders=true`.
8. If heap grows, take a histogram/heap dump and find retaining paths.
9. If RSS grows yet NMT/JMX cannot explain it, use OS native tools or profilers.
10. Adjust JVM flags only after knowing which pool is actually short.

## 20. Tuning memory for the right region

| Goal | Related flag/API | Notes |
|---|---|---|
| Initial heap | `-Xms` | Not a native memory limit |
| Maximum heap | `-Xmx` | Not the total process limit |
| Metaspace limit | `-XX:MaxMetaspaceSize` | Does not cure class-loader leaks |
| Metadata-related GC threshold | `-XX:MetaspaceSize` | Not the maximum |
| Compressed class space | `-XX:CompressedClassSpaceSize` | Only affects the compressed class metadata region |
| Direct memory limit | `-XX:MaxDirectMemorySize` | Relates to direct buffers |
| Track native allocations | `-XX:NativeMemoryTracking=summary/detail` | Must be enabled at startup |
| Monitor heap/class loading | JMX/JFR/jcmd | Choose tool by problem |

### 20.1. Do not raise MaxMetaspaceSize before checking class loading

If a class loader leak is the cause, raising the limit only lets the application run longer before hitting OOME.

Find which loader is holding many classes, why the loader remains reachable, and which references must be released.

### 20.2. Do not shrink heap just to “make room” for Metaspace if heap is tight

Heap and Metaspace both consume process resources/address space, but reducing heap only makes sense when the heap genuinely has slack. If live set is close to `-Xmx`, shrinking heap will worsen GC pressure.

### 20.3. Do not treat RSS = Xmx

RSS/Working Set also depends on:

- Committed and resident heap pages.
- Metaspace, Code Cache, thread stacks.
- Direct buffers and JNI allocations.
- Shared libraries, mapped files.
- GC/compiler/internal structures.
- OS bookkeeping and native allocations outside the JVM.

Container configuration needs headroom for these areas.

## 21. Common mistakes

1. **Thinking everything related to classes lives in Metaspace.** Class mirrors and ClassLoader objects are heap objects.
2. **Thinking the `Class<?>` object is the class metadata itself.** The mirror is a representative object; internal metadata is a different structure.
3. **Thinking static field values are all in Metaspace.** In HotSpot, static field values are attached to the class mirror; referenced objects remain heap objects.
4. **Equating Method Area and Metaspace.** Method Area is a JVMS concept; Metaspace is a HotSpot implementation.
5. **Thinking Metaspace contains all bytecode and all object values.** It stores class-describing metadata, not all instance data.
6. **Thinking Code Cache is Metaspace.** Code Cache stores JIT-compiled native code.
7. **Thinking JMX non-heap is total native memory.** JNI/native allocations and direct buffers are not fully reflected there.
8. **Thinking `-Xmx` limits the entire process.** It only sets the heap limit.
9. **Looking at reserved and concluding RAM is already used.** Reserved is only reserved virtual address space.
10. **Thinking committed always equals RSS.** OS residency and memory mapping also affect it.
11. **Raising `MaxMetaspaceSize` before inspecting class loaders.** May mask a leak.
12. **Thinking class loader objects live in Metaspace.** Loader objects are heap objects; class metadata of classes they define lives in Metaspace.
13. **Thinking calling `URLClassLoader.close()` unloads classes.** Closing resources is not synonymous with class unloading.
14. **Calling `System.gc()` expecting Metaspace to drop immediately.** A GC request does not guarantee immediate class unloading.
15. **Thinking NMT tracks all JNI memory.** NMT does not fully track allocations outside the JVM.
16. **Using a heap dump to find every native leak.** Heap dumps only reflect Java heap objects and references.
17. **Thinking any native memory growth is a Metaspace leak.** It could be direct buffers, threads, code cache, JNI, or OS mappings.
18. **Not checking the direct buffer pool.** Direct buffers have data off-heap.
19. **Thinking each virtual thread has its own dedicated native OS stack.** Virtual threads are multiplexed onto carrier platform threads; stack chunks are managed on the heap.
20. **Using `jcmd` commands not present in the current JDK/runtime.** Check `jcmd <pid> help`.
21. **Enabling NMT without accounting for overhead.** NMT has its own performance and memory cost.
22. **Treating rising class count as a leak.** Frameworks can generate valid proxies/classes; check trends and loader ownership.
23. **Failing to distinguish heap leaks from class-loader leaks.** One retains objects; the other retains class loaders and metadata.
24. **Applying old PermGen info or flags to modern JDKs.** HotSpot JDK 8+ uses Metaspace.
25. **Raising all memory flags at once.** Makes it harder to identify the cause and effect of each change.

## 22. Production checklist

- [ ] Distinguished object instances, class mirrors, and class metadata.
- [ ] Understood that Method Area is a JVMS concept and Metaspace is a HotSpot implementation.
- [ ] Identified the JVM vendor/version and GC in use.
- [ ] Monitoring heap used/committed/max.
- [ ] Monitoring non-heap memory pools.
- [ ] Monitoring Metaspace and Compressed Class Space separately.
- [ ] Monitoring Code Cache when needed.
- [ ] Monitoring direct/mapped buffer pools.
- [ ] Monitoring platform thread and virtual thread counts appropriately.
- [ ] Have class-loading metrics and classloader statistics.
- [ ] Enabled NMT from startup when investigating native memory.
- [ ] Have an NMT baseline and comparison across a steady workload.
- [ ] Aware of NMT limits regarding JNI/native code and CDS.
- [ ] Have a way to take heap histograms/heap dumps when heap grows.
- [ ] Have a way to capture native/process memory maps when RSS grows without JMX explaining it.
- [ ] Checked whether thread context class loaders, ThreadLocals, and static caches retain plugin loaders.
- [ ] Closed resources/plugin loaders and released references per lifecycle.
- [ ] Not treating `-Xmx` as the total memory limit.
- [ ] Reserved native memory headroom in containers.
- [ ] Not raising MaxMetaspaceSize before identifying why class metadata is growing.
- [ ] Not relying on `System.gc()` to guarantee immediate unloading or memory return.

## 23. Hands-on exercises

### Exercise 1 — Class mirror

Create an `Order` class, get `Order.class`, and instantiate two `new Order()` objects. Explain which object is the class mirror, which objects are instances, and where metadata resides in HotSpot.

### Exercise 2 — Static and instance fields

Create a class with static `byte[] CACHE` and instance `byte[] payload`. Distinguish the metadata describing the two fields, the static reference value, the two arrays, and the class mirror.

### Exercise 3 — Heap and non-heap

Run `MemoryAreaProbe.java`. Identify which pools are named Metaspace, Compressed Class Space, and CodeHeap, and distinguish Heap vs. Non-heap pool types.

### Exercise 4 — Direct memory

Create `ByteBuffer.allocate(1_000_000)` and then `ByteBuffer.allocateDirect(1_000_000)`. Observe BufferPoolMXBean and explain the difference.

### Exercise 5 — Class loading

Print `ClassLoadingMXBean` before and after using reflection/proxies/frameworks that generate classes. Why can `totalLoaded` rise while `loaded` does not rise forever?

### Exercise 6 — Metaspace OOM

Suppose an application throws `OutOfMemoryError: Metaspace`. Write a workflow using `jcmd VM.metaspace`, `VM.classloader_stats`, and NMT to find the loader growing metadata.

### Exercise 7 — Class-loader leak

Design a plugin loader. After stopping the plugin, check which static registries, thread context class loaders, ThreadLocals, executors, MBeans, and callbacks could keep the loader alive.

### Exercise 8 — Reserved and committed

A heap region reserves 4 GB yet commits 512 MB. Why can you not conclude the process is using 4 GB of RAM?

### Exercise 9 — NMT baseline

Run the JVM with `-XX:NativeMemoryTracking=summary`. Create a baseline after warm-up, run a workload, and take `summary.diff`. Which category grows when loading many classes?

### Exercise 10 — Heap leak or native leak?

Process RSS grows by 500 MB while heap used stays flat. List the areas to inspect: Metaspace, direct buffers, threads, Code Cache, JNI, mapped files, and OS native allocations.

### Exercise 11 — Virtual threads

Create many virtual threads waiting on I/O. Compare the number of virtual threads to carrier platform threads and explain why native stack usage is not multiplied by the virtual thread count.

### Exercise 12 — Tuning

A service has `-Xmx2g`, Metaspace grows steadily, and class loader count rises after every redeploy. Propose how to find the leak before changing `MaxMetaspaceSize`.

## 24. Review questions and answers

**1. What does the heap contain?** — Class instances and arrays.

**2. What primarily manages the heap?** — Garbage collector/automatic storage management.

**3. What is `String.class`?** — A reference to the class mirror, a `java.lang.Class` object.

**4. What is class metadata?** — Internal structures describing a class, fields, methods, constant pool, and related runtime data.

**5. In modern HotSpot, where does class metadata reside?** — Metaspace in native memory.

**6. Are Method Area and Metaspace synonymous at the JVM Specification level?** — No. Method Area is an abstract runtime area; Metaspace is HotSpot's implementation.

**7. Are static field values metadata?** — No. Metadata describes the field; field values are runtime data. In HotSpot, static field storage is attached to the class mirror on the heap.

**8. Where does a ClassLoader object reside?** — Heap.

**9. Where does metadata for classes defined by a ClassLoader reside in HotSpot?** — Metaspace/Compressed Class Space depending on metadata kind.

**10. What does Compressed Class Space store?** — One kind of `Klass` metadata when compressed class pointers are used.

**11. What does Code Cache store?** — Native machine code generated by the JIT compiler.

**12. Where does DirectByteBuffer data reside?** — Off-heap; the Java wrapper remains a heap object.

**13. Is JMX non-heap equal to total native memory?** — No.

**14. What does `-Xmx` limit?** — Maximum heap.

**15. What does `-XX:MaxMetaspaceSize` limit?** — Native memory dedicated to class metadata per HotSpot configuration.

**16. Is `-XX:MetaspaceSize` a maximum?** — No, it relates to the threshold/high-water mark for metadata GC.

**17. What does `reserved` mean?** — Reserved virtual address space.

**18. What does `committed` mean?** — Region the JVM has committed for use.

**19. Is NMT enabled by default?** — No, it must be enabled at startup.

**20. Does NMT track every JNI allocation?** — No.

**21. Command to view Metaspace by class loader?** — `jcmd <pid> VM.metaspace show-loaders=true`.

**22. Command to view class loader statistics?** — `jcmd <pid> VM.classloader_stats`.

**23. Command to capture an NMT baseline?** — `jcmd <pid> VM.native_memory baseline`.

**24. Command to get native memory summary?** — `jcmd <pid> VM.native_memory summary`.

**25. Command to compare NMT against baseline?** — `jcmd <pid> VM.native_memory summary.diff`.

**26. Is a class unloaded as soon as no object instances remain?** — No. The defining class loader must be reclaimable; unload timing depends on the JVM/GC.

**27. Does `URLClassLoader.close()` unload classes?** — No, it closes resources; class unloading is a separate lifecycle.

**28. Why can a static cache cause a Metaspace leak?** — The cache can retain Class/instance/ClassLoader references, keeping the defining loader reachable.

**29. Why might RSS grow while heap remains steady?** — Native memory, direct buffers, stacks, code cache, JNI, or mapped files may be growing.

**30. Does a virtual thread have a dedicated OS thread/native stack for its entire lifetime?** — No; the runtime multiplexes it onto carrier platform threads, and stack chunks are managed on the heap.

## 25. Summary

**Java heap and Metaspace manage two distinct groups of data.** The heap holds objects/arrays; Metaspace in HotSpot holds class metadata in native memory. Class mirrors (`java.lang.Class`) and ClassLoader objects remain heap objects, so one cannot say “everything of a class lives in Metaspace”.

Key principles to remember:

1. The JVM Specification defines the Method Area abstractly; it does not mandate a specific physical location.
2. Modern HotSpot manages class metadata in native Metaspace.
3. A class mirror is a `java.lang.Class` object on the heap.
4. In HotSpot, static field storage is attached to the class mirror; objects pointed to by static references remain on the heap.
5. Compressed Class Space holds only one kind of `Klass` metadata.
6. Code Cache, thread stacks, GC structures, and direct buffers are separate areas; do not equate them with Metaspace.
7. JMX non-heap is not total process native memory.
8. NMT must be enabled at startup and does not fully track allocations outside the JVM.
9. Class unloading depends on the defining class loader being reclaimable; `close()` does not automatically unload classes.
10. Use heap dumps for heap, NMT/`jcmd` for HotSpot native memory, and OS tools for native allocations outside the JVM.
11. `-Xmx` only limits the heap; the process needs headroom for native memory.
12. Identify the right pool and owner before changing memory flags.

### Current official documentation

- [Java Virtual Machine Specification SE 26 — Runtime Data Areas, Heap, Method Area, Runtime Constant Pool](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-2.html)
- [Java Language Specification SE 26 — Class Loading, Initialization, and Class Unloading (§12.7)](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-12.html)
- [Oracle Java SE 26 GC Tuning Guide — Class Metadata, Metaspace, and Compressed Class Space](https://docs.oracle.com/en/java/javase/26/gctuning/other-considerations.html)
- [Oracle Java SE 26 Troubleshooting Guide — Heap, Metaspace, Compressed Class Space, and memory leaks](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-memory-leaks.html)
- [Oracle Java SE 26 Diagnostic Tools — Native Memory Tracking](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)
- [Oracle Java SE 26 `jcmd` Command Reference — VM.metaspace, VM.classloader_stats, VM.native_memory](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [Oracle Java SE 26 `MemoryMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [Oracle Java SE 26 `MemoryPoolMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html)
- [Oracle Java SE 26 `BufferPoolMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/BufferPoolMXBean.html)
- [Oracle Java SE 26 Virtual Threads — Platform Threads and Carrier Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html)
