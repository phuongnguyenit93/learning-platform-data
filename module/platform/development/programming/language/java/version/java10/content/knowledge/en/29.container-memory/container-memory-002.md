# Detecting Available Memory in Containers to Choose JVM Configuration

## 1. Objectives and Scope

When running Java directly on a host machine, the JVM can observe the machine's physical RAM to choose certain **ergonomic** values such as the default Java heap size. In **Docker or Kubernetes**, however, the application runs inside a **container** that may only be allocated a fraction of the host's resources.

For example, a Linux node has **64 GiB RAM**, while the Java container only has a **1 GiB memory limit**. If the JVM mistakenly uses 64 GiB as the basis to size the heap, it may set the Java heap limit too large for the amount of memory the container is actually allowed to use. The consequence is an **operating system OOM kill** before the JVM can even report an `OutOfMemoryError` exception inside Java.

**Java 10** marked an important milestone when HotSpot enhanced resource detection in Linux containers, including memory/CPU constraints and the `-XX:+UseContainerSupport` option. This capability continued to evolve and **remains active in current JDKs**. In particular, **cgroup v2** detection was added later and requires using a JDK version with appropriate support.

This lesson focuses on **detecting the effective memory budget to choose JVM configuration**, not isolated GC tuning. The main examples use **JDK 17+**, currently supported HotSpot syntax, and exclude deprecated legacy RAM fraction flags from recommendations.

After this lesson, you will be able to:

1. Distinguish host RAM, container memory limit, memory request, memory usage, and unused memory.
2. Explain how HotSpot obtains memory limits via cgroups and when the result can be wrong.
3. Distinguish `-XX:MaxRAMPercentage`, `-XX:InitialRAMPercentage`, `-XX:MinRAMPercentage`, `-XX:MaxRAM`, `-Xms`, and `-Xmx`.
4. Budget for **heap** and **non-heap/native** parts instead of setting the heap to 100% of the container limit.
5. Use `-XshowSettings:system`, `-Xlog:os+container`, `Runtime.maxMemory()`, `MemoryMXBean`, cgroup files, and Kubernetes metrics for verification.
6. Distinguish `java.lang.OutOfMemoryError` from a container being **OOMKilled**, enabling accurate diagnosis.
7. Run a Java 17+ example with a deterministic mode for memory budgeting and a mode for inspecting a live JVM.

## 2. "Available Memory" Has Multiple Meanings

The same phrase "memory available" can refer to **different layers of limits and metrics**.

| Concept | Meaning | What is it used for? |
| --- | --- | --- |
| **Host physical RAM** | Physical RAM on the node/host | Insufficient for deciding a container's heap |
| **Container hard memory limit** | Limit enforced by cgroup/kernel on the container | Essential basis for determining the whole-process budget |
| **Kubernetes memory request** | Requested memory used by the scheduler to place the pod | **Not** a hard memory limit |
| **Container current memory usage** | Memory currently accounted to the cgroup | Observing current pressure; not identical to Java heap used |
| **Java max heap** | Maximum Java heap allowed by the JVM, usually determined by `-Xmx` or ergonomics | Budget reserved for Java heap only |
| **Committed Java heap** | Heap size committed by the JVM | Differs from max and may differ from used |
| **Java heap used** | Space occupied by objects/heap according to the JVM | Does not include all native memory |
| **Process RSS / cgroup memory usage** | Resident memory or total OS-level accounting | Needed when investigating an OOM kill |
| **Free/headroom** | Remaining space after usage and reserves | Not an immutable value; affected by reclaim/cache |

Example of a node with 64 GiB RAM and a 1 GiB container limit:

~~~text
Host RAM:                   64 GiB
Container memory limit:      1 GiB
Java heap max (-Xmx):      640 MiB
Non-heap/native allowance: 256 MiB (hypothetical)
Safety margin:             128 MiB (hypothetical)
~~~

The 256 MiB and 128 MiB items are only an **illustrative budget**, not a rigid rule for every application. Numbers must be adjusted according to thread count, metaspace, direct buffers, GC, JNI, JIT, workload, and real measured data.

**Key point:** a container with a 1 GiB memory limit does not mean the **Java heap** is also allowed to use 1 GiB. The JVM still needs memory for many other components.

## 3. Linux Cgroups Enforce Memory Limits

Docker and Kubernetes on Linux use the **cgroups** mechanism to limit and account for resources. HotSpot needs to know those limits rather than looking only at total host RAM.

Conceptually:

~~~text
Linux node (64 GiB RAM)
    |
    +-- cgroup / parent hierarchy
             |
             +-- container java-api (limit = 1 GiB)
                     |
                     +-- JVM process
                     |      +-- Java heap
                     |      +-- Metaspace / class metadata
                     |      +-- Direct/native buffers
                     |      +-- Thread stacks
                     |      +-- JIT/code cache/GC data
                     |
                     +-- Other: if multiple processes share the same cgroup
~~~

Typically, the container cgroup limit places a ceiling on the **total accounted resources** in that cgroup, not just the Java heap. If there are side processes in the same cgroup, they can also consume that budget. The system may also have parent-cgroup or node-level limits.

You must distinguish **hard limit** from **usage**:

- **Hard limit** is the ceiling the kernel can enforce.
- **Current usage** is the consumption accounted at the time of measurement.
- **Headroom** depends on reclaimable memory, cache, and cgroup constraints; it is not a simple subtraction that always accurately predicts how many new bytes can be allocated.

### 3.1. cgroup v2: `memory.max`, `memory.current`, and `memory.events`

On systems using **cgroup v2**, commonly encountered interfaces are:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

Meaning:

| cgroup v2 file | Primary meaning | Notes |
| --- | --- | --- |
| `memory.max` | Hard memory limit; can be a byte count or the string `max` | `max` means **no limit at that cgroup level** |
| `memory.current` | Current usage accounted to the cgroup | Includes multiple memory types; **does not equal Java heap used** |
| `memory.events` | Memory pressure event counters, including OOM/OOM-kill entries | Use alongside timeline/pod status; do not infer from a single number |
| `memory.high` | Protection/reclaim and throttling threshold in cgroup v2 | **Not** synonymous with hard limit `memory.max` |
| `memory.swap.max` | Swap-related limit | Does not replace the definition of `memory.max` |

On cgroup v2, `memory.max` may contain:

~~~text
1073741824
~~~

That is **1,073,741,824 bytes = 1 GiB = 1,024 MiB**.

If the file reads:

~~~text
max
~~~

then there is **no limit at that level**, though there may still be a parent cgroup or host limit. Do not treat `max` as 0 or as equal to host RAM.

The files under `/sys/fs/cgroup` above are **common paths in containers with cgroup v2 mounted at root**, not guaranteed to exist at the exact location on every runtime, OS version, or namespace. For accurate tracing, check `/proc/self/cgroup`, `/proc/self/mountinfo`, and the process's hierarchy.

### 3.2. cgroup v1: Different Paths and Semantics

On systems still using **cgroup v1**, files like these are common:

~~~bash
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
~~~

The mount structure may differ. Some environments represent the **no hard limit** state with a very large sentinel number, not an amount of actually usable RAM.

**Do not** write custom heap configuration logic like: "read the first file found named memory.limit, parse as long, and divide by 4". It can fail on v2, when a parent limit exists, when file paths differ, when read permissions are missing, or when encountering sentinel values.

**Safer approach:** let an appropriate HotSpot version read cgroups, then verify with JVM tools. Only read cgroup files directly as a diagnostic tool and when cross-checking with the runtime/container.

## 4. Java 10 to Modern JDKs: How Container Awareness Works

Starting in **JDK 10**, HotSpot improved its detection of Linux container memory and CPU. The main option:

~~~text
-XX:+UseContainerSupport
~~~

In supported Linux HotSpot builds, this option is **enabled by default**. It allows the JVM to consider container limits in ergonomic decisions such as heap sizing and usable CPU count.

To **disable container detection**:

~~~text
-XX:-UseContainerSupport
~~~

**Not recommended to disable in production blindly.** On a host with 64 GiB RAM and a 1 GiB container limit, ignoring the container can cause the JVM to size according to the host and pick settings unsuitable for the real limit.

### 4.1. cgroup v2 Depends on JDK Version

Container awareness does not mean **every HotSpot version understands every cgroups version**.

- Linux container/cgroup v1 support existed in earlier JDKs and was improved in **JDK 10**.
- **Cgroup v2** detection appeared in newer JDKs (OpenJDK/HotSpot **JDK 15 and later**); JDK 8/11 received backports in clearly specified update releases.
- Kubernetes currently recommends using a Java runtime with full cgroup v2 support if nodes use cgroup v2. You must not infer that an original JDK 10 automatically understands cgroup v2 fully.
- Exact support also depends on **vendor, update build, and architecture**; inspect the actually deployed runtime.

Kubernetes documentation lists reference milestones for OpenJDK/HotSpot such as **JDK 15+**, **11.0.16+**, and **8u372+** for cgroup v2. This is an operational reason to use a current JDK rather than clinging to an old Java version just because a test machine once ran it.

### 4.2. Detection Does Not Mean Heap Automatically Equals the Container Limit

When the container limit is 1 GiB, HotSpot can correctly detect 1 GiB as the memory sizing basis, yet still apply an **ergonomic heap percentage** rule to compute **max heap**.

For example, JDK 17/25 documentation lists the default `MaxRAMPercentage` as around **25%** for common cases; with a 1 GiB limit, default max heap may be around **256 MiB**, not 1 GiB.

However, do not assume every JVM build/small container/option yields exactly 256 MiB: heuristics, alignment, GC features, and special-case rules for small heaps can alter the actual result.

**Always verify the max heap chosen by the JVM**, rather than merely calculating from a documented default value.

## 5. HotSpot Flags to Distinguish

| Flag | What does it control? | Remember |
| --- | --- | --- |
| `-XX:+UseContainerSupport` | Allows JVM to consider container resources when supported | Enabled by default on supported Linux HotSpot |
| `-XX:-UseContainerSupport` | Disables container awareness | Likely to cause wrong heap/CPU sizing in containers |
| `-XX:MaxRAMPercentage=p` | Percentage of memory sizing base used to pick **max Java heap** | **Not** a percentage of total process RSS |
| `-XX:InitialRAMPercentage=p` | Percentage of memory base used to pick **initial heap** | Different from max heap |
| `-XX:MinRAMPercentage=p` | Percentage used for **max heap in small-heap cases** | The name "Min" is misleading |
| `-XX:MaxRAM=...` | Changes the memory basis the JVM uses for heap ergonomics | **Not** the total memory the process is allowed to use |
| `-Xmx...` | Explicitly sets **maximum Java heap size** | Usually takes precedence over percentage-computed heap maximum |
| `-Xms...` | Explicitly sets **initial Java heap size** | Can increase initial footprint |
| `-XX:MaxDirectMemorySize=...` | Limits certain NIO direct buffer allocations | Not a ceiling on all native allocations |
| `-XX:MaxMetaspaceSize=...` | Limits class metadata metaspace | Not a ceiling on all non-heap |
| `-XX:ActiveProcessorCount=n` | Overrides CPU count the JVM uses for decisions like GC thread pools | A **CPU** flag, does not directly set memory limits |

### 5.1. `MaxRAMPercentage`: Percentage of the Memory Sizing Base

Example:

~~~bash
java -XX:MaxRAMPercentage=62.5 -jar app.jar
~~~

With a container memory limit of **1,024 MiB** and HotSpot detecting that limit accurately, `62.5` suggests a max heap around:

~~~text
1024 MiB × 62.5% = 640 MiB
~~~

That is the **expected result before ergonomics/alignment details**, not a guarantee of an exact byte count or a cap on total RAM consumption. Use `-XshowSettings:vm` or `Runtime.maxMemory()` to verify the actual max heap.

**Do not** use `-XX:MaxRAMPercentage=100` just because the container has 1 GiB and assume the process will be safe: **100% of the memory budget allocated to the heap** may leave too little room for thread stacks, metaspace, code cache, native memory, and other overhead.

### 5.2. `MinRAMPercentage` Does Not Set "Minimum Heap"

Even though the name begins with **Min**, `-XX:MinRAMPercentage` is **not** the minimum heap size. It helps the JVM calculate the **maximum heap** in very low-RAM cases (according to Oracle documentation, small heaps around 125 MB).

If you need to control initial heap, use `-Xms` or `InitialRAMPercentage`; do not infer from `MinRAMPercentage`.

In very small containers, verify the result instead of mechanically applying the usual 25% rate.

### 5.3. `-Xmx` and `MaxRAMPercentage` Should Not Be Used as Two Cumulative Limits

~~~bash
java -Xmx640m -XX:MaxRAMPercentage=50 -jar app.jar
~~~

This configuration **does not mean** the Java heap is bounded by both numbers or has an automatic "reserve ceiling". When `-Xmx` is specified explicitly, it controls max heap instead of computing max automatically from `MaxRAMPercentage`.

**Choose one clear policy:**

- **Fixed heap:** `-Xmx640m`, suitable for deployments with fixed memory limits.
- **Proportional heap:** `-XX:MaxRAMPercentage=62.5`, suitable for an image used across multiple memory limits that needs proportional scaling.
- If both initial and maximum are needed, design `-Xms`/`-Xmx` or the corresponding flags clearly, then verify with a real JVM.

### 5.4. `-XX:MaxRAM` Is Not a Whole-Process Limit

Example:

~~~bash
java -XX:MaxRAM=1g -XX:MaxRAMPercentage=50 -jar app.jar
~~~

It adjusts the **RAM basis for heap sizing** in HotSpot. It does not change the cgroup hard limit enforced by the kernel. Likewise, it cannot replace Docker `--memory` or Kubernetes `resources.limits.memory`.

Do not use `MaxRAM` to "bypass" a container's memory limit; the JVM remains constrained by the OS.

## 6. Budgeting Heap: What Else Must Have Room?

A JVM process has more than just the heap. Significant off-heap components include:

| Group | Consumption source | Signals / observation |
| --- | --- | --- |
| **Metaspace** | Class metadata, frameworks, class loaders | `MemoryMXBean` non-heap, `jcmd VM.metaspace` if supported |
| **Code cache/JIT** | JIT-compiled machine code and compiler state | JVM code cache metrics/JFR/NMT |
| **Thread stacks** | Java/native thread stacks | Thread count and stack size; `-Xss` is one factor |
| **Direct buffers** | `ByteBuffer.allocateDirect`, network/NIO | `BufferPoolMXBean`s, direct memory monitoring |
| **GC bookkeeping** | Collector data structures, remembered sets, bitmaps | NMT/GC diagnostics |
| **JNI/native libraries** | `malloc`, native allocators, compression, crypto, database drivers | NMT, OS metrics, and native tools |
| **Mapped memory/file cache** | File mappings, shared libraries, page cache | RSS/cgroup memory usage depending on accounting |
| **Other processes in the same cgroup** | Agents, helper processes if sharing the cgroup | Monitor cgroup-level usage |

The non-heap amount is not fixed: thousands of threads and large direct buffers can require a very different budget from a low-thread/low-I/O service.

### 6.1. Preliminary Budget Model

~~~text
containerLimit
    >= peakJavaHeapCommitted
     + peakJVMNativeAndNonHeap
     + otherCgroupUsage
     + safetyMargin
~~~

This formula is a **budgeting model**, not a byte-exact equality law: containers account for certain page cache/kernel types, memory-mapped pages may be shared, committed heap differs from RSS, and components fluctuate with load.

Example for a **1 GiB** limit:

~~~text
Container memory limit:  1024 MiB
Non-heap/native budget:   256 MiB  (assumed after measurement)
Safety margin:            128 MiB  (assumed)
-----------------------------------------------
Heap budget:              640 MiB
Heap budget percent:      62.5%
~~~

The **256/128 MiB** figures only illustrate the thought process. Do not apply them verbatim to every service. If a service uses large Netty direct buffers, hundreds of threads, or many native libraries, the non-heap budget may need to be much larger.

### 6.2. Why Not Set `-Xms = -Xmx` Out of Habit?

~~~bash
java -Xms640m -Xmx640m -jar app.jar
~~~

This policy fits **some workloads** that need the heap ready immediately and can accept the initial footprint. However, setting initial heap too high can increase committed/physical memory pressure right at startup and limit the application's flexibility when running in small containers.

If the workload does not need the heap permanently at maximum, measure GC and process RSS before deciding to make them equal. **Do not treat initial heap equal to max heap as a mandatory requirement of Docker/Kubernetes.**

## 7. Complete Java 17+ Example: Compute Budget and Inspect Real Configuration

The program has two modes:

- **`demo`**: computes a hypothetical 1 GiB budget with **deterministic** output.
- **`inspect`**: reads information from the running JVM with output **depending on machine/container/JDK**.

Save as **`ContainerMemoryProbe.java`**:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.util.Locale;

public class ContainerMemoryProbe {
    private static final long MIB = 1024L * 1024;

    private static long mib(long bytes) {
        return bytes < 0 ? -1 : bytes / MIB;
    }

    private static void demo() {
        long containerLimitMiB = 1024;
        long estimatedNonHeapMiB = 256;
        long safetyMarginMiB = 128;

        long heapBudgetMiB =
                containerLimitMiB
                - estimatedNonHeapMiB
                - safetyMarginMiB;

        System.out.println("container limit: "
                + containerLimitMiB + " MiB");
        System.out.println("non-heap budget: "
                + estimatedNonHeapMiB + " MiB");
        System.out.println("safety margin: "
                + safetyMarginMiB + " MiB");
        System.out.println("heap budget: "
                + heapBudgetMiB + " MiB");

        System.out.printf(
                Locale.ROOT,
                "heap budget percent: %.1f%%%n",
                100.0 * heapBudgetMiB / containerLimitMiB
        );
    }

    private static void inspect() {
        Runtime runtime = Runtime.getRuntime();
        MemoryMXBean memory =
                ManagementFactory.getMemoryMXBean();

        System.out.println("runtime.maxMemory: "
                + mib(runtime.maxMemory()) + " MiB");
        System.out.println("runtime.totalMemory: "
                + mib(runtime.totalMemory()) + " MiB");
        System.out.println("runtime.freeMemory: "
                + mib(runtime.freeMemory()) + " MiB");
        System.out.println("mxbean.heap.max: "
                + mib(memory.getHeapMemoryUsage().getMax())
                + " MiB");
        System.out.println("mxbean.nonHeap.used: "
                + mib(memory.getNonHeapMemoryUsage().getUsed())
                + " MiB");
        System.out.println("availableProcessors: "
                + runtime.availableProcessors());
    }

    public static void main(String[] args) {
        String mode = args.length == 0 ? "demo" : args[0];

        if ("demo".equals(mode)) {
            demo();
        } else if ("inspect".equals(mode)) {
            inspect();
        } else {
            throw new IllegalArgumentException(
                    "Use demo or inspect"
            );
        }
    }
}
~~~

Compile:

~~~bash
javac ContainerMemoryProbe.java
~~~

Run the illustrative calculation:

~~~bash
java ContainerMemoryProbe demo
~~~

**Exact stdout of `demo` mode, verified on JDK:**

~~~text
container limit: 1024 MiB
non-heap budget: 256 MiB
safety margin: 128 MiB
heap budget: 640 MiB
heap budget percent: 62.5%
~~~

This is a **hardcoded budget model for learning**, without the capability to automatically read Docker/Kubernetes limits. It helps understand heap selection logic **after** you have verified the actual memory limit and non-heap consumption.

Run JVM inspection mode:

~~~bash
java ContainerMemoryProbe inspect
~~~

You will receive labels `runtime.maxMemory`, `runtime.totalMemory`, `runtime.freeMemory`, `mxbean.heap.max`, `mxbean.nonHeap.used`, and `availableProcessors`. Values **vary across runtimes**, so this lesson **does not fabricate a fixed stdout** for `inspect` mode.

### Reading Information Correctly from Java

| API | Used to read | Must not be mistaken for |
| --- | --- | --- |
| `Runtime.maxMemory()` | Max Java heap according to the current JVM | Container memory limit |
| `Runtime.totalMemory()` | Heap currently allocated/committed by the JVM per Runtime API | Total host/container RAM |
| `Runtime.freeMemory()` | Free heap space **within currently allocated heap** | Free RAM in the container |
| `MemoryMXBean.getHeapMemoryUsage().getMax()` | Heap limit reported via MXBean | Max RSS of the process |
| `getNonHeapMemoryUsage().getUsed()` | Non-heap memory **managed by the JVM and reported by MXBean** | Total of all native `malloc`/JNI/cgroup usage |
| `Runtime.availableProcessors()` | Number of CPUs observed by the JVM | RAM capacity or container memory limit |

Some pools have `MemoryUsage.getMax() == -1` when no ceiling is defined. That is not a real `-1 MiB`; the program's `mib` helper returns `-1` as a sentinel and does not treat it as a resource limit.

Using `MemoryMXBean` alone to deduce the **entire JVM non-heap budget** is insufficient. To get a complete memory picture, combine OS/cgroup, NMT, direct buffers, thread stacks, and empirical data.

## 8. Seeing How HotSpot Detects the Container

### 8.1. Checking Launcher Settings

In a Linux container using a supported JDK:

~~~bash
java -XshowSettings:system -version
java -XshowSettings:vm -version
~~~

- `-XshowSettings:system` displays system/container information on supported runtimes.
- `-XshowSettings:vm` shows VM settings, especially the **Max. Heap Size** chosen by the JVM.

Output formatting may vary across JDK versions. If the runtime does not detect the container, system information may be missing or show the wrong cgroup limit; combine logs with cgroup checks from Linux.

### 8.2. Container Detection Logs

~~~bash
java -Xlog:os+container=debug -version
~~~

If more detail is needed for diagnostics:

~~~bash
java -Xlog:os+container=trace -version
~~~

Output can mention cgroup version, memory limit, CPU quota, and detection steps. **Do not rely on a single log string as a universal check across all JDKs** because message structures change across implementations/versions.

Trace-level logging should be used **temporarily during investigation**, not as a default production configuration.

### 8.3. Viewing Selected JVM Flags

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

In the list, look for:

~~~text
UseContainerSupport
MaxRAMPercentage
InitialRAMPercentage
MinRAMPercentage
MaxRAM
InitialHeapSize
MaxHeapSize
ActiveProcessorCount
~~~

Flags are shown with their current values and setup origins depending on the JDK. Do not confuse the **default `MaxRAMPercentage` flag value** with the **actual max heap** when `-Xmx` is set.

On a system with `jcmd`, you can inspect a running JVM:

~~~bash
jcmd 1 VM.flags
jcmd 1 GC.heap_info
~~~

Here `1` is only an example PID **if the JVM actually runs as PID 1 in the container**; do not assume that PID is always right. A JVM in Docker is often PID 1 when there is no init wrapper, whereas with Kubernetes or launcher/wrapper scripts the PID may differ.

## 9. Testing in Docker with a Specific Memory Limit

Example on a machine with Docker and an **Eclipse Temurin JDK 21** image:

~~~bash
docker run --rm --memory=1g eclipse-temurin:21-jdk java -XshowSettings:system -XshowSettings:vm -version
~~~

**Qualitative expectation** on a Linux host + supported container runtime:

- The JVM should observe a memory hard limit around **1 GiB** instead of all host RAM.
- VM settings print the **selected max heap**, usually smaller than 1 GiB because the JVM must budget for non-heap.
- Do not copy a specific max heap value from one machine to every other machine without checking.

Try setting max heap by percentage:

~~~bash
docker run --rm --memory=1g eclipse-temurin:21-jdk java -XX:MaxRAMPercentage=62.5 -XshowSettings:vm -version
~~~

If the memory sizing base is detected as 1 GiB, expected max heap is **around 640 MiB**, possibly with slight differences due to heap alignment/ergonomics.

Compare with fixed `-Xmx`:

~~~bash
docker run --rm --memory=1g eclipse-temurin:21-jdk java -Xmx640m -XshowSettings:vm -version
~~~

Both commands can produce **roughly equivalent heap sizes** at a 1 GiB memory limit. However, if the deployment increases the container limit to 2 GiB, the **percentage** policy can scale max heap with the limit, whereas the **fixed `-Xmx640m`** policy remains at 640 MiB.

### Do Not Use Disabling Container Awareness as a Production Example

~~~bash
docker run --rm --memory=1g eclipse-temurin:21-jdk java -XX:-UseContainerSupport -XshowSettings:vm -version
~~~

The command above is only **appropriate for investigating the difference** between host-based and container-based sizing. On a high-RAM host, the JVM may pick a default heap exceeding the container budget if cgroups are ignored. **Do not use it as a startup flag for real applications.**

### Limitations of the Experiment

The `java -version` commands do not generate real memory workloads. They only prove **what settings the JVM calculated at startup**, not that the container under heavy load will avoid an OOM kill. Production testing requires workload, native memory, thread count, GC, and metrics matching the real application.

## 10. Kubernetes: Request Does Not Equal Limit

An illustrative manifest:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: container-memory-probe
spec:
  restartPolicy: Never
  containers:
    - name: java
      image: eclipse-temurin:21-jdk
      command:
        - java
        - -XshowSettings:system
        - -XshowSettings:vm
        - -version
      resources:
        requests:
          memory: "512Mi"
        limits:
          memory: "1Gi"
~~~

**Explanation:**

- `requests.memory: "512Mi"` is the resource amount used for the **scheduler** and scheduling/QoS management.
- `limits.memory: "1Gi"` is the **hard memory limit** enforced by cgroups/kernel (according to runtime policy).
- The JVM should observe a container limit corresponding to **1 GiB** if supported by the container runtime/JDK, **not treat 512Mi as the hard limit** just because it is the request.
- This manifest only runs a command to print settings and exit; it is not an HTTP-serving deployment. To measure a real Java service, use the corresponding image/JAR and resources block.
- If `limits.memory` is omitted, the container may have no dedicated hard limit or receive a default via `LimitRange`/admission policies. Do not assume the limit equals the request.

Kubernetes enforces memory limits via **reactive OOM killing**: the kernel may terminate the container when memory comes under pressure; it is not an allocator check that blocks every single allocation crossing a byte threshold.

### MiB and MB Are Easily Confused

- **1 GiB** = 1024 MiB = 1,073,741,824 bytes.
- **1 GB** = 1000 MB = 1,000,000,000 bytes.
- In Kubernetes, `Mi` and `Gi` are binary units; `M` and `G` are decimal units.
- In Java calculations using `1024 * 1024`, label them **MiB**, not generic MB.

Confusing `1G` and `1Gi` can miscalculate the safety margin. With tight limits, read the **actual byte value** from cgroups or the Kubernetes API rather than guessing labels intuitively.

## 11. Handling Unlimited Cgroups or Parent-Level Limits

Not every container has `memory.max` set to a small number.

Scenarios:

1. Container has no hard limit → `memory.max` in its cgroup may be `max`.
2. Container runs inside a parent cgroup with a lower limit → the effective budget may face **constraints from the parent**.
3. Cgroup has high accounted memory due to page cache/file-backed pages → a large `memory.current` does not necessarily correspond entirely to the JVM's private RSS.
4. Node has memory pressure or a specific swap policy → the application can experience pressure even if the heap is not full.
5. Container runs multiple processes in the same cgroup → total accounting covers multiple components, not just one `java` process.

**Conclusion:** there is no universal rule "`memory.max` minus `memory.current` = RAM guaranteed still allocatable by the JVM" in every situation. Reclaimable cache, parent limits, swap policy, file-backed mappings, overcommit, and system state all complicate the picture.

Use cgroup files to understand **the path of the limit**, JVM settings to understand the **selected heap**, OS metrics to understand **usage**, and real tests to evaluate **headroom**.

## 12. OOMKilled Differs from Java's `OutOfMemoryError`

Two situations that are often conflated:

| Situation | Who detects / decides? | Common symptoms |
| --- | --- | --- |
| **Java heap OOME** | JVM cannot allocate an object in the heap | `java.lang.OutOfMemoryError: Java heap space` |
| **Metaspace OOME** | JVM cannot satisfy a class metadata allocation | `java.lang.OutOfMemoryError: Metaspace` |
| **Direct buffer OOME** | Runtime/library cannot allocate an NIO direct buffer per limits/rules | `OutOfMemoryError: Cannot reserve ... direct buffer memory` (message varies by JDK) |
| **Native allocation OOME** | JVM/native allocator cannot obtain memory | Native OOME or JVM fatal error may appear |
| **Container OOM kill** | Linux kernel/cgroup OOM machinery | Kubernetes `reason: OOMKilled`, exit 137 commonly seen |

**Not every exit code 137 proves OOMKilled**, as 137 also corresponds to receiving `SIGKILL` for other reasons. Check pod termination reason, container events/cgroup counters, and node conditions.

### Case A — Low `-Xmx`, Container Still Has Headroom

If `-Xmx=256m` and the application needs to retain 400 MiB of Java objects, the JVM can throw **Java heap space** even though the cgroup limit is 1 GiB and native memory remains available. Increasing heap may help, but you must determine whether the live objects are legitimate or a leak.

### Case B — Heap Is Appropriate, Native Memory Spikes

If `-Xmx=640m`, and a library creates large direct buffers and many threads, total cgroup usage can exceed 1 GiB. The container gets **OOMKilled** without a Java heap OOME. Lowering `-Xmx` or controlling native/direct/thread footprint may be more effective than raising the heap.

### Case C — JVM Fails to Recognize cgroup v2 Properly

On a JDK without full cgroup v2 support, the JVM can see host memory instead of the container limit, causing overly large ergonomic heap sizing. The preferred solution is to **upgrade the runtime to a supported version**, or configure an explicit `-Xmx` as a necessary administrative measure, rather than relying on container awareness flags of an overly old JDK.

## 13. Tools to Observe Off-Heap Memory

### 13.1. Native Memory Tracking (NMT)

To investigate JVM-managed memory at the native level, start with:

~~~bash
java -XX:NativeMemoryTracking=summary -Xmx640m -jar app.jar
~~~

While the process is running:

~~~bash
jcmd 1 VM.native_memory summary
~~~

Use the actual PID instead of `1` if the JVM is not running as PID 1. NMT adds overhead and **does not cover every allocation from third-party native libraries**. It helps categorize memory managed by HotSpot such as heap, class, thread, code, GC, compiler, internal, etc.

### 13.2. Direct Buffer Pools

In code or JMX, `ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)` can provide information about buffer pools such as `direct` or `mapped` when supported by the runtime. However, these numbers do not necessarily cover every type of native allocation or libraries allocating outside standard NIO paths.

Limiting `-XX:MaxDirectMemorySize` can be useful for NIO direct buffers, **not** as a second `-Xmx` for all native memory.

### 13.3. OS/Kubernetes Metrics

Use appropriate tools:

~~~bash
kubectl describe pod container-memory-probe
kubectl top pod container-memory-probe
~~~

The manifest in section 10 is a short-lived pod: `kubectl top` may **have no data** after the pod finishes. For real applications, use a running pod/service to collect consecutive samples.

Also cross-reference:

- Cgroup `memory.current`, `memory.events`.
- Process RSS/PSS when analyzing resident memory.
- Cache/reclaimable memory and node memory pressure.
- Container restart count/OOMKilled reason.
- Heap used/committed/max from the JVM.
- Native memory breakdown and thread/direct buffer counts.

**Do not mix metrics** like `container_memory_working_set_bytes`, RSS, and `Runtime.totalMemory()` into one quantity without understanding how they are calculated. Each source covers a different set of memory.

## 14. Rules for Choosing `-Xmx`/Percentage Based on Workload

Choose a budget **before** deciding on flags.

### Step 1 — Confirm the Hard Limit

- In Docker: inspect `--memory`/container inspect and cgroup.
- In Kubernetes: inspect `resources.limits.memory` **after** all admission/default policies have been applied.
- Confirm cgroup v1/v2 and whether the JDK detects it.
- If no explicit limit exists, do not treat memory request as a limit.

### Step 2 — Measure Non-Heap/Native Under Representative Load

Measure at least:

- Thread count/stack footprint.
- Metaspace/class loading.
- Direct buffers, Netty/IO/native allocations.
- Code cache, GC, compiler.
- NMT breakdown and process/container usage.
- Peak usage at startup, warm-up, traffic spikes, and shutdown.

Do not measure only while idle.

### Step 3 — Choose Margin and Heap Budget

Illustrative formula:

~~~text
heapBudget = memoryLimit - measuredNonHeapPeak - otherUsage - safetyMargin
~~~

If the result is non-positive, **the deployment lacks sufficient budget** for this configuration; reduce load/footprint, constrain threads/direct buffers/caches, or raise the memory limit instead of forcing a heap setting.

The margin has no single universal percentage that works for every service. An application with minimal native memory can use a higher heap percentage; an application heavy on direct buffers may require a significantly lower percentage.

### Step 4 — Choose Operational Strategy

**Fixed heap:**

~~~bash
java -Xmx640m -jar app.jar
~~~

**Proportional heap:**

~~~bash
java -XX:MaxRAMPercentage=62.5 -jar app.jar
~~~

**Verification:**

~~~bash
java -XshowSettings:vm -XX:MaxRAMPercentage=62.5 -version
~~~

Both approaches require checking **RSS/GC/latency/OOM** after running the real workload. Do not force the JVM to use 640 MiB if the service itself requires 700 MiB of live objects; address the memory requirement or the application first.

## 15. Notes When Changing a Container's Memory Limit

A cgroup limit can be reconfigured by the orchestrator/kernel, but **max heap calculated by the JVM at startup** usually does not automatically resize with every runtime limit change.

Therefore:

- Raising a container limit from 1 GiB to 2 GiB **does not guarantee** `Runtime.maxMemory()` automatically doubles in a running JVM.
- Lowering the limit below the memory the process is currently using can cause pressure/OOM kill before the JVM can adjust.
- When changing the memory limit significantly, it is usually best to **restart/redeploy the JVM** and verify heap sizing/cgroup detection from the start.
- Similarly, a deployment with an explicit `-Xmx640m` flag **will not automatically raise its heap** just because the node has more RAM.

Do not rely on cgroup hot-resizing as a substitute for controlled resource requests/limits and capacity planning.

## 16. CPU Limits Indirectly Relate to Memory

Although this lesson focuses on memory, container CPU limits also affect JVM ergonomics and GC operation:

- `Runtime.availableProcessors()` may reflect the CPU count/quota perceived by the JVM.
- The number of GC workers, JIT/compiler threads, and thread pools is directly or indirectly influenced by CPU count.
- CPU throttling can slow down GC or application processing, increasing queues/retention and creating memory pressure.
- `-XX:ActiveProcessorCount=n` changes the CPU count the JVM uses for those decisions; it **does not change the memory hard limit**.

Do not read `availableProcessors()` and infer RAM; **CPU quota and memory limit are two separate cgroup sources**. Increasing the heap to reduce GC while overlooking a very tight CPU quota means GC may still fail to keep up with the workload.

## 17. Verification Matrix for CI/Staging

| Scenario | Configuration | What to verify |
| --- | --- | --- |
| 1 GiB container limit | No `-Xmx` set | JVM detects container limit; max heap is computed reasonably |
| 1 GiB container limit | `MaxRAMPercentage=62.5` | Max heap around 640 MiB, still sufficient non-heap headroom |
| 1 GiB container limit | `-Xmx640m` | Max heap fixed despite different percentage |
| 2 GiB container limit | `MaxRAMPercentage=62.5` | Max heap can scale with the new memory base |
| 2 GiB container limit | `-Xmx640m` | Max heap remains 640 MiB |
| Kubernetes request 512Mi / limit 1Gi | Container awareness enabled | Does not treat 512Mi request as hard limit |
| cgroup v2 | JDK 17/21+ | `memory.max` properly recognized by JVM |
| No hard limit set | cgroup `max` or parent limit | Does not invent an imaginary "limit" |
| High native/direct buffer usage | Peak load test | No OOMKilled when heap stays below `-Xmx` |
| High thread count | Peak load test | Thread stacks fit within non-heap headroom |

## 18. Common Misconceptions

1. **"Host has 64 GiB RAM so the container can use 64 GiB."**  
   False when a cgroup limit exists. Always check the effective container limit.
2. **"Setting `-Xmx640m` means the container uses at most 640 MiB RAM."**  
   False. `-Xmx` limits Java heap, not native memory, metaspace, stacks, or page cache.
3. **"Kubernetes `requests.memory` is the JVM's hard limit."**  
   False. `requests` is for scheduling; `limits.memory` is the enforced hard cap.
4. **"`MinRAMPercentage` sets the minimum heap size."**  
   False. It configures max heap for small-heap situations (~125 MB).
5. **"Setting `MaxRAMPercentage=100` uses 100% of the container safely."**  
   False. Leaving zero margin for native memory and overhead risks OOMKilled.
6. **"`Runtime.freeMemory()` shows how much RAM is left in the container."**  
   False. It is free space within the currently allocated/committed heap.
7. **"`MemoryMXBean.getNonHeapMemoryUsage()` covers all native memory."**  
   False. Native library `malloc`, JNI, and kernel/page cache can lie outside it.
8. **"Java 10 automatically handles every modern cgroup v2 environment."**  
   False. Cgroup v2 support came in later JDKs/backports; verify the deployed runtime.
9. **"Exit code 137 always guarantees it was OOMKilled."**  
   False. 137 indicates `SIGKILL`, which can come from other causes; verify pod/kernel events.
10. **"Whenever there is an OOM problem, just raise `-Xmx`."**  
    False. If the container was OOMKilled due to native memory, raising `-Xmx` makes things worse.

## 19. Self-Check Questions and Answers

### Question 1 — Distinguishing Values

**Prompt:** A node has 64 GiB RAM, Pod request is 512Mi, Pod limit is 1Gi, and `-Xmx640m` is set. Which number is the Java heap upper bound?

**Answer:** **`640 MiB`** (`-Xmx640m`). 64 GiB is host RAM, 512Mi is the Kubernetes scheduling request, and 1Gi is the container memory limit.

### Question 2 — Budgeting

**Prompt:** Container limit is 1024 MiB, measured non-heap peak is 256 MiB, and safety margin is 128 MiB. What is the remaining heap budget?

**Answer:** **640 MiB**, i.e. **62.5%**. That is a design budget, not a mandatory value for every JVM.

### Question 3 — Request and Limit

**Prompt:** Kubernetes request is 512Mi, limit is 1Gi. Is the request a hard memory limit?

**Answer:** **No.** The 1Gi limit is the hard cap enforced by the kernel/cgroup according to policy.

### Question 4 — `MinRAMPercentage`

**Prompt:** Does `-XX:MinRAMPercentage=50` set initial heap to at least 50% of RAM?

**Answer:** No. This flag controls **max heap calculation for small heaps**, not initial minimum heap.

### Question 5 — `Runtime.maxMemory`

**Prompt:** `Runtime.maxMemory()` prints roughly 640 MiB. Can you conclude the container only has a 640 MiB hard limit?

**Answer:** **No.** This is the max **Java heap**. The container hard limit could be 1 GiB or another value.

### Question 6 — OOMKilled

**Prompt:** Heap used is around 400 MiB, `-Xmx=640m`, container limit is 1Gi, and the pod is `OOMKilled`. What should you check?

**Answer:** Cgroup memory usage/events, RSS, direct buffers, thread stacks, metaspace, native libraries, page cache, and other processes in the cgroup. **Do not** blindly increase `-Xmx`.

### Question 7 — cgroup v2

**Prompt:** `memory.max` reads `max`. Does that mean 0 bytes or unconditional infinity?

**Answer:** Not 0 bytes. It indicates **no hard limit is set at that cgroup level**; limits may still apply from a parent, the host, or other factors.

### Question 8 — Changing Limit While JVM Is Running

**Prompt:** A pod/container limit is raised from 1Gi to 2Gi. Is `Runtime.maxMemory()` guaranteed to double automatically?

**Answer:** **No.** Max heap sized at JVM startup typically does not change automatically with dynamic limit updates; redesign/restart and re-measure.

### Question 9 — Testing JVM Detection

**Prompt:** Which command checks container detection and max heap without writing an application?

**Answer:** Use `java -XshowSettings:system -XshowSettings:vm -version`, or `java -Xlog:os+container=debug -version` on a supported JDK/Linux.

### Question 10 — Heap Percentage

**Prompt:** Does `MaxRAMPercentage=90` mean the container cannot use more than 90% of the memory limit?

**Answer:** No. It only affects the maximum size of the **Java heap**; the whole process has many non-heap/native components and the cgroup accounts for other related memory as well.

## 20. Pre-Deployment Configuration Decision Checklist

- [ ] Confirmed **cgroup v1/v2**, OS/kernel, JDK vendor/update, and container support capability.
- [ ] Read the actual **memory hard limit**, without confusing it with host RAM/request.
- [ ] Checked `-XshowSettings:system` and `-XshowSettings:vm` outputs or corresponding logs.
- [ ] Explicitly chosen a **fixed `-Xmx`** or **proportional `MaxRAMPercentage`** policy.
- [ ] Budgeted for **native/non-heap, thread stacks, direct buffers, GC, page cache, and margin**.
- [ ] Checked initial heap and `-Xms` needs without forcing initial=max before measuring.
- [ ] Monitored `Runtime.maxMemory` and actual heap usage in a real environment.
- [ ] Compared **RSS, cgroup `memory.current`/`events`, Kubernetes `OOMKilled`**, not just Java heap.
- [ ] Tested under peak load, high thread counts, traffic spikes, and GC pressure.
- [ ] Considered CPU quota/throttling affecting GC and thread pools.
- [ ] Defined a policy for raising memory limits and **restarting/redeploying the JVM**.
- [ ] Saved JDK flags, memory limits, and baseline metrics alongside the release configuration.

## 21. Quick Takeaways and Official References

- Since **Java 10**, HotSpot has better container memory/CPU detection; `UseContainerSupport` remains an important capability in modern JDKs.
- **Container memory limit ≠ Java max heap.** The JVM needs memory for metaspace, thread stacks, direct buffers, JIT/code cache, GC, and native libraries.
- **`MaxRAMPercentage`** calculates max heap from the memory sizing base. **`MinRAMPercentage`** is for small-heap maximum, not minimum heap.
- **`-Xmx`** sets explicit max heap; **`MaxRAM`** only sets the memory sizing base and does not replace OS hard limits.
- **Kubernetes `requests.memory`** serves scheduling; **`limits.memory`** enforces the hard memory constraint.
- **cgroup v2 `memory.max`** is the hard limit or `max`; **`memory.current`** is not identical to Java heap used.
- JVM and cgroups must be compatible; original JDK 10 should not be assumed to have full **cgroup v2** detection.
- Use **`-Xlog:os+container`**, **`-XshowSettings:system`**, **`-XshowSettings:vm`**, `Runtime.maxMemory`, and OS/cgroup metrics for verification.
- **`OOMKilled`** is not synonymous with `java.lang.OutOfMemoryError`. Look for the root cause in **total process/cgroup memory**, not just the heap.
- An appropriate heap ratio must come from **real measured workloads** plus **headroom**; there is no single exact percentage for every application.

Official sources that remain applicable:

1. [Oracle Java SE 17 — java launcher: UseContainerSupport and RAM percentage flags](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html).
2. [Oracle Java SE 25 — java launcher: Linux container detection, MaxRAMPercentage, MaxRAM](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).
3. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).
4. [Kubernetes — About cgroup v2, Java runtime support requirements](https://kubernetes.io/docs/concepts/architecture/cgroups/).
5. [Kubernetes — Assign Memory Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/).
6. [Linux kernel — cgroup v2: memory controller](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html).
7. [OpenJDK — JDK-8230305: Cgroups v2 container awareness](https://bugs.openjdk.org/browse/JDK-8230305).
8. [Oracle JDK 25 — Diagnostic Tools and Native Memory Tracking](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html).

**Conclusion:** To choose the right JVM configuration in a container, first verify **the actual hard memory limit and whether the JVM detects it properly**. Next, budget **Java heap + native/non-heap + reserve**, consistently select `-Xmx` or `MaxRAMPercentage`, then measure cgroup usage/RSS and GC under realistic load. This avoids both sizing the heap too large (leading to **OOMKilled**) and sizing the heap too small (causing **Java heap `OutOfMemoryError`** and GC overhead).