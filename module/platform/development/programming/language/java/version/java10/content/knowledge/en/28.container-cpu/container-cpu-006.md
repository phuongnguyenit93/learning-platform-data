# -XX:ActiveProcessorCount and CPU Override Scope in Containers — Java 10+

## 1. Scenario: Which CPU Count Should the JVM Rely On in a Container?

A host may have many logical CPUs, while a container is allocated only a fraction of those resources. For example, the host has **28 logical CPUs**, yet a Docker container has a CPU quota equivalent to **2 CPUs**. If the JVM uses the host's CPU count to automatically size Garbage Collection (GC) workers or thread pools, it may create excessive parallelism relative to the actual CPU budget. Consequences can include coordination overhead, CPU contention, throttling, lower throughput, or increased tail latency.

Starting in **Java 10**, HotSpot enhanced Docker/Linux container resource awareness and provided the flag:

```text
-XX:ActiveProcessorCount=N
```

Here, `N` is **the number of logical processors HotSpot is instructed to use for certain resource/parallelism calculations**. This option **continues to be documented in Oracle Java 25/27** and remains valuable on modern JVMs.

**Core point:** `-XX:ActiveProcessorCount=2` **does not limit physical CPUs, does not alter cgroup quota, does not create two dedicated CPUs, and does not forbid the JVM from creating more than two threads**. It overrides the **CPU view** the JVM uses for default decisions such as sizing GC workers or the ForkJoin common pool.

Example:

```text
Host:                    28 logical processors
Container CPU quota:      2 CPU-equivalents
-XX:ActiveProcessorCount: 2
HotSpot CPU view:         2 available processors

The kernel still enforces quota/cpuset independently.
```

If a newer JDK already detects the CPU quota accurately, setting this flag is **not mandatory**. Use the override when there is a specific, measured goal explicitly documented in deployment configuration.

### Objectives

This article helps you:

1. Understand the exact meaning, limits, and scope of `-XX:ActiveProcessorCount`.
2. Distinguish JVM CPU count from host CPUs, CPU affinity/cpuset, quota, and Kubernetes requests/limits.
3. Know the effect on `Runtime.availableProcessors()`, `OperatingSystemMXBean`, GC workers, and `ForkJoinPool`.
4. Understand why explicitly sized thread pools **do not automatically shrink to N**.
5. Distinguish the CPU override from Linux-only `UseContainerSupport`.
6. Read GC startup logs and container resource-detection logs.
7. Run a verified Java 17+ example at `N=1,2,4`.
8. Understand cases where specialized flags like `ParallelGCThreads` or `ForkJoinPool` properties win over default sizing.
9. Build a benchmark plan that avoids CPU over-subscription and skewed metrics.
10. Use only **knowledge that currently applies**, without treating JDK 10 CPU shares rules as immutable defaults for current JDKs.

## 2. Proper Definition: Overrides the CPU View, Not the Kernel

According to Oracle's `java` command guide, `-XX:ActiveProcessorCount=x`:

> Overrides the number of CPUs that the VM will use to calculate the size of thread pools it will use for various operations such as Garbage Collection and ForkJoinPool.

HotSpot normally obtains the available CPU count from OS/container-detection logic. Setting the flag supplies an **explicit** number instead of relying solely on automatic detection algorithms.

```bash
java -XX:ActiveProcessorCount=2 -jar app.jar
```

JVM flags must precede **`-jar`** or the main class name; if placed after `-jar app.jar`, they may become application arguments instead of VM options.

### What the Flag Can Do

- When HotSpot uses the CPU view to calculate defaults, those decisions can be based on N.
- `Runtime.getRuntime().availableProcessors()` on HotSpot reflects the CPU view.
- `ManagementFactory.getOperatingSystemMXBean().getAvailableProcessors()` matches the JVM's CPU view.
- Default parallelism of libraries such as the ForkJoin common pool can change.
- Many GC ergonomics figures (such as parallel GC worker counts) can change.
- Certain internal VM components and other libraries may use the CPU view as an input.

### What the Flag Does Not Do

- **Does not add CPUs** if the container is already capped at a quota of 2.
- **Does not restrict affinity/cpuset** to exactly N CPU IDs.
- **Does not guarantee only N threads exist**.
- **Does not turn** `Executors.newFixedThreadPool(6)` into 2 when N=2.
- **Does not modify** CPU requests/limits in Kubernetes manifests.
- **Does not automatically adjust heap size** such as `-Xmx` or memory cgroup limits.
- **Does not override all specialized configs** such as `ParallelGCThreads`.
- **Does not make CPU-bound workloads faster** when N exceeds the allocated CPU time.

Therefore, an accurate diagnostic statement is: "The JVM is using CPU view N to choose certain defaults," **not** "the container has been granted N cores by this flag."

## 3. Java 10 Foundation and Current Knowledge

Oracle JDK 10 Release Notes documented **JDK-8146115 — Improve docker container detection and resource configuration usage**: HotSpot learned to inspect Linux/Docker container CPU and memory limits instead of looking only at the host.

This improvement introduced container resource auto-detection and the flag:

```text
-XX:ActiveProcessorCount=count
```

Oracle describes this flag as **overriding automatic CPU-count detection mechanisms**.

**What remains true in modern JDKs:**

- `ActiveProcessorCount` is documented in JDK 25/27.
- `UseContainerSupport` handles container-aware resource detection on supported Linux.
- Explicit CPU overrides are honored even when container support is disabled.
- VM CPU count affects several default thread-pool sizing/ergonomics decisions.
- A VM option is not a kernel resource limit.

**What must not be taken verbatim from historical documentation:**

- Precedence algorithms for **CPU shares, quota, and cpuset** in a 2018 JDK do not necessarily match JDK 25/27.
- **Cgroups v1/v2** awareness has evolved across JDK releases/backports.
- Experimental flags or end-of-life JDK 10 runtimes are not modern production best practices.
- CPU view results on one OS/JDK may differ from another host, even when container configs look similar at a glance.

When managing applications today, confirm **vendor, JDK feature/update/build**, OS, and container runtime, and consult documentation for that exact version. Do not use default numbers from old JDKs as proof of current behavior.

## 4. CPU Quota, Cpuset, and Shares/Weights Are Different Things

A Linux container's resources can be configured via several mechanisms.

| Mechanism | What it describes | Can `ActiveProcessorCount` change it? |
| --- | --- | --- |
| Host logical CPUs | Number of processors on the host | **No** |
| CPU affinity | CPUs on which the OS allows the process to run | **No** |
| Cgroup cpuset | Set of CPU IDs permitted for use | **No** |
| Cgroup quota/period | Maximum CPU time within periods | **No** |
| CPU shares/weights | Relative weight under contention | **No** |
| JVM effective CPU count | CPU view used for sizing/heuristics | **Yes**, with HotSpot flag |
| Explicit Java thread-pool size | Worker count determined by code/config | **Not necessarily** |

Docker/Linux examples:

```bash
docker run --rm --cpus=2 eclipse-temurin:25-jdk java -version
```

`--cpus=2` typically provides a quota equivalent to two CPU time units via cgroup scheduling. This **does not necessarily pin the container to two specific logical CPUs**.

Conversely:

```bash
docker run --rm --cpuset-cpus=0-1 eclipse-temurin:25-jdk java -version
```

Selects only CPU IDs 0 and 1. This is an **affinity restriction**, not an identical quota expression to `--cpus=2`. These two commands **illustrate Linux Docker config**, not tests run on the Windows machine used for the Java example.

### CPU Shares Are Not a Hard Quota

CPU shares or cgroups v2 weight express a relative sharing mechanism under contention. If other containers are idle, a container with low shares can still utilize idle CPU time depending on OS/policy. By contrast, a fixed quota creates a dedicated CPU time ceiling.

**Do not impose a formula** like "quota, shares, cpuset always take the minimum of all three" across all JDKs. Container-detection heuristics have been revised across versions. To know how many CPUs a machine actually computes, use runtime APIs and logs.

## 5. What Does the JVM Do If No Flag Is Set?

On a modern HotSpot JDK on Linux, when `UseContainerSupport` is supported and enabled, the VM can read resources from cgroups to determine CPU count and memory information. When not inside a container or unsupported, the VM obtains information from the OS/affinity as available.

If a container has a quota of 2 and:

```java
System.out.println(Runtime.getRuntime().availableProcessors());
```

prints **2**, auto-detection may already be working appropriately. There is no need to add an `N=2` override by default just to "enable container support."

### When the JVM Sees More CPUs Than the Useful CPU Budget

If benchmarks/logs indicate the VM is using too many CPUs compared to the allocated resource budget, consider:

1. Checking flags inherited in the base image.
2. Checking JDK update/container support and cgroups version.
3. Enabling container detection logging.
4. Inspecting actual CPU quotas, cpusets, and weights.
5. Comparing CPU view with GC/ForkJoin defaults.
6. Only then testing `ActiveProcessorCount=N` under a specific hypothesis.

Prefer upgrading to a supported JDK/distribution when the root cause lies in outdated container detection or lack of support for newer cgroups.

## 6. Does `Runtime.availableProcessors()` Reflect the Override?

Java SE provides:

```java
int n = Runtime.getRuntime().availableProcessors();
```

Javadoc describes this as the number of processors **available to the Java virtual machine**, never less than 1. The value **may change during a particular invocation of the virtual machine** when processor availability changes.

On HotSpot, when `ActiveProcessorCount=N` is set, in the executed examples:

```text
-XX:ActiveProcessorCount=1 -> availableProcessors() = 1
-XX:ActiveProcessorCount=2 -> availableProcessors() = 2
-XX:ActiveProcessorCount=4 -> availableProcessors() = 4
```

This is the CPU view, **not the host's physical CPU count**.

A related management API:

```java
java.lang.management.OperatingSystemMXBean bean =
        java.lang.management.ManagementFactory.getOperatingSystemMXBean();

int n = bean.getAvailableProcessors();
```

According to Javadoc, `OperatingSystemMXBean.getAvailableProcessors()` is equivalent to `Runtime.availableProcessors()`; in experiments they match.

### What If Cgroups Change at Runtime?

The API states CPU availability can change during a JVM's lifetime, yet **when you set a fixed override N**, do not assume the JVM will automatically reflect a new quota from cgroups on subsequent calls.

If a container uses runtime CPU autoscaling/resizing, verify behavior on the target JDK and update/redeploy configurations if necessary. A fixed CPU view value can become too low or too high relative to the new budget.

## 7. GC Ergonomics: `ActiveProcessorCount` Affects Defaults

HotSpot typically uses CPU count to calculate default worker counts for GC or other runtime components. However, not every collector/phase uses a formula equal to N.

One way to check on HotSpot G1:

```bash
java -XX:+UseG1GC -XX:ActiveProcessorCount=2 -Xms64m -Xmx64m -Xlog:gc+init=info -version
```

**Log excerpt verified on Zulu OpenJDK 24.0.2 running on Windows:**

```text
[info][gc,init] CPUs: 28 total, 2 available
[info][gc,init] Heap Region Size: 1M
[info][gc,init] Parallel Workers: 2
[info][gc,init] Concurrent Workers: 1
```

Meaningful results:

- The host is reported as **28 total CPUs**.
- The CPU view used by HotSpot is **2 available**.
- G1 selected **2 Parallel Workers** and **1 Concurrent Worker** under these test parameters.

**Do not treat these worker values as a law** that "ParallelGCThreads always equals ActiveProcessorCount," because HotSpot applies heuristics/capping based on collector, resources, and other VM flags.

### Specialized Configuration Can Override CPU-Based Defaults

Run:

```bash
java -XX:+UseG1GC -XX:ActiveProcessorCount=2 -XX:ParallelGCThreads=4 -Xms64m -Xmx64m -Xlog:gc+init=info -version
```

**Observed excerpt:**

```text
[info][gc,init] CPUs: 28 total, 2 available
[info][gc,init] Parallel Workers: 4
[info][gc,init] Concurrent Workers: 1
```

That is, **the CPU view remains 2, yet Parallel GC Workers is 4** due to the dedicated flag. This is direct proof that `ActiveProcessorCount` **is not a hard cap for all subsystem threads**.

### Consequences of Poor Sizing

- Too many workers relative to CPU quota: can cause contention, context switching, memory bandwidth pressure, and CPU throttling.
- Too few workers relative to CPU budget: can lengthen GC pauses or reduce throughput.
- Increasing workers does not guarantee linear pause reduction.
- G1 can use concurrent marking and other phases with worker counts different from Parallel Workers.

Therefore, measure **real-time GC pauses**, not just worker counts. Notably, total CPU time across multiple GC workers can exceed wall-clock pause duration.

## 8. ForkJoinPool and Java Tasks Using Default Parallelism

In Java:

```java
int commonParallelism =
        java.util.concurrent.ForkJoinPool.getCommonPoolParallelism();
```

The common pool has a default parallelism influenced by CPU availability on common HotSpot JDKs. In experiments:

| `ActiveProcessorCount` | `Runtime.availableProcessors()` | `ForkJoinPool.getCommonPoolParallelism()` |
| ---: | ---: | ---: |
| 1 | 1 | 1 |
| 2 | 2 | 1 |
| 4 | 4 | 3 |

**Warning:** Do not treat `ForkJoinPool=ActiveProcessorCount-1` as an eternal formula. The common pool has its own heuristics, properties, and implementation; at a minimum, there are edge cases when the CPU view is small.

Some Java features such as parallel streams and asynchronous tasks may use the common pool when no other executor is chosen. However, **there is no guarantee** that all `CompletableFuture`/`parallelStream` tasks run on exactly N threads. Fallbacks or dedicated executors may exist, and task count is not live worker count.

### A Dedicated Property Can Override the Default

Using:

```bash
java -XX:ActiveProcessorCount=4 -Djava.util.concurrent.ForkJoinPool.common.parallelism=1 ActiveProcessorCountDemo
```

Measured output:

```text
runtimeAvailable=4
mxBeanAvailable=4
sameJvmCpuView=true
commonPoolParallelism=1
fixedPoolCoreSize=6
fixedPoolUnaffected=true
```

Meaning:

- HotSpot still reports **4 CPUs available**.
- `ForkJoin` common pool parallelism is **1**, due to the dedicated property.
- Fixed thread pool is **6**, as configured by the code.

**`ActiveProcessorCount` affects defaults where CPU view is referenced; it does not override directly supplied parallelism settings.**

## 9. Fixed Thread Pools Are Not Forced Down by `ActiveProcessorCount`

Example:

```java
java.util.concurrent.ThreadPoolExecutor pool =
    (java.util.concurrent.ThreadPoolExecutor)
        java.util.concurrent.Executors.newFixedThreadPool(6);
```

If the JVM runs with `ActiveProcessorCount=2`, `pool.getCorePoolSize()` remains **6**. In the demo program we do not submit tasks, so this result **only measures configured core pool size**, not claiming six OS threads were pre-created.

Similarly:

- `Executors.newFixedThreadPool(32)` does not automatically shrink to 2.
- HTTP server/application framework executors with explicit configurations can still spawn many workers.
- Some frameworks compute **defaults** from `availableProcessors()`, so they may be indirectly affected.
- Connection pools/semaphores/request concurrency are not adjusted automatically just by `ActiveProcessorCount`.
- The JVM may have varying numbers of VM/GC/compiler threads based on separate flags.

With Java 21+ virtual threads, virtual thread count is not synonymous with carrier/platform thread count. `ActiveProcessorCount` may affect some scheduler defaults depending on the JDK, **which does not mean only N virtual threads are permitted to exist**.

## 10. `UseContainerSupport` Is a Different Feature — Primarily on Linux

HotSpot has the flags:

```text
-XX:+UseContainerSupport
-XX:-UseContainerSupport
```

According to Oracle's **Linux-only** documentation, this feature detects container CPU and memory limits. It is usually enabled by default where supported.

`-XX:ActiveProcessorCount=N` is **a separate CPU count override**. Oracle explicitly notes it is still honored even when `UseContainerSupport` is not enabled.

On a **supported Linux JVM**, you can demonstrate:

```bash
java -XX:-UseContainerSupport -XX:ActiveProcessorCount=2 -jar app.jar
```

The CPU view remains 2 per documentation, yet **you should not arbitrarily disable `UseContainerSupport` in production** because the JVM could lose detection of container memory limits.

### Very Important Condition on Windows

In tests with **Zulu OpenJDK 24.0.2 Windows**, the JVM ran normally with `-XX:ActiveProcessorCount=1/2/4`. However, when testing:

```text
-XX:-UseContainerSupport
```

the JVM rejected it:

```text
Unrecognized VM option 'UseContainerSupport'
Could not create the Java Virtual Machine.
```

That is because Oracle docs mark the container-support detection option as **Linux-only**. If running Docker Desktop on Windows where the container holds a **Linux JVM**, it is the Linux JVM inside the image that handles `UseContainerSupport`, not the host's native Windows Java.

**Do not copy Linux-only flags into cross-platform Java commands.** Check docs and `java -XX:+PrintFlagsFinal -version` on the exact runtime.

## 11. Runnable Java 17+ Program: Verifying Override Scope

Create the file **`ActiveProcessorCountDemo.java`**:

```java
import java.lang.management.ManagementFactory;
import java.util.concurrent.Executors;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.ThreadPoolExecutor;

public final class ActiveProcessorCountDemo {
    public static void main(String[] args) {
        int jvmCpus = Runtime.getRuntime().availableProcessors();
        int mxCpus = ManagementFactory
                .getOperatingSystemMXBean().getAvailableProcessors();
        int common = ForkJoinPool.getCommonPoolParallelism();

        ThreadPoolExecutor manuallySized =
                (ThreadPoolExecutor) Executors.newFixedThreadPool(6);
        try {
            System.out.println("runtimeAvailable=" + jvmCpus);
            System.out.println("mxBeanAvailable=" + mxCpus);
            System.out.println("sameJvmCpuView=" + (jvmCpus == mxCpus));
            System.out.println("commonPoolParallelism=" + common);
            System.out.println("fixedPoolCoreSize=" + manuallySized.getCorePoolSize());
            System.out.println("fixedPoolUnaffected=" +
                    (manuallySized.getCorePoolSize() == 6));
        } finally {
            manuallySized.shutdown();
        }
    }
}
```

Compile with a JDK capable of targeting Java 17:

```bash
javac --release 17 ActiveProcessorCountDemo.java
```

Run at three CPU view levels:

```bash
java -XX:ActiveProcessorCount=1 ActiveProcessorCountDemo
java -XX:ActiveProcessorCount=2 ActiveProcessorCountDemo
java -XX:ActiveProcessorCount=4 ActiveProcessorCountDemo
```

### Exact Stdout Run on Zulu OpenJDK 24.0.2

**N=1**

```text
runtimeAvailable=1
mxBeanAvailable=1
sameJvmCpuView=true
commonPoolParallelism=1
fixedPoolCoreSize=6
fixedPoolUnaffected=true
```

**N=2**

```text
runtimeAvailable=2
mxBeanAvailable=2
sameJvmCpuView=true
commonPoolParallelism=1
fixedPoolCoreSize=6
fixedPoolUnaffected=true
```

**N=4**

```text
runtimeAvailable=4
mxBeanAvailable=4
sameJvmCpuView=true
commonPoolParallelism=3
fixedPoolCoreSize=6
fixedPoolUnaffected=true
```

**Explanation:**

1. `Runtime.availableProcessors()` matches the CPU override.
2. `OperatingSystemMXBean.getAvailableProcessors()` returns the same CPU view.
3. ForkJoin common pool changes default parallelism when raising CPU view from 2 to 4.
4. `ThreadPoolExecutor` has core size **6** in all three runs because the app chose the size explicitly.
5. The program submits no tasks to the fixed pool, so it **does not count actual OS threads created**.
6. The demo runs on native Windows **without needing a container**, because its goal is to prove how HotSpot handles `ActiveProcessorCount`.
7. ForkJoin/GC worker data are **observed results**, which may differ if dedicated properties/flags or a different JDK version are used.

## 12. Testing Inside Linux Docker/Containers

The following illustrative command requires Docker with an appropriate JDK image; **it was not executed in this article's Windows test environment**:

```bash
docker run --rm --cpus=2 --memory=512m \
  eclipse-temurin:25-jdk \
  java -XX:ActiveProcessorCount=2 -Xlog:os+container=info -version
```

Purpose:

- Docker has a CPU quota of two CPU-equivalents.
- Docker has a memory ceiling of 512 MiB.
- HotSpot is instructed to use a CPU view of 2.
- The JVM can log container detection if the OS, runtime, and log level support it.

To test **auto-detection instead of forcing N**:

```bash
docker run --rm --cpus=2 --memory=512m \
  eclipse-temurin:25-jdk \
  java -Xlog:os+container=trace -version
```

Oracle recommends `-Xlog:os+container=trace` when deep diagnostics are needed; log contents depend on build. Cross-check with `Runtime.availableProcessors()` run **inside the container**, rather than running Java on the host and extrapolating.

### Three Options on the Same 2 CPU Quota

| Case | `ActiveProcessorCount` | Meaning |
| --- | --- | --- |
| A | Unset | JVM auto-detects resources |
| B | 2 | JVM is told to use CPU view 2 |
| C | 4 | JVM uses CPU view 4 while OS quota remains 2 |

In C, the VM may create more workers than the effective budget, leading to contention/throttling; **no real CPU is added**. Conversely, N lower than the quota can leave some pools underutilizing resources. There is no fixed optimal configuration for every workload.

## 13. Kubernetes: Request, Limit, and `JAVA_TOOL_OPTIONS`

In Kubernetes:

- `resources.requests.cpu` is the CPU amount used for scheduling/relative resource allocation.
- `resources.limits.cpu` applies a CPU resource limit per OS/container runtime mechanisms.
- `ActiveProcessorCount` determines the **VM CPU view** for certain heuristics; it does not change requests/limits.

Example container definition snippet:

```yaml
resources:
  requests:
    cpu: "1"
  limits:
    cpu: "2"
env:
  - name: JAVA_TOOL_OPTIONS
    value: "-XX:ActiveProcessorCount=2"
```

This is a **YAML fragment**, not a complete Pod/Deployment. The JVM can receive JVM options from `JAVA_TOOL_OPTIONS`. However, check the specific launcher/buildpack/entrypoint to avoid duplicate settings or unexpected option ordering.

**Do not infer that `requests.cpu=1` forces the JVM to report 1 CPU.** When a container has a quota of 2, cpuset, shares/weights, and current JDK rules determine auto-detection. Only actual measurements yield the final CPU view.

### Multiple JVMs Sharing One Cgroup

If two JVMs share a 4-CPU cgroup quota, each JVM may **see a 4-CPU budget**, even though the combined budget is still 4. You can try assigning N=2 to each JVM to reduce default oversubscription. However, this is only **JVM tuning**, not hard OS quota partitioning per process; if true isolation is needed, design separate cgroup/container placement.

## 14. Explicit Subsystem Configuration Can Win Over CPU-Based Defaults

A mental model diagram:

```text
OS/affinity/cgroup quota
          |
          v
HotSpot auto CPU detection
          |
          +-- -XX:ActiveProcessorCount=N ?
          |         |
          |         +--> JVM CPU view = N
          |
          v
Defaults/ergonomics for GC, ForkJoin, and some components
          |
          +-- subsystem-specific override ?
          |       |- ParallelGCThreads=...
          |       |- ForkJoin common.parallelism=...
          |       |- App thread pool size...
          |       +--> specialized value is used
          |
          v
OS scheduler enforces CPU quota/cpuset independently
```

This is a conceptual diagram, not the internal C++ steps of every HotSpot build.

**Hierarchy of ideas:**

- Cgroups define the **real resource envelope**.
- `ActiveProcessorCount` overrides the **VM's CPU estimate**.
- Subsystems may use the estimate for default sizing.
- A **dedicated configuration value** can take precedence over subsystem defaults.
- The OS still enforces quota/affinity when threads actually run.

Thus, if you observe `availableProcessors()==2` yet G1 uses 4 workers, it is not necessarily a bug: check whether `ParallelGCThreads=4` is set.

## 15. How to Verify Which Value the JVM Is Using

**Inspect version and flags:**

```bash
java --version
java -XX:ActiveProcessorCount=2 -XX:+PrintFlagsFinal -version
```

With HotSpot, use output to check recognized/effective flags. Do not infer from another JDK's docs that every JVM supports them identically.

**Inspect CPU count from Java:**

```java
System.out.println(Runtime.getRuntime().availableProcessors());
```

**Inspect GC init workers:**

```bash
java -XX:+UseG1GC -XX:ActiveProcessorCount=2 -Xlog:gc+init=info -version
```

Check `CPUs: ... available`, `Parallel Workers`, and `Concurrent Workers` on the specific JVM/collector.

**Inspect cgroups on Linux:**

```bash
java -Xlog:os+container=trace -version
```

Analyze quota, cpuset, and memory limits accordingly; cgroup file paths differ between v1/v2. Do not rely on native Windows logs to inspect Linux cgroups.

**Inspect application pools:** check effective configs of Tomcat/Netty/Spring/Executors/ForkJoin, rather than assuming all executors adjust automatically with `ActiveProcessorCount`.

## 16. When to Override and When to Leave Default?

### Consider Overriding When

- JDK auto-detection produces a CPU view mismatched with the **real resource budget** or soft-isolation goals of multiple JVMs.
- You want to test a performance hypothesis about GC/ForkJoin default sizing.
- A framework constructs executors from `availableProcessors()` and needs a consistent value.
- Multiple JVMs share a cgroup and need **logical** parallelism partitioning, while understanding OS quota does not change.
- You need to reproduce a test across machines with different host CPU counts while keeping the same CPU view.

### Do Not Override Reflexively When

- A newer JDK's container auto-detection is already accurate.
- No throughput, latency, or thread oversubscription issues have been observed.
- You want to change OS CPU limits/affinity.
- You want to fix a memory leak, `OutOfMemoryError`, or heap-pressure GC pauses without diagnosing them.
- You want to fix a hardcoded pool size without changing the pool config.
- You are picking N based on host CPU count instead of real quota or benchmarks.
- N is hardcoded in config while the pod's CPU budget frequently changes.

**Principle:** Start with the defaults of a supported JDK; set the flag only after obtaining evidence, re-measure, and document the rationale.

## 17. N Below, Equal to, or Above Budget: Tradeoffs

| Cgroup CPU budget | N | Possible benefits/risks |
| ---: | ---: | --- |
| 2 | 1 | Fewer default workers; may reduce overhead but also reduce throughput |
| 2 | 2 | CPU view matches budget, usually a sensible baseline |
| 2 | 4 | Can oversubscribe CPU, increasing throttling or overhead |
| 4 | 2 | May reduce GC/parallel compute concurrency, underutilizing CPU |
| 4 | 4 | CPU view and budget match |
| 4 | 8 | May have excess workers; some blocking workloads benefit, CPU-bound ones contend easily |

**There is no theorem saying "N equal to quota is optimal."** CPU budget is a figure representing CPU time, whereas thread scheduling, blocking I/O, and workload shapes vary widely. Even two apps with the same 2 CPU quota—one with high allocation rate and one mostly waiting on I/O—may need different settings.

When N exceeds budget, inspect:

- Cgroup throttling time/count.
- JVM CPU user/system time and host scheduling.
- Request queueing, p95/p99 response latency.
- GC pauses and parallel/concurrent worker counts.
- ForkJoin task throughput and backlog.

When N is below budget, inspect idle CPU, throughput, and completion time of CPU-bound tasks to avoid slowing the application unnecessarily.

## 18. Responsible Benchmarking

A sound testing procedure:

1. Fix the JDK feature/update/build and distribution.
2. Fix CPU quota, cpuset, memory limit, and heap sizing.
3. Run a baseline **without override**, recording CPU view/worker sizes.
4. Run reasonable values of N, e.g., 1/2/4, with a representative workload.
5. Do not simultaneously change the collector, `-Xmx`, and thread-pool settings.
6. Warm up appropriately for the application's profile; run enough iterations.
7. Measure throughput, request p95/p99/p99.9, CPU utilization, throttling, GC wall-clock pauses, and queue sizes.
8. Confirm the JVM received the flag via runtime APIs/GC logs.
9. Evaluate tradeoffs across CPU, memory, latency, and cost.
10. If the override yields no consistent benefit, consider reverting to auto-detection.

### Why Can CPU Throttling Worsen p99?

In a quota-limited cgroup, once a period's CPU time is exhausted, runnable threads are throttled waiting for the next period. Higher worker counts do not bring extra CPU and can exhaust the CPU budget faster. If p99 increases, correlate throttling with thread pools and tracing.

**However, do not blame every throttling event on `ActiveProcessorCount`.** Truly overloaded CPU-bound work will still throttle even with N set properly. You may need to optimize algorithms, reduce work per request, allocate more CPU, or cap concurrency.

## 19. Common Mistakes

**Mistake 1 — "N=2 means the OS forces the process to use only 2 cores."** No. OS CPU limits/cpusets are configured independently.

**Mistake 2 — "Container quota is 2, N=8 will raise capacity to 8."** No; the kernel still supplies CPU time according to the real quota.

**Mistake 3 — "N=2 forbids the JVM from creating more than 2 threads."** No; pools and the runtime can have many threads.

**Mistake 4 — "N=2 turns `Executors.newFixedThreadPool(6)` into 2."** No; explicitly configured thread-pool size remains 6.

**Mistake 5 — "`ParallelGCThreads` always equals N."** No; collector heuristics and dedicated flags can change it.

**Mistake 6 — "`ParallelGCThreads=4` gets overridden by `ActiveProcessorCount=2`."** False. The test log showed CPU view 2 yet G1 Parallel Workers 4.

**Mistake 7 — "ForkJoin common parallelism strictly equals N."** False; default heuristics/dedicated properties can differ.

**Mistake 8 — "`availableProcessors()` is the host's physical CPU count."** No; it is the number of CPUs the JVM considers available.

**Mistake 9 — "Without `UseContainerSupport` enabled, `ActiveProcessorCount` has no effect."** False on Linux HotSpot per Oracle docs; the override is still honored.

**Mistake 10 — "The `UseContainerSupport` flag always exists on Windows Java."** No; the demo's native Windows JVM rejected this flag.

**Mistake 11 — "Kubernetes CPU request always caps CPU time."** No; request mainly serves scheduling, unlike CPU limit.

**Mistake 12 — "Java 10's CPU shares handling is identical on JDK 27."** Cannot be asserted; container-detection heuristics have changed.

**Mistake 13 — "Setting N fixes `-Xmx` or RAM quota."** No; CPU and memory are separate limits.

**Mistake 14 — "Lower N is always faster because of less CPU contention."** No; it can lack parallelism and reduce throughput.

**Mistake 15 — "Higher N is always faster because of more workers."** No; oversubscription can degrade efficiency.

**Mistake 16 — "Checking `Runtime.availableProcessors` alone tells you every pool's size."** No; you must inspect explicit config/framework worker sizes separately.

**Mistake 17 — "JDK supporting `ActiveProcessorCount` means every JVM vendor accepts the flag."** This is a HotSpot option; other VMs must be verified.

**Mistake 18 — "Auto-detection is right yet setting N is still mandatory in every container."** Unnecessary; an override should have a measured justification.

## 20. Pre-Production Checklist

- [ ] Identify JDK vendor, version, build, and OS of the running JVM.
- [ ] Use HotSpot and verify `ActiveProcessorCount` flag support.
- [ ] Know that `ActiveProcessorCount` overrides only the **JVM CPU view**.
- [ ] Configure CPU quota/cpuset in OS/Docker/Kubernetes if a hard limit is required.
- [ ] Verify cgroups version and `UseContainerSupport` on Linux.
- [ ] Do not copy old CPU shares rules into modern JDKs.
- [ ] Read the actual `Runtime.availableProcessors()`.
- [ ] Read GC init logs for CPUs/Parallel Workers.
- [ ] Know whether `ParallelGCThreads` or other GC flags are set.
- [ ] Know whether the ForkJoin common pool has a dedicated property set.
- [ ] Check manual/framework pools whose sizes do not depend on CPU view.
- [ ] Do not use CPU flags to try to fix memory/heap limits.
- [ ] If using virtual threads, distinguish virtual thread count from carrier scheduling.
- [ ] Compare auto-detection baseline vs. override on the same workload.
- [ ] Measure CPU utilization/throttling, GC pauses, p99/p99.9, and throughput.
- [ ] Avoid keeping a hardcoded N across environments that do not share the same quota.
- [ ] If multiple JVMs share a cgroup, evaluate total concurrency rather than each JVM in isolation.
- [ ] When CPU quota changes, re-evaluate overrides and thread-pool defaults.
- [ ] Do not disable Linux container support just to experiment if disabling skews memory sizing.
- [ ] Record benchmark results and the rationale for the flag in deployment config.

## 21. Self-Check Questions and Answers

**1. Is `ActiveProcessorCount` a CPU limit or a JVM CPU-count override?**

**Answer:** It is a **JVM CPU-count override** for certain sizing/ergonomics decisions, not a kernel CPU limit.

**2. A container has a two-CPU quota; does N=4 allow using four cores as if there were no quota?**

**Answer:** No. The kernel still enforces the quota; N=4 only affects how the JVM picks defaults.

**3. Does `availableProcessors()` reflect `ActiveProcessorCount`?**

**Answer:** Yes on HotSpot; the N=1/2/4 demo returned 1/2/4 respectively.

**4. Does `OperatingSystemMXBean` necessarily report host physical CPUs?**

**Answer:** No; `getAvailableProcessors()` matches the JVM's CPU availability.

**5. Why did the common pool report parallelism=3 when N=4 in the demo?**

**Answer:** Default `ForkJoinPool` has its own heuristic based on CPU view; it does not equate to CPU count or max tasks.

**6. If `common.parallelism=1` is set when N=4, what does the pool use?**

**Answer:** The demo confirmed common parallelism=1, even though the JVM CPU view remained 4.

**7. Does N=2 change a fixed thread pool of 6 into 2?**

**Answer:** No. A pool configured to 6 retains a core pool size of 6.

**8. Can Parallel GC Workers=4 appear when CPU view=2?**

**Answer:** Yes when `-XX:ParallelGCThreads=4` is also set; the log verified this.

**9. Does `UseContainerSupport` work on every Windows JVM?**

**Answer:** No. Oracle documents it as Linux-only; in the experiment the Windows JVM did not recognize that flag.

**10. Does `ActiveProcessorCount` remain effective on Linux when `UseContainerSupport` is disabled?**

**Answer:** Yes per Oracle docs; the explicit CPU override is still honored.

**11. How does quota differ from cpuset?**

**Answer:** Quota limits CPU time; cpuset limits the set of CPU IDs permitted for execution. A JVM CPU override changes neither.

**12. Is a Kubernetes CPU request a hard limit?**

**Answer:** No. CPU request primarily serves scheduling/resource allocation; CPU limit defines the appropriate CPU ceiling.

**13. Why not take Java 10's CPU shares formula as the default for JDK 27?**

**Answer:** Container detection systems and heuristics have changed; you must verify on the running JDK version.

**14. Is it necessary to set the flag if the JDK detects quota accurately and there are no performance issues?**

**Answer:** Not required; override only when there is a proven objective.

**15. Do two JVMs sharing a cgroup quota of 4 each automatically get 4 dedicated CPUs?**

**Answer:** No. Both contend for the same budget; CPU view does not partition hard quotas.

**16. Does `ActiveProcessorCount` fix memory leaks or `OutOfMemoryError`?**

**Answer:** No. A CPU-count override does not add RAM, change `-Xmx`, or fix retained references.

**17. Is N=1 guaranteed to yield optimal latency with a one-CPU quota?**

**Answer:** No. You must measure CPU, blocking, GC, queueing, throughput, and tail latency on the real workload.

**18. What should be measured before deciding to keep an override?**

**Answer:** Runtime CPU view, cgroup quota/cpuset, GC/ForkJoin/default pool sizes, CPU throttling/utilization, throughput, and p95/p99/p99.9 latency.

## 22. Official Documentation That Still Applies

1. [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): defines `-XX:ActiveProcessorCount`, `UseContainerSupport`, and `-Xlog:os+container=trace`.
2. [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): flag remains supported in modern JDK documentation.
3. [Oracle JDK 10 Release Notes — Java Improvements for Docker Containers](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html): Java 10 milestone and JDK-8146115.
4. [Java SE 25 — Runtime.availableProcessors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): processors available to JVM, may change.
5. [Java SE 25 — OperatingSystemMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/OperatingSystemMXBean.html): `getAvailableProcessors` equivalent to processors available to the JVM.
6. [Java SE 25 — ForkJoinPool](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): common pool parallelism and configurable property.
7. [Java SE 25 — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): fixed thread pools sized by the application.
8. [Java SE 25 — G1 GC Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector-tuning.html): impact of GC workers and requirement to measure by workload.
9. [dev.java — Java Application Launcher](https://dev.java/learn/jvm/tools/core/java/): VM options and how the launcher applies current Java flags.

**Conclusion:** From Java 10 through modern JDKs, `-XX:ActiveProcessorCount=N` is HotSpot's mechanism to **override the number of processors the JVM uses for default sizing and resource ergonomics**. It can alter `availableProcessors()`, GC workers, and the ForkJoin common pool; however, **it is not a CPU quota**, **does not create extra CPUs**, **does not cap total threads**, and **does not automatically override specialized settings**. In containers, verify a supported JDK's auto-detection first; set N only when you have a clear tuning goal, verified via GC/ForkJoin logs and real performance metrics.