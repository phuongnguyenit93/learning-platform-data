# Distinguishing Heap, Metaspace, Compressed Class Space, and RSS

When monitoring the memory of a Java process, four metrics are frequently confused: **Java heap**, **Metaspace**, **Compressed Class Space**, and **RSS**. They describe different scopes: the heap holds Java objects; Metaspace stores class metadata in native memory; Compressed Class Space is a region dedicated to part of that metadata when the JVM uses compressed class pointers; and RSS is the amount of memory pages of the entire process currently resident in RAM as measured by the operating system.

You cannot add these four numbers together to get total process memory. Compressed Class Space belongs to Metaspace metadata management, while RSS can include pages from the heap, Metaspace, and many other regions. To diagnose accurately, you need to understand each region, distinguish **used**, **committed**, and **reserved**, and then correlate JVM metrics with operating system metrics.

## 1. Four Concepts Measuring Four Different Scopes

| Concept | What Does It Hold or Measure? | Where Does It Live? | Primary Observation Tools |
| --- | --- | --- | --- |
| **Java heap** | Objects and arrays created in the Java application | Heap region managed by the JVM | GC logs, MemoryMXBean, jcmd GC.heap_info |
| **Metaspace** | Internal class metadata and related structures managed per class loader | Native memory managed by HotSpot | MemoryPoolMXBean, NMT, jcmd VM.classloader_stats |
| **Compressed Class Space (CCS)** | Portion of Klass-type metadata when compressed class pointers are used | Dedicated address space within the Metaspace mechanism | Compressed Class Space memory pool, NMT, and JVM flags |
| **RSS** | Memory pages of the process currently resident in RAM | Operating system perspective | ps, /proc, Task Manager, or corresponding OS tools |

Java heap and Metaspace are two different memory management areas in HotSpot. RSS is a process-level metric, so it can include pages from both areas along with thread stacks, code cache, GC structures, native libraries, direct buffers, and memory-mapped files.

## 2. Java Heap: Where Objects and Arrays Live

The Java heap is the memory region the JVM uses to allocate objects and arrays. For example:

~~~java
byte[] payload = new byte[1024 * 1024];
List<String> names = new ArrayList<>();
names.add("Order");
names.add("Payment");
~~~

The byte array, ArrayList, and String objects are managed in the heap. The Garbage Collector reclaims memory of objects that are no longer reachable according to the collector's rules.

Three heap metrics to distinguish:

- **Used:** amount of heap currently occupied by objects.
- **Committed:** amount the JVM has committed for the heap to use.
- **Max:** maximum heap limit the JVM allows under the current configuration.

Commonly used options:

~~~bash
java -Xms256m -Xmx2g -jar application.jar
~~~

- **-Xms256m** sets the initial heap size.
- **-Xmx2g** sets the maximum heap limit.

**-Xmx2g** does not mean the process immediately consumes 2 GB of RAM. It is the heap limit; the heap can grow as needed, and memory pages only appear in RSS when they are actually brought into RAM.

If heap used keeps increasing after GC cycles, you need to investigate retained object references, unbounded caches, or uncontrollably growing data structures. However, if RSS increases while heap used remains stable, the cause may lie in Metaspace, threads, native allocations, or other areas.

## 3. Metaspace: Class Metadata in Native Memory

Metaspace stores the metadata HotSpot needs to represent loaded classes. This metadata consists of structures not created as ordinary application objects via `new`; the JVM and class loaders manage it.

Since JDK 8, HotSpot allocates class metadata in native memory. This capacity does not live in the Java heap and has its own limit via the option:

~~~bash
java -XX:MaxMetaspaceSize=512m -jar application.jar
~~~

If **MaxMetaspaceSize** is not set, this limit is not bounded by a small fixed default; allocation capacity remains constrained by native and operating system resources.

HotSpot manages Metaspace per class loader. When a class loader is reclaimed and the classes it defined can be unloaded, the corresponding metadata can be freed, reused, or returned to the operating system.

### Situations That Cause Metaspace to Grow

- The application loads more and more classes.
- Frameworks generate dynamic proxies or classes whose count grows over time.
- Plugins or modules are loaded with separate class loaders.
- The application redeploys modules while old class loaders remain referenced.
- Caches, thread context class loaders, or registries retain class loaders longer than expected.

What needs checking is not only the number of loaded classes, but also the number of class loaders and their lifecycles. A reachable class loader can retain the metadata of the classes it defined.

## 4. Elastic Metaspace from Java 16

Java 16 introduced **JEP 387: Elastic Metaspace** into HotSpot. This change improves the Metaspace allocator to reduce memory waste, especially in applications that create many small class loaders. When classes are unloaded, unneeded Metaspace regions can be uncommitted and returned to the operating system at a finer granularity.

This makes Metaspace more elastic when applications load and unload classes along plugin or module lifecycles. However, you should not expect RSS to drop immediately or drop by the exact amount that `used` decreased:

- Metadata is freed when the class loader and associated classes become eligible for unloading.
- Chunks may be reused before needing to be returned to the operating system.
- Metaspace committed may decrease when the JVM uncommits empty regions.
- RSS also reflects heap, thread stacks, native memory, libraries, and other pages.

Therefore, after unloading classes, track Metaspace `used`, `committed`, and RSS together over time. A single snapshot is not enough to conclude a leak.

## 5. What Is Compressed Class Space?

On 64-bit HotSpot, when **compressed class pointers** are used, the JVM can represent pointers to class metadata as 32-bit offsets instead of full addresses. This reduces the size of class references in eligible configurations.

**Compressed Class Space** is the address space dedicated to Klass-type metadata managed under the compressed class pointers mechanism. It is a region associated with Metaspace, not a separate Java heap.

Related options:

- **-XX:+UseCompressedClassPointers:** enables compressed class pointers when supported by the JVM configuration.
- **-XX:CompressedClassSpaceSize=size:** sets the size of the address region reserved for compressed class space.
- **-XX:MaxMetaspaceSize=size:** sets the total limit for committed Metaspace, including committed compressed class space and the remaining Metaspace metadata.

In typical 64-bit HotSpot configurations of JDK 16, compressed class pointers are enabled by default when conditions permit. The default size of compressed class space is 1 GB. This is a **reserved** size and does not mean the JVM immediately uses 1 GB of RAM; the region is committed on demand.

### CCS Does Not Contain All Class Metadata

Not all metadata resides in Compressed Class Space:

- Klass-type metadata resides in class space when compressed class pointers are enabled.
- Other class metadata resides in the remaining part of Metaspace.
- If compressed class pointers are not used, a separate class space region may not be used in this manner.

Consequently, when reading Metaspace reports, understand that the class space line is a constituent part within the metadata scope; do not add it a second time to the Metaspace total.

### Distinguishing Compressed Class Pointers and Compressed Oops

The two mechanisms serve different purposes:

| Mechanism | Which References Are Compressed? |
| --- | --- |
| **Compressed oops** | References to Java objects on the heap |
| **Compressed class pointers** | References to class metadata in HotSpot |

Do not treat these two flags as the same thing. They can be enabled together in a HotSpot configuration, yet they control two different kinds of references.

## 6. Reserved, Committed, and Used

These are three critical concepts when reading JVM reports:

| State | Meaning | Equal to RAM Currently in Use? |
| --- | --- | --- |
| **Reserved** | The JVM sets aside a virtual address region for potential future use | No |
| **Committed** | The JVM has committed part of a region to back allocations | Not necessarily all resident in RAM |
| **Used** | Portion currently used by the allocator for data or metadata | Not necessarily equal to RSS |

For example, Compressed Class Space may reserve 1 GB of virtual address space while only committing a small fraction. A large reserved figure does not mean the process has consumed that much physical RAM.

Similarly, the heap may have a 2 GB max while committed is only 512 MB and used is 300 MB. You cannot treat max as the amount of RAM the process is currently using.

For Metaspace, `used` describes allocated metadata; `committed` is the region the JVM has committed; `reserved` is the address space set aside. These numbers help distinguish actual metadata demand from capacity the JVM is keeping ready.

## 7. RSS: Process Memory Currently Resident in RAM

**RSS (Resident Set Size)** is the number of memory pages belonging to the process that are currently in RAM as measured by the operating system. RSS is not a separate memory region managed by the JVM.

A Java process's RSS can include resident pages from:

- Java heap.
- Committed Metaspace and Compressed Class Space with resident pages.
- Thread stacks.
- JIT code cache.
- Garbage Collector data structures.
- Direct byte buffers and native allocations.
- JNI or third-party native libraries.
- Shared libraries and memory-mapped files.

RSS is not equal to **-Xmx**, not equal to heap committed, and not equal to total NMT committed. Operating systems vary in how they present metrics and account for shared pages; RSS is a metric for observing the process from the OS side.

### Viewing RSS on Linux

~~~bash
ps -o pid,rss,vsz,comm -p <pid>
~~~

- **rss:** Resident Set Size, typically displayed in KB.
- **vsz:** size of the process's virtual memory space.

You can check further in:

~~~bash
cat /proc/<pid>/status
~~~

Lines of common interest:

- **VmRSS:** current resident set size.
- **VmHWM:** peak RSS recorded.
- **VmSize:** size of virtual memory space.

VmRSS is an OS-level aggregate metric; it cannot be used to deduce heap or Metaspace individually. On Linux, the VmRSS field is an approximation; when more detailed mapping analysis is needed, inspect `smaps` or `smaps_rollup`. Shared library pages can be counted in the RSS of multiple processes, so do not sum RSS across processes and treat the result as unique physical RAM used.

### Viewing Process Memory on Windows

In PowerShell:

~~~powershell
Get-Process -Id <pid> |
    Select-Object Id, WorkingSet64, PrivateMemorySize64, VirtualMemorySize64
~~~

**WorkingSet64** represents the process's working set, i.e., the amount of pages present in physical memory as reported by Windows. **VirtualMemorySize64** is a virtual memory space metric; it does not mean RAM in use.

### Viewing RSS on macOS

You can use:

~~~bash
ps -o pid,rss,vsz,comm -p <pid>
~~~

Read units and meanings according to the tool of the operating system in use. When comparing across different machines or platforms, keep the measurement method consistent.

## 8. Why Can RSS Be Larger Than Heap?

Suppose a JVM has 400 MB heap used and 600 MB committed. The process RSS can still be 850 MB because the process also needs:

- Metaspace and class space.
- Stacks for threads.
- Code cache holding JIT-compiled code.
- Internal GC structures.
- Direct buffers or native memory.
- Library pages and files mapped into the process.

This is a normal situation. RSS measures the whole process, whereas heap used only measures Java objects occupying the heap.

Conversely, RSS can be much lower than total reserved memory because reserved virtual address space does not necessarily have corresponding physical pages.

Do not use the formula:

~~~text
RSS = Heap + Metaspace + Compressed Class Space
~~~

This formula is wrong because CCS is not an independent region to add on top of Metaspace, and RSS also contains many components outside the heap and metadata.

## 9. Observing Heap with jcmd and JMX

On JDK 16, you can use jcmd to view heap information:

~~~bash
jcmd <pid> GC.heap_info
~~~

This command provides an overview of the Java heap. It is a JVM metric, not the process RSS.

In an application, use **MemoryMXBean** to obtain heap information:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage heap =
    ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

System.out.println("Heap used: " + heap.getUsed());
System.out.println("Heap committed: " + heap.getCommitted());
System.out.println("Heap max: " + heap.getMax());
~~~

`getMax()` may return `-1` if the maximum limit cannot be determined. Do not assume all collectors or runtimes return the same value.

## 10. Observing Metaspace and Compressed Class Space

You can use **MemoryPoolMXBean** to list the memory pools provided by the JVM:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {

    String name = pool.getName();

    if (name.contains("Metaspace")
            || name.contains("Compressed Class Space")) {

        MemoryUsage usage = pool.getUsage();

        if (usage != null) {
            System.out.println("Pool: " + name);
            System.out.println("Used: " + usage.getUsed());
            System.out.println("Committed: " + usage.getCommitted());
            System.out.println("Max: " + usage.getMax());
        }
    }
}
~~~

Pool names and the set of memory pools depend on the JVM implementation. The example above illustrates pool names commonly seen in HotSpot; do not write business applications that hardcode a specific JVM vendor's pool names.

On JDK 16, you can inspect class loader statistics:

~~~bash
jcmd <pid> VM.classloader_stats
~~~

This command is useful when you suspect the number of class loaders keeps growing or old class loaders have not been freed. Available diagnostic commands may vary by JVM; check supported commands with:

~~~bash
jcmd <pid> help
~~~

## 11. Using Native Memory Tracking to View HotSpot Memory

**Native Memory Tracking (NMT)** tracks internal native memory regions managed by HotSpot. NMT is not enabled by default; it must be enabled when starting the JVM.

Example enabling summary mode:

~~~bash
java -XX:NativeMemoryTracking=summary -jar application.jar
~~~

Then retrieve the report:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

The report shows total reserved and committed, along with categories such as Java Heap, Class, Thread, Code, GC, and Compiler. The **Class** category helps observe native memory related to class metadata.

You can take a baseline after the application has started and stabilized:

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

After some time or after running a workload:

~~~bash
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

The diff report shows how each category increased or decreased relative to the baseline. If deeper analysis by call site is needed, enable detail mode right at startup:

~~~bash
java -XX:NativeMemoryTracking=detail -jar application.jar
~~~

NMT has limitations to keep in mind:

- NMT tracks internal HotSpot allocations; it does not fully track native allocations performed by third-party libraries, JNI, or JDK class libraries.
- NMT does not completely cover all memory regions related to CDS archives.
- NMT is not an RSS measurement tool; reserved and committed figures cannot directly substitute for OS metrics.
- JDK 16 documentation notes a performance overhead of about 5–10% when NMT is enabled; weigh this carefully before enabling it in production environments.

NMT is very useful for finding HotSpot memory categories that grow over time, but if RSS increases without NMT explaining it, investigate native libraries, JNI, direct buffers, and OS metrics further.

## 12. Correlating Metrics to Find the Cause of Memory Growth

Metrics should be collected at the same timestamp or over the same interval:

| Symptom | Investigation Direction |
| --- | --- |
| Heap used grows steadily after GC | Retained object references, unbounded caches or collections |
| Heap stable while Metaspace used grows | Class count growing, continuous new class loaders, or class loaders not unloading |
| CCS used grows near limit | Klass-type metadata count growing; check class loading and class loaders |
| Metaspace used drops while committed has not dropped | The JVM may keep chunks for reuse; continue monitoring over time |
| Heap and Metaspace stable while RSS grows | Check thread stacks, direct/native allocations, JNI, libraries, and mapped files |
| NMT committed increases in Thread | Thread count or stack memory increasing |
| NMT does not grow correspondingly while RSS grows | Check allocations outside NMT scope and shared/native mappings |
| High RSS while reserved is very large | Check actual resident pages; reserved is not RAM in use |

Do not conclude a memory leak simply because RSS rises after running a workload. You need to compare across multiple cycles, identify which memory category grew, and check whether it decreases or stabilizes after the workload finishes.

## 13. Distinguishing Types of OutOfMemoryError

The error message usually indicates which allocation area was exhausted:

| Message | Area Involved | What to Check |
| --- | --- | --- |
| OutOfMemoryError: Java heap space | Java heap | Object retention, heap size, workload |
| OutOfMemoryError: Metaspace | Class metadata in Metaspace | Class loading, class loader lifecycle, MaxMetaspaceSize |
| OutOfMemoryError: Compressed class space | Compressed class metadata area | CCS capacity and number of Klass-type class metadata |
| Native allocation failure or OS out-of-memory error | Native memory or OS limits | NMT, JNI, direct memory, threads, OS/cgroup limits |

`OutOfMemoryError: Compressed class space` does not mean the Java heap is full. Raising `-Xmx` does not directly resolve a CCS limit. Likewise, raising `MaxMetaspaceSize` does not automatically make a native allocation outside HotSpot succeed.

## 14. Procedure When RSS Grows Abnormally

1. Record RSS or working set from the OS along with PID and timestamp.
2. Run `jcmd <pid> GC.heap_info` to check the heap.
3. Gather class loader statistics with `jcmd <pid> VM.classloader_stats`.
4. If the JVM was started with NMT, retrieve `VM.native_memory summary` and compare with a baseline.
5. Check the Metaspace and Compressed Class Space memory pools via JMX.
6. Check thread count, direct buffers, and native libraries.
7. Compare metrics across multiple timestamps after the workload has stabilized.
8. Only adjust `-Xmx`, `MaxMetaspaceSize`, or `CompressedClassSpaceSize` after identifying the exact region reaching its limit.

If NMT must be enabled for a new investigation, the JVM must be restarted with the corresponding flag; NMT cannot be turned back on for an already-running process solely via `jcmd`.

## 15. Conclusion

The Java heap holds objects and arrays. Metaspace holds class metadata in native memory. Compressed Class Space is a region dedicated to part of Klass-type metadata when HotSpot uses compressed class pointers; it belongs to Metaspace management and must not be double-counted. RSS is the OS measurement of process memory pages currently resident in RAM, encompassing many components beyond the heap and Metaspace.

When reading metrics, separate `used`, `committed`, and `reserved`: `reserved` is address space set aside, `committed` is the region the JVM has committed, and `used` is the portion actively used by the allocator. None of those three numbers automatically equals RSS.

Java 16 with Elastic Metaspace can return unneeded metadata regions to the operating system after classes are unloaded. For diagnosis, combine `GC.heap_info`, `VM.classloader_stats`, JMX `MemoryPoolMXBean`, Native Memory Tracking, and OS RSS tools. Correlating metrics over time will pinpoint the exact growing memory region and prevent mistuning the heap when the real issue lies in native memory or class loading.

## References

- [JEP 387: Elastic Metaspace](https://openjdk.org/jeps/387)
- [JDK 16 Release Notes — JEP 387: Elastic Metaspace](https://www.oracle.com/java/technologies/javase/16all-relnotes.html)
- [Java SE 16 Garbage Collection Tuning Guide — Class Metadata](https://docs.oracle.com/en/java/javase/16/gctuning/other-considerations.html)
- [Java SE 16 Troubleshooting Guide — OutOfMemoryError](https://docs.oracle.com/en/java/javase/16/troubleshoot/troubleshoot-memory-leaks.html)
- [Java SE 16 Java Virtual Machine Guide — Native Memory Tracking](https://docs.oracle.com/en/java/javase/16/vm/java-virtual-machine-guide.pdf)
- [The jcmd Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jcmd.html)
- [The java Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/java.html)
- [Linux Kernel Documentation — /proc process memory fields](https://www.kernel.org/doc/html/latest/filesystems/proc.html)
