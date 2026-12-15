# Impact on GC Thread Counts and Executors Using Default Configuration

*Java 10 topic — CPU in containers. This lesson explains how HotSpot determines **effective CPUs** when running in a Linux container, why that number affects garbage collection (GC) worker counts, `ForkJoinPool`, parallel streams, and certain default `Executor`s; and how to inspect, intentionally configure, and measure latency under CPU limits. Knowledge is presented according to behavior still applicable on Java 17+, while noting important changes in JDK 19 and JDK 25.*

## 1. Scenario: Container Has 2 vCPUs While Host Has 32 CPUs

A Java service runs inside a Linux container on a 32 physical/logical CPU machine. The deployment imposes a CPU limit equivalent to **2 vCPUs**. Consider two cases:

- The JVM detects **32 CPUs** like the host and automatically creates many GC workers, compiler workers, and work-stealing workers.
- The JVM detects **2 effective CPUs** per quota/affinity and picks more appropriate pool sizes.

This is not just a difference in a printed line:

~~~java
int cpus = Runtime.getRuntime().availableProcessors();
~~~

The CPU count seen by the JVM can **govern many automatic decisions at startup**:

~~~text
CPU quota / cpuset / OS affinity / HotSpot overrides
                       │
                       ▼
       HotSpot's active processor count
                       │
       ┌───────────────┼──────────────────┬───────────────────┐
       ▼               ▼                  ▼                   ▼
 availableProcessors  GC worker sizing   ForkJoinPool       JVM/framework
     in Java         (by collector)      common/default     heuristics
                       │                  │                   │
                       ▼                  ▼                   ▼
              GC pause/CPU usage    parallel streams       CPU contention
                                     async work             and tail latency
~~~

If the worker count is too large relative to CPU quota, threads contend with one another and can increase **CFS throttling**, context switching, request latency, or GC pauses. If too small, CPUs sit idle despite parallelizable application work.

**Conclusion first:** effective CPU count is an **input to heuristics**, **not** a rule guaranteeing "a 2-CPU container has exactly 2 threads in the whole process" or "every executor has size 2."

## 2. What Did Java 10 Change?

Starting in **JDK 10**, HotSpot added support for detecting Linux container CPU/memory resources, with the `-XX:+UseContainerSupport` option enabled by default on corresponding HotSpots. This lets the JVM use cgroup/quota/cpuset information instead of looking only at host CPU counts.

The key Java API remains:

~~~java
Runtime.getRuntime().availableProcessors()
~~~

This is the **number of processors the JVM considers available**, not necessarily the machine's physical core count. How it is determined exactly depends on OS, CPU affinity, cgroup version, container runtime, JDK build, and VM flags.

Flags that continue to have meaning on current HotSpot:

~~~text
-XX:+UseContainerSupport
-XX:-UseContainerSupport
-XX:ActiveProcessorCount=N
-Xlog:os+container=trace
~~~

Where:

- `UseContainerSupport` is the Linux container support mechanism, enabled by default where HotSpot supports it.
- `-XX:ActiveProcessorCount=N` **overrides the CPU count the VM uses for sizing worker pools and corresponding APIs**. It remains effective even when `UseContainerSupport` is disabled, per Java 25 launcher docs.
- `-Xlog:os+container=trace` lets you inspect container detection diagnostics on Linux HotSpot; do not use these logs as a business API.
- HotSpot flags are not a Java SE contract for every JVM implementation. Identify the actual distribution and runtime.

**Very important note:** `UseContainerSupport` is **Linux-only** according to HotSpot documentation. In the Windows experiment below, `ActiveProcessorCount` works, whereas `-XX:-UseContainerSupport` **was not recognized by the tested Windows JVM**. Therefore, do not use Windows experiments to claim verification of Linux container cgroup reading.

### 2.1. Container CPU Detection Is Not a Physical Limit Enforced by the JVM

`-XX:ActiveProcessorCount=2` makes HotSpot compute as though there are 2 effective CPUs. It **does not** force the kernel to restrict the process to 2 physical CPUs, does not set a Linux cgroup quota, and does not forbid every executor from creating more than 2 threads.

To truly limit CPU time for a container, configure limits at the container orchestrator/kernel. The VM option mainly controls **resource heuristics**.

### 2.2. Do Not Use Historical CPU Shares Flags as a Modern Solution

Starting in JDK 19, HotSpot **ignores CPU shares by default** when computing active processor count; LTS update releases may receive backports depending on the vendor. Previously, treating CPU shares as a hard limit could cause the JVM to see fewer CPUs than actually usable, causing underloading.

Do not follow old guides recommending `-XX:+UseContainerCpuShares` to "fix CPU count" on modern JDKs; that flag was removed in JDK 21. Rely on CPU **quota, cpuset/affinity**, or an `-XX:ActiveProcessorCount` explicitly chosen according to operational budget.

## 3. CPU Quota, Cpuset, Shares/Weight, and Requests Differ

### 3.1. CPU Quota — Limiting CPU Time

On Linux cgroup v2, the `cpu.max` file has the form:

~~~text
150000 100000
~~~

The two values are **quota** and **period** in microseconds. In this example, the container can use a total of 150,000 μs of CPU per 100,000 μs interval, equivalent to **1.5 CPUs**.

Current JVMs on Linux can take that limit to compute **active processors**; fractional quotas are **rounded up** when represented as an integer effective CPU count, while still subject to affinity/cpuset constraints. Thus a 1.5 CPU quota typically yields **2**, not a guarantee of sustained 2-CPU capacity at all times.

~~~text
quota/period = 150000 / 100000 = 1.5
active CPU heuristic: ceil(1.5) = 2 (if affinity/cpuset is not lower)
~~~

Do not infer from this result that the JVM "can continuously use 2 full CPUs." The kernel still applies the quota of **1.5 CPUs average time per period**. When workers run at full capacity together, the container can be throttled.

### 3.2. CPU Set and Affinity

Linux cgroup v2 `cpuset.cpus.effective` indicates which CPU IDs tasks can use. For example:

~~~text
0-1
~~~

represents two available CPU IDs; another `cpuset.cpus.effective` may have non-contiguous ranges.

CPU affinity or cpuset can make the usable CPU count for a container **smaller than the quota**. How HotSpot combines them depends on JDK/implementation, so cross-check the JVM-visible CPU count using `availableProcessors()` and VM diagnostics in the deployment environment.

### 3.3. CPU Shares/Weight Are Not Quota

Cgroup `cpu.weight` (v2) or the CPU shares concept from prior runtimes is a **weight for sharing CPU under contention**, not an absolute CPU time ceiling like `cpu.max`. When the host is idle, a container can use more CPU than its "relative weight" suggests.

Because newer JDKs do not use CPU shares by default to compute worker counts, a container **with only a CPU request/weight and no hard CPU limit** may see more CPUs than expected by the deployer. The application may spawn many workers based on host/affinity CPUs. This case is especially important when deploying to platforms that allocate CPU via shares/weight without setting a CFS quota.

### 3.4. Kubernetes `requests.cpu` Differs from `limits.cpu`

Example:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: java-cpu-demo
spec:
  containers:
    - name: app
      image: example/java-cpu-demo:1.0
      resources:
        requests:
          cpu: "500m"
          memory: "512Mi"
        limits:
          cpu: "1500m"
          memory: "512Mi"
~~~

The YAML example illustrates a syntactically valid Kubernetes configuration; the image name is purely an internal deployment example, **not claiming that image exists in a public registry**.

- `requests.cpu: 500m` serves scheduling/guaranteed resource sharing per cluster policy, **not meaning** the VM is guaranteed to see 0.5 CPU.
- `limits.cpu: 1500m` typically maps to a CFS quota of 1.5 CPUs.
- The JVM may report `availableProcessors() == 2` if quota is 1.5 and affinity permits, though **it is not guaranteed** across all cgroups/JDKs/hosts.
- Without `limits.cpu`, the JVM may see more CPUs than the request; there is no longer a hard quota cap.
- Raising the CPU limit can improve throughput, yet if more workers run concurrently, memory/CPU contention and GC must be re-measured.

When encountering unexpected values, read `cpu.max`, `cpuset.cpus.effective`, `cpu.stat`, and container-detection logs inside the exact container.

## 4. The Path from Effective CPUs to GC

HotSpot makes **ergonomic** decisions on GC worker counts based on effective CPUs, collector, and heap configuration.

Two typical options:

~~~text
-XX:ParallelGCThreads=N
-XX:ConcGCThreads=N
~~~

### 4.1. `ParallelGCThreads`

This configures the worker count for certain **parallel GC** tasks, especially during stop-the-world phases depending on the collector. Java 25 documentation states the default **depends on available CPUs and the chosen collector**.

Example with G1:

~~~bash
java -XX:+UseG1GC -XX:ParallelGCThreads=2 -Xmx256m MyApp
~~~

This flag sets the relevant parallel GC worker count per the implementation. It **does not** mean the application has only two threads, nor does it guarantee every pause uses up to two actual workers. The collector can dynamically choose active worker count based on work region sizes and heap state.

**Do not treat `ParallelGCThreads` equal to `Runtime.availableProcessors()` as a fixed rule.** Some collectors/versions use different formulas and caps, especially with dozens of CPUs.

### 4.2. `ConcGCThreads`

Some collectors support **concurrent GC work** while Java mutators continue running. `ConcGCThreads` configures the worker count for those phases.

Example:

~~~bash
java -XX:+UseG1GC -XX:ConcGCThreads=2 -Xmx256m MyApp
~~~

The default for `ConcGCThreads` is calculated by HotSpot from parallel workers/CPUs; current JDK guidance cites an estimate around **one quarter of Parallel GC threads** for relevant configs. Yet it still depends on collector, heuristics, caps, and version.

**Distinguish:**

- Increasing STW parallel GC workers can shorten pauses partially when CPU suffices, yet increases CPU bursts.
- Increasing concurrent GC workers can speed up heap cleanup during concurrent phases, yet **contends for CPU with application threads** and can increase request latency.
- Low quota + too many GC workers can cause CPU throttling, degrading performance even though "more threads" sounds faster.

There is no single optimal `ParallelGCThreads`/`ConcGCThreads` value for all workloads. Measure GC pauses, throughput, CPU utilization, and throttling together.

### 4.3. Different Collectors Do Not Share the Same Worker Model

- **G1**: has STW workers and concurrent workers, influenced by CPU count.
- **Parallel GC**: primarily optimizes throughput with parallel GC workers, with its own sizing rules.
- **ZGC/Shenandoah**: perform much concurrent work; policies/flags may differ, especially across JDK releases.
- **Serial GC**: inherently uses single-threaded tasks; do not apply G1's `ParallelGCThreads` formula as if identical.

Therefore, this article uses **G1 in experiments** to provide a verifiable example, without generalizing those worker numbers as a standard for all collectors.

### 4.4. GC Worker Count Is Not Total Native Threads

The log lines:

~~~text
Parallel Workers: 4
Concurrent Workers: 1
~~~

state the GC worker configuration at initialization, **not** that the Java process has only 5 OS threads, nor guaranteeing exactly 4 busy workers on every pause.

A JVM has Java application threads, JIT compiler threads, reference handlers, signal/service threads, GC workers, and other internal threads. Do not deduce total OS thread count by summing these two GC numbers.

## 5. How Does GC Worker Count Change When Effective CPUs Change?

To isolate CPU heuristic behavior from container runtimes, experiments use HotSpot **JDK 24 on Windows** with `-XX:ActiveProcessorCount=N`. This flag works on Windows HotSpot and changes `availableProcessors()`/GC sizing. This is **not a Linux cgroup test**, but a check of the VM's CPU-count calculation path.

Illustrative command for N=4:

~~~bash
java -XX:ActiveProcessorCount=4 \
     -XX:+UseG1GC -Xms128m -Xmx128m \
     -Xlog:gc+init=info \
     -cp . ContainerCpuPoolDemo
~~~

In experiments, `-Xlog:gc+init=info` may report:

~~~text
CPUs: 28 total, 4 available
Parallel Workers: 4
Concurrent Workers: 1
Concurrent Refinement Workers: 4
~~~

`28 total` is a characteristic of the tested machine; **not the reader's default CPU count**. `4 available` is the overridden CPU count. Names and counts of GC worker types depend on JDK/collector.

### 5.1. Actual Experiment Results Table

| `ActiveProcessorCount` | `availableProcessors()` | G1 Parallel Workers | G1 Concurrent Workers | G1 Concurrent Refinement Workers |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 1 | 1 |
| 2 | 2 | 2 | 1 | 2 |
| 4 | 4 | 4 | 1 | 4 |
| 8 | 8 | 8 | 2 | 8 |

These are **actual figures on a JDK 24 G1** with fixed 128 MiB heap and CPU override flag. They demonstrate the direction of impact, **not an invariant rule** like "every 8-CPU JVM has Concurrent Workers=2."

### 5.2. How to Read Ergonomic Flags

~~~bash
java -XX:ActiveProcessorCount=4 \
     -XX:+UseG1GC -Xms128m -Xmx128m \
     -XX:+PrintFlagsFinal -cp . ContainerCpuPoolDemo
~~~

Look for two lines:

~~~text
ParallelGCThreads
ConcGCThreads
~~~

In the CPU=4 run, values were **4** and **1** respectively. On PowerShell:

~~~powershell
java -XX:ActiveProcessorCount=4 -XX:+UseG1GC -Xms128m -Xmx128m -XX:+PrintFlagsFinal -cp . ContainerCpuPoolDemo | Select-String 'ParallelGCThreads|ConcGCThreads'
~~~

**Note:** `PrintFlagsFinal` shows the VM's configured/ergonomic values. Do not take these numbers alone and conclude GC latency will drop; measure pause durations under a production workload.

## 6. How Does Effective CPU Affect `ForkJoinPool.commonPool()`?

`ForkJoinPool` is the infrastructure running many parallel and work-stealing tasks in Java. The **common pool** is the JVM-wide pool used by many APIs, including `parallelStream()` in normal contexts and many forms of `CompletableFuture` async.

Example:

~~~java
int cpus = Runtime.getRuntime().availableProcessors();

int commonParallelism =
        ForkJoinPool.commonPool().getParallelism();
~~~

On the tested JDK 24, without a separate common pool override, common pool parallelism was:

~~~text
Effective CPU 1 -> commonPool parallelism 1
Effective CPU 2 -> commonPool parallelism 1
Effective CPU 4 -> commonPool parallelism 3
Effective CPU 8 -> commonPool parallelism 7
~~~

In typical setups, you can understand the heuristic as `max(1, availableProcessors - 1)`, yet **do not treat that as an immutable formula** given JVM flags, security/custom thread factories, and implementation changes. To know the real value, query `ForkJoinPool.commonPool().getParallelism()`.

**Important note:** `getParallelism()` is the **target parallelism level**, not the number of threads created instantaneously and not the number of currently busy threads. `ForkJoinPool` can spawn workers on demand, and a caller thread can participate in running tasks per work-stealing semantics.

### 6.1. Parallel Streams Share Resources

~~~java
long count = java.util.stream.IntStream.range(0, 1000)
        .parallel()
        .filter(i -> (i & 1) == 0)
        .count();
~~~

Inherently, `parallel()` allows splitting the workload, yet:

- It **does not** guarantee creating 1,000 threads, nor being faster than sequential.
- In ordinary call paths, work can execute via the ForkJoin common pool; if invoked inside another pool, execution details may depend on context.
- If running multiple parallel streams and `CompletableFuture`s on the common pool, they may contend for workers.
- With low container CPU quotas, raising parallelism without checking throttling can increase latency.

**Do not blindly use `parallelStream()` for blocking I/O:** the common pool is designed well for many divisible CPU-bound workloads, whereas DB/network blocking can tie up workers and cause starvation/latency for other tasks.

### 6.2. `new ForkJoinPool()` Differs from Common Pool

~~~java
ForkJoinPool pool = new ForkJoinPool();
System.out.println(pool.getParallelism());
pool.shutdown();
~~~

A default `new ForkJoinPool()` uses the runtime-detected processor count as its target parallelism. In experiments:

~~~text
1 CPU -> new ForkJoinPool parallelism 1
2 CPU -> new ForkJoinPool parallelism 2
4 CPU -> new ForkJoinPool parallelism 4
8 CPU -> new ForkJoinPool parallelism 8
~~~

This is a **dedicated pool**, not an alias to the common pool. After use, call `shutdown()`/manage lifecycle properly to avoid thread/resource leaks.

### 6.3. Tuning the Common Pool Separately Does Not Change CPU Count

HotSpot/JDK also supports the property:

~~~text
-Djava.util.concurrent.ForkJoinPool.common.parallelism=N
~~~

Example:

~~~bash
java -XX:ActiveProcessorCount=1 \
     -Djava.util.concurrent.ForkJoinPool.common.parallelism=4 \
     -cp . CpuOverrideMini
~~~

In JDK 24 experiments:

~~~text
processors=1
common=4
own=1
~~~

That means the common pool was specifically configured to 4, while `availableProcessors()` remained 1 and another `new ForkJoinPool()` defaulted to 1.

**Do not think setting `common.parallelism=4` expands kernel CPU quota or changes GC worker counts.** It only changes the common pool; oversubscription can cause CPU bottlenecks in a container allocated only 1 CPU. The property should be set **at JVM startup**, before the common pool is initialized.

## 7. Default Executors: Not Every Executor Uses CPU Count

This is the most frequently misunderstood part of "executors using default configuration."

| API | Does CPU count affect it? | Proper understanding |
| --- | --- | --- |
| `ForkJoinPool.commonPool()` | **Yes** in default heuristics | Parallelism depends on CPU, can be overridden separately |
| `new ForkJoinPool()` | **Yes** | Default target parallelism equals processor count |
| `Executors.newWorkStealingPool()` | **Yes** | Default target parallelism equals processors |
| `parallelStream()` | **Indirectly** | Usually relies on common pool/call path |
| `CompletableFuture.supplyAsync(...)` without executor | **Indirectly**, JDK-dependent | JDK 25+ uses common pool; older JDKs have a fallback case |
| `Executors.newFixedThreadPool(3)` | **Does not auto-change** | 3 is explicitly chosen by the caller |
| `Executors.newSingleThreadExecutor()` | **No** | A single-threaded executor |
| `Executors.newScheduledThreadPool(3)` | **Does not auto-change** | `corePoolSize=3` explicitly specified by caller |
| `Executors.newCachedThreadPool()` | **Not tied to a fixed CPU count** | Creates more threads on demand, risking too many threads if load grows |
| `new ThreadPoolExecutor(...)` | **Per your parameters** | `corePoolSize/maxPoolSize/queue` decide, not auto-derived fully from cgroups |
| `Executors.newVirtualThreadPerTaskExecutor()` (JDK 21+) | **Does not cap virtual threads by CPU** | Each task gets a virtual thread; scheduler/carrier concurrency relates to CPU and separate configs |
| Framework/application server pools | **Depends on version and config** | Do not assume all read `availableProcessors` |

### 7.1. `Executors.newWorkStealingPool()`

~~~java
ExecutorService executor = Executors.newWorkStealingPool();
try {
    // submit/invoke work
} finally {
    executor.shutdown();
}
~~~

Javadoc clearly states the no-argument factory uses **available processors** as **target parallelism**. It can create workers on demand, without necessarily pre-creating all workers or maintaining an invariant thread count.

When effective CPU changes from 8 down to 2, a newly created default pool can pick target 2 instead of 8. For services with many CPU-bound tasks, this is a direct benefit of container awareness.

### 7.2. `newFixedThreadPool(n)`

~~~java
ExecutorService fixed = Executors.newFixedThreadPool(3);
try {
    // 3 workers used as needed per factory contract.
} finally {
    fixed.shutdown();
}
~~~

`3` is an explicit developer choice. If the container has only 1 CPU, Java **does not automatically rewrite 3 to 1** just because the cgroup quota is small. If the application reads `n = Runtime.getRuntime().availableProcessors()` before calling the factory, **the application code itself** created the CPU coupling, not `newFixedThreadPool(int)` reading CPU count on its own.

### 7.3. `newCachedThreadPool()`

A cached pool has no "default size = CPU count." It can spawn many threads according to queued task demand, leading to oversubscription and memory pressure under a small CPU quota.

For blocking workloads, having more threads than CPUs is normal, yet you still need bounds on total tasks/connections and proper backpressure. Do not apply a blanket rule like "CPU=2 means only 2 I/O threads" to every workload type.

### 7.4. Framework Thread Pools

HTTP, scheduling, reactive/event loop, servlet, or application server frameworks have **their own sizing paths**: some use CPU count, some use a constant, some use config parameters, and some separate event loops from blocking workers.

After changing a pod's CPU limit, inspect the **actual configuration** of the framework executors in use: thread dumps, queue/active-thread metrics, and exact version docs. Do not conclude everything automatically drops to `availableProcessors()`.

## 8. Important JDK 25 Update: `CompletableFuture` Under Low CPU

Before JDK 25, `CompletableFuture.supplyAsync(...)`/`runAsync(...)` **without an explicit executor** used the common pool **if the common pool had parallelism of 2 or more**; when common pool parallelism was below 2, the implementation could use **a new thread per async task**.

Starting in **JDK 25**, per release notes **JDK-8319447**, `CompletableFuture` and `SubmissionPublisher` changed behavior: **async methods without a passed executor always use the ForkJoin common pool**, **even when pool parallelism=1**.

This is a point where low-CPU container applications can easily change behavior after a JDK upgrade.

### 8.1. Difference Example When `ActiveProcessorCount=1`

~~~java
String workerName = CompletableFuture.supplyAsync(
        () -> Thread.currentThread().getName()
).join();
~~~

In JDK 24 tests, `commonPool().getParallelism()==1`, yet the task executed on a separately created thread; checking for `ForkJoinPool.commonPool-worker` returned false.

On JDK 25+, you cannot rely on the old fallback; tasks go through the common pool even at parallelism 1. **Do not use thread names as a production correctness criterion** because they are implementation details, and do not treat a single submission as a benchmark.

### 8.2. Why Does This Change Matter for Blocking I/O?

If code has thousands of `CompletableFuture.supplyAsync(() -> blockingDatabaseCall())` calls without passing an `Executor`, then on JDK 25 with common pool parallelism 1, tasks can queue behind one another in the tiny pool, causing queueing and latency. The opposite behavior in earlier JDKs (spawning a new thread) is not necessarily good either, as it can cause thread explosion.

**Current recommendation:** choose an executor suited to the work type and pass it explicitly:

~~~java
ExecutorService blockingPool = Executors.newFixedThreadPool(16);
try {
    CompletableFuture<String> f =
            CompletableFuture.supplyAsync(
                    () -> loadFromRemoteService(), blockingPool);
    String result = f.join();
} finally {
    blockingPool.shutdown();
}
~~~

This is an **illustrative snippet inside a method**, where `loadFromRemoteService()` is an application method, not a standalone Java file. The number `16` merely illustrates a configured choice: **not** that "16 threads is optimal for a 2-CPU container." Consider I/O latency, connection limits, queues, memory, timeouts, and backpressure.

For JDK 21+ applications, virtual threads can be considered for appropriate blocking I/O, yet **virtual threads do not erase CPU limits**, nor do they automatically increase connection pools or downstream service capacity.

### 8.3. Do Not Confuse JDK 24 and JDK 25 Behavior

When writing tests, do not assert `CompletableFuture` always spawns a new thread if common pool parallelism is under 2. That describes **pre-JDK 25**. Do not assert a given task always runs on the same thread with a fixed name across all VMs/JDKs. Rely on the contract of the deployed runtime, measure pool/task metrics, and use explicit executors when isolation is required.

## 9. Complete Tested Java 17+ Program

The following program directly prints effective CPUs, common pool parallelism, private `ForkJoinPool`, work-stealing pool, tests a fixed pool, and observes `CompletableFuture`. Values can be compared easily using `-XX:ActiveProcessorCount`.

### 9.1. Source Code

~~~java
// File: ContainerCpuPoolDemo.java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ForkJoinPool;

public final class ContainerCpuPoolDemo {
    public static void main(String[] args) {
        int cpus = Runtime.getRuntime().availableProcessors();
        System.out.println("available processors = " + cpus);
        System.out.println("common pool parallelism = "
                + ForkJoinPool.commonPool().getParallelism());

        ForkJoinPool custom = new ForkJoinPool();
        ExecutorService workStealing = Executors.newWorkStealingPool();
        ExecutorService fixed = Executors.newFixedThreadPool(3);
        try {
            System.out.println("new ForkJoinPool parallelism = "
                    + custom.getParallelism());
            System.out.println("work stealing is ForkJoinPool = "
                    + (workStealing instanceof ForkJoinPool));
            if (workStealing instanceof ForkJoinPool pool) {
                System.out.println("work stealing parallelism = "
                        + pool.getParallelism());
            }
            System.out.println("fixed tasks complete = "
                    + (fixed.submit(() -> "ok").get().equals("ok")));
            String thread = CompletableFuture.supplyAsync(
                    () -> Thread.currentThread().getName()).join();
            System.out.println("CompletableFuture on common worker = "
                    + thread.startsWith("ForkJoinPool.commonPool-worker"));
        } catch (Exception e) {
            throw new RuntimeException(e);
        } finally {
            fixed.shutdown();
            workStealing.shutdown();
            custom.shutdown();
        }
    }
}
~~~

The code **compiles on Java 17 or newer**. `instanceof ForkJoinPool pool` uses pattern matching available in Java 17. On JDK 24, `Executors.newWorkStealingPool()` returns a `ForkJoinPool` and the code prints its parallelism. The factory is typed as `ExecutorService`, so if running another implementation that is not a `ForkJoinPool`, the program simply prints false and skips the parallelism line; that is not a source error.

### 9.2. Compile and Run

~~~bash
javac --release 17 ContainerCpuPoolDemo.java
java -XX:ActiveProcessorCount=4 \
     -XX:+UseG1GC -Xms128m -Xmx128m \
     -Xlog:gc+init=info \
     ContainerCpuPoolDemo
~~~

On PowerShell:

~~~powershell
javac --release 17 ContainerCpuPoolDemo.java
java '-XX:ActiveProcessorCount=4' '-XX:+UseG1GC' '-Xms128m' '-Xmx128m' '-Xlog:gc+init=info' ContainerCpuPoolDemo
~~~

Stdout **printed by the program** on JDK 24 with `ActiveProcessorCount=4`:

~~~text
available processors = 4
common pool parallelism = 3
new ForkJoinPool parallelism = 4
work stealing is ForkJoinPool = true
work stealing parallelism = 4
fixed tasks complete = true
CompletableFuture on common worker = true
~~~

In addition to the lines above, the JVM prints GC initialization logs. In the run with `ActiveProcessorCount=4`, these appeared:

~~~text
CPUs: 28 total, 4 available
Parallel Workers: 4
Concurrent Workers: 1
Concurrent Refinement Workers: 4
~~~

### 9.3. Results Across Four CPU Levels

Run sequentially:

~~~bash
java -XX:ActiveProcessorCount=1 -XX:+UseG1GC -Xms128m -Xmx128m ContainerCpuPoolDemo
java -XX:ActiveProcessorCount=2 -XX:+UseG1GC -Xms128m -Xmx128m ContainerCpuPoolDemo
java -XX:ActiveProcessorCount=4 -XX:+UseG1GC -Xms128m -Xmx128m ContainerCpuPoolDemo
java -XX:ActiveProcessorCount=8 -XX:+UseG1GC -Xms128m -Xmx128m ContainerCpuPoolDemo
~~~

Pool-related lines from **one actual test run on JDK 24**:

| Simulated CPU | `availableProcessors` | Common pool parallelism | `new ForkJoinPool` | `newWorkStealingPool` | `CompletableFuture` on common worker |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 1 | 1 | 1 | 1 | false |
| 2 | 2 | 1 | 2 | 2 | false |
| 4 | 4 | 3 | 4 | 4 | true |
| 8 | 8 | 7 | 8 | 8 | true |

Across **all four runs**:

~~~text
work stealing is ForkJoinPool = true
fixed tasks complete = true
~~~

**Do not turn the table into fixed results across all JDKs**: the `CompletableFuture` column notably changes starting in JDK 25, thread names are not a contract, and the common pool can be configured separately.

### 9.4. How to Read the Table

1. `availableProcessors` follows the CPU override, confirming HotSpot adopted the corresponding effective CPU count.
2. The common pool uses its own heuristic, different from `new ForkJoinPool()`'s default.
3. The work-stealing pool defaults to taking processors as target parallelism per Javadoc.
4. The fixed pool of 3 threads still runs tasks successfully even at CPU=1, because thread count is a parameter chosen by the coder.
5. `CompletableFuture` prior to JDK 25 had a fallback when common pool parallelism=1; that is why the CPU=1/2 rows printed false. JDK 25+ switches to always using the common pool, which requires attention when upgrading.
6. Not every thread pool must equal the CPU count; worker count is a **configuration level**, and pool creation time/workload volume affect active running threads.

### 9.5. How to Test Common Pool Level Independently

Another short Java file:

~~~java
// File: CpuOverrideMini.java
import java.util.concurrent.ForkJoinPool;

public final class CpuOverrideMini {
    public static void main(String[] args) {
        System.out.println("processors="
                + Runtime.getRuntime().availableProcessors());
        System.out.println("common="
                + ForkJoinPool.commonPool().getParallelism());
        ForkJoinPool own = new ForkJoinPool();
        System.out.println("own=" + own.getParallelism());
        own.shutdown();
    }
}
~~~

Compile:

~~~bash
javac --release 17 CpuOverrideMini.java
~~~

Run on JDK 24:

~~~bash
java -XX:ActiveProcessorCount=1 CpuOverrideMini
java -XX:ActiveProcessorCount=1 \
     -Djava.util.concurrent.ForkJoinPool.common.parallelism=4 \
     CpuOverrideMini
~~~

First run stdout:

~~~text
processors=1
common=1
own=1
~~~

Second run stdout:

~~~text
processors=1
common=4
own=1
~~~

This test proves **two independent tuning mechanisms**: `ActiveProcessorCount` is the CPU count seen by the VM; `common.parallelism` is the target of the common pool alone. Setting `common.parallelism=4` in a container allocated CPU=1 does not create extra CPU time from the kernel.

## 10. In What Ways Does CPU Count Affect Latency and Throughput?

### 10.1. Too Many GC Threads Relative to Quota

Suppose a container has a 1 CPU quota, yet the JVM thinks it has 16 CPUs. A GC phase using many workers can run in bursts and get quota-cut by the kernel. At that point:

- GC pauses can stretch across multiple CFS periods.
- Application threads lack CPU time to finish requests within deadlines.
- CPU throttling count and throttled duration can increase.
- Adding more workers does not help when CPU resource is the bottleneck.

However, this is a **possible mechanism**, not a law that every multi-threaded GC run is slower. With real CPUs and sufficient quota, more GC workers can reduce pause duration.

### 10.2. Too Few GC Threads

If the JVM defaults to detecting only 1 CPU while the container is allowed to use 8 CPUs, some GC operations may miss parallelism opportunities, lengthening pauses. Parallel streams and work stealing can also be underloaded.

Therefore, **do not reduce `ActiveProcessorCount` to 1 as a blanket "CPU-saving tip."** Having "fewer threads" can reduce CPU contention, yet also reduces the ability to utilize available resources.

### 10.3. Too Many Application Executors

Each framework may create its own pool, on top of the common pool, GC, and JIT. Under a small quota, the total number of *runnable* threads can significantly exceed the CPU count.

Potential effects:

- Context switches and run queues increase.
- Concurrent GC time competes for CPU with request work.
- Tail latency and timeout/error rates rise.
- Blocking tasks can exhaust workers of an undersized or shared pool.
- Queues grow even though `availableProcessors` displays the "right" number.

**Do not conclude OS thread count must be less than or equal to vCPUs.** Many I/O-waiting threads are reasonable, provided you manage actually runnable tasks and limit downstream calls.

### 10.4. Fractional Limit: 1.5 vCPUs Yet Heuristic Picks 2

A 1.5 CPU quota rounded up to 2 lets pools pick sizes suited for 2 CPUs. This can be reasonable for concurrency, yet if two CPU-bound workers run continuously, the kernel still has to throttle to maintain the 1.5 average. To understand latency, inspect **`cpu.stat` throttled periods** rather than looking only at `availableProcessors()`.

### 10.5. GC Is Not the Only Cause of Slow Requests

A service with bad p99 can be caused by databases, lock contention, network, CPU scheduling, JIT warmup, downstream rate limits, or GC. Measure correlation with GC/safepoints and CPU throttling before adjusting `ParallelGCThreads` or `ConcGCThreads`.

## 11. Sensible Configuration: Pick a CPU Budget, Do Not Guess Worker Counts

### 11.1. Scenario A — Real CPU Limit, JVM Reads It Properly

If the container CPU limit is 2, an appropriate HotSpot JDK reports `availableProcessors()==2`, and worker sizing is sensible, **keep defaults first** and benchmark under real load. Do not rush to tune both GC and common pool just to "optimize."

### 11.2. Scenario B — CPU Shares/Requests Only

If the runtime allocates CPU via shares/weight without a quota, a newer JVM may see a large CPU count. You can choose:

~~~text
-XX:ActiveProcessorCount=2
~~~

if the deployment has a clear CPU budget and genuinely wants JVM heuristics to operate at level 2. **This is an application policy choice**, not automatic interpretation of CPU requests across all runtimes.

Do not use the legacy `UseContainerCpuShares` flag; behavior changed in current JDKs.

### 11.3. Scenario C — Common Pool Used for Many Blocking Tasks

Whether effective CPU is 2 or 8, the common pool may be unsuitable for blocking I/O. Create a dedicated executor for that task type, with queue bounds/backpressure/timeouts and lifecycle tied to the application.

Do not raise the common pool to hundreds of workers just to rescue one blocking component if doing so starves other parallel streams.

### 11.4. Scenario D — GC Is a Measured Bottleneck

If GC logs show STW/concurrent phases causing latency and CPU throttling, test several `ParallelGCThreads` and `ConcGCThreads` settings in an equivalent benchmark environment. Change **one factor at a time**, keeping heap/collector/workload stable.

**Do not recommend formulas like "GC threads = CPU/2" as a standard for all collectors**, because HotSpot already has ergonomics and collectors are designed differently.

## 12. Observing Container CPU from Inside the Application and Linux

### 12.1. At the Java Layer

~~~java
System.out.println("available processors = "
        + Runtime.getRuntime().availableProcessors());
~~~

Adding startup logging/telemetry in code is very useful for catching "container granted 2 CPUs yet JVM thinks 32 CPUs."

Also record:

- JDK vendor/build and runtime image.
- `availableProcessors()`.
- `ActiveProcessorCount` flag if overridden.
- GC collector and effective `ParallelGCThreads`/`ConcGCThreads`.
- Parallelism of key executors.
- Workload CPU request/limit configuration if a safe telemetry source exists.

### 12.2. At Linux Cgroup v2

Illustrative commands when the system uses the cgroup v2 hierarchy at the standard path:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpu.stat
~~~

Not every container mounts the hierarchy at this exact path; you may need to inspect the process's actual mount/cgroup path. `cpu.max` limits via quota/period; `cpu.stat` contains statistics like `nr_throttled` and `throttled_usec` to assess throttling.

**Do not equate `nr_throttled` with slow request count**: it is a cgroup quota event. Place it on the same timeline with service latency, CPU utilization, and GC events.

### 12.3. HotSpot Container Support Logs

~~~bash
java -Xlog:os+container=trace -jar app.jar
~~~

On Linux HotSpot supporting container detection, logs help inspect CPU quota, cgroup path, memory limits, and observed runtime details. `trace` level is verbose: use in investigation/test environments, do not leave heavy trace logging on by default in production.

### 12.4. GC Initialization Logs

~~~bash
java -XX:+UseG1GC -Xlog:gc+init=info -jar app.jar
~~~

Inspect:

~~~text
CPUs: ... total, ... available
Parallel Workers: ...
Concurrent Workers: ...
~~~

This log shows how GC configured itself at initialization. To view **pause durations**, add GC logs per workload, such as `-Xlog:gc*=info` when appropriate.

### 12.5. JVM Flags

~~~bash
java -XX:+UseG1GC -XX:+PrintFlagsFinal -version
~~~

On HotSpot machines, filter for flags named `ActiveProcessorCount`, `UseContainerSupport` (Linux), `ParallelGCThreads`, `ConcGCThreads`. Flags can have origin `default`, `ergonomic`, or `command line`. **Do not treat `origin=default` as proof of how many workers actually ran during each pause**.

## 13. Can Running Configurations Change Dynamically?

CPU quota/cpuset can be adjusted by an orchestrator during a container's lifecycle. `Runtime.availableProcessors()` may reflect changes per runtime/OS, yet already-initialized thread pools **do not necessarily recompute parallelism** just because a CPU limit changed.

For example:

- `ForkJoinPool.commonPool()` is a singleton configured upon initialization. Do not expect changing `-D...common.parallelism` afterward or changing quota to reconfigure an existing pool.
- GC worker ergonomics are generally decided at startup/collector initialization; you cannot assume all parameters auto-resize continuously.
- Some framework pools are created at application startup and retain their configuration until restart or intentional reconfiguration.
- A **newly created** pool after CPU count changes may see a different value, yet do not treat this as a universal contract across all JVMs.

**Operational recommendation:** if changing CPU limits significantly and the application depends on default executor sizing, perform a **controlled restart** or adjust pools via framework-supported mechanisms, then verify metrics. Do not assume changing Kubernetes `limits.cpu` instantly updates all thread counts.

## 14. Proper Benchmarking for GC and Executors Under CPU Limits

A meaningful measurement requires all three layers: **JVM config**, **cgroup enforcement**, and **application latency**.

### 14.1. Benchmark Design

1. Pick a representative workload: CPU-bound, I/O request, or mixed; do not conflate objectives.
2. Pin JDK build, GC, heap, CPU/memory limits, container replica count, and container runtime.
3. Record `availableProcessors`, Parallel/Concurrent GC worker counts, and executor parallelism at startup.
4. Run a baseline without overrides if the JVM detects quota accurately.
5. Test `ActiveProcessorCount` levels or explicit pool sizes **intentionally**, one change at a time.
6. Include sufficient warmup to avoid measuring only compilation/startup.
7. Collect throughput, request latency p50/p95/p99, error rate, timeouts, and queue metrics.
8. Collect GC pause time/frequency, allocation rate, concurrent GC CPU, and CPU throttling stats.
9. Repeat multiple times or alternate profile order to reduce cache/host-scheduling noise.
10. Adopt a new config only if both performance and stability improve under realistic load.

### 14.2. Why Is CPU Utilization Alone Insufficient?

100% CPU can come from useful work or from oversubscription/throttling. A "low-CPU" container can also be bottlenecked on network or locks. To prove effective sizing, examine throughput and tail latency alongside CPU stats.

### 14.3. Do Not Turn Windows Measurements into Linux Quota Conclusions

Tables in this article from JDK 24 on Windows with `ActiveProcessorCount` demonstrate **the heuristic path**. They do not measure Linux CFS throttling, `cpu.max`, or throughput of a real Kubernetes pod. If the goal is capacity planning, run benchmarks **inside the exact production container runtime**.

## 15. Solutions for Common Symptoms

| Symptom | What may be happening | Where to check |
| --- | --- | --- |
| Container limit 2 CPUs yet JVM prints 32 | CPU detection missed quota, shares-only, or different config/JDK | Cgroup `cpu.max`, affinity, `-Xlog:os+container`, JDK build |
| Container quota 1.5 yet Java prints 2 | Quota rounded up to an integer active count | Verify quota/affinity; do not assume full 2-CPU capacity |
| Too many `Parallel Workers` and rising `cpu.stat` throttling | GC parallelism competing for CPU quota | GC logs, CPU throttle, test appropriate ergonomics/override |
| `Concurrent Workers` consuming CPU during busy requests | Concurrent GC contending with mutators | Inspect collector/heap/allocations, measure GC CPU/latency |
| Common pool stuck at parallelism 1 | JVM sees low CPU or dedicated property | `availableProcessors`, `common.pool` parallelism, flags |
| `CompletableFuture` latency changed after JDK 25 upgrade | JDK 25 removed new-thread fallback when common pool is small | Review no-executor async calls, use dedicated executor for blocking work |
| `newFixedThreadPool(16)` still has 16 threads in 2-CPU container | Pool size configured in code, does not auto-detect CPU | Change pool config or code |
| Low CPU request yet pool did not shrink | Shares/weight no longer treated as quota | Set hard limit if appropriate or explicit `ActiveProcessorCount` |
| Raised CPU limit yet old pool did not grow | Pool created once at startup | Restart/reconfigure pool and measure |
| High p99 yet GC logs look fine | Blocking/queue/network/lock/downstream bottleneck | Thread dumps, tracing, queue metrics, JFR |
| CPU=1 yet hundreds of OS threads | Blocking pools/cached pools/frameworks, not just ForkJoin | Count threads by group, thread dump, backpressure |
| `-XX:-UseContainerSupport` errors on Windows | Flag is Linux-only | Use only on corresponding Linux HotSpot |

Do not jump to conclusions from a single symptom. Changing executors/GC improperly can make latency, footprint, or throughput **worse**.

## 16. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "A 2-CPU container allows at most 2 threads in a Java process." | No. CPU quota limits CPU time; the JVM can create many Java/native threads. |
| "`availableProcessors()` is the host's physical core count." | Not necessarily; it is the number of processors the JVM considers available. |
| "All default executors have exactly CPU threads." | No; only APIs with a policy that uses CPU count. |
| "GC `ParallelGCThreads` always equals CPU count." | Depends on collector/JDK/heuristics/overrides; no fixed formula. |
| "`ConcGCThreads` is the application's concurrent thread count." | No; it is a GC worker setting when supported by the collector. |
| "GC workers = OS thread count." | No; there are many other threads. |
| "Kubernetes CPU requests are CPU limits." | No; request and hard quota are different. |
| "CPU shares are always used by JDK 25 to determine active processors." | No; shares were dropped from the default calculation since JDK 19. |
| "`ActiveProcessorCount=8` grants 8 extra kernel CPUs to the container." | No; it only overrides VM heuristics. |
| "Setting `common.parallelism=8` changes GC workers to 8." | No; that is a property specific to the ForkJoin common pool. |
| "`newFixedThreadPool(3)` automatically drops to 1 when quota=1." | No; 3 is an explicit parameter. |
| "`newCachedThreadPool()` has an upper bound equal to CPU count." | There is no such fixed upper-bound rule. |
| "Parallel streams are always faster than sequential." | No; overhead, CPU pressure, and task size decide. |
| "`CompletableFuture` always creates a new thread when common pool=1." | No longer true on JDK 25+; switched to common pool. |
| "Virtual threads mean CPU count no longer matters." | CPU still limits runnable work and carrier schedulers. |
| "Adjusting runtime CPU limit automatically resizes all pools." | Not guaranteed; many pools are created once. |
| "Parallel Workers in GC log is total active threads of the process." | No; it is only GC worker info. |
| "Increasing GC workers always reduces pauses." | Not in a throttled container or overly small workload. |
| "Seeing no throttling means GC definitely does not affect p99." | No; GC pauses can occur even without CFS throttling. |
| "Running faster locally is enough to decide production limits." | No; must measure in the real runtime/container. |

## 17. Exercises with Solutions

### Exercise 1 — Distinguishing Host CPU and Container CPU

**Question:** Host has 32 CPUs, pod has a 2-CPU quota. Should `Runtime.availableProcessors()` use 32 or 2 in HotSpot with proper cgroup detection?

**Answer:** Usually 2 effective CPUs (if affinity/cpuset is not lower), not 32 host CPUs by default. Verify on the real runtime.

### Exercise 2 — Fractional Quota

**Question:** What does `cpu.max = 150000 100000` mean and what is the typical effective CPU count?

**Answer:** The quota is 1.5 CPUs. HotSpot may round up to 2 active processors, while the kernel quota remains 1.5 CPUs on average per period. Check affinity and JDK.

### Exercise 3 — GC Worker Sizing

**Question:** Do `ParallelGCThreads` and `ConcGCThreads` always equal CPU count?

**Answer:** No. They depend on collector, heuristics, and overrides; read runtime values. In the **tested JDK 24 G1**, 8 CPUs gave ParallelWorkers 8 and ConcurrentWorkers 2, yet do not assert this holds across all collectors/JDKs.

### Exercise 4 — Common Pool

**Question:** With `ActiveProcessorCount=4` and no custom common pool, what was common parallelism on the tested JDK 24?

**Answer:** 3. A separate `new ForkJoinPool()` had parallelism 4.

### Exercise 5 — Work Stealing

**Question:** How does parameterless `Executors.newWorkStealingPool()` use CPU count?

**Answer:** It uses available processors as target parallelism. In the 4-CPU test, the target was 4.

### Exercise 6 — Fixed Pool

**Question:** Container has 1 CPU, code calls `Executors.newFixedThreadPool(3)`. Does 3 automatically drop to 1?

**Answer:** No; target thread count is specified by code, not automatically derived from VM processor count.

### Exercise 7 — Cached Pool

**Question:** Does `Executors.newCachedThreadPool()` automatically create only `N` threads when CPU=N?

**Answer:** No. It can create many threads per task demand. Limit work and manage queues/backpressure at the application level.

### Exercise 8 — CPU Shares

**Question:** A container has only CPU shares corresponding to 2 CPUs and no hard quota. On JDK 25, will the JVM definitely print `availableProcessors()==2`?

**Answer:** No. Modern JDKs do not treat shares like quota when auto-computing CPU count; it may see host/affinity count. Define explicit policies or configure `ActiveProcessorCount` when needed.

### Exercise 9 — CPU Override

**Question:** Does `-XX:ActiveProcessorCount=2` make the kernel cgroup automatically set a 2-CPU hard limit?

**Answer:** No. It adjusts the effective CPU count the VM uses for heuristics. Kernel limits must be configured separately via the container runtime/orchestrator.

### Exercise 10 — Common Pool Override

**Question:** What do `ActiveProcessorCount=1` and `-Djava.util.concurrent.ForkJoinPool.common.parallelism=4` output on JDK 24?

**Answer:** `availableProcessors=1`, `commonPool parallelism=4`, `new ForkJoinPool parallelism=1`. The common pool property is separate from the VM CPU override.

### Exercise 11 — JDK 25 Async Behavior

**Question:** Why might async tasks on a CPU=1 container behave differently between JDK 24 and JDK 25?

**Answer:** JDK 25 changed no-executor `CompletableFuture`: it always uses the common pool even when parallelism is less than 2, removing the earlier JDK fallback of spawning a new thread. Provide an explicit executor for blocking tasks.

### Exercise 12 — CPU Quota with Request

**Question:** Pod has `requests.cpu=500m` and `limits.cpu=1500m`. Will Java definitely print 0.5?

**Answer:** No. The JVM generally relies on the 1.5 CPU hard quota (then converted to an integer count and subject to affinity) rather than directly using the 0.5 request as processor count.

### Exercise 13 — Changing CPU Limit at Runtime

**Question:** When raising the limit from 2 to 8, will an existing common pool automatically change from parallelism 1 to 7?

**Answer:** Do not assume so. The common pool is usually initialized once and keeps its config. Restart or use pools with explicit lifecycles, then measure.

### Exercise 14 — Multi-Framework Pools

**Question:** Inside the same JVM there are Netty, DB pool, scheduler, ForkJoin, and GC. Does a CPU limit of 2 make everything have only 2 threads?

**Answer:** No. Each subsystem has different policies; inspect real metrics/config and total runnable tasks, not just existing thread counts.

### Exercise 15 — Throttling

**Question:** Quota 1.5 CPUs, JVM picks 2 workers, `cpu.stat` shows rising `nr_throttled`. What can be done?

**Answer:** Inspect workload/CPU budget, benchmark GC/application workers, consider quota/size/`ActiveProcessorCount` without reducing blindly. Simultaneously inspect throughput, p99, GC pauses, and throttled time.

### Exercise 16 — Benchmarking

**Question:** A single local run with `ActiveProcessorCount=4` is faster than without the flag—is that enough to prove production should set 4 CPUs?

**Answer:** No. A local test proves only one scenario; benchmark inside a real container with quota/affinity, CPU contention, heap, GC, and request workload.

### Exercise 17 — Virtual Threads

**Question:** Does using JDK 21+ virtual threads bypass CPU quota?

**Answer:** No. Virtual threads reduce I/O-waiting overhead compared to many platform threads, yet runnable CPU-bound work remains bounded by CPU time and carrier schedulers.

### Exercise 18 — JDK Compatibility

**Question:** Should `-XX:-UseContainerSupport` on Windows JDK 24 be included in test-run instructions?

**Answer:** No; that flag is Linux-only, and the tested Windows JVM reported it as an unrecognized option. `ActiveProcessorCount` still works on Windows and is suitable for testing CPU heuristics.

## 18. Code Review and Operations Checklist

- [ ] Know the exact JDK vendor/build, JVM implementation, and container runtime in use?
- [ ] Checked `Runtime.getRuntime().availableProcessors()` **inside a real pod/container**?
- [ ] Distinguished CPU quota, cpuset/affinity, and CPU shares/weight?
- [ ] Understood CPU requests and CPU limits are not synonymous in Kubernetes?
- [ ] Inspected `cpu.max`, `cpuset.cpus.effective`, and `cpu.stat` when dealing with Linux cgroup v2?
- [ ] Aware `UseContainerSupport` is Linux-only and enabled by default on current HotSpot?
- [ ] Avoided legacy CPU shares tuning inappropriate for JDK 19+/JDK 21+?
- [ ] Checked whether the `-XX:ActiveProcessorCount` flag is passed?
- [ ] Understood `ActiveProcessorCount` only changes JVM heuristics, not kernel quota?
- [ ] Read `-Xlog:gc+init=info` to see actual G1 Parallel/Concurrent Workers?
- [ ] Avoided assuming G1/Parallel/ZGC/Shenandoah use the same worker count formula?
- [ ] Distinguished configured GC worker count from active executing threads and physical CPUs?
- [ ] Measured GC pauses and CPU throttling simultaneously?
- [ ] Measured `commonPool` parallelism instead of guessing from CPU count?
- [ ] Distinguished `commonPool`, private `ForkJoinPool`, and `newWorkStealingPool`?
- [ ] Aware that fixed/cached/scheduled executors size differently?
- [ ] For `CompletableFuture` async, aware of the JDK 25 change when common pool parallelism is low?
- [ ] For blocking I/O, used an explicit executor/backpressure when needed?
- [ ] For JDK 21+ virtual-thread apps, distinguished task count, carrier parallelism, and CPU quota?
- [ ] Controlled HTTP/framework/database thread pools separately without imposing one generic JVM formula?
- [ ] If limits change while the app is running, verified pools updated or restarted?
- [ ] Benchmarked real workload, p50/p95/p99, throughput, GC, CPU throttling, and queue metrics?
- [ ] Avoided drawing conclusions solely from a CPU override demo run on Windows?
- [ ] Kept thread pool configurations as measurable/rollbackable decisions?

## 19. Official Sources and Current Documentation

- [JDK 25 `java` launcher — `ActiveProcessorCount` and `UseContainerSupport`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): CPU override for GC/ForkJoin, Linux container awareness enabled by default, unified log `os+container`.
- [JDK 25 `java` launcher — `ParallelGCThreads` and `ConcGCThreads`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): default GC worker counts based on CPU/collector and supported flags.
- [Java SE 25 API — `Runtime.availableProcessors()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): retrieves processor count the JVM considers available.
- [Java SE 25 API — `ForkJoinPool`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): common pool, no-arg constructor, parallelism, and thread-management.
- [Java SE 25 API — `Executors`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): `newWorkStealingPool()` using processor count, compared to fixed/cached/scheduled pools.
- [Java SE 25 API — `CompletableFuture`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): async operations and default executor.
- [JDK 25 Release Notes — JDK-8319447](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): no-executor `CompletableFuture`/`SubmissionPublisher` async always uses common pool, even with low parallelism.
- [JDK 19 Release Notes — JDK-8281181](https://www.oracle.com/java/technologies/javase/19-relnote-issues.html): default change excluding CPU shares from effective CPU calculation.
- [Linux Kernel cgroup v2 Documentation](https://docs.kernel.org/admin-guide/cgroup-v2.html): `cpu.max`, `cpu.stat`, `cpu.weight`, `cpuset.cpus.effective`.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): scheduler/carrier threads, distinguishing virtual task concurrency from CPU resources.
- [Java SE 17 API — `ForkJoinPool`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): demo APIs existing under `--release 17`.
- [Java SE 17 API — `Executors`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Executors.html): factory APIs used in the Java 17 demo.

**Conclusion:** Java container awareness changes the **CPU count HotSpot uses as input for auto-sizing GC and eligible executors**. When CPU quota/affinity is detected properly, GC worker counts and `ForkJoinPool` defaults typically adapt better to the container; however, **not every executor scales automatically**, and CPU shares no longer equate to quota in modern JDKs. `ActiveProcessorCount` can override heuristics when there is a clear operational reason, yet creates no physical CPUs and does not change kernel quota. When upgrading JDKs, especially from JDK 24 to JDK 25, audit no-executor `CompletableFuture` async under a small common pool. **Measure CPU throttling, GC pauses, executor queues, and p99 in a real container** before settling on final worker counts.