# UseContainerSupport and Java Resource Limit Detection in Containers

## 1. The Practical Problem: Strong Host, Small Container CPU Allocation

A physical server may have 32 logical CPUs and 128 GiB of RAM, while a container running a Java application on it is configured with only **1.5 CPUs** and **512 MiB of RAM**. If the JVM calculates worker counts and heap size based on total host resources, it may spawn too many threads, increase CPU contention, suffer **CPU throttling**, or choose an unreasonable heap size relative to the memory limit.

**UseContainerSupport** is a HotSpot feature that helps the JVM recognize container resources via **Linux cgroups**. Starting in **Java 10**, HotSpot improved how it perceives CPU and memory allocated to Docker processes, rather than relying solely on host configuration. The associated flag is **`-XX:+UseContainerSupport`**; on supported modern Linux HotSpot releases, this feature is **enabled by default**.

This lesson focuses on the topic **"UseContainerSupport and resource limit detection"** under **"CPU in containers"**. We need to distinguish four layers of information:

1. **Orchestrator configuration**: Docker `--cpus`, Kubernetes CPU `requests` and `limits`.
2. **Limits enforced by the Linux kernel**: cgroup quota, period, cpuset, and CPU affinity.
3. **Values detected by the JVM**: `Runtime.getRuntime().availableProcessors()`, JVM ergonomic options.
4. **Actual performance**: CPU usage, throttling, worker count, throughput, and response latency.

**Important:** the JVM **reads** limits and adjusts defaults; `UseContainerSupport` **does not grant CPUs, does not change CPU quota, and does not guarantee zero throttling**.

### Learning Objectives

- Understand the behavior of `-XX:+UseContainerSupport` and `-XX:-UseContainerSupport` on modern Linux HotSpot.
- Know the Java 10, JDK 15, and JDK 19 milestones related to container awareness and why old algorithms should not be applied blindly.
- Distinguish CPU **quota/period**, **cpuset/affinity**, and **shares/weight**.
- Explain why a CPU quota of **1500m** may correspond to **2 active processors** in the JVM while the kernel still enforces **1.5 CPU time**.
- Use `-XX:ActiveProcessorCount=N` intentionally and understand its scope.
- Inspect JVM-detected values with Java APIs, `-XshowSettings:system`, and `-Xlog:os+container=trace`.
- Distinguish CPU `request` and `limit` in Kubernetes.
- Understand the impact of effective processor count on GC, JIT, `ForkJoinPool`, and application thread pools.
- Know why a cgroup memory limit differs from `Runtime.maxMemory()` and `-Xmx`.
- Practice with a Java 17+ program with stdout verified on OpenJDK 24.

## 2. The Java 10 Milestone and Changes Still Relevant in Modern JDKs

Oracle **JDK 10 Release Notes** introduced a set of improvements for Docker. They include:

| Feature | Role | Current Status |
| --- | --- | --- |
| **JDK-8146115** | Improve container detection and use Docker/Linux resource configuration. | Core idea still applies. |
| **`-XX:+UseContainerSupport`** | Enable cgroup-based CPU/memory detection. | Supported and enabled by default on modern Linux HotSpot. |
| **`-XX:-UseContainerSupport`** | Disable container detection. | Still exists, though usually should not be disabled in production containers. |
| **`-XX:ActiveProcessorCount=N`** | Specify the number of active processors the JVM uses in ergonomic calculations. | Continues to be supported. |
| **`-XX:InitialRAMPercentage`, `MaxRAMPercentage`, `MinRAMPercentage`** | Control certain default heap calculations based on JVM-visible RAM. | Continue to be useful, considering native-memory overhead. |

However, a Java 10 lesson **must not assume 2018 implementation details remain identical in 2026**:

- **JDK 15** added **cgroups v2** support for HotSpot. Some older branches received the feature via backport updates; check the exact build.
- **JDK 19** changed the active processor count calculation: HotSpot **ignores CPU shares by default** when determining processor count, because shares/weight represent CPU contention weight rather than a hard CPU cap.
- **JDK 21, 25, 26** continue to provide Linux container awareness, along with improvements for cgroups, affinity, quotas, and environment-specific bugs. Do not treat details/bugs of an old JDK build as a contract for all new JDKs.

**Version conclusion:** learn the **purpose** of Java 10, but when calculating CPUs on modern JDKs, prioritize documentation for the exact **JDK vendor and update build**. In particular, do not use the old formula `cpu.shares / 1024` to determine the effective CPU count of Java 25/26.

## 3. Why Separate Kernel Resource Limits from JVM Resource Detection?

Mechanism diagram:

~~~text
HOST: many logical CPUs and large RAM
                      |
                 Linux kernel
                      |
         +------------+--------------+
         | cgroups / CPU scheduling   |
         | CPU quota + period         |
         | cpuset / affinity          |
         | memory limits              |
         +------------+--------------+
                      |
              Container / Pod
          cpu.limit = 1500m (1.5 CPU)
          memory.limit = 512 MiB
                      |
       HotSpot container detection
             UseContainerSupport
                      |
        +-------------+-------------+
        |                           |
   Effective CPU count        Effective memory basis
        |                           |
   Runtime.availableProcessors  Heap ergonomic sizing
   GC/JIT/ForkJoin defaults      MaxRAMPercentage
        |                           |
              Java application
~~~

**Cgroup** is the Linux kernel mechanism for managing resources. Docker/Kubernetes set the configuration; the kernel enforces the limits. The JVM observes the constraints it is permitted to see and picks configurations.

An example:

~~~text
CPU quota = 150000 microseconds
CPU period = 100000 microseconds
Average CPU budget = 1.5 CPUs
~~~

The container's threads can run concurrently on two or more logical CPUs during part of a period, and then get **throttled** by the kernel once they exhaust CPU time before the period ends. That is a **CPU time** limit, not a "1.5 core" reserved in hardware.

The JVM may report `availableProcessors=2` because the API returns an **integer** and sizing rules may round the quota up. That **does not raise the quota to 2 CPUs**.

### 3.1. There Are Four Different Numbers

| Quantity | Example | How to use |
| --- | --- | --- |
| Host CPU topology | 32 logical CPUs | Describes the host, not the container's entitlement. |
| Average CPU quota | 1.5 CPU time | Used by the kernel to throttle when quota is hit. |
| JVM-reported active processors | 2 | Input for sizing heuristics and application APIs. |
| Current CPU usage | 0.8 CPU or dashboard ratio | Measured only by metrics over a time interval. |

Do not equate **quota**, **processor count**, and **usage**. All three can be true simultaneously while carrying different meanings.

## 4. CPU Quota and Period: Reading Hard Limits Properly

Cgroups v2 uses the `cpu.max` file with two values:

~~~text
150000 100000
~~~

In this illustrative configuration:

- First number is **CPU quota = 150000 microseconds**.
- Second number is **CPU period = 100000 microseconds**.
- Quota/period ratio equals **1.5 CPUs**.

In cgroups v1, similar information typically appears in:

~~~text
cpu.cfs_quota_us
cpu.cfs_period_us
~~~

**Do not** confuse `150000` microseconds of CPU time with 150000 microseconds of **actual elapsed runtime of a single specific thread**. When multiple threads use CPU in parallel, total CPU time is consumed faster than elapsed wall-clock time.

### 4.1. Unlimited Quota Case

A cgroups v2 file may contain:

~~~text
max 100000
~~~

`max` means **there is no CPU quota configured at that cgroup level**. It **does not** prove the process has permission to use all host CPUs, because there are still:

- CPU affinity/cpuset.
- Parent cgroup quota (hierarchy).
- Runtime policies and host-level limits.
- CPU contention with other workloads.

If you want to know how many CPUs the JVM considers available, ask the JVM itself, **not just by reading `cpu.max`**.

### 4.2. What Is CPU Throttling?

Cgroups v2 has a `cpu.stat` file with common fields:

~~~text
nr_periods
nr_throttled
throttled_usec
~~~

`nr_throttled` reflects the number of periods with throttling, and `throttled_usec` reflects recorded duration, depending on the system/kernel. For analysis, **measure counter differences over a time interval**, rather than taking a single cumulative value and inferring latency for one request.

Cgroup limits **do not** prevent an application from creating many threads; they limit the actual CPU time allowed to be used. Therefore, setting too many CPU-bound workers can saturate the CPU quota and increase latency.

## 5. Cpuset and CPU Affinity: Limiting Where the Process Can Run

Another mechanism restricts a process to run on a specific set of logical CPUs, for example:

~~~text
cpuset.cpus.effective = 2-3
~~~

Here, the process is only allowed to run on logical CPUs 2 and 3 per the effective cpuset, assuming no other constraints. That is **2 schedulable logical CPUs**, not necessarily **2 exclusively guaranteed CPUs**.

Distinguish:

- **Cpuset/affinity**: restricts **which CPUs** the process can run on.
- **Quota/period**: restricts **total CPU time** usable within each period.
- **CPU weight/shares**: affects **contention weighting** when cgroups compete for CPU.

A container can simultaneously have `cpu.max` limiting it to 1 CPU while being allowed to run on 8 logical CPUs by cpuset. Conversely, a cpuset of only 2 logical CPUs can limit usable processors even if the quota grants 4 CPUs.

**Remember:** The value computed by the JVM is typically constrained by **CPU affinity and quota**, but precedence and details of handling these limits are **HotSpot/JDK details**, not a Java SE formula guaranteed to be identical on every platform.

## 6. CPU Shares/Weight: No Longer a Default Input Like Java 10

A misconception found in many older documents is treating CPU shares as allocated CPU count.

**Cgroups v1:** `cpu.shares` is a relative weight.

**Cgroups v2:** `cpu.weight` plays a similar role in scheduling.

A container with a lower weight may receive a smaller share of CPU time when competing for resources, but if CPU is idle, it **is not necessarily capped at a fixed number of cores**. Thus weight/shares are **not CPU quota**.

According to the Oracle **JDK 19 release notes**, HotSpot no longer uses CPU shares by default to compute active processor count. The reason is that the previous interpretation could cause the JVM to use **fewer threads than actually available CPUs**, causing underutilization.

### 6.1. Implications for Kubernetes Requests

A deployment with:

~~~yaml
resources:
  requests:
    cpu: "500m"
~~~

and **no CPU limit** does not mean the container is always capped at 0.5 CPU. The request is used by the scheduler for placement and affects resource weighting per the runtime, but does not impose a hard quota on its own. On JDK 19+, HotSpot does not by default treat this request/weight as a CPU limit for deriving `availableProcessors()`.

**Wrong:** "request is 500m so HotSpot must report 1 processor."

**Right:** Check **CPU limit/quota**, **cpuset**, **affinity**, JVM flags, and real data; without a hard limit, the JVM may see many processors.

### 6.2. Do Not Re-Enable Legacy Calculation to Fix Every Problem

A historical option once provided to restore using CPU shares has been marked deprecated. For new systems, **using it as a default policy is not recommended**; rely on CPU limits, thread-pool tuning, and `ActiveProcessorCount` when genuinely needed.

## 7. `-XX:+UseContainerSupport`: What Does HotSpot Do?

In supported Linux HotSpot, the **`UseContainerSupport` flag defaults to true** and lets the JVM derive appropriate CPU and memory numbers from the container environment.

~~~text
-XX:+UseContainerSupport     enable container awareness (Linux HotSpot)
-XX:-UseContainerSupport     disable container awareness
~~~

**Practical effects can include:**

- `Runtime.getRuntime().availableProcessors()` reflects effective processor count instead of purely host count.
- Ergonomic sizes of some GC/JIT/ForkJoin thread pools reflect the JVM-detected CPU value.
- Heap ergonomic calculations can be based on the container memory limit.
- Java diagnostic commands can display container/cgroup information.

**Does not guarantee:**

- Every JVM implementation supports this flag.
- The JVM automatically scales every thread pool the application created.
- Every JDK update handles cgroups v1/v2 and hierarchies identically.
- Enabling the flag eliminates CPU throttling.
- Enabling the flag makes `Runtime.maxMemory()` equal the cgroup memory limit.
- The kernel turns requests into CPU quota when only requests exist.
- Applications can access all cgroup metrics via portable Java SE APIs.

### 7.1. Supported Platforms

**Oracle JDK 25 `java` command docs explicitly note `UseContainerSupport` is Linux-only.** In our tested Windows JDK 24.0.2 environment, `-XX:-UseContainerSupport` reported `Unrecognized VM option`.

Therefore:

- On **Linux containers**, inspect the flag and cgroup logs.
- On **Windows/macOS**, do not treat missing the flag as a Java language bug; Linux cgroup mechanisms do not exist on those OSes.
- Even though Windows can run Docker Desktop, a JVM **running directly on the Windows host** differs from a JVM **running inside a Linux container**.

### 7.2. Should You Disable `UseContainerSupport` to Speed Up?

Usually **no**. On a Linux container, disabling it can cause the JVM to use host info instead of container info for worker/heap defaults, worsening oversubscription or memory pressure.

Disable it only if you already understand:

1. Which specific JDK bug/behavior needs to be worked around.
2. What the actual CPU/memory limits are.
3. How you plan to configure CPU/heap manually.
4. Benchmarks and a rollback plan.
5. The flag's effect on real workloads.

**Do not experiment in production without a plan**, especially when the container has a low memory limit.

## 8. `-XX:ActiveProcessorCount=N`: Overriding the CPU Count the JVM Sees

The flag:

~~~text
-XX:ActiveProcessorCount=2
~~~

tells HotSpot to use **2** active processors in relevant internal calculations. It continues to be documented by Oracle in modern JDKs and is accepted **even when `UseContainerSupport` is disabled** on a supported platform.

However, this flag **does not change**:

- CPU cgroup quota/period.
- Cpuset/CPU affinity managed by the kernel.
- Kubernetes CPU requests/limits.
- CPU frequency or physical core count.
- Absolute thread counts of every library/framework.
- The possibility of CPU throttling.

If a container has a **1 CPU** quota, setting `-XX:ActiveProcessorCount=8` **does not give it 8 CPUs**. On the contrary, the JVM/application may schedule more workers and suffer CPU contention/throttling.

### 8.1. Useful Cases

An override can be used when:

- You need to reduce default parallelism in a service with specific resource constraints.
- Running multiple JVMs in the same environment and needing to partition the CPU budget per process.
- Running benchmarks requiring a controlled CPU ergonomic count.
- The JVM on a specialized system detects CPU affinity/quota inappropriately and a verified configuration workaround exists.

Do not use one fixed number across all images/deployments if CPU limits vary by environment. A hardcoded configuration can become stale when Kubernetes resources are updated.

## 9. Why Can a 1.5 CPU Quota Make the JVM Report 2 Processors?

Suppose:

~~~text
cpu.max = 150000 100000
cpuset allows at least 2 logical CPUs
ActiveProcessorCount not explicitly set
~~~

A common rule for converting quota to processor count is **rounding up**:

~~~text
CPU budget = 150000 / 100000 = 1.5
Effective integer quota count = ceil(1.5) = 2
~~~

Because `Runtime.availableProcessors()` returns `int`, the JVM may report **2**. Yet the OS still enforces the **1.5 CPU time** quota. Within the same period, CPU-bound threads exhausting the quota will be throttled if there is no extra CPU budget.

Conceptual example table (assuming sufficiently wide affinity and no override):

| CPU quota/period | CPU budget | Integer quota estimate |
| --- | --- | --- |
| `50000 / 100000` | 0.5 CPU | 1 |
| `100000 / 100000` | 1 CPU | 1 |
| `150000 / 100000` | 1.5 CPUs | 2 |
| `200000 / 100000` | 2 CPUs | 2 |
| `350000 / 100000` | 3.5 CPUs | 4 |

This is a **rule explaining common HotSpot behavior**, not measured output on a specific container or a Java SE contract forcing every JVM to return the exact table. The final value also depends on cpuset/affinity, cgroup hierarchy, runtime flags, and JDK release.

### 9.1. A 0.5 Quota Does Not Mean the JVM Returns 0

The JVM needs a **positive** processor count for sizing. With a 0.5 CPU quota, it may choose 1 active processor, though the container remains capped in corresponding CPU time. This is why `availableProcessors()` **is not an API returning a fractional CPU entitlement**.

### 9.2. If Quota Exceeds Cpuset

Suppose the quota grants 4 CPUs, but CPU affinity only lets the process run on 2 logical CPUs. The number of processors actually usable cannot exceed the set of CPUs allowed by affinity. Thus you cannot simply read quota and report "the JVM has 4 CPUs."

## 10. Java APIs to Inspect the JVM-Detected Processor Count

Public API:

~~~java
int processors = Runtime.getRuntime().availableProcessors();
~~~

A related API via `java.lang.management`:

~~~java
int processorsFromMxBean =
        java.lang.management.ManagementFactory
                .getOperatingSystemMXBean()
                .getAvailableProcessors();
~~~

In HotSpot, the two numbers usually match because both describe the processors the JVM sees as available. However, **agreement between the two APIs** is not proof that cgroups were read successfully — if the JVM runs on a host without a container, they still return a value.

**Do not use** `jdk.internal.platform.Metrics` as a stable Java SE application API. It is an internal API, subject to change, and typically blocked by module encapsulation. In portable applications, use public APIs; for cgroup diagnostics, use JVM diagnostic tools and OS metrics.

## 11. Standalone Runnable Java 17+ Example, Verified Stdout

Create the file **`ContainerCpuProbe.java`**:

~~~java
import java.lang.management.ManagementFactory;
import java.util.concurrent.ForkJoinPool;

public class ContainerCpuProbe {
    public static void main(String[] args) {
        int cpus = Runtime.getRuntime().availableProcessors();
        int mxBeanCpus =
                ManagementFactory.getOperatingSystemMXBean()
                        .getAvailableProcessors();
        int workers = Math.max(1, Math.min(8, cpus));

        System.out.println("availableProcessors=" + cpus);
        System.out.println("mxBeanProcessors=" + mxBeanCpus);
        System.out.println("workerBudget=" + workers);
        System.out.println("commonPoolParallelism=" +
                ForkJoinPool.getCommonPoolParallelism());
    }
}
~~~

**Description:**

- `availableProcessors`: number of CPUs reported by the JVM.
- `mxBeanProcessors`: corresponding CPU count from `OperatingSystemMXBean`.
- `workerBudget`: **self-defined heuristic in the demo application**, picking at least 1 and at most 8; not a hard limit enforced by the JVM on all code.
- `commonPoolParallelism`: current parallelism level of the `ForkJoinPool` common pool. In the test environment, the default is `max(1, cpus - 1)`; this can differ when JVM/system properties are configured explicitly.

### 11.1. Compilation

~~~bash
javac -encoding UTF-8 ContainerCpuProbe.java
~~~

The program uses only Java SE public APIs, requiring no Maven/Gradle or dependencies.

### 11.2. Running with 2 Active Processors

~~~bash
java -XX:ActiveProcessorCount=2 ContainerCpuProbe
~~~

**Actual stdout, verified on OpenJDK 24.0.2 on Windows:**

~~~text
availableProcessors=2
mxBeanProcessors=2
workerBudget=2
commonPoolParallelism=1
~~~

### 11.3. Running with 4 Active Processors

~~~bash
java -XX:ActiveProcessorCount=4 ContainerCpuProbe
~~~

**Actual stdout:**

~~~text
availableProcessors=4
mxBeanProcessors=4
workerBudget=4
commonPoolParallelism=3
~~~

### 11.4. Running Without Override

~~~bash
java ContainerCpuProbe
~~~

The result is **environment-dependent** and must not be copied as a fixed value. The Windows JDK 24 test machine reported `28` available processors, `28` for MXBean, `workerBudget=8`, and `commonPoolParallelism=27`. In a Linux container, values may be lower depending on quota/cpuset.

**Important QA point:** The two override tests compiled and exited with code 0. They **verify the `ActiveProcessorCount` flag**, not Linux cgroup detection. The cgroup verification section below is a separate procedure that must be run inside a real Linux container.

## 12. Diagnosing Container JVMs on Linux with Current Tools

### 12.1. Inspect JDK Build and Flags

~~~bash
java -version
java -XX:+PrintFlagsFinal -version | grep UseContainerSupport
java -XX:+PrintFlagsFinal -version | grep ActiveProcessorCount
~~~

The line `UseContainerSupport = true` on Linux HotSpot means the feature **is enabled**. That alone is insufficient to conclude the JVM sees the right quota. There may be `-XX:ActiveProcessorCount` in the entrypoint or `JAVA_TOOL_OPTIONS` causing the JVM result to differ from the cgroup number.

### 12.2. Print OS/Container Information

~~~bash
java -XshowSettings:system -version
~~~

On Linux HotSpot with container metrics, the output typically contains an **Operating System Metrics** section with cgroup information, CPU quota/period, effective processors, cpuset, memory limit, and other fields depending on the JDK.

If you see `No metrics available for this platform`, check:

- Is the JVM running **on Linux or Windows/macOS**?
- Does the JDK version support this cgroups version?
- Are procfs/sysfs/cgroup mounts available?
- What are the process's permissions and namespaces?
- Are you running a JVM implementation other than HotSpot?

Do not automatically label it a "JVM bug" when no metrics appear on an OS that does not support Linux cgroup mechanisms.

### 12.3. Enable Unified Logging for Container Detection

~~~bash
java -Xlog:os+container=trace -version
~~~

According to Oracle Java SE 25 docs, this is the **most detailed** way to obtain container information in Linux HotSpot.

You can try a less noisy level:

~~~bash
java -Xlog:os+container=debug -cp . ContainerCpuProbe
~~~

Cross-check the log with cgroup files and `availableProcessors()`. Specific `os+container` messages **are not an immutable API format**; avoid hardcoding an entire log line across JDK versions.

### 12.4. Cgroups v2: Files Commonly Inspected

In many Linux containers using the unified cgroup hierarchy:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.max
~~~

Meaning:

| File | Purpose |
| --- | --- |
| `cpu.max` | Quota and period; `max` means unlimited quota at that level. |
| `cpuset.cpus.effective` | Logical CPUs actually permitted according to the cpuset hierarchy. |
| `cpu.stat` | CPU time and throttle/period information as supported by the kernel. |
| `memory.max` | Memory limit or `max` if no hard limit is set at that level. |

**The paths above are common mount examples**, not identical on every system. When a process is in a different cgroup subtree or namespace, you may need to inspect `/proc/self/cgroup` and `/proc/self/mountinfo` to find the exact location. Parent cgroups can also set limits.

### 12.5. Cgroups v1: Older Interface Still Encountered in Production Systems

Cgroups v1 uses multiple controllers and different mount paths, with filenames like:

~~~text
cpu.cfs_quota_us
cpu.cfs_period_us
cpu.shares
cpuset.cpus
memory.limit_in_bytes
~~~

On modern JDKs, **do not treat `cpu.shares` as a hard CPU limit**. It is a scheduler weight. Read quota/period and cpuset/affinity, and cross-reference with Java container logs.

## 13. Docker Scenario on Linux for Real Testing

Assuming a Linux host has Docker installed and you have `ContainerCpuProbe.class` compiled with a JDK version no newer than the runtime in the image, you can run:

~~~bash
docker run --rm --cpus=1.5 --memory=512m \
  --mount type=bind,src="$(pwd)",dst=/work \
  -w /work eclipse-temurin:25-jdk \
  java -XshowSettings:system -Xlog:os+container=debug \
       -cp /work ContainerCpuProbe
~~~

**The command above is a Linux/Docker instruction, not a command executed in the Windows test environment.** It requires Docker, a suitable image, bind-mount permissions, and the class file on the host. For CI/production, pin the image digest or explicit build for reproducible results.

Things to observe:

1. Does the container have a CPU quota matching 1.5 and memory limit 512 MiB?
2. Does the JVM detect cgroups v1/v2 and the active limits?
3. What do `availableProcessors()` and MXBean report?
4. Is there an `ActiveProcessorCount` override?
5. Does cpuset/affinity restrict to fewer than 2 CPUs?
6. Does `cpu.stat` show throttling under a CPU-bound workload?

In a scenario with a 1.5 quota, sufficiently wide cpuset, and no override, modern HotSpot **can report 2 active processors**. Final results must be confirmed inside the real container; do not assert that every vendor/JDK/kube-node returns the same number.

### 13.1. Why Do `lscpu` or `nproc` Not Replace JVM Metrics?

`lscpu` describes the system's CPU topology; it can reflect the host more than the container's limits. `nproc` is typically based on available processing units/affinity, and does not necessarily use the same CPU quota conversion rules as HotSpot.

Therefore, compare three sources:

- **OS/cgroup**: quota, period, cpuset, hierarchy, throttle.
- **JVM**: `Runtime.availableProcessors()` and `-XshowSettings:system`.
- **Monitoring**: CPU usage, throttling, p95/p99 latency.

A single source is usually **not enough** to conclude whether the JVM is using resources appropriately.

## 14. Kubernetes: Requests and Limits Have Different Effects

Example resource configuration snippet in Kubernetes:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "256Mi"
  limits:
    cpu: "1500m"
    memory: "512Mi"
~~~

| Field | Meaning |
| --- | --- |
| `requests.cpu: 500m` | Resource request for the scheduler; can affect CPU-sharing priority under contention. |
| `limits.cpu: 1500m` | Average CPU time cap ~1.5 CPUs via cgroup CFS quota in typical configurations. |
| `requests.memory: 256Mi` | Memory amount considered by the scheduler when placing pods. |
| `limits.memory: 512Mi` | Cgroup memory limit, risking OOM kill if exceeded. |

**Do not infer that Java 25 will treat `500m request` as a 0.5 CPU quota.** Since JDK 19, CPU shares/weights do not determine active processor count by default. With a `1500m` limit and sufficiently wide cpuset, the JVM may choose 2.

### 14.1. When There Is No CPU Limit

If only `requests.cpu` is configured, the kernel typically does not place a hard quota from that request. The JVM may report many processors per affinity/cpuset, because the container can actually use CPU when the host is uncontended.

If the service needs fixed parallelism for an SLA or fairness policy, you can configure explicit thread pools or an appropriate `ActiveProcessorCount`, but **not because a request is automatically a CPU limit**.

### 14.2. When CPU Limit Is 1500m but the JVM Reports 2

No contradiction:

- **1.5 CPU limit** is a resource expressed as a **CPU time budget**.
- **2 active processors** is an integer number for JVM ergonomics.
- **CPU throttling** can occur if the workload tries to use more CPU time than the quota.

On Kubernetes, observe `container_cpu_cfs_throttled_periods_total` or equivalent metrics provided by the monitoring system (depending on cgroup version/collector), alongside application latency.

### 14.3. CPU Manager and Cpuset

Some clusters use a CPU Manager policy that can assign exclusive logical CPUs to eligible pods. In that case, the effective cpuset also matters. Do not assume all pods share the same QoS, CPU Manager policy, or cpuset layout.

Analyze **only the cgroup of the exact running container**, rather than taking another pod in the cluster as representative.

## 15. JVM Worker Counts: GC, JIT, ForkJoinPool, and Application

The processor count seen by the JVM can affect:

| Component | Common usage | Limit of inference |
| --- | --- | --- |
| G1/GC | Computes certain parallel GC worker counts. | Actual workers still depend on VM heuristics and flags. |
| Concurrent GC | Worker count for certain concurrent phases. | Not identical to parallel STW workers. |
| JIT compilation | Thread sizing/parallel work in the compiler per VM. | Depends on compiler tier, config flags, and workload. |
| `ForkJoinPool.commonPool()` | Default parallelism. | Can be overridden by system property; does not always equal `activeProcessors`. |
| Parallel streams | Can run on the ForkJoin common pool. | Does not guarantee linear speedup under low quota. |
| Framework thread pools | Some take `availableProcessors` as input. | Also depends on framework config, I/O workload, and application policy. |

### 15.1. Example Application-Chosen Worker Budget

~~~java
int cpus = Runtime.getRuntime().availableProcessors();
int workerBudget = Math.max(1, Math.min(8, cpus));
~~~

This is an **application heuristic**, not a Java rule forcing every service to use 8 as its maximum. For CPU-bound tasks, parallelism usually needs benchmarking under a real quota. For I/O-bound tasks, concurrency higher than the CPU count may be reasonable, but blocking, memory, queues, and downstream dependencies must be considered.

### 15.2. Why Can `ActiveProcessorCount=8` Make a Service Slower?

If the CPU limit is only 1 CPU yet the JVM believes it has 8 active processors, some GC/JIT/ForkJoin operations may initialize more workers. While CPU-bound threads run, the container quickly exhausts its quota, gets kernel-throttled, and increases latency.

**Do not conclude you must always set `ActiveProcessorCount=1`.** Different workloads have different parallelism, I/O, and GC costs. Use CPU quota, throttling metrics, p99, and throughput to choose parameters.

## 16. Container Memory: Related but Must Be Measured Differently from CPU

`UseContainerSupport` also helps HotSpot compute defaults based on the cgroup **memory limit**. For example, if a container has a 512 MiB memory limit, the JVM can pick maximum heap according to `-XX:MaxRAMPercentage`.

Do not confuse:

| Quantity | Meaning |
| --- | --- |
| `memory.max` / cgroup memory limit | Memory limit enforced by the kernel for the container/cgroup. |
| `-Xmx` | Maximum Java heap size. |
| `-XX:MaxRAMPercentage` | Percentage used in JVM heap ergonomic calculation. |
| `Runtime.getRuntime().maxMemory()` | Maximum Java heap reported by the JVM, **not total container RAM**. |
| Metaspace/code cache/threads/direct buffers | Off-heap memory that still contributes to the container footprint. |

Illustrative configuration example:

~~~bash
java -XX:MaxRAMPercentage=60 -jar app.jar
~~~

Do not assert that 60% is optimal or safe for every container. Applications also use native memory; setting heap too close to the memory limit can cause the pod to be **OOM killed** even before the Java heap is full.

If you set:

~~~bash
java -Xmx256m -jar app.jar
~~~

`-Xmx` is configured directly. `UseContainerSupport` still plays a role in CPU detection and other ergonomic decisions; it does not override all explicit JVM options.

### 16.1. CPU Count Cannot Diagnose OOM

A container with `availableProcessors=2` can absolutely be OOM killed. CPU quota and memory limit are two separate resource controllers. When an OOM occurs, inspect heap/native memory, cgroup memory counters, and application allocations, not just `Runtime.availableProcessors()`.

## 17. Diagnostic Procedure When an Application Detects the Wrong CPU Count

### Step 1: Identify the Real JDK and OS

~~~bash
java -version
~~~

Record vendor, feature/update build, Linux kernel, cgroup version, image, entrypoint, and JVM implementation.

### Step 2: Check Configured Container Limits

Confirm the real Kubernetes `resources.requests/limits` or Docker flags, not just template values files. Check whether a CPU limit or cpuset exists.

### Step 3: Check the Cgroup **Applied to the Process**

With cgroups v2:

~~~bash
cat /proc/self/cgroup
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpu.stat
~~~

If the cgroup is in another subtree/hierarchy, determine the mount/path via `/proc/self/mountinfo` and runtime configuration.

### Step 4: Check JVM Flags and Metrics

~~~bash
java -XX:+PrintFlagsFinal -version | grep ActiveProcessorCount
java -XX:+PrintFlagsFinal -version | grep UseContainerSupport
java -XshowSettings:system -version
java -Xlog:os+container=trace -version
~~~

Run container-specific commands only on supported Linux HotSpot platforms.

### Step 5: Query the Application

~~~java
System.out.println(
        Runtime.getRuntime().availableProcessors());
~~~

If the value differs from expectations, inspect overrides, affinity/cpuset, quota, hierarchy, and JDK version. Do not rush to assume a bug.

### Step 6: Inspect Throttling and Performance

Record CPU usage relative to quota, `cpu.stat` counters, p95/p99 latency, GC/JIT thread counts, and executor queue sizes. A reasonable `availableProcessors` value **does not rule out** throttling.

### Step 7: Test Verified Changes

You may need to change Kubernetes CPU limits, adjust worker budgets, update the JDK, or use `ActiveProcessorCount`. Repeat benchmarks under a similar workload, with before/after comparison and rollback. Do not change multiple variables at once if isolating the root cause.

### 17.1. Do Not Assume `availableProcessors()` Updates at All Times

Some resource information can change when container limits are updated while the JVM is running. Whether the JVM notices changes and updates already-initialized ergonomic settings depends on the runtime/version and the type of parameter.

**Do not guarantee** every thread pool will automatically scale if an operator changes the CPU limit of a running container. Verify the actual runtime and establish an appropriate restart/reconfigure policy when changing resources.

## 18. Common Mistakes

| Misconception | Why is it wrong? | Correct understanding |
| --- | --- | --- |
| `UseContainerSupport` grants more CPU. | It only helps HotSpot read info from the kernel. | Resource limits are managed by cgroups/Docker/Kubernetes. |
| CPU request 500m is always a 0.5 CPU limit. | Request is not a hard quota. | Read `limits.cpu` and cgroups. |
| CPU quota 1500m forces the JVM to report 1.5 processors. | The API returns an integer. | It may report 2 while the kernel still enforces 1.5 CPUs. |
| `availableProcessors=2` proves the pod has 2 dedicated cores. | It is not a CPU entitlement. | Check quota, cpuset, affinity. |
| `cpu.shares/1024` works on Java 25. | JDK 19 removed CPU shares from default active count. | Rely on quota/cpuset/affinity. |
| Enabling `UseContainerSupport` guarantees cgroup v2 is read properly. | Depends on JDK/update, mounts/permissions, and hierarchy. | Inspect logs and system metrics. |
| Disabling `UseContainerSupport` makes every app faster. | Can produce wrong CPU/heap defaults. | Change only with evidence and benchmarks. |
| `ActiveProcessorCount=8` creates 8 cores for the pod. | Does not change kernel quota. | Only adjusts JVM ergonomic count. |
| Every OS accepts `UseContainerSupport`. | Oracle docs restrict this mechanism to Linux. | On Windows, test CPU override separately. |
| Host `lscpu` replaces `Runtime.availableProcessors()`. | CPU topology differs from quota/cpuset. | Query the JVM inside the real container. |
| `nproc` always computes CPU quota like HotSpot. | It may reflect only affinity. | Cross-check with cgroups too. |
| Low CPU request always forces the JVM to use fewer workers. | Shares are not a hard CPU limit by default. | Measure concurrency and throttling. |
| CPU throttling cannot happen when the JVM reports 2 processors. | A 1.5 quota can still throttle. | Check `cpu.stat`. |
| ForkJoin common pool always equals `activeProcessorCount`. | There are heuristics and system properties. | Inspect the actual pool. |
| Every framework auto-sizes threads by `ActiveProcessorCount`. | Some libraries use their own config. | Check framework/executor docs. |
| `Runtime.maxMemory()` is the cgroup memory limit. | It is the max Java heap. | Read container memory metrics. |
| `MaxRAMPercentage=60` is always safe. | Native allocations still consume RAM. | Reserve headroom for metaspace/stacks/direct buffers. |
| Override experiments on Windows prove cgroup detection. | Windows does not use Linux cgroups in a host JVM. | Verify inside a Linux container. |
| Upgrading Java version needs no re-measurement. | Cgroup/JVM ergonomics change across builds. | Measure and record JDK metadata. |
| `availableProcessors` is CPU usage. | It does not measure busy CPU. | Use process/cgroup monitoring. |

## 19. Exercises with Answers

**Question 1.** What mechanism is `UseContainerSupport`?

**Answer:** It is a Linux HotSpot mechanism that detects cgroup CPU/memory limits to tune resource ergonomics. It does not grant CPUs or change quotas.

**Question 2.** Kubernetes sets `requests.cpu=500m` and sets no CPU limit. Must a Java 25 JVM report 1 processor?

**Answer:** No. Request is a scheduling demand/sharing weight, not a hard quota. Since JDK 19, CPU shares do not determine active processor count by default.

**Question 3.** `cpu.max` is `150000 100000`. What is the average CPU budget?

**Answer:** 1.5 CPUs. If the cpuset is wide enough, HotSpot may estimate 2 active processors, yet throttling still occurs if the workload averages more than 1.5 CPU time.

**Question 4.** `cpuset.cpus.effective=0-1` while quota grants 4 CPUs. Can the JVM run on 4 separate logical CPUs?

**Answer:** No, the cpuset allows only CPUs 0 and 1 under that config. Quota does not expand CPU affinity.

**Question 5.** Does `-XX:ActiveProcessorCount=8` increase a `1000m` CPU limit to `8000m`?

**Answer:** No. The cgroup limit does not change; the flag only overrides the active processor count the JVM uses for heuristic sizing.

**Question 6.** Why doesn't `Runtime.availableProcessors()` return 0.5?

**Answer:** The API returns `int`; it is a processor count for JVM sizing, not a fractional CPU entitlement.

**Question 7.** Which flag gives the most detailed cgroup detection diagnostics in Linux HotSpot?

**Answer:** `-Xlog:os+container=trace`, combined with `-XshowSettings:system` and reading cgroup files.

**Question 8.** Which Java command produces `availableProcessors=2` in the executed example?

**Answer:** `java -XX:ActiveProcessorCount=2 ContainerCpuProbe` on the tested JDK 24. That is an override test, not cgroups.

**Question 9.** When is `UseContainerSupport` unrecognized on a modern JDK?

**Answer:** Potentially on JVMs/OSes outside the supported scope. For instance, the tested OpenJDK 24 on Windows rejected the flag, consistent with Oracle's Linux-only docs.

**Question 10.** How do CPU shares/weight differ from CPU quota?

**Answer:** Shares/weight are relative weights under contention; quota is a CPU time limit that can cause throttling.

**Question 11.** A Pod has a 512 MiB memory limit and `Runtime.maxMemory()=256 MiB`. Is the JVM reading it wrong?

**Answer:** Cannot conclude that. `maxMemory` is the Java heap maximum, not the entire container memory limit.

**Question 12.** Why does `No metrics available for this platform` not always mean a JVM bug?

**Answer:** It may be running on Windows/macOS or a runtime without Linux cgroup metrics support, missing mounts/permissions, or an older JDK lacking support for that cgroups version.

**Question 13.** The container reports 2 active processors yet `cpu.stat` shows increasing throttled periods. Is that a contradiction?

**Answer:** No. The active processor count is an integer ergonomic count, while quota/throttling is enforced by the kernel.

**Question 14.** If the GC worker count is lower than `availableProcessors`, is the JVM definitely miscalculating?

**Answer:** No. GC selects worker count based also on heap, collector, task size, flags, and heuristics.

**Question 15.** Should you use `-XX:-UseContainerSupport` in production just because the host has more CPUs than the container?

**Answer:** No. It can skew CPU/heap heuristics away from resource limits. Reason, verification, and rollback are required.

**Question 16.** Does changing the CPU limit while the JVM is running guarantee every executor adjusts its worker count?

**Answer:** No. Some configs/values are chosen at startup, and runtime update behavior depends on the JVM/version/framework.

## 20. Deployment Checklist

- [ ] I confirmed the **JDK vendor/build**, Linux kernel, and container cgroup v1/v2.
- [ ] I know `UseContainerSupport` is enabled by default on supported Linux HotSpot.
- [ ] I do not treat this flag as a tool for granting quota or creating CPUs.
- [ ] I distinguish **CPU request**, **CPU limit**, **shares/weight**, **quota**, and **cpuset**.
- [ ] I do not apply Java 10-style CPU shares derivation on modern JDKs.
- [ ] I understand the JVM-reported processor count is an integer and may round a 1.5 quota to 2.
- [ ] I do not infer CPU usage or exclusive physical cores from `availableProcessors()`.
- [ ] I check whether `-XX:ActiveProcessorCount` is set in startup flags.
- [ ] I use `Runtime.availableProcessors()` to read the processor count actually reported by the JVM.
- [ ] I inspect `-XshowSettings:system` and `-Xlog:os+container=trace` **inside a real Linux container**.
- [ ] I cross-check `cpu.max`/`cpu.cfs_quota_us`, `cpuset.cpus.effective`, and the cgroup hierarchy.
- [ ] I read throttling metrics over time, not just CPU count.
- [ ] I know GC/JIT/ForkJoin/application pools may have different thread heuristics.
- [ ] I do not treat `Runtime.maxMemory()` as the cgroup memory limit.
- [ ] I reserve headroom for native memory when tuning `MaxRAMPercentage` or `-Xmx`.
- [ ] I do not infer cgroup behavior from Windows JDK experiments.
- [ ] I benchmark p95/p99 latency, throughput, GC pauses, and CPU throttling when tuning.
- [ ] I save complete JVM arguments and resource configurations for before/after comparison.
- [ ] I do not assume an old JDK has the same cgroups v2 support and bug fixes as a new JDK.
- [ ] I change resource/thread limits only based on evidence, with a test plan and rollback.

## 21. Official References That Still Apply

1. [Oracle — JDK 10 Release Notes, Java Improvements for Docker Containers](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html): `UseContainerSupport`, `ActiveProcessorCount`, and RAM percentage options.
2. [Oracle Java SE 25 — java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:-UseContainerSupport` Linux-only, enabled by default, `-XX:ActiveProcessorCount`, and `-Xlog:os+container=trace`.
3. [Oracle Java SE 25 — Runtime.availableProcessors()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): processor count reported available by the Java runtime.
4. [Oracle Java SE 25 — OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/OperatingSystemMXBean.html): Java management processor count.
5. [Oracle JDK 19 Release Notes — JDK-8281181](https://www.oracle.com/java/technologies/javase/19-relnote-issues.html): CPU shares ignored by default when computing active processor count.
6. [OpenJDK JDK-8230305 — cgroups v2 support](https://bugs.openjdk.org/browse/JDK-8230305): cgroup version 2 support on Linux HotSpot.
7. [Linux Kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `cpu.max`, `cpu.weight`, `cpu.stat`, `cpuset.cpus.effective`, and `memory.max`.
8. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): semantics of resource requests, limits, and CPU throttling.
9. [Docker — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU quota, cpuset, and memory constraints.
10. [Oracle Java SE 25 — ForkJoinPool](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): common pool parallelism and configuration.
11. [AWS Containers — JVM memory, CPU and classpath best practices (2026)](https://aws.amazon.com/blogs/containers/jvm-memory-cpu-and-classpath-best-practices-for-java-containers-on-aws/): current notes on JVM/cgroups in Docker/Kubernetes.

**Conclusion:** **`-XX:+UseContainerSupport`** lets Linux HotSpot detect container CPU/memory limits to choose appropriate JVM values. The feature was improved in **Java 10** and remains important in modern Java, though **JDK 19+ does not use CPU shares/weight as the allocated processor count by default**. You must distinguish **quota/period**, **cpuset/affinity**, **CPU requests**, and **hard limits**. A **1.5 CPU** quota can still cause `availableProcessors()` to return **2** due to integer rounding, yet the 1.5 quota is still enforced by the kernel. `-XX:ActiveProcessorCount=N` only overrides how the JVM computes CPUs; it does not create quota. When investigating or tuning, inspect `-XshowSettings:system`, `-Xlog:os+container=trace`, cgroup files, and CPU-throttling metrics **inside a real Linux container**, instead of relying on host CPU topology or figures from a different development machine.