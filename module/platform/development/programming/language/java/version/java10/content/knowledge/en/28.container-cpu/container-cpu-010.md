# Testing the Same Java Application Under Different Container CPU Allocations

*Parent topic: CPU in containers — Java 10. This Knowledge article guides designing, running, measuring, and interpreting a controlled experiment: using the **same Java code, same JAR, same JDK, and same workload**, successively limiting the container to 0.5 CPU, 1 CPU, 2 CPUs, and 4 CPUs, then comparing HotSpot-detected CPU count, parallelism, completion time, throughput, latency, and CPU throttling. The goal is to distinguish **JVM-reported CPU** from **the CPU time the kernel actually lets the process use**, avoiding false conclusions about requests/limits, quota, cpuset, and thread count. The knowledge still applies on modern JDKs; the main program compiles with Java 17+.*

## 1. What Are the Questions to Test?

When changing a container's CPU allocation while running **the same application**, there are at least four independent questions:

1. **How many CPUs does the JVM see?** Inspect `Runtime.getRuntime().availableProcessors()` and related configurations.
2. **How many worker threads do the JVM/application pick?** This may change with CPU count, yet not every pool resizes using the same rule.
3. **How much CPU time does the kernel actually grant the process?** Cgroups CPU quota can force throttling even while the process runs threads across multiple logical CPUs.
4. **How do business results and performance change?** Verify correct checksum/output and measure duration, throughput, latency, CPU usage, and throttling in each scenario.

The four questions are not synonymous. For instance, `availableProcessors()==2` **does not guarantee** the container is reserved two physical CPUs, does not prevent the app from creating 100 threads, and does not make the kernel change cgroup quota if you edit a JVM flag.

**Experimental principle:** vary **one primary variable—allocated CPU**, keeping other factors fixed. Run multiple trials, avoid relying on a lucky single measurement, and always record both JDK and actual cgroup details.

## 2. Why Is This a Java 10 Topic Requiring Modern Knowledge?

Starting in **JDK 10**, HotSpot improved CPU/memory detection in Docker/Linux containers via **JDK-8146115**: using cgroup info instead of always assuming the JVM owns all host resources. `-XX:+UseContainerSupport` is supported and normally enabled by default on HotSpot/Linux, while `-XX:ActiveProcessorCount=N` allows overriding the processor count used in ergonomic decisions. These features remain essential when running Java 17/21/25.

What must be updated:

- JDK 10 release notes described the initial mechanism examining **CPU quota, cpuset, and CPU shares**.
- Later, treating `cpu.shares`/CPU request as equivalent to a CPU limit count was recognized as potentially causing the JVM to use fewer CPUs than actually permitted.
- Per **JDK-8281181**, starting in **JDK 19** CPU shares are ignored by default when computing active processor count; this change also appeared in **JDK 17.0.4** and corresponding backport lines.
- Therefore, **do not use the rule "set CPU request=500m so Java definitely reports 1 CPU"** as a universal truth for modern JDKs.

**Re-enabling compatibility/deprecated flags to restore old CPU shares behavior is discouraged** for new material. To know the exact runtime in use, inspect `java -version`, `java -XshowSettings:system`, and container logs of that JVM itself.

### 2.1. Concepts to Keep Separate

| Mechanism | Primary effect | Do not infer |
| --- | --- | --- |
| CPU **quota** / hard limit | Caps total CPU time per accounting period; can throttle | Pinning the process to N physical cores |
| **cpuset** / CPU affinity | Limits which logical CPUs execution is allowed on | Always getting N full cores of CPU time if quota is smaller |
| CPU **shares/weight** | Relative division under resource contention | Hard limit or exact CPU count the JVM will see |
| Kubernetes **requests.cpu** | Used for scheduling/resource reservation and appropriate weight | Hard limit at the exact request value |
| Kubernetes **limits.cpu** | CPU limit enforced by the kernel via quota/throttling | JVM definitely has N threads or N exclusive CPUs |
| `availableProcessors()` | Integer reported by the JVM to Java and many ergonomics subsystems | Absolute processing speed, dedicated physical CPUs |
| `-XX:ActiveProcessorCount=N` | Overrides the active CPU count HotSpot uses for calculations | Resetting cgroup limit, changing affinity, adding cores |
| Application thread count | Concurrency created/managed by the program | Core count or actual throughput always matching |

## 3. Grasping Three Linux Mechanisms: Quota, Cpuset, and Shares/Weight

### 3.1. CPU Quota Is a Time-Based Limit

On Linux cgroup v2, the `cpu.max` file describes quota and period, usually in microseconds. Illustrative examples:

```text
cpu.max = 50000 100000    # 50ms CPU time / 100ms period ~ 0.5 CPU
cpu.max = 100000 100000   # 100ms / 100ms ~ 1 CPU
cpu.max = 200000 100000   # 200ms / 100ms ~ 2 CPU
cpu.max = max 100000      # no separate quota at this cgroup
```

These are **calculation examples**, not mandatory outputs of every Docker/container runtime. Period may differ from 100000; actual quota must be read from the process's cgroup, and **ancestor cgroup** limits can still constrain the process.

A 2-CPU-equivalent quota **does not mean two dedicated cores**, because the kernel can schedule threads across multiple logical CPUs and then throttle once the period's budget runs out. Conversely, quota=0.5 CPU may allow the process to run fairly fast early in the period and then wait, impacting p99 latency.

### 3.2. CPU Cpuset / Affinity Constrains Execution Placement

Example:

```bash
docker run --rm --cpuset-cpus="0-1" cpu-scenario:21 3000000
```

This illustrative command is valid only when the host/container runtime allows logical CPU IDs 0 and 1. If the workload is pinned to two valid CPUs, even on a 32-logical-CPU host the process can run only within the assigned range. **Cpuset does not set a CPU time quota on its own**; it can be combined with `--cpus` to test both conditions simultaneously.

On Linux, effective cpuset can be viewed via `cpuset.cpus.effective` (cgroup v2, when exposed), or appropriate affinity tools. Do not deduce CPU count by counting characters in a string like `0-3,6`; that is a list/range of CPU IDs.

### 3.3. CPU Shares/Weight Are Not Hard Limits

Kubernetes `resources.requests.cpu: 500m` does not necessarily limit the container to at most 0.5 CPU. If the node has idle CPU and no CPU limit exists, it can use more CPU. Under contention, relative weight affects how resources are split.

Cgroup v1 has `cpu.shares`, and cgroup v2 has `cpu.weight`; exact meaning and mapping belong to the container runtime/kernel. **Do not confuse requests with limits**, nor assign a fixed `availableProcessors` count to every request on modern JDKs.

When a 0.5 CPU hard limit is needed, configure `limits.cpu: 500m` in Kubernetes or `docker run --cpus=0.5` where appropriate, and verify the actual quota.

## 4. Building a Test Matrix

Using a CPU-bound application with a fixed workload, run at least these scenarios:

| Scenario | CPU allocation | Purpose |
| --- | --- | --- |
| A | `--cpus=0.5` | Test fractional CPU; observe integer active count and throttling |
| B | `--cpus=1` | Single-CPU baseline |
| C | `--cpus=2` | Check speedup when raising CPU quota |
| D | `--cpus=4` | Check scaling/host limits, JIT, and concurrency |
| E | Same CPU quota with `-XX:ActiveProcessorCount=1` | Separate JVM ergonomics effects from kernel quota |
| F | Same CPU quota with `-XX:ActiveProcessorCount=4` | Observe oversubscription and sizing impact |
| G | CPU request/weight present, no CPU limit | Test difference between soft share and hard quota |
| H | Same quota with tighter cpuset | Separate placement from total budget |

**Do not force every project to run all eight scenarios on the first pass.** A–D are core for learning different CPU levels; E–H are extensions for isolating causes when results are surprising.

Keep invariant when comparing A–D:

- **Same Java code/JAR/digest** and same task count + iteration count.
- **Same JDK vendor, build, JVM options, garbage collector, and runtime image**.
- Same memory limit and heap flags, if investigating CPU only.
- Same workload, input data, test type, and concurrency policy.
- Same host or equivalent host specifications; record NUMA/CPU architecture if different.
- Do not alter CPU quota mid-run and expect every JVM to update immediately.
- Run each scenario multiple times after warm-up and interleave order to reduce thermal/caching/noise bias.

## 5. Java 17+ Program as the Test Workload

The test needs **deterministic output** and **scalable parallelism**. Simply running `System.out.println(availableProcessors())` measures nothing about CPU's impact on application performance.

Create the following file **`CpuScenario.java`**. The program has eight independent CPU-bound tasks. Worker count is chosen as `min(availableProcessors, taskCount)` to observe how it reacts when JVM-reported CPU count changes.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class CpuScenario {
    private static long compute(int taskId, int iterations) {
        long value = 0x9E3779B97F4A7C15L ^ taskId;
        for (int i = 0; i < iterations; i++) {
            value = Long.rotateLeft(
                    value ^ (i * 0xBF58476D1CE4E5B9L), 13)
                    * 0x94D049BB133111EBL;
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        int iterations = args.length > 0
                ? Integer.parseInt(args[0]) : 3_000_000;

        if (iterations <= 0) {
            throw new IllegalArgumentException(
                    "iterations must be positive");
        }

        int processors =
                Runtime.getRuntime().availableProcessors();
        int taskCount = 8;
        int workers = Math.min(processors, taskCount);

        System.out.println("processors=" + processors);
        System.out.println("commonPoolParallelism="
                + ForkJoinPool.getCommonPoolParallelism());
        System.out.println("workers=" + workers);
        System.out.println("tasks=" + taskCount);

        var executor = Executors.newFixedThreadPool(workers);
        long started = System.nanoTime();
        long checksum = 0;

        try {
            List<Callable<Long>> jobs = new ArrayList<>();
            for (int task = 0; task < taskCount; task++) {
                final int taskId = task;
                jobs.add(() -> compute(taskId, iterations));
            }

            List<Future<Long>> results = executor.invokeAll(jobs);
            for (Future<Long> future : results) {
                checksum = checksum * 31 + future.get();
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(
                    30, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }

        long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);
        System.out.println("checksum="
                + Long.toUnsignedString(checksum));
        System.out.println("elapsedMs=" + elapsedMillis);
    }
}
```

### 5.1. Compile and Run

```bash
javac --release 17 CpuScenario.java
java CpuScenario 3000000
```

Output lines:

```text
processors=<JVM-reported CPU count>
commonPoolParallelism=<ForkJoinPool value>
workers=<chosen worker count>
tasks=8
checksum=15991552347922611062
elapsedMs=<measured elapsed time in milliseconds>
```

`<...>` placeholders in the output block above are **explanatory notation**, not literal stdout. With the exact source and `3000000` iterations, **`checksum` has the fixed value** shown above per Java `long` arithmetic; processor count, pool parallelism, and elapsed time depend on runtime and configuration. When changing iterations (e.g., to `30000000`), checksum changes as well.

### 5.2. Why Does Checksum Matter?

If scenario A (0.5 CPU) produces different output from scenario D (4 CPUs) for the same task IDs and iterations, that is a **logic/correctness bug**, unacceptable as a "performance tradeoff." The program collects `Future`s in input task order and folds the checksum with deterministic `long` arithmetic, making the result independent of worker execution order.

Do not measure performance while skipping correctness checks. Raising CPU should only alter speed/work scheduling; business output data must preserve its contract.

### 5.3. Limitations of This Illustrative Workload

- It is **CPU-bound**: primarily arithmetic computation, very little I/O.
- There are exactly eight tasks; once workers reach eight, the application cannot scale task parallelism further.
- Each task's work is independent; an application with lock contention or I/O dependencies scales differently.
- `elapsedMs` includes pool creation, scheduling, JIT/warmup, and completion overhead. **Do not treat a single `elapsedMs` printout as a scientific benchmark**.
- For real performance tests, increase iterations sufficiently, run warm-ups, repeat, keep JDK stable, and collect statistics; JMH suits microbenchmarks, while web apps need end-to-end load tests.

## 6. Quick Verification on a Dev Machine Without Docker Yet

HotSpot's `-XX:ActiveProcessorCount=N` option overrides the processor count used for certain VM/thread-pool choices. You can use it to **test application adaptability**, even on Windows/macOS, though **it does not restrict kernel CPU** like a cgroup quota.

Compile for Java 17+ as in section 5, then run:

```bash
java -XX:ActiveProcessorCount=1 CpuScenario 3000000
java -XX:ActiveProcessorCount=2 CpuScenario 3000000
java -XX:ActiveProcessorCount=4 CpuScenario 3000000
```

Test results on HotSpot JDK 24, with no system property overriding the common pool:

| ActiveProcessorCount | `processors` | `commonPoolParallelism` | `workers` | `tasks` |
| --- | ---: | ---: | ---: | ---: |
| 1 | 1 | 1 | 1 | 8 |
| 2 | 2 | 1 | 2 | 8 |
| 4 | 4 | 3 | 4 | 8 |

All three runs returned `checksum=15991552347922611062` for `iterations=3000000`. `elapsedMs` varies by machine and run, so **no standard number is listed**. `ForkJoinPool.getCommonPoolParallelism()` has its own rules and can be affected by `java.util.concurrent.ForkJoinPool.common.parallelism`; do not assume all executors automatically equal `availableProcessors()`.

**Valid conclusion:** when changing `ActiveProcessorCount`, the app sees a different CPU count and picks a different worker count. **Invalid conclusion:** the real machine or container was limited by Linux to 1, 2, or 4 CPUs; this flag does not enforce kernel throttling/affinity.

### 6.1. Why Is the Flag Only Part of the Test?

If you run `ActiveProcessorCount=1` on an idle host with 32 logical CPUs, the kernel can still let the JVM run across multiple CPUs per OS policy. Yet the demo code creates only one worker because it saw count=1. It may run slower because **the app reduced parallelism**, not because the kernel denied the process CPU time.

Conversely, `ActiveProcessorCount=8` under a 0.5 CPU cgroup quota may cause pools to spawn many workers, while the kernel still throttles total CPU budget. More workers sometimes **worsen** latency due to contention and scheduler overhead.

To measure real resource limits, run under cgroups/Docker/Kubernetes, not just the flag.

## 7. Packaging the Same JAR into a Docker Image

From the exact `CpuScenario.java` file, create **`Dockerfile`**:

```dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /work
COPY CpuScenario.java .
RUN javac --release 17 CpuScenario.java \
    && jar --create --file cpu-scenario.jar \
       --main-class CpuScenario CpuScenario.class

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /work/cpu-scenario.jar /app/cpu-scenario.jar
ENTRYPOINT ["java", "-Xms128m", "-Xmx256m",
            "-jar", "/app/cpu-scenario.jar"]
```

**Dockerfile note:** JSON-array `ENTRYPOINT` syntax must sit **on a single line** or use line-continuation/escaping per the Dockerfile parser. For direct copy-pasting, use the valid single line below instead of the two wrapped lines above:

```dockerfile
ENTRYPOINT ["java","-Xms128m","-Xmx256m","-jar","/app/cpu-scenario.jar"]
```

For a working Dockerfile when copied as a whole block, keep only the **single ENTRYPOINT line** at the end; the earlier snippet was formatted for readability. Or use the full copy-ready version below (recommended config):

```dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /work
COPY CpuScenario.java .
RUN javac --release 17 CpuScenario.java && \
    jar --create --file cpu-scenario.jar --main-class CpuScenario CpuScenario.class

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /work/cpu-scenario.jar /app/cpu-scenario.jar
ENTRYPOINT ["java","-Xms128m","-Xmx256m","-jar","/app/cpu-scenario.jar"]
```

**Meaning:** the build stage uses JDK 21 while compiling `--release 17`, and the runtime stage uses Java 21 (a modern Java). All four scenarios run **the same image built once**. Illustrative image tags can drift to newer patch builds over time; for strict benchmarks, pin the image digest and use that exact digest across all runs.

Build on a machine with Docker Engine supporting Linux containers:

```bash
docker build -t cpu-scenario:21 .
```

On Windows, Docker Desktop's Linux engine must be running, or use a Linux host/equivalent container engine. **Without a Docker daemon, `--cpus` cannot actually be enforced on a container**, even if the `docker` CLI is installed in the terminal.

## 8. Running the Same Image with 0.5, 1, 2, and 4 CPUs

Run from the same Linux host with sufficient resources; each command creates a fresh container using the same image and same iteration input. `--memory=512m` keeps the memory limit identical, while `-Xms128m`/`-Xmx256m` keep heap flags identical.

```bash
docker run --rm --cpus=0.5 --memory=512m cpu-scenario:21 30000000

docker run --rm --cpus=1 --memory=512m cpu-scenario:21 30000000

docker run --rm --cpus=2 --memory=512m cpu-scenario:21 30000000

docker run --rm --cpus=4 --memory=512m cpu-scenario:21 30000000
```

Each container runs **the same `CpuScenario` with 8 tasks and 30 million iterations per task**. CPU quota is the varied parameter. Use enough iterations for stable measurements on the real host; if it finishes too fast, raise iterations reasonably or measure multiple requests in a longer-lived service.

### 8.1. Reasonable Expectations Without Guessing Result Numbers

- With a 0.5 CPU quota, the JVM normally cannot report "0.5 processors" because `availableProcessors()` returns an **`int`**, at least 1. It may report 1 on an eligible HotSpot environment, **which does not mean the kernel's actual limit is 1 full CPU**.
- With 1, 2, and 4 CPUs, `availableProcessors()` **may** increase accordingly when host/affinity/JDK support it; do not promise exact numbers if cpuset is narrower or parent cgroups restrict it.
- `workers` will track `processors` up to a maximum of 8, per this article's code.
- `elapsedMs` of a CPU-bound workload usually improves when raising CPU budget with sufficient logical CPUs, though not necessarily linearly or monotonically in every single run.
- If the host has only 2 usable CPUs, raising quota to 4 CPUs **does not create 2 extra physical cores**.
- If scheduler/load/JIT/thermal throttling varies, a 4-CPU run could occasionally be slower than a 2-CPU run even with correct code. Repeated measurements and metric cross-checks are needed.

**Do not fabricate a sample `elapsedMs` table and present it as real results.** Computed outputs are known, whereas performance numbers must be collected on the specific Linux host/runtime.

### 8.2. Example of 0.5 Quota and Active Count 1

Suppose cgroup `cpu.max` is `50000 100000`: maximum average CPU time is about 0.5 CPU per period when the workload continuously exhausts the quota. `availableProcessors()` may return 1 as an integer; that does not "round the OS quota up to 1 real CPU." An application creating one worker can still be kernel-throttled half the time if that worker stays continuously CPU-bound.

This is why you must **measure throttling** alongside `availableProcessors()`.

## 9. Verifying Cgroups Are Enforcing the Real Quota

On Linux cgroup v2, common files include:

```text
/sys/fs/cgroup/cpu.max
/sys/fs/cgroup/cpu.stat
/sys/fs/cgroup/cpuset.cpus.effective
/sys/fs/cgroup/cpu.weight
```

A read-only way to inspect inside the container:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
```

**Applies directly only** when these cgroup v2 files exist and the path is exposed by the container runtime. On cgroup v1, CPU quota files may reside in `cpu.cfs_quota_us`/`cpu.cfs_period_us` with a different mount layout; do not treat `No such file` for `cpu.max` as proof of no limits.

### 9.1. Reading `cpu.max`

Illustrative example:

```text
50000 100000
```

Ratio `50000 / 100000 = 0.5` CPU average quota. Check cgroup hierarchy, cpuset, and host load; a 0.5 quota does not mean the process is scheduled on a fixed "half core."

If the result is `max 100000`, that cgroup **has no separate quota**, yet may still face ancestor or affinity constraints; never conclude unconditionally that all host CPUs are granted to the process.

### 9.2. Reading `cpu.stat` Before and After Workload

Meaningful fields:

| cgroup v2 field | Meaning |
| --- | --- |
| `usage_usec` | CPU time consumed, in microseconds; deltas can be computed |
| `nr_periods` | Number of accounting periods for the CFS bandwidth controller |
| `nr_throttled` | Number of periods throttled |
| `throttled_usec` | Throttling time reported by the kernel per cgroup/kernel semantics |
| `user_usec` and `system_usec` | CPU time in user/kernel mode |
| `nr_bursts` / `burst_usec` if present | Burst info per configuration/kernel |

To diagnose quota, capture `cpu.stat` **before** and **after** a long test and compare deltas; do not take cumulative counts accumulated over days and divide by a single request's duration. For example:

```text
delta_nr_throttled = after.nr_throttled - before.nr_throttled
delta_nr_periods   = after.nr_periods   - before.nr_periods

delta_throttled_usec = after.throttled_usec - before.throttled_usec
delta_usage_usec     = after.usage_usec     - before.usage_usec
```

If `delta_nr_periods > 0`, the ratio `delta_nr_throttled / delta_nr_periods` is the **ratio of accounting periods with throttling**, **not the percentage of CPU lost** or percentage of slow requests. Nor should `throttled_usec` be loosely interpreted as "exact CPU core-seconds the application lacked," because semantics/aggregation depend on controller/kernel.

Cgroup v2 supports nested hierarchies; some metrics may not reflect throttling from ancestors in the same way. Read the documentation for the running kernel version when deep analysis is needed.

### 9.3. Running the Test and Reading Counters from the Same Container

With `eclipse-temurin:21-jre` containing `/bin/sh`, you can use the following illustrative **cgroup v2** command to inspect the exact process/container:

```bash
docker run --rm --cpus=1 --memory=512m \
  --entrypoint /bin/sh cpu-scenario:21 \
  -c 'cat /sys/fs/cgroup/cpu.max; cat /sys/fs/cgroup/cpu.stat; \
      java -Xms128m -Xmx256m -jar /app/cpu-scenario.jar 30000000; \
      cat /sys/fs/cgroup/cpu.stat'
```

The `\` in the shell is line continuation; it can be written on one line if preferred. It prints quota, pre-test counters, runs Java, then prints post-test counters. **Do not run this exact command when the Linux host uses cgroup v1 and lacks `cpu.max`**; substitute the appropriate paths/metrics.

This is an **experimental procedure**; there is no fixed cgroup stdout because results are determined by the kernel and host conditions.

## 10. Observing How the JVM Auto-Detects Resources

On HotSpot/Linux containers, two useful diagnostic tools:

```bash
java -XshowSettings:system -version

java -Xlog:os+container=debug -version
```

- `-XshowSettings:system` displays system/container config when supported by the platform (documented for Linux); requires no separate Java application.
- `-Xlog:os+container=debug` prints info HotSpot logs when detecting cgroups/containers at the chosen log level; `trace` provides more logs.
- Run **inside the same container** with the test runtime/JDK to be representative. Running outside on the host does not prove HotSpot inside the container reads the same quota.
- If `-XX:ActiveProcessorCount=N` is present in production commands, record it in results because it overrides automatic CPU count.

Example inspecting the image directly:

```bash
docker run --rm --cpus=1 --memory=512m \
  --entrypoint java cpu-scenario:21 \
  -XshowSettings:system -version
```

This creates a new container with the same CPU limit; do not use data from a stopped Java process to measure quota of another running process.

### 10.1. If `availableProcessors()` Defies Intuition

Check in order:

1. JDK vendor/build and version; are there backports handling shares differently?
2. Is `-XX:ActiveProcessorCount`/`JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS` set?
3. Is `UseContainerSupport` enabled on a supported HotSpot/Linux platform?
4. Cgroup v1 or v2, and which path is the process using?
5. What are the actual quota, period, effective cpuset, and ancestor limits?
6. Is CPU affinity imposed by runtime, `taskset`, or Kubernetes CPU Manager policy?
7. How many online/usable logical CPUs does the host have?
8. Are you looking at output from the host JVM instead of the container JVM?
9. Did you start a **new JVM process** after changing CPU config?
10. Did container runtime/container image change between runs?

Do not infer from a single `availableProcessors()==1` that the kernel definitely configured 1 full CPU. It is an integer for VM ergonomics.

## 11. CPU Requests and Limits in Kubernetes

Example container with separate request and limit:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: java-cpu-study
spec:
  containers:
    - name: app
      image: cpu-scenario:21
      args: ["30000000"]
      resources:
        requests:
          cpu: "500m"
          memory: "256Mi"
        limits:
          cpu: "2"
          memory: "512Mi"
```

This is an **illustrative manifest for a cluster with the image available**, not a promise that every cluster can pull `cpu-scenario:21` from a registry. In real use, push the image to a cluster-accessible registry or configure image loading appropriately.

Explanation:

- `requests.cpu: "500m"` describes a 0.5-core CPU request for scheduling, **not** capping execution at 0.5 core maximum.
- `limits.cpu: "2"` describes a 2-core equivalent hard CPU limit, enforced by the Linux kernel via quota/throttling when needed.
- `requests.memory` and `limits.memory` are separate mechanisms, not the focus of this CPU test.
- You can omit `limits.cpu` to test a no-quota scenario, though watch out for admission policies/LimitRanges/namespace defaults injecting a limit.
- Identical Pod manifests do not ensure workloads land on identical nodes, CPU topologies, or host contention; accurate benchmarking requires pinning/recording the node and those variables.

### 11.1. Suitable Kubernetes Matrix

Test the same image with `limits.cpu` values of 500m, 1, 2, and 4, keeping `requests.cpu`/node selection/workload controlled per cluster policy. Do not run impossible configs: if a node has only 2 available CPUs and policy disallows limit 4, adjust the test.

To study requests separately, hold `limits.cpu` constant or omit limits intentionally, then vary `requests.cpu` under **contention** to observe weight effects. Do not combine changing request and limit into a single change and attribute all differences to quota.

Kubernetes uses cgroup CPU throttling for limits on Linux. Read cgroup metrics or telemetry like `container_cpu_cfs_throttled_periods_total`/`container_cpu_cfs_periods_total` if exposed by the platform, cross-checking with kernel counters. Specific Prometheus metric names depend on the collector/cAdvisor/monitoring stack; do not assume every cluster has every metric.

## 12. Separating JVM Ergonomics from Hard CPU Limits

A very useful supplementary experiment:

Keep the container at `--cpus=2` across all runs, changing only the JVM flag:

```bash
docker run --rm --cpus=2 --memory=512m \
  --entrypoint java cpu-scenario:21 \
  -XX:ActiveProcessorCount=1 -Xms128m -Xmx256m \
  -jar /app/cpu-scenario.jar 30000000

docker run --rm --cpus=2 --memory=512m \
  --entrypoint java cpu-scenario:21 \
  -XX:ActiveProcessorCount=2 -Xms128m -Xmx256m \
  -jar /app/cpu-scenario.jar 30000000

docker run --rm --cpus=2 --memory=512m \
  --entrypoint java cpu-scenario:21 \
  -XX:ActiveProcessorCount=4 -Xms128m -Xmx256m \
  -jar /app/cpu-scenario.jar 30000000
```

Across all three runs, **the kernel quota remains 2 CPUs**. The flag changes only the active processor count the JVM uses. Because the program picks `workers=min(processors,8)`, it will run with 1, 2, and 4 workers respectively.

If the 4-worker run is slower than the 2-worker run, do not blame the JVM for "failing to see 4 CPUs" — the experiment intentionally created **oversubscription** under a 2-CPU quota. If 4 workers happen to be faster than 2 workers in another situation, it does not mean the kernel raised the quota to 4 either. Measure CPU throttling and scheduling to understand why.

**Avoid setting `-XX:ActiveProcessorCount` as a way to "grant extra CPU" to a container limited to 0.5 core.** This flag does not alter cgroups.

## 13. Which Parts Are Affected by the JVM-Visible CPU Count?

Many HotSpot components and Java libraries use processor count as input:

- Thread pools of some garbage collectors and GC ergonomics choices.
- Certain thread pools or background VM activities.
- Default parallelism of `ForkJoinPool.commonPool()`.
- `Executors.newWorkStealingPool()` and certain utilities using CPU count.
- Frameworks that measure `Runtime.getRuntime().availableProcessors()` to size executors, workers, or event loops.
- Application self-sizing pools like `CpuScenario`.

**Not all pools change with the same formula**, and not every framework re-reads processor count continuously. For example, `Executors.newFixedThreadPool(32)` remains configured to 32 threads for that pool unless framework code re-selects a value.

### 13.1. Common ForkJoinPool Does Not Always Equal Processors

Flag test example on JDK 24:

```text
ActiveProcessorCount=1  -> commonPoolParallelism=1
ActiveProcessorCount=2  -> commonPoolParallelism=1
ActiveProcessorCount=4  -> commonPoolParallelism=3
```

This is default behavior in the test environment, not a universal formula across all JDKs/configs. System properties, init order, and custom factories can alter parallelism.

**Avoid** writing assertions like "CPU=2 means commonPool must have exactly 2 threads and the app must run twice as fast."

### 13.2. GC Threads and JIT Are Also Part of the Cost

A JVM with many processors may select more GC workers or compiler threads per ergonomics. When quota is very small, too many background threads and application workers can compete for the CPU budget. For analysis, record GC version/options and observable thread counts, without tweaking all GC flags simultaneously if you only want to test CPU impact.

### 13.3. Virtual Threads Still Use Real CPU

On Java 21+, virtual threads help handle many blocking tasks with lower thread overhead, **without creating extra CPU**. CPU-bound virtual threads still compete for the CPU budget of carrier threads/OS; a 1-CPU quota does not become 1000 CPUs just because the application has 1000 virtual threads.

To test a web service using virtual threads, record carrier scheduler, blocking behavior, task mix, and throughput; do not use virtual thread count as a proxy for core count.

## 14. What to Measure in Each Scenario?

### 14.1. Metrics Table

| Group | Metric | Why it is needed |
| --- | --- | --- |
| Configuration | CPU quota, period, cpuset, request/weight, host CPUs | Know the actual allocation |
| JVM | JDK version, `availableProcessors`, `ActiveProcessorCount`, GC | Know what the JVM sees and chooses |
| Workload | Tasks, iterations, checksum, input | Ensure identical problem |
| Speed | Elapsed wall time, throughput | Know time to complete the same work |
| Latency | p50/p95/p99 latency when running a request service | Detect tail latency spikes from throttling/scheduling |
| CPU | `usage_usec` delta, process CPU time, % CPU | Distinguish busy from idle |
| Throttling | `nr_throttled`/`nr_periods`/`throttled_usec` deltas | Know if quota is cutting CPU progress |
| JVM runtime | GC pauses/count, heap, GC/JIT CPU | Avoid blaming app workers for all latency |
| Host machine | CPU saturation, load average, parent cgroup | Detect noisy neighbors |
| Correctness | Exit code, checksum, errors/timeouts | Performance must never trade off correctness |

### 14.2. Wall Time Differs from CPU Time

- **Wall time:** actual elapsed time from start to finish. Includes running, scheduler wait, throttling, lock wait, I/O, and GC pauses.
- **CPU time:** total CPU time accounted to threads/processes while actually consuming CPU. Multiple threads running in parallel can make total CPU time **greater than wall time**.
- **CPU utilization:** must define the denominator: quota, one core, total host, or usable CPU share. Do not report a value like `CPU%=200` without stating the baseline.

If a CPU-bound job runs under a 0.5 CPU quota and throttles frequently, wall time can be high even though app code does no extra work. That is a quota effect, not necessarily an algorithm bug.

### 14.3. Measuring Throughput/Latency for a Real Service

`CpuScenario`'s batch workload prints `elapsedMs`, whereas a web service has queues and multiple requests. In that case, keep **request mix, payload, and concurrency** steady, use an external load generator on a separate container/host as appropriate, and collect:

- Completed requests per second (throughput).
- p50, p95, p99 latency and error rate.
- Queue wait time, thread pool utilization, and pool saturation.
- GC pauses and CPU throttling.
- Correctness results and timeout behavior.

A service might maintain steady throughput while p99 degrades at 0.5 CPU because quota throttling introduces periodic stalls. Looking only at average latency misses this.

## 15. Designing Reproducible Benchmarks

### 15.1. Run Multiple Times, Warm Up Before Measuring

Java workloads are affected by JIT, class loading, CPU frequency scaling, filesystem caching, and other processes. A sensible procedure:

1. Pin one JDK/container image digest.
2. Build the JAR **once**.
3. Verify CPU count and cgroup before running.
4. Run warm-up so JIT stabilizes within reasonable bounds.
5. Run 5–10 measured trials per CPU limit (or enough for desired confidence).
6. Use identical input, identical heap/GC flags, and identical launch command.
7. Interleave scenario order, e.g., 1–2–4–0.5 then 4–0.5–2–1; avoid results skewed by host thermal buildup.
8. Collect median and p95 of elapsed/latency instead of a single run.
9. Record cgroup throttling deltas over the exact measurement window.
10. Compare across the same release/JDK and report details if outliers occur.

**You do not** need a completely OS-idle benchmark machine to start learning, yet drawing serious conclusions requires managing and reporting noise sources.

### 15.2. Do Not Mix Startup Benchmarks with Steady-State Benchmarks

If each `docker run` executes a very short job and exits, elapsed time may include startup/JIT variations unlike a warmed service. Decide the objective:

- **Startup test:** measure time from process start to "ready."
- **Batch latency:** measure time to execute a fixed batch.
- **Steady throughput:** run the service long enough past the warm-up phase.
- **Tail latency:** send many requests at constant load and measure p99.

Do not use one single number to answer all four objectives.

### 15.3. Job Duration Must Be Long Enough

If `elapsedMs` is only a few milliseconds, differences between CPU=1 and CPU=4 can be masked by JIT, thread creation, and measurement resolution. Increase iterations to `30000000` or use a longer load test. However, do not pick loops so huge that CI times out or shared hosts remain saturated for too long.

### 15.4. Controlling Input and Correctness

When increasing iterations, checksum changes; verify that for **identical iterations**, all scenarios return the **same checksum**. For web services, check record/response counts and error rate. Never discard timed-out requests from latency samples and report throughput as if every request succeeded.

## 16. Analyzing Common Results

### 16.1. 0.5 CPU Yet `processors=1`

**This can be normal.** The API returns an integer, while quota is fractional. One worker can run continuously until the cgroup exhausts its period quota and gets throttled. Read `cpu.max` and `cpu.stat` to confirm the real allocation.

### 16.2. 2 CPUs Yet Results Match 1 CPU

Possible causes:

- Workload has only a sequential execution path (Amdahl's law).
- Lock contention/queue serialization.
- Host or ancestor cgroup is saturated.
- Cpuset permits only one CPU.
- JDK did not see the new quota or `ActiveProcessorCount=1`.
- Job is too short, dominated by JIT startup.
- Memory bandwidth, cache, or thermal limits.
- Fixed framework pool did not grow workers.

Do not rush to conclude HotSpot container detection is broken.

### 16.3. 4 CPUs Slower Than 2 CPUs

Can be due to oversubscription, cache/memory contention, JIT/GC overhead, host contention, frequency/NUMA, or measurement noise. Inspect `workers`/pool size, CPU throttling, CPU usage, and GC logs; run more trials. **More allocated CPU does not guarantee monotonic speedup on every single run.**

### 16.4. CPU Request Changed Yet `availableProcessors` Didn't

On modern JDKs, CPU shares/weights are not treated as hard CPU counts by default. This may be **working as designed**, not a bug. Read `JDK-8281181` and release notes for the exact vendor/build.

### 16.5. `ActiveProcessorCount=4` Yet Container Has Only 1 CPU Quota

The flag overrides the JVM's number; it **does not** modify the kernel quota. The app may spawn four workers and still be limited in total CPU time. If latency worsens, it may be due to multiple workers contending for quota/scheduling.

### 16.6. Seeing `cpu.max = max 100000` Yet Service Remains Slow

A cgroup without its own quota can still face ancestor restrictions, cpuset, affinity, host contention, thread pool starvation, or I/O bottlenecks. Inspect hierarchy and host metrics instead of concluding "no CPU bottleneck" from a single file.

### 16.7. Low Throttling Yet High Latency

There may be locks, GC, disk/network I/O, JVM warm-up, noisy neighbors, or queueing. CPU throttling is **one** potential cause, not the answer to every performance problem.

### 16.8. High Throttling Yet Application Remains Correct

CPU quota usually slows progress rather than altering computation semantics. If checksums/responses are right, it is a capacity/SLO issue. If timeouts, cancellations, or queue overflows occur when CPU is scarce, business errors due to time bounds can appear; test timeout/error paths too.

## 17. CPU-Bound Differs from I/O-Bound: Do Not Overgeneralize Results

### 17.1. CPU-Bound Workloads

Each task continuously has computational work, so having many independent tasks and efficient workers generally benefits from a larger CPU budget until hitting parallelism limits, memory/cache, or other bottlenecks.

### 17.2. I/O-Bound Workloads

Applications waiting on databases/networks can benefit from concurrency larger than the processor count because requests spend most of their time waiting on I/O. `newFixedThreadPool(availableProcessors())` is not automatically optimal. Virtual threads/async I/O also alter the concurrency model; CPU quota still constrains the remaining computation.

### 17.3. Mixed-Load Applications

A service combines HTTP, JSON serialization, caching, encryption, SQL clients, GC, and background jobs. Changing CPU limits affects each component differently. **Do not use a simple CPU-bound microbenchmark and promise entire application throughput will scale identically.** Demos teach mechanics; performance decisions require representative workloads.

## 18. CI and Automated Testing

### 18.1. Stable Functional Tests on Any Runner

Recommended assertions:

- Java process starts cleanly on the declared JDK.
- `availableProcessors() >= 1`.
- `workers >= 1` and `workers <= tasks`.
- `checksum` for identical iterations is invariant.
- Exit code is 0 with no exceptions.
- With `-XX:ActiveProcessorCount=1` on compatible HotSpot, app reports 1 processor.
- With `-XX:ActiveProcessorCount=2` on compatible HotSpot, app reports 2 processors.

Assertions that **should not be hardcoded** for arbitrary CI runners:

- "0.5 CPU always reports processors=1 on every vendor/kernel."
- "4 CPUs always run at least 3.5x faster than 1 CPU."
- "Elapsed time is always under 100 ms."
- "CPU share request 500m always equals a 0.5 CPU limit."
- "Zero kernel throttling on every 2-CPU scenario."
- "Common pool always equals processors."

### 18.2. Conditional Cgroup Integration Tests

If the CI runner allows Linux Docker Engine and cgroup CPU quotas:

1. Build one image digest.
2. Run test containers `--cpus=0.5` and `--cpus=2` with identical input.
3. Read actual `cpu.max`/metrics to confirm quota enforcement.
4. Compare application checksum/output.
5. Collect pre/post `cpu.stat` and elapsed time.
6. Allow designed performance tolerance instead of hardcoding speedup factors.
7. If Docker/cgroups are unavailable, **report skipped with a reason**, rather than silently faking quota with `ActiveProcessorCount` and claiming the integration test ran.

This is especially important on Windows or macOS: Docker Desktop's Linux engine must be running, and the actual cgroup limit is enforced inside the Linux VM/container, not in the native Windows JVM.

## 19. How to Report Benchmark Results

When writing a report, record for each scenario:

- Timestamp and JAR/image name/commit/digest.
- JDK vendor, full version, VM options, GC.
- Kernel/Linux/container runtime/cgroup version.
- `--cpus` or Kubernetes CPU limits/requests.
- **Actually measured** quota and cpuset; parent limits if any.
- `Runtime.availableProcessors` and actual worker count.
- Input tasks/iterations, checksum/correctness.
- Median and dispersion of elapsed/throughput/latency.
- `cpu.stat` throttling deltas and CPU usage.
- Run count, warm-up policy, and host contention.

Sample conclusion accurate in **logic** without inventing fake metrics:

> When raising CPU quota on the same host and workload, the application can increase throughput if CPU-bound work is sufficiently parallel. At low quotas, inspect `cpu.stat` to detect throttling. `availableProcessors()` helps explain default pool sizes, but does not replace kernel metrics and measured performance.

Never write "reduced latency by 70%" from a single unvalidated local machine run.

## 20. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`availableProcessors()` is always the host's physical CPU count." | It reflects active processor count per OS/JVM/container/override |
| "A 0.5 CPU quota must print `0.5`." | The method returns `int`, not directly representing fractional CPUs |
| "`--cpus=2` means execution is allowed only on CPUs 0 and 1." | Quota is CPU time; affinity/cpuset is a separate mechanism |
| "`--cpuset-cpus=0-1` also caps quota to 1 CPU." | Cpuset and quota are independent |
| "CPU request 500m is a 0.5 CPU hard cap." | Request differs from limit; under contention it typically uses weight |
| "JDK 19 still converts CPU shares to active count by default like Java 10." | JDK-8281181 changed this behavior; also backported to some JDK 17 |
| "`-XX:ActiveProcessorCount=4` grants extra physical CPUs." | Only overrides the CPU count used by the VM; does not change cgroups |
| "`-XX:-UseContainerSupport` is a production optimization." | Disables container awareness, easily skewing ergonomics |
| "Same code with a changed JDK version is still identical test conditions." | Version/JIT/GC/ergonomics are influencing variables |
| "CommonPool always has N threads if processors=N." | Parallelism has its own rules, properties, and runtime behavior |
| "A CPU-bound task scales forever when adding N cores." | Bounded by task count, Amdahl's law, locks/cache/memory |
| "4 CPUs are always faster than 2 CPUs on every run." | No guarantee due to noise/bottlenecks |
| "CPU throttling occurs only when `availableProcessors` drops." | Throttling is caused by kernel quota, not the count field |
| "`cpu.stat.nr_throttled` is the slow request count." | It counts throttled periods, not request count |
| "Summing `throttled_usec` is exact lost CPU core-seconds." | Kernel/accounting semantics must be read per version |
| "Reading `/sys/fs/cgroup/cpu.max` works on all Linux systems." | Only when cgroup v2 exposes that path; v1 differs |
| "`cpu.max=max` proves the host does not restrict CPU." | Ancestor limits, cpuset, affinity, or contention may exist |
| "Installed Docker CLI means Docker Engine is working." | Daemon/container engine must be running with permissions |
| "A few-millisecond benchmark suffices to pick a CPU limit." | Needs warm-up/repeated tests and representative workloads |
| "CPU rises, checksum changes is fine because it ran in parallel." | Correctness must remain consistent for identical input |
| "Virtual threads create free CPU time." | Virtual threads do not bypass kernel CPU quotas |
| "High CPU metrics mean every request is fast." | Queueing, throttling, locks, and bad p99 can occur |
| "Only JVM CPU count logs are needed, not kernel metrics." | Both JVM view and cgroup quota/throttling must be inspected |
| "`-XshowSettings:system` has identical output on every OS." | Feature/format depends on platform/JDK; primarily Linux |
| "An old deprecated CPU-share flag must be re-enabled for Java 10 accuracy." | Special Note requires modern practices; do not restore legacy behavior |

## 21. Exercises with Solutions

### Exercise 1 — Two Layers of Information

A container has a 0.5 CPU quota yet `Runtime.getRuntime().availableProcessors()` returns 1. Is there a contradiction?

**Answer:** no. Quota is CPU time per period, whereas `availableProcessors` is an integer for VM ergonomics. A CPU-bound thread can still be kernel-throttled.

### Exercise 2 — Running the Same App

You simultaneously change CPU quota from 1 to 4 and JDK from 17 to 21. Can you assert the throughput change came solely from CPU?

**Answer:** no. JDK/JIT/GC/container detection also changed. Keep JDK/image constant when isolating CPU; to compare two JDKs, run a separate two-variable matrix.

### Exercise 3 — Request or Limit?

Kubernetes `requests.cpu=500m`, no `limits.cpu`. Is the application hard-capped at exactly 0.5 CPU?

**Answer:** not necessarily. Request serves scheduling/relative allocation, and it can use more CPU when the node is idle. Inspect real cgroup quotas and admission policies.

### Exercise 4 — JVM Override

The application runs under `--cpus=1` with `-XX:ActiveProcessorCount=8` added. Does the kernel grant 8 CPUs to the container?

**Answer:** no. The JVM reports CPU count 8 for ergonomic decisions, while quota remains 1 CPU. It may oversubscribe threads and increase throttling/overhead.

### Exercise 5 — Identical Input, Checksum

`CpuScenario 3000000` runs with 1 and 4 processors; should checksum differ?

**Answer:** no. With the same algorithm/task IDs/input, checksum must be `15991552347922611062`. Changing processor count only changes concurrency/duration, not the result.

### Exercise 6 — Task Count and Scaling Limit

`CpuScenario` has eight tasks and is allocated 32 CPUs. Will it use 32 workers?

**Answer:** no. Code picks `workers=min(processors,8)`, so at most eight workers. Furthermore, if tasks lack true parallelism, throughput is further limited.

### Exercise 7 — Interpreting `cpu.max`

Cgroup v2 has `cpu.max=150000 100000`. What quota level does that equal?

**Answer:** about 1.5 CPU average quota per period. This does not specify 1.5 physical cores; `availableProcessors()` returns an integer per JVM logic.

### Exercise 8 — Cpuset

A container is pinned to two CPUs yet has a four-CPU quota. Can it definitely utilize four CPUs for parallel computation?

**Answer:** no. Cpuset allows running only on two logical CPUs, so execution placement still restricts concurrent execution despite a higher quota.

### Exercise 9 — CPU Shares in Modern JDKs

JDK 10 docs say shares can affect processor count, yet JDK 21 doesn't change `availableProcessors` when only request changes. Is the JVM buggy?

**Answer:** cannot conclude that. JDK-8281181 changed the default for CPU shares in JDK 19 and was backported to some JDK 17 builds. Check exact version/flags.

### Exercise 10 — Cgroup Throttling

`nr_throttled` rises during a batch. Can you say that is the number of throttled requests?

**Answer:** no. It counts periods where throttling occurred, not request count. Take deltas over a window and cross-check latency/throughput.

### Exercise 11 — Measured Duration

Three CPU=2 runs have `elapsedMs` of 200, 180, 190; CPU=4 has 185, 210, 170. Is 4 CPUs definitely always faster than 2 CPUs?

**Answer:** no. The illustrative numbers overlap, reflecting noise. Warm-up, multiple runs, and proper statistics are needed; do not draw conclusions from the single lowest number.

### Exercise 12 — Executor Sizing

Does `Executors.newFixedThreadPool(16)` automatically shrink to 2 when container quota is 2 CPUs?

**Answer:** no. This is a fixed-size pool of 16 threads per the developer's parameter. JVM active CPU may affect other ergonomics, not automatically override explicit pools.

### Exercise 13 — Low Throttling Yet High p99

If throttling is low while p99 latency is high, what else could it be?

**Answer:** I/O, DB, locks, queueing, GC, class loading, JIT, host contention, or unrepresentative workloads. Inspect matching metrics rather than blaming everything on CPU.

### Exercise 14 — Cgroup v1/v2

A container lacks `/sys/fs/cgroup/cpu.max`. Is CPU definitely unlimited?

**Answer:** no. It may use cgroup v1, another path, or a custom mount namespace. Verify cgroup/runtime configs appropriately.

### Exercise 15 — Docker Engine

A machine has `docker --version` yet `docker run` fails because no daemon is running. Can you report "tested Linux CPU quota levels"?

**Answer:** no. You can test Java ergonomics via `ActiveProcessorCount` and provide the Docker procedure for a host with an engine; report integration PASS only when containers actually ran and quotas were read.

### Exercise 16 — Virtual Threads

Does creating 10,000 CPU-bound virtual threads under a 1 CPU quota scale up to 10,000 concurrent CPU times?

**Answer:** no. Virtual threads change concurrency/thread overhead, not kernel-managed hard quotas.

### Exercise 17 — Measuring Batch Throughput

A batch has the same eight tasks and one checksum. At CPU=4, the job finishes faster than at CPU=1 across multiple runs; what is a reasonable conclusion?

**Answer:** the workload can leverage additional CPU budget/parallelism under the controlled test conditions. Do not extrapolate linearly forever or apply the speedup factor to other web/I/O services.

### Exercise 18 — Choosing CI Conditions

CI runs on a shared host with CPU noise. Should you assert `elapsedMs<100` to test correctness?

**Answer:** no. Assert input/output/checksum/exit code; separate performance benchmarks with statistical thresholds and controlled environments.

## 22. Checklist Before Deploying/Evaluating CPU Limits

1. **Am I changing quota, cpuset, or shares/requests?**
2. Did I record cgroup v1/v2 and Linux/kernel/container runtime?
3. Did I run the exact same app/JAR/image digest across all CPU scenarios?
4. Did I keep JDK vendor/build and GC flags identical?
5. Did I keep heap/memory limits, input, concurrency, and task mix steady?
6. Did I check actual `availableProcessors` of each JVM?
7. Do I know whether `ActiveProcessorCount` is overridden?
8. Did I verify real quota via `cpu.max` or cgroup v1 equivalent?
9. Did I check effective cpuset/affinity and ancestor quotas?
10. Did I distinguish CPU requests from hard limits?
11. Did I avoid using legacy CPU shares behavior as a modern default?
12. Did I record worker counts of the app and GC/ForkJoin pools when needed?
13. Did I verify checksum/correctness across every scenario?
14. Did I run enough iterations to measure real CPU work?
15. Did I warm up and run multiple trials, not just one run?
16. Did I report median/dispersion instead of concluding from an outlier?
17. Did I measure throttling deltas over the exact run window?
18. Do I understand `nr_throttled` is not slow request count?
19. Did I measure p95/p99 latency if the artifact is a service?
20. Did I compare CPU time with wall time using clear definitions?
21. Did I check host contention, core frequency, NUMA, and cpuset?
22. Did I distinguish CPU-bound from I/O-bound workloads?
23. Did I check GC/JIT/queues/locks when performance failed to scale as expected?
24. Did I avoid deriving thread counts from CPU counts via arbitrary formulas?
25. Did I keep modern CPU flags instead of restoring deprecated options?
26. Did I diagnose using `-XshowSettings:system`/`-Xlog:os+container` on the right platform?
27. Did I test real kernel quotas on Linux rather than confusing them with JVM flags?
28. Did I avoid hardcoding tight wall-time assertions on shared CI?
29. Do I know how to handle containers without Docker daemon/cgroup access?
30. Did I save benchmark data and release/commit/environment info for future comparison?

## 23. Summary

**Testing the same application under different CPU allocations** must examine three layers simultaneously:

1. **Kernel/container:** CPU quota, cpuset, shares/weight, and actual throttling.
2. **JVM/application:** `Runtime.getRuntime().availableProcessors()`, `-XX:ActiveProcessorCount`, and worker pool sizing.
3. **Execution results:** correctness, elapsed/throughput/latency, GC/JIT, and CPU-throttling metrics.

Java 10 expanded HotSpot's container CPU awareness. On modern JDKs, do not fall back to treating CPU shares as a hard CPU count by default; changes from JDK-8281181 and backports are why you must verify the actual runtime. **`ActiveProcessorCount` only changes JVM CPU calculations, not kernel CPU limits**.

Use one JAR, one JDK, and the same workload to compare 0.5/1/2/4 CPUs, verify checksum before discussing speed, and collect `cpu.max`/`cpu.stat` when running in Linux containers. Without a Linux container engine, report only local JVM flag test results, never calling them real quota results. Avoid using a single `elapsedMs` reading, worker count, or `availableProcessors` value to infer full CPU behavior. Trustworthy evidence comes from **controlled experiments, repeated measurements, and metrics at both the JVM and kernel levels**.

### Official References Still Applicable

- [Oracle JDK 10 release notes — Java Improvements for Docker Containers (JDK-8146115)](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html)
- [Oracle Java 17 — The java Command, ActiveProcessorCount, UseContainerSupport](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [Oracle Java 21 — The java Command, -XshowSettings:system, OS+container logs](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html)
- [Oracle JDK 19 release notes — CPU Shares Ignored When Computing Active Processor Count (JDK-8281181)](https://www.oracle.com/java/technologies/javase/19-relnote-issues.html)
- [Oracle JDK 17.0.4 release notes — CPU Shares Ignored / backport](https://www.oracle.com/java/technologies/javase/17-0-4-relnotes.html)
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Linux kernel — cgroup v2 CPU controller: cpu.max, cpu.stat, cpu.weight](https://cdn.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html)
- [Docker — Resource constraints on containers](https://docs.docker.com/engine/containers/resource_constraints/)
- [Java SE 17 — Runtime.availableProcessors](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html)
- [Java SE 17 — ForkJoinPool](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
