# Runtime.availableProcessors() and Automatic Library Configuration When Java Runs in a Container

**Topic:** CPU in containers — Java 10 and modern JDKs.

A container may run on a host with many logical CPUs while being allocated a **CPU quota**, **CPU affinity/cpuset**, and dedicated scheduling conditions. Therefore, when a Java program calls `Runtime.getRuntime().availableProcessors()`, the real question is: **how many usable processors does the JVM currently see under the runtime's conditions?** The answer does not necessarily equal the host's total logical CPUs, is not the number of physical cores, and is not an instantaneous percentage measurement of how busy the CPUs are.

Starting in **JDK 10**, HotSpot improved **container awareness on Linux**: the JVM can inspect container resource limits to determine the available CPU count and automatically configure several JVM components. The `-XX:+UseContainerSupport` flag is enabled by default on Linux. The `Runtime.availableProcessors()` API existed previously; **the Java 10 milestone is how HotSpot determines resources inside a container, not a new Java method added in Java 10**.

The CPU count reported by the JVM can affect **`ForkJoinPool`, work-stealing pools, parallel streams, `CompletableFuture`, and some GC/JIT ergonomics decisions**. However, **there is no rule that "every Java library automatically uses exactly N threads"**: each library/framework has its own defaults and limits; an explicitly created pool may not change when the CPU count changes.

This article uses only **knowledge that still applies today**: explaining Linux cgroups v1/v2 and CPU limits, how modern HotSpot uses quota/affinity, why **CPU shares are no longer used by default to compute processor count since JDK 19**, how to verify `-XX:ActiveProcessorCount`, configuring thread pools, handling fractional CPUs, Kubernetes pitfalls, and practical testing. **Five standalone Java programs** were compiled with `javac --release 10` and run on **OpenJDK HotSpot 24.0.2 (Windows)** with CPU override values 1/2/4. Commands for inspecting **cgroups inside a Linux container** are provided separately per Oracle documentation; we do not claim to have run Docker/Linux in this Windows test environment.

## 1. What Does `availableProcessors()` Actually Return?

Standard API:

~~~java
int processors = Runtime.getRuntime().availableProcessors();
~~~

This is a **Java snippet inside a method**, not a complete program.

According to the Oracle Javadoc, `availableProcessors()` returns **the number of processors available to the Java Virtual Machine** and is **never smaller than 1**. This value may change during a single invocation of the JVM. Applications sensitive to processor count should have a strategy to re-evaluate and adjust resources when operating conditions change.

### What Cannot Be Inferred from This Integer Alone

| Statement | True or false? | Explanation |
| --- | --- | --- |
| The JVM sees 2 processors | **True if the method returns 2** | This is the number reported by the JVM during that call |
| The physical host has only 2 cores | **Cannot be inferred** | The host may have many CPUs, while the container is limited |
| The container has exactly 2 dedicated physical cores | **Cannot be inferred** | A CPU quota is a **CPU time duration** limit, not necessarily pinned to two cores |
| CPU utilization is 200% | **Cannot be inferred** | CPU count is not CPU utilization |
| At most 2 Java threads can run | **False** | The JVM can have many threads; the scheduler time-slices CPU |
| Every thread pool has size 2 | **False** | Pool size depends on constructor, framework, configuration, and creation time |
| All CPU-bound tasks will run twice as fast when returning 2 instead of 1 | **False** | Performance also depends on quota/throttling, GC, contention, and workload |
| The value stays constant until the JVM exits | **Not guaranteed by the API** | Javadoc states the value **may change** during a single invocation |

**Logical CPU / processor in the JVM context** differs from **physical cores**, **fractional CPU quota**, and **actual CPU usage**. Treat this number as a **configuration signal** rather than a scheduler quota or service-level agreement.

### Related API

`ManagementFactory.getOperatingSystemMXBean().getAvailableProcessors()` in `java.lang.management` also reports the available processor count under the Java Management API contract. It is equivalent in purpose to `Runtime.availableProcessors()`; it is **not an independent CPU utilization reading**. In the tested JDK when forcing `-XX:ActiveProcessorCount`, both APIs return the same number.

## 2. How Does the JVM Know the Container's CPUs?

On Linux, containers typically use **cgroups** and **CPU affinity** to restrict and allocate resources. The important information sources are:

- **CPU quota/period:** limits the total CPU time usable within a scheduling interval. With cgroups v2, this is usually described in `cpu.max`.
- **Cpuset / CPU affinity:** limits the set of logical CPUs on which processes/threads can run. With cgroups v2, files such as `cpuset.cpus.effective` represent the effective CPU set.
- **CPU shares/weight:** adjusts **contention weighting** when CPUs are busy; not equivalent to a hard cap. Cgroups v1 uses `cpu.shares`, v2 uses `cpu.weight`.
- **Limits from parent cgroups / scheduler / OS:** a child container may be subject to constraints from an ancestor or other cpuset/affinity.
- **JVM flags:** `-XX:ActiveProcessorCount=N` can override the processor count HotSpot uses, not Linux's quota enforcement policy.

### Cgroups v1 and v2

| Item | Cgroups v1 | Cgroups v2 | Meaning |
| --- | --- | --- | --- |
| Quota | `cpu.cfs_quota_us` and `cpu.cfs_period_us` | `cpu.max` | Maximum CPU time per period, if a limit is applied |
| Cpuset | `cpuset.cpus` (and effective state depending on env) | `cpuset.cpus.effective` | Logical CPUs permitted to be used |
| Weight | `cpu.shares` | `cpu.weight` | CPU contention weight; **not a hard quota** |
| HotSpot context | JDK 10 has container awareness for corresponding Linux configs | Cgroups v2 support was added in **JDK 15**, with backports to other update releases | Use a JDK new enough for the deployed cgroups version |

**Special Note:** Do not teach that original Java 10 automatically detected all cgroups v2 systems like a modern JVM. Cgroups v2 was supported in OpenJDK starting in **JDK 15** (with backports into maintained update lines). For current containers, verify the **actual JDK build and cgroups version**, not just the Java feature label.

### Why Are Shares No Longer Treated as "CPU Count" by Default?

Previously, some JDKs derived the processor count from `cpu.shares`, leading the JVM to think it had fewer CPUs than actually available in configurations that used only **relative CPU shares** without a hard quota. Starting in **JDK 19**, HotSpot **ignores CPU shares by default** when determining active processor count (JDK-8281181). A legacy compatibility flag existed in transitional releases, but it is **not a recommended configuration today** and has been removed from newer JDKs.

**Operational conclusion:** Kubernetes `requests.cpu` or CPU weight/shares **should not be interpreted as "the JVM will definitely see this many processors."** In many environments, **`limits.cpu`** creates a hard quota, while CPU request affects scheduling/resource allocation. However, details depend on the container runtime and platform: not every platform enforces hard quotas via the exact same mechanism.

## 3. Fractional CPU Quota: 1.5 CPUs Does Not Mean `availableProcessors()==1.5`

`Runtime.availableProcessors()` returns **`int`**, whereas CPU quota can be fractional. Example in cgroups v2:

~~~text
cpu.max:
150000 100000

quota / period = 150000 / 100000 = 1.5 CPU-time
~~~

That is about **1.5 CPUs worth of runtime** per period, not that the JVM permanently owns one and a half physical cores. Linux can run threads across multiple logical CPUs while enforcing total quota/throttling per period.

In modern Linux HotSpot, the algorithm determining **active processor count** examines cgroup quota data and CPU affinity/cpuset; fractional quotas may be **rounded up** when converted to an integer processor count. Thus, under suitable configuration without other restrictions, a 1.5 CPU quota can make the JVM report **2 processors**, rather than returning 1.5 or defaulting down to 1.

| Illustrative configuration | CPU quota by time | Integer CPU hint when rounded up | What to watch out for |
| --- | --- | --- | --- |
| 0.5 CPU quota | 0.5 | 1 | A single CPU-bound thread can still be throttled |
| 1.0 CPU quota | 1.0 | 1 | Not a guarantee of an exclusive physical CPU |
| 1.5 CPU quota | 1.5 | 2 | Two CPU-bound workers may contend for the total quota |
| 2.5 CPU quota | 2.5 | 3 | Do not infer throughput equal to 3 full CPUs |
| No hard quota, affinity allows 2 CPUs | Undefined by quota | May be 2 | Affinity/cpuset still limits resources |
| 3.0 CPU quota, affinity allows 2 CPUs | 3.0 | May be 2 | The tighter constraint dominates |

**This is a model example**, not a table promising results for every JDK/vendor. HotSpot also considers OS affinity, parent cgroups, flags, and actual data. In particular, **`-XX:ActiveProcessorCount` is always an explicit override** if validly set in HotSpot. Measure the value in the real container.

### Why Can Rounding Up Be Surprising?

If Java sees `2` from a 1.5 CPU quota and creates two CPU-bound workers, both workers can run in parallel briefly, yet **total CPU duration** remains capped by the quota. When the CPU budget in a period is exhausted, the cgroup can be **throttled**. That increases response times even with two workers.

Therefore, **CPU count is a sizing hint**, not a throughput prediction formula. For real load, inspect CPU throttling metrics, queues, request latency, GC, and utilization.

## 4. Current HotSpot Flags: `UseContainerSupport` and `ActiveProcessorCount`

### Automatic Container Awareness — Linux HotSpot

~~~bash
java -XshowSettings:system -version
~~~

Per current `java` documentation, the `-XshowSettings:system` option on **Linux** displays host/container information and continues execution. Depending on JVM/build/cgroups, you may see provider, CPU quota, CPU set, and related details. Do not hardcode a stdout block across all distros or releases.

For detailed container logging on supported HotSpot:

~~~bash
java -Xlog:os+container=trace -version
~~~

Use for diagnostics, as trace output can be long and varies by implementation. Check `java -Xlog:help` if a log tag is unrecognized in the version being run.

**By default**, Linux HotSpot has `UseContainerSupport` enabled. Only when isolating a cause in a test should you consider the disable flag:

~~~bash
java -XX:-UseContainerSupport -cp . CpuRuntimeProbe
~~~

**Disabling container awareness to "get more CPU" is not recommended.** Disabling it can make the JVM look at host/affinity resources and size itself too large for the container quota, leading to oversubscription or memory/CPU pressure.

**Platform note:** `-XX:-UseContainerSupport` is a **Linux-only** option according to Oracle. In our tested OpenJDK HotSpot 24.0.2 **Windows** environment, this flag was **unrecognized**. Do not embed it in a generic command run across all OSes. Container-awareness based on Linux cgroups does not mean a JVM on a Windows/macOS host reads cgroups of a Linux container running elsewhere.

### Overriding the CPU Count HotSpot Uses for Self-Configuration

~~~bash
java -XX:ActiveProcessorCount=2 -cp . CpuRuntimeProbe
~~~

The **`-XX:ActiveProcessorCount=N`** flag causes HotSpot to use `N` CPUs in active processor decisions, affecting `Runtime.availableProcessors()` and related JVM/thread pool decisions. **N must be a meaningful positive integer.**

Oracle explicitly notes this override **is still honored when `UseContainerSupport` is disabled** on platforms supporting that feature. However, this flag **does not change the kernel's CPU quota**, creates no extra physical cores, and does not guarantee the scheduler grants enough CPU time for that many workers.

**When should it be used?** When you have verified the JVM detects the wrong CPU count for deployment policy, want to control parallelism in a container with CPU shares and no hard quota, or need an A/B test with a stable CPU count. Before hardcoding it, investigate why the CPU count was off, the actual quota model, and the impact on GC/JIT/pools.

## 5. Runnable Program 1 — Reading CPU and Default Thread Pools

Create the file **`CpuRuntimeProbe.java`**:

~~~java
import java.lang.management.ManagementFactory;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ForkJoinPool;

public class CpuRuntimeProbe {
    public static void main(String[] args) {
        int cpus = Runtime.getRuntime().availableProcessors();
        int viaMxBean = ManagementFactory.getOperatingSystemMXBean()
                .getAvailableProcessors();
        ForkJoinPool privatePool = new ForkJoinPool();
        ExecutorService workStealing = Executors.newWorkStealingPool();

        try {
            int steal = workStealing instanceof ForkJoinPool
                    ? ((ForkJoinPool) workStealing).getParallelism()
                    : -1;

            System.out.println("runtime-cpus=" + cpus);
            System.out.println("mxbean-cpus=" + viaMxBean);
            System.out.println("same-cpu-report=" + (cpus == viaMxBean));
            System.out.println("private-forkjoin=" +
                    privatePool.getParallelism());
            System.out.println("work-stealing=" + steal);
            System.out.println("common-forkjoin=" +
                    ForkJoinPool.getCommonPoolParallelism());
        } finally {
            privatePool.shutdown();
            workStealing.shutdown();
        }
    }
}
~~~

Compile:

~~~bash
javac --release 10 CpuRuntimeProbe.java
~~~

Run three **separate** JVM processes with different overrides:

~~~bash
java -XX:ActiveProcessorCount=1 CpuRuntimeProbe
java -XX:ActiveProcessorCount=2 CpuRuntimeProbe
java -XX:ActiveProcessorCount=4 CpuRuntimeProbe
~~~

**Verified stdout on HotSpot 24.0.2** with `ActiveProcessorCount=1`:

~~~text
runtime-cpus=1
mxbean-cpus=1
same-cpu-report=true
private-forkjoin=1
work-stealing=1
common-forkjoin=1
~~~

With `ActiveProcessorCount=2`:

~~~text
runtime-cpus=2
mxbean-cpus=2
same-cpu-report=true
private-forkjoin=2
work-stealing=2
common-forkjoin=1
~~~

With `ActiveProcessorCount=4`:

~~~text
runtime-cpus=4
mxbean-cpus=4
same-cpu-report=true
private-forkjoin=4
work-stealing=4
common-forkjoin=3
~~~

### Why Doesn't `common-forkjoin` Always Equal `runtime-cpus`?

`new ForkJoinPool()` defaults to choosing target parallelism from `Runtime.availableProcessors()`, whereas the **common pool** has its own pool-creation policy. On the tested HotSpot/OpenJDK without other overrides, `ForkJoinPool.getCommonPoolParallelism()` is **1** for CPU=1/2 and **3** for CPU=4.

**Do not apply a hardcoded formula across all frameworks.** The common pool may be subject to system configuration or specific implementation behavior. The parallelism number **does not equal** the number of OS threads actually running simultaneously at one moment, nor is it the number of tasks completed per second.

`Executors.newWorkStealingPool()` is documented in Javadoc as selecting **target parallelism according to available processors**. On current OpenJDK, it returns a `ForkJoinPool`, so the example uses `instanceof` to retrieve parallelism. On another implementation, the example prints `-1` instead of assuming a cast is always safe.

**Point to re-verify in a real app:** a process with `ActiveProcessorCount=4` may cause a library to read `4` at startup to create four workers. However, if library configuration sets `pool.size=20`, the library's explicit value may override the default heuristic.

## 6. Automatic Java and Library Configuration: Different Types of Pools

### A. `ForkJoinPool`

`ForkJoinPool` is a work-stealing executor suited to many divisible tasks. The no-argument constructor:

~~~java
ForkJoinPool pool = new ForkJoinPool();
try {
    // Submit tasks to the pool when needed.
} finally {
    pool.shutdown();
}
~~~

This is a **code snippet inside a method**, requiring `import java.util.concurrent.ForkJoinPool`. According to Javadoc, the default target parallelism of this constructor is `Runtime.availableProcessors()`.

### B. Common Pool and Parallel Streams

`ForkJoinPool.commonPool()` is a shared pool for many fork/join tasks. **Parallel streams** typically use this pool in ordinary execution paths, though details can vary with the calling thread context and implementation.

~~~java
long count = java.util.stream.IntStream
        .range(0, 1_000)
        .parallel()
        .filter(n -> n % 2 == 0)
        .count();
~~~

The snippet above sits inside a method. The result `count` is `500` regardless of how many workers the JVM uses. CPU count affects **execution strategy**, and must not alter the logical result of a pure, correct parallel stream computation.

**Mistake:** seeing `availableProcessors()==2` and asserting `parallel()` always creates exactly two threads. Common pool parallelism and the caller thread can alter execution; worker count or scheduling is not a contract provided by `Stream.parallel()`.

### C. Default `CompletableFuture.supplyAsync`

Without passing an `Executor`, `CompletableFuture` typically uses the common pool; according to Javadoc, when the common pool **does not support a parallelism of at least 2**, the implementation may use **a separate thread for each async task**. This is a notable exception when a container/JVM reports a small CPU count.

~~~java
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> "done");
String result = future.join();
~~~

This is a **snippet inside a method** with `import java.util.concurrent.CompletableFuture`. The logical result is `done`, but **the type of thread running the supplier** can differ between CPU=1 and CPU=4, as shown in the complete program in section 9.

If you need concurrency limits or isolation for async tasks, **pass an application-managed `Executor`** instead of relying entirely on the default executor.

### D. `Executors.newFixedThreadPool`

~~~java
ExecutorService executor = Executors.newFixedThreadPool(6);
~~~

This is a snippet inside a method, requiring `ExecutorService` and `Executors`. This pool uses **6** as its explicit fixed target size; it **does not read CPU count to change 6 into `availableProcessors()`**. Even when `Runtime.availableProcessors()==2`, `getCorePoolSize()==6` and `getMaximumPoolSize()==6` in the standard `ThreadPoolExecutor` implementation.

A pool can have more threads than CPUs, especially for I/O-waiting workloads; that **does not create more CPU time**. For CPU-bound tasks, overprovisioning generally increases contention and context switching.

### E. GC/JIT and Frameworks Do Not All Share One Formula

HotSpot makes **ergonomic** decisions for GC and compiler thread counts based partly on processor count, collector, heap, configuration, and JDK version. The `ActiveProcessorCount` flag can influence those choices. **There is no guarantee that all GC/JIT thread counts always equal `availableProcessors()`**.

HTTP frameworks, event loops, message consumers, JDBC pools, or application executors usually have **their own configuration**. Some default to taking `availableProcessors()` and multiplying, subtracting, or clamping min/max; some use a constant; some depend on connection counts, I/O latency, or YAML configs. **Read the documentation for the exact library version in use** and inspect the actual configuration, rather than inferring from the library name.

## 7. Runnable Program 2 — Sizing a Pool with Explicit Bounds

If a CPU-bound workload is handled by a dedicated thread pool, one starting policy might take the JVM-reported CPU count while **capping at a max threshold** to avoid overly large pools on powerful hosts:

~~~java
static int cpuWorkers(int cpus) {
    return Math.max(1, Math.min(8, cpus));
}
~~~

This is a **method snippet**, not a mandatory rule for every application. Using max=8 is only an **example policy**; production applications must benchmark per workload.

For I/O-waiting workloads, more threads than CPU count may be needed, yet **there is no universal formula "I/O workers = 2 × CPUs."** Solely to illustrate differences among heuristics, the program below computes a bounded `ioHint`. **Do not deploy `ioHint` to production without measuring.**

Save **`CpuAwarePoolDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class CpuAwarePoolDemo {
    static int cpuWorkers(int cpu) {
        return Math.max(1, Math.min(8, cpu));
    }

    static int ioHint(int cpu) {
        return (int) Math.min(16L, Math.max(2L, 2L * cpu));
    }

    public static void main(String[] args) throws Exception {
        int cpu = Runtime.getRuntime().availableProcessors();
        int workers = cpuWorkers(cpu);
        ExecutorService executor =
                Executors.newFixedThreadPool(workers);

        try {
            List<Future<Integer>> results = new ArrayList<>();
            for (int n = 1; n <= 8; n++) {
                final int value = n;
                results.add(executor.submit(() -> value * value));
            }

            int sum = 0;
            for (Future<Integer> future : results) {
                sum += future.get();
            }

            System.out.println("cpus=" + cpu);
            System.out.println("cpu-workers=" + workers);
            System.out.println("io-hint=" + ioHint(cpu));
            System.out.println("completed-tasks=" + results.size());
            System.out.println("sum-squares=" + sum);
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Commands:

~~~bash
javac --release 10 CpuAwarePoolDemo.java
java -XX:ActiveProcessorCount=4 CpuAwarePoolDemo
~~~

**Verified stdout:**

~~~text
cpus=4
cpu-workers=4
io-hint=8
completed-tasks=8
sum-squares=204
~~~

**Explanation:**

- The JVM sees `4` CPUs due to `ActiveProcessorCount=4`.
- The CPU-bound heuristic clamps between 1 and 8, creating a 4-worker pool.
- `ioHint=8` is only an application formula example, **not a Java API automatically deciding I/O worker count**.
- Eight tasks computing squares from 1 to 8 sum to `204`, independent of worker count and scheduling order.
- `Future.get()` waits for tasks to complete so printed output is deterministic; `shutdown()` closes the pool.
- A real request server / I/O latency scenario must account for throughput, backpressure, queue limits, and external resources before choosing pool size.

**Safety note:** `Executors.newFixedThreadPool` uses an **unbounded queue** per Javadoc. If the request source can grow unboundedly, this creates a risk of queue buildup and memory pressure even when worker count is limited. For servers needing backpressure, you can use `ThreadPoolExecutor` with a bounded queue and an appropriate rejection policy.

## 8. Runnable Program 3 — Explicit Pools Do Not Shrink Automatically with CPU

Save file **`ExplicitFixedPoolDemo.java`**:

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadPoolExecutor;

public class ExplicitFixedPoolDemo {
    public static void main(String[] args) {
        int cpu = Runtime.getRuntime().availableProcessors();
        ThreadPoolExecutor executor =
                (ThreadPoolExecutor) Executors.newFixedThreadPool(6);

        try {
            System.out.println("available=" + cpu);
            System.out.println("fixed-core=" +
                    executor.getCorePoolSize());
            System.out.println("fixed-maximum=" +
                    executor.getMaximumPoolSize());
            System.out.println("hardcoded-differs=" +
                    (cpu != executor.getMaximumPoolSize()));
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Run:

~~~bash
javac --release 10 ExplicitFixedPoolDemo.java
java -XX:ActiveProcessorCount=2 ExplicitFixedPoolDemo
~~~

**Verified stdout on OpenJDK 24.0.2:**

~~~text
available=2
fixed-core=6
fixed-maximum=6
hardcoded-differs=true
~~~

**Meaning:** `newFixedThreadPool(6)` does not automatically turn into a pool of 2 just because the JVM reports 2 CPUs. Default settings computed by a library at **pool initialization time** do not automatically change when an operator modifies a Kubernetes CPU limit or edits an environment variable.

For pools handling critical work, maintain **explicit configuration, metrics, and a resize mechanism** if operational policy needs to respond to resource changes. Never resize a pool arbitrarily while tasks are running without considering lifecycle and queues.

## 9. Runnable Program 4 — `CompletableFuture` and the Low-CPU Case

An exception many overlook: when the common pool has a parallelism of only 1, `CompletableFuture`'s default executor **may use a separate thread** instead of a common-pool worker.

Save file **`AsyncDefaultsDemo.java`**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.ForkJoinWorkerThread;

public class AsyncDefaultsDemo {
    public static void main(String[] args) {
        int cpus = Runtime.getRuntime().availableProcessors();
        int common = ForkJoinPool.getCommonPoolParallelism();

        boolean onForkJoinWorker = CompletableFuture.supplyAsync(
                () -> Thread.currentThread()
                        instanceof ForkJoinWorkerThread)
                .join();

        System.out.println("cpus=" + cpus);
        System.out.println("common-parallelism=" + common);
        System.out.println("async-is-forkjoin-worker=" +
                onForkJoinWorker);
        System.out.println("async-fallback-when-small=" +
                (common <= 1 && !onForkJoinWorker));
    }
}
~~~

Run:

~~~bash
javac --release 10 AsyncDefaultsDemo.java
java -XX:ActiveProcessorCount=1 AsyncDefaultsDemo
java -XX:ActiveProcessorCount=4 AsyncDefaultsDemo
~~~

**Stdout on OpenJDK 24.0.2 when CPU=1:**

~~~text
cpus=1
common-parallelism=1
async-is-forkjoin-worker=false
async-fallback-when-small=true
~~~

**Stdout when CPU=4:**

~~~text
cpus=4
common-parallelism=3
async-is-forkjoin-worker=true
async-fallback-when-small=false
~~~

**Do not infer that `CompletableFuture.supplyAsync` always has a fixed thread pool sized to available processors.** The runtime uses the common pool when parallelism suffices, and has a fallback policy when it is too small; Javadoc notes this. Common pool configuration, classloader/implementation, and initialization timing can affect results.

If the application needs specific concurrency/backpressure policies, use the overload taking an `Executor`:

~~~java
ExecutorService custom = Executors.newFixedThreadPool(3);
try {
    CompletableFuture<String> task = CompletableFuture.supplyAsync(
            () -> "done", custom);
    String result = task.join();
} finally {
    custom.shutdown();
}
~~~

This is a **code snippet inside a method**, requiring `CompletableFuture`, `ExecutorService`, and `Executors`. It does not derive 3 from CPU count; `3` is a policy supplied by the programmer.

**Modern Java note:** since Java 21, virtual threads are a stable API and their scheduler also makes parallelism decisions based on available processors, yet **the number of virtual threads is not capped at the CPU count**. Do not use this feature in the `--release 10` programs of this article; if a Java 21+ project uses virtual threads, consult dedicated documentation on carrier schedulers, pinning, and backpressure.

## 10. Runnable Program 5 — Illustrative CPU Quota Model

The Java standard library **does not provide a portable API to read cgroup quotas on every OS and reproduce HotSpot's entire algorithm**. We can illustrate the idea of **rounding CPU quota** and **respecting affinity limits** with a small function, while distinguishing the **explanatory model** from the **actual JVM implementation**.

File **`QuotaModelDemo.java`**:

~~~java
public class QuotaModelDemo {
    static int exampleCpuHint(int affinity, long quota, long period) {
        if (affinity < 1 || period <= 0) {
            throw new IllegalArgumentException();
        }
        if (quota < 0) {
            return affinity;
        }
        long quotaCpus = Math.max(
                1L, (quota + period - 1) / period);
        return (int) Math.min((long) affinity, quotaCpus);
    }

    public static void main(String[] args) {
        System.out.println("quota-1.5-on-4=" +
                exampleCpuHint(4, 150000, 100000));
        System.out.println("quota-3-on-2=" +
                exampleCpuHint(2, 300000, 100000));
        System.out.println("quota-unlimited-on-4=" +
                exampleCpuHint(4, -1, 100000));
        System.out.println("quota-0.5-on-4=" +
                exampleCpuHint(4, 50000, 100000));
    }
}
~~~

Run:

~~~bash
javac --release 10 QuotaModelDemo.java
java QuotaModelDemo
~~~

**Verified stdout:**

~~~text
quota-1.5-on-4=2
quota-3-on-2=2
quota-unlimited-on-4=4
quota-0.5-on-4=1
~~~

The program only illustrates **`ceil(quota / period)` capped by a supplied affinity count**. It **does not** read real cgroups, know about parent cgroups, or manage CPU scheduling, and **must not be used to replace VM/container detection algorithms in production**. In a real environment, the kernel and JVM impose additional constraints. In particular, a fractional quota does not guarantee the program can consume every full processor suggested by the integer result.

If computing quotas with large numbers outside the example range, check for overflow and validity; this function is not a complete cgroup parser.

## 11. Real Linux Docker Experiment: Let the JVM Auto-Detect and Cross-Check

The Windows tests verified `-XX:ActiveProcessorCount` and auto-pool heuristics. To **verify cgroup/container awareness**, run HotSpot **inside a Linux container** with real resource limits, then cross-check `Runtime.availableProcessors()` and cgroup parameters.

### Create a Minimal Demo Image

Step 1: in the directory containing `CpuRuntimeProbe.java` from section 5, compile:

~~~bash
javac --release 10 CpuRuntimeProbe.java
~~~

Step 2: create a **`Dockerfile`** in the same directory:

~~~dockerfile
FROM eclipse-temurin:25-jre
WORKDIR /app
COPY CpuRuntimeProbe.class /app/CpuRuntimeProbe.class
ENTRYPOINT ["java", "-cp", "/app", "CpuRuntimeProbe"]
~~~

Step 3: build the image and run using Docker Engine in Linux containers mode:

~~~bash
docker build -t cpu-probe .
docker run --rm --cpus=1.5 cpu-probe
~~~

**Do not hardcode stdout** for the container run, as results also depend on the JDK image, kernel, cpuset, parent cgroup, and host. With a 1.5 CPU quota, a suitable Linux HotSpot will often report 2 processors due to quota rounding, **but you must read the actual output**.

### Separating Container Quota from JVM Override

~~~bash
docker run --rm --cpus=1.5 --entrypoint java cpu-probe -XX:ActiveProcessorCount=1 -cp /app CpuRuntimeProbe
~~~

The second command **keeps the Docker 1.5 CPU quota**, while instructing HotSpot to use **1 active processor** for ergonomics. It **does not change the kernel quota from 1.5 down to 1.0 CPU**.

Run Linux diagnostics (note: `-XshowSettings:system` is supported in Oracle docs only on Linux):

~~~bash
docker run --rm --cpus=1.5 --entrypoint java cpu-probe -XshowSettings:system -version
~~~

Inspect container provider, CPU quota/period, and cpuset info if displayed. For more detail:

~~~bash
docker run --rm --cpus=1.5 --entrypoint java cpu-probe -Xlog:os+container=trace -version
~~~

Trace logs can be voluminous and outputs vary across VMs; this is a **debugging tool**, not a routine benchmark.

**Reproducibility:** the JDK in the Dockerfile may differ from the JDK on the build machine, yet bytecode compiled with `--release 10` conforms to the Java 10 API/bytecode level; the example uses only Java APIs available since then. If reproducible build policies are required, pin the image by digest and preserve artifact/JDK metadata during benchmarking.

## 12. With Kubernetes, `requests.cpu` and `limits.cpu` Do Not Have the Same Meaning

A container resource configuration snippet:

~~~yaml
resources:
  requests:
    cpu: "500m"
  limits:
    cpu: "1500m"
~~~

This is a **YAML fragment inside a container spec**, not a complete Deployment manifest.

- `requests.cpu: 500m` means requesting **0.5 CPU** for scheduling/resource allocation. In cgroups, weight/shares mechanisms may reflect the requested resource, but **it is not a hard limit equating to 0.5 processor**.
- `limits.cpu: 1500m` is typically enforced as a **1.5 CPU bandwidth quota** on Linux systems with cgroup limit enforcement. The container can be throttled when exhausting CPU time.
- With modern HotSpot, the JVM will **not use CPU shares/weights as the CPU count by default** as some older versions did. It may rely on quota and affinity/cpuset; a 1.5 quota can round to **2** active processors.
- If **no** CPU limit is set and only request/weight exists, the JVM may see **more CPUs than the request**, depending on affinity, actual cgroups, and platform. That is not a Java bug when request is not a hard cap.
- Some CPU Manager environments may use cpusets for certain workloads; inspect effective CPUs inside the container rather than guessing from YAML alone.
- Set `-XX:ActiveProcessorCount` only when policy requires; **do not** treat this flag as a replacement for a Kubernetes resource limit.

**Misconfiguration example:** a pod requests 500m, sets no CPU limit, and runs a framework that scales worker count by the node's 32 logical CPUs. The JVM may see many CPUs because there is no hard quota; the framework pool spawns too many workers for the desired throughput, causing contention. The fix is to review resource policies, configure framework/worker settings, and measure in practice — **not re-enabling the obsolete `UseContainerCpuShares` flag** from old tutorials.

### When Resources Change After the JVM Has Started

Oracle Javadoc states `Runtime.availableProcessors()` **may change** during an invocation. However, many libraries create pools **once at startup** and keep that size until reconfigured/restarted. A CPU limit change does not guarantee all pools and JVM subsystems adjust instantaneously.

If a system requires continuous vertical autoscaling, design explicit **mechanisms to re-read processor count, dynamically reconfigure pools, or perform rolling restarts**. Also check compatibility when cgroups change, along with CPU throttling, pool queues, and tail latency metrics.

## 13. How to Investigate If `availableProcessors()` Is Unexpected

### Step 1 — Confirm Where the JVM Is Running

~~~bash
java -version
~~~

Inspect vendor, feature release, and build. A Linux container has its own JVM separate from the host. Do not take the `java` version on a dev machine and assume it applies to the JVM running inside the pod.

### Step 2 — Read the Number from the JVM Inside the Container

Run `CpuRuntimeProbe` using the exact entrypoint/container under investigation. Compare `Runtime.availableProcessors()` and `OperatingSystemMXBean.getAvailableProcessors()` (the two APIs share an equivalent contract), while recording parallelism of relevant pools.

### Step 3 — Check Cgroups and Affinity

Use `-XshowSettings:system` on Linux, `-Xlog:os+container=trace` when needed, and cgroup data exposed by the deployment environment. For cgroups v2, inspect `cpu.max`, `cpuset.cpus.effective`, and limits from parent cgroups; for cgroups v1, inspect corresponding quota/period and cpuset.

### Step 4 — Check Flags and Policies

- Is `-XX:ActiveProcessorCount=N` in JVM arguments or `JAVA_TOOL_OPTIONS`?
- Did anyone intentionally disable `UseContainerSupport` on **Linux**?
- Does the image have an older JDK lacking cgroups v2 support?
- Is CPU configured via "shares/weight" without a hard quota?
- What is the actual CPU affinity or cpuset?
- Where are library-specific thread pool flags configured, separate from the JVM global CPU count?

### Step 5 — Observe Actual Pools

`ForkJoinPool.getCommonPoolParallelism()`, `ThreadPoolExecutor.getCorePoolSize()/getMaximumPoolSize()`, and framework metrics reveal the **actual sizes in use**. Do not just check `availableProcessors` and assume every pool matches.

### Step 6 — Benchmark with Clear Goals

Measure CPU-bound throughput, runnable tasks, queue time, context switches, cgroup throttling, GC pauses, CPU utilization, and request latency. More workers are **not always** better; fewer workers are **not always** better. Consider CPU/I/O load and backpressure.

## 14. CPU Count Changes Library Defaults in Various Ways

| Component | Relationship with `availableProcessors` | Pitfall to remember |
| --- | --- | --- |
| `Runtime.availableProcessors()` | Returns the processor count the JVM sees | Not CPU utilization or physical cores |
| `OperatingSystemMXBean.getAvailableProcessors()` | Equivalent available processor count | Not an independent quota measurement |
| `new ForkJoinPool()` | Default target parallelism per CPUs | Does not mean that many threads are actively running |
| `Executors.newWorkStealingPool()` | Target parallelism per CPUs | Implementation may differ; do not cast without checking |
| `ForkJoinPool.commonPool()` | Has its own policy, usually related to CPUs | Has system properties and minimum rules; not always equal to CPUs |
| `Stream.parallel()` | Typically leverages the common FJP | Does not promise fixed worker counts; workload determines benefit |
| `CompletableFuture.supplyAsync` | Typically common pool; fallback if parallelism too small | In a JVM seeing 1 CPU, may spawn a separate thread per async task |
| `Executors.newFixedThreadPool(6)` | **6 is an explicit configuration**, does not read CPUs | Pool of 6 still exists when JVM sees 2 CPUs |
| `ThreadPoolExecutor` | Depends on core/max/queue params set by app | Requires capacity planning, backpressure |
| HotSpot GC/JIT | Uses CPU count in ergonomics | Exact thread counts depend on GC/JDK/flags, not mechanically equal to CPUs |
| HTTP/event-loop/JDBC/consumer frameworks | **Depends on library version's own policy** | Must read docs and measure; do not assume the same multiplier |
| Java 21+ virtual thread scheduler | Default carrier scheduler relates to available processors | Virtual thread count **does not equal** carrier target parallelism |

### About `ForkJoinPool.common.parallelism`

Some older applications set the `java.util.concurrent.ForkJoinPool.common.parallelism` system property to change the common pool level. Newer JDK Javadoc warns **against** using this property as a default tuning approach (newer JDKs offer other configuration mechanisms). If an application needs an isolated executor, prefer **creating and managing a dedicated pool** rather than altering the shared common pool behavior for other libraries.

For an application remaining Java 10-compatible, `new ForkJoinPool(parallelism)` is a long-standing explicit choice; **do not put JDK 19+-only APIs** into `--release 10` code without a dedicated compile target design.

## 15. Common Mistakes and Consequences

| Mistake | Consequence | Correct practice |
| --- | --- | --- |
| "Host has 32 CPUs so JVM always sees 32" | Ignores cgroup quota/cpuset | Read CPU from the **JVM inside the container** |
| "`availableProcessors()` returns current CPU load" | Wrong sizing, confusing CPU count with CPU % | Use separate CPU utilization metrics |
| "CPU limit 1500m means JVM has exactly 1.5 threads" | Misunderstands integers and the scheduler | Distinguish CPU time quota from active CPU count |
| "CPU request 500m forces JVM to see 1 CPU" | Shares/weight are not hard quotas | Understand `requests` vs `limits` |
| "CPU shares are always used to compute processor count" | Outdated citation, wrong for JDK 19+ | Track container detection changes |
| "Every JDK 10 supports cgroups v2" | Modern Linux environments may fall back to host count | Choose a JDK with cgroups v2 support |
| "`-XX:ActiveProcessorCount=4` grants 4 real cores" | Overprovisioning, throttling | Flag only overrides JVM count, does not edit quota |
| "`-XX:-UseContainerSupport` runs on all OSes" | Windows JDK may report unrecognized VM option | Use only on supported platforms (Linux) |
| "`availableProcessors()==4` means common pool is always 4" | Common FJP has its own policy | Call `getCommonPoolParallelism()` |
| "`CompletableFuture` always uses a common worker" | When common parallelism <= 1, may use fallback thread | Check Javadoc and test with CPU=1 |
| "`newFixedThreadPool(20)` shrinks when CPU count drops" | Pool retains configured max | Need resize/restart/explicit config policy |
| "Setting CPU-bound workers to 10x CPUs is always faster" | Context switching and quota throttling | Benchmark, control concurrency |
| "I/O pool must always equal 2 × CPUs" | Formula does not fit all I/O/latency patterns | Measure wait time, queues, and remote capacity |
| "More workers always yield higher throughput" | Shared resources become bottlenecks | Measure p95/p99, throttling, GC, and backpressure |
| "When resource limits change, all pools resize automatically" | Pools initialized once may retain old size | Monitor and reconfigure intentionally |
| "Lowering `availableProcessors()` replaces K8s CPU limit" | Does not enforce a hard quota | CPU limit is managed by cgroup/orchestrator |
| "A Windows JVM's CPU count measures a Linux container's cgroups" | Confuses two separate environments | Run probe **inside the Linux container** |
| "A laptop test proves container awareness" | No Linux cgroups to verify | Separate JVM override tests from Docker cgroup tests |
| "A model formula is the complete HotSpot source code" | Omits quota/affinity/parent cgroups/JDK changes | Consult HotSpot source and real data |

## 16. Production Testing and Configuration Checklist

Before deploying a Java service into containers, verify:

1. **Real JDK in image**: vendor/build/version matches the host's cgroups type.
2. **Container awareness**: on Linux, `UseContainerSupport` is not unintentionally disabled.
3. **CPU quota/period**: is there a hard limit or only shares/weight? What are the real cgroup values?
4. **Cpuset/affinity**: which logical CPUs can the process actually run on?
5. **CPU override**: is `-XX:ActiveProcessorCount` in flags or environment variables?
6. **JVM-reported value**: what does `Runtime.availableProcessors()` print inside the container?
7. **Default parallelism**: what numbers do `ForkJoinPool.commonPool`, `new ForkJoinPool`, and work-stealing pools receive?
8. **Explicit executors**: do `ThreadPoolExecutor`, server pools, event loops, and consumer pools have separate configs?
9. **Async tasks**: under low CPU, does `CompletableFuture`/common pool policy alter how workers are created?
10. **CPU-bound vs I/O-bound**: is pool size chosen based on workload characteristics instead of blindly multiplying CPUs?
11. **Backpressure and queues**: are there queue bounds, timeouts, rejections, and overload observability?
12. **GC/JIT ergonomics**: are there automatic GC/compiler flags needing observation or benchmarking when CPU count changes?
13. **CPU throttling**: is the pod/container heavily throttled at high p95/p99?
14. **Runtime CPU resource changes**: do library pools refresh/reconfigure/restart?
15. **Cross-platform**: `UseContainerSupport` and `-XshowSettings:system` are used only where supported.
16. **New JDK testing**: default `cpu.shares` policy changed in JDK 19; do not use removed legacy flags.
17. **Mandatory bounds**: if the service must have a concrete worker limit, express it in app config and verify metrics, rather than relying solely on JVM flags.
18. **Reproducibility**: pin image build, resource limits, JVM args, and workload when comparing performance.

**Three test groups should be separated:** (A) correctness of Java algorithms regardless of CPUs, (B) JVM `availableProcessors` and worker sizing under `ActiveProcessorCount`, (C) real Linux cgroup detection in Docker/Kubernetes. Do not use group B results to claim group C was tested.

## 17. Self-Check Questions

1. Is `Runtime.availableProcessors()` a new API added only in Java 10, or did it exist before?
2. What improvement did Java 10 introduce regarding container CPUs?
3. Why can a 32-logical-CPU host report `availableProcessors()==2` inside a container?
4. Does a `150000/100000` CPU quota mean the CPU count returns the floating-point value 1.5?
5. Is a 500m CPU request equivalent to a 0.5 CPU hard limit?
6. Since JDK 19, does HotSpot still use `cpu.shares` by default to determine active processor count?
7. Why should early JDK 10 not be assumed to support cgroups v2?
8. Does `-XX:ActiveProcessorCount=4` make the kernel grant 4 real CPUs?
9. Should `-XX:-UseContainerSupport` be run on a Windows JDK?
10. Do `new ForkJoinPool()` and `ForkJoinPool.commonPool()` necessarily always have the same target parallelism?
11. Why, when the JVM sees only one CPU, might `CompletableFuture.supplyAsync` not run on a common pool worker?
12. Does `Executors.newFixedThreadPool(6)` automatically switch to 2 threads when `availableProcessors()==2`?
13. Why can a CPU-bound pool with 16 workers be slower than a 2-worker pool when capped at 1.5 CPUs?
14. What is `-XshowSettings:system` used to diagnose on Linux?
15. If the CPU limit changes while the JVM is running, do previously created pools definitely resize?
16. What must be verified to distinguish "the JVM knows how many CPUs exist" from "the application utilizes CPUs effectively"?
17. Do Java 21+ virtual threads mean the number of virtual threads always equals active processors?
18. For a framework with unknown default pool size, is reading `availableProcessors()` alone enough to assert the worker count?

**Answers:**

1. It has existed since **Java 1.4**; Java 10 improved **HotSpot container awareness**, not invented the API.
2. HotSpot uses container resource information on Linux when determining processors and memory to configure the JVM.
3. The JVM may consider cgroup quota, cpuset/affinity, or an `ActiveProcessorCount` override.
4. No. The API returns `int`; fractional quota models are typically rounded to produce an integer CPU hint.
5. No. Request is for scheduling/weight; hard limit is a separate condition.
6. **Not by default on JDK 19+**; the old mechanism leading to underutilization was changed.
7. Cgroups v2 was added in **JDK 15** and backported to certain update lines.
8. No. The flag overrides JVM heuristics, without modifying kernel quota.
9. No; `UseContainerSupport` docs apply Linux-only, and the tested Windows JVM rejected the flag.
10. No. The common pool has its own policy and can be configured independently.
11. Javadoc states when common pool parallelism is less than 2, `CompletableFuture` may use a separate thread per async task.
12. No. `6` is an explicit value in the constructor.
13. Many workers contend for quota-limited/throttled CPU time; scheduling/contention overhead can rise.
14. Displays host/container info and several cgroup settings detected by the JVM.
15. Not guaranteed; many pools size at initialization and require reconfiguration.
16. Measure actual throughput, latency, CPU utilization/throttling, queue/GC, and worker states.
17. No. Carrier schedulers have their own parallelism; virtual task/thread count does not equal CPUs.
18. No. Libraries have their own defaults, min/max, multipliers, and overrides; you must check docs/config/metrics.

## 18. Official Documentation and Current Sources

- **Oracle Java SE 25 `Runtime.availableProcessors()` — contract for JVM-visible processor count and mutability:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html
- **Oracle Java SE 25 `OperatingSystemMXBean.getAvailableProcessors()`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/OperatingSystemMXBean.html
- **Oracle JDK 25 `java` command — `ActiveProcessorCount`, `UseContainerSupport`, `-XshowSettings:system`, and logging:** https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- **Oracle JDK 27 `java` command — confirms container-awareness and CPU override remain current:** https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html
- **Oracle JDK 25 `ForkJoinPool` — common pool, parallelism, and default constructor:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html
- **Oracle JDK 25 `Executors` — `newWorkStealingPool`/`newFixedThreadPool`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html
- **Oracle JDK 25 `CompletableFuture` — default async executor, low common pool parallelism case:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- **OpenJDK current HotSpot source — `os_linux.cpp`, `active_processor_count`/cgroup quota/affinity:** https://github.com/openjdk/jdk/blob/master/src/hotspot/os/linux/os_linux.cpp
- **Oracle JDK 19 Release Notes — CPU shares ignored when computing active processor count (JDK-8281181):** https://www.oracle.com/java/technologies/javase/19-relnote-issues.html
- **OpenJDK JDK-8146115 — Java Improvements for Docker Containers (JDK 10):** https://bugs.openjdk.org/browse/JDK-8146115
- **OpenJDK JDK-8230305 — cgroups v2 resource detection:** https://bugs.openjdk.org/browse/JDK-8230305
- **Kubernetes — cgroups v2 and JDK support requirements:** https://kubernetes.io/docs/concepts/architecture/cgroups/
- **Oracle JDK 25 `VirtualThreadSchedulerMXBean` — default scheduler parallelism based on available CPUs:** https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html

**Conclusion:** `Runtime.availableProcessors()` returns **the number of processors the JVM sees**, not directly measuring CPU load, physical cores, or fractional CPU quota. Inside a **Linux container**, modern HotSpot uses cgroup quota and affinity/cpuset data to determine CPU count, possibly rounding fractional quotas to an integer; since **JDK 19**, it no longer defaults to using CPU shares as CPU count. **`-XX:ActiveProcessorCount=N`** can override the CPU count used for ergonomics, yet **does not change the kernel's hard limit**. Several Java utilities such as `ForkJoinPool` and `Executors.newWorkStealingPool` use this information for sizing, while the common pool, `CompletableFuture`, server pools, and other libraries maintain their own policies. **Measure with the actual JVM inside the container**, verify actual cgroups/flags/pools, pick worker sizes according to the workload, and assert performance only after controlled benchmarking.