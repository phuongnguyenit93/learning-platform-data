# Hardware, Operating System, and JVM Build Constraints When Placing the Java Heap on a Memory Device (Java 10+)

## 1. What does this lesson address?

Java 10 introduced **JEP 316 — Heap Allocation on Alternative Memory Devices**: the HotSpot JVM can be configured to place the **Java object heap** on an alternative memory device, such as **NV-DIMM / persistent memory (PMEM)**, through a region mapped by the operating system into the process address space. The corresponding option is:

~~~bash
-XX:AllocateHeapAt=/path/to/filesystem
~~~

The idea is appealing: applications still create objects with `new` and GC still manages them; developers do not have to rewrite all business code simply because the heap has non-DRAM backing. However, that **does not mean any machine, operating system, or JVM build can place the heap on an arbitrary device**.

**Core thesis:** Practical limitations depend on **hardware**, **operating system/filesystem**, and **JVM build**. To decide whether deployment is feasible, you must verify **all three simultaneously**, plus capacity, permissions, performance characteristics, and safety.

### Key outcomes

After this lesson, you will be able to:
1. Explain the role of `-XX:AllocateHeapAt` and the scope boundary of the **Java heap**.
2. Know why a **memory device with suitable semantics** is required, including platform-required byte-addressability and atomic operations.
3. Distinguish **DAX/file-backed mapping** from simply storing a file on an SSD, HDD, or network filesystem.
4. Understand dependencies on **kernel, filesystem, mount options, permissions, quotas, page size, and memory mappings**.
5. Check **JDK distribution, version, OS/CPU architecture, HotSpot variant, and GC** instead of guessing from the label "Java 10+".
6. Understand that `-Xmx` and `-Xms` retain their roles; **Metaspace, code cache, thread stacks, and native allocations** do not automatically move onto the device.
7. Design **preflight, staging, mapping observation, benchmarking, fallback, and rollback** steps.
8. Distinguish **persistent hardware** from **persisting Java objects across a JVM restart** — two completely different things.
9. Practice a complete **Java 17+ program** simulating compatibility checks with deterministic stdout, plus a mode inspecting current JVM info.
10. Avoid outdated practices, such as assuming every system has PMEM or recommending `AllocateHeapAt` by default without checking the environment.

**Currency note:** Oracle still describes `-XX:AllocateHeapAt` in **JDK 25** documentation. The fact that the flag remains documented **does not guarantee it is available or effective across all build/OS/GC combinations**. Historical context is clearly identified; operational guidance always requires verifying the real runtime.

## 2. What is a Java heap on alternative memory?

In a conventional JVM configuration, the **Java object heap** is mapped into the process's virtual address space and backed by OS-managed memory pages. With the **AllocateHeapAt** feature, HotSpot can use a **memory-mapped file** on an operator-specified filesystem as backing for the object heap.

~~~text
                 Java application
             new User(), new byte[]...
                         │
                         ▼
                 GC-managed heap
                         │
                    JVM mapping
                         │
           ┌─────────────┴───────────────┐
           │                             │
    Regular heap                 Heap via AllocateHeapAt
    OS-managed backing           backing via file mapping
           │                             │
      Regular RAM           Special filesystem/device
                                         │
                             PMEM / byte-addressable
                             memory when supported
~~~

Being able to map a file successfully **does not by itself prove** the file actually resides on a suitable memory-class device. A regular filesystem on an SSD can also permit file mapping, yet access may pass through the **page cache and storage I/O**; that is not the same as **direct mapping to persistent memory via DAX**.

### Scope of the change

Per modern Oracle JDK documentation, `AllocateHeapAt` targets the **Java object heap**. Other regions, such as:
- **Metaspace/class metadata**;
- **Code heap/JIT code cache**;
- **Thread stacks**;
- Other JVM native structures;

**still require memory under conventional mechanisms** and are not guaranteed to move entirely onto the new device.

**Do not interpret "heap on PMEM" as "every byte used by the JVM is on PMEM".** When budgeting capacity, account separately for the portion remaining in DRAM and process/container limits.

## 3. Layer 1 constraint: hardware must have suitable semantics

JEP 316 targets alternative memory devices with **DRAM-like semantics**, including the semantics of **atomic operations** required by the JVM. This matters because HotSpot/JIT/GC perform many operations on the Java heap assuming specific memory ordering, synchronization, and direct access behavior.

| Hardware property | Why does it matter? | Question to verify |
| --- | --- | --- |
| **Byte-addressability** | Heap is accessed by memory addresses, not only block I/O | Is the device exposed by the OS as memory-addressable? |
| **CPU/MMU mapping** | CPU must access the mapped region like memory | Do the architecture and device mode support it? |
| **Atomic operations semantics** | JVM synchronization/volatile/CAS must behave properly | Does the platform meet memory semantics requirements? |
| **Available capacity** | Heap can be large; backing must have room per allocation method | Are device/namespace/quotas enough for the heap budget? |
| **Latency and bandwidth** | Non-DRAM memory can be slower | For heap-intensive workloads, how do pauses/throughput change? |
| **NUMA locality** | CPU and device may sit on different NUMA nodes | Are remote accesses causing overhead? |
| **Device reliability** | Media/I/O errors can affect mappings | Are health monitoring, error reporting, and recovery plans in place? |

### 3.1. NV-DIMM/PMEM is not synonymous with every SSD

Historical JEP 316 examples often mention **NV-DIMM / persistent memory** mapped into the address space for CPU reads/writes like memory. **Regular NVMe SSDs** do not turn into byte-addressable main memory merely by being attached to a filesystem or `mmap`.

Distinguish:
- **Memory-class device:** can provide direct access through the address space with OS/CPU support.
- **Block storage:** reads/writes via storage mechanisms; file mappings may rely on page cache and page faults.
- **RAM-backed tmpfs:** backing files usually still draw from host RAM/swap, **not proving a non-DRAM device was used**.

**Interpretation warning:** DAX is a filesystem/kernel mechanism; **you cannot deduce the entire system qualifies solely because a device is advertised as "persistent" or "NVMe"**.

### 3.2. Atomic semantics matter more than marketing names

Java programs use:
- `synchronized`;
- `volatile`;
- `AtomicInteger` and atomic classes;
- JVM/GC/JIT mechanisms relying on loads/stores and memory ordering.

These must not lose correctness merely because heap backing changed. Consequently, not every "fast read/write" device is a valid candidate.

**Do not run production on hardware lacking a suitable semantics contract.** A passing `new Object()` test does not prove concurrent programs remain correct in all cases.

### 3.3. Access time and performance

Even with proper semantics, a device may have:
- Higher read latency than DRAM;
- Asymmetric write latency/bandwidth;
- NUMA penalties;
- Different trade-offs for read-heavy, allocation-heavy, and GC-intensive workloads.

Therefore, **there is no universal speedup promise**. Placing the heap on another device may boost capacity or tier RAM, yet may also degrade throughput, GC pauses, and p99 latency.

## 4. Layer 2 constraint: operating system and filesystem must genuinely support it

HotSpot needs OS mechanisms to map file-backed memory into the JVM address space. For the type of PMEM JEP 316 targets, **filesystem DAX** is a key deployment path on Linux.

### 4.1. What is DAX?

**Direct Access (DAX)** on Linux enables suitable filesystems and devices to provide **direct file mappings to storage/memory** instead of routing through the page cache as ordinary files do. This matters for memory-like devices: it avoids redundant copying through the page cache.

**Supporting layers must align**:

~~~text
PMEM hardware / namespace
            │
    Kernel + memory drivers
            │
     Filesystem support
            │
    DAX configuration/policy
            │
       Mount point
            │
    JVM file mapping
            │
        Java heap
~~~

If any layer fails to align, the access path may:
- Not use DAX;
- Fall back to conventional file mapping mechanisms;
- Fail stated latency/correctness requirements;
- Or prevent the JVM from creating/opening/mapping the backing file.

Do not **force mount options from old blog posts**. Modern Linux kernel documentation describes per-filesystem DAX policies with mechanisms such as `dax=inode`, `dax=always`, or `FS_XFLAG_DAX`. Proper enablement depends on kernel/filesystem, and `-o dax` is treated on some systems as a legacy alias. **Follow the kernel/filesystem documentation for your version**, rather than copying unverified mount commands.

### 4.2. File-backed mapping is not a persistent database

Using a memory-mapped file **does not turn the Java object graph into restartable data**:
- The Java heap still belongs to **one JVM process**;
- GC moves objects and modifies metadata/references;
- Object headers, class layouts, runtime pointers, and thread state depend on the process/runtime;
- The heap backing file may be a temporary file created and managed by the JVM;
- A persistent device does not mean Java object data is durable per application APIs.

**Do not design logic to "restart the JVM and reopen Java objects from PMEM" relying solely on `AllocateHeapAt`.** True persistence requires a database, storage engine, or memory-mapped data format with an explicit recovery protocol.

### 4.3. Permissions, path, and capacity

For the JVM to use a mount point, verify:
- The directory/path exists and sits on the intended filesystem;
- The process identity has the required permissions to create/open backing files;
- The filesystem has enough **usable capacity** and quota;
- SELinux/AppArmor/container mount policies permit the operation;
- The mount point is passed into the container if running Docker/Kubernetes;
- The device/namespace is not overcommitted or unmounted mid-run.

**Do not treat a successful `df` command as guaranteed backing.** Evaluate quotas, reservations, page size, device state, and how the JVM/OS use mappings.

### 4.4. Why not infer PMEM from an arbitrary directory?

For example:
- `/tmp` may sit on disk or `tmpfs` depending on the OS;
- `/dev/shm` is usually `tmpfs`, not guaranteed non-DRAM PMEM;
- A directory inside a container image may be an overlay filesystem;
- NFS mounts or block storage typically have different semantics/performance from direct PMEM.

**The flag's path only specifies a filesystem location**, without converting the hardware underneath it.

## 5. Layer 3 constraint: JVM build, OS, and CPU architecture

`-XX:AllocateHeapAt` is a **HotSpot-specific option**. It is **not a guarantee of the Java Language Specification or every Java Virtual Machine implementation**.

Therefore, identify:
- **JDK distribution/vendor**: Oracle JDK, OpenJDK build, Temurin, or another variant;
- **Feature/update/build**: major version and patches can affect platform support;
- **JVM implementation**: HotSpot or a different implementation;
- **OS**: Linux, Windows, macOS... do not assume identical support;
- **CPU architecture**: x86-64, AArch64, other architectures may have different code paths;
- **Selected GC and VM flags**: heap backing, page allocation, and collector can interact;
- **Packaging / container image**: slim builds or vendor-specific builds may differ.

### The flag remains documented on modern JDKs

Oracle JDK 25 `java` launcher continues describing **`-XX:AllocateHeapAt=path`**. Documentation also notes:
- Target is the **Java object heap**;
- An alternative memory device with suitable semantics can be used;
- Other regions such as code heap, metaspace, and thread stacks remain in DRAM;
- `-Xmx`, `-Xms`, and GC options retain their prior meaning.

However, **"documented in the JDK 25 manual" does not mean "supported by every VM on every OS"**. Before use:
1. Read the manual for the **exact JDK build** being deployed.
2. Confirm the VM accepts the flag at startup.
3. Confirm the **actual backing mapping** points to the desired device/mount.
4. Verify compatibility with the GC and flags in use.
5. Run a representative workload before production.

### Java source code cannot decide the heap backend itself

There is no standard Java syntax like `newOnPMEM Foo()` to control `AllocateHeapAt` automatically. This is a **VM-level launch option**.

**The same `.class` file** can run with a regular heap or a heap on an alternative device when the platform supports it. However, source code has no right to claim "I am on PMEM" simply because `Runtime.maxMemory()` returns a large size.

## 6. Summary matrix of conditions before testing

| Condition | Passing example | Failing example | Action |
| --- | --- | --- | --- |
| Suitable hardware | Memory-addressable device with supported semantics | Regular SSD via block I/O | Check datasheet and OS exposure |
| CPU/atomics | Compatible atomic operations and memory ordering | Unproven semantics | Do not deploy |
| OS mapping | OS offers suitable file mapping mechanism | Kernel/driver lacks support | Update/configure OS or pick other backing |
| Filesystem | DAX genuinely available when targeting PMEM direct access | Only page cache on regular filesystem | Check FS/mount/driver |
| Path | Valid mount point, process has permissions | Missing mount/permission denied | Fix provisioning/ACLs |
| Capacity | Capacity covers heap budget | Insufficient quota/space | Reduce heap or add capacity |
| JVM | HotSpot build and platform support verified | `Unrecognized VM option` | Choose supporting JDK/build |
| GC/flags | Workload runs properly, mapping confirmed | Incompatible JVM flag combination | Test separately, do not force |
| Correctness | Tests and stress tests PASS | Concurrent tests fail | Halt deployment |
| Performance | Latency/throughput good enough | GC pauses or p99 degrade | Do not proceed by default |

**Meeting one condition does not compensate for missing another.** For example, having real PMEM while the JVM build lacks a compatible code path is still insufficient to configure it.

## 7. Platform inspection commands that do not alter the heap

The commands below are for **observation** and do not automatically enable `AllocateHeapAt`.

### 7.1. Confirm the JVM

~~~bash
java --version
java -XshowSettings:vm -version
~~~

`java --version` shows the name/version/build of the active Java launcher. `-XshowSettings:vm` can display relevant JVM details, yet **does not prove heap backing**.

On a running JVM, if a compatible `jcmd` and sufficient permissions exist:

~~~text
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
~~~

Replace `<pid>` with the actual PID. **Do not use output from another Java process** in place of the target application.

### 7.2. Check the flag at runtime

A check for option recognition:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

You can filter the list for `AllocateHeapAt`, though flags may be hidden or displayed differently across builds; **do not rely solely on a grep result**. Cross-check the manual and run a controlled staging test to verify.

### 7.3. Inspect the filesystem on Linux

If an admin has prepared a mount point such as `/mnt/pmem-dax`:

~~~bash
findmnt -T /mnt/pmem-dax
df -h /mnt/pmem-dax
ls -ld /mnt/pmem-dax
~~~

Meaning:
- `findmnt`: checks the filesystem/mount backing the path;
- `df`: capacity reported by the filesystem;
- `ls -ld`: basic directory permissions.

These commands provide only **partial evidence**. DAX also depends on drivers/kernel/FS configuration and inode policy; looking only at a mount name or `df` output is insufficient to conclude direct PMEM mapping.

If persistent memory management tools like `ndctl`, `daxctl`, or `numactl` exist, administrators can use them to understand namespace/device/NUMA topology. **These tools are not present on every machine and usage is device-dependent.** Do not state that running them successfully proves the Java heap uses the intended backing.

## 8. Controlled process for enabling `-XX:AllocateHeapAt`

**Prerequisite:** A mount point confirmed by the systems administration team as compatible with device/OS/JVM, e.g. **`/mnt/pmem-dax`**. This path is **purely an example**, never to be fabricated by pointing at an arbitrary SSD or host path.

### 8.1. Baseline with regular heap

On a test application with a valid `app.jar`:

~~~bash
java -Xms1g -Xmx1g -Xlog:gc*,os=info -jar app.jar
~~~

This is an illustrative baseline when you already have a Java application, not the standalone program provided in this lesson. The **1 GiB** size must fit test resources, not be used as a production recommendation.

Record:
- Startup time;
- Throughput and p95/p99 latency;
- GC pauses and allocation rate;
- RSS/PSS/NUMA locality if tools support it;
- JVM, OS/kernel, CPU, device, and workload.

### 8.2. Test the heap on the alternative device

Only after the platform team confirms all conditions:

~~~bash
java -Xms1g -Xmx1g -XX:AllocateHeapAt=/mnt/pmem-dax -Xlog:gc*,os=info -jar app.jar
~~~

**Do not run this command arbitrarily on a laptop or production.** If the path is invalid, OS/device lacks mapping capability, the JVM does not support the option, or capacity is insufficient, startup/heap allocation may fail; exact error messages vary by build. **Do not assume silent fallback to DRAM always exists.**

Do not run the two configurations only once and claim a measured speedup ratio.

### 8.3. Verify actual mapping

On Linux, with a running process and sufficient permissions, inspect file-backed virtual memory mappings:

~~~text
/proc/<pid>/maps
/proc/<pid>/smaps
/proc/<pid>/numa_maps
~~~

`<pid>` is the real process ID, not a literal string. A mapping associated with the backing path is a useful indicator, which must be combined with:
- Filesystem/mount and DAX configuration;
- JVM launch flags and logs;
- Device capacity/mapping;
- OS/kernel memory placement metrics if available;
- NUMA information.

**Do not look only at `Runtime.maxMemory()` to tell whether the heap is on PMEM.** That API reports max heap capacity, **not the physical location of individual pages**.

### 8.4. Use sizing flags properly

Per Oracle documentation, flags like `-Xmx` and `-Xms` retain their heap sizing roles when using `AllocateHeapAt`. They are not device-selection flags.

`-XX:AllocateHeapAt` specifies **where to back the heap**, while `-Xmx` specifies the **heap limit**. A 128 GiB backing device does not automatically make `-Xmx` equal 128 GiB; max heap remains governed by JVM settings and resource constraints.

## 9. Startup errors: which layer should you diagnose?

| Symptom | Hypothesis to check | Investigation method |
| --- | --- | --- |
| `Unrecognized VM option` | Build/VM lacks the flag | Check vendor, version, manual, build type |
| JVM exits early during heap creation | Path/backing cannot be allocated/mapped | Check stderr/exit code, OS logs, filesystem |
| Permission denied | Missing permission to create/open backing file | Check owner, ACL, SELinux/AppArmor, container mounts |
| No space left on device | Insufficient capacity/quota | `df`, quotas, device health, max heap |
| Maps successfully yet still uses regular storage | Filesystem lacks DAX or wrong path chosen | Check device, FS policy, actual mapping |
| Java test unexpectedly fast/slow | Different device latency/NUMA/GC/OS cache | Multi-run benchmark, bottleneck analysis |
| JVM accepts flag yet mapping differs from expected | Build/platform/GC interaction | Check logs, process maps, docs for exact build |
| Container OOM kill | Native/heap jointly constrained by cgroup | Read cgroup/OS memory events, total footprint |
| Crash or I/O/media error | Backing device/kernel failure | Check kernel logs and device health, roll back |

**Do not change JVM flags en masse without classifying the root cause.** If `Unrecognized VM option` occurs, raising `-Xmx` will not help. If the path lacks write permissions, switching GC will not grant permissions.

### Behavior when unsupported

There is no uniform error message across all JDK distributions. **Actual messages, exit codes, and log destinations** are the evidence. If the VM rejects the flag or fails heap mapping, record the verbatim output and revert to a verified heap configuration; do not treat `java -version` succeeding as proof the workload can use the mapping.

## 10. Compatibility across Garbage Collectors

**JEP 316 is not a guarantee that every GC on every build supports the exact same backing type.** GCs may use different policies for:
- Reserve/commit/uncommit behavior;
- Page sizes and large pages;
- Memory mappings/virtual address spaces;
- Object movement, pinning, alignment, and barrier strategies.

Therefore, verify the **actually selected GC** and test the workload with that exact collector. You can start with G1 on a supporting HotSpot build, but **do not claim ZGC/Shenandoah/Serial/Parallel behave identically across every platform**.

Things to check:
1. VM flags and active collector at runtime.
2. Whether any errors happen during reserve/commit/uncommit.
3. Whether large pages and NUMA settings interact with device mappings.
4. How GC logs reflect pauses/throughput/heap capacity.
5. In stress tests, whether heap expansion/shrinking and GC cycles remain stable.
6. Whether the flag combination is explicitly supported on the target build.

**Do not oversimplify to "any Java 10+ works with every GC".** Verify each specific JVM build.

## 11. Why can OS and hardware make performance differ?

### 11.1. Memory latency/bandwidth

Both GC and the application access the heap frequently. A heap on a device slower than DRAM can lead to:
- Higher object access latency;
- Slower GC scans/copies;
- More cache misses and memory stalls;
- Lower throughput despite higher heap capacity.

Conversely, a workload benefits when **large heap capacity** reduces GC pressure or avoids spilling data to slower storage. This is a trade-off that must be measured, with no universal rule.

### 11.2. NUMA topology

A device/PMEM namespace may sit closer to one CPU socket than another. If application threads execute far from the memory region, remote memory access can raise latency. `numactl`, OS NUMA maps, and platform-specific counters can aid investigation.

**Do not alter NUMA policies arbitrarily**; they can affect the scheduler, GC threads, and memory allocation in the remaining DRAM.

### 11.3. Page size and memory mapping

The OS may use multiple page sizes, huge pages, DAX mappings, or special mmap flags. Not every combination is supported by a given JVM build.

A practical warning is **combining large-page flags and `AllocateHeapAt` simultaneously** while assuming every configuration is compatible. Start from a minimal vendor-validated configuration, then evaluate each option individually.

### 11.4. Memory device capacity and media errors

Device capacity does not equal guaranteed heap size: quotas, mappings, other allocations, or media/namespace failures still apply. Backing inability to fulfill requests can trigger initialization or runtime failures.

Ensure you have:
- Capacity monitoring;
- Device health/error reporting;
- Alerts when mounts/namespaces change;
- Recovery/rollback;
- Verification of backup/persistence of **business data** through a separate mechanism.

## 12. Safety and security considerations

### Heap data can be sensitive

The Java heap can contain:
- Session tokens;
- User data;
- Secrets and key material;
- Request/response payloads;
- Database credentials or application state.

If backing resides on a device that **retains data when powered off**, account for **data remanence** at the media level, even after the JVM process exits. File deletion/truncation/unlinking semantics depend on OS/filesystem/device; never assume unlinking a temporary file securely scrubs all physical bytes.

Safeguards:
- Restrict mount directory permissions;
- Do not let arbitrary users/containers access the same backing path;
- Apply appropriate encryption, sanitization, and media disposal policies;
- Control heap dumps, core dumps, and diagnostic artifacts;
- Have a plan for handling sensitive data upon device decommissioning.

**Do not use `AllocateHeapAt` to simulate business persistence.** Durable data protection must be designed separately by the storage system/application.

### Hardware errors and correctness

The device must meet the memory semantics required by the JVM. Otherwise, concurrency bugs can be harder to reproduce and more dangerous than a clean startup failure. Verify against vendor guidance and run stress/concurrency tests.

## 13. Complete Java 17+ program: simulating the constraint matrix

Not every Java learner has an NV-DIMM or DAX filesystem. The example below **runs on any ordinary JDK 17+** without changing heap backing. It models five conditions, produces an **initial staging-test decision**, and provides a `--runtime` mode to inspect current JVM details.

**Important:** Boolean values in the program are **simulated inputs supplied by the learner**. The program **does not certify** hardware, DAX, write permissions, or the JVM build of the host running it. A `READY_FOR_STAGING_TEST` result **is not production-ready approval**.

Create file **HeapPlacementLimitsDemo.java**:

~~~java
import java.util.List;

public class HeapPlacementLimitsDemo {

    record Platform(
            String name,
            boolean memorySemantics,
            boolean directMapping,
            boolean writablePath,
            boolean enoughCapacity,
            boolean compatibleVmBuild) {
    }

    static String assessment(Platform p) {
        if (!p.memorySemantics()) {
            return "BLOCKED: hardware semantics";
        }
        if (!p.directMapping()) {
            return "BLOCKED: OS/filesystem mapping";
        }
        if (!p.writablePath()) {
            return "BLOCKED: path permissions";
        }
        if (!p.enoughCapacity()) {
            return "BLOCKED: backing capacity";
        }
        if (!p.compatibleVmBuild()) {
            return "BLOCKED: JVM build";
        }
        return "READY_FOR_STAGING_TEST";
    }

    static void showRuntime() {
        System.out.println("=== Runtime-dependent ===");
        System.out.println("os.name=" +
                System.getProperty("os.name"));
        System.out.println("os.arch=" +
                System.getProperty("os.arch"));
        System.out.println("java.version=" +
                System.getProperty("java.version"));
        System.out.println("java.vm.name=" +
                System.getProperty("java.vm.name"));
        System.out.println("heap.max.bytes=" +
                Runtime.getRuntime().maxMemory());
    }

    public static void main(String[] args) {
        List<Platform> examples = List.of(
            new Platform("Verified PMEM stack",
                    true, true, true, true, true),
            new Platform("No suitable hardware",
                    false, true, true, true, true),
            new Platform("No DAX mapping",
                    true, false, true, true, true),
            new Platform("No write permission",
                    true, true, false, true, true),
            new Platform("Insufficient device space",
                    true, true, true, false, true),
            new Platform("Unsupported JVM build",
                    true, true, true, true, false)
        );

        for (Platform p : examples) {
            System.out.println(p.name() + " -> " + assessment(p));
        }

        if (args.length > 0 && "--runtime".equals(args[0])) {
            showRuntime();
        }
    }
}
~~~

Compile/run:

~~~bash
javac --release 17 HeapPlacementLimitsDemo.java
java HeapPlacementLimitsDemo
~~~

**Exact stdout with no arguments:**

~~~text
Verified PMEM stack -> READY_FOR_STAGING_TEST
No suitable hardware -> BLOCKED: hardware semantics
No DAX mapping -> BLOCKED: OS/filesystem mapping
No write permission -> BLOCKED: path permissions
Insufficient device space -> BLOCKED: backing capacity
Unsupported JVM build -> BLOCKED: JVM build
~~~

Explanation:
- Case 1 represents a **hypothetical set where all conditions are verified**, enough to **begin staging testing**, not production approval.
- Case 2 lacks suitable memory semantics; a good filesystem or JVM cannot compensate.
- Case 3 lacks qualifying mapping in the scenario; a directory on an ordinary SSD does not automatically satisfy the requirement.
- Case 4 fails due to permissions regardless of sufficient space.
- Case 5 fails due to capacity/quotas.
- Case 6 fails due to incompatible JVM build; Java source may still compile/run normally on another VM.

### Runtime inspection mode, does not confirm PMEM

~~~bash
java HeapPlacementLimitsDemo --runtime
~~~

After the six fixed lines, the program prints **OS name, CPU architecture, Java version, VM name, and max heap bytes**, which are environment-dependent values.

**No line from `System.getProperty` or `Runtime.maxMemory()` proves the Java heap is backed by PMEM.** That is why you must combine JVM launch configuration, OS maps, and device/filesystem information.

## 14. Three-phase testing workflow

### Phase A — Preflight, before running the app with an alternative heap

1. Verify the device **is genuinely memory-class hardware**, without guessing from filesystem names.
2. Check CPU/OS memory semantics and atomic capabilities.
3. Check kernel drivers and filesystem support.
4. Confirm DAX mode/policy on the exact directory if direct mapping is required.
5. Check permissions, quotas, device capacity, mount namespaces, and container binds.
6. Check whether JDK build, platform, GC, and flags are supported.
7. Budget **DRAM for areas outside the Java heap**.
8. Select workloads measuring capacity, latency, and throughput needs properly.

### Phase B — Staging, with controls

1. Run the JVM with regular heap and fixed `-Xms`, `-Xmx`, GC, and workload.
2. Run the same application with `AllocateHeapAt` on a suitable real environment.
3. Verify process startup, GC behavior, and heap backing.
4. Measure startup, GC pauses p95/p99, throughput, and RAM/native footprint.
5. Check concurrent workloads, exceptions, and correctness.
6. Repeat across multiple runs rather than cherry-picking one favorable result.

### Phase C — Controlled rollout

1. Pin the verified JDK artifact/version and device/OS configuration.
2. Use a canary if the system permits.
3. Monitor device health, quotas, remapping, and kernel errors.
4. Watch tail latency and GC pauses, not only heap capacity.
5. Have a plan to **roll back to the regular heap** and restart processes safely.
6. Audit paths holding sensitive data and media sanitization policies.
7. After upgrading kernel/JDK/GC/images, **re-test** instead of assuming compatibility persists.

## 15. Common misconceptions

**Misconception 1 — "With Java 10+, every machine can use `AllocateHeapAt`."**  
False: compatible hardware, OS/filesystem, and JVM build are required.

**Misconception 2 — "An NVMe SSD is persistent memory usable like DRAM."**  
False: an ordinary NVMe block device does not automatically provide byte-addressability and atomic semantics like main memory.

**Misconception 3 — "As long as the directory exists, the heap is on PMEM."**  
False: the path may sit on tmpfs, overlayfs, SSD, or network storage.

**Misconception 4 — "Every mmap'd file is DAX."**  
False: file mappings can go through page cache; DAX requires a compatible device, filesystem, and policy.

**Misconception 5 — "Persistent hardware keeps Java objects intact after the JVM exits."**  
False: `AllocateHeapAt` provides no Java object persistence/recovery API.

**Misconception 6 — "All JVM memory moves to the alternative device."**  
False: code cache, Metaspace, thread stacks, and many native allocations continue using conventional memory sources.

**Misconception 7 — "Using an alternative heap is always faster than DRAM."**  
False: latency, bandwidth, NUMA, and GC workloads can reduce performance.

**Misconception 8 — "`-Xmx` stops taking effect when using `AllocateHeapAt`."**  
False: heap-size flags retain their own semantics.

**Misconception 9 — "Oracle JDK 25 documents the flag, so every vendor/JVM on every OS supports it."**  
False: verify the actual build and platform.

**Misconception 10 — "`Runtime.maxMemory()` tells which device the heap sits on."**  
False: it only reports maximum Java heap size.

**Misconception 11 — "Raising `-Xmx` up to device capacity is safe."**  
False: space/quotas, mappings, off-heap DRAM, and OS limits still apply.

**Misconception 12 — "`java -version` succeeding with the flag proves the workload will work."**  
False: you must test actual backing and real allocation/GC.

**Misconception 13 — "Every GC implementation/flag set is compatible across all builds."**  
False: actual support varies by version, collector, OS, and memory mapping.

**Misconception 14 — "If JVM startup fails, just tweak GC threads."**  
False: errors can come from path, permissions, quota, filesystem, or unsupported options.

**Misconception 15 — "Deleting the backing file guarantees no sensitive data remains on PMEM."**  
Not guaranteed; follow sanitization policies and access controls.

## 16. Diagnostic checklist when the heap cannot be placed on the device

1. Record exact **Java launcher/JVM vendor, version, and build**.
2. Record **OS/kernel version** and CPU architecture.
3. Confirm **`-XX:AllocateHeapAt`** appears in the corresponding manual.
4. Verify the command line passes the flag **before** the main class or `-jar`.
5. Check the **actual device**, without guessing from directory names.
6. Verify byte-addressability/atomic semantics.
7. Check filesystem DAX/OS mapping policy when using PMEM direct access.
8. Inspect **mount points** and driver/namespace constraints.
9. Check write permissions and ownership of the JVM process.
10. Check quotas, device capacity, and OS memory mapping limits.
11. Verify GC, large pages, and other flags are compatible.
12. Record stderr/exit code on startup failure.
13. If the process runs, verify the **actual backing mapping**, not just max heap.
14. Monitor Metaspace, code cache, stacks, and remaining DRAM.
15. Run concurrency/GC stress tests in staging.
16. Compare results against a regular heap baseline.
17. Track startup, GC pauses, p99 latency, and throughput.
18. Check data security on persistent devices.
19. Prepare rollback and recovery if the device/kernel errors out.
20. Re-test after upgrading JDK, OS, or hardware.

## 17. Self-check questions

**Question 1. Which Java 10 feature relates to placing the object heap on alternative memory?**  
**JEP 316 — Heap Allocation on Alternative Memory Devices**, associated with HotSpot flag `-XX:AllocateHeapAt`.

**Question 2. Why isn't every SSD suitable?**  
Because regular block-storage SSDs do not automatically provide the memory access semantics/atomic operations the JVM needs when treating the heap like main memory.

**Question 3. What does DAX solve?**  
On compatible filesystems/devices, DAX can provide direct file mapping, avoiding copies in the page cache used by conventional file access.

**Question 4. Is just having a directory on a filesystem enough?**  
No. You must know the backing filesystem, device, mapping mode, permissions, quotas, and JVM build.

**Question 5. Which flag selects the backing location, and which selects the maximum heap size?**  
`-XX:AllocateHeapAt=path` selects the backing path; `-Xmx` selects the maximum heap.

**Question 6. Do Metaspace and thread stacks automatically move to the device when using `AllocateHeapAt`?**  
No. Oracle states areas such as code heap, Metaspace, and stacks remain in DRAM.

**Question 7. When using PMEM, do Java objects automatically survive across a JVM restart?**  
No. This changes heap backing, not a persistence/recovery API.

**Question 8. Why check OS and JVM build?**  
Because flags/code paths, kernel/filesystem support, CPU architecture, and GC can differ by environment.

**Question 9. Can standard Java APIs determine whether individual heap pages sit in PMEM?**  
There is no standard Java SE API for this. Combine OS mappings, JVM flags, and device metrics.

**Question 10. If a process uses the flag successfully, is it guaranteed to be faster?**  
No. Benchmark the workload against a DRAM baseline, including GC pauses and tail latency.

**Question 11. Why does NUMA matter?**  
Because CPU sockets distant from a memory device can increase latency and reduce bandwidth.

**Question 12. Does `-XX:AllocateHeapAt` remaining in the JDK 25 manual mean every VM supports it?**  
No. It is HotSpot-specific and subject to platform/build limitations.

**Question 13. If startup reports permission denied, what should be checked first?**  
Check mount/path, UID/GID, ACL/SELinux/AppArmor, and container permissions rather than tweaking GC randomly.

**Question 14. Why worry about security even though the Java heap is not a database?**  
Because the heap can hold secrets; persistent media can retain data at the device level and needs proper sanitization.

**Question 15. Does a Java 17+ program printing `READY_FOR_STAGING_TEST` prove real hardware is suitable?**  
Not yet. In that example it is only the result of **simulated input data**; real-world verification is required.

## 18. Conclusion

- Java 10 introduced **JEP 316**, allowing HotSpot to configure the **Java object heap** on an alternative memory device with `-XX:AllocateHeapAt=path`.
- **Constraints depend simultaneously on three layers:** hardware with proper memory semantics; OS/filesystem supporting memory mapping; and a JVM/GC/platform build that actually supports it.
- **NV-DIMM/PMEM, DAX, SSD, and tmpfs are not synonymous**. A filesystem path alone is insufficient to verify backing type.
- `-Xmx`/`-Xms` still participate in sizing; **Metaspace, thread stacks, and code cache** do not automatically move to the device.
- **A persistent device does not turn the Java heap into a durable object store.** Business persistence requires a different mechanism.
- Option usability **cannot be inferred from the label "Java 10+"**; even though the JDK 25 manual still describes the flag, check runtime, OS, architecture, collector, and memory mappings.
- Always follow **preflight → staging → mapping verification → controlled benchmarking → rollout with rollback**. Do not trade correctness, security, and latency for large capacity without measurements.

**Official, still-applicable references:**
- [OpenJDK — JEP 316: Heap Allocation on Alternative Memory Devices](https://openjdk.org/jeps/316).
- [Oracle Java SE 10 — `java` launcher, `-XX:AllocateHeapAt`](https://docs.oracle.com/javase/10/tools/java.htm).
- [Oracle Java SE 17 — `java` launcher, advanced runtime options](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html).
- [Oracle Java SE 25 — `java` launcher, `-XX:AllocateHeapAt`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).
- [Linux Kernel Documentation — Direct Access for files (DAX)](https://docs.kernel.org/filesystems/dax.html).
- [Oracle Java SE 25 — On-Heap and Off-Heap Memory](https://docs.oracle.com/en/java/javase/25/core/heap-and-heap-memory.html).
