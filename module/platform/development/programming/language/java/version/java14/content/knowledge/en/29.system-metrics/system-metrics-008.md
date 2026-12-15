# Impact of Container Resource Limits on JVM System Metrics

## 1. Objective and Context

When Java runs inside **Docker, Kubernetes, or a Linux container**, CPU and RAM figures visible from the **host** are not necessarily the resources the **JVM process** is permitted to use. Linux can constrain containers via **cgroups**, CPU affinity/cpuset, and container runtime settings. Modern HotSpot JVMs include **container awareness** to account for these limits when sizing the Java heap, available processor count, GC workers, and other automatic heuristics.

This lesson belongs to the parent topic **System Metrics**, focusing on the **impact of container resource limits** on observable metrics and behavior rather than merely being a tutorial on running a container.

After this lesson, you will be able to:

1. Distinguish **host CPU/RAM**, **container request/limit**, **cgroup quota/usage**, and **JVM metrics**.
2. Understand what `Runtime.availableProcessors()`, `Runtime.maxMemory()`, and `MemoryMXBean` mean under CPU/memory limits.
3. Explain the purpose of `-XX:+UseContainerSupport`, `-XX:ActiveProcessorCount`, `-Xmx`, and `-XX:MaxRAMPercentage`.
4. Read cgroups v2 metrics such as `cpu.max`, `cpu.stat`, `memory.max`, `memory.current`, and `memory.events`.
5. Distinguish **CPU throttling**, **Java heap OutOfMemoryError**, **native memory pressure**, and **Linux/cgroup OOMKilled**.
6. Compile and run a **standalone Java 17+** program printing CPU/heap/cgroup metrics, with a self-check mode producing deterministic stdout.
7. Design an observation plan using Docker/Kubernetes, `-XshowSettings:system`, `-Xlog:os+container=trace`, and Native Memory Tracking without over-concluding from a single source.

**Current knowledge:** HotSpot already had container awareness prior to Java 14; **cgroups v2** support was completed in newer releases (per Kubernetes documentation, OpenJDK/HotSpot from JDK 15 onward, along with corresponding backports). This lesson uses **JDK 17 or newer with current patches**, without conflating initial Java 14 with modern JDKs and without recommending legacy CPU-shares mechanisms.

## 2. Three Resource Layers to Separate

Suppose a Linux host has **32 logical CPUs and 64 GiB RAM**. A JVM on that host runs in a container with a **2-core CPU limit and 1 GiB memory limit**.

```text
Host (32 logical CPUs, 64 GiB RAM)
              |
              v
 Container runtime / cgroups
    CPU quota: equivalent to 2 cores
    Memory hard limit: 1 GiB
              |
              v
       Java HotSpot JVM
       /               \
availableProcessors()  max Java heap (Xmx/ergonomics)
       |                |
GC/ForkJoin/executors  heap + metaspace + native memory
       |                |
       v                v
throughput / latency   GC / memory pressure / OOM
```

The numbers above are a **configuration example**, not measured output. `Runtime.availableProcessors()` may reflect quota/cpuset and JVM flags; it does not necessarily equal host CPU count and cannot represent a fractional quota as a floating-point number.

| Layer | Meaning | Common Sources |
| --- | --- | --- |
| **Host** | Total physical or VM CPU/RAM | OS inventory, host monitoring |
| **Container/cgroup** | Resource limits and usage for the process group | Docker/Kubernetes, Linux cgroups |
| **JVM** | CPU count/heap sizing/GC perceived by the JVM | `Runtime`, `MemoryMXBean`, JVM flags |
| **Application** | Actual throughput, latency, errors, and timeouts | Business metrics, tracing, load generator |

**Do not treat two metrics with the same unit as measuring the same thing.** `memory.max` is the cgroup memory hard limit; `Runtime.maxMemory()` is the **Java heap** limit; `memory.current` is cgroup usage; `heap used` is JVM data. They can differ completely without anything being broken.

## 3. Linux cgroups v1 and v2

Linux **control groups (cgroups)** organize and govern resources for groups of tasks/processes. Modern Linux systems typically use **cgroups v2**, though some machines still run **v1**. Files and paths differ between the two versions. Do not write applications that read only a v1 file and conclude the JVM is unconstrained when deployed on v2.

Common files **inside a cgroup v2 exposed to a container**:

| File | How to Read | Inference to Avoid |
| --- | --- | --- |
| `cpu.max` | Two values: quota and period, or `max` quota | Not the "allowed thread count" |
| `cpu.stat` | CPU usage and throttling statistics | Cumulative counters, not request latency |
| `cpu.weight` | Relative weight during CPU contention | Not a hard limit |
| `cpuset.cpus.effective` | Set of CPUs available under cpuset | Not % CPU usage |
| `memory.max` | Hard memory limit in bytes, or `max` | Not max Java heap |
| `memory.current` | Memory currently used by cgroup/descendants | Not Java heap alone |
| `memory.high` | Pressure/reclaim/throttling threshold | Not synonymous with `memory.max` |
| `memory.events` | Counters `high`, `max`, `oom`, `oom_kill` | Need deltas over time |
| `memory.swap.max` | Separate swap limit under cgroups v2 | Does not apply identically across all kernels |
| `pids.max` | Limit on tasks/processes/threads | Can prevent the JVM from creating threads |

Example `cpu.max`:

```text
150000 100000
```

This means at most **150,000 microseconds of CPU time per 100,000-microsecond period** under quota enforcement: an average of about **1.5 CPUs**. This is **CPU bandwidth**, not "1.5 physical CPUs", and does not guarantee application threads will never be delayed.

If the file contains:

```text
max 100000
```

then **at this cgroup**, there is no hard CPU quota. Parent cgroups, cpusets/affinity, VMs, or host policies can still constrain resources.

Example `memory.max`:

```text
536870912
```

This value equals **512 MiB**, not 512 decimal MB. A value of `max` means no finite memory limit at that file; it **does not** guarantee infinite system memory.

**Do not write directly to cgroup files in production just to experiment.** Adjust limits through Docker/Kubernetes/authorized admin APIs. Read metrics from the **process's actual cgroup** and account for parent cgroups; never assume `/sys/fs/cgroup` is always the exact mount path on every host/container.

## 4. CPU Requests and CPU Limits in Kubernetes

In a Kubernetes container, for example:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
  limits:
    cpu: "1"
    memory: "512Mi"
```

This is a **fragment of a container spec**, not a complete Pod manifest.

- `requests.cpu=250m`: requests 0.25 CPU for scheduling and relative sharing; **not a hard CPU cap**.
- `limits.cpu=1`: typically enforced via CPU quota to cap the CPU budget, potentially causing **throttling** if the workload exhausts its quota in a period.
- `requests.memory=256Mi`: used by the scheduler for Pod placement; **does not automatically set Java heap to 256 MiB**.
- `limits.memory=512Mi`: typically enforced by the kernel as a **memory cgroup hard limit**; if exceeded and unreclaimable, the container may be OOMKilled.
- Effective values may come from defaults or namespace policies; inspect the **applied Pod spec**, not only source YAML.

**CPU limits differ from runnable thread counts.** A Pod limited to 1 CPU can still spawn dozens of Java threads, though total CPU time will be constrained. CPU limits do not block thread creation; `pids.max` is a separate mechanism that can restrict task/thread creation.

**An important historical distinction:** JDK 19 HotSpot stopped using **CPU shares** to compute active processor count by default, because shares are relative weights rather than quotas. Older JDKs or certain backports/vendors behave differently. Do not recommend flags restoring deprecated shares behavior as modern advice; verify the current JDK and actual CPU values.

## 5. How Does the HotSpot JVM Detect Containers?

On supported Linux builds of HotSpot, the option:

```text
-XX:+UseContainerSupport
```

is normally **enabled by default**. The JVM uses container/OS data to choose ergonomic defaults such as active processor count and memory used for heap sizing. Under proper conditions, a JVM in a small Pod will not treat the entire host's RAM/CPU as its own budget.

The reverse flag:

```text
-XX:-UseContainerSupport
```

**does not remove kernel limits.** It merely disables HotSpot's use of container data for those sizing decisions. As a result, the JVM may size heap/threads based on host values or unsuitable data, increasing the risk of throttling or OOMKilled.

**Disabling UseContainerSupport in production is not recommended** just to make the JVM see "more CPU/RAM". If numbers look unexpected, check JDK vendor/build/patch, cgroups v1/v2, namespaces, container config, JVM options, and logs.

### Current Inspection Tools

On a compatible JVM:

```bash
java -XshowSettings:system -version
```

`-XshowSettings:system` is a Java launcher option that prints system/container information seen by the JVM on Linux when supported by the platform. Output can vary across JDK builds; do not hardcode a single format.

For deeper investigation:

```bash
java -Xlog:os+container=trace -version
```

`trace` is very verbose; do not leave it enabled unbounded in production without log-volume limits. Not seeing container metrics **does not prove the container lacks cgroup limits**: it could stem from cgroup mounts, runtime permissions, older/unpatched JDKs, or lack of support on the current OS.

**Portability boundary:** These `-XX` flags are HotSpot-specific; other JVM implementations may offer different options or semantics. Oracle documents container awareness for **Linux**; do not extrapolate Linux documentation to identical behavior on macOS/Windows hosts.

## 6. Runtime.availableProcessors(): How Should It Be Understood?

Standard API:

```java
int cpuCount = Runtime.getRuntime().availableProcessors();
```

The value is the number of processors the **JVM considers available to itself**, always ≥1. Per the Java API, this number **can change during a single JVM run**; never treat it as a fixed host core count.

Effects:

- The JVM may use the CPU count for **GC worker sizing**, JIT/parallel task defaults, and thread concurrency heuristics.
- Application libraries may read the CPU count to size executors or `ForkJoinPool`.
- A **1.5-core** CPU quota is CPU bandwidth, whereas `availableProcessors()` returns an **int**, not an exact 1.5.
- Processor count says nothing about **% CPU load**, throttling, instantaneous CPU usage, or I/O wait time.
- A small CPU count does not mean the application can only create that many Java threads.

### Overriding with ActiveProcessorCount

On HotSpot, you can use:

```text
-XX:ActiveProcessorCount=2
```

According to Oracle, this option **overrides the CPU count** the JVM uses in sizing decisions like GC/ForkJoin, even when `UseContainerSupport` is disabled. It can help when automatic detection is unsuitable, or in benchmarks needing controlled perceived CPU count.

**It does not grant the container extra CPU quota.** If the container has only a 0.5-CPU budget, setting `ActiveProcessorCount=8` merely creates the illusion of more processors at the runtime-sizing layer without loosening kernel limits. Too many GC/application threads can worsen contention or throttling.

Do not treat this flag as a default fix for performance problems. Measure throughput, latency, and throttling after changing it; good sizing also depends on whether the workload is CPU-bound or I/O-bound.

## 7. Container RAM Limits and Java Heap Are Two Different Things

Commonly inspected APIs/flags:

| Metric/Flag | Correct Scope |
| --- | --- |
| `Runtime.maxMemory()` | Max **Java heap** the JVM will attempt to use |
| `Runtime.totalMemory()` | Heap memory currently allocated/committed per API |
| `Runtime.freeMemory()` | Free portion within currently allocated heap per API |
| `MemoryMXBean.getHeapMemoryUsage()` | Heap used/committed/max |
| `MemoryMXBean.getNonHeapMemoryUsage()` | **JVM-managed non-heap** regions |
| `-Xmx256m` | Max Java heap roughly 256 MiB |
| `-Xms64m` | Initial Java heap roughly 64 MiB |
| `-XX:MaxRAMPercentage=60` | Guides max heap as % of RAM the JVM uses for ergonomics |
| `memory.max` (cgroups v2) | Hard memory limit of the **cgroup**, not Java heap alone |
| `memory.current` (cgroups v2) | Memory currently accounted to the **cgroup and descendants** |

If the **container memory limit is 512 MiB** and you set **`-Xmx256m`**, that does not guarantee "256 MiB of free RAM". Total memory is also affected by:

- JVM metaspace, class metadata, and code cache.
- Java/native thread stacks.
- GC metadata, JIT/compiler memory.
- Direct byte buffers, JNI, and native libraries.
- Memory-mapped files and shared libraries.
- Page cache, kernel accounting, and other processes in the same cgroup.

`-Xmx` **caps only the heap**, not total RSS or cgroup usage. Heap used does not equal RSS; `memory.current` also does not equal heap used.

### MaxRAMPercentage Does Not Cap Total RAM

If running:

```text
-XX:MaxRAMPercentage=60
```

the JVM uses a percentage of the **RAM determined for heap sizing**, still subject to ergonomic rounding and other flags. Do not assume the **entire JVM** will use at most 60% of the limit. For a 512 MiB container, the theoretical calculation `512 × 60% ≈ 307.2 MiB` is only a mental estimate, **not a guaranteed exact `Runtime.maxMemory()` result**.

For workloads heavy on direct buffers, threads, JNI, or metaspace, placing the heap too close to the memory limit can cause the container to be killed even before the heap fills.

### Changing Limits While a Process Is Running

Some decisions such as **max heap** are established at JVM startup; changing Pod/container memory limits at runtime **does not guarantee** the JVM immediately shrinks or grows max heap to the new limit. Certain CPU-related metrics may change, yet already-created executors do not all resize themselves.

When resizing resources, verify runtime-update support on your specific JVM, libraries, and orchestrator; a **controlled rollout/restart** may be required to achieve the intended sizing.

## 8. CPU Throttling: Why Do Throughput and p99 Change Under CPU Limits?

In cgroups v2, `cpu.stat` may contain:

```text
usage_usec 129000000
nr_periods 20000
nr_throttled 1600
throttled_usec 43000000
```

These are **illustrative figures**, not output from a learner's container. The counters are defined by the kernel/cgroup and are **cumulative**, so measure **deltas** over a benchmark window.

Suppose CPU limit = 1 core, while the JVM has many runnable threads. Once the application and background tasks exhaust their CPU budget in a period:

- Runnable threads can be **throttled**, forced to wait for the next period.
- Request throughput (requests/s) can drop.
- Tail latency p95/p99 can spike even without long GC pauses.
- GC workers and JIT/background tasks must share the CPU budget with application threads.
- Adding more threads does not increase CPU bandwidth; it can worsen context switching and contention.

**Do not confuse CPU throttling with GC pauses.** Requests can slow down due to quotas, locks, network, database, or queueing; pinpointing root cause requires correlating timelines across tracing/JFR/GC logs and OS metrics.

To assess CPU throttling, capture two `cpu.stat` snapshots before and after running the same workload and compute deltas of `nr_throttled` and `throttled_usec`. A single read cannot show what changed during the current test.

## 9. Distinguishing OutOfMemoryError from Container OOMKilled

### A. Java Heap OutOfMemoryError

An application may receive:

```text
java.lang.OutOfMemoryError: Java heap space
```

This shows the JVM cannot satisfy a heap allocation within its current limits/policies. It is **different** from a kernel kill triggered by the container memory cgroup. The JVM may emit a stack trace, GC log, or heap dump if configured; do not assume enough resources remain to recover or continue safely.

**Check:** heap used/max, GC activity, object retention, heap dumps, and potential memory leaks. Do not automatically raise `-Xmx` if the Pod is already near its memory hard limit.

### B. Native Memory or pids Limit

Example:

```text
java.lang.OutOfMemoryError: unable to create native thread
```

This can relate to native memory/thread stacks, `pids.max`, OS task limits, or unbounded thread pools; it does not prove the Java heap is full.

Direct buffers, memory-mapped files, and JNI also have their own error paths and bounds. When diagnosing, check non-heap/native areas, thread count, NMT, and cgroup pids rather than looking only at `-Xmx`.

### C. Kernel/Cgroup OOM Kill

When `memory.max` is hit and the kernel cannot reclaim enough memory, the **OOM killer** may send `SIGKILL` to a process in the cgroup. Kubernetes may report termination reason **`OOMKilled`**.

Key points:

- There may be **no** `java.lang.OutOfMemoryError` or Java stack trace.
- **`SIGKILL` prevents the JVM from running shutdown hooks** as in a graceful exit.
- Exit status **137** often corresponds to SIGKILL, but **does not by itself prove OOM**; inspect termination reason, `memory.events`, and logs.
- The memory cgroup can hit its limit while heap used is still low, due to native memory, page cache, or other processes.

| Symptom | Hypothesis | Where to Verify |
| --- | --- | --- |
| `OutOfMemoryError: Java heap space` | Heap exceeded allocation capacity | GC logs, heap usage/dump |
| `unable to create native thread` | Thread task quota / native memory | `pids.max`, pool/thread count |
| `Reason: OOMKilled` | Cgroup/kernel OOM termination | Pod status, `memory.events` |
| Exit `137` without OOM reason | SIGKILL from another cause | Container termination logs, OS |
| Low heap, high RSS/memory.current | Non-heap/native/cache | NMT, OS memory, process inventory |

**Rule:** Never label every restart "Java heap OOM", and never treat increasing heap as the fix when the real problem is the **total container memory limit**.

## 10. Complete Java 17+ Program to Read JVM and cgroups v2 Metrics

Create file **`ContainerLimitsDemo.java`**. This program **only reads** metrics and does not intentionally stress CPU/RAM or trigger OOM:

- `--check`: three basic verification lines with **deterministic stdout** on JDK 17+.
- No arguments: prints CPU count, heap/non-heap usage, and selected cgroup v2 files **if exposed at the common mount path**.
- If a cgroup file is missing, prints `unavailable`; on read permission errors/I/O failures, prints `unreadable`. These values **do not verify every container hierarchy**.

```java
import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ContainerLimitsDemo {
    private static final long MIB = 1024L * 1024L;
    private static final Path CGROUP_V2 =
            Path.of("/sys/fs/cgroup");

    private ContainerLimitsDemo() {
    }

    private static String readCgroupV2(String name) {
        Path file = CGROUP_V2.resolve(name);
        try {
            if (!Files.isRegularFile(file)) {
                return "unavailable";
            }
            String text = Files.readString(
                    file, StandardCharsets.UTF_8).strip();
            int newline = text.indexOf('\n');
            return newline < 0
                    ? text
                    : text.substring(0, newline).strip();
        } catch (IOException | SecurityException ex) {
            return "unreadable";
        }
    }

    private static String mib(long bytes) {
        return bytes < 0
                ? "unavailable"
                : Long.toString(bytes / MIB);
    }

    private static void showCgroup(String name) {
        System.out.println("cgroupV2." + name + "="
                + readCgroupV2(name));
    }

    public static void main(String[] args) {
        if (args.length > 1
                || (args.length == 1
                    && !"--check".equals(args[0]))) {
            throw new IllegalArgumentException(
                    "Usage: ContainerLimitsDemo [--check]");
        }

        Runtime runtime = Runtime.getRuntime();
        int cpus = runtime.availableProcessors();
        long maxHeap = runtime.maxMemory();

        if (args.length == 1) {
            boolean cpusOk = cpus >= 1;
            boolean heapOk = maxHeap > 0;
            boolean versionOk =
                    Runtime.version().feature() >= 17;

            System.out.println(
                    "processorsPositive=" + cpusOk);
            System.out.println(
                    "maximumHeapPositive=" + heapOk);
            System.out.println(
                    "jdkAtLeast17=" + versionOk);

            if (!cpusOk || !heapOk || !versionOk) {
                throw new AssertionError(
                        "Unexpected JVM environment");
            }
            return;
        }

        MemoryMXBean bean =
                ManagementFactory.getMemoryMXBean();
        MemoryUsage heap = bean.getHeapMemoryUsage();
        MemoryUsage nonHeap = bean.getNonHeapMemoryUsage();

        System.out.println(
                "javaMajor=" + Runtime.version().feature());
        System.out.println(
                "os=" + System.getProperty("os.name"));
        System.out.println("availableProcessors=" + cpus);
        System.out.println("runtimeMaxHeapMiB="
                + mib(maxHeap));
        System.out.println("heapUsedMiB="
                + mib(heap.getUsed()));
        System.out.println("heapCommittedMiB="
                + mib(heap.getCommitted()));
        System.out.println("nonHeapUsedMiB="
                + mib(nonHeap.getUsed()));

        showCgroup("cpu.max");
        showCgroup("cpuset.cpus.effective");
        showCgroup("memory.max");
        showCgroup("memory.current");
        showCgroup("memory.high");
        showCgroup("memory.swap.max");
    }
}
```

### Compiling and Running

With **JDK 17+**, in the directory containing the file:

```bash
javac --release 17 ContainerLimitsDemo.java
java ContainerLimitsDemo --check
java ContainerLimitsDemo
```

**Exact stdout of `--check` on a normal JDK 17+:**

```text
processorsPositive=true
maximumHeapPositive=true
jdkAtLeast17=true
```

These values do not depend on host CPU count, heap capacity, Docker, or cgroup version. However, **`--check` does not verify that container detection worked**; it checks only three basic invariants.

### Live-Metric Printing Mode

When running `java ContainerLimitsDemo`, output lines follow this structure:

```text
javaMajor=<JDK version>
os=<operating system name>
availableProcessors=<count seen by JVM>
runtimeMaxHeapMiB=<MiB or status>
heapUsedMiB=<MiB or status>
heapCommittedMiB=<MiB or status>
nonHeapUsedMiB=<MiB or status>
cgroupV2.cpu.max=<quota/period or unavailable>
cgroupV2.cpuset.cpus.effective=<CPU list or unavailable>
cgroupV2.memory.max=<bytes, max, or unavailable>
cgroupV2.memory.current=<bytes or unavailable>
cgroupV2.memory.high=<bytes, max, or unavailable>
cgroupV2.memory.swap.max=<bytes, max, or unavailable>
```

The `<...>` placeholders are **annotations describing environment-dependent fields**, not literal stdout strings. For example, **never fabricate fake measurements** when not inside a real container. On Windows/macOS, Linux cgroup paths typically do not exist, so it prints `unavailable`.

**Intentional limitation:** The demo reader accesses only `/sys/fs/cgroup` without parsing full mountinfo/hierarchies, ancestor cgroups, or cgroups v1. HotSpot may detect cgroups through deeper information. If the reader prints `unavailable`, **do not conclude "the JVM lacks container support"**; cross-check `-XshowSettings:system` and the actual environment.

### Meaning of Each Measurement

- `runtimeMaxHeapMiB` from `Runtime.maxMemory()`: max Java heap, not total container memory limit.
- `heapUsedMiB`/`heapCommittedMiB`: snapshots from `MemoryMXBean`. Values shift with allocation/GC and **do not equal RSS**.
- `nonHeapUsedMiB`: non-heap regions reported by the JVM management API, **not covering all native allocations**.
- `cpu.max`: quota/period of the exposed cgroup; an ancestor cgroup may impose a tighter cap.
- `cpuset.cpus.effective`: effective CPU set at the cgroup; not the number of request workers.
- `memory.max`: hard limit in bytes or `max`; `memory.current`: cgroup-level usage, not just JVM heap.
- `memory.high`: pressure/throttling threshold, not a hard OOM cap; `memory.swap.max`: swap limit under cgroups v2.

## 11. Docker Experimentation Without Triggering OOM

Once `ContainerLimitsDemo.class` is compiled on a machine with Java 17+, an example for **Bash/Linux** with an authorized Docker Engine:

```bash
docker run --rm \
  --cpus=2 --memory=512m \
  --mount type=bind,src="$(pwd)",dst=/work,readonly \
  -w /work \
  eclipse-temurin:21-jdk \
  java -Xms64m -Xmx256m -cp /work ContainerLimitsDemo
```

The JDK image must be pulled from a registry if absent; in environments with security policies, use an **organization-approved image** rather than blindly trusting external images. Mounting read-only lets the container **read the compiled class** without writing back to the source directory.

On Docker Desktop, Linux containers run inside a VM; do not equate cgroup metrics inside the VM with the macOS/Windows host.

**Do not assume fixed stdout** for `availableProcessors` or `heapMax`. Cross-check:

1. Resource flags passed to Docker (`--cpus`, `--memory`).
2. Cgroup files if exposed.
3. Actual `Runtime.availableProcessors()`/`Runtime.maxMemory()`.
4. `java -XshowSettings:system -version` inside the same container.
5. Docker/OS metrics once the app runs long enough, rather than only a startup snapshot.

When comparing `-Xmx128m` vs. `-Xmx256m`, keep the **same CPU/memory limits** to observe that changing heap sizing does not change the kernel quota.

### Another Verification Experiment

Run in the same container with different `-XX:ActiveProcessorCount` values:

```bash
java -XX:ActiveProcessorCount=1 -cp /work ContainerLimitsDemo
java -XX:ActiveProcessorCount=4 -cp /work ContainerLimitsDemo
```

These commands **run inside the container**; if running elsewhere without `/work`, adjust the classpath to where the class resides. The processor count reported by the JVM changes with the override, whereas `cpu.max` must still reflect the **same resource quota** granted by Docker rather than quadrupling automatically.

## 12. Kubernetes: Analyzing Requests, Limits, and Pod Restarts

A sample snippet inside `containers:`:

```yaml
containers:
  - name: java-api
    image: approved-java-image
    resources:
      requests:
        cpu: "250m"
        memory: "256Mi"
      limits:
        cpu: "1"
        memory: "512Mi"
```

This is an **illustrative fragment**, not a complete deployable manifest. Replace `approved-java-image` with a valid, security-approved image registered in your cluster.

When observing a cluster with appropriate permissions:

```bash
kubectl describe pod POD_NAME -n NAMESPACE
kubectl logs POD_NAME -n NAMESPACE --previous
kubectl top pod POD_NAME -n NAMESPACE
```

Replace `POD_NAME` and `NAMESPACE` with real names; if the Pod has multiple containers, select the right container when checking logs/metrics. `kubectl top` depends on the metrics pipeline, often lags behind, and **does not report JVM heap used**.

**If a Pod is OOMKilled:** record the memory limit, restart history, termination reason, `memory.events`, peak cgroup usage, and prior container logs. Inspect non-heap/native memory too; do not blindly increase max heap.

**If p99 rises when lowering the CPU limit:** measure `cpu.stat` throttling deltas, JVM GC logs, and request tracing. CPU throttling can raise p99 **even when GC pauses are small**.

**If requests differ from limits:** distinguish what affects scheduling from what imposes a hard kernel cap. Do not predict JDK active CPU count from `requests.cpu` alone without verifying Java version/patch and cgroups.

## 13. JVM Diagnostic Tools Still Applicable Today

### Inspecting Container Detection and JVM Choices

```bash
java -XshowSettings:system -version
java -Xlog:os+container=trace -version
java -XX:+PrintFlagsFinal -version
```

Command output varies across JDK/HotSpot/vendors. `-Xlog:os+container=trace` can be very lengthy; use it for troubleshooting, not continuously without log limits.

### Collecting GC Logs

```bash
java -Xmx256m -Xlog:gc*:file=gc.log:time,level,tags \
  -cp . ContainerLimitsDemo
```

This uses line-continuation syntax for **Bash/POSIX shells**; Windows PowerShell can place it on one line. The demo program is very short and may not generate enough workload to trigger many GC events; **seeing no pauses does not mean GC is disabled**.

### Native Memory Tracking (NMT)

An NMT level can be enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -Xmx256m \
  -cp . ContainerLimitsDemo
```

Against a longer-running JVM with NMT enabled, run the diagnostic command:

```bash
jcmd JVM_PID VM.native_memory summary
```

Replace `JVM_PID` with the real PID. `jcmd` depends on attach permissions, PID namespaces, and security settings, so it is not guaranteed to work inside every container. **NMT is not total RSS and does not track every allocation made by external native libraries**; pair it with OS metrics.

### Data Sources from Java and OS

- `MemoryMXBean`: JVM-managed heap/non-heap usage.
- `Runtime`: available CPUs as perceived by the JVM and heap limit.
- GC logs/JFR: pause times, allocations, and thread/CPU behavior when properly enabled.
- cgroups: quotas, limits, throttling, and group-level memory usage.
- Orchestrator: requests, limits, restart state, OOMKilled, and external metrics.
- App: throughput, p95/p99, error rate, queueing, and dependency latency.

**Label units and scopes on every metric**: bytes vs. MiB, CPU quota/period vs. core count, percent vs. cores, RSS vs. committed heap, and JFR GC pause vs. request latency.

## 14. Typical Diagnostic Scenarios

| Observation | Possible Cause, Not Yet a Conclusion | What to Measure Next |
| --- | --- | --- |
| Very large JVM max heap in a small-limit Pod | Broken cgroup detection, flag overrides, old JDK | Version/patch, `-XshowSettings:system`, flags |
| CPU count smaller than host | Cgroup quota/cpuset or override | `cpu.max`, affinity, `ActiveProcessorCount` |
| High CPU usage, poor p99 | Throttling, queueing, GC/JIT, CPU-bound app | `cpu.stat` delta, tracing, GC logs |
| Lowered CPU limit and lower throughput | Exhausted CPU budget, increased contention | Load generator, throttling, worker count |
| Low heap used, yet Pod OOMKilled | Native memory, page cache, other processes | `memory.current/events`, RSS, NMT |
| Frequent native thread errors | `pids.max` or native stack budget | Thread count, cgroup pids, OS limits |
| GC count rises when memory limit shrinks | Smaller heap sizing or changed workload | `-Xmx`, GC logs, allocation pressure |
| Reading cgroup files returns unavailable | Different mount, other OS, simple reader | Cgroup version, JVM diagnostics, mountinfo |
| Limits changed but pool size unchanged | Pool sized once at startup | Executor config, restart/rollout strategy |

The causes in this table are **hypotheses to test**, not absolute cause-and-effect rules.

## 15. Guide to A/B Testing Container Resources

To avoid confounding variables:

1. **Keep constant** JDK vendor/build, application binary, dependencies, GC, workload, and load generator.
2. Vary **one variable**: CPU limit or memory limit. Changing both makes attribution difficult.
3. Record actual requests/limits, cpuset, cgroup version, kernel, and container/proc counts.
4. Confirm JVM resource detection via `-XshowSettings:system` and in-program metrics.
5. Configure `-Xmx`/MaxRAMPercentage deliberately; if varying memory limit to inspect JVM auto-sizing, note changing max heap as a secondary variable.
6. Warm up class loading/JIT, measure at steady state, and repeat multiple runs; never cherry-pick the fastest run.
7. Collect throughput, error rate, p50/p95/p99, GC pause count/max, cgroup CPU throttling deltas, peak memory, and restarts.
8. Collect metrics concurrently to correlate timelines; **a snapshot cannot prove the effect of limits**.
9. Keep logging/JFR overhead identical across branches, or run separate diagnostic passes.
10. Report variance and confidence intervals when possible; if differences fall within noise, state "insufficient evidence".

**Recommended report table:**

| Metric | Run A | Run B |
| --- | --- | --- |
| Docker/K8s CPU limit | Actual configured value | Actual configured value |
| JVM active processor count | Read from Java | Read from Java |
| Memory limit and max heap | Cgroup + Runtime | Cgroup + Runtime |
| Throughput requests/s | App metrics | App metrics |
| p99 latency (ms) | Histogram | Histogram |
| CPU throttling delta | `cpu.stat` | `cpu.stat` |
| GC pause p99 / max (ms) | GC log/JFR | GC log/JFR |
| Memory peak / OOM kills | OS/orchestrator | OS/orchestrator |

Do not fill in **fake measurements** for "actual value" cells. If increasing CPU quota does not raise throughput, the application may be bottlenecked on I/O, locks, or downstream services; investigate before "tuning" additional CPU flags.

## 16. Common Misconceptions

**1. "The JVM reports 2 CPUs, so the host has 2 cores."** False. That number is processors **available to the JVM**, influenced by limits/affinity/flags.

**2. "A 250m CPU request means CPU cannot exceed 250m."** False. Requests govern scheduling/sharing, while CPU limits/quotas act as the corresponding hard bandwidth cap.

**3. "0.5 CPU means you can only create 0.5 Java threads."** False. Quota is a CPU time budget, whereas threads are schedulable entities.

**4. "ActiveProcessorCount=8 grants the container extra CPU."** False. The HotSpot flag alters perceived sizing without expanding the OS quota.

**5. "Disabling UseContainerSupport removes Docker's limits."** False. Kernel cgroups still throttle and kill the process.

**6. "Xmx is the application's total RAM."** False. Heap is only part of RSS/cgroup memory.

**7. "Runtime.maxMemory() always equals memory.max."** False. One is max heap; the other is the hard limit for the entire cgroup.

**8. "OOMKilled guarantees there was a Java OutOfMemoryError."** False. The kernel can send SIGKILL with no JVM exception.

**9. "Exit 137 proves a heap overflow."** False. Check SIGKILL/termination reasons and cgroup logs.

**10. "memory.current is heap used."** False. Cgroup usage can include native memory, cache, and other processes.

**11. "NMT summary is total RSS."** False. NMT tracks HotSpot scope and does not cover all native allocations.

**12. "Not being able to read /sys/fs/cgroup/memory.max means the container has no RAM limit."** False. It may use a different mount, cgroups v1, or restricted read permissions.

**13. "One read of cpu.stat proves benchmark throttling."** False. Counters are cumulative; take deltas over the right window.

**14. "JDK 14 on cgroups v2 behaves just like JDK 17/26."** False. Support and backports differ; use a current JDK and verify.

**15. "Raising Xmx fixes every memory restart."** False. When container limits are tight or native memory is high, growing heap can make kills worse.

**16. "GC pauses alone explain why requests are slow."** False. CPU throttling, I/O, locks, and network can all be responsible.

## 17. Acceptance Checklist and Exercises

### Checklist

- [ ] Check actual `java -version`/vendor/build/patch.
- [ ] Identify cgroups v1/v2, container runtime, and kernel.
- [ ] Record applied CPU/memory requests and limits.
- [ ] Check `availableProcessors()`, `Runtime.maxMemory()`, and any JVM overrides.
- [ ] Compare JVM heap/non-heap with cgroup memory usage and OS RSS.
- [ ] Collect `cpu.stat` deltas if CPU throttling is suspected.
- [ ] Collect `memory.events` and termination reason if a Pod restarts.
- [ ] Distinguish heap OOME, native resource errors, and OOMKilled.
- [ ] Verify `-XshowSettings:system`/`-Xlog:os+container` when detection looks suspect.
- [ ] Never write to cgroup files or intentionally trigger OOM in production.
- [ ] Measure application throughput/latency alongside GC to draw conclusions from real impact.
- [ ] Label source, unit, and time window for all metrics.

### Exercise 1 — Compile and Verify

Run `ContainerLimitsDemo --check` and verify the **three stdout lines**. Then run normal mode and record `availableProcessors`, `runtimeMaxHeapMiB`, and `cgroupV2.memory.max`. Explain why these values need not be equal.

### Exercise 2 — Heap Limit vs. Container

Keep the Docker memory limit at 512 MiB and compare `-Xmx128m` against `-Xmx256m`. Identify what changes inside the JVM heap and why the cgroup hard memory limit does not change automatically with `-Xmx`.

### Exercise 3 — CPU Override

Keep CPU quota fixed and run `-XX:ActiveProcessorCount=1` and `=4`. Observe the processor count reported by the JVM and `cpu.max`. Explain why raising perceived processors does not grant extra CPU bandwidth.

### Exercise 4 — Cgroup v2

On Linux with exposed cgroup v2 files:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
```

Take two snapshots at different times to compute throttling/OOM counter deltas. If the paths do not exist, locate the actual cgroup version/mount instead of creating files yourself.

### Exercise 5 — OOMKilled While Heap Remains Low

A Pod has a 256 MiB memory limit, heap used around 150 MiB, yet terminates with `OOMKilled`. List at least three off-heap memory consumers and propose verification tools. Do not jump to raising max heap.

### Exercise 6 — CPU Limit and Latency

Using the same Java image and workload, compare two CPU limit levels. Collect request p95/p99, `cpu.stat` deltas, GC pause timeline, and error rate. Explain why p99 can rise even if GC pauses stay unchanged.

### Exercise 7 — Kubernetes Requests Different from Limits

Keep `limits.cpu=1` and raise `requests.cpu` from 250m to 500m. Distinguish scheduling/shares effects from the hard CPU quota. Check your specific JDK version before predicting any change in `availableProcessors()`.

### Exercise 8 — Thread Count and pids.max

If no more Java threads can be created, inspect `pids.max`, thread count, and native memory. Explain why raising `-Xmx` does not directly solve a cgroup task-count limit.

### Exercise 9 — RAM Budget Table

Given a 1 GiB container limit and an app with many threads, direct buffers, and class metadata, propose how to pick a heap cap with headroom. Specify which additional metrics you need to measure instead of relying on a single fixed "standard" ratio.

**Completion criteria:** Learners distinguish host/cgroup/JVM/application metrics, read Java 17+ metrics, never confuse CPU quota with thread count, understand heap vs. container memory, and distinguish Java OutOfMemoryError from OOMKilled.

## 18. Currently Supported References

- [Oracle Java SE 26 — java command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `UseContainerSupport`, `ActiveProcessorCount`, `MaxRAMPercentage`, `-Xmx`, `-XshowSettings:system`, and `-Xlog:os+container=trace`.
- [Oracle Java SE 17 — java command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): options compatible with Java 17+ labs.
- [Oracle Java SE 26 — OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/OperatingSystemMXBean.html): processor count semantics and runtime changes.
- [Oracle Java SE 17 — Runtime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html): `availableProcessors`, `maxMemory`, `freeMemory`/`totalMemory`.
- [Oracle Java SE 17 — MemoryMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap/non-heap measurement.
- [Oracle Java SE 26 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/26/vm/native-memory-tracking.html): NMT and data scope limits.
- [Linux Kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `cpu.max`, `cpu.stat`, `memory.max`, `memory.current`, `memory.events`, `pids.max`.
- [Kubernetes — About cgroup v2](https://kubernetes.io/docs/concepts/architecture/cgroups/): support prerequisites and JVM recommendations.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory requests and limits.
- [Oracle Java 19 Release Notes — CPU Shares](https://www.oracle.com/java/technologies/javase/19-relnote-issues.html): change in computing active processor count from CPU shares.

**Remember:** **CPU quota is not thread count; max Java heap is not the entire container's RAM limit; Java OutOfMemoryError is not synonymous with OOMKilled.** Cross-check container configuration, cgroups, JVM diagnostics, and application metrics before concluding how resource limits are affecting performance.