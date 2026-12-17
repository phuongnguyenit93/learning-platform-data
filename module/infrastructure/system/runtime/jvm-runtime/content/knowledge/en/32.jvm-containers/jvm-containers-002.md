# Container Awareness and Differences Across JDKs and Operating Systems

A JVM running inside a container needs to know the actual resource limits granted to the container. If the JVM only sees the host's resources, it may size the heap too large, spawn too many GC/JIT threads, or compute concurrency based on a CPU count it cannot use. Conversely, if the JVM detects limits that are too low or incorrect, the application may underutilize resources, start up slowly, and suffer reduced throughput.

**Container awareness** is the JVM's ability to detect the limits and resources of the container environment and use them in runtime decisions such as heap ergonomics, available processor count, and internal thread configuration. This capability depends on the JDK build, vendor, operating system, kernel version, cgroup version, container runtime, and how the workload is configured.

Three layers must be distinguished:

- **Host resources:** CPU and memory of the physical or virtual machine/node.
- **Container limits:** quota, cpuset, and memory limit enforced through platform mechanisms.
- **JVM-visible resources:** the processor count and memory limit that the JVM actually detects and uses to select ergonomics.

These three layers can differ. A node with 32 CPUs and 128 GiB RAM may run a container granted only 2 CPUs and 4 GiB memory. If the JVM uses host information instead of container limits, heap and thread configurations can exceed what the container can actually sustain.

This lesson explains how HotSpot detects containers, differences between cgroup v1 and v2, variations across JDKs and operating systems, flags affecting ergonomics, how to verify what the JVM sees, and a troubleshooting workflow when JVM metrics do not match container limits.

## 1. What Is Container Awareness?

A container is not a virtual machine with its own kernel. On Linux, a container is typically a group of processes sharing a kernel with the host, isolated via namespaces and resource-limited via cgroups.

The JVM needs to know this environment to avoid relying on host assumptions. Container awareness helps the JVM detect information such as:
- The number of CPUs permitted for use via cpuset or quota.
- Memory limits applied to the cgroup.
- Other related resource limits depending on the JDK and platform.

HotSpot uses container information in ergonomic decisions. For example:
- Default max heap can be calculated from the memory perceived by the JVM.
- `Runtime.availableProcessors()` can reflect the effective processor count of the container.
- GC and JIT can choose internal thread counts based on processor count.
- Some Java libraries use `availableProcessors()` to select parallelism or pool size.

Container awareness does not mean the JVM controls the container or can bypass kernel limits. It simply helps the JVM make better decisions based on the resources it perceives.

### 1.1. Three CPU Numbers to Distinguish

| Value | Meaning |
|---|---|
| Host CPU count | Number of logical CPUs on the host or node |
| Container CPU limit | CPU quota/cpuset granted to the container |
| JVM available processors | Processor count the JVM reports to Java code and uses in certain ergonomics |

For example: a host has 32 logical CPUs, a container is limited to a quota equivalent to 2 CPUs, and the JVM may report 2 available processors. If an older JVM does not detect containers or is overridden by configuration, it may report 32.

Available processor count is not a guarantee that the container always receives that exact CPU capacity. CPU quota can be throttled, the node may have resource contention, and CPU shares/weight is only a relative weight.

### 1.2. Three Memory Numbers to Distinguish

| Value | Meaning |
|---|---|
| Host memory | RAM or memory capacity of the node |
| Container memory limit | Memory accounting limit of the cgroup/container |
| JVM heap max | Maximum Java heap the JVM can use |

Heap max is not the container memory limit. The process also needs Metaspace, code cache, direct buffers, thread stacks, GC/JIT native structures, JNI/native libraries, and other memory regions. The container may also account for file cache, kernel memory, or other processes in the same cgroup.

### 1.3. Container Awareness Is Not Autoscaling

The JVM can detect container limits, but it cannot increase the memory limit, CPU quota, or replica count on its own. Those actions belong to the container runtime and orchestrator.

Nor does the JVM know how many replicas the application needs. It can only adjust certain runtime decisions based on the resources it sees.

## 2. Support History Across JDK Releases

Container awareness evolved across multiple releases. You should not assume every JDK has identical capabilities just because they share the same major version or vendor name.

### 2.1. Prior to JDK 10

Older HotSpot builds typically relied more heavily on host information on Linux. Inside a container, that could lead to:
- `availableProcessors()` reflecting the host CPU count.
- Heap ergonomics failing to compute against the container memory limit.
- GC/JIT spawning more threads than the CPU quota could serve.
- Frameworks automatically sizing thread pools too large.

Some vendor JDK 8 builds backported container support or provided vendor-specific flags. Therefore, you cannot conclude all JDK 8 builds lack container awareness; check the exact update/build and vendor.

### 2.2. JDK 10 and Container Support on Linux

JDK 10 introduced container awareness into HotSpot on Linux via work described in JEP 8182070 (JDK-8182070). From this point, the JVM could use cgroup information to detect certain CPU and memory limits.

Commonly associated flags:
- `UseContainerSupport`.
- `ActiveProcessorCount`.
- `MaxRAMPercentage` and related heap sizing percentages.

Capabilities and defaults must be verified on the actual build. Do not rely solely on a version label like 10 or 11.

### 2.3. JDK 8 Update Releases

Some JDK 8 update releases backported container support. For instance, many distributions included support starting around the 8u191 era, though the extent of support and flags may vary by vendor.

For JDK 8:
- Check the vendor's release notes.
- Use `PrintFlagsFinal` to see whether flags exist and their current values.
- Check the JVM-visible processor count.
- Measure heap ergonomics inside a constrained container.
- Do not copy flags from one JDK 8 vendor to another without verification.

### 2.4. Cgroup v1 and Cgroup v2

Cgroup v1 and v2 have different file layouts and semantics. HotSpot originally supported cgroup v1; cgroup v2 support was added in newer upstream JDKs, starting with JDK 15. Some vendors may backport this support to older releases.

With cgroup v2:
- Inspect `cpu.max`, `cpuset.cpus.effective`, `memory.max`, and `memory.current`.
- Inspect the hierarchy and limits at parent cgroups.
- Do not assume an older JDK can read the unified hierarchy.

With cgroup v1:
- CPU quota is usually in `cpu.cfs_quota_us` and `cpu.cfs_period_us`.
- CPU set is usually in `cpuset.cpus`.
- Memory limit is usually in `memory.limit_in_bytes`.

### 2.5. JDK 17, 21, and Newer LTS Releases

Modern LTS releases generally have more mature container support, but you still need to verify:
- JDK vendor and patch/build.
- Which cgroup version the kernel/runtime uses.
- Whether there are backports or implementation changes.
- Whether `UseContainerSupport` is disabled.
- Whether `ActiveProcessorCount` overrides it.
- Which memory/CPU limits the JVM actually sees.

Do not simply write "using Java 21" in an incident report. Record the vendor, full runtime version, build number, and relevant flags.

### 2.6. Version Orientation Table

| Runtime Group | What to Check |
|---|---|
| Older JDK 8 | Whether container support is backported; vendor-specific flags and behavior |
| Newer JDK 8 updates | Whether container support and the cgroup version are supported on that specific build |
| JDK 9 | Unified logging exists, but HotSpot container support is not equivalent to JDK 10+ |
| JDK 10–14 | Container awareness on Linux; verify cgroup v1 and actual limits |
| JDK 15+ | Upstream support for cgroup v2; check vendor backports and build |
| JDK 17/21/25 | Modern runtimes, yet OS, cgroup, flags, and container paths still require verification |

This table is a guide for choosing verification steps, not a guarantee matrix across all vendors. Release notes and output from the runtime itself are the authoritative source.

## 3. Linux Cgroups: The Data Source for Container Awareness

On Linux, cgroups are the primary mechanism for limiting and accounting CPU/memory for processes in a container.

### 3.1. Cgroup v1

Cgroup v1 has multiple separate controllers and mount points. Common files:

| Controller | File | Meaning |
|---|---|---|
| CPU | `cpu.cfs_quota_us` | CPU quota within a period |
| CPU | `cpu.cfs_period_us` | Period length |
| CPU | `cpu.shares` | Relative weight under CPU contention |
| CPU set | `cpuset.cpus` | CPUs permitted to run on |
| Memory | `memory.limit_in_bytes` | Memory limit |
| Memory | `memory.usage_in_bytes` | Memory usage |
| Memory | `memory.stat` | Accounting breakdown |

Reading example:

~~~shell
cat /proc/self/cgroup
cat /proc/self/mountinfo
cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us
cat /sys/fs/cgroup/cpu/cpu.cfs_period_us
cat /sys/fs/cgroup/cpuset/cpuset.cpus
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
~~~

Paths in the example may differ due to mount layout, systemd hierarchy, container runtime, and cgroup namespace. Determine paths from `/proc/self/cgroup` and mount information rather than hard-coding them.

### 3.2. Cgroup v2

Cgroup v2 uses a unified hierarchy. Important files include:

| File | Meaning |
|---|---|
| `cpu.max` | CPU quota and period |
| `cpu.weight` | Relative weight under CPU contention |
| `cpuset.cpus.effective` | CPUs actually effective in the hierarchy |
| `memory.max` | Hard memory limit |
| `memory.high` | Pressure/reclaim threshold |
| `memory.current` | Memory currently accounted |
| `memory.peak` | Peak usage on supporting kernels |
| `memory.stat` | Memory accounting breakdown |
| `memory.events` | Pressure and OOM event counters |

Example:

~~~shell
cat /proc/self/cgroup
cat /proc/self/mountinfo
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

In cgroup v2, `cpu.max` has two values: quota and period. A value of `max` in the quota position means no hard quota is set on that cgroup. CPU set and parent limits may still restrict available CPUs.

### 3.3. Hierarchy and Effective Limits

A container may reside in a child cgroup across multiple hierarchy levels. A limit on a parent cgroup can still apply to a child even if the child sets no limit of its own.

Therefore:
- Do not read only the current cgroup directory.
- Check parent limits.
- Identify the exact path of the process.
- Distinguish an unset limit from an unreadable limit.
- Inspect mount namespace and cgroup namespace.

The JVM may perceive a different limit than what you see if you mistakenly read the root cgroup or a directory not belonging to the process.

### 3.4. CPU Quota Is Not the Same as CPU Shares/Weight

Quota limits total CPU time within a period. Shares/weight is a relative weight when multiple cgroups contend for CPU.

For example:
- `cpu.max` with a quota equivalent to 2 CPUs creates a hard per-period CPU limit.
- Higher `cpu.weight` gives the cgroup greater weight during contention, but does not guarantee a fixed number of CPUs.
- `cpuset` restricts the set of CPUs on which the process can run.

Do not interpret `cpu.weight` or `cpu.shares` as a hard CPU limit. When analyzing JVM `availableProcessors`, examine quota, cpuset, hierarchy, and how the specific JDK interprets them.

## 4. How Does the JVM Detect CPUs?

CPU availability affects many components in the JVM and the application.

### 4.1. Runtime.availableProcessors()

Java API:

~~~java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("availableProcessors=" + processors);
~~~

This value is the number of processors the JVM reports to the application. In a runtime with container awareness, it can be based on CPU constraints detected by the JVM.

This value typically affects:
- Number of GC workers.
- Number of JIT compiler threads.
- `ForkJoinPool.commonPool` parallelism.
- Parallel streams.
- Some framework/executor defaults.
- Libraries that automatically select concurrency.

Not every framework uses this value directly. Some use their own configuration, environment variables, or fixed thread counts.

### 4.2. CPU Quota and Cpuset

If a container has a cpuset of CPU 2 and CPU 3, the process can only run on those two CPUs. If the quota is equivalent to 1 CPU, the quota may be the tighter constraint.

In cgroup v1:
- Quota = `cpu.cfs_quota_us`.
- Period = `cpu.cfs_period_us`.
- The quota/period ratio indicates time-averaged CPU equivalence when quota is positive.

In cgroup v2:
- `cpu.max` has the form `quota period`.
- `cpuset.cpus.effective` shows the effective CPU set.

The JVM implementation must combine constraints according to the release's semantics. Verify `availableProcessors()` rather than computing a number yourself and assuming the JVM will use that exact number.

### 4.3. ActiveProcessorCount

HotSpot has the flag:

~~~shell
-XX:ActiveProcessorCount=2
~~~

This flag forces the JVM to use a specified processor count for related runtime decisions. It is useful when:
- The container runtime or JDK does not accurately detect CPU constraints.
- Internal parallelism needs to be bounded.
- Benchmarks want to keep the JVM-visible processor count fixed.

This flag does not alter CPU quota, cpuset, or kernel-allocated resources. If you force 4 processors in a container with only a 1-CPU quota, the JVM will still experience throttling when running many threads.

### 4.4. CPU Quota and Throttling

A container may see 2 available processors yet fail to use CPU continuously if quota is restricted per period. When the cgroup exhausts its quota within a period, processes can be throttled until the next period.

Signs:
- CPU throttled time increases.
- CFS throttled periods increase.
- JIT compilation slows down.
- Concurrent GC work stretches out.
- Health endpoints and request latency increase.
- Throughput fails to rise despite increasing thread count.

Do not increase thread counts solely because average CPU utilization is low. Check quota, throttling, run queue, and workload blocking first.

## 5. How Does the JVM Detect Memory?

Container memory limits can be used in heap ergonomics, but heap is not the entirety of process memory.

### 5.1. Memory Limit and Heap Max

HotSpot can choose max heap based on the memory perceived by the JVM and heap sizing flags. Important flags include:
- `MaxRAMPercentage`.
- `InitialRAMPercentage`.
- `MinRAMPercentage`.
- `Xms`.
- `Xmx`.
- `UseContainerSupport`.

Example:

~~~shell
-XX:MaxRAMPercentage=60
-XX:InitialRAMPercentage=20
~~~

These percentages apply to the memory base the JVM uses in ergonomics; they do not mean the entire container memory is reserved for heap. Defaults can vary by JDK, vendor, and runtime type. Check the final flags of the process.

### 5.2. Xmx Is Not the Container Limit

Suppose:
- Container memory limit: 4 GiB.
- `Xmx`: 3 GiB.
- Metaspace, code cache, direct buffers, thread stacks, GC/JIT native structures, and JNI need an additional 1.2 GiB.

Total demand can exceed 4 GiB even though heap has not reached `Xmx`. The kernel may OOM kill the process before the JVM throws `Java heap space`.

Conversely, if `Xmx` is 1 GiB and the heap hits max, the JVM may throw `Java heap space` while the cgroup still has plenty of memory.

### 5.3. Off-Heap Memory Groups

A memory budget should account for:
- Java heap.
- Metaspace and compressed class space.
- JIT code cache.
- Direct/mapped buffers.
- Platform thread stacks.
- GC/JIT/JVM native structures.
- JNI, FFM, and native libraries.
- Memory-mapped files.
- File cache and kernel accounting.
- Sidecars/other processes if in the same cgroup.
- Headroom for bursts and runtime overhead.

Do not mechanically add RSS, heap used, NMT, and direct buffer metrics together because regions can overlap. Use each metric to explain part of the accounting.

### 5.4. MaxRAMPercentage and Xmx

If `Xmx` is set explicitly, max heap is generally constrained by that value instead of relying solely on percentage ergonomics. If `MaxRAMPercentage` is used, the JVM computes max heap based on the memory base it perceives.

Decisions should be based on:
1. Actual container memory limit.
2. Live set and allocation rate.
3. Peak native memory.
4. Direct buffer usage.
5. Thread count and stack size.
6. Peak RSS/cgroup usage.
7. Memory headroom for rollouts and traffic bursts.

Do not copy a `MaxRAMPercentage` value from another service if workloads and native footprints differ.

## 6. Common Container-Related Flags

| Flag | Role | Notes |
|---|---|---|
| `UseContainerSupport` | Enables/disables container support in HotSpot on supported platforms | Check availability and default per JDK/vendor |
| `ActiveProcessorCount` | Overrides the processor count used by the JVM | Does not change actual quota/cpuset |
| `MaxRAMPercentage` | Percentage used to compute max heap from memory base | Not a percentage of total process memory |
| `InitialRAMPercentage` | Percentage used to compute initial heap from memory base | Affects initial heap |
| `MinRAMPercentage` | Heap percentage rule in certain small-memory configurations | Verify semantics per JDK |
| `Xms` | Configured initial/minimum heap | Can increase initial memory footprint |
| `Xmx` | Configured maximum heap | Must leave native headroom |
| `ParallelGCThreads` | Number of GC workers for certain collectors | Manual tuning requires benchmarking |
| `ConcGCThreads` | Number of concurrent GC threads on supporting collectors | Too many threads can contend for CPU |
| `CICompilerCount` | Number of compiler threads per HotSpot | Do not lower/raise without measuring JIT bottlenecks |

### 6.1. Checking Whether a Flag Exists

Not every flag is present in every JDK or vendor build. Use:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

For a running process:

~~~shell
jcmd <pid> VM.flags -all
~~~

Look for:
- `UseContainerSupport`.
- `ActiveProcessorCount`.
- `MaxRAMPercentage`.
- `InitialRAMPercentage`.
- `MinRAMPercentage`.
- Corresponding `Xms`/`Xmx`.
- GC/JIT thread settings.

If a flag does not exist, do not force it by copying commands from another runtime. Read the release notes and documentation of the exact vendor/build.

### 6.2. Disabling Container Support

HotSpot has a flag to disable container support on supporting builds:

~~~shell
-XX:-UseContainerSupport
~~~

When disabled, the JVM may rely on host-visible resources rather than container constraints. This can cause inappropriate heap or thread sizing inside containers.

Use only for controlled comparison or investigation. Do not disable in production without verifying the impact on heap, CPU parallelism, and memory limit.

### 6.3. Overriding CPU Count

Example:

~~~shell
-XX:ActiveProcessorCount=2
~~~

An override can stabilize behavior when the JDK fails to detect quota accurately or when you want to cap internal parallelism. However, the value must be updated if container resources change. A static override can become wrong when the same image is deployed across different sizes.

## 7. Differences Across Operating Systems

Container awareness is not uniform across all OSes because resource-limiting mechanisms differ.

### 7.1. Linux Containers

Linux is the environment whose cgroup mechanisms are most clearly used by HotSpot container support.

Check:
- Kernel version.
- Cgroup v1 or v2.
- Container runtime.
- Cgroup namespace and mount layout.
- Parent hierarchy.
- CPU quota and cpuset.
- Memory limit.
- JDK vendor/build.

A Linux container uses the host kernel, while userland can be Debian, Ubuntu, Alpine, or distroless. The JVM reads cgroups from the kernel, whereas native library compatibility depends on userland and libc.

### 7.2. Windows Containers

Windows containers use Windows isolation and resource management mechanisms rather than Linux cgroup files. Resource constraints can involve Job Objects and the container runtime.

When running a JVM in a Windows container:
- Do not look for `/sys/fs/cgroup`.
- Identify the Windows host/container version and isolation mode.
- Inspect the container runtime's actual CPU/memory constraints.
- Check `Runtime.availableProcessors()`.
- Use JVM diagnostics to confirm the system metrics seen by the JDK.
- Check the JDK vendor's documentation for that exact Windows release.

Do not infer Windows JVM behavior from Linux HotSpot results. Resource limit detection and metric exposure depend on JDK/vendor/version.

### 7.3. macOS and Docker Desktop

Docker Desktop on macOS runs Linux containers inside a Linux VM. A JVM inside a container sees the Linux guest kernel and cgroups configured by Docker Desktop, rather than directly reading the macOS host's memory/CPU in the same way a native macOS process does.

Distinguish between:
- CPU/memory allocated to the Docker Desktop VM.
- CPU/memory limit of the container.
- CPU/memory seen by the JVM inside the container.
- Resources of the macOS host.

If the Docker Desktop VM is allocated 4 CPUs while the container is granted only 2 CPUs, the JVM inside the container should be verified against the 2-CPU limit. Increasing macOS host resources does not automatically increase container quota.

### 7.4. WSL2

WSL2 uses a Linux VM. The Docker engine can run inside a WSL distribution or via Docker Desktop integration. Container resource visibility depends on VM, cgroup, and runtime configuration.

When results differ between native Linux and WSL2:
- Check the cgroup version.
- Check VM memory/CPU limits.
- Check Docker runtime configuration.
- Check kernel and JDK build.
- Measure `availableProcessors` and max heap inside the process.

### 7.5. Host OS and Container Userland

On Linux, containers do not bring their own kernel. Host kernel version and cgroup implementation still matter. Meanwhile, the userland distribution affects native libraries, libc, and loader.

Therefore, "a container running Ubuntu" is an incomplete description:
- Host kernel may differ.
- Cgroup version may differ.
- Runtime may be containerd, CRI-O, or Docker.
- CPU architecture may differ.
- JVM image may use glibc or musl.

## 8. Differences Across JDK Vendors and Builds

Even with the same major JDK version, vendors can differ in:
- Patch level.
- Backported fixes.
- Container detection implementation.
- Supported flags.
- Defaults and ergonomics.
- Logging and diagnostic output.
- Supported OS/architecture combinations.

During investigation, record:
- `java.vendor`.
- `java.runtime.version`.
- `java.vm.name`.
- `java.vm.version`.
- `java -version` output.
- Image digest.
- JVM command line.
- Container runtime and cgroup version.

Do not record only "OpenJDK 17" or "Java 21." An older build may lack fixes present in a newer build or another vendor.

### 8.1. Runtime Image and Native Dependencies

The JDK image also affects the container:
- Debian/Ubuntu typically uses glibc.
- Alpine typically uses musl.
- Distroless reduces shell tools and packages.
- JRE-only images may omit `jcmd` or compiler tools.
- Native agents may require additional system libraries.

Container awareness is one issue; native library compatibility is another. A JVM detecting memory limits accurately does not enable a wrong-architecture JNI library to load.

### 8.2. JDK Tools May Not Be Present in Production Images

A minimal runtime image may not contain:
- `jcmd`.
- `jstack`.
- `jmap`.
- `jfr` tool.
- Shell utilities such as `cat`, `grep`, `readlink`.

You can use diagnostic/ephemeral containers, attach from the host according to policy, or provide tooling in a debug image. Do not arbitrarily install packages in a production container when a compatible debug image can be used.

## 9. Verifying What the JVM Sees

Do not look solely at manifest configuration. Inspect from the runtime process itself.

### 9.1. Checking JVM Version and System Settings

~~~shell
java -version
java -XshowSettings:system -version
~~~

On supporting JDKs, `-XshowSettings:system` can display system/container metrics. Output depends on the JDK and OS. If the option is unsupported, use flags and OS/cgroup inspection.

### 9.2. Unified Logging for Container Detection

On JDKs with Unified Logging and matching container tags:

~~~shell
java -Xlog:os+container=info -version
~~~

You can increase verbosity during investigation:

~~~shell
java -Xlog:os+container=trace -version
~~~

Check supported tags/levels:

~~~shell
java -Xlog:help -version
~~~

Do not assume this syntax runs on every JDK 8 or every vendor build. Unified Logging began in JDK 9; container logging tags depend on the runtime's container support.

### 9.3. Checking a Running Process

~~~shell
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> VM.info
~~~

Some diagnostic commands may vary across JDKs. If attach is denied, check user, PID namespace, container permissions, and attach mechanism. Do not treat an attach failure as proof that the JVM lacks container support.

### 9.4. Checking from Java Code

~~~java
public final class ContainerView {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();

        System.out.println(
            "availableProcessors=" + runtime.availableProcessors()
        );
        System.out.println(
            "maxHeap=" + runtime.maxMemory()
        );
        System.out.println(
            "totalHeap=" + runtime.totalMemory()
        );
        System.out.println(
            "freeHeap=" + runtime.freeMemory()
        );

        System.out.println("os.name=" + System.getProperty("os.name"));
        System.out.println("os.version=" + System.getProperty("os.version"));
        System.out.println("os.arch=" + System.getProperty("os.arch"));
        System.out.println("java.runtime.version=" +
            System.getProperty("java.runtime.version"));
        System.out.println("java.vendor=" +
            System.getProperty("java.vendor"));
    }
}
~~~

`maxMemory()` approximates the max heap used by the JVM; it is not the container memory limit. `availableProcessors()` is the processor count exposed by the JVM to Java code; it is not a measure of current CPU usage.

### 9.5. Comparing with Cgroups

On Linux, read the cgroup path and files of the exact process:

~~~shell
cat /proc/<pid>/cgroup
cat /proc/<pid>/mountinfo
~~~

Then read the memory/CPU files in the corresponding cgroup directory. If the JVM is inside a nested cgroup, check parent limits as well.

Do not compare `java -XshowSettings:system` from a shell process with the cgroup path of a Java process if they reside in different namespaces or cgroups.

## 10. Diagnosing Common Scenarios

### 10.1. JVM Reports 32 CPUs in a Container with a 2-CPU Quota

Possibilities:
- Older JDK build or one without container support.
- `UseContainerSupport` is disabled.
- Cgroup path/mount is not recognized by the JVM.
- `ActiveProcessorCount` override.
- Runtime cannot read quota or cpuset.
- Container limit is set on a parent cgroup.

Workflow:
1. Record full `java -version` and vendor.
2. Check `UseContainerSupport`.
3. Check `ActiveProcessorCount`.
4. Read `/proc/self/cgroup` and `mountinfo`.
5. Read `cpu.max` or v1 quota/period at the right hierarchy level.
6. Compare `Runtime.availableProcessors()`.
7. Test a JDK build with appropriate support or a controlled override.
8. Benchmark GC/JIT/pool behavior after the change.

### 10.2. Heap Max Exceeds Container Memory Limit

Possibilities:
- Container support is not active.
- JDK cannot read the cgroup memory limit.
- `UseContainerSupport` is disabled.
- Explicit `Xmx` exceeds the limit.
- Inappropriate `MaxRAMPercentage` or `MaxRAM` override.
- Container limit is at a parent cgroup.
- Process runs in a different environment than where checks were performed.

Check:
- `Runtime.maxMemory()`.
- `VM.flags -all`.
- `memory.max` or `memory.limit_in_bytes`.
- `memory.current`/`peak`.
- NMT and direct buffers.
- Image/JDK build.

The solution may be using an appropriate JDK build, fixing flags, or lowering `Xmx` to leave native headroom. Do not just reduce heap while ignoring sources of native memory.

### 10.3. JVM Sees 2 CPUs but Service Experiences CPU Throttling

`availableProcessors()` does not reflect quota already exhausted within a period. The JVM may see 2 CPUs while cgroup throttling still prevents threads from running continuously.

Check:
- CPU quota and period.
- Throttled periods/time.
- CPU usage.
- Node contention.
- JIT compiler activity.
- GC worker count.
- Request concurrency.

Do not increase thread pools if the bottleneck is quota. You may need to adjust CPU limit, concurrency, or algorithms.

### 10.4. Heap Is Low but Container Is OOMKilled

This is typically a sign of off-heap memory or cgroup accounting:
- Direct buffers.
- Metaspace.
- Thread stacks.
- JNI/native libraries.
- Mapped files.
- File cache/kernel memory.
- Sidecars/other processes.

Read RSS/PSS, cgroup `memory.stat`, NMT, `BufferPoolMXBean`, and container metrics. Heap metrics do not represent total memory.

### 10.5. Runs Locally but Container Fails to Start

Possible causes:
- Container userland lacks a native dependency.
- Permissions or read-only filesystem.
- Wrong-architecture native library.
- JVM perceives lower memory and fails with startup OOM.
- CPU quota too low causing startup probe timeout.
- JDK vendor/build differs from local environment.

Record image digest, JDK build, OS/userland, cgroups, and the full startup exception chain.

## 11. Container Awareness and JVM Components

### 11.1. Garbage Collector

The CPU count perceived by the JVM can influence the number of GC workers and concurrent threads. If the JVM thinks there are more CPUs than reality:
- Parallel GC work may contend for CPU.
- Concurrent marking may be throttled.
- Pauses and cycle durations may increase.
- Request threads and GC workers compete for the same quota.

If the JVM sees too few CPUs:
- GC parallelism may be low.
- Throughput may drop.
- Pauses may be longer for workloads needing parallel work.

Do not set `ParallelGCThreads` or `ConcGCThreads` arbitrarily. First verify `availableProcessors`, collector, CPU quota, and GC logs.

### 11.2. JIT Compiler

The JIT compiler uses CPU to profile and compile methods. Low CPU quota can cause:
- Compilation queues to grow.
- Extended warm-up.
- Slow startup-to-steady-state transition.
- Compiler threads competing with application threads for CPU.

A long-running service can amortize JIT cost; a short-lived job may finish before optimizations pay off. Container CPU limits must be factored into benchmarks.

### 11.3. ForkJoinPool and Framework Defaults

Some APIs use `availableProcessors()` to compute parallelism. If the JVM reports host CPU count inside a small container:
- Parallel streams may create too many workers.
- `ForkJoinPool.commonPool` may have inappropriate parallelism.
- Frameworks may choose overly large event loop/worker counts.
- CPU contention and context switching increase.

Inspect actual pool configurations. Do not assume every executor automatically follows container limits or `ActiveProcessorCount`.

### 11.4. Thread Stacks and PID Limits

A container can be constrained by a PID/thread count limit. The JVM may throw `unable to create native thread` even when heap still has ample memory.

Check:
- `pids.current` and `pids.max` on cgroup v2.
- JVM thread count.
- `Xss`.
- Executor pool sizes.
- Native stack memory.
- Process limits and runtime policies.

CPU/memory container awareness does not automatically solve PID limits or thread leaks.

## 12. Kubernetes Resource Requests and Limits

Kubernetes declares CPU/memory requests and limits, which the container runtime/node then enforces via platform mechanisms.

### 12.1. CPU Request and CPU Limit

- CPU request serves scheduling and affects relative allocation/QoS.
- CPU limit is typically enforced by the runtime via quota.
- CPU request is not equivalent to CPU quota.
- If no CPU limit is set, the container may have no hard quota cap, yet still contend for node CPU.

Example:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "2"
    memory: "3Gi"
~~~

The JVM must be checked to see how it perceives CPU limit, cpuset, or host CPU. Do not infer `availableProcessors` solely from `request`.

### 12.2. Memory Request and Memory Limit

- Memory request serves scheduling and QoS.
- Memory limit is typically a cgroup hard limit.
- Request is not a hard cap.
- Memory limit is not `Xmx`.

If `Xmx` is close to the memory limit, native memory can cause the process to be `OOMKilled`. Leave headroom based on actual peak usage.

### 12.3. CPU Throttling and Probe Failures

A low CPU limit can slow startup or health endpoints. If a liveness probe is too tight, kubelet may restart the container while the JVM is throttled or performing GC/JIT work.

Correlate:
- Probe timeout/period/failureThreshold.
- CPU throttled time.
- GC pauses.
- Startup duration.
- Request latency.
- CPU requests/limits.

Do not increase probe thresholds merely to mask an inappropriate CPU limit; nor should you raise the CPU limit if the true bottleneck is a deadlock or dependency outage.

## 13. Container Awareness Verification Workflow

Use this workflow when moving an application to containers or upgrading the JDK.

1. **Record runtime identity:** JDK vendor, full version/build, OS, architecture, and image digest.
2. **Identify platform:** Linux, Windows container, Docker Desktop, WSL2, or another environment.
3. **Identify cgroup:** v1/v2, process path, mount layout, and parent hierarchy if on Linux.
4. **Read CPU limits:** quota/period, cpuset, and weight/shares.
5. **Read memory limits:** hard limit, high threshold, current usage, and parent limits.
6. **Check JVM flags:** `UseContainerSupport`, `ActiveProcessorCount`, `MaxRAMPercentage`, `Xms`/`Xmx`.
7. **Read JVM-visible values:** `Runtime.availableProcessors()` and `Runtime.maxMemory()`.
8. **Compare sources:** cgroups, OS tools, JVM settings, and Kubernetes/container configuration.
9. **Check internal parallelism:** GC threads, compiler threads, `ForkJoinPool`, and framework pools.
10. **Check memory budget:** heap, Metaspace, code cache, direct buffers, stacks, native libraries, and cgroup accounting.
11. **Benchmark:** startup, warm-up, throughput, latency, GC, CPU throttling, and peak memory.
12. **Change one factor:** JDK build, flags, CPU/memory limits, or pool sizes.
13. **Re-verify:** same workload, same image, same resource constraints, and same node conditions.
14. **Document supported configuration:** verified JDK/OS/cgroup combinations and flags.

## 14. Practical Examples

### 14.1. Older JDK Sees Host CPUs

Environment:
- Node has 32 logical CPUs.
- Container CPU quota is equivalent to 2 CPUs.
- JVM returns `availableProcessors()` as 32.
- Framework creates large pools based on processor count.

Impact:
- Many runnable threads.
- CPU throttling increases.
- Context switching and queueing increase.
- p99 latency degrades even though CPU quota did not change.

Investigation:
1. Verify JDK build and container support.
2. Read cgroup CPU quota and cpuset.
3. Check `UseContainerSupport` and `ActiveProcessorCount`.
4. Upgrade to a supporting build or apply an intentional override.
5. Re-measure pool size, GC/JIT threads, and p99.

### 14.2. Heap Ergonomics Exceeds Container Memory

Environment:
- Container memory limit is 2 GiB.
- JVM max heap is chosen close to the host memory base.
- Process also needs direct buffers, Metaspace, and thread stacks.

Impact:
- Cgroup memory climbs to the limit.
- Kernel reclaim or OOM kill.
- Application logs may have no `Java heap space` error.

Investigation:
1. Check JVM max heap.
2. Verify cgroup memory limit.
3. Check `UseContainerSupport`.
4. Check `Xmx`/`MaxRAMPercentage` overrides.
5. Calculate native headroom.
6. Choose a lower max heap and benchmark.

### 14.3. Docker Desktop Differs from Linux Production

Environment:
- Developer uses macOS and Docker Desktop.
- Production uses Linux nodes with cgroup v2.
- Container image is identical, yet JVM-visible CPU/memory differ.

Impact:
- Startup time and heap ergonomics differ.
- CPU throttling differs.
- Local benchmarks do not accurately predict production.

Investigation:
1. Record Docker Desktop VM resource limits.
2. Read cgroup files inside the local container.
3. Record JDK build and `availableProcessors()`.
4. Capture cgroup metrics in production.
5. Benchmark with the same quota/limit and architecture whenever possible.

### 14.4. Container Running on ARM64

Environment:
- Image manifest includes `linux/arm64` and `linux/amd64`.
- Java bytecode is identical.
- JNI library packages only the `amd64` binary.

Impact:
- JVM starts, but the native dependency fails to load on ARM64.
- `UnsatisfiedLinkError` or loader architecture error.

Investigation:
1. Confirm image architecture.
2. Inspect the native library with `file`/`readelf`.
3. Check whether the JAR has an ARM64 variant.
4. Build/publish the native artifact for the right architecture.
5. Run functional tests inside an actual ARM64 image.

Container awareness does not fix a wrong-architecture native binary. That is a separate compatibility dimension to verify.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| The JVM always sees container CPU and RAM | Depends on JDK/build, OS, cgroups, and flags |
| Same Java major version has identical behavior | Vendor patches and backports can differ |
| JDK 8 never has container support | Some updates/vendors backported it |
| Cgroup v1 and v2 use the same files | File layout and semantics differ |
| CPU shares/weight is a hard CPU quota | Shares/weight is a relative weight |
| `availableProcessors` is current CPU usage | It is the processor count exposed by the JVM, not utilization |
| `ActiveProcessorCount` changes real quota | It only overrides the processor count the JVM uses |
| `MaxRAMPercentage` is the percentage of container memory for the whole process | It affects heap ergonomics; native memory still needs headroom |
| Setting `Xmx` equal to memory limit is safe | Can OOM kill due to native memory and cgroup accounting |
| Host free memory tells how much the container has left | Must read cgroup limit/current and hierarchy |
| Windows containers use Linux cgroup files | Windows uses different resource management mechanisms |
| Docker Desktop on macOS behaves like a native macOS process | Linux containers run inside a Linux VM |
| New JDKs always read every cgroup properly | Must verify kernel, hierarchy, vendor, and runtime |
| Container awareness automatically handles autoscaling | Autoscaling belongs to the orchestrator, not the JVM |
| JVM seeing 2 CPUs means 2 CPUs are always available | Quota, throttling, and node contention still apply |
| Heap metrics represent total container memory | Native, direct, stacks, file cache, and sidecars are also accounted across scopes |

## 16. Key Takeaways

- Container awareness helps the JVM use container CPU/memory information in certain runtime ergonomics.
- Host resources, container limits, and JVM-visible resources are three distinct scopes.
- HotSpot container support on Linux was introduced in JDK 10; some JDK 8 updates/vendors backported it.
- Cgroup v1 and v2 have different file layouts; upstream HotSpot supports cgroup v2 in newer JDKs starting at JDK 15, though vendors may backport.
- Always record full JDK vendor/version/build, OS, kernel, cgroup version, and JVM flags.
- Cgroup v1 typically uses `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `cpuset.cpus`, and `memory.limit_in_bytes`.
- Cgroup v2 typically uses `cpu.max`, `cpuset.cpus.effective`, `memory.max`, `memory.current`, and `memory.events`.
- Parent cgroup limits and nested hierarchies can affect effective resources.
- CPU quota is a time-based limit; CPU shares/weight is a relative weight.
- `Runtime.availableProcessors()` reports the processor count exposed by the JVM, not CPU usage.
- `ActiveProcessorCount` overrides the JVM-visible processor count but does not change quota/cpuset.
- `MaxRAMPercentage` and `Xmx` control heap sizing, not total process/container memory.
- Windows containers, Docker Desktop, and WSL2 have different resource visibility than native Linux cgroups; verify on the actual runtime.
- CPU count affects GC/JIT and some framework pools; tuning must be based on throttling and benchmarks.
- Low heap usage does not rule out container OOM caused by direct buffers, Metaspace, stacks, native libraries, or cgroup accounting.
- Verify using JVM flags/settings, `availableProcessors()`, `Runtime.maxMemory()`, cgroup files, and platform metrics.
- Do not rely on a single flag or metric to conclude container awareness works properly.
- Benchmark with the exact JDK, OS, architecture, cgroup version, CPU quota, memory limit, and production-like workload.

When deploying a JVM in a container, verify resources from the process itself and cross-check against cgroups or the operating system's limiting mechanism. Only after knowing how much CPU and memory the JVM actually sees can you choose appropriate heap, thread pool, and GC settings. Repeat verification when upgrading the JDK, changing the base image, changing cgroup version, or moving between Linux, Windows, Docker Desktop, and WSL2.

## References

- JEP 8182070 — Container Awareness: https://openjdk.org/jeps/8182070
- Java launcher and JVM options: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- HotSpot VM options: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- Linux cgroup v2 documentation: https://docs.kernel.org/admin-guide/cgroup-v2.html
- Linux cgroup v1 documentation: https://docs.kernel.org/admin-guide/cgroup-v1/
- Kubernetes resource management for Pods and containers: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/
- Docker resource constraints: https://docs.docker.com/engine/containers/resource_constraints/
- Docker Desktop resource settings: https://docs.docker.com/desktop/settings-and-maintenance/settings/
- OpenJDK JDK 15 release notes: https://jdk.java.net/15/release-notes
