# Reserving Off-Heap Memory Instead of Allocating the Entire Container Limit to Java Heap

*Topic: Java 10 — Container Memory. This Knowledge article explains why **container memory limit differs from Java heap limit**; how to budget for heap, metaspace, JIT code cache, thread stacks, direct buffers, GC/JVM native allocations, JNI/mmap, and headroom; how to read cgroups, diagnose OOMs, test on Java 17+, and select JVM flags still appropriate on current JDKs.*

## 1. The Practical Question: Is Setting `-Xmx` Equal to the Entire Memory Limit Safe?

A Linux container is configured with a **1 GiB** memory limit. An operator assumes a Java application "uses memory mainly for the heap", so they set:

~~~bash
java -Xmx1g -jar app.jar
~~~

This is a **risky** decision. `-Xmx1g` only limits the maximum size of the **Java heap**, whereas the Java process and container also have other memory types:

- **Metaspace/class metadata** allocated by HotSpot from native memory.
- **JIT compiled code cache** and compiler data.
- **Thread stacks** and native structures for each platform thread.
- **Direct `ByteBuffer` / NIO** typically using native allocations outside the Java heap.
- **GC bookkeeping, remembered sets, native arenas, runtime structures**.
- **JNI/JVMTI/native libraries**, allocators not necessarily within HotSpot tracking scope.
- **Memory-mapped files, file cache, TLS/compression/network buffers** depending on the application.
- **Other processes in the same memory cgroup**, sidecars, or overhead charged against the limit if present.

Therefore, when the heap approaches `1 GiB`, just a little more native memory or charged cgroup pages can exceed the container limit. The operating system can **OOM-kill** the process even before Java itself throws `OutOfMemoryError: Java heap space`.

**Rule:**

~~~text
Container memory limit
    >= resident/charged memory of all relevant components
    = heap resident + native/other resident + file/cache charges + ...
      (per cgroup accounting, not a sum of all VM reservations)
~~~

Treat `-Xmx` as **part of the budget**, not the whole budget. Reserves are determined from **measurements at peak workload** and the margins needed to withstand GC, JIT, open connections, or thread growth.

### 1.1. "Reserving" Does Not Mean Always Keeping 50% of Heap Empty

There is no single "always leave 20%, 25%, 30%" ratio fitting every application. A service with hundreds of platform threads and native libraries has different needs from one using almost exclusively heap. Choose the reserve based on:

- Peak **committed/resident** heap and `-Xmx`.
- Measured Metaspace/code cache.
- Platform thread count and stack requirements.
- Direct buffer/Netty/native memory usage.
- GC/allocator overhead and memory fragmentation.
- Number of processes/sidecars in the cgroup, file page cache.
- Peak variance, warmup, traffic spikes, and availability requirements.

An **illustrative budget calculation** is helpful, yet cannot replace runtime measurements.

## 2. Two Different Layers of Limits: Cgroup and HotSpot

### 2.1. Container Limit

In Linux cgroup v2:

~~~text
/sys/fs/cgroup/memory.max
~~~

contains the cgroup's hard memory limit; it can be a byte count or `max` if no limit is set at that level. The file:

~~~text
/sys/fs/cgroup/memory.current
~~~

reports the memory currently charged to the cgroup and relevant descendants. These numbers are **cgroup-level**, potentially covering multiple processes and page cache, not a field describing only the Java heap.

If the cgroup reaches `memory.max` and reclaim is insufficient, the **kernel OOM killer** may select a process in the group to kill, depending on configuration and system state.

### 2.2. JVM Heap Limit

~~~bash
java -Xmx512m -jar app.jar
~~~

sets the maximum heap size to roughly 512 MiB in HotSpot. It **does not** forbid the JVM from allocating additional native memory outside the heap; it does not automatically set `MaxDirectMemorySize=0`, `MaxMetaspaceSize=0`, nor does it cap all thread stacks.

Similarly:

~~~bash
java -XX:MaxRAMPercentage=50 -jar app.jar
~~~

directs HotSpot to choose the heap limit as **a percentage** of the memory the JVM considers available for heap calculation, subject to VM heuristics and constraints. When container detection works, the base figure normally considers the hard memory limit. This is **heap sizing**, not a statement that total JVM RSS always stays ≤50% of the limit.

### 2.3. Container Awareness on Current JVMs

Since JDK 10, HotSpot has supported reading **Linux container** resource constraints, controlled by `-XX:+UseContainerSupport` on the corresponding platform. On common JDK 17/21/25 releases, this mechanism remains vital; cgroup v1/v2 data and runtime image/JDK build determine detection outcomes.

Note:

- `UseContainerSupport` is a **Linux-specific** flag in HotSpot; do not use Windows JVM test output as proof of reading cgroups.
- Without a finite `memory.max`, the JVM may size the heap based on more memory than you expect.
- `-XX:MaxRAM=...` can force the sizing basis for heap calculation, yet **does not set a Linux hard cgroup limit**.
- `-Xmx` sets an explicit heap max and usually **takes precedence over** the value computed from `MaxRAMPercentage`.
- Non-HotSpot JVMs and backported versions may detect containers differently; verify on the exact deployment runtime.

## 3. Memory Map: Heap, Non-Heap, and Native Are Not Identical

| Region | Example contents | Covered by `-Xmx`? | Typical observation |
| --- | --- | --- | --- |
| Java heap | Instances, arrays, object graphs, GC-managed objects | **Yes** | `MemoryMXBean.getHeapMemoryUsage`, GC logs, `jcmd GC.heap_info` |
| Metaspace | Class metadata, methods, classloaders | **No** | `MemoryPoolMXBean`, `jcmd VM.metaspace`, NMT `Class` |
| Compressed Class Space | Metadata space for class pointers in corresponding mode | **No** | NMT `Class`; distinguish reserved/committed |
| JIT Code Cache | Compiled machine code and code infrastructure | **No** | Code cache memory pools, NMT `Code` |
| Platform thread stacks | Call frames and stacks of OS-backed threads | **No** | NMT `Thread`, thread count, OS maps |
| Direct NIO buffers | `ByteBuffer.allocateDirect` | **No** | `BufferPoolMXBean` named `direct`, partial NMT |
| Memory-mapped buffers/files | File-backed mappings | **No** | `BufferPoolMXBean` `mapped`, OS/cgroup stats |
| GC native structures | Remembered sets, card tables, allocator bookkeeping | **Not completely** | NMT `GC`, GC logs |
| Compiler/VM internal | Compiler threads, arenas, symbols, internal tables | **No** | NMT `Compiler`, `Internal`, `Symbol` |
| JNI/native libraries | Native `malloc`/`mmap`, compression, DB drivers, TLS, ML runtimes | **No** | OS RSS/smaps, native profilers; NMT does not cover all |
| File cache/shared mappings | File/cache pages charged to the cgroup | **No** | `memory.stat`, `memory.current` |
| Sidecar/other processes | Agents, log collectors, helper processes sharing the cgroup | **No** | Kubernetes/container/cgroup metrics |

**Three easily confused terms:**

1. `MemoryMXBean.getNonHeapMemoryUsage()` is a measurement of **non-heap regions defined by the Java Management API**, **not the sum of all native memory** of the process.
2. **Off-heap** usually describes memory regions not managed by GC like the Java heap, such as direct buffers and native allocations.
3. **Native memory** is broader: VM internals, thread stacks, C/C++ allocations, metadata, compiler, `malloc`/`mmap`. There is no single `NonHeapSize` variable accurately spanning all of that.

If the heap graph stays flat while container memory climbs, checking **only the heap** leaves you missing data.

## 4. Setting an Example Budget for a 1 GiB Container

Suppose an application runs in a cgroup with hard limit:

~~~text
L = 1 GiB = 1024 MiB
~~~

An initial exploratory model:

| Item to account for | Illustrative budget |
| --- | ---: |
| Java heap cap `-Xmx` | 512 MiB |
| NIO direct-buffer limit | 128 MiB |
| Metaspace + JIT code + class metadata | 128 MiB |
| Platform thread stacks + GC + other JNI/native | 128 MiB |
| Headroom for RSS fluctuations, file cache, sidecar, and peaks | 128 MiB |
| **Total budget** | **1024 MiB** |

**This is an illustrative split, not a recommended 512/128/128/128/128 default for every application.** Hypothetical numbers must be replaced with real peak data. Some memory classes (such as code cache and thread stacks) have large **reserved** regions yet smaller **committed/resident** footprints, so do not sum all "reserved" numbers in tools directly as RSS. Conversely, JNI/native memory may not be recorded by NMT, so you cannot rely solely on NMT.

### 4.1. Pragmatic Planning Formula

At the operational level:

~~~text
L = memory limit actually enforced by the cgroup

H = maximum Java heap limit (-Xmx)
N = observed peak native/other memory plus projected growth
F = memory/file cache/sidecars charged within the same limit
S = reserve for peak spikes + measurement error + fragmentation

Aim for:
    H + N + F + S <= L

However:
    N, F, S must be measured/estimated consistently,
    not by summing "reserved" or overlapping counters.
~~~

Here `H` is the ceiling for worst-case planning, while `N` and `F` must be **non-double-counted categories** on the same frame of reference. If measuring `memory.current` for the cgroup total, **do not add heap RSS to `memory.current` again** because resident heap is already inside that total.

### 4.2. Why Is Headroom Needed Even When Every Region Has a Limit?

Not every native region has a simple hard cap, and peaks can align simultaneously: JIT compiles, many classes load, buffers flush, GC increases bookkeeping, connection pools expand, threads grow, and file cache warms. An application idling at 95–99% of its memory limit can easily be killed when workload state transitions.

The reserve may be smaller or larger than 128 MiB depending on load and runtime, but there must be a verifiable criterion that **peak container charged memory stays below the limit with a safety margin**.

## 5. `-Xmx`, `-Xms`, and `MaxRAMPercentage`: Using Them Properly

### 5.1. `-Xmx` Limits Max Heap

~~~bash
java -Xmx512m -jar app.jar
~~~

It does not dictate how much native memory is permitted. With a 512 MiB container limit and `-Xmx512m`, non-heap budget approaches 0 when the heap fills, making it unsafe.

### 5.2. `-Xms` Is Initial/Committed Heap, Not Native Reserve

~~~bash
java -Xms128m -Xmx512m -jar app.jar
~~~

Initial and maximum heap are two distinct numbers. A larger `Xms` can raise startup footprint; a large `Xmx` lets the JVM **reserve** a larger heap address space. Pages actually resident in RAM depend on commit/touch operations and the OS.

If using:

~~~text
-Xms512m -Xmx512m -XX:+AlwaysPreTouch
~~~

HotSpot can commit/touch large amounts of heap right at startup, increasing RSS and startup time. **Do not** think `Xmx` is the RAM the process currently uses at all times, nor think `Xms` always matches RSS byte-for-byte.

### 5.3. `-XX:MaxRAMPercentage`

For example, with a 1 GiB container hard limit, if the VM detects the limit properly and you choose:

~~~bash
java -XX:MaxRAMPercentage=50 -jar app.jar
~~~

max heap is usually close to **512 MiB**, before specific constraints/rounding. Percentage sizing lets the heap adapt when **redeploying the JVM** into environments with different memory limits; it does not mean every thread pool and JIT automatically scales accordingly.

According to JDK 25 `java` docs, HotSpot's default `MaxRAMPercentage` is **25%**, with exceptions/heuristics for small heaps and other situations. Do not assume the default automatically reserves 75% for native memory or represents an optimal ratio: the default is merely **heap sizing ergonomics**.

### 5.4. `-Xmx` Takes Precedence Over Percentage

Tested with HotSpot JDK 24:

~~~bash
java -XX:MaxRAM=1g -XX:MaxRAMPercentage=50 \
     -XX:+PrintFlagsFinal -version
~~~

returns:

~~~text
MaxRAM = 1073741824
MaxRAMPercentage = 50.000000
MaxHeapSize = 536870912
~~~

`536870912` is **512 MiB**.

When adding `-Xmx128m`:

~~~bash
java -XX:MaxRAM=1g -XX:MaxRAMPercentage=90 \
     -Xmx128m -XX:+PrintFlagsFinal -version
~~~

returns:

~~~text
MaxRAM = 1073741824
MaxRAMPercentage = 90.000000
MaxHeapSize = 134217728
~~~

`134217728` bytes is **128 MiB**, because the explicit heap cap beats the percentage calculation. This is a **sizing-flag verification**, not a test running inside a 1 GiB cgroup: `MaxRAM=1g` fixes the heap calculation basis on the test machine and **does not create a Linux kernel cgroup limit**.

### 5.5. Do Not Set Both Percentage and `-Xmx` Thinking Both Cap Together

If running:

~~~bash
java -Xmx800m -XX:MaxRAMPercentage=50 -jar app.jar
~~~

never write in operational docs that the JVM heap is guaranteed to be 50% of the container limit. `-Xmx` already sets the explicit heap ceiling, and the percentage is not an independent safety layer.

**Deployment convention:** pick one primary mechanism in release configs (fixed heap or percentage), and verify the effective value via `PrintFlagsFinal` / `Runtime.maxMemory()` inside the container itself.

## 6. Direct Memory: An Off-Heap Region That Can OOM While Heap Has Space

### 6.1. `ByteBuffer.allocateDirect`

~~~java
ByteBuffer direct = ByteBuffer.allocateDirect(8 * 1024 * 1024);
~~~

A direct buffer's payload region typically resides in native memory outside the Java heap. The Java `ByteBuffer` object describing the buffer still lives on the heap (along with supporting objects), yet **the 8 MiB data** is not an 8 MiB Java heap array.

Direct buffers help I/O, networking, frameworks, and native integration; however, over-allocating can swell native footprint. Long-held references, unbounded pools, or improper release can keep off-heap resources alive even while heap metrics look normal.

### 6.2. `-XX:MaxDirectMemorySize`

~~~bash
java -Xmx512m -XX:MaxDirectMemorySize=128m -jar app.jar
~~~

This flag caps **a class of `java.nio` direct-buffer allocations**. It **does not** limit total native memory from JNI, metaspace, thread stacks, code cache, and other allocators. If left unconfigured, the VM picks a direct-buffer limit per internal JDK policy; do not treat a guessed value as a permanent contract.

**Do not use `MaxDirectMemorySize=128m` to conclude "maximum native memory is 128 MiB".** JNI/Netty/native `malloc` and other parts may lie outside the same accounting mechanism.

### 6.3. Direct Buffers Can OOME Before Cgroup OOM

A program requesting 8 MiB of direct memory with:

~~~bash
java -Xmx128m -XX:MaxDirectMemorySize=4m DirectMemoryLimitDemo
~~~

can be rejected at the direct buffer allocation layer even though the heap has plenty of space. This is an important difference between a **Java-level resource limit** and a **cgroup limit**.

In real applications, **do not catch `OutOfMemoryError` and keep handling requests as if nothing happened**. The example in section 12 catches OOME only to demonstrate the demo's boundary; on real memory exhaustion, halt or recover under a clear policy.

### 6.4. Monitoring via `BufferPoolMXBean`

~~~java
for (BufferPoolMXBean p :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.println(p.getName() + ": "
            + p.getCount() + ", "
            + p.getTotalCapacity() + ", "
            + p.getMemoryUsed());
}
~~~

This snippet runs inside a method and requires importing `java.lang.management.BufferPoolMXBean` and `java.lang.management.ManagementFactory`.

- `getCount()`: estimated number of buffers.
- `getTotalCapacity()`: estimated total buffer capacity in the pool.
- `getMemoryUsed()`: estimated memory used by the VM for the pool, **which may differ from `totalCapacity`** and can return `-1` if unavailable.

Do not unconditionally add `getMemoryUsed()` onto measured RSS because both numbers may reflect the same RAM pages differently.

## 7. Metaspace and Class Metadata

Metaspace holds class, method, and VM-managed class metadata structures. In modern HotSpot, class metadata **does not reside in the Java object heap**. Applications using dependency injection, bytecode generation, serialization frameworks, proxies, or many classloaders can consume substantial metaspace.

It can be capped:

~~~bash
java -XX:MaxMetaspaceSize=192m -jar app.jar
~~~

This sets a **ceiling** on metaspace per HotSpot, though setting it too low can cause class loading to hit `OutOfMemoryError: Metaspace`. Do not "set it low just to save memory" before measuring class/classloader counts and peaks.

### 7.1. `MetaspaceSize` Differs from `MaxMetaspaceSize`

- `-XX:MetaspaceSize=...`: a **GC trigger threshold** related to class metadata, not a cap on all native memory.
- `-XX:MaxMetaspaceSize=...`: **maximum** for metaspace per HotSpot.

Fixing a common mistake: setting only `MetaspaceSize=64m` does **not** mean the process will never use more than 64 MiB of metaspace.

### 7.2. Compressed Class Space and Virtual Reservation

A JVM may **reserve** a large virtual address space for compressed class space or class structures while only a small fraction is **committed** and backed by resident pages. Thus, when NMT reports:

~~~text
Class (reserved=... , committed=...)
~~~

do not take the huge `reserved` number and conclude the JVM consumed that much physical RAM. Read both fields and compare with RSS/cgroup.

### 7.3. Classloader Leaks Do Not Always Trigger Heap OOME First

If an application continually creates new classloaders, dynamic proxies, or bytecode-generated classes and retains references, metaspace can steadily climb. Heap metrics may not immediately show the full native cost.

How to investigate:

- `jcmd <pid> VM.metaspace`.
- NMT `Class` category over time.
- Class loading/unloading counts and classloader graphs.
- Compare across deploys/hot reloads; verify classloaders are properly released.

Do not try to fix a classloader leak merely by increasing `-Xmx`, because the heap cap does not directly control metaspace.

## 8. JIT Code Cache, GC Structures, VM Internals

### 8.1. JIT Compiled Code Cache

HotSpot compiles frequently executed methods into machine code, stored in the code cache region. There is also runtime code/metadata, stubs, and compiler data. This region **is not bounded by `-Xmx`**.

A flag you may see:

~~~text
-XX:ReservedCodeCacheSize=<size>
~~~

However, `ReservedCodeCacheSize` is space set aside for the code cache by the VM; it does not mean all of it is resident or that every JIT native allocation sits inside it. Shrinking it too low can throttle JIT compilation and hurt throughput.

In NMT, the `Code` and `Compiler` categories help observe part of this cost.

### 8.2. GC Bookkeeping

The garbage collector must maintain region-management structures, mark bits, remembered sets, card tables, queues, or other metadata. These structures can scale with heap size, allocation rate, region/thread count, and collector.

Saying `Xmx=512m` **does not mean all GC costs fit inside 512 MiB**. Certain GC data lives outside the heap and shows up under NMT `GC` or other categories.

Do not apply a blanket formula like "GC native overhead = 5% of heap" as an exact law. G1, Parallel GC, ZGC, and JDK versions have different designs. Measure with **the collector you actually use**.

### 8.3. JNI/JVMTI/Native Libraries

Compression/decompression libraries, TLS, socket transports, machine learning, database native clients, hardware libraries, or instrumentation agents can call `malloc`/`mmap` outside HotSpot memory tracking.

This is why NMT **does not cover every native byte** in the process. NMT categories reflect HotSpot's view, not replacing `/proc/<pid>/smaps_rollup`, cgroup accounting, and native profilers during diagnosis.

## 9. Platform Thread Stacks and Thread Counts

A Java platform thread typically has its own stack tied to an OS thread. The heap cap does not directly limit how many platform threads can be created, and stacks cannot be treated as Java object arrays inside the heap.

Stack size can be tuned with:

~~~bash
java -Xss1m -jar app.jar
~~~

However, understand:

- `-Xss` controls each platform thread's stack region per VM/platform, not total JVM native memory.
- **1 MiB stack reservation × 500 threads ≈ 500 MiB virtual address reservation** is a rough calculation; **it does not mean 500 MiB resident**. Only committed/touched pages affect physical footprint per OS mechanics.
- Large thread counts add native thread descriptors, stacks, scheduling, and other resources.
- Setting stack too small can cause `StackOverflowError` at moderate call depths; setting it too large can pressure native memory/thread creation limits.
- `OutOfMemoryError: unable to create native thread` can result from insufficient native memory, PID/thread limits, OS limits, or other quotas, **not** just the heap.

### 9.1. Virtual Threads on JDK 21+ Are Not One Dedicated OS Stack per Task

JDK 21 introduced virtual threads. Never multiply `-Xss` by the number of **virtual threads** as though each virtual thread had an independent OS platform thread stack. Virtual threads use continuations scheduled on carrier/platform threads; they still consume heap and VM/runtime resources, and are not "free".

If a system migrates from thousands of platform threads to virtual threads, the native thread stack profile can shift, yet heap/continuation state, library pinning, and connection concurrency must be evaluated separately. Do not solve container memory issues simply by swapping executors without observing actual peaks.

## 10. Reserved, Committed, RSS, and Cgroup Charge: Four Different Numbers

### 10.1. Reserved Virtual Memory

`Reserved`: a virtual address space range set aside for potential VM use. `Java Heap reserved=512 MiB` does not automatically mean the container was charged a full 512 MiB of RAM.

### 10.2. Committed Memory

`Committed`: regions committed by the VM/OS under memory management. However, **HotSpot committed memory does not always equal physical RSS** at the same moment; there may be untouched pages, shared pages, page reclamation, or special accounting.

### 10.3. RSS (Resident Set Size)

RSS is the pages currently resident in RAM for a process per OS metrics, including private and shared mappings. **Summing RSS across multiple processes can double-count shared pages.** Some environments use PSS/USS to apportion shared memory more accurately.

### 10.4. Cgroup `memory.current`

`memory.current` reflects total memory currently charged to the cgroup (and descendants per hierarchy). It can include anonymous memory, page cache, kernel memory, and more depending on cgroup accounting. It is **not** `Runtime.maxMemory()` and not a simple sum of NMT committed.

Example:

~~~text
Java heap max        = 512 MiB
Java heap committed  = 256 MiB
NMT Class reserved   = 1 GiB (e.g., address space)
NMT Class committed  = 30 MiB
Process RSS          = 410 MiB
Cgroup memory.current= 470 MiB
Cgroup memory.max    = 1024 MiB
~~~

These are **hypothetical figures to distinguish metrics**, not logs from a specific JVM. Never add 1 GiB Class reserved onto 410 MiB RSS and claim the container used 1.4 GiB. Part of NMT committed is already inside RSS, while `memory.current` can charge items outside process RSS.

**Rule when building dashboards:** label each metric explicitly as JVM heap, JVM NMT, process RSS/PSS, cgroup current, or orchestrator working set; do not merge across measurement systems without explanation.

## 11. Complete Java 17+ Example: Heap Cap, Direct Buffer, and Platform Threads

Demo objectives:

1. Verify `-Xmx128m` caps heap around 128 MiB.
2. Verify `MemoryMXBean` reports non-heap usage without representing all native memory.
3. Allocate an **8 MiB direct buffer** outside the Java heap and inspect `BufferPoolMXBean`.
4. Run 3 short-lived platform threads, wait safely, and shut down cleanly.
5. Avoid hardcoding JDK/OS-dependent RSS or non-heap byte numbers.

### 11.1. Complete Java File

~~~java
// File: ContainerMemoryBudgetDemo.java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;

public final class ContainerMemoryBudgetDemo {
    private static final int MIB = 1024 * 1024;

    public static void main(String[] args) throws InterruptedException {
        long maxHeap = Runtime.getRuntime().maxMemory();
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();

        System.out.println("heap cap <= 128 MiB = "
                + (maxHeap <= 128L * MIB));
        System.out.println("heap cap >= 120 MiB = "
                + (maxHeap >= 120L * MIB));
        System.out.println("nonheap bean used > 0 = "
                + (memory.getNonHeapMemoryUsage().getUsed() > 0));

        ByteBuffer direct = ByteBuffer.allocateDirect(8 * MIB);
        direct.putInt(0, 0x1234ABCD);
        System.out.println("direct buffer = " + direct.isDirect());
        System.out.println("direct data retained = "
                + (direct.getInt(0) == 0x1234ABCD));

        BufferPoolMXBean directPool =
                ManagementFactory.getPlatformMXBeans(
                        BufferPoolMXBean.class).stream()
                        .filter(p -> "direct".equals(p.getName()))
                        .findFirst()
                        .orElseThrow();

        System.out.println("direct buffers observed >= 1 = "
                + (directPool.getCount() >= 1));
        System.out.println("direct capacity >= 8 MiB = "
                + (directPool.getTotalCapacity() >= 8L * MIB));

        CountDownLatch started = new CountDownLatch(3);
        CountDownLatch release = new CountDownLatch(1);
        List<Thread> workers = new ArrayList<>();

        try {
            for (int i = 0; i < 3; i++) {
                Thread worker = new Thread(() -> {
                    started.countDown();
                    try {
                        release.await();
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    }
                }, "memory-demo-" + i);
                workers.add(worker);
                worker.start();
            }

            started.await();
            System.out.println("platform workers alive = "
                    + workers.stream().allMatch(Thread::isAlive));
        } finally {
            release.countDown();
            for (Thread worker : workers) {
                worker.join();
            }
        }

        System.out.println("workers terminated = "
                + workers.stream().noneMatch(Thread::isAlive));
        System.out.println("buffer value still valid = "
                + (direct.getInt(0) == 0x1234ABCD));
    }
}
~~~

**Note:** This is a short demo program, not using a real container limit; it sets several JVM flags to test separating memory regions. `MemoryMXBean`/`BufferPoolMXBean` results are a snapshot of the **test runtime**, not a measurement of total cgroup memory.

### 11.2. Compile/Run on Java 17+

~~~bash
javac --release 17 ContainerMemoryBudgetDemo.java

java -Xms64m -Xmx128m \
     -XX:MaxDirectMemorySize=16m \
     -XX:NativeMemoryTracking=summary \
     ContainerMemoryBudgetDemo
~~~

On PowerShell:

~~~powershell
javac --release 17 ContainerMemoryBudgetDemo.java
java '-Xms64m' '-Xmx128m' '-XX:MaxDirectMemorySize=16m' '-XX:NativeMemoryTracking=summary' ContainerMemoryBudgetDemo
~~~

`-XX:NativeMemoryTracking=summary` enables tracking for the diagnostic workflow in section 13. **NMT is off by default** and incurs overhead; it is not needed merely for the Java program to run.

### 11.3. Stdout Verified on HotSpot JDK 24

~~~text
heap cap <= 128 MiB = true
heap cap >= 120 MiB = true
nonheap bean used > 0 = true
direct buffer = true
direct data retained = true
direct buffers observed >= 1 = true
direct capacity >= 8 MiB = true
platform workers alive = true
workers terminated = true
buffer value still valid = true
~~~

In the test, the 128 MiB cap applied properly and an 8 MiB direct buffer could be allocated since the chosen direct-buffer limit was 16 MiB. No RSS byte counts are hardcoded because they vary by VM and OS.

### 11.4. Explaining the Output

- `heap cap <= 128 MiB = true`: the app received the configured heap cap.
- `nonheap bean used > 0 = true`: the VM has active non-heap regions; **not** total native RSS.
- `direct buffer = true`: `ByteBuffer` uses a direct buffer.
- `direct data retained = true`: the 32-bit value in direct memory remains intact.
- `direct buffers observed >= 1` and `direct capacity >= 8 MiB`: Management API detects the buffer pool properly.
- `platform workers alive = true`: three threads were alive/waiting at the snapshot, making native stacks/resources a real factor.
- `workers terminated = true`: the demo joins workers cleanly, avoiding thread leaks.
- `buffer value still valid = true`: the buffer stays alive until the end; purely to illustrate scope, not advice to hold direct buffers indefinitely.

### 11.5. Do Not Use This Demo to Predict RSS

Running `ByteBuffer.allocateDirect(8MiB)` does not let you conclude "`container.current` increases by exactly 8 MiB": alignment, allocator, page-touch, native memory overhead, file/cache accounting, and JVM runtime state can differ. To measure cgroup RSS, run **inside a Linux container**, sample `memory.current` before/after under identical conditions, and repeat measurements.

## 12. Second Example: Separate Direct-Memory Limit Even While Heap Can Still Allocate

### 12.1. Complete Java File

~~~java
// File: DirectMemoryLimitDemo.java
import java.nio.ByteBuffer;

public final class DirectMemoryLimitDemo {
    public static void main(String[] args) {
        byte[] heap = new byte[1024 * 1024];
        heap[0] = 7;

        System.out.println("heap allocation succeeds = "
                + (heap[0] == 7));
        try {
            ByteBuffer.allocateDirect(8 * 1024 * 1024);
            System.out.println("direct allocation rejected = false");
        } catch (OutOfMemoryError directLimit) {
            System.out.println("direct allocation rejected = true");
        }
    }
}
~~~

**Warning:** `catch (OutOfMemoryError)` in this program is purely an **illustrative operation**. Do not copy continuing after an OOME into production business logic; system state may already be severely resource-starved.

### 12.2. Compile/Run

~~~bash
javac --release 17 DirectMemoryLimitDemo.java

java -Xmx128m \
     -XX:MaxDirectMemorySize=4m \
     DirectMemoryLimitDemo
~~~

Stdout verified on HotSpot JDK 24:

~~~text
heap allocation succeeds = true
direct allocation rejected = true
~~~

At this point, the small heap allocation succeeds while the 8 MiB direct buffer allocation exceeds the 4 MiB direct limit. Thus **multiple independent memory limits exist**, not just one heap number.

Do not confuse a capped direct-allocation error with a **cgroup OOM kill**: this example sets no Linux `memory.max` and does not show a kernel process kill.

## 13. Native Memory Tracking (NMT): Observing Properly and Knowing Its Limits

HotSpot provides **Native Memory Tracking**, commonly called **NMT**, to monitor memory categories across HotSpot-tracked subsystems.

Enable at startup:

~~~bash
java -XX:NativeMemoryTracking=summary -Xmx512m -jar app.jar
~~~

Or when more detail is needed:

~~~bash
java -XX:NativeMemoryTracking=detail -Xmx512m -jar app.jar
~~~

Then use `jcmd` (from a compatible JDK) against the **running** process:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

These commands are **supported by JDK 25 documentation**, not stdout generated by the lesson's demos. `<pid>` must be replaced with an actual PID, and attach tools require matching permissions and runtime/container namespaces.

### 13.1. Categories to Read

Category names may change or be added across releases, for example:

| NMT category | Information to observe |
| --- | --- |
| `Java Heap` | Reserved/committed heap region |
| `Class` | Class metadata and compressed class space |
| `Thread` | Native thread structures, stack reservation/commit |
| `Code` | Code cache/JIT code |
| `GC` | GC native structures |
| `Compiler` | Compiler/JIT infrastructure |
| `Internal`, `Symbol`, `Arena Chunk` | Other VM internal items |
| `Native Memory Tracking` | Memory overhead of tracking itself |

In the report:

~~~text
Total: reserved=... MB, committed=... MB
- Java Heap (reserved=... MB, committed=... MB)
- Class     (reserved=... MB, committed=... MB)
- Thread    (reserved=... MB, committed=... MB)
- Code      (reserved=... MB, committed=... MB)
- GC        (reserved=... MB, committed=... MB)
~~~

This is an **illustration of log structure**, not exact output from a PID in the lesson.

### 13.2. NMT Does Not Track All Native Memory

Per Oracle JDK 25 guidance, NMT **does not** track every allocation from native third-party code and has limitations for native memory in parts of JDK libraries, CDS archives, or JNI callers. Therefore:

~~~text
NMT total committed != guaranteed total process RSS
NMT total reserved  != container memory.current
~~~

If `memory.current` or RSS climbs steadily while NMT categories do not grow proportionally, inspect:

- JNI/third-party native allocators.
- Memory-mapped files/page cache.
- File descriptors/network stacks.
- Regions limited in tracking/OS accounting.
- Other processes in the same cgroup.
- Fragmentation and native allocator behavior.

### 13.3. Reserved and Committed Are Two Separate Columns

An NMT report may show a huge Class `reserved` due to **compressed class space virtual reservation**, while `committed` is small. Do not report "the JVM used RAM exceeding the container limit" just because `NMT Total reserved` exceeds `memory.max`. These numbers **do not share the same meaning**.

### 13.4. NMT Has Overhead

Oracle documentation notes NMT can incur **5–10% performance overhead** plus additional tracking metadata memory. Do not leave `detail` enabled permanently in production just for a pretty dashboard. Use staging or controlled diagnostic windows; in production, if `summary` is needed, measure overhead and maintain an enable/disable policy.

NMT must be enabled **at JVM startup**; `jcmd` can shut tracking down, yet cannot start NMT on a process originally started with NMT off.

## 14. Observing Linux Cgroup v2 and Process Memory

### 14.1. Reading Memory Limit and Current State

In a container using cgroup v2 with the matching mount path:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

Explanation:

- `memory.max`: hard limit, may be `max`.
- `memory.current`: current charged memory.
- `memory.peak`: peak charged memory over the kernel-provided window.
- `memory.events`: pressure/limit/oom events; inspect `oom` and `oom_kill` when available.
- `memory.stat`: breakdown of charged memory categories, including anonymous/file/kernel per the kernel.

These file paths match a cgroup v2 hierarchy **when controllers are mounted there**. Do not assume every Linux host/container shares the exact mount path, especially in cgroup v1/hybrid setups or Kubernetes namespaces with differing layouts.

### 14.2. Why Does `memory.current` Differ from `RSS`?

Cgroup memory accounting includes items charged to the cgroup and descendants, not just private pages of one process. A sidecar running in the same cgroup can raise `memory.current` even when the Java process RSS stays unchanged.

Therefore, to judge **pod** memory pressure, understand how pod/container groups are structured in the orchestrator, inspect the right cgroup level, and avoid silently mixing numbers from different scopes.

### 14.3. Process-Level on Linux

~~~bash
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
~~~

`VmRSS` and `Rss`/`Pss`/`Private_*` fields help inspect resident mappings. With appropriate permissions, you can run:

~~~bash
ps -o pid,rss,vsz,nlwp,cmd -p <pid>
~~~

- `rss` is resident size per OS/tool.
- `vsz` is virtual address size, often large due to reservations; do not compare directly against the cgroup hard limit.
- `nlwp` is the OS thread count of the process at measurement time, not identical to Java virtual thread count.

Do not take `vsz > memory.max` as proof of OOM. JVMs reserve large virtual spaces while committing/touching only a portion.

### 14.4. Relevant Java/JDK Logs

~~~bash
java -Xlog:os+container=debug -jar app.jar
java -Xlog:gc*=info -jar app.jar
java -XX:+PrintFlagsFinal -version
~~~

`-Xlog:os+container` clarifies Linux HotSpot container detection; `gc*` shows collector/heap behavior; `PrintFlagsFinal` displays `MaxHeapSize`, `MaxRAMPercentage`, `MaxMetaspaceSize`, and flag origins (command line vs. ergonomics).

CPU/memory limit logs are not a guarantee of container capacity: cross-check OS cgroups and the real runtime.

## 15. When a Container Hits OOM: Two Very Different Situations

### 15.1. Java `OutOfMemoryError`

Example messages:

~~~text
java.lang.OutOfMemoryError: Java heap space
java.lang.OutOfMemoryError: Metaspace
java.lang.OutOfMemoryError: Direct buffer memory
java.lang.OutOfMemoryError: unable to create native thread
~~~

Messages depend on VM/code path and need not match these exact phrases across every JDK. Common thread: **the JVM raised an allocation failure at the Java level**. Causes must be analyzed accordingly:

- Heap: object retention, allocation peaks, live set too large for `Xmx`.
- Metaspace: class/classloader count, dynamic proxies, metadata growth, `MaxMetaspaceSize`.
- Direct: direct buffer usage/pools/caps, retention, NIO frameworks.
- Native thread: OS thread limits, stack reserve, memory, resource quotas.

In some cases, the JVM may throw the error and keep running; however, relying on recovery from resource exhaustion is not a normal operational strategy.

### 15.2. Linux Kernel/Container OOM Kill

When a memory cgroup hits its limit and reclaim fails, the kernel may kill the process. The Java application may **not have time to throw or log `OutOfMemoryError`**. Kubernetes typically displays container termination reason `OOMKilled` in such cases.

Signals to check:

~~~bash
cat /sys/fs/cgroup/memory.events
kubectl describe pod <pod>
kubectl get pod <pod> -o json
~~~

The `kubectl` commands require a kubecontext/permissions; `<pod>` is a pod name placeholder, **not to be run verbatim**. In `memory.events`, an increment in `oom_kill` is evidence a process in the cgroup was killed by the OOM killer; correlate with cgroup scope/level and timestamp.

An exit code like `137` can appear when a process receives `SIGKILL`, yet **do not use 137 alone as 100% certification of OOM**: `SIGKILL` has multiple causes. Use the runtime/kube termination reason, kernel events, and time correlation.

### 15.3. Why Can Raising `-Xmx` Make `OOMKilled` Worse?

If the container limit is fixed and RSS is already near the ceiling, raising `Xmx` lets the heap consume more, **shrinking native and page cache headroom**. The service may stop hitting `Java heap space` early, yet suffer a kernel kill of the whole process.

Conversely, lowering `Xmx` too far can cause heavy GC, longer pauses, and heap OOME. Sizing must balance **live heap**, native memory, and container pressure rather than pulling only one lever.

## 16. Designing Kubernetes Memory Limits Intentionally

Illustrative YAML showing a 1 GiB container memory limit and 512 MiB JVM heap:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: memory-budget-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: memory-budget-demo
  template:
    metadata:
      labels:
        app: memory-budget-demo
    spec:
      containers:
        - name: app
          image: example/memory-budget-demo:1.0
          resources:
            requests:
              memory: "768Mi"
            limits:
              memory: "1Gi"
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-Xmx512m -XX:MaxDirectMemorySize=128m"
~~~

**This is a configuration example**, with no guarantee the image at `example/...` exists; replace with a real artifact following your project's provenance and policies.

Meaning:

- Kubernetes `limits.memory: 1Gi` creates the corresponding container/runtime hard limit.
- `requests.memory: 768Mi` participates in scheduling/resource reservations, **not replacing the hard limit**.
- `-Xmx512m` caps the heap at roughly 512 MiB.
- `-XX:MaxDirectMemorySize=128m` caps the corresponding `java.nio` direct-buffer allocation path, **not total native memory**.
- The remainder must suffice for metaspace, code, threads, GC, JNI, file cache, and measured headroom.

**Do not treat `1Gi - 512Mi = 512Mi` as guaranteed protected native space.** If the application performs unbounded JNI native allocations, that portion can grow past the budget. A CPU/memory spike can still cause `OOMKilled`.

### 16.1. Percentage-Based Alternative

In environments where the heap should scale with the hard memory limit:

~~~yaml
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-XX:MaxRAMPercentage=50 -XX:MaxDirectMemorySize=128m"
~~~

Use this approach when HotSpot container detection has been verified in the exact deployment. If the JDK misreads the cgroup or `memory.max=max`, the percentage may be calculated against larger host memory than expected. Avoid also passing `-Xmx` while assuming `MaxRAMPercentage` still controls the outcome.

### 16.2. Pods Containing Sidecars

A pod with a Java app, a sidecar proxy, and a log agent needs **separate memory budgets** matching how the runtime limits each container and metric scopes. Do not blindly assume pod memory = Java heap + Java native only. Monitor each container individually, and if using pod-level metrics, avoid confusing the aggregate with a single container's limit.

### 16.3. Small Quotas

In containers with only 128–256 MiB, JVM and native overhead represent a substantial share. `MinRAMPercentage`/small-heap heuristics and runtime behaviors can make the heap ceiling differ from naive multiplication. **Always measure `Runtime.maxMemory()` and startup RSS**. If the runtime cannot start with adequate headroom, raise the limit or shrink the footprint with evidence-backed fixes rather than stuffing the whole container into `-Xmx`.

## 17. How to Reduce Off-Heap Memory?

### 17.1. Trim Unnecessary Platform Threads

If thread count spikes abnormally, inspect executor lifecycles, queue limits, connection pools, and HTTP frameworks. Tune with proper concurrency caps/backpressure before tuning `-Xss`. Lowering `-Xss` can shrink per-thread reservations, yet requires testing call depth and native stack behavior.

### 17.2. Bound Direct-Buffer Pools to Workload

Measure `BufferPoolMXBean`, network framework buffer allocators, and pooling/retention. Where useful, set `-XX:MaxDirectMemorySize` as a guardrail and configure dedicated pool caps to avoid holding buffers indefinitely. Do not set a direct limit so low that networking fails with direct OOME under load spikes.

### 17.3. Inspect Classloader Lifetimes

Long-retained classloaders keep metadata alive. Systems deploying/reloading frequently must verify class unloading, proxy generation, and metaspace. A moderate `MaxMetaspaceSize` can catch errors earlier, yet does not fix a leak by itself.

### 17.4. Choose Appropriate JVM/GC and Heap Sizing

GC overhead varies across collectors. Collector choice should be driven by latency/throughput/heap size and workload, not just shrinking one NMT category. Choices can affect thread counts and native overhead, so benchmark every GC change.

### 17.5. JNI/Native Allocator Diagnosis

If OS RSS rises while NMT stays flat, use native profiling, `smaps_rollup`, and native library docs. Avoid repeatedly raising `-Xmx` — growing the heap does not fix unfreed native allocations from C/C++ libraries.

### 17.6. Mapped Files / Page Cache

If the workload uses `MappedByteBuffer`, memory-mapped indexes, or heavy file I/O, inspect file/cache charges. Many pages are reclaimable, yet the cgroup still experiences pressure; measure `memory.stat` and resident pages instead of blaming every growth on a heap leak.

## 18. Data-Driven Budgeting Process

A safe step-by-step workflow:

1. **Confirm hard limit**: read `memory.max` from the real container and orchestration manifest.
2. **Confirm effective JVM heap**: log `Runtime.maxMemory()`, `Xmx`, `MaxRAMPercentage`, and NMT if enabled.
3. **Measure at steady state**: service after warmup, DB/HTTP connections, and primary caches ready.
4. **Measure at peak workload**: concurrency, traffic patterns, batch sizes, file uploads, response payloads, warm caches.
5. **Record cgroup peak/OOM**: `memory.current`, `memory.peak`, `memory.events`, `memory.stat`.
6. **Record process resident/threads**: RSS/PSS, platform thread count, and major native allocations.
7. **Record heap/GC**: live set, allocation rate, peak committed heap, pause/throughput.
8. **Record direct/metaspace/code**: `BufferPoolMXBean`, `MemoryPoolMXBean`, NMT categories, and growth.
9. **Check external native**: JNI/agents/mmap if NMT does not account for RSS.
10. **Calculate headroom accounting for variance**: avoid setting `Xmx` close to `memory.max`.
11. **Test multiple heap/limit levels**: keep workload, GC, and resource limits comparable.
12. **Pick SLOs/guardrails**: peak container usage, OOMKill count, heap OOM, p99 latency, GC overhead.
13. **Freeze rollback-ready config**: JDK build, flags, limit, image, and load profile.
14. **Monitor post-deploy**: if growth patterns shift, investigate before raising memory.

### 18.1. Suggested Metric Tracking Table

| Metric | Unit / source | Meaning |
| --- | --- | --- |
| `memory.max` | bytes, cgroup | Hard limit |
| `memory.current` | bytes, cgroup | Current charged memory |
| `memory.peak` | bytes, cgroup | Peak charged memory |
| `memory.events oom_kill` | count, cgroup | Kernel OOM kill evidence |
| Java heap used/committed/max | bytes, JVM | Java objects/heap |
| Metaspace used/committed | bytes, JVM/JFR/NMT | Class metadata |
| Code Cache used | bytes, JVM pool/NMT | JIT code |
| Direct buffer count/capacity/used | count/bytes, `BufferPoolMXBean` | NIO direct allocations |
| Platform thread count | count, JVM/OS | Source of stack/native overhead |
| NMT summary/diff | bytes, HotSpot | HotSpot internal regions |
| Process RSS/PSS | bytes, OS | Resident memory |
| GC pause/allocation rate | ms, bytes/s | Heap sizing trade-off |
| Request p95/p99/errors | ms/count, app metrics | User-facing outcome |

Rising "nonheap used" alone does not prove a classloader leak. It can come from codecache warmup, class initialization, thread growth, or native libraries. **Classify the source before fixing.**

## 19. Misconceptions That Frequently Cause Incidents

| Misconception | Correct understanding |
| --- | --- |
| "Container limit 1Gi, so `-Xmx1g` uses resources properly." | Native/off-heap/file/cache also need memory. |
| "Every off-heap byte is measured by `MemoryMXBean.nonHeap`." | MXBean sees only managed memory pools, not all native memory. |
| "`MaxRAMPercentage=100` limits the whole process to 100% RAM." | Relates only to heap sizing, easily leaving zero headroom. |
| "Default `MaxRAMPercentage` 25% means the remaining 75% is guaranteed free." | 75% is merely what the heuristic didn't give the heap; native may need more or less. |
| "`Xmx` is the amount of RSS always in use." | It is heap maximum; reserved/committed/resident differ. |
| "`-Xms` and `-Xmx` always produce identical resident bytes." | Startup heap commit/touch and OS behavior depend on flags. |
| "`MaxDirectMemorySize` limits all native memory." | Protects only the relevant direct NIO allocation path. |
| "Direct `ByteBuffer` creates no object on the heap." | The Java buffer object still sits on the heap; its direct data area is native. |
| "NMT Total reserved is RSS." | Reserved address space is not resident RAM. |
| "NMT sees all JNI/native `malloc`." | No; NMT has limits and does not replace OS/native profilers. |
| "Ignore `BufferPoolMXBean` when heap graphs are low." | Direct NIO can grow even while heap stays small. |
| "`MaxMetaspaceSize` is object heap metadata." | Metaspace is a native class metadata region. |
| "`MetaspaceSize` is a hard cap for metaspace." | It is a GC threshold; use `MaxMetaspaceSize` to set max. |
| "Code cache resides entirely inside the heap." | JIT code cache is outside the Java object heap. |
| "`-Xss1m` × 500 threads = guaranteed 500 MiB RSS." | That is virtual stack reservation estimate, not all resident pages. |
| "A virtual thread always has a 1 MiB OS stack." | Virtual threads are not 1-to-1 with OS threads. |
| "An application with free heap can never be OOMKilled." | Total cgroup can exceed limit from other regions. |
| "Exit 137 always means OOMKilled." | `SIGKILL` has many causes; runtime/kernel evidence is required. |
| "Raising `Xmx` always fixes memory errors." | Can trigger cgroup OOM-kill faster if native lacks headroom. |
| "`MaxRAM=1g` creates a 1 GiB hard limit for the container." | Only alters HotSpot's heap sizing basis, not cgroups. |
| "`memory.current` = Java heap used." | It is cgroup-level charged memory, potentially including file cache/other processes. |
| "Any `memory.max` means the VM auto-detects accurately." | Depends on JDK, cgroup mount/controller, and runtime flags. |
| "Reading only `-Xmx` suffices to calculate pod cost." | Requires heap + native + cgroup/sidecar metrics and headroom. |
| "Setting native caps ultra-low is always good." | Can cause direct/metaspace OOMEs or drop throughput. |
| "No Java OOME log means not a memory issue." | Kernel OOM kill can happen before a Java exception. |

## 20. Practice Exercises and Answers

### Exercise 1 — Calculating Headroom

**Prompt:** Container 1024 MiB, `Xmx=768 MiB`. Viewed from the heap ceiling, how many MiB remain for all other components?

**Answer:** 1024 − 768 = **256 MiB** before accounting for native overhead, file cache, and other charges. This is a budget gap, not a guarantee that 256 MiB is enough.

### Exercise 2 — Heap Equal to Container Limit

**Prompt:** `memory.max=512MiB` and `-Xmx512m`. Why is this dangerous?

**Answer:** Zero headroom is reserved for metaspace, code cache, thread stacks, direct buffers, GC native, JIT/JNI, and other charges when the heap reaches max.

### Exercise 3 — Understanding Default `MaxRAMPercentage`

**Prompt:** JDK 25 HotSpot defaults to `MaxRAMPercentage=25`. Does this mean the JVM cannot exceed 25% of container memory?

**Answer:** No. 25% is the default heap maximum heuristic in corresponding situations; total JVM native + heap can still exceed that ratio.

### Exercise 4 — Configuring Both Percentage and `Xmx`

**Prompt:** Running `-XX:MaxRAM=1g -XX:MaxRAMPercentage=90 -Xmx128m`. What is the tested max heap?

**Answer:** **128 MiB** (134,217,728 bytes). Explicit `Xmx` takes precedence over heap max computed from 90% of 1 GiB.

### Exercise 5 — Direct Buffer Blocked Before Heap

**Prompt:** JVM runs `-Xmx128m -XX:MaxDirectMemorySize=4m`. Can allocating 8 MiB direct fail even while a 1 MiB heap array still allocates?

**Answer:** Yes. In the tested demo, the 1 MiB heap array succeeds while the 8 MiB direct allocation is rejected because the limits are separate.

### Exercise 6 — Metaspace Leak

**Prompt:** Heap occupancy is flat, yet the NMT `Class` category grows after every dynamic class loading round. Where to investigate?

**Answer:** Classloader lifetimes, class unloading, generated proxies/classes, and metaspace settings. Do not just raise `-Xmx`.

### Exercise 7 — Threads

**Prompt:** 500 platform threads with `-Xss1m`. Can you record thread RSS as exactly 500 MiB?

**Answer:** No. `Xss` describes stack size/reservation per platform; residency depends on stack pages actually committed/touched and native structures.

### Exercise 8 — Virtual Threads

**Prompt:** Do 100,000 virtual threads mean the JVM reserved 100,000 × `Xss` of OS stacks?

**Answer:** No. Virtual threads use a different scheduler/continuations model. Measure heap, carrier threads, and resources actually used by tasks.

### Exercise 9 — RSS and Committed

**Prompt:** NMT reports `Class reserved=1GiB, committed=30MiB`. Has class metadata already occupied 1 GiB of physical RAM?

**Answer:** No. Reserved is address space; committed/resident relates more closely to memory consumed, and still must be compared with OS/cgroup.

### Exercise 10 — NMT Coverage

**Prompt:** RSS keeps rising while NMT barely changes. Can you rule out a native memory leak?

**Answer:** No. Third-party JNI/native `malloc`, mmap/file mappings, and regions untracked by NMT may be the cause.

### Exercise 11 — Container `OOMKilled`

**Prompt:** Kubernetes reports `OOMKilled`, and logs contain no `java.lang.OutOfMemoryError`. Is that absurd?

**Answer:** No. The kernel can kill the JVM when the cgroup exceeds its hard limit before Java has a chance to create/log an exception. Check `memory.events`, peak/limit, and container reason.

### Exercise 12 — Cgroup Current

**Prompt:** `memory.current=800MiB` and Java heap used=400MiB. Can you conclude all remaining 400 MiB is metaspace?

**Answer:** No. It may include direct, code, thread, JNI, file cache, GC native, other processes, and OS charges.

### Exercise 13 — Sidecar

**Prompt:** A Pod has a Java container and a sidecar. Why does total pod memory not equal Java heap + nonheap?

**Answer:** Pod metrics can include the sidecar/OS charges and different accounting scopes, whereas Java Management APIs track only certain JVM regions.

### Exercise 14 — Small Quota

**Prompt:** The JVM detects a 256 MiB container limit, yet the program calculates a 200 MiB heap. What must be verified before production?

**Answer:** Startup RSS, metaspace/code/thread/native peaks, direct buffer usage, GC, `memory.current`/`peak`/`events`, and load tests. 56 MiB headroom may be insufficient.

### Exercise 15 — Data Reflecting a Memory Leak

**Prompt:** `-Xmx` stays fixed while NMT `Thread` category and OS thread count climb continuously. Suggestion?

**Answer:** Possible thread leak / unbounded executor; inspect thread dumps, pool lifecycles, and native stacks. Do not conclude from a single sample.

### Exercise 16 — Default NIO Cap

**Prompt:** `MaxDirectMemorySize` is unset. Can you assert max direct always equals `Xmx` on every Java version?

**Answer:** Do not. The VM has internal policies and varying conditions; check the real runtime and set an explicit limit if the product needs a guardrail.

### Exercise 17 — NMT Tracking Overhead

**Prompt:** Should NMT `detail` be enabled on every production JVM indefinitely to watch every native allocation?

**Answer:** Not by default. NMT incurs overhead and does not cover all native code. Enable purposefully and cross-check with OS metrics/native profilers.

### Exercise 18 — File Cache

**Prompt:** Container `memory.current` rises while reading many mmap files, yet Java heap used stays flat. Is it a Java heap leak?

**Answer:** No evidence of one yet. Check `memory.stat` file cache/mmap, process RSS/PSS, and buffer pools to identify the charge source.

### Exercise 19 — Choosing `Xmx`

**Prompt:** Peak load has non-heap/native around 350 MiB, file/cache/headroom needs another 150 MiB, and container limit is 1024 MiB. What is the maximum `Xmx` under a simple budget?

**Answer:** 1024 − 350 − 150 = **524 MiB**. This assumes **non-overlapping measured N/F/S**; the actual choice also depends on heap live set and safety margins. Do not blindly pick 524 MiB if a different reserve is needed.

### Exercise 20 — Keeping Config After Upgrading JDK

**Prompt:** Switching from JDK 17 to JDK 25 while keeping `Xmx` and cgroup limit unchanged. Should memory be load-tested again?

**Answer:** Yes. GC, runtime native overhead, code cache, class metadata, and memory ergonomics may differ; verify peak cgroup memory and performance on the new build.

## 21. Pre-Production Checklist for Java Containers

- [ ] Determined the real hard `memory.max` and cgroup/container scope?
- [ ] Logged `Runtime.maxMemory()` and compared against `-Xmx`/`MaxRAMPercentage`?
- [ ] Properly verified JDK/HotSpot/container support of the deployed runtime?
- [ ] Avoided setting max heap equal to the entire container memory limit?
- [ ] Reserved headroom for metaspace, JIT, threads, GC, and JNI native memory?
- [ ] Measured direct buffers via `BufferPoolMXBean` or framework metrics?
- [ ] Understood `MaxDirectMemorySize` is not a ceiling for all native allocations?
- [ ] Monitored `MemoryMXBean.nonHeap` without mistaking it for total native RSS?
- [ ] Distinguished NMT reserved/committed from process RSS/cgroup current?
- [ ] Checked `memory.stat` to separate file cache/mapped memory when needed?
- [ ] Recorded `memory.peak` and `memory.events oom_kill` over time?
- [ ] Distinguished Java OOME from kernel/container `OOMKilled` in runbooks?
- [ ] Checked platform thread count and `-Xss`/executor pools?
- [ ] Checked classloader/metaspace growth under sustained load?
- [ ] Checked code cache/GC native overhead instead of just object heap?
- [ ] Evaluated JNI/native libraries and areas uncovered by NMT?
- [ ] Built budgets from non-double-counted items?
- [ ] Measured p95/p99, throughput, and GC pauses when reducing `Xmx`?
- [ ] Avoided using `-Xmx` as a fix for native memory leaks?
- [ ] Established a headroom policy aligned with peak traffic and rollback?
- [ ] Accounted for sidecar containers and properly scoped memory budgets?
- [ ] Re-verified outcomes after changing JVM builds, GCs, or heap flags?
- [ ] Avoided leaving NMT `detail` on long-term without evaluating overhead?
- [ ] Tested OOM behavior safely in non-production environments without causing outages?

## 22. Still-Applicable Official Sources

- [JDK 25 — `java` launcher JVM options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-Xmx`/`MaxHeapSize`, `-XX:MaxRAMPercentage`, `-XX:MaxRAM`, `-XX:MaxDirectMemorySize`, `-XX:MaxMetaspaceSize`, `-Xss`, `-XX:+UseContainerSupport`.
- [JDK 25 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html): NMT summary/detail, `jcmd VM.native_memory`, tracking limits, and overhead.
- [JDK 25 — Diagnostic Tools / NMT Memory Categories](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): distinguishing JVM native categories, reserved vs. committed, and sample output explanation.
- [JDK 25 — `jcmd` command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `GC.heap_info`, `VM.metaspace`, `VM.native_memory`, `VM.flags`.
- [Java SE 25 — `BufferPoolMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/BufferPoolMXBean.html): estimated count, capacity, and memory used of direct/mapped pools.
- [Java SE 25 — `MemoryMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap and non-heap memory usages per JVM memory management model.
- [Java SE 25 — `ByteBuffer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html): `allocateDirect` and buffer model.
- [JDK 25 — GC Tuning: Other Considerations](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html): native class metadata/Metaspace and limits.
- [Linux Kernel — cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `memory.max`, `memory.current`, `memory.peak`, `memory.events`, `memory.stat`.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests vs. limits, memory enforcement, cgroups, and scheduling.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): distinguishing logical virtual threads from platform/OS threads and runtime resources.
- [Java SE 17 — `BufferPoolMXBean`](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/BufferPoolMXBean.html): confirms the demo API works with `javac --release 17`.
- [Java SE 17 — `MemoryMXBean`](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html): API measuring heap and non-heap present in Java 17.

**Conclusion:** When configuring memory for Java containers, never assign the entire `memory.max` to `-Xmx`. Heap is only **part** of the memory footprint; metaspace, JIT code, platform thread stacks, direct NIO, GC bookkeeping, JNI/mmap, page cache, and other processes also consume memory charged against the limit. `MaxRAMPercentage` is a **heap-sizing heuristic**, and `MaxDirectMemorySize` controls only the corresponding direct allocations. Distinguish **reserved, committed, RSS, and cgroup charged memory**, monitor NMT alongside OS/cgroups, and choose `Xmx` from peak measurements plus a safe headroom margin. Java OOME and Linux `OOMKilled` are two distinct failure modes; both must be accurately detected and handled with verified configurations.