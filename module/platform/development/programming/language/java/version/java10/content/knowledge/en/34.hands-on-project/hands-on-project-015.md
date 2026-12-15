# Evaluating Java Applications in Containers Under Different CPU and Memory Limits

## 1. Comprehensive Hands-on Lab: Same Application, Different Resources, Data-Driven Conclusions

A Java application that runs smoothly when a Docker container has **2 CPUs and 1 GiB of RAM** may respond slowly, get frequently throttled, or even be terminated when granted only **0.5 CPU and 256 MiB of RAM**. Conversely, raising resource limits does not automatically speed up an application if it is waiting on I/O, locks, or a database, or is not utilizing its allocated resources.

Questions for this hands-on lab:

1. Holding the Java code and workload fixed, how does changing the **CPU quota** affect throughput, latency, and throttling time?
2. Holding CPU, heap, and workload fixed, does changing the **container memory limit** actually improve performance, or does it simply provide more headroom?
3. When changing **`-Xmx`/heap policy**, how do GC count, latency, and OOM risk change?
4. Can you explain the differences between **host CPU count**, **`Runtime.availableProcessors()`**, **CPU usage**, **heap usage**, and **cgroup memory usage**?
5. How do you distinguish a **Java `OutOfMemoryError`** from a **kernel/container OOM kill**?
6. Based on which metrics should you choose the smallest configuration that meets throughput, latency, stability, and cost goals?

This topic belongs to the **Comprehensive Hands-on Project** section of the **Java 10** module. Java 10 introduced HotSpot **container awareness** enhancements (recognizing CPU and memory constraints under Docker/cgroups). The benchmarking principles, Docker settings, `UseContainerSupport`, `ActiveProcessorCount`, `MaxRAMPercentage`, and observability APIs used in this lesson **still apply on modern JDKs**. This lab uses **JDK 17+** for a stable runtime and does not recommend using the legacy Java 10 release for new systems.

**Evaluation principle:** draw conclusions only after verifying the **actual limits enforced by the kernel**, measuring **multiple times** under the **same workload**, and understanding the **definition of each metric**. Never choose a configuration from a single run or a solitary `docker stats` reading.

## 2. Distinguishing CPU and Memory Across Four Layers

### 2.1. Host, Container, JVM, Application

~~~text
Host / VM / Kubernetes node
  |-- logical CPUs, physical RAM, NUMA, scheduler, contention
  |
  +-- Linux container / cgroup
       |-- CPU quota + period
       |-- cpuset / affinity
       |-- CPU shares / weight
       |-- memory hard limit, memory usage, memory events
       |
       +-- HotSpot JVM (specific JDK version/build)
            |-- container support and active processor count
            |-- -Xms, -Xmx, or MaxRAMPercentage
            |-- GC threads, JIT/compiler threads, platform threads
            |-- Java heap, metaspace, code cache, direct/native memory
            |
            +-- Application
                 |-- concurrency, CPU work, I/O waits
                 |-- queues, caches, retained objects
                 |-- throughput, p50/p95/p99 latency, error rate
~~~

These four layers interact, yet no single metric describes all of them.

| Quantity | Question It Answers | What It Does Not Prove by Itself |
| --- | --- | --- |
| Host logical CPU count | How many logical CPUs does the OS/VM see? | That the container may use all of them |
| CPU quota/period | How much CPU time may the container consume per period? | How many dedicated physical cores it owns |
| Cpuset/affinity | Which logical CPUs may threads be scheduled on? | How much uncontended CPU time is available |
| CPU shares/weight | What is the cgroup's relative priority under contention? | A hard limit measured in CPUs |
| `availableProcessors()` | What integer processor count does the JVM choose for ergonomics? | Actual CPU usage or fractional quota |
| Java heap max/used | What is the maximum/used Java heap space? | Total container memory |
| Container `memory.current` | How much memory is currently charged to the cgroup? | Java heap alone |
| GC count/time | How much measured collector activity took place? | By itself, every application latency spike |
| Throughput | How many tasks/requests complete per unit time? | Quality of tail latencies |
| p95/p99 latency | How fast do most requests finish? | That every single request stays under that threshold |

### 2.2. A CPU Quota Can Be Fractional

On Linux cgroup v2, the `cpu.max` file can contain:

~~~text
150000 100000
~~~

Formula:

~~~text
CPU-equivalent quota = quota_us / period_us

150000 / 100000 = 1.50 CPU
 50000 / 100000 = 0.50 CPU
200000 / 100000 = 2.00 CPU
~~~

A container with a **1.5 CPU** quota does not own "one and a half physical cores". The quota caps a **CPU time budget**, which can be burned faster than wall-clock time when multiple threads run concurrently. Once the period's quota is exhausted, the scheduler can **throttle** the cgroup.

`Runtime.getRuntime().availableProcessors()` returns an **integer** and may reflect quota/cpuset/affinity or an override, depending on the HotSpot and cgroup version. If it returns 2 under a 1.5 quota, that does **not** mean the container was granted a full 2.0 CPUs of continuous CPU time.

### 2.3. CPU Shares Are Not a Hard Cap

Docker `--cpu-shares` or cgroup v2 `cpu.weight` represent relative weight during CPU contention; they are **not** equivalent to `--cpus`. Modern JDK versions have also changed how CPU shares factor into active processor count calculations.

During experiments, use `--cpus` to establish an explicit quota. Do not turn `--cpu-shares=256` into a claim that "it was capped to 0.25 CPU".

### 2.4. Container Memory Limit Is Not Java Max Heap

Example:

~~~text
Docker --memory=512m
Java -Xmx256m
~~~

`512m` is the container's memory limit enforced by Docker/kernel; `256m` is the limit for the **Java heap**. Other memory regions can include metaspace, code cache, thread stacks, direct NIO buffers, JNI/native libraries, memory-mapped pages, and other cgroup charges.

If the heap still has room while total charged memory exceeds limit conditions, the kernel can terminate the process. Conversely, too small an `-Xmx` can trigger `OutOfMemoryError: Java heap space` **before** the container hits its hard limit.

## 3. Setting Evaluation Goals Before Running

Do not start by randomly changing CPU/RAM and staring at the output.

### 3.1. Separate Functional and Non-Functional Criteria

**Functional:**

- Every task finishes successfully.
- Calculation/conversion results are accurate, with no loss or duplication.
- No unexpected exceptions and no OOM kills.
- Correctness does not depend on scheduler ordering beyond the program's contract.

**Non-functional:**

- What minimum throughput (requests/tasks per second) is required?
- What threshold must p95 or p99 latency stay below?
- Is CPU throttling acceptable, and up to what level?
- How much headroom must peak memory maintain below the cgroup hard limit?
- Is swap permitted? Are there GC pause or startup deadlines?
- What is the cost per useful unit of work and the maximum budget?

The **fastest** configuration is not automatically the **best** configuration. If doubling CPUs from 2 to 4 yields minimal throughput gain, the extra CPU may not justify its cost.

### 3.2. Compare Only Under Equivalent Workloads

Hold constant within an experiment round:

- Same source code, same JDK vendor/build, and same image digest.
- Same input data, task count, calculation rounds, and retained working set size.
- Same worker thread count **in the round isolating CPU quota impact**.
- Same heap flags/GC policy and CPU level when **isolating container memory impact**.
- Same warm-up, measurement window, and host/node where possible.
- Same swap policy, filesystem, background load, and iteration count.
- Same way of measuring latency, throughput, and memory usage.

**Change only one variable per round** so causes are not conflated. Only afterward run combined matrices and real-traffic workloads.

### 3.3. Never Draw Conclusions from a Single Run

JIT warm-up, class loading, GC, host CPU contention, hypervisor scheduling, caches, thermals, and background traffic all affect results.

Minimum procedure: warm up properly, run multiple independent trials (e.g., five trials), and report the median, spread, and p95/p99 latency across trials. Do not cherry-pick the single fastest run or one lucky sample.

If real workloads are periodic, measure steady-state and spike periods separately.

## 4. Controlled Experiment Matrix

### 4.1. Round A — Vary CPU, Hold Memory and Workload Constant

| Scenario | CPU Quota | Container Memory | Java Heap | Purpose |
| --- | ---: | ---: | ---: | --- |
| A1 | 0.5 CPU | 512 MiB | `-Xmx256m` | Observe CPU starvation / throttling |
| A2 | 1 CPU | 512 MiB | `-Xmx256m` | Baseline reference |
| A3 | 2 CPU | 512 MiB | `-Xmx256m` | Check scaling behavior |
| A4 | 4 CPU | 512 MiB | `-Xmx256m` | Check diminishing returns |

Verify that the physical host/VM actually has enough logical CPUs to test 4 CPUs. If the host lacks capacity, A4 results will not reflect the chosen quota alone.

**Hold constant:** JDK, `-Xms`, `-Xmx`, worker thread count, task count, rounds, retained memory, allocation churn, swap, and workload.

**Measure:** elapsed time, throughput, p50/p95/p99, CPU usage, `cpu.stat` throttling, `availableProcessors`, and GC.

### 4.2. Round B — Vary Container Memory, Hold Heap and CPU Constant

| Scenario | CPU Quota | Container Memory | Java Heap | Purpose |
| --- | ---: | ---: | ---: | --- |
| B1 | 1 CPU | 256 MiB | `-Xmx128m` | Check headroom / OOM |
| B2 | 1 CPU | 512 MiB | `-Xmx128m` | Same heap, more cgroup memory |
| B3 | 1 CPU | 1 GiB | `-Xmx128m` | Check whether memory limit is a bottleneck |

**Important:** if the app was nowhere near its limit and `-Xmx`/workload remain identical, increasing `--memory` **may yield almost zero throughput improvement**. That is a valid finding, not a failed experiment.

If B1 repeatedly OOMs or thrashes reclaim/swap while B2 is stable, the finding is about **memory headroom and stability**, not "512 MiB makes the CPU run twice as fast".

### 4.3. Round C — Vary Heap Policy Inside the Same Container

| Scenario | CPU | Memory | Heap | Purpose |
| --- | ---: | ---: | ---: | --- |
| C1 | 1 CPU | 512 MiB | `-Xmx128m` | Check GC under a tight heap |
| C2 | 1 CPU | 512 MiB | `-Xmx256m` | Check GC vs. native headroom |
| C3 | 1 CPU | 512 MiB | `-XX:MaxRAMPercentage=50` | Check automatic heap sizing |

Do not set both `-Xmx` and `MaxRAMPercentage` simultaneously when isolating sizing policies without understanding flag precedence. For C3, first inspect actual max heap using `-XshowSettings:vm` or `MemoryMXBean`.

**Warning:** if a larger heap reduces GC count yet pushes total RSS/cgroup usage close to the container limit, OOM kill risk rises. Track both **GC and container memory**, not collection counts alone.

### 4.4. Round D — Hold Resources Constant, Vary Concurrency

Under fixed CPU and memory, vary worker threads from 1 → 2 → 4 → 8 while keeping total work constant.

**Goal:** learn up to what point concurrency raises throughput, and where queueing, context switching, GC, or throttling start degrading it.

Thread count is **not CPU count**. Java can spawn 8 workers inside a 1-CPU quota, yet 8 workers do not create extra CPU time. For I/O-bound workloads, more threads can help; for CPU-bound workloads, excessive runnable threads rarely scale capacity proportionally.

## 5. Standalone Java 17+ Program to Measure CPU, Heap, and Workload

This lab uses a single program **requiring no Maven/Gradle or external server**. It supports two modes:

- `selftest`: verifies formulas and core logic with **exact stdout**, independent of the machine.
- `bench`: runs a batch of tasks combining CPU work, retained memory, and temporary allocations; prints **environment-dependent** measurements.

In `bench` mode, the program uses:

- `Executors.newFixedThreadPool` for a fixed worker pool.
- A CPU loop using `long` arithmetic and bit rotations, keeping the result so CPU work is not eliminated.
- 1 MiB `byte[]` arrays kept live and touched at every 4 KiB page to establish a working set.
- A temporary array per task when `churnKiB` > 0 to apply allocation pressure on the Java heap.
- `System.nanoTime()` for elapsed time and task latency.
- `Runtime.availableProcessors()` and `MemoryMXBean` for the JVM view.
- `GarbageCollectorMXBean` for the delta in collection counts when reported by the API.
- p50/p95/p99 using **nearest-rank percentiles** over sorted latencies.

**Measurement limitation:** this is a **batch/burst workload** where all tasks are submitted in a single burst. Latency spans from **submission** to **completion**, so it includes queue waiting plus CPU/memory execution. It is not the latency of a live HTTP service or a steady-state arrival-rate test. Evaluating a real service requires a load generator, a realistic traffic profile, and upstream/downstream metrics.

### 5.1. Complete Code: `ContainerResourceLab.java`

Save **`ContainerResourceLab.java`** with UTF-8 encoding:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class ContainerResourceLab {

    private static final int MIB = 1024 * 1024;
    private static final int PAGE = 4096;

    private ContainerResourceLab() {
    }

    record Sample(long latencyNs, long checksum) {
    }

    static int positiveInt(
            String value, String name, int min, int max) {
        final int n;
        try {
            n = Integer.parseInt(value);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                    name + " must be an integer", ex);
        }
        if (n < min || n > max) {
            throw new IllegalArgumentException(
                    name + " must be between " + min
                    + " and " + max);
        }
        return n;
    }

    static double cpuEquivalent(
            long quotaUs, long periodUs) {
        if (quotaUs <= 0 || periodUs <= 0) {
            throw new IllegalArgumentException(
                    "invalid CPU quota or period");
        }
        return (double) quotaUs / periodUs;
    }

    static long squares(int n) {
        long sum = 0;
        for (int i = 1; i <= n; i++) {
            sum += (long) i * i;
        }
        return sum;
    }

    static long percentileNs(long[] sorted, int percent) {
        if (sorted.length == 0
                || percent < 1 || percent > 100) {
            throw new IllegalArgumentException(
                    "invalid percentile");
        }
        int rank = (int) Math.ceil(
                percent * sorted.length / 100.0);
        return sorted[Math.max(0, rank - 1)];
    }

    static void selftest() {
        System.out.printf(
                Locale.ROOT, "quotaEquivalent=%.2f%n",
                cpuEquivalent(150_000, 100_000));
        System.out.println("sumSquares10=" + squares(10));
        System.out.println("oneMiBBytes=" + MIB);
        long[] example = {
                10_000_000L, 20_000_000L, 30_000_000L
        };
        System.out.println(
                "sampleP95Ms="
                + percentileNs(example, 95) / 1_000_000L);
    }

    static byte[][] retainWorkingSet(int retainedMiB) {
        byte[][] blocks = new byte[retainedMiB][];
        for (int i = 0; i < retainedMiB; i++) {
            byte[] block = new byte[MIB];
            for (int p = 0; p < block.length; p += PAGE) {
                block[p] = 1;
            }
            blocks[i] = block;
        }
        return blocks;
    }

    static long runWork(
            int rounds, byte[][] retained, int churnKiB) {
        long x = 0x1234ABCDL;

        for (int i = 1; i <= rounds; i++) {
            x = Long.rotateLeft(
                    x ^ (i * 0x9E3779B97F4A7C15L),
                    13) + 0xC2B2AE3D27D4EB4FL;
        }

        // Touch pages across the retained working set.
        for (byte[] block : retained) {
            for (int p = 0; p < block.length; p += PAGE) {
                x += block[p] & 0xffL;
            }
        }

        // Create temporary allocation to apply controlled GC pressure.
        if (churnKiB > 0) {
            byte[] temporary = new byte[churnKiB * 1024];
            for (int p = 0; p < temporary.length; p += PAGE) {
                temporary[p] = (byte) ((p / PAGE + 1) & 127);
                x += temporary[p] & 0xffL;
            }
        }
        return x;
    }

    static long gcCount() {
        long total = 0;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long count = bean.getCollectionCount();
            if (count >= 0) {
                total += count;
            }
        }
        return total;
    }

    static void bench(
            int workers,
            int tasks,
            int rounds,
            int retainedMiB,
            int churnKiB) throws Exception {

        byte[][] retained = retainWorkingSet(retainedMiB);
        ExecutorService pool =
                Executors.newFixedThreadPool(workers);

        long[] latencyNs = new long[tasks];
        long gcBefore = gcCount();
        long startNs = System.nanoTime();

        try {
            List<Future<Sample>> futures =
                    new ArrayList<>(tasks);

            for (int i = 0; i < tasks; i++) {
                final long submittedAt = System.nanoTime();
                futures.add(pool.submit(() -> {
                    long result = runWork(
                            rounds, retained, churnKiB);
                    return new Sample(
                            System.nanoTime() - submittedAt,
                            result);
                }));
            }

            long checksum = 0;
            for (int i = 0; i < tasks; i++) {
                Sample sample = futures.get(i).get();
                latencyNs[i] = sample.latencyNs();
                checksum += sample.checksum();
            }

            long elapsedNs =
                    Math.max(1, System.nanoTime() - startNs);
            long gcAfter = gcCount();
            Arrays.sort(latencyNs);

            MemoryUsage heap = ManagementFactory
                    .getMemoryMXBean()
                    .getHeapMemoryUsage();

            double elapsedSec = elapsedNs / 1_000_000_000.0;
            double throughput = tasks / elapsedSec;

            System.out.printf(
                    Locale.ROOT,
                    "configuration=workers:%d,tasks:%d,"
                    + "rounds:%d,retainedMiB:%d,churnKiB:%d%n",
                    workers, tasks, rounds,
                    retainedMiB, churnKiB);

            System.out.println(
                    "jvmAvailableProcessors="
                    + Runtime.getRuntime()
                            .availableProcessors());

            System.out.println(
                    "heapMaxMiB="
                    + (heap.getMax() < 0
                    ? "unknown"
                    : Long.toString(heap.getMax() / MIB)));

            System.out.println(
                    "heapUsedMiB="
                    + heap.getUsed() / MIB);

            System.out.printf(
                    Locale.ROOT,
                    "elapsedSeconds=%.3f%n",
                    elapsedSec);

            System.out.printf(
                    Locale.ROOT,
                    "throughputTasksPerSecond=%.2f%n",
                    throughput);

            System.out.printf(
                    Locale.ROOT,
                    "p50LatencyMs=%.3f%n",
                    percentileNs(latencyNs, 50) / 1_000_000.0);

            System.out.printf(
                    Locale.ROOT,
                    "p95LatencyMs=%.3f%n",
                    percentileNs(latencyNs, 95) / 1_000_000.0);

            System.out.printf(
                    Locale.ROOT,
                    "p99LatencyMs=%.3f%n",
                    percentileNs(latencyNs, 99) / 1_000_000.0);

            System.out.println(
                    "gcCollectionsDuringBench="
                    + Math.max(0, gcAfter - gcBefore));

            System.out.println("checksum=" + checksum);
        } finally {
            pool.shutdownNow();
        }
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length == 1
                && "selftest".equals(args[0])) {
            selftest();
            return;
        }

        if (args.length != 6
                || !"bench".equals(args[0])) {
            throw new IllegalArgumentException(
                    "usage: selftest OR "
                    + "bench workers tasks rounds "
                    + "retainedMiB churnKiB");
        }

        int workers = positiveInt(
                args[1], "workers", 1, 32);
        int tasks = positiveInt(
                args[2], "tasks", 1, 10_000);
        int rounds = positiveInt(
                args[3], "rounds", 1, 2_000_000);
        int retainedMiB = positiveInt(
                args[4], "retainedMiB", 1, 128);
        int churnKiB = positiveInt(
                args[5], "churnKiB", 0, 1024);

        bench(workers, tasks, rounds,
                retainedMiB, churnKiB);
    }
}
~~~

### 5.2. Compile and Run `selftest`

Requirements: JDK 17 or newer, with `javac` and `java` on `PATH`.

~~~bash
javac --release 17 -encoding UTF-8 ContainerResourceLab.java
java ContainerResourceLab selftest
~~~

**Exact stdout, independent of the host:**

~~~text
quotaEquivalent=1.50
sumSquares10=385
oneMiBBytes=1048576
sampleP95Ms=30
~~~

Explanation:

- `quotaEquivalent=1.50` comes from `150000 / 100000`, not from reading the real host quota.
- `sumSquares10=385` is the sum of squares from 1 to 10.
- `oneMiBBytes=1048576` uses 1 MiB = 1,048,576 bytes.
- `sampleP95Ms=30` uses nearest-rank: among the three samples 10, 20, and 30 ms, rank p95 = ceil(0.95 × 3) = 3.

The `selftest` command checks **illustrative calculations**, not whether the machine actually has 1.5 CPUs, 1 MiB RAM, or a real p95 of 30 ms.

### 5.3. Running the Benchmark Without a Container

~~~bash
java -Xms64m -Xmx256m \
  ContainerResourceLab bench 4 400 250000 32 128
~~~

Five arguments after `bench`:

| Argument | In the Example | Role |
| --- | ---: | --- |
| `workers` | 4 | Number of platform threads in the pool |
| `tasks` | 400 | Number of tasks submitted in one batch |
| `rounds` | 250000 | Amount of CPU computation per task |
| `retainedMiB` | 32 | MiB of byte arrays kept live |
| `churnKiB` | 128 | KiB of temporary allocation per task |

Output follows this **schema**; numeric measurements must come from an actual run:

~~~text
configuration=workers:4,tasks:400,rounds:250000,retainedMiB:32,churnKiB:128
jvmAvailableProcessors=...
heapMaxMiB=...
heapUsedMiB=...
elapsedSeconds=...
throughputTasksPerSecond=...
p50LatencyMs=...
p95LatencyMs=...
p99LatencyMs=...
gcCollectionsDuringBench=...
checksum=...
~~~

**This is a format template**, not fixed stdout. The CPU count visible to the JVM, memory usage, elapsed time, throughput, and latencies vary by runtime, host, quota, and environment. `checksum` is a `long` accumulated under Java overflow rules and confirms that the workload actually executed, not hardware capability.

### 5.4. What Is Measured and What Is Not?

**Measured:**

- Wall-clock duration from right before task submission until after all results are read.
- **Batch** throughput as `tasks / elapsed seconds`.
- Per-task latency from **submit → completion**, including queue wait.
- Heap used/max reported by `MemoryMXBean` at the end of the batch.
- Collection count delta via `GarbageCollectorMXBean` when provided by the collector.
- JVM active processor count via `Runtime.availableProcessors()`.

**Not measured in code:**

- Actual container CPU usage and CPU throttling.
- Container `memory.current`/peak, OOM events, and swap.
- RSS/PSS and native allocations from libraries outside HotSpot.
- Detailed GC pause durations.
- Per-thread CPU utilization.
- Real-traffic HTTP/network/database latency.

Those metrics must be gathered from **Docker/cgroup/Kubernetes/JFR/observability platforms**, not inferred from `MemoryMXBean.getHeapMemoryUsage()`.

### 5.5. Caveat on GC and Array Allocation

`retainedMiB` allocates **one 1 MiB array per MiB** rather than a single huge array. The code touches every 4 KiB to force pages to be backed. However, actual JVM memory also includes object headers, alignment, and GC metadata, so heap used will not necessarily equal **exactly 32 MiB** when `retainedMiB=32`.

`churnKiB` creates one temporary array per task when greater than 0. Actual allocations/GC events depend on collector, JIT, heap state, and runtime optimizations; there is no guarantee `gcCollectionsDuringBench` stays fixed or scales linearly by exact byte count.

Because the program uses multiple workers, run-to-run wall-clock variation is expected. **Do not use this dynamic output as a regression test expecting identical numbers.**

## 6. Preparing the Container Lab and Environment Diagnostics

### 6.1. Verify Java Version and Docker Engine

~~~bash
java --version
javac -version
docker version
docker info
~~~

`docker info` may warn if the kernel lacks memory or swap limit support. When using Docker Desktop, the **Linux VM's** resources and host background load also affect runs. Do not assume every container has the same speed merely because `--cpus=1` is set.

This lab uses a common Java 17 image:

~~~text
eclipse-temurin:17-jdk
~~~

For reproducible benchmarks, **pin the image digest or exact JDK vendor/build**, rather than trusting a mutable tag to keep the same HotSpot patch. If the host `javac` is newer than 17, pass `--release 17` so class files run inside the Java 17 image.

### 6.2. Inspect Actual Java Container Awareness

On modern Linux HotSpot:

~~~bash
java -XshowSettings:system -version
java -XshowSettings:vm -version
~~~

`-XshowSettings:system` may display the cgroup provider, effective CPU count, quota, and memory limit depending on the environment/JDK. This is a **diagnostic view**, not a fixed output schema.

To inspect HotSpot cgroup detection in more detail:

~~~bash
java -Xlog:os+container=debug -version
~~~

Log lines differ across patch versions. Java 10 added Docker limit detection, yet modern platforms require a JDK supporting **cgroup v2** and relevant patches; older builds may see host resources rather than cgroup limits.

`-XX:+UseContainerSupport` is enabled by default on supported Linux HotSpot builds. **Do not disable it** with `-XX:-UseContainerSupport` as an optimization trick: the kernel still enforces limits while the JVM may size heaps or thread pools incorrectly.

### 6.3. Docker Flags Used

| Docker Flag | Meaning | Misconception to Avoid |
| --- | --- | --- |
| `--cpus=0.5` | CPU bandwidth hard quota equal to 0.5 CPU | Not an exclusive physical core |
| `--cpuset-cpus=0-1` | Restricts scheduling to specific logical CPUs | Does not itself grant a 2-CPU quota |
| `--cpu-shares=512` | Relative CPU weight under contention | Not a 0.5 CPU hard limit |
| `--memory=512m` | Container hard memory limit | Not equal to Java `-Xmx` |
| `--memory-swap=512m` with `--memory=512m` | Memory + swap equals memory (disables swap when supported) | Kernel/daemon may lack swap accounting support |
| `--memory-reservation` | Docker soft limit / reservation | Does not replace the hard limit |
| `--name sizing-lab` | Convenient name for Docker measurements | Does not collect metrics automatically |

On Linux Docker Engine, when `--memory-swap` equals positive `--memory`, Docker docs state the container gets zero swap. **Verify on the real host**; the option may have no effect if the kernel/VM/daemon lacks support.

### 6.4. Make Compiled Classes Visible Inside Docker

Inside the directory containing:

~~~text
ContainerResourceLab.java
ContainerResourceLab.class
ContainerResourceLab$Sample.class
~~~

`ContainerResourceLab$Sample.class` is an internal class file generated by the Java compiler for `record Sample`; the `$` character normally appears in directory listings. You do not pass that filename to `java`.

The example below is for a **POSIX shell (Linux/macOS)**, bind-mounting the current directory read-only into the container:

~~~bash
docker run --rm \
  --mount type=bind,source="$(pwd)",target=/lab,readonly \
  -w /lab \
  eclipse-temurin:17-jdk \
  java -cp /lab ContainerResourceLab selftest
~~~

On Windows/PowerShell, adjust how you pass the host path to the bind mount. **Do not** assume POSIX `$(pwd)` syntax works identically in Command Prompt. On Docker Desktop, ensure host drive/folder sharing permissions with the VM are enabled.

Once mounted properly, `selftest` inside the container should print the exact four lines from Section 5.2, regardless of CPU or memory limits.

## 7. Round A Hands-On — Varying the CPU Quota

### 7.1. Commands to Test 0.5 / 1 / 2 CPUs

Hold container memory at 512m, max heap at 256m, retained at 32 MiB, and workload constant:

~~~bash
docker run --rm --cpus=0.5 \
  --memory=512m --memory-swap=512m \
  --mount type=bind,source="$(pwd)",target=/lab,readonly \
  -w /lab eclipse-temurin:17-jdk \
  java -Xms64m -Xmx256m \
  -cp /lab ContainerResourceLab bench 4 400 250000 32 128
~~~

~~~bash
docker run --rm --cpus=1 \
  --memory=512m --memory-swap=512m \
  --mount type=bind,source="$(pwd)",target=/lab,readonly \
  -w /lab eclipse-temurin:17-jdk \
  java -Xms64m -Xmx256m \
  -cp /lab ContainerResourceLab bench 4 400 250000 32 128
~~~

~~~bash
docker run --rm --cpus=2 \
  --memory=512m --memory-swap=512m \
  --mount type=bind,source="$(pwd)",target=/lab,readonly \
  -w /lab eclipse-temurin:17-jdk \
  java -Xms64m -Xmx256m \
  -cp /lab ContainerResourceLab bench 4 400 250000 32 128
~~~

If fewer than 2 logical CPUs are available or the host is heavily loaded, A3 may not scale throughput proportionally. **Never promise a fixed speedup multiplier.**

### 7.2. Using a Loop for Repeated Runs

POSIX shell example:

~~~bash
for quota in 0.5 1 2; do
  echo "CPU quota = $quota"
  docker run --rm --cpus="$quota" \
    --memory=512m --memory-swap=512m \
    --mount type=bind,source="$(pwd)",target=/lab,readonly \
    -w /lab eclipse-temurin:17-jdk \
    java -Xms64m -Xmx256m \
    -cp /lab ContainerResourceLab bench 4 400 250000 32 128
done
~~~

Run multiple independent iterations, retain full output, and build tables from real measurements. If measuring startup time, state explicitly whether startup and JIT warm-up are included in elapsed time. The `bench` method in Section 5 **excludes JVM startup** from `elapsedSeconds`, since timing starts after class loading and allocation of the retained working set.

### 7.3. Interpreting the Results

**Qualitative expectations**, not fabricated numbers:

- At **0.5 CPU**, four workers contend for the same quota. For a runnable CPU-bound workload, throttling is likely and elapsed time can be long.
- At **1 CPU**, CPU capacity is higher; throughput can improve if the workload was genuinely CPU-limited.
- At **2 CPUs**, workers can run with more parallelism if the host has free CPUs, though doubled throughput is not guaranteed due to scheduling, heap/GC, memory access, and overhead.
- If increasing CPU quota does **not** raise throughput, verify whether the workload is CPU-bound, whether worker count is high enough, and whether memory bandwidth, locks, I/O, or GC are the real bottleneck.

**Do not interpret** Java reporting `availableProcessors=1` under a 0.5 quota as the container owning one full CPU. That API is an **integer hint**, whereas the quota is a **CPU time fraction**.

## 8. Round B Hands-On — Varying Memory Limit Without Changing Heap

### 8.1. Commands for 256m / 512m / 1g Memory

In this round, hold CPU = 1, `-Xms64m`, `-Xmx128m`, `workers=4`, `tasks=400`, `rounds=250000`, `retainedMiB=32`, and `churnKiB=128`.

~~~bash
docker run --rm --cpus=1 \
  --memory=256m --memory-swap=256m \
  --mount type=bind,source="$(pwd)",target=/lab,readonly \
  -w /lab eclipse-temurin:17-jdk \
  java -Xms64m -Xmx128m \
  -cp /lab ContainerResourceLab bench 4 400 250000 32 128
~~~

~~~bash
docker run --rm --cpus=1 \
  --memory=512m --memory-swap=512m \
  --mount type=bind,source="$(pwd)",target=/lab,readonly \
  -w /lab eclipse-temurin:17-jdk \
  java -Xms64m -Xmx128m \
  -cp /lab ContainerResourceLab bench 4 400 250000 32 128
~~~

~~~bash
docker run --rm --cpus=1 \
  --memory=1g --memory-swap=1g \
  --mount type=bind,source="$(pwd)",target=/lab,readonly \
  -w /lab eclipse-temurin:17-jdk \
  java -Xms64m -Xmx128m \
  -cp /lab ContainerResourceLab bench 4 400 250000 32 128
~~~

These values are an **experimental design**, not a guarantee that a 256m container will always run cleanly across every JDK/build. Native memory, thread stacks, and overhead vary. Run on a test host; do not starve memory on production systems.

### 8.2. The Most Revealing Outcome Might Be "No Difference"

If none of the three scenarios face memory pressure, holding heap and CPU fixed can yield **nearly identical throughput and latency** within measurement noise.

The valid conclusion is: for this workload and fixed heap, **container memory limit is not yet an observed bottleneck**. Do not conclude that no application ever needs additional memory.

If `memory.current` approaches the limit and `memory.events` logs OOM events, that is direct headroom evidence. If a container is `OOMKilled`, that scenario **failed on stability** — do not record throughput as 0 and compare it like a normal completed benchmark.

### 8.3. Lower Container Memory Than Max Heap Does Not Always Crash Immediately

`-Xmx128m` caps maximum heap, so not all 128 MiB are necessarily committed or resident at all times. Conversely, a small `-Xmx128m` can still exhaust the Java heap before the cgroup reaches 256 MiB if the live object set exceeds heap capacity.

Keep these separate:

~~~text
Java heap used
Java heap committed
Java heap max
Process RSS/PSS
Cgroup memory.current
Cgroup memory.max
OOM events
~~~

Never add `RSS + heap used` to estimate total memory; heap pages are already included in RSS, so summing them **double-counts**.

## 9. Round C Hands-On — Comparing Heap Size and GC Pressure

### 9.1. Hold Container Memory at 512m

Fix CPU at 1, memory at 512m, and workload constant, varying only:

~~~text
C1: -Xms64m -Xmx128m
C2: -Xms64m -Xmx256m
~~~

Example:

~~~bash
docker run --rm --cpus=1 \
  --memory=512m --memory-swap=512m \
  --mount type=bind,source="$(pwd)",target=/lab,readonly \
  -w /lab eclipse-temurin:17-jdk \
  java -Xms64m -Xmx128m \
  -cp /lab ContainerResourceLab bench 4 400 250000 64 512
~~~

~~~bash
docker run --rm --cpus=1 \
  --memory=512m --memory-swap=512m \
  --mount type=bind,source="$(pwd)",target=/lab,readonly \
  -w /lab eclipse-temurin:17-jdk \
  java -Xms64m -Xmx256m \
  -cp /lab ContainerResourceLab bench 4 400 250000 64 512
~~~

This test applies **heavier allocation pressure** with 64 MiB retained and 512 KiB churn per task. Under a tighter heap, GC may collect more often; however, there is no guarantee `gcCollectionsDuringBench` will always be higher in C1 across every collector and JDK.

If C1 aborts with a Java heap OOME, record that as a **failure** of that configuration. Do not keep pushing retained/churn until the kernel kills a shared environment.

### 9.2. `MaxRAMPercentage` and `-Xmx`

When `-Xmx` is omitted, HotSpot can use container-aware available memory to choose max heap according to `-XX:MaxRAMPercentage` and JDK-specific heuristics.

~~~bash
java -XX:MaxRAMPercentage=50 \
  -XshowSettings:vm -version
~~~

This does **not cap total process memory at 50%**. It governs **Java heap sizing**, while metaspace, JIT code cache, thread stacks, direct NIO, JNI/native allocations, and cgroup accounting still require their own budget.

In test C3, **omit `-Xmx`** if you want to observe `MaxRAMPercentage`'s effect; if you pass both, understand HotSpot flag precedence and inspect the resulting max heap.

### 9.3. Direct Memory Limits and Native Headroom

`-XX:MaxDirectMemorySize` bounds allocations of **HotSpot-managed direct NIO buffers**, **not** every third-party native allocation. `-Xmx` applies solely to the Java heap.

An **illustrative** budgeting table for a 512 MiB container limit:

| Component | Estimated MiB |
| --- | ---: |
| Java heap peak | 256 |
| Direct buffers | 48 |
| Metaspace/classes | 48 |
| Thread stacks and runtime threads | 40 |
| Code cache/JIT/GC/native | 48 |
| File/shared/cache/other charges | 24 |
| **Total** | **464** |
| **Headroom** | **48** |

These are **not real measurements** from our example. They illustrate why **512 - 256** does not automatically leave 256 MiB available for off-heap/native memory. In production, measure actual peaks via OS/cgroup, JVM metrics, and real load rather than plugging in assumed numbers.

## 10. Collecting CPU Throttling and Memory Events from Linux Cgroups

### 10.1. Cgroup v2: Key Files

On Linux cgroup v2, common paths include:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

**Do not assume** every container exposes those exact paths. Some systems use cgroup v1, nested hierarchies, namespaces, or different mount layouts. If a file is absent, determine the cgroup version and mount from `/proc/self/cgroup`, `/proc/self/mountinfo`, or platform tools rather than concluding no quota exists.

### 10.2. Reading `cpu.stat` Across Time Deltas

**Illustrative data:**

~~~text
t1:
  nr_periods   1000
  nr_throttled 200

t2:
  nr_periods   1100
  nr_throttled 260
~~~

Calculation:

~~~text
delta periods   = 100
delta throttled = 60
60/100 = 60% of periods experienced throttling
~~~

**Do not interpret this** as "60% of latency was lost" or "throughput dropped by exactly 60%". Analyze these counters alongside `throttled_usec`, CPU usage, traffic, GC, and request latency.

For the 0.5, 1, and 2 CPU scenarios, the throttled-period ratio and delta `throttled_usec` help answer: **is the CPU quota actually constraining the workload?**

### 10.3. Cgroup v2 Memory Events

Example:

~~~text
memory.max = 536870912
memory.events:
  low 0
  high 0
  max 12
  oom 2
  oom_kill 1
~~~

These numbers are **illustrative**, not output from the reader's machine. `oom_kill=1` reflects one kernel termination event within that cgroup under kernel accounting.

Never interpret a cumulative counter in isolation: inspect the **delta over the measurement window**, Pod/container restart status, and kernel logs. A high historical counter does not prove the current benchmark just hit an OOM.

### 10.4. Cgroup v1 Equivalents

On systems still using cgroup v1, filenames may be:

~~~text
cpu.cfs_quota_us
cpu.cfs_period_us
cpu.stat
memory.limit_in_bytes
memory.usage_in_bytes
memory.failcnt
memory.oom_control
~~~

Do not take a script hard-coded for v2 paths and run it blindly on v1. Container-awareness support also varies across JDK/OS releases; verify **which provider the JVM detected**.

## 11. Collecting Metrics via Docker and JVM Tools

### 11.1. Docker Stats

While the benchmark is running inside a container named `sizing-lab` (not after it exits), in another terminal run:

~~~bash
docker stats --no-stream sizing-lab
~~~

`docker stats` displays CPU %, memory usage/limit, network, and block I/O using Docker/platform definitions. CPU % can **exceed 100% when using more than one CPU-equivalent**, depending on reporting mode.

Do not cite 100% CPU as proof of "exactly one physical core". Do not add CPU % to p95 or translate it directly into JVM `availableProcessors`.

Docker may adjust how memory usage is displayed (for instance, subtracting reclaimable cache on Linux), so Docker stats values **may differ** from `memory.current` or process RSS. Always cite the metric source.

### 11.2. Inspecting Cgroups Inside the Container

While the container is running:

~~~bash
docker exec sizing-lab sh -c 'cat /proc/self/cgroup'
~~~

With cgroup v2 and standard mount paths:

~~~bash
docker exec sizing-lab sh -c \
  'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat'
~~~

~~~bash
docker exec sizing-lab sh -c \
  'cat /sys/fs/cgroup/memory.max; cat /sys/fs/cgroup/memory.events'
~~~

If the container exits too quickly, `docker exec` will fail; increase `tasks` so the run lasts longer, use an external telemetry collector, or test against a longer-lived service container. Do not mistake a "No such container" error for a Java failure.

### 11.3. GC Logs and Java Flight Recorder

On HotSpot Java 17+:

~~~bash
java -Xlog:gc* \
  -Xms64m -Xmx256m \
  ContainerResourceLab bench 4 400 250000 32 128
~~~

GC logging adds collection, pause, and heap details. Exact output depends on collector and JDK, so there is no fixed verbatim text to assert against.

**Java Flight Recorder (JFR)** is supported on modern JDKs and captures GC, CPU sampling, allocations, and thread activity. Recording incurs overhead and files must be extracted before the container disappears; avoid turning on heavy event sets in only one test arm and comparing directly against an uninstrumented arm.

### 11.4. `jcmd` and Native Memory Tracking

If native memory growth is suspected, start HotSpot with:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

While the JVM is running, invoke `jcmd` with the real PID:

~~~bash
jcmd 12345 VM.native_memory summary scale=MB
jcmd 12345 VM.native_memory baseline
jcmd 12345 VM.native_memory summary.diff scale=MB
~~~

`12345` is only a placeholder PID. **NMT must be enabled at startup**, incurs overhead, and **does not cover all allocations from third-party native libraries/JNI**. NMT `reserved` differs from resident RSS; never add NMT committed to RSS as independent totals.

### 11.5. Observing Through JMX/MXBeans

Java 17+ provides supported APIs:

~~~java
Runtime.getRuntime().availableProcessors();
ManagementFactory.getMemoryMXBean()
        .getHeapMemoryUsage();
ManagementFactory.getMemoryMXBean()
        .getNonHeapMemoryUsage();
ManagementFactory.getGarbageCollectorMXBeans();
~~~

These are helpful JVM perspectives, yet `getHeapMemoryUsage` does not report total cgroup memory, nor does `getNonHeapMemoryUsage` cover every native library allocation.

In production, export metrics via Micrometer/Prometheus or your existing observability stack with consistent labels, units, and scrape intervals. No external libraries are needed for this lab's demo.

## 12. Kubernetes: Requests, Limits, and Enforcement Policies

### 12.1. CPU Request Is Not a Hard CPU Limit

A `resources` snippet inside a **container specification**:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "256Mi"
  limits:
    cpu: "1500m"
    memory: "512Mi"
~~~

Meaning:

- `requests.cpu=500m`: resource request used by the scheduler to place the Pod and assign relative shares.
- `limits.cpu=1500m`: hard CPU bandwidth limit equal to **1.5 CPUs** enforced via Linux quota when enabled.
- `requests.memory=256Mi`: scheduling memory request; not Java max heap.
- `limits.memory=512Mi`: container memory hard limit; exceeding it can trigger a kernel OOM kill.

This YAML snippet is a **fragment** that belongs under `containers[].resources` in a Pod manifest; it is not a standalone deployable Deployment.

A container **with only a CPU request** is not automatically capped to that request as a hard CPU quota. In some cluster setups, setting a limit without a request causes admission/kubelet defaults to backfill the request; inspect the **post-admission** manifest for actual settings.

### 12.2. CPU Limits and Memory Limits Have Different Enforcement

Per Kubernetes documentation:

- CPU hard limits use CPU throttling; once a cgroup uses its quota for a period, the scheduler pauses further execution until the next period.
- Memory hard limits are usually enforced **reactively** via OOM kills; usage may briefly approach or exceed thresholds before the kernel kills a process.

Therefore, when diagnosing:

~~~text
CPU pressure:
  throughput drops, request latency rises,
  cpu.stat throttling climbs.

Memory pressure:
  reclaim/GC/swap increases,
  memory.current nears memory.max,
  OOM events or OOMKilled may occur.
~~~

These are **directional indicators**, not exclusive proof. Slow requests can equally stem from database queries, network delays, lock contention, or GC without ever hitting CPU quota.

### 12.3. Monitoring Pods and Containers

~~~bash
kubectl top pod
kubectl describe pod sizing-lab
~~~

`sizing-lab` is an **assumed Pod name that must exist in your target cluster**. Substitute the actual name of your test deployment; none of the snippets above create a Pod by that name.

`kubectl top` relies on Metrics Server / metrics APIs in the cluster. Missing output may simply mean metrics components are absent, not that the Pod uses zero CPU/memory.

Kubernetes `status.containerStatuses[].lastState.terminated.reason` can report `OOMKilled`. Exit code **137** commonly corresponds to SIGKILL, yet **by itself does not prove** kernel OOM: inspect Pod status/events and cgroup counters.

### 12.4. Kubernetes CPU Manager and `cpuset`

Some clusters enable CPU Manager policies to pin CPUs for eligible workloads depending on QoS class, integer CPU requests/limits, node policy, and kubelet configuration. Never assume every Pod with a CPU limit of 2 gets two exclusive physical cores.

If a workload uses affinity/`cpuset`, check both `cpuset.cpus.effective` and quota. Where threads can be scheduled and total CPU time quota are **two separate axes**.

## 13. Multi-Metric Result Analysis

### 13.1. Read Throughput Alongside p95/p99

Suppose a change boosts throughput while degrading p99 latency. The app may be accepting higher concurrency, building longer queues, or suffering GC/throttling spikes.

**Do not select the highest-throughput configuration** if p95/p99 SLOs or error rates fail. An option with slightly lower throughput but healthier tail latency, memory headroom, and stability is often better.

### 13.2. Experiment Record Table

Build this table **after running real tests** rather than copying illustrative placeholders:

| Field to Record | Significance |
| --- | --- |
| Run ID, UTC timestamp | Correlate metrics from the same trial |
| Image digest, JDK build, OS/cgroup version | Environment reproducibility |
| CPU quota/period, cpuset | Granted CPU capability |
| Memory limit, swap policy | Granted memory capability |
| `-Xms`, `-Xmx`, GC flags | Heap/collector policy |
| Workers, tasks, rounds, `retainedMiB`, `churnKiB` | Confirm workload parity |
| Elapsed seconds, tasks/s | Throughput |
| p50, p95, p99 ms | Latency distribution / tail |
| CPU usage, throttling delta | CPU saturation / quota pressure |
| Heap used/committed/max, GC count/pauses | GC / memory pressure |
| Cgroup memory usage/peak/events | Container memory / OOM |
| Exit status, exceptions, checksum | Correctness and stability |
| Host load / noisy-neighbor notes | External interference |
| Total trials and variance | Confidence level of findings |

Lines printed by `ContainerResourceLab` cover only **part of this table**. Docker/cgroup metrics must be collected externally.

### 13.3. Throughput Scaling vs. Ideal Speedup

When quota doubles from 1 to 2 CPUs:

~~~text
Observed speedup = throughput(2 CPU) / throughput(1 CPU)
~~~

If throughput rises from 100 to 160 tasks/s in a **mathematical example**, speedup = 1.6x, not 2.0x. This is an **illustrative number**, not a measured benchmark.

Performance is bounded by serial sections, lock contention, queue scheduling, cache locality, memory bandwidth, GC, and synchronization overhead. Thus scaling rarely stays linear indefinitely.

### 13.4. When More CPU Does Not Improve Latency

Check in order:

1. Was the CPU quota actually applied and saturated previously?
2. Did `cpu.stat` show substantial throttling in the lower-CPU run?
3. Are enough runnable worker threads available to utilize the new quota?
4. Is the workload CPU-bound or mostly blocked on I/O or locks?
5. Are Java heap/GC pauses creating stop-the-world stalls?
6. Does the host have free CPUs without noisy neighbors?
7. Were inputs and traffic profiles identical between runs?

If the bottleneck is a database or disk I/O, raising CPU limits may have virtually zero impact.

### 13.5. When More Memory Does Not Improve Throughput

That can be a completely valid result. When heap and workload stay fixed, CPU remains the bottleneck, and memory usage is well below limit, increasing cgroup memory does not grant more CPU time.

Memory limits matter when **headroom runs low**, kernel reclaim/swap or OOM occurs, or automatic heap sizing adjusts to the container limit. To measure memory limit effects **alone**, fix `-Xmx` as in Round B. To evaluate automatic heap sizing, isolate it in Round C.

## 14. Benchmarking Mistakes That Yield Wrong Conclusions

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Comparing two different image/JDK builds | JIT, GC, and default flags change | Pin image digest and JDK build |
| Changing both CPU and memory together | Cannot tell which variable caused the effect | Change one variable per round |
| Changing `-Xmx` while testing memory limits | Heap/GC becomes a confounding variable | Hold `-Xmx` fixed in Round B |
| Scaling worker threads automatically with CPU quota | Changes concurrency alongside resources | Hold workers fixed in Round A |
| Treating one trial as sufficient | JIT, host contention, and GC fluctuate | Warm up and run multiple trials |
| Measuring inconsistent windows | Startup, JIT, and GC differ | Define the measurement window clearly |
| Logging only final Set/GC/CPU stats | Misses time-series behavior and tail spikes | Sample metrics over time |
| Treating `availableProcessors` as real quota | Integer heuristic | Read cgroup quota/period |
| Treating CPU shares as a hard cap | Only relative weight under contention | Use `--cpus` |
| Treating heap used as container memory | Native/thread/cache also consume RAM | Read `memory.current`/OS metrics |
| Assuming `-Xmx=512m` is safe in a 512m container | Zero non-heap headroom | Budget non-heap/native memory |
| Assuming exit code 137 always means Java OOME | SIGKILL has multiple causes | Check `OOMKilled`/events |
| Recording an OOM kill as "0 throughput" in a valid run | The run crashed | Mark status FAILED |
| Treating 100% CPU as 1 physical core | Metrics use different denominators | Understand Docker CPU % semantics |
| Equating `docker stats` memory directly with RSS | Cache exclusion/accounting differs | Document metric source and definition |
| Checking average latency only | Hides p95/p99 tail spikes | Report percentiles and errors |
| Checking p95 without throughput | Lower load makes p95 look artificially good | Read full throughput and SLOs together |
| Using a batch benchmark as an HTTP load test | Does not model request arrival rates | Test realistic traffic |
| Adding threads as if it adds CPU | CPU quota stays unchanged | Separate concurrency experiments |
| Forcing OOM deliberately in production | Risks service and host outage | Run isolated tests |
| Enabling NMT/JFR in one arm only | Adds uneven instrumentation overhead | Use identical telemetry policy |
| Using NMT total as native RSS | NMT misses many JNI allocations | Combine with OS/native tools |
| Turning off `-XX:-UseContainerSupport` as a tweak | JVM may size from host instead of container | Keep default container detection |
| Pre-assigning expected speedup numbers | Scaling is non-linear | Measure empirically and report variance |

## 15. Fair Analysis of GC, JIT, and Warm-Up

### 15.1. Startup Versus Steady State

Java applications pass through **class loading, interpretation, and JIT compilation**. Short runs may spend most of their time warming up rather than in steady state.

The demo program includes `selftest` and `bench`, yet `bench` **does not execute a separate warm-up phase on its own**. For production evaluations:

- Start the app and warm it up with representative requests before recording metrics.
- Apply identical warm-up across all test configurations.
- Measure startup latency separately if startup is an SLO.
- Use realistic traffic distributions rather than synthetic CPU loops alone.
- For pure CPU microbenchmarks, consider **JMH** to avoid JIT timing, dead-code elimination, and constant-folding pitfalls.

### 15.2. JIT and GC Share the Same CPU Budget

Cgroup CPU quota is not reserved exclusively for application threads. JIT compiler threads, GC workers, and the Java runtime consume CPU time too. Under low quotas, they can be throttled alongside application threads.

A GC pause measured in wall-clock time may lengthen under tight CPU quotas, though not every long pause is caused by throttling. Correlate GC logs, CPU utilization, heap pressure, and cgroup stats.

### 15.3. Do Not Use GC Count as a Single Quality Score

A setup with fewer GCs yet long pauses can be worse than one with more frequent short collections. Different collectors also perform different concurrent and safepoint phases.

When evaluating real apps, examine:

- Total GC time in the window and ratio to wall time.
- Pause duration distribution and request-level p95/p99.
- Post-GC live set and allocation rate.
- Throughput sensitivity to `-Xmx`.
- Remaining cgroup memory headroom.
- Whether native/mapped/direct memory trends upward.

Never call `System.gc()` inside benchmarks to "normalize" state and claim it mirrors production.

## 16. Choosing the Final Configuration

### 16.1. Choose by SLO, Not Maximum Quota

A practical workflow:

1. Define clear SLOs: minimum throughput, p95 latency, error rate, and zero OOMs.
2. Characterize both peak and average workloads.
3. Measure across several controlled CPU and memory configurations.
4. Disqualify configurations that fail or OOM.
5. Disqualify configurations whose p95/p99 violate SLOs.
6. Verify memory headroom, CPU throttling, and GC variance across multiple trials.
7. Among qualifying options, select one balancing reasonable cost with an adequate safety margin.
8. Validate with integration/load tests in a production-like environment.
9. Archive the JVM/container config alongside benchmark measurements and date.
10. Re-benchmark whenever JDK, GC, heap, or traffic changes instead of reusing stale assumptions.

### 16.2. Choosing by Bottleneck Type

**CPU-bound application:**
- CPU throttling climbs alongside dropping throughput.
- Raise CPU quota, optimize CPU work, or reduce lock contention.
- Raising container memory alone rarely helps if memory is already ample.

**Memory/GC-bound application:**
- Heap hugs max, allocation rate is high, and GC time/pauses climb.
- Reduce allocations, tune heap and non-heap headroom, and watch cgroup OOMs.
- Raising `-Xmx` without raising container memory increases OOM kill risk.

**I/O-bound application:**
- CPU remains modest while threads wait on network or databases.
- Adding CPU helps little; optimize I/O, connection pooling, downstream latency, and concurrency limits.

**Application with a memory leak:**
- Post-GC live heap or RSS/cgroup memory climbs steadily over time.
- Raising memory limits merely delays failure; locate retention/native leaks and fix the root cause.

### 16.3. Cost Efficiency and Safety Margin

Testing on an idle machine may not mirror co-located Kubernetes nodes. Choosing a configuration that barely scrapes past SLOs in a lab leaves zero margin against noisy neighbors or traffic spikes in production.

Size safety headroom from observed variance rather than a universal fixed percentage. Capacity planning should consider vertical scaling, horizontal scaling, load shedding, and autoscaling policies tailored to service requirements.

## 17. Execution Checklists and Self-Check Questions

### Tooling and Validity Checklist

- [ ] Verified exact JDK build, Docker/OS/cgroup version?
- [ ] `javac --release 17` and `selftest` ran cleanly?
- [ ] Runtime image is JDK 17+ matching the class-file target?
- [ ] Verified real Docker CPU/memory limits rather than reading flags blindly?
- [ ] Remembered CPU quota differs from `cpuset` and CPU shares?
- [ ] Remembered Java max heap differs from container memory limit?
- [ ] Did not infer fractional CPU quota directly from `availableProcessors`?
- [ ] Checked swap policy and confirmed host resource headroom?
- [ ] Noted that batch benchmark latency includes queue wait time?
- [ ] Did not substitute a batch benchmark for real HTTP/service SLO testing?

### Experiment Design Checklist

- [ ] Defined target throughput, latency, error rate, and memory headroom?
- [ ] Varied CPU or memory individually in early rounds?
- [ ] Held workload, workers, JDK, and heap flags fixed when testing CPU?
- [ ] Held CPU, workload, and `-Xmx` fixed when testing container memory?
- [ ] Used a separate round when testing heap policy/GC?
- [ ] Included warm-up and multiple measured trials?
- [ ] Recorded image digest, timestamps, and host conditions?
- [ ] Separated successful runs from OOM/crashed runs?
- [ ] Reported throughput, p50/p95/p99, and variance?
- [ ] Collected time-series CPU throttling and memory events over the matching window?

### Conclusion Checklist

- [ ] Did not treat higher throughput as sufficient when p99/errors worsened?
- [ ] Did not promise linear scaling with CPU count?
- [ ] Did not blame a low memory limit if memory pressure was never reached?
- [ ] Distinguished Java OOME from kernel OOM kill?
- [ ] Accounted for GC, JIT, native memory, swap, and downstream dependencies?
- [ ] Chose a config meeting SLOs with sensible headroom?
- [ ] Planned re-benchmarking when JDK, dependencies, or traffic change?

### Self-Check Questions

**1.** Does Docker `--cpus=1.5` mean the container owns 1.5 physical cores?

**Answer:** No. It configures a CPU bandwidth quota equivalent to 1.5 CPUs of CPU time.

**2.** Why can `availableProcessors()` return 2 when the quota is 1.5?

**Answer:** The API returns an integer used by the JVM for ergonomics; it cannot represent a fractional quota and depends on JVM/config specifics.

**3.** Are CPU shares a hard CPU cap?

**Answer:** No. They represent relative scheduling weight under contention.

**4.** Does a 512m container with `-Xmx256m` guarantee zero OOMs?

**Answer:** No. Native memory, GC metadata, metaspace, thread stacks, direct buffers, file cache, and other cgroup charges still consume RAM.

**5.** When isolating container memory-limit impact, should you also change `-Xmx`?

**Answer:** No. Hold `-Xmx` constant in that round to isolate the memory-limit variable.

**6.** When isolating CPU quota impact, should you scale workers from 1 to 8 along with quota?

**Answer:** No in the CPU-only round. Use a separate round to study interactions with concurrency.

**7.** Will raising container memory from 256 MiB to 1 GiB always raise throughput?

**Answer:** No, not if the app faces no memory pressure and CPU/heap/workload stay unchanged.

**8.** Does a 60% throttling ratio from `nr_throttled/nr_periods` mean 60% of request time was lost?

**Answer:** No. It is the fraction of periods that experienced throttling; examine `throttled_usec`, CPU usage, and latency together.

**9.** Does `MemoryMXBean.getHeapMemoryUsage()` report total container memory?

**Answer:** No. It reports JVM heap only, excluding non-heap and broader cgroup charges.

**10.** How does `OOMKilled` differ from `OutOfMemoryError: Java heap space`?

**Answer:** One is kernel/container termination; the other is a JVM-detected heap allocation failure; either can occur without the other.

**11.** Why pin image digests and JDK builds?

**Answer:** JDK updates alter GC/JIT/ergonomics, and mutable image tags can point to different builds over time.

**12.** Why doesn't `bench` print fixed deterministic metrics?

**Answer:** Elapsed time, latency, GC, and visible CPUs depend on host, kernel, JDK, and scheduler; only `selftest` is deterministic.

**13.** If p95 improves while p99 gets worse, can you declare the new config better?

**Answer:** Not yet. Compare against SLOs, error rate, throughput, and multi-trial variance.

**14.** If a container runs out of swap while the Java heap still has space, can an OOM kill happen?

**Answer:** Yes. Cgroup total memory also tracks non-heap/native allocations and other charges.

**15.** When raising CPU leaves throughput flat, what should you inspect?

**Answer:** CPU usage/throttling, worker count, locks/I/O, GC, host contention, and real workload characteristics.

**16.** How should you pick the final configuration?

**Answer:** Pick the smallest cost-effective option among candidates that complete the full workload, meet throughput/latency/error SLOs, and maintain safe headroom.

## 18. Current Official Sources and Documentation

- [Oracle JDK 10 Release Notes — Docker container improvements](https://www.oracle.com/java/technologies/javase/10all-relnotes.html): background on HotSpot container awareness since Java 10.
- [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `UseContainerSupport`, `ActiveProcessorCount`, `MaxRAMPercentage`, `-XshowSettings`, and modern JVM options.
- [Oracle Java SE 17 — The java Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): flag syntax matching the runnable Java 17 examples.
- [Oracle Java SE 17 — MemoryMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap/non-heap memory usage and management API.
- [Oracle Java SE 17 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): collection counts and GC time when supported.
- [Oracle Java SE 17 — Runtime.availableProcessors()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): JVM processor count and its ability to change.
- [Oracle Java SE 25 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html): HotSpot NMT, limitations with third-party native allocations, and `jcmd`.
- [Docker Engine — Resource Constraints](https://docs.docker.com/engine/containers/resource_constraints/): `--cpus`, quota, shares, cpuset, memory, swap, and enforcement.
- [Docker CLI — docker stats](https://docs.docker.com/reference/cli/docker/container/stats/): observing CPU/memory and the semantics of Docker-displayed metrics.
- [Linux Kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `cpu.max`, `cpu.stat`, `memory.max`, `memory.current`, and `memory.events`.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory requests and limits, CPU throttling, and reactive memory OOM.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): terminated/restart states and Pod inspection.
- [OpenJDK JDK-8146115 — Improve docker container detection and resource configuration usage](https://bugs.openjdk.org/browse/JDK-8146115): design background for JVM container resource detection.
- [OpenJDK JEP 328 — Flight Recorder](https://openjdk.org/jeps/328): JFR and runtime profiling.
- [OpenJDK JMH](https://github.com/openjdk/jmh): standard benchmarking harness for microbenchmarks/JIT analysis.

**Conclusion:** To **evaluate a Java application in containers across varying CPU and memory levels**, design an **experimental matrix holding one variable group steady at a time**, use `--cpus` and `--memory` to enforce inspectable limits, keep `-Xmx`/concurrency/workload fixed within each round, and measure throughput, latency, GC, CPU throttling, and cgroup memory events. `Runtime.availableProcessors()` is not a CPU quota, `Java heap used` is not container memory, and a higher memory limit does not automatically speed up execution. A sound configuration must **run correctly, never OOM, meet SLOs, retain headroom, and stay cost-effective across repeated runs**.