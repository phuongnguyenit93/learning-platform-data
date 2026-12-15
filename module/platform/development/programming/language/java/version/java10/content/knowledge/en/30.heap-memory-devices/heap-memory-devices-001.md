# Goal of Placing the Java Heap on a Device with Suitable Memory Semantics

## 1. What problem does this lesson solve?

**Java 10 — JEP 316, Heap Allocation on Alternative Memory Devices** adds the ability for the **HotSpot JVM to allocate the Java object heap on an alternative memory device to DRAM** specified by the operator. The original example in the JEP is an **NV-DIMM** device or another non-DRAM memory type that can be mapped directly into the process address space.

Key JVM flag:

~~~text
-XX:AllocateHeapAt=<directory-path>
~~~

HotSpot uses the filesystem path to create a **file-backed memory mapping** region for the Java object heap. When the filesystem/device supports **DAX (Direct Access)**, CPU loads/stores can access the mapped memory device directly without going through a regular page cache copy.

**The point is not** to place the Java heap on "any arbitrary disk". The target device must have **memory access semantics compatible with DRAM**, including the **semantics of atomic operations**. From the perspective of Java code, reads, writes, `volatile`, atomic updates, and synchronization must preserve the exact behavior guaranteed by the JVM and the Java Memory Model.

This point remains relevant today: Oracle's `java` command documentation for **JDK 25 and JDK 26** continues to describe `-XX:AllocateHeapAt`. However, this is a **HotSpot option dependent on the operating system, filesystem, and device**, not a Java SE feature required to be supported by every JVM. Do not recommend a specific vendor's NV-DIMM as a currently mainstream product; NV-DIMM is a **technical example** in the JEP, and any real device must be verified.

After this lesson, you will be able to:

1. Explain **why the goal is to expand heap placement options**, not to turn the Java heap into persistent data.
2. Identify how **load/store, atomic semantics, DAX, and mmap** differ.
3. Distinguish the **Java object heap** from **metaspace, code heap, thread stacks, direct buffers, and native memory**.
4. Write the `-XX:AllocateHeapAt` command along with `-Xms`, `-Xmx`, and GC flags in the right positions.
5. Know how to verify whether a **directory/device genuinely has DAX**, instead of only looking at a path or a successfully running program.
6. Understand the limits of **persistence**: Java objects are not automatically recovered after a restart, even if the device can retain data across power loss.
7. Verify with a **compilable Java 17+ example**, yielding the same result when using the regular heap or a file-backed heap.
8. Evaluate performance, operational, file permission, and container/NUMA risks and plan controlled testing.

## 2. Why is alternative memory to DRAM needed?

Java applications can have **very large heaps**, for example to hold analytics data, caches, and many in-memory structures. DRAM has excellent latency and bandwidth advantages, but in some systems, cost, capacity density, or the number of hardware slots limits usable scale.

Memory devices capable of **CPU-addressable, direct load/store access** can provide an additional capacity tier. Suitable systems may choose to:

- **Place the Java object heap on a higher-capacity memory tier**, when the device provides the proper semantics for the CPU/JVM.
- **Keep other runtime structures in DRAM** to avoid moving the entire process to a potentially slower memory region.
- Keep **Java application code** and appropriate GC algorithms unchanged, instead of rewriting an allocator at the Java layer.

However, this is a **trade-off problem**, not a "better by default" configuration:

| Goal | Potential capability | Trade-off to measure |
| --- | --- | --- |
| Large-capacity heap | Can use a non-DRAM memory tier with high capacity | Latency/bandwidth may be worse than DRAM |
| Offload heap from part of DRAM | Some object heap uses the alternative device | Native/metaspace/stacks still need DRAM |
| Keep Java code unchanged | JVM handles heap placement itself | Depends on HotSpot/OS/device; must be tested |
| GC remains usable | Heap remains managed by the collector | GC must read/copy many objects on the new device |
| Simplify the application | Does not require the app to switch to native APIs | Deployment, monitoring, and security become more complex |

**There is no guaranteed performance benefit for every application.** A workload dependent on object access latency or allocation/GC bandwidth may run slower when the heap resides on a higher-latency device. The goal is typically a measured **capacity/cost trade-off**, not a guaranteed speedup.

## 3. What does "suitable memory semantics" mean?

The core condition described by Oracle: the alternative device must have the **same semantics as DRAM, including the semantics of atomic operations**.

### 3.1. Access by memory address, not block I/O

Normally, the Java object heap is placed by the JVM in a **virtual address space** region; the CPU executes load/store operations on addresses managed by the JVM.

A suitable device must support an access path mapped as memory by the OS/JVM:

~~~text
Java object reference
        |
        v
HotSpot object heap (virtual addresses)
        |
        v
OS memory mapping
        |
        v
CPU load/store to physical backing memory
~~~

This is **not** the typical model of:

~~~text
Regular SSD → read()/write() block I/O → deserialize object
~~~

An SSD or regular disk can hold an **mmap file**, but using `mmap()` does not by itself prove that the file's pages are mapped directly onto a **memory-like device**. Without DAX, access may go through the **DRAM page cache** and incur I/O, page faults, or flushes. Therefore, "being mmap-able" is **not enough** to conclude "equivalent to DRAM".

### 3.2. Atomicity (atomic operations) is a mandatory requirement

HotSpot and the Java Memory Model must rely on proper synchronization operations to execute Java code, for example:

- `AtomicInteger.incrementAndGet()` and appropriate compare-and-set (CAS) operations.
- `volatile` reads/writes with visibility/ordering rules.
- `synchronized`, locks, and **happens-before** relationships.
- Object field reads/writes according to the Java contract and JVM architecture.

If a device only supports **block reads/writes** without providing a way for the OS/CPU to uphold the above semantics via mapping, it is **not** suitable backing memory for the Java object heap under the goals of JEP 316.

It is necessary to distinguish **atomic semantics** from **persistence**:

- **Java atomicity/visibility/ordering** governs the correctness of operations among running threads.
- **Durability** governs whether data written to a device survives a crash/power failure and can be recovered.
- A successful `volatile` or CAS operation **is not a guarantee that data is durable after power loss**.

### 3.3. DAX is a backing mechanism, not the Java API itself

On Linux, **filesystem DAX (fsdax)** allows certain filesystems to map files on a memory-like device **directly** into user space, bypassing the page cache on the appropriate access path.

The following must all be present together:

1. Device and driver/OS support.
2. Suitable filesystem/mount and file **DAX state**.
3. A directory capable of creating and mmap-ing the heap backing region.
4. Capacity, permissions, page alignment, and related conditions.
5. A JDK/HotSpot build and collector that support the deployed configuration.

**A directory named `/mnt/pmem` does not prove it has PMEM or DAX**; that is just a name chosen by an administrator. `df -h`, `lsblk`, and `findmnt` help identify the device/FS, but confirming DAX at the file level on modern filesystems also requires checking the **active DAX state of the inode** (`S_DAX` via `statx` or a compatible tool).

## 4. What is placed on the alternative device, and what still needs DRAM?

According to current `java` documentation, `-XX:AllocateHeapAt` applies to the **Java object heap**. Other structures such as **code heap, metaspace, and thread stacks** remain in DRAM under the model described by the JEP.

~~~text
+-------------------- JVM process --------------------+
|                                                   |
|  Java object heap                                 |
|  (new Object(), byte[], collections, ...)        |
|                   |                               |
|                   v                               |
|      Alternative memory device / fsdax            |
|                                                   |
|  Metaspace, code heap/JIT code, thread stacks     |
|  GC/JVM native bookkeeping, native libraries      |
|                   |                               |
|                   v                               |
|                 DRAM                              |
+---------------------------------------------------+
~~~

This is a **conceptual diagram**, not a detailed depiction of every page mapping/allocator across every HotSpot version. Some GC/native structures and file caches may have their own memory mechanisms; do not assert an exact physical byte ratio solely from the illustration.

| Component | Nature | Is it all placed into the alternative heap? |
| --- | --- | --- |
| `new byte[1024]` | Java array object on the heap | **Belongs to the Java object heap** |
| `new MyObject()` | Regular Java object | **Belongs to the Java object heap** |
| `AtomicInteger` object | Java object with data field | **Object belongs to heap**, atomicity guaranteed by JVM |
| `ByteBuffer.allocateDirect(1 << 20)` | Java wrapper on heap, **direct memory payload** outside heap | Does **not** move the entire direct payload via `AllocateHeapAt` |
| Class metadata | Metaspace | **No** |
| JIT-compiled machine code | Code cache/code heap | **No** |
| Java/native thread stacks | Stack memory | **No** |
| Native `malloc()` from JNI library | Native memory | **No** |
| `MappedByteBuffer` mapping an arbitrary file | Mapping requested by Java/library | **Not** the Java object heap placed via `AllocateHeapAt` |

Therefore, an application with a 16 GiB heap and 4 GiB of direct buffers still needs to budget for **4 GiB of direct memory and other native overhead** even when the heap is placed on an alternative device.

Do **not** treat `-Xmx` as the RSS limit or hard memory limit for the entire process. The kernel/container may account for file-backed pages differently depending on the OS/cgroup; measure on the target environment.

## 5. `-XX:AllocateHeapAt`: syntax and mapping lifecycle

Flag form:

~~~text
-XX:AllocateHeapAt=<path>
~~~

According to HotSpot's flag description, `path` is the **path to a directory** where the JVM can create a **temporary backing file** for the Java heap. In Oracle documentation, it is described generally as a path to the device's filesystem.

Example **only for a Linux host properly configured with a backing device**:

~~~bash
java -Xms512m -Xmx2g -XX:AllocateHeapAt=/mnt/dax-heap -cp app.jar com.example.Main
~~~

Here:

- `/mnt/dax-heap` **must exist** and be a directory on a suitable filesystem. This is **not** the name of a `.jar`, `.jsa`, `.hprof` file, or a Java heap dump you pre-create.
- The JVM uses this filesystem to create/mmap the backing region for the **object heap**.
- `-Xms512m` specifies the **initial Java heap**.
- `-Xmx2g` limits the **maximum Java heap**, not the maximum size of the entire process.
- `-cp app.jar com.example.Main` identifies the actual application; the example assumes a class with `main` inside the JAR.
- JVM flags must be placed **before the main class** or before `-jar`.

Placing the flag after the main class is the **wrong position**:

~~~bash
# Valid JVM option position:
java -XX:AllocateHeapAt=/mnt/dax-heap -cp app.jar com.example.Main

# Incorrect as a JVM option: this is only an argument passed to main()
java -cp app.jar com.example.Main -XX:AllocateHeapAt=/mnt/dax-heap
~~~

### 5.1. Do not treat the backing file as persistent data storage

The Java object heap remains **managed runtime memory**:

- The JVM may move objects during GC.
- Object addresses and internal representations are not a fixed storage format across restarts.
- When the JVM terminates, there is no Java SE contract allowing you to "reopen the old heap and retrieve previous Java objects".
- If the backing device **in hardware** can retain data across power loss, that **does not automatically turn the object graph into a persistent database**.

Do not use `AllocateHeapAt` as a replacement for a database, checkpointing, serialization, durable logging, or a transaction mechanism.

### 5.2. There is no guarantee every filesystem can allocate the desired heap

A path may fail because:

- The directory does not exist, is not writable, or is mounted read-only.
- The device lacks sufficient space/quota or does not support suitable mapping.
- The JVM/GC/OS does not support the specific request.
- Operating system or container limits block mmap/commit.
- Memory/huge page options are incompatible with the current configuration.

If the JVM cannot create the requested heap region, initialization may fail; do not rely on the assumption that "the JVM will always automatically fall back to DRAM" without verifying logs and JDK behavior.

## 6. Distinguishing `AllocateHeapAt`, `AllocateDirect`, memory mapping, and AOT/CDS

Terms like "map", "file", "heap", and "device" are very easy to mix up.

| Technique/flag | What is it used for? | What it does NOT mean |
| --- | --- | --- |
| `-XX:AllocateHeapAt=/mnt/dax-heap` | Places the **Java object heap** using file-backed mapping | Creating persistent Java objects or a heap dump |
| `ByteBuffer.allocateDirect(...)` | Allocates **direct buffer memory** outside the Java heap | Moving the entire object heap to another device |
| `FileChannel.map(...)` | Creates a mapping of a **specific file** for the application | The JVM using that file as the Java heap |
| `-XX:SharedArchiveFile=...jsa` | Specifies a **CDS/AppCDS class-data archive** | Specifying where the entire object heap lives |
| `-XX:AOTCache=...aot` (newer JDKs) | Loads an AOT startup optimization cache | Replacing the live object heap |
| `-XX:HeapDumpPath=...hprof` | Specifies the **heap dump** path when enabled | Moving the running heap |
| `-Xmx2g` | Limits the **Java heap** capacity | Selecting the physical backing device |

**Important:** `-XX:AllocateHeapAt` is not another version of **AppCDS**. AppCDS uses a class metadata archive to optimize startup; JEP 316 targets **where the memory region holding active Java objects is located**.

### 6.1. Can MappedByteBuffer support persistent data?

That is a **different problem**. File mapping allows an application to manipulate a data region directly on a file; achieving practical durability also requires flush/synchronization protocols, write ordering, consistency, and recovery.

Even when a file mapping API supports operations on a persistent file, it does **not** automatically turn the GC-managed Java object heap into a persistent object store. Do not call `MappedByteBuffer.force()` expecting it to "flush" the entire `AllocateHeapAt` Java heap.

## 7. Java Memory Model compatibility goal

Java code must observe the **same logical behavior** with and without `-XX:AllocateHeapAt` if the configuration runs successfully.

Example:

~~~java
AtomicInteger counter = new AtomicInteger();
counter.incrementAndGet();
~~~

`AtomicInteger` must update atomically according to the API contract. Changing the backing device must not allow two threads to accidentally lose an increment.

Key scenarios:

1. **Atomic read-modify-write**: CAS, getAndAdd, and incrementAndGet must preserve their contracts.
2. **Visibility/ordering**: `volatile`, locks, and latches establish happens-before relationships just as when the heap is in DRAM.
3. **Garbage collection**: moving/reclaiming objects must preserve the correctness of the reference graph.
4. **Address space**: Java object references remain valid JVM-managed references; application code does not compute physical addresses itself.
5. **JVM/platform failure**: a device/OS unable to satisfy these conditions should not be chosen as heap backing.

**Atomicity differs from durability:** `AtomicInteger.incrementAndGet()` guarantees atomicity with respect to threads in the same process per the API, not that the incremented count has been durably flushed to media after power loss.

## 8. Standalone Java 17+ program to verify semantics

The following program intentionally does not read any physical address. It tests the correctness of an **array object on the Java heap**, **atomic updates across multiple threads**, and distinguishes **direct buffer memory** outside the Java heap.

Save everything into the file **HeapDeviceSemanticsDemo.java**:

~~~java
import java.nio.ByteBuffer;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

public final class HeapDeviceSemanticsDemo {
    private static final class SharedLedger {
        final AtomicInteger completed = new AtomicInteger();
        final int[] values = {10, 20, 30};
    }

    public static void main(String[] args)
            throws InterruptedException {

        SharedLedger ledger = new SharedLedger();
        int workers = 4;
        int incrementsPerWorker = 1_000;

        CountDownLatch start = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(workers);

        for (int id = 0; id < workers; id++) {
            Thread thread = new Thread(() -> {
                try {
                    start.await();
                    for (int i = 0; i < incrementsPerWorker; i++) {
                        ledger.completed.incrementAndGet();
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                } finally {
                    finished.countDown();
                }
            }, "worker-" + id);

            thread.start();
        }

        start.countDown();
        finished.await();

        ByteBuffer buffer = ByteBuffer.allocateDirect(32);

        int sum = 0;
        for (int value : ledger.values) {
            sum += value;
        }

        System.out.println("array sum: " + sum);
        System.out.println("atomic count: "
                + ledger.completed.get());
        System.out.println("count valid: "
                + (ledger.completed.get()
                   == workers * incrementsPerWorker));
        System.out.println("direct buffer: " + buffer.isDirect());
    }
}
~~~

### 8.1. Compile and run with the default heap

~~~bash
javac HeapDeviceSemanticsDemo.java
java -Xms64m -Xmx64m HeapDeviceSemanticsDemo
~~~

**Verified stdout on OpenJDK 21:**

~~~text
array sum: 60
atomic count: 4000
count valid: true
direct buffer: true
~~~

These values are determined by program logic and do not depend on thread completion order under normal conditions: every `incrementAndGet()` is atomic, and `finished.await()` waits for the threads to finish.

### 8.2. Run with a file-backed heap to check the flag

On Linux, you can run a **syntax smoke test** with a **writable** directory on a regular filesystem:

~~~bash
java -Xms64m -Xmx64m -XX:AllocateHeapAt=/tmp HeapDeviceSemanticsDemo
~~~

With a configuration accepted by the OS/JVM, functional stdout remains:

~~~text
array sum: 60
atomic count: 4000
count valid: true
direct buffer: true
~~~

This command was verified successfully on **OpenJDK 21/Linux** using `/tmp` as backing.

**WARNING:** `/tmp` **does not prove the JVM is using NV-DIMM, DAX, or non-DRAM physical memory**. It only checks that the JVM on the test machine accepts the flag and can use file-backed mapping at that directory. Do not use this result as proof of hardware placement.

### 8.3. Run on a real memory-like device

**Only after the operations team has configured** the appropriate filesystem/DAX and verified the path, for example `/mnt/dax-heap`:

~~~bash
java -Xms64m -Xmx64m -XX:AllocateHeapAt=/mnt/dax-heap HeapDeviceSemanticsDemo
~~~

Both runs must produce the same **logical** results. However, getting the right stdout is **not enough** to conclude the backing device was used as intended; you must cross-check mount/device mappings and OS metrics/logs.

### 8.4. Direct buffers belong to a different problem

The program creates:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(32);
~~~

`buffer.isDirect()` returns true. The **Java wrapper object `ByteBuffer`** is a Java object, but the **direct buffer payload** is typically allocated outside the Java heap. `AllocateHeapAt` is not a flag to move every native/direct allocation onto the same device.

## 9. Process for preparing a Linux filesystem and device

**Do not arbitrarily run disk formatting or DAX mount commands on production machines.** A system administrator must confirm the device, compatibility, and data preservation plan. This lesson only uses **read/inspection** commands and assumes an already properly configured mount.

### 9.1. Identify the device and mount

~~~bash
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
findmnt -T /mnt/dax-heap
df -h /mnt/dax-heap
~~~

- `lsblk`: inspect block devices/filesystems and mountpoints.
- `findmnt`: inspect the filesystem containing the path.
- `df`: inspect filesystem capacity information at read time.

These commands provide initial information, but **do not by themselves prove that file mappings have DAX active**. The filesystem may use `ext4`, `xfs`, or another DAX-capable form depending on the kernel; the filesystem name **is not enough**.

### 9.2. Check the actual DAX state

According to Linux kernel documentation on **Direct Access for files**, distinguish:

- **`FS_XFLAG_DAX`**: a persistent/configuration flag on an inode or directory, inherited in certain cases.
- **`S_DAX`**: the **currently active** DAX state of a file when the inode is loaded.
- **`STATX_ATTR_DAX`**: an attribute that `statx(2)` can return to confirm **S_DAX**.

Example on a system with an appropriate utility (exact availability depends on Linux distro/util-linux):

~~~bash
statx /mnt/dax-heap/some-probe-file
~~~

The line above is just an **example inspection tool**, not a guarantee that every Linux system has a `statx` executable in PATH. If the utility is unavailable, use `statx(2)` via a suitable tool, `xfs_io` when the filesystem is XFS, or filesystem/kernel monitoring tools. What matters is **verifying active DAX on the file**, not merely a mount option on paper.

**Do not create/overwrite important files** to serve as a probe. You can use a separate test file in a permitted directory without touching the backing file used by the JVM. Once the device layer is verified, also inspect JVM logs and resources to verify heap mapping.

### 9.3. Check that the filesystem has sufficient space and permissions

With `-Xmx2g`, plan for device backing capacity **large enough** for JVM/OS requirements and overhead, not just `-Xms512m`. Exact reservation/commit needs depend on HotSpot, filesystem, sparse allocation, huge-page settings, and mapping mode.

Check:

- The directory exists and is writable by the **user running the JVM**.
- The filesystem is not read-only and has not run out of quota/free space.
- Mount/container permissions do not block the required mmap.
- There is a plan to monitor filesystem capacity, device health, and media errors.
- Do not share the backing directory across processes in a way that exposes permissions/ownership or sensitive data.

## 10. GC and heap flags retain their normal roles

Oracle notes that familiar heap/GC flags such as `-Xms`, `-Xmx`, and GC-related flags **continue to operate** when the heap is placed on an alternative device.

Example:

~~~bash
java -Xms1g -Xmx4g -XX:+UseG1GC -XX:AllocateHeapAt=/mnt/dax-heap -jar app.jar
~~~

Meaning:

- `-Xms1g`: initial heap.
- `-Xmx4g`: max heap.
- `-XX:+UseG1GC`: use G1 if the JVM/OS supports the configuration.
- `-XX:AllocateHeapAt=...`: select backing directory for the object heap.
- `-jar app.jar`: launch the application.

Do not conclude that all GC algorithms, modes, huge-page settings, and flags **support every combination** merely because Oracle states heap/GC flags continue to work. Specific support can vary by JDK, OS, and GC. **Verify the selected collector, successful JVM startup, and actual memory.**

### 10.1. Why can GC be sensitive to the backing device?

GC must:

- Access objects/headers/references on the heap.
- Mark live objects.
- Move/copy objects in many collectors.
- Read/write metadata used for heap management.

A device with higher latency than DRAM or lower bandwidth can lengthen GC phases. When the live set is large or the copy rate is high, the impact can be more pronounced compared to a sequential data-access workload.

**There is no universal slowdown/speedup percentage.** Actual GC times must be measured per collector and workload, including p95/p99 pauses, total GC time, application throughput, and CPU utilization.

### 10.2. `-XX:+AlwaysPreTouch` requires consideration

~~~bash
java -Xms2g -Xmx2g -XX:+AlwaysPreTouch -XX:AllocateHeapAt=/mnt/dax-heap -jar app.jar
~~~

`AlwaysPreTouch` instructs the JVM to touch heap pages during initialization so they are materialized early. On a very large or slow backing region, this can cause **significant startup cost**, adding pressure on device capacity/commit. It is not a mandatory flag for JEP 316.

Use it only when you want to compare pre-touch strategies and understand startup/steady-state impact; do not enable it automatically for every deployment.

## 11. Data on non-volatile devices does not mean Java object persistence

A **non-volatile memory** device may retain bits across power loss, but the **JVM heap is transient execution state of a process**.

A Java object is not simply raw data bytes:

- It has identity/references managed per JVM run.
- Headers, layout, class metadata, GC card tables/barriers, and supporting structures have runtime dependencies.
- Objects can be **moved** by the collector.
- Reference relationships and the class loading graph are not defined as an independent storage format for subsequent runs.
- `volatile`, CAS, and `synchronized` operations relate to **memory ordering/atomicity**, not a durable commit protocol.

Example:

~~~java
static class Counter {
    int value = 10;
}
~~~

Even if a `Counter` instance exists on a persistent-memory-backed heap, Java SE **does not define** that the next JVM startup automatically retrieves this `Counter` object and continues incrementing `value` from 10.

**If you need genuinely durable data**, use a database, durable storage API, serialization/checkpointing, or a persistent-memory solution designed **explicitly for persistence/consistency/recovery**. `AllocateHeapAt` does not satisfy that requirement.

### 11.1. Risk of physical data remanence

Persistent memory can retain some heap bytes after a process terminates or crashes. Even though the JVM provides no object recovery API, sensitive data may persist at the media level or in temporary storage regions.

Operational measures:

- Only allow trusted users to create/mmap backing files.
- Configure proper directory permissions and isolation.
- Control lifecycle, mount/device locking, and encryption when required by policy.
- Design device sanitization/decommissioning mechanisms according to security requirements.
- Do not treat **file unlink/deletion** or JVM exit as a **secure erase** method for the device.
- Do not place sensitive data in an environment shared with untrusted principals just because the path is "temporary".

This is a **physical media/data remanence** risk, distinct from programmable persistence of Java objects.

## 12. The allocation path must point to the right device, not just the right name

A common mistake:

~~~bash
mkdir -p /mnt/pmem
java -XX:AllocateHeapAt=/mnt/pmem -jar app.jar
~~~

Creating a directory **neither creates an NV-DIMM nor enables DAX**. If `/mnt/pmem` resides on a regular filesystem, the JVM may use file-backed mapping with **different page cache/DRAM/I/O behavior**, or fail due to platform constraints. The name `pmem` is just a label.

A valid check must answer:

1. Which **filesystem/device** does `/mnt/dax-heap` belong to?
2. Does that device have OS-supported CPU-addressable mapping and atomic semantics?
3. Is the **active DAX state** in effect for the backing file?
4. Did the JVM **accept the option** and map the heap at the expected directory?
5. Are file-backed pages using the desired **physical device** or just page cache?
6. Are capacity/latency/bandwidth/GC overhead and quota suitable for the workload?

There is no simple standard Java API like `System.out.println(heapOnNvdimm())` to confirm all six conditions. You must cross-check **HotSpot flags/logs, OS mappings, filesystem, and device metrics**.

## 13. Physical location: NUMA and devices slower than DRAM

On multi-socket/NUMA-node machines, locality and CPU-memory interconnects affect latency and bandwidth.

An alternative memory device may:

- Be attached closer to one socket than another.
- Have asymmetric read/write bandwidth.
- Have higher latency than DRAM.
- Suffer contention when shared by multiple JVMs.
- Have capacity limits, wear/lifespan, or health states depending on the technology.

Therefore, measure:

- Application and GC **throughput**.
- p50/p95/p99 **latency**, request completion time.
- **GC pause time** and % CPU of GC threads.
- **Page faults**, memory mapping, NUMA locality.
- **Device utilization, read/write bandwidth**.
- **RSS/cgroup memory usage** and host memory pressure.
- **Startup time** with/without pre-touch.

For a small application with few objects, the benefit of large capacity may not justify deployment complexity. For latency-sensitive workloads, a slower heap can backfire; a strategy storing **some data in an off-heap/external cache** might be worth considering, though that belongs to a different application design.

**Do not assume** a memory-like device is faster than an SSD in every access pattern. DAX reduces some I/O/page-cache overhead, but overall performance still depends on the technology and actual access patterns.

## 14. Containers and memory limits

Placing the heap on an alternative backing filesystem **does not mean** you can bypass `-Xmx`, cgroup hard limits, or the workload's total memory budget.

Things to check:

- `-Xmx` still limits the Java object heap.
- Cgroups may account for file-backed mappings and memory pages according to the active kernel rules.
- CPU/NUMA/persistent-memory devices can be mounted into a container, but require specific permissions and compatibility.
- Container memory limits and host accounting differ; do not assume "placing the heap on PMEM exempts all container memory usage".
- Non-heap/native memory still counts against the process/container budget.

If deploying on Kubernetes, check memory requests/limits, mount point, read/write permissions, access mode, and node affinity for the appropriate device. Do not assume every node in the cluster has the same DAX filesystem just because `/mnt/dax-heap` is mounted on one node.

**Operational tip:** workloads using special devices require scheduling to nodes with the right hardware/drivers, alongside memory capacity and permissions. If a container is moved to a node lacking that device, startup with `AllocateHeapAt` may fail.

## 15. Quick troubleshooting when commands do not run properly

| Symptom | Possible cause | Check and remediation |
| --- | --- | --- |
| JVM does not recognize `AllocateHeapAt` | JVM is not HotSpot or JDK build does not support it | `java -version`, `-XX:+PrintFlagsFinal`, check docs for the exact build |
| Cannot create heap backing | Missing directory, lack of write permissions, read-only mount | Check `findmnt`, directory permissions, quota, and stderr |
| Startup fails due to insufficient space | Device lacks capacity for heap mapping | Measure free space/quota and `-Xmx` requirement |
| Runs but no DAX visible | Just a regular filesystem or DAX not active | Check `S_DAX`/`STATX_ATTR_DAX`, mapping/device |
| Runs but low performance | Device slower than DRAM, page faults, GC copy bandwidth | Benchmark and measure NUMA/device/GC |
| High RSS even with heap off DRAM | Metaspace, native/direct buffers, page accounting | NMT + RSS/cgroup + device mapping |
| GC pauses increase | Live set/copy/mark on high-latency device | GC logs `-Xlog:gc*`, JFR, and workload |
| Data lost after JVM restart | Heap has no persistence contract | Use properly designed durable storage/checkpointing |
| JVM runs on node A but fails on B | Inconsistent hardware/filesystem/permissions | Scheduling/node affinity, check mount and JDK |
| `/tmp` test succeeds but PMEM does not work | Test only proves flag/regular mmap | Verify active DAX and hardware backing |
| Files remain after crash | Lifecycle/sanitization and persistent media | Review data-remanence policy; do not treat remaining files as recoverable heap |
| `AtomicInteger` misbehaves | Wrong environment/JVM/hardware, bug, or other concurrency issue | Do not use that device; verify correctness before benchmarking |

### Which inspection commands to use?

~~~bash
java -version
java -XX:+PrintFlagsFinal -version
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
findmnt -T /mnt/dax-heap
df -h /mnt/dax-heap
~~~

With an existing Java app, to view GC information:

~~~bash
java -Xlog:gc*=info -Xms512m -Xmx2g -XX:AllocateHeapAt=/mnt/dax-heap -jar app.jar
~~~

Log format varies by JDK/GC; there is no single fixed stdout line. **Do not substitute GC logs for DAX/device mapping checks**; GC logs show GC behavior, not proof of physical backing for every page.

To check whether `AllocateHeapAt` is present in a HotSpot build, use `-XX:+PrintFlagsFinal` and search for the flag name. **Presence of the flag only confirms the JVM supports the flag, not the device.**

## 16. Benchmarking: properly evaluating heap placement goals

To know whether an alternative heap is suitable, compare two configurations **on the same application, same JDK, same CPU, and equivalent load**.

| Group | Illustrative command | Meaning |
| --- | --- | --- |
| A: Default heap | `java -Xms2g -Xmx2g -jar app.jar` | Regular baseline on DRAM |
| B: Alternative heap | `java -Xms2g -Xmx2g -XX:AllocateHeapAt=/mnt/dax-heap -jar app.jar` | Uses mapping path to a verified device |
| C: Alternative heap + pre-touch | Like B, plus `-XX:+AlwaysPreTouch` | Measures startup/commit difference |
| D: Smaller heap on DRAM | `java -Xms1g -Xmx1g -jar app.jar` | Evaluates impact of different capacity size; **do not replace main A/B comparison** |

Measure at least:

1. **Application throughput** and request latency p50/p95/p99.
2. **Java heap committed/used** and live set behavior.
3. **GC pause** p95/p99, number of full/mixed/young cycles, total GC time.
4. **Device bandwidth, latency, faults** using OS tools.
5. **Host DRAM usage** of native/metaspace/stack components.
6. **Time to startup** when using `AlwaysPreTouch` or large memory mappings.
7. **Capacity utilization/quotas** of the backing device.
8. **Failure behavior** when storage/device encounters errors.

If the heap on an alternative device yields lower throughput yet enables running a workload **that previously lacked enough DRAM**, it can still be valuable for system capability. Conversely, if the alternative memory has poor cost/latency, keeping the heap on DRAM may be the best choice.

**Do not compare** a 2 GiB alternative heap against a 512 MiB DRAM heap and attribute all differences to memory placement. Changing heap size affects GC, pause counts, and object lifetimes.

### Experimental scenario that is insufficient evidence

Running once:

~~~bash
java -XX:AllocateHeapAt=/tmp HeapDeviceSemanticsDemo
~~~

and getting `count valid: true`. That result **only verifies functional correctness and flag acceptance**. It does not measure memory latency, does not confirm DAX, does not prove the JVM stores objects in NVDIMM, and does not prove better performance than DRAM.

## 17. Security, access permissions, and lifecycle governance

Because the heap holds sensitive data (strings, tokens, user info, object caches), the backing filesystem requires appropriate safeguards:

- Only allow **authorized principals** to access the directory and mount.
- Do not grant broad write permissions to untrusted users.
- Do not treat temporary heap files as artifacts allowed to be arbitrarily copied/analyzed.
- Protect crash artifacts, core dumps, heap dumps, or logs containing sensitive information.
- Have a **media-level** data erasure policy at decommissioning if the device can retain bytes across power loss.
- Monitor device health, mapping errors, and capacity alerts.
- Do not share the device across untrusted JVMs without isolation.
- Do not run `mkfs`/`mount`/`ndctl` that affect production hardware when only diagnostics are needed.

Even when temporary backing files are unlinked by the JVM, **unlinking is not equivalent to secure erase**. Distinguish OS file/mapping lifecycle from an organization's physical data security requirements.

## 18. Self-check questions and exercises

### Exercise 1 — primary goal of JEP 316

**Question:** What part of the JVM does JEP 316 in Java 10 place on an alternative memory device?

**Answer:** Primarily the **Java object heap**. It does not place the entire process, metaspace, code heap, native thread stacks, or all direct buffer payloads on that device.

### Exercise 2 — minimum semantics

**Question:** A storage drive can `mmap` a file, but lacks memory-like access/atomic semantics compatible with DRAM. Can it be used by default as suitable Java heap backing?

**Answer:** **No.** `mmap`-ing a file is just a mapping mechanism; you must verify that the device/OS/filesystem provides the required **load/store and atomic semantics**.

### Exercise 3 — does `volatile` guarantee persistence?

**Question:** Replace DRAM with non-volatile memory and perform a `volatile` write. Can you claim that after a power failure a new JVM will read back that object graph?

**Answer:** **No.** The Java Memory Model guarantees visibility/ordering among running threads; JEP 316 adds no heap recovery contract across restarts.

### Exercise 4 — comparing Java code output

**Question:** When `HeapDeviceSemanticsDemo` runs with a regular heap and a file-backed heap, what `atomic count` must it print under normal conditions?

**Answer:** **4000**, because 4 threads × 1000 `AtomicInteger.incrementAndGet()` calls; correct output does not prove physical backing.

### Exercise 5 — directory or heap dump?

**Question:** Is `-XX:AllocateHeapAt=/mnt/dax-heap` the same as `-XX:HeapDumpPath=/mnt/dax-heap/report.hprof`?

**Answer:** **No.** `AllocateHeapAt` chooses the filesystem directory/backing mapping for the **live heap**; `HeapDumpPath` chooses the path to save a **heap dump snapshot** when enabled.

### Exercise 6 — direct buffer

**Question:** Does `ByteBuffer.allocateDirect(1024)` guarantee the 1024-byte payload resides on the same alternative Java object heap?

**Answer:** **No.** Direct buffer payloads normally reside outside the Java heap; only the wrapper object belongs to the Java heap.

### Exercise 7 — checking DAX

**Question:** Directory `/mnt/pmem` uses an ext4 filesystem. Is that sufficient evidence that a file inside it has DAX active?

**Answer:** **No.** You must check the backing device, support/mount settings, and the file's **active `S_DAX`** per Linux kernel guidance.

### Exercise 8 — does `-Xmx` still apply?

**Question:** When using `-XX:AllocateHeapAt`, does `-Xmx4g` still limit the heap?

**Answer:** **Yes.** Basic heap and GC flags continue to control sizing/collector behavior; placement does not mean an unlimited heap.

### Exercise 9 — why might GC be slower?

**Question:** A device has lower bandwidth than DRAM. G1 must copy many live objects. Is performance guaranteed to increase?

**Answer:** **No.** GC must read/write objects on the backing device; latency/bandwidth can worsen pauses or throughput. Real benchmarks are required.

### Exercise 10 — platform choice

**Question:** Someone says "I have an NVMe SSD, so using `AllocateHeapAt` will definitely be as fast as RAM". What has not been proven?

**Answer:** **Memory-like CPU load/store capability, atomic semantics, filesystem DAX, and physical backing**. A regular SSD is **block storage** and must not be treated as DRAM memory simply because it can hold files.

## 19. Operational checklist before adoption

- [ ] Verified that JDK/HotSpot/OS supports `-XX:AllocateHeapAt` in the exact build.
- [ ] Identified the exact device, driver, filesystem, mountpoint, and write permissions.
- [ ] Verified appropriate **memory access and atomic semantics**.
- [ ] Verified **active DAX** at the file/FS level if required by deployment.
- [ ] Confirmed `-XX:AllocateHeapAt` points to a **directory**, not a heap dump.
- [ ] Budgeted device capacity according to `-Xms`, `-Xmx`, and overhead.
- [ ] Budgeted DRAM for metaspace, code cache, native/direct buffers, and thread stacks.
- [ ] Verified startup, GC, object allocations, concurrency/atomics, and application results.
- [ ] Recorded A/B benchmarks with the same JDK, heap size, workload, and CPU.
- [ ] Distinguished **JMM atomicity** from **persistence/durability**.
- [ ] Verified file/mapping permissions, data sanitization, and device health.
- [ ] Prepared a fallback plan or configuration removal if the device/mount is unavailable.
- [ ] Evaluated container/node affinity if running across multiple machines.
- [ ] Did not use success of a `/tmp` test as proof of "using PMEM".

## 20. Summary and official documentation

**Remember across three layers:**

1. **Java/JVM layer:** `-XX:AllocateHeapAt` places the **Java object heap** on specified backing memory; `-Xmx`, `-Xms`, and GC flags retain their roles.
2. **Hardware/OS layer:** the device must allow CPU **load/store and atomic operations with DRAM-like semantics**; DAX is a mechanism that can bypass page cache and map the physical device directly into user address space.
3. **Application/persistence layer:** Java objects remain a **GC-managed heap** and do not automatically survive a JVM restart. **Atomicity/visibility ≠ durability**; persistence requires separate storage/recovery design.

Still-valid documentation:

1. [OpenJDK — JEP 316: Heap Allocation on Alternative Memory Devices (JDK 10)](https://openjdk.org/jeps/316).
2. [Oracle Java SE 17 — The java Command, `-XX:AllocateHeapAt`](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html).
3. [Oracle Java SE 25 — The java Command, `-XX:AllocateHeapAt`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).
4. [Oracle Java SE 26 — The java Command, `-XX:AllocateHeapAt`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html).
5. [Linux kernel — Direct Access for files (DAX)](https://docs.kernel.org/filesystems/dax.html).
6. [NVDIMM kernel docs — Persistent Memory / Filesystems](https://nvdimm.docs.kernel.org/).
7. [Java SE 17 — `AtomicInteger` and memory effects](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html).
8. [Java SE 17 — `ByteBuffer.allocateDirect`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html#allocateDirect(int)).
9. [Linux kernel — Memory management and memory mappings](https://docs.kernel.org/admin-guide/mm/index.html).

**Conclusion:** The goal of placing the Java heap on alternative memory devices since Java 10 is to **add options for capacity and placement of the object heap while preserving DRAM-like memory semantics**. The `-XX:AllocateHeapAt` flag is only the JVM configuration step; to use it properly, you must verify **device + OS/filesystem DAX + atomic semantics + JVM mapping + remaining DRAM budget**, then measure both performance and correctness. Never confuse **a successful mmap file** with **real PMEM/DAX**, or confuse **non-volatile hardware** with a **persistent Java object graph**.
