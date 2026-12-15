# The -XX:AllocateHeapAt Option and Device Path — Java 10+

## 1. Problem: why place the Java object heap on a different type of memory?

A Java application uses the **Java heap** to store most objects allocated with `new`. In a conventional configuration, the physical memory backing the heap is allocated by the operating system from RAM and the machine's virtual memory policies. On certain specialized systems, administrators have **alternative memory devices** mapped into the address space, such as **persistent memory (PMEM/NVDIMM)** regions supporting appropriate access mechanisms. These devices may offer larger capacity or different cost/latency characteristics than DRAM.

Starting in **Java 10**, **JEP 316 — Heap Allocation on Alternative Memory Devices** allows the HotSpot JVM to place the **Java object heap** on an alternative memory region exposed by the operating system through the **file system**, using a startup option:

```text
-XX:AllocateHeapAt=<path>
```

This is a **JVM flag**, not a Java API call. A Java program using regular collections, records, objects, arrays, or libraries **does not require code changes** just because the heap is placed on a device that satisfies the memory semantics required by the JVM.

**Key takeaway:** `-XX:AllocateHeapAt=/mnt/pmem` does not mean "the JVM uses the entire `/dev/pmem0` device", nor does it mean "Java objects are saved persistently and can be recovered after a restart". It instructs HotSpot to **create a file-backed mapping region for the object heap** at the specified **file system path**. To actually use alternative memory, that directory must reside on a filesystem/mount properly configured with the corresponding device and direct mapping capability.

The `-XX:AllocateHeapAt` flag **is still present in Oracle JDK 25 and 27 `java` command documentation**, so this is not obsolete knowledge. However, usability across each OS, filesystem, CPU architecture, collector, and JDK distribution **must be verified**, not assumed from a general documentation page.

### Lesson objectives

After this lesson, you will know how to:

1. Read `-XX:AllocateHeapAt=<path>` syntax accurately and understand what `path` represents.
2. Distinguish a **mount directory path** from a **raw device path** and a heap dump path.
3. Understand the roles of `mmap`, file backing, and **filesystem DAX**.
4. Know the critical requirement for **DRAM-like access semantics**, including atomic operations.
5. Identify which parts of the JVM can reside on the alternative device and which still require DRAM.
6. Combine the flag with `-Xms`, `-Xmx`, and GC options per the running JDK's documentation.
7. Recognize errors such as nonexistent paths, non-writable paths, out-of-space conditions, or unsuitable filesystems.
8. Verify configurations using Java code, Linux `/proc/<pid>/maps`, and actual mount information.
9. Distinguish **having mmap-ed the heap** from **genuinely using DAX/PMEM memory**.
10. Understand why persistent memory **does not automatically turn the Java heap into a persistent object database**.
11. Evaluate capacity, latency, GC, security, and container deployment considerations.
12. Decide when to use it and when to keep the default heap on modern systems.

## 2. What did JEP 316 change?

**JEP 316** was introduced in **JDK 10** to allow the HotSpot JVM to **allocate the Java object heap on an alternative memory device specified by the operator**. A target use case was an **NV-DIMM** device, where the OS provides a mechanism for the CPU to access the device's bytes using ordinary loads/stores.

The idea is not to rewrite the Java garbage collector to perform disk block I/O per object, but to let the **operating system map a file into virtual memory**. The JVM can continue operating on object references and the heap address space according to the Java memory contract.

### Not every "storage device" qualifies

It is essential to distinguish:

| Resource type | What does it mean? | Can it automatically serve as standard alternative-memory Java heap? |
| --- | --- | --- |
| **Regular DRAM** | RAM managed by the kernel | Default configuration; does not need AllocateHeapAt |
| **PMEM/NVDIMM supporting direct access** | Memory region accessed by the CPU through suitable memory mapping | **Candidate**, when OS/filesystem/JVM support it and it has DRAM-like semantics |
| **DAX-capable filesystem mounted on PMEM** | Allows creating files and mapping file contents directly into memory | Usually how `path` is provided to the flag |
| **SSD/HDD with a regular filesystem** | Stores files via page cache, I/O, and paging | Not equivalent to direct-access PMEM, even if the JVM can mmap files |
| **Raw block device `/dev/pmem0`** | Block-level device path, not yet a mountpoint directory | Should **not** be treated as a directory parameter for the flag |
| **Device-DAX character device `/dev/daxN.M`** | Device mapping without going through a filesystem | Different from filesystem DAX; do not mechanically substitute for a mount directory |
| **Java heap dump file** | Snapshot for investigating objects | Not the runtime heap region managed by AllocateHeapAt |
| **Application's `MappedByteBuffer`** | Separate mapped region created by the developer | Not moving the entire JVM object heap |

Crucial condition: the alternative device must have **memory semantics equivalent to DRAM, including atomic memory operations**, so the VM preserves Java semantics. The mere fact that a device can "be read and written like a file" **is not enough** to conclude it is suitable.

## 3. `-XX:AllocateHeapAt` syntax

Syntax per Oracle documentation:

```text
-XX:AllocateHeapAt=<path>
```

Example on Linux, **assuming the administrator has already prepared a filesystem mounted** at `/mnt/pmem`:

```bash
java -XX:AllocateHeapAt=/mnt/pmem -Xms1g -Xmx4g -jar app.jar
```

Explanation:

- `-XX:AllocateHeapAt=/mnt/pmem`: requests using this filesystem path as the location for the Java object heap's backing mapping.
- `-Xms1g`: initial heap size per JVM rules.
- `-Xmx4g`: maximum heap limit the JVM is allowed to use per normal rules.
- `-jar app.jar`: launches the application.
- `-XX:...` and `-X...` flags sit **before** `-jar` so the launcher recognizes them as JVM options.

**Prerequisites:** `/mnt/pmem` must **exist, be writable, have suitable capacity, and genuinely point to the intended backing filesystem**. The command is only a **configuration example**, not proof that the machine is using real PMEM.

### Where should Path point?

In the JEP 316 workflow, a typical example is the **mount directory** of a filesystem placed on a PMEM region:

```text
/dev/pmem0   --(configured, filesystem created, mounted by admin)-->
/mnt/pmem    --(JVM filesystem path)-->
-XX:AllocateHeapAt=/mnt/pmem
```

Do not infer from the diagram that you can directly run:

```bash
# Do NOT treat a raw device as a mount directory:
java -XX:AllocateHeapAt=/dev/pmem0 -jar app.jar
```

Allocation under this flag **relies on file/memory mapping operations from a filesystem path**; a raw device and filesystem DAX are two different ways of exposing resources. Device/mount administration steps are performed by infrastructure engineers following **kernel and vendor documentation**; this lesson does not recommend running `mkfs` or modifying partitions on real devices just to learn a VM option.

### Path is a startup option and cannot be arbitrarily changed while the JVM is running

HotSpot must decide where to back the Java heap **during JVM initialization**. You cannot use:

```java
System.setProperty("AllocateHeapAt", "/mnt/pmem");
```

and expect the entire running heap to migrate devices. This is not a Java system property, and changing `java.io.tmpdir` is **not** equivalent either.

If you need to change the heap path, you normally must **change the startup parameter and restart the JVM**, while also checking that the JDK/collector/deployment mode supports the new configuration.

## 4. Memory mapping, DAX, and data path

### 4.1. What is memory mapping?

When the JVM has a backing file on a suitable filesystem, it asks the OS to **map the file into virtual address space**. Java heap reads/writes are ultimately performed against this memory address range.

```text
Java source: new Customer(...)
        |
        v
HotSpot allocates Java object in heap virtual address range
        |
        v
Operating system maps heap backing file
        |
        +--> filesystem/mount specified by AllocateHeapAt
                    |
                    +--> underlying memory device
                         (PMEM/NVDIMM if actually configured)
```

Pitfall to avoid: Java objects are **not serialized into a file every time they are created**; the JVM still uses normal HotSpot object structures, headers, and references.

### 4.2. What does DAX mean?

**DAX (Direct Access)** refers to mechanisms by which files on a supported filesystem can be **memory-mapped directly to a memory device**, bypassing the conventional page cache path. On Linux, some filesystems such as ext4/XFS have DAX modes depending on the kernel, PMEM namespace type, and filesystem configuration.

**Do not assume a directory named `/mnt/pmem` is necessarily using DAX.** A directory name can be anything; to know for sure, check the mount source, filesystem mode, and the file's DAX status on the corresponding OS/JDK.

### 4.3. What if it points to a regular filesystem?

On a Linux JVM, a valid directory on a regular filesystem **can be used as the location to create a memory-mapped backing file**, but that mechanism **does not prove** data resides in alternative physical memory.

If the filesystem does not provide direct mapping to PMEM, the OS may use the page cache and I/O/paging under normal rules. Setting `-XX:AllocateHeapAt` in this case **neither increases physical RAM capacity nor guarantees better performance**.

Two independent checks are therefore needed:

1. **Did the JVM use the path and create a memory mapping for the heap?**
2. **Does the path genuinely belong to a DAX-capable PMEM device, and is direct mapping active?**

The first question alone is insufficient to answer the second.

## 5. Which JVM structures are placed on the alternative device?

According to current Oracle JDK documentation, this flag targets the **Java object heap**. Other JVM memory structures **continue to use DRAM** as in a regular configuration.

| Memory/data type | Role | Direct impact of AllocateHeapAt |
| --- | --- | --- |
| **Java object heap** | Holds objects/arrays managed by the JVM's GC | **Yes**, this is the target scope |
| **JIT code cache/code heap** | Machine code compiled by the JIT compiler | **No**, continues using separate memory usually in DRAM |
| **Metaspace** | Class/runtime metadata | **No**, does not automatically move with the object heap |
| **Java thread stacks** | Frames, local variables, return addresses | **No**, does not automatically move to the heap device |
| **Native/JNI memory** | Memory allocated by native libraries | **No**, not automatically moved by this flag |
| **DirectByteBuffer/off-heap memory** | Native/direct regions managed by libraries/APIs | **No**, not automatically moved by this flag |
| **GC/native bookkeeping** | Auxiliary VM data, runtime structures | **Not** guaranteed to have every byte on the same device as the Java heap |
| **App-created `MappedByteBuffer`** | Mapping performed by Java NIO | Depends on the app's own path/options, not this flag |

**Practical conclusion:** The JVM still needs sufficient **DRAM and native-memory headroom**, even when the object heap is placed on another device. You cannot take `-Xmx4g` to claim the process uses only 4 GiB of total memory, nor treat placing the heap on PMEM as a cure for every `OutOfMemoryError`.

### Do not confuse with -XX:MaxDirectMemorySize

`-XX:MaxDirectMemorySize` relates to direct-buffer allocations under its own rules. It does **not** configure the location of the Java object heap and is not a switch for selecting PMEM.

### Do not confuse with HeapDumpPath

`-XX:HeapDumpPath` (when used with appropriate heap dump tools) controls the path of **diagnostic dump files**. `-XX:AllocateHeapAt` controls **heap backing while the JVM is running**. They are two different paths and cannot replace each other.

## 6. `-Xms`, `-Xmx`, and GC keep their previous meaning

JEP 316 does not require Java programs to change object types or force the garbage collector to use a different heap format.

In Oracle documentation:

- `-Xms`: controls the **initial/minimum heap size** per JVM rules.
- `-Xmx`: limits the **maximum Java heap size**.
- GC options retain their general semantics according to the collector and JDK used.
- Placing the heap on another device **does not guarantee** faster garbage collection or compatibility with every collector/tuning flag on every build.

Example:

```bash
java -XX:AllocateHeapAt=/mnt/pmem \
     -Xms512m -Xmx2g \
     -XX:+UseG1GC \
     -Xlog:gc=info \
     -jar app.jar
```

This command assumes the JVM can use `/mnt/pmem` and supports that option combination. If a set of flags/collector is invalid for the current build, handle it according to startup diagnostics—**do not force-ignore errors and pretend PMEM is being used**.

### Do not treat this flag as a cure for all GC pauses

- PMEM has different latency/bandwidth from DRAM; heap scanning/copying/evacuation may face trade-offs.
- GC still needs to scan live data, reclaim memory, and clean up unreachable objects.
- A very large Java heap can make the **live-set** and certain GC tasks more time-consuming.
- A heap on alternative memory does not fix retained object references, unbounded cache growth, or allocation pressure.
- Do not increase `-Xmx` simply because PMEM allows a larger heap while ignoring CPU/GC costs.

Suitability of a GC collector with this placement must be verified on the **actual JDK** and a production-like workload.

## 7. Device path: safe preparation and verification on Linux

For practical use, infrastructure administrators must prepare:

1. A memory device/namespace recognized by the OS with **suitable memory semantics**.
2. A filesystem supporting the corresponding DAX mechanism and properly mounted.
3. A **directory** dedicated to JVM heap backing, e.g. `/mnt/pmem/java-heaps`.
4. A path with appropriate read/write permissions for the **user running the JVM**.
5. Capacity/physical allocation capability sufficient for the heap size and related overhead.
6. Security policies for sensitive data that may pass through the device.
7. Monitoring for capacity, filesystem errors, device health, and startup fallback if the device is unavailable.

You can check **without modifying data**:

```bash
# Directory must exist:
test -d /mnt/pmem/java-heaps

# Process user running the JVM needs write permission:
test -w /mnt/pmem/java-heaps

# Query the OS for actual filesystem/mount:
findmnt -T /mnt/pmem/java-heaps

# Check capacity and filesystem:
df -h /mnt/pmem/java-heaps
```

**These checks are necessary but not sufficient.** `test -w` and `df` do not verify full mmap semantics, DAX status, or atomic memory access conditions. For PMEM systems, consult Linux kernel/vendor documentation, namespace mode, and current filesystem DAX configuration.

### Filesystem DAX differs from Device DAX

According to Linux NVDIMM documentation:

- **fsdax** allows a filesystem such as ext4/XFS to use PMEM and provide direct access for file mappings when properly configured.
- **devdax** exposes a character device so software can directly mmap the device under its own contract, **not a regular filesystem**.

For a **filesystem-path**-based option like `AllocateHeapAt`, a mount directory is what fits the documented model. Do not replace `/mnt/pmem/java-heaps` with `/dev/dax0.0` without JVM implementation documentation supporting that path.

### Mount presentation has changed across kernels

On newer Linux systems, DAX can be configured via inode/mount policy; modern Red Hat Enterprise Linux has different DAX modes. Therefore, do not rely solely on seeing the word `dax` in an old mount command to declare something direct-mapped. Check **version-matched filesystem/OS documentation** and the effective DAX state on the actual file.

## 8. What does the JVM do with the backing file? Does it leave files behind after exit?

The `AllocateHeapAt` flag does not mean you must manually create a fixed heap file and populate it with data. In the HotSpot/Linux implementation, the JVM may **create a file or anonymous file inside the specified directory**, then memory-map that file as backing for the Java heap.

An example mapping may look like:

```text
/mnt/pmem/java-heaps/#<inode> (deleted)
```

or another temporary naming format, depending on JDK/kernel/filesystem. The `(deleted)` tag in `/proc/<pid>/maps` can indicate that the path entry was unlinked while the mapping remains active. That does **not** mean the heap has disappeared while the JVM is still using the mapping.

In an OpenJDK 21/Linux test with a **regular filesystem directory** (not a PMEM device), after the JVM exited the test directory was empty; while the JVM ran, `/proc/<pid>/maps` showed a file mapping attached to that directory. This is one example of how the backing file may be managed, **not a contract about temporary filenames or that data will always be securely wiped in every scenario**.

### Do not open that file as business data

Do not use HotSpot's backing file as a persistent database format, do not write to it manually, and do not expect a new JVM to recover the old JVM's object graph from this file. The heap contains references, object headers, JIT/GC/runtime metadata, and process state; there is no Java SE contract allowing heap deserialization by remapping a file after restart.

## 9. Persistent memory does not automatically yield persistent Java objects

This is one of the most important distinctions.

- **Non-volatile physical memory:** can retain bits across power loss per device characteristics.
- **Java object heap:** managed by the JVM **within a process's lifetime**, with references/GC and internal structures.
- **Persistent Java application state:** requires transaction design, serialization, a database, or a storage system with an explicit recovery contract.

Therefore:

```text
-XX:AllocateHeapAt=/mnt/pmem
      !=
Automatically recovering Java objects after JVM shutdown/power loss
```

Even if bits on PMEM persist, the JVM **does not guarantee** that object references, whole-transaction atomicity, post-crash consistency, class definitions, or runtime metadata can be safely reconstructed solely from the backing file.

### Associated security risks

- Sensitive data in the object heap may remain on media capable of retaining data.
- Unlinking a backing file does not automatically mean **secure physical erasure** of bytes on a non-volatile device.
- Mount permissions must be restricted, the filesystem protected, and access by other users/containers controlled.
- If the workload holds secrets, credentials, or personal data, a data protection/sanitization policy suited to the device and threat model is required.
- Do not share a directory insecurely across tenants and assume data cannot be accessed via the filesystem.

This is an operational responsibility of the device and system, not a guarantee arising from a JVM flag.

## 10. Complete Java 17+ example: no code changes when changing heap backing

We create a small Java program that **does not know** where the object heap actually resides. The same program can run:

- With the default heap.
- With the `-XX:AllocateHeapAt` flag pointing to a directory that can be mmap-ed.
- With a directory mounted on real PMEM, if supported by the OS and JDK.

This illustrates the main point of JEP 316: **application object allocation code does not need to change**.

Create the file **`HeapPlacementDemo.java`**:

```java
public final class HeapPlacementDemo {
    private static volatile byte[][] keepAlive;

    public static void main(String[] args) throws InterruptedException {
        byte[][] blocks = new byte[4][];
        int checksum = 0;
        for (int i = 0; i < blocks.length; i++) {
            blocks[i] = new byte[256 * 1024];
            blocks[i][0] = (byte) (i + 1);
            blocks[i][blocks[i].length - 1] = (byte) (i + 2);
            checksum += blocks[i][0] + blocks[i][blocks[i].length - 1];
        }
        keepAlive = blocks;

        System.out.println("blocks=" + keepAlive.length);
        System.out.println("allocatedBytes=" +
                (keepAlive.length * 256 * 1024));
        System.out.println("checksum=" + checksum);
        System.out.println("maxHeapAtLeast32MiB=" +
                (Runtime.getRuntime().maxMemory() >=
                        32L * 1024 * 1024));

        long waitMillis = Long.getLong("demo.waitMillis", 0L);
        if (waitMillis > 0) {
            Thread.sleep(waitMillis);
        }

        System.out.println("finished=true");
    }
}
```

### Compile

```bash
javac --release 17 HeapPlacementDemo.java
```

The program uses only stable Java SE APIs and can be compiled with any JDK supporting Java 17 target.

### Run normally

```bash
java -Xms32m -Xmx64m HeapPlacementDemo
```

**Exact stdout verified by running on OpenJDK 21/Linux:**

```text
blocks=4
allocatedBytes=1048576
checksum=24
maxHeapAtLeast32MiB=true
finished=true
```

Explanation:

- There are 4 arrays, each 256 KiB, for a total code-requested allocation of **1,048,576 bytes**.
- `checksum=24` because each array writes two bytes `i+1` and `i+2`, for `i=0..3`.
- `maxHeapAtLeast32MiB=true` is a relative check under `-Xmx64m`, without asserting that `maxMemory()` **always equals exactly 64 MiB** across every GC/JDK.
- `volatile keepAlive` retains references to the arrays throughout the demo run.
- With no wait property, the program exits immediately.

### Run with a filesystem heap backing

**Before running**, choose an existing writable directory. For example on a Linux test machine, use a temporary **non-PMEM** directory solely to verify parser/VM mapping.

```bash
mkdir -p /tmp/heap-placement-test

java -XX:AllocateHeapAt=/tmp/heap-placement-test \
     -Xms32m -Xmx64m \
     HeapPlacementDemo
```

**Verified result on OpenJDK 21/Linux** with a valid filesystem directory:

```text
blocks=4
allocatedBytes=1048576
checksum=24
maxHeapAtLeast32MiB=true
finished=true
```

**This is not a PMEM benchmark.** Because the directory in the test belongs to a regular filesystem, the successful run **proves the VM accepts the flag and uses a valid file-backed mapping**; it does not prove there is an NV-DIMM device, DAX filesystem, or better latency.

When testing on a real device, **replace** `/tmp/heap-placement-test` with a mount directory verified by an administrator:

```bash
java -XX:AllocateHeapAt=/mnt/pmem/java-heaps \
     -Xms32m -Xmx64m \
     HeapPlacementDemo
```

That final command is a **conditional illustration**, not a command run on a PMEM device in our test.

## 11. Inspecting actual mappings via `/proc/<pid>/maps` on Linux

Java SE has no standard API returning "which physical device type the object heap is using". Printing `Runtime.getRuntime().maxMemory()` **does not prove** the heap resides on PMEM.

On Linux, you can inspect a process's **memory mappings** from `/proc/<pid>/maps`. The sample program supports a property to wait briefly:

```bash
java -XX:AllocateHeapAt=/mnt/pmem/java-heaps \
     -Xms32m -Xmx64m \
     -Ddemo.waitMillis=10000 \
     HeapPlacementDemo &
pid=$!

sleep 1
grep -F '/mnt/pmem/java-heaps' /proc/$pid/maps

wait "$pid"
```

**Condition:** directory `/mnt/pmem/java-heaps` is ready and the JVM has permissions; this command is an example for a **Linux shell**, not PowerShell/Windows.

If the JVM actually mmaps the heap via that path, maps may show one or more regions with the target directory, such as:

```text
... rw-s ... /mnt/pmem/java-heaps/#<inode> (deleted)
```

In a Linux test with a temporary directory, `rw-s` regions containing that directory name were observed; when the process exited, the memory map disappeared as well. **Inode names and address numbers are not fixed**; do not write parsers relying on those numbers.

### Why check the mount as well?

`/proc/<pid>/maps` confirms the **file mapping path**, not that the backend is NV-DIMM/PMEM. Combine it with:

```bash
findmnt -T /mnt/pmem/java-heaps
df -h /mnt/pmem/java-heaps
```

and PMEM/FS DAX administration tools appropriate for the OS version. If only regular `/tmp` is used, having a mapping result **does not** turn `/tmp` into persistent memory.

### If the application runs inside a container

Observe the mapping **inside the appropriate namespace**. Host and container may see different paths due to mount namespaces. A `/mnt/pmem` directory inside a container does not necessarily exist on or correspond to the right device on the host. Testing only outside the container yields conclusions not yet applicable to the real deployment.

## 12. What happens when the path is invalid?

A nonexistent directory or one that forbids creating a backing file can cause the JVM to **fail during initialization**. Do not assume the JVM will automatically fall back to a DRAM heap without error.

For example, in an OpenJDK 21/Linux test, running with a nonexistent path produced:

```text
Error occurred during initialization of VM
Could not create file for Heap at location /not-a-real-mount-for-heap-demo-987654
```

The process **exits with error code 1** before running `main()`. Additionally, the JVM prints a warning containing a template file path, though the randomized filename need not be included in expected output.

Actual errors vary by OS/HotSpot build. Categories of causes to distinguish:

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Cannot create backing file | Directory does not exist | `test -d` and absolute path |
| Permission denied | User running JVM lacks permission | Owner/group/ACL, SELinux/AppArmor policy |
| No space left / mapping failed | Filesystem lacks capacity or quota | `df`, device free space, cgroup/mount conditions |
| Device missing | PMEM mount not ready | `findmnt`, mount namespace, service dependencies |
| Flag unrecognized by JVM | Different OS/VM/vendor, unsupported build | `java --version` and HotSpot/vendor documentation |
| Invalid GC/flag combination | Incompatible JVM configuration | Read startup diagnostics, test baseline |
| Process starts but memory still comes from DRAM | Path belongs to regular filesystem/page cache | Verify FS DAX and underlying device |
| Heap pressure or OOM after some time | Live set exceeds `-Xmx`/capacity | GC logs, heap sizing, object retention |

**Do not use** flags like "ignore unrecognized options" to mask unsupported `AllocateHeapAt`: if the JVM silently ignores the option, you could deploy the wrong memory placement design without noticing.

## 13. Does a heap on an alternative device change GC configuration?

**In terms of the standard contract**, `-Xms`, `-Xmx`, and GC flags retain their original meaning. However, **performance** may differ because the memory device has different latency, bandwidth, NUMA affinity, or page fault behavior from DRAM.

Factors to measure:

- **Throughput**: requests/s, ops/s, or batch processing time.
- **p95/p99/p99.9 latency**: tail latency during collections or memory pressure.
- **GC pause duration/frequency**: how G1 or the active collector behaves when operating on the mapped heap.
- **Live-set size**: how much data remains reachable after GC.
- **Allocation rate**: bytes allocated per second.
- **Memory bandwidth** and OS-level cache misses/page faults.
- **NUMA topology**: CPU/memory device locations and remote-access cost.
- **Capacity/health** of the device and filesystem.
- **DRAM RSS/native memory** still used for metaspace, stacks, code cache, and native allocations.

### Memory bandwidth and GC

GC may scan/move many bytes in the heap. A device with larger capacity than DRAM **does not mean faster GC**. If the device has lower bandwidth or higher latency, some workloads may run **slower** despite increased capacity.

You should also not assume every collector supports the option identically across every release; verify the JDK/collector/flags combination in a production-like environment.

### Do not equate this with swap

Moving the heap to memory-mapped backing on a PMEM-supporting filesystem **does not mean** the OS is swapping Java objects to disk to save RAM. Without DAX, mmap can go through the page cache/paging and behave differently. Therefore, identify the **true backend**, rather than relying solely on flag or directory names.

## 14. Capacity planning and related memory limits

For example, if you want to run a maximum **4 GiB** heap on PMEM, do not check only whether "the device has exactly 4 GiB free". Budget for:

- Filesystem/backing/mapping structures and how the JVM reserves/commits.
- Operating system metadata/memory management.
- Concurrent allocation pressure, `-Xms/-Xmx` targets, and heap growth.
- Other processes sharing the device/mount.
- Native memory/stacks/metaspace/code cache still consuming DRAM.
- Cgroup/container memory accounting when running under an orchestrator.
- Recovery and handling if the device fills up or is unmounted.

**The flag does not bypass container memory limits.** File-backed mappings may still be subject to OS/cgroup memory accounting/quota rules. Do not treat PMEM as "unlimited" RAM outside all limits.

### Sizing practice

1. Measure **live set** and memory footprint on a regular heap.
2. Determine `-Xms/-Xmx` targets from the workload, not purely from device size.
3. Check **actual filesystem free capacity** while the application runs.
4. Check DRAM headroom for metaspace, JIT code, stacks, and native memory.
5. Run load tests under realistic heap pressure, not just `java -version`.
6. Verify the application handles device/mapping failures appropriately.

## 15. Docker/Kubernetes case

The `-XX:AllocateHeapAt=/mnt/pmem` path applies **within the mount namespace of the Java process**. For containers, merely setting the flag **does not** bring a PMEM device into the container. Infrastructure must mount/volume-map the backing filesystem according to cluster security and storage policies.

An illustrative configuration **fragment** for an application (not a full Kubernetes manifest):

```yaml
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-XX:AllocateHeapAt=/mnt/pmem/java-heaps -Xms512m -Xmx2g"
volumeMounts:
  - name: alternative-heap
    mountPath: /mnt/pmem
volumes:
  - name: alternative-heap
    persistentVolumeClaim:
      claimName: heap-device-volume
```

**Conceptual illustration only:** PVC `heap-device-volume` assumes the storage admin provisioned it properly. **An arbitrary PVC does not guarantee** fsdax/PMEM or direct mmap access. Before using, verify the storage class, CSI driver, kernel, permissions, performance, and pod access rights.

In multi-tenant designs:

- Avoid sharing the same writable directory across untrusted JVMs.
- Each JVM should have an appropriate location/ownership to avoid interfering with each other's backing files.
- If the device is unmounted while the app is running, understand OS/JVM failure modes.
- Do not assume a pod restart will recover the old heap object graph.
- Monitor capacity and apply clear error-handling policies.

### Container CPU and memory are separate concerns

`-XX:ActiveProcessorCount` controls the CPU count used by the VM for sizing; `-XX:AllocateHeapAt` controls Java object heap backing location; `-Xmx` controls the heap limit; Docker/Kubernetes enforces OS-level resource constraints. Do not mix these flags up as if they substitute for each other.

## 16. Data security on devices capable of persistent retention

A non-volatile device can retain physical data after the JVM exits or the machine loses power. Even though the Java heap is **volatile by application contract**, treat bytes that once resided on the heap as **potentially sensitive data**.

Appropriate operational practices:

- Restrict directory/mount permissions under least privilege.
- Do not expose the heap backing path through a public shared mount.
- Monitor ownership/SELinux/AppArmor and container security contexts.
- Evaluate memory/storage encryption if supported by device and OS.
- Establish a secure erase/sanitization policy suited to the device type upon decommissioning or tenant reallocation.
- Do not treat an unlinked file as proof that all physical bits have been erased.
- Do not assume the JVM guarantees data-at-rest consistency after a crash.
- Control access to core dumps/heap dumps as they can also contain sensitive object data.

**Do not write scripts to wipe raw devices to "clean the heap".** Device sanitization must follow infrastructure administration procedures, because operations on a raw device can destroy data belonging to other applications.

## 17. When should and shouldn't it be used?

### May be suitable when

- Infrastructure has an alternative memory device **proven to support DRAM-like semantics and mmap/DAX**.
- The workload needs **large heap capacity** and benchmarks confirm an acceptable throughput/latency trade-off.
- The organization has teams operating PMEM, filesystems, and device security.
- Target JDK/HotSpot build and collector are verified to support the configuration.
- There is a clear cost or resource-tiering requirement without rewriting Java application code.
- There is a process ensuring mounts/volumes are ready prior to JVM startup.

### Not suitable when

- Only regular SSD/HDDs exist and the goal is "free RAM expansion" via filesystem mmap.
- You want to save and automatically recover Java objects after restart.
- You want to replace a database/cache with a persistent-state contract.
- The application is sensitive to memory latency and device cost has not been measured.
- DAX, permissions, filesystem, and device health cannot be verified.
- Running an unsupported or unclearly supported JVM vendor/OS.
- Simply trying to fix `OutOfMemoryError` caused by a memory leak.
- Using unstable ephemeral filesystems in production containers.
- No data protection policy exists for non-volatile devices.

Many modern Java services will **not need** `AllocateHeapAt`. The default choice should be a supported JDK, proper heap/GC configuration, and keeping the architecture simple; adopt alternative heap placement only when infrastructure and benchmarks demonstrate real benefit.

## 18. Risk-tiered verification process

### Tier 1: Syntax/VM option check

```bash
java --version
java -XX:+PrintFlagsFinal -version
```

Look for `AllocateHeapAt` in `PrintFlagsFinal` output if supported by the HotSpot build; other JVMs may lack it. The flag appearing in the list **does not prove** a specific device qualifies.

### Tier 2: Test with a regular, small-capacity filesystem directory

Create a temporary directory you own, run a small heap demo like Section 10, then confirm:

- The JVM accepts the option.
- The app still runs correctly.
- `/proc/<pid>/maps` records the backing path if on Linux.

This result only verifies **mmap behavior** and must not be taken as proof of PMEM.

### Tier 3: Real DAX mount check

Have operations confirm the device, namespace, filesystem, and mount path. Use `findmnt`/FS tools and Linux-version-appropriate DAX info, then run a small heap demo.

### Tier 4: Controlled stress/comparison

With a representative workload:

- Keep application/JDK/GC identical; change only heap backing.
- Measure allocations, throughput, tail latency, GC pauses, CPU/memory, and page faults.
- Run multiple iterations and record distributions; avoid deciding from a single benchmark run.
- Test device capacity, I/O errors, restarts, and rollback.
- Plan fallbacks when the mount fails or the device is unavailable.

### Tier 5: Production rollout

- Pin the option in version-controlled deployment configuration.
- Ensure mount readiness/permissions before JVM startup.
- Set up health metrics and capacity alerts.
- Manage sensitive data, access policies, and hardware maintenance schedules.
- Have a rollback path to the benchmarked configuration, without the illusion that a flag can move the heap while the app is running.

## 19. Common mistakes

**Mistake 1 — "`AllocateHeapAt` accepts raw block device `/dev/pmem0` as a complete path."**

Incorrect under JEP 316's filesystem path/mount directory usage; a filesystem and proper mount must be configured before specifying the path.

**Mistake 2 — "A directory named `pmem` means PMEM is already in use."**

Incorrect. The path name says nothing about the backend; check mount/OS/DAX.

**Mistake 3 — "The JVM accepting the flag means the heap is placed on real NVDIMM."**

Incorrect. A regular filesystem directory can create a mapping. Confirm the physical device.

**Mistake 4 — "Mapping a file means Java objects are serialized into a file."**

Incorrect. HotSpot continues managing native heap layout and object references normally.

**Mistake 5 — "PMEM is non-volatile, so restarting the JVM recovers the entire object graph."**

No. JEP 316 does not provide a persistent Java object store or transaction/recovery contract.

**Mistake 6 — "This flag moves metaspace, JIT code cache, and stacks to PMEM."**

No. Oracle documentation states other memory structures continue using DRAM.

**Mistake 7 — "`-Xmx` stops having effect when using `AllocateHeapAt`."**

False. Heap/GC flags retain their general meaning as before.

**Mistake 8 — "Placing the heap on PMEM will always boost performance."**

No guarantee; latency/bandwidth/NUMA and GC can create different trade-offs.

**Mistake 9 — "A large heap device fixes every `OutOfMemoryError`."**

No. Some errors stem from retained live objects, native memory, metaspace, thread creation, or other resource constraints.

**Mistake 10 — "If the path fails, the JVM will definitely fall back silently to DRAM."**

Do not assume this. In the OpenJDK 21/Linux test, a nonexistent path caused the JVM to abort initialization with exit code 1.

**Mistake 11 — "`HeapDumpPath` and `AllocateHeapAt` are the same kind of path."**

No. A heap dump is a diagnostic file; `AllocateHeapAt` is the backing mapping of the running heap.

**Mistake 12 — "`MappedByteBuffer` or direct buffers automatically move with `AllocateHeapAt`."**

No. These memory types have separate allocation policies.

**Mistake 13 — "Using `/tmp` means an alternative memory device has been tested."**

No. `/tmp` is only useful for verifying syntax/VM mapping when no PMEM exists.

**Mistake 14 — "Seeing the path in `/proc/<pid>/maps` is enough to prove DAX."**

No. Maps prove the mapping; DAX must be verified separately via filesystem/OS/device.

**Mistake 15 — "A `(deleted)` file means no sensitive data can remain on PMEM."**

No. Unlinking a path does not replace secure erase or media data protection.

**Mistake 16 — "Two different JVMs using the same mount can share the same Java heap object graph."**

No. Each JVM manages its own heap and metadata; this is not a distributed shared-memory Java object system.

**Mistake 17 — "Every collector on every JDK vendor definitely accepts this flag combination."**

No. Read the documentation, test, and verify startup/logs on the exact build.

**Mistake 18 — "In Kubernetes, setting `JAVA_TOOL_OPTIONS` is enough; no device provisioning needed."**

No. Containers still need real volumes/mounts/permissions/storage drivers; an arbitrary PVC does not mean PMEM.

**Mistake 19 — "Remounting while the app runs lets you swap the heap device."**

Do not do this. The Java heap is already mapped at startup; altering the device/mount afterward can cause runtime errors and is not a valid migration mechanism.

**Mistake 20 — "A longer/more specific path proves the feature is active."**

No. Mapping evidence, mount/device verification, and workload testing are required.

## 20. Checklist for code review and operations

- [ ] Selected an actively maintained JDK/HotSpot distribution and verified the option is supported.
- [ ] Understand that `-XX:AllocateHeapAt` takes a **filesystem path**, typically a mount directory.
- [ ] Do not confuse a mount directory with a raw block or device-DAX path.
- [ ] Confirmed the path exists and the JVM user has proper permissions.
- [ ] The actual filesystem is mounted on the intended device, not merely named `pmem`.
- [ ] Verified DAX/atomic memory semantics requirements per current OS/device.
- [ ] Heap sizing `-Xms/-Xmx` chosen based on live set/workload.
- [ ] Metaspace, stacks, code cache, and native memory still have sufficient DRAM.
- [ ] Do not treat the flag as a way to bypass cgroup memory limits.
- [ ] Checked filesystem capacity and device errors.
- [ ] Tested startup when the path is invalid rather than relying on assumed fallback.
- [ ] Inspected mapping in `/proc/<pid>/maps` when running on Linux.
- [ ] Do not use mapping path as sole proof of PMEM/DAX.
- [ ] Do not use the backing file to save/recover Java object state across restarts.
- [ ] Have access control and data-protection policies for sensitive data on the device.
- [ ] Tested a workload with real GC pressure; not just `java -version`.
- [ ] Compared throughput, p99/p99.9, GC pauses, page faults, CPU/NUMA.
- [ ] Do not equate increased capacity with guaranteed lower latency.
- [ ] If using containers, verified mount namespace/volumes/permissions.
- [ ] If using Kubernetes, confirmed PVC/CSI actually supports required storage semantics.
- [ ] Did not override flags/paths outside the intended configuration scope.
- [ ] Have a rollback plan if the device fails.
- [ ] Did not blindly carry old hardware/OS PMEM configuration instructions into a new environment.

## 21. Self-check questions and answers

**Question 1.** Which JEP added Heap Allocation on Alternative Memory Devices?

**Answer:** **JEP 316**, delivered in Java 10.

**Question 2.** What is the exact option syntax?

**Answer:** `-XX:AllocateHeapAt=<path>`, where `path` is a suitable filesystem location for HotSpot to create a backing mapping for the Java object heap.

**Question 3.** Should `/dev/pmem0` be passed directly as if it were a mount directory?

**Answer:** No. A raw device and the directory of a mounted filesystem are two different entities; configure per JVM/OS requirements.

**Question 4.** Why does a filesystem need DAX if the goal is direct mapping to PMEM?

**Answer:** DAX enables mapping files into a memory device via proper direct access rather than going through the page cache like a conventional filesystem.

**Question 5.** If the JVM runs with `AllocateHeapAt=/tmp/test`, does that prove real RAM was replaced with PMEM?

**Answer:** No. It only verifies HotSpot can use a file-backed heap mapping at that path. The filesystem's backend must be verified.

**Question 6.** Which JVM structures still need DRAM?

**Answer:** Metaspace, code heap/JIT code cache, stacks, and many other native/VM structures are not moved along with the Java object heap by this flag.

**Question 7.** Does `-Xmx` still limit the Java heap?

**Answer:** Yes. Heap size flags retain their normal meaning.

**Question 8.** Does persistent memory automatically restore the object graph after a JVM restart?

**Answer:** No. The Java heap retains process-lifetime state semantics; persistence requires a storage mechanism with a recovery contract.

**Question 9.** How do you prove the JVM memory-mapped a backing file via a mount path on Linux?

**Answer:** Inspect `/proc/<pid>/maps` of the actual process and match the path; follow up with mount/device tools to verify the backend.

**Question 10.** Does `Runtime.maxMemory()` report the physical device of the heap?

**Answer:** No. It reports heap size, not physical memory location.

**Question 11.** If the path does not exist, does the JVM definitely fall back to DRAM?

**Answer:** Do not assume so. In the OpenJDK 21/Linux test, the JVM reported it could not create the file for the heap and exited with code 1.

**Question 12.** Are DAX and Device DAX completely identical?

**Answer:** No. Filesystem DAX enables direct mapping via files on a filesystem; Device DAX is a different kind of device mapping, not a regular filesystem directory.

**Question 13.** Can this flag automatically move `DirectByteBuffer` and JNI allocations to PMEM?

**Answer:** No. The flag targets the Java object heap; off-heap/native memory has separate allocation mechanisms.

**Question 14.** Why can't the backing file be treated as a database?

**Answer:** It contains HotSpot's runtime heap representation and references, without transaction, crash-consistency, or recovery contracts for the object graph.

**Question 15.** Why is data security management necessary if the device is non-volatile?

**Answer:** Bytes that once held object data may remain on the medium; proper permissions, encryption/sanitization are needed without relying on file unlinking.

**Question 16.** Can an arbitrary Kubernetes PVC guarantee PMEM/DAX?

**Answer:** No. You must confirm the actual CSI/storage class/volume and appropriate OS/filesystem configuration.

**Question 17.** Should this flag be used if you only have a regular SSD and the app is slow?

**Answer:** Not automatically. Storage file mapping is not equivalent to PMEM's memory semantics/latency; it can make the workload slower.

**Question 18.** Which metrics should be compared when moving the heap?

**Answer:** Throughput, p99/p99.9 latency, GC pauses, allocation rate/live set, memory bandwidth/page faults, native DRAM footprint, and capacity/device health.

**Question 19.** If Java source code does not change, is regression testing needed when changing heap backing?

**Answer:** Yes. The VM must still run correctly, but device latency, GC, resource constraints, and different failure modes can affect operations and SLAs.

**Question 20.** When is an alternative heap configuration considered production-ready?

**Answer:** When OS/JDK/vendor support is verified, path/mount/DAX are correct, memory semantics and security meet requirements, workload benchmarks are acceptable, and monitoring/rollback are in place.

## 22. Still-applicable official documentation

1. [OpenJDK — JEP 316: Heap Allocation on Alternative Memory Devices](https://openjdk.org/jeps/316): design and goals introduced in Java 10.
2. [Oracle Java SE 25 — The java Command, -XX:AllocateHeapAt](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): current definition regarding path, memory mapping, NV-DIMM, JVM regions remaining in DRAM, and `-Xms/-Xmx`.
3. [OpenJDK — java launcher manual (current source)](https://github.com/openjdk/jdk/blob/master/src/java.base/share/man/java.md): presence of the option in current OpenJDK documentation.
4. [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): modern version reference; re-verify if using a later release.
5. [Linux NVDIMM documentation](https://nvdimm.docs.kernel.org/): namespace modes, fsdax/devdax, and DAX capabilities.
6. [Linux Kernel — LIBNVDIMM](https://www.kernel.org/doc/html/latest/driver-api/nvdimm/nvdimm.html): Linux PMEM/DAX model.
7. [Red Hat Enterprise Linux 10 — NVDIMM persistent memory storage](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/html/managing_storage_devices/using-nvdimm-persistent-memory-storage): current filesystem DAX usage; details vary by OS.
8. [Java SE 25 — Runtime.maxMemory()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#maxMemory()): heap sizing API, does not identify physical memory device.
9. [Oracle Java SE 25 — Memory Management and Garbage Collection](https://docs.oracle.com/en/java/javase/25/gctuning/): heap/GC trade-offs to measure on real workloads.
10. [Java SE 25 — File Systems](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/FileStore.html): OS/JDK file system abstraction, does not replace direct-access backend verification.

**Conclusion:** `-XX:AllocateHeapAt=<path>` was introduced in Java 10 and **is still documented in modern HotSpot JDKs**. It specifies a **filesystem path** for the JVM to memory-map the **Java object heap** onto an OS-provided memory backing type. You must use the proper mount directory, device semantics, capacity, permissions, and DAX when targeting real PMEM; heap size and GC flags retain their normal semantics, while metaspace/stacks/code cache still need DRAM. This is **not a mechanism for persistent Java objects, not a heap dump, and not a way to turn disk into free RAM**. To apply it safely, verify the mapping alongside the physical backend, benchmark the workload, and manage device security/failure modes.
