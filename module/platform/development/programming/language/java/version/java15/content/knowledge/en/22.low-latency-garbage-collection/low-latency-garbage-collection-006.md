# Impact of Container Memory and CPU Limits on Low-Latency GC (Java 15+)

## 1. Real-World Problem

A Java service running **ZGC** or **Shenandoah** to minimize **stop-the-world (STW)** pauses can still suffer **high p99/p99.9 latency** once deployed in Docker or Kubernetes. The culprit may not be GC pause duration: the container's CPU may be **throttled**, concurrent collection cycles may not get enough CPU, memory limits may be too tight, the OS may have to allocate/reclaim memory pages, or the entire process may be **OOM-killed**.

This lesson belongs to the **Low-latency GC** group of the **Java 15** module. Two relevant milestones are **JEP 377** (ZGC becoming a production feature in Java 15) and **JEP 379** (Shenandoah becoming a production feature). APIs and tuning controls for **heap**, **container awareness**, **GC logging**, and **CPU quotas** still apply on modern JDKs. However, GC implementations have evolved: on **JDK 24+**, **ZGC exists only in its generational variant**; do not use legacy non-generational ZGC selection flags in new deployment guides.

**Questions this lesson answers:**

1. How does a container RAM limit differ from `-Xmx`, and why can a container be killed even when the heap is not full?
2. How do CPU quotas and throttling affect **concurrent GC** and end-to-end latency?
3. How should G1, ZGC, and Shenandoah be chosen and configured in resource-constrained environments?
4. What should you measure to distinguish **GC pauses**, **allocation stalls**, **CPU throttling**, and **OOMKilled**?
5. How can you verify JVM parameters with a runnable Java 17+ program?

Examples showing numbers like `512Mi` or `2 CPU` are **illustrative configurations**, not default values suited for every application. Always measure under real loads and real containers.

## 2. Three Resource Limit Layers That Must Not Be Confused

### 2.1. Container Limits vs Java Heap Limits

On Linux, Docker/Kubernetes typically use **cgroups** to limit CPU and memory. These are limits on the **process/container**, not just the heap managed by Java GC.

| Control Layer | Configuration Example | What Does It Cover or Affect? |
| --- | --- | --- |
| **Container memory limit** | Docker `--memory=512m`; Kubernetes `limits.memory: 512Mi` | cgroup memory resource cap; can cause the kernel to kill the process if exceeded. Accounting depends on process memory and cgroup accounting, not just the Java heap. |
| **Java maximum heap** | `-Xmx192m` or configured via `-XX:MaxRAMPercentage` | Ceiling for the heap holding Java objects; **not** a ceiling on total JVM RSS/native memory. |
| **Java initial/minimum heap** | `-Xms64m` | Initial/minimum heap size used by GC; affects startup, footprint, and heap expansion depending on the collector. |
| **Container CPU limit** | Docker `--cpus=2`; Kubernetes `limits.cpu: "2"` | CPU time usable per period; when quota is exhausted, the kernel can **throttle** both application and GC threads. |
| **CPU request** | Kubernetes `requests.cpu: "1"` | Primarily guides scheduling and CPU share under contention; **not** a hard CPU cap like `limits.cpu`. |
| **JVM active processor count** | `-XX:ActiveProcessorCount=2` | CPU count HotSpot uses for ergonomic calculations such as GC thread pool sizes and `ForkJoinPool`. It **does not create or enforce a kernel CPU cap**. |

**Distinguish two kinds of memory failure:**

- **`java.lang.OutOfMemoryError: Java heap space`:** Java cannot allocate an object in the heap under JVM limits/conditions. This is a **JVM-reported error**; it does not necessarily cause an immediate kernel container kill.
- **Container OOMKilled:** the kernel/container runtime terminates the process because memory pressure exceeded the cgroup limit. In this case there may be **no Java stack trace**, and Java has no chance to throw `OutOfMemoryError` or run shutdown hooks.

Do not conclude "there is no `OutOfMemoryError`, so it isn't a memory issue." Check **container status/exit reason**, cgroups, and RSS/working-set charts alongside heap metrics.

### 2.2. Total Actual Memory Usage Is More Than Heap

A JVM also needs:

- **Metaspace** for class metadata;
- **Code cache** for the JIT compiler;
- **Thread stacks** (high thread counts raise footprint);
- **DirectByteBuffer**, NIO, and native allocations;
- JNI/native library allocations, internal GC/JVM structures, symbol tables, and buffers;
- memory-mapped regions, page cache, or other accounting depending on how kernel/cgroups charge memory.

Hence, with `memory limit = 512Mi` and `-Xmx=512m`, the container **very easily runs out of budget** for everything else. Never set `-Xmx` equal to the full memory limit and treat it as safe.

An illustrative starting budget:

~~~text
Container memory limit:        768 MiB
Java maximum heap (-Xmx):      384 MiB
Remaining margin on paper:     384 MiB
Used for: metaspace, native/direct memory,
          thread stacks, JIT/code cache,
          GC structures, page cache, and safety margin
~~~

The remaining `384 MiB` **is not a pre-reserved pool** or an automatic per-component cap. Applications with large direct buffers, hundreds of threads, or heavy native loads may need a lower heap share. Conversely, pure-heap workloads with minimal native memory may safely use a higher heap ratio after measurement.

**Important for low-latency GC:** ZGC performs work **concurrently** with the application and requires **heap headroom** so the application can keep allocating while GC collects. A heap barely large enough for the live set without room for the ongoing allocation rate can trigger **allocation stalls**, rising latency, or near-OOM pressure. Inspect **live set, allocation rate, peak demand, and GC CPU** together.

## 3. CPU Quotas Can Wreck p99 Even with Short GC Pauses

### 3.1. CPU Throttling Is Not GC Stop-the-World

For example, a container has `cpu limit = 1`, yet concurrent workload demands include:

- request-handling threads;
- JIT compiler threads;
- GC threads performing concurrent marking/relocation;
- system, logging, and networking threads.

If aggregate CPU demand exceeds the **CPU quota**, Linux can **throttle** all of these threads for an interval. Even when GC logs a tiny STW pause, a request may wait for CPU before or after the pause and stretch to tens or hundreds of milliseconds.

**Measure two distinct latency groups:**

| Measurement Group | Metric Example | What Does It Answer? |
| --- | --- | --- |
| **GC pause** | Pause durations in `-Xlog:gc*`, JFR GC pause events | How long did the JVM pause application threads for a GC phase? |
| **Application latency** | p50, p95, **p99**, p99.9 HTTP/RPC/job completion | How long did users actually wait? |
| **CPU throttling** | cgroup `cpu.stat` (`nr_throttled`, `throttled_usec`) or container metrics | How often and how long was the process blocked by CPU quota? |
| **GC concurrency / allocation stalls** | GC logs/JFR, concurrent cycle duration, allocation stall events | Did GC keep up while the application kept allocating? |
| **Memory pressure** | Heap used/committed, RSS, cgroup `memory.current`, OOM events | Is there a shortage of heap headroom or container memory headroom? |

High `p99` does not equal high GC pause p99. It can also stem from CPU throttling, lock contention, thread pool starvation, I/O, scheduling, networking, or non-GC safepoints.

### 3.2. Why Does Concurrent GC Still Need CPU?

Low-latency GC is not "CPU-free". ZGC and Shenandoah, for example, execute substantial **concurrent** work, meaning collector threads compete for CPU with request-handling threads. When the CPU quota is too tight:

1. GC runs slower due to lack of CPU time.
2. The application keeps creating objects and adding garbage.
3. Free heap headroom shrinks before GC reclaims enough.
4. **Allocation stalls**, throughput drops, or heap pressure can appear.
5. Requests suffer higher tail latency even though STW pause count and duration remain small.

**Do not blindly increase `ConcGCThreads`** when container CPU is quota-throttled: adding concurrent GC threads takes CPU away from the application without raising the cgroup CPU quota. Measure real CPU, throttling, heap headroom, and allocation rate first. Modern GCs auto-tune many ergonomic settings; override only when profiling demonstrates a need.

### 3.3. CPU Quota and ActiveProcessorCount Are Not the Same

~~~bash
java -XX:ActiveProcessorCount=2 -version
~~~

This flag **tells the JVM** to assume two CPUs for ergonomic sizing, yet **does not** restrict the application to two OS CPUs. Only container/cgroup/cpuset/scheduler settings enforce real quotas/affinity.

On Linux with container awareness, HotSpot detects relevant CPU/memory limits from cgroups to size the heap and effective CPU count. `-XX:+UseContainerSupport` is typically **enabled by default**; do not disable it with `-XX:-UseContainerSupport` as an "optimization" if the app relies on container limits.

If a workload needs a JVM CPU count chosen separately from how CPU quota is calculated, you can configure `-XX:ActiveProcessorCount=N`; however, verify thread counts and performance rather than assuming this value acts as a kernel cap.

## 4. Choosing a GC Under CPU/Memory Constraints

The three relevant collectors have **different trade-offs**, and all must be verified against the **actual JDK/vendor/build**.

| GC | Select With | Strengths | What to Evaluate in Containers |
| --- | --- | --- | --- |
| **G1** | `-XX:+UseG1GC` (often the HotSpot server default) | Balances throughput and pause times; tracks pause targets with heuristics. | STW pauses are not eliminated; small heaps/low CPU can make targets hard to meet. |
| **ZGC** | `-XX:+UseZGC` | Prioritizes **very low pause times** via mostly concurrent GC. | Requires heap headroom and CPU for concurrent cycles; container CPU quotas can trigger allocation stalls and high p99. |
| **Shenandoah** | `-XX:+UseShenandoahGC` if supported by JDK build | Concurrent marking/evacuation, aiming to reduce pauses. | Availability varies by JDK distribution; measure native/heap footprint, concurrent CPU, and actual gains. |

**Version milestones to remember:**

- Java 15: ZGC (**JEP 377**) and Shenandoah (**JEP 379**) became production-ready in supporting configurations.
- JDK 24+: ZGC is **generational-only**; older flags selecting between generational/non-generational ZGC were removed. Use `-XX:+UseZGC` alone on current JDKs; do not place obsolete configurations into new manifests.
- G1 remains a strong baseline worth testing instead of assuming a collector labeled "low latency" is always faster under any CPU/RAM constraint.
- Some JDK distributions/builds do not bundle Shenandoah. If `-XX:+UseShenandoahGC` is unavailable, that is a **runtime characteristic**, not an application bug.

`-XX:MaxGCPauseMillis=...` is a **soft goal** (particularly useful with G1), **not an absolute SLA** or guarantee on p99 request latency. Setting a tiny value does not conjure extra CPU or RAM. When CPU limits are tight, overly aggressive pause goals can increase GC frequency and hurt throughput.

### Choosing by Situation

- **Very low CPU / small heap / throughput priority:** measure G1 (and the default collector) first; do not assume ZGC yields better end-to-end latency.
- **Relatively large heap, latency-sensitive, enough CPU for concurrent GC:** test ZGC with appropriate headroom, evaluating request p99 and allocation stalls rather than reading GC pauses alone.
- **Similar workload on a JDK with Shenandoah:** benchmark Shenandoah under identical load, heap, CPU quota, and memory limit.
- **Container OOMKilled:** fix the **total memory budget** before switching GCs. A collector cannot make native allocations exceeding the cgroup limit vanish.
- **Severe CPU throttling:** raising the CPU quota or adjusting CPU/request/worker-pool allocation can help far more than forcing lower GC pause targets.

## 5. Applicable JVM Options and Correct Usage

### 5.1. Heap Limits

~~~bash
java -Xms64m -Xmx384m -XX:+UseZGC -jar app.jar
~~~

`-Xmx384m` sets the Java heap ceiling; `-Xms64m` lets it start with a smaller heap. These are **illustrative examples**, not recommended sizes for every app.

If **not specifying `-Xmx`**, you can use:

~~~bash
java -XX:MaxRAMPercentage=50 -XX:+UseZGC -jar app.jar
~~~

This flag lets HotSpot compute max heap as a percentage of memory the JVM sees as available (accounting for container limits on container-aware platforms). However, the actual value is still subject to ergonomic rules and other settings. **If `-Xmx` is explicitly set, treat `-Xmx` as your chosen heap limit**, rather than combining both rules to guess the outcome.

For example, a `768Mi` container with `MaxRAMPercentage=50` suggests roughly a **384MiB** max heap, though this must be **verified at runtime** due to other configuration/ergonomic factors. Do not set 100% and assume the cgroup limit belongs exclusively to the Java heap.

### 5.2. SoftMaxHeapSize Is Not a Hard Memory Limit

With ZGC:

~~~bash
java -Xms128m -Xmx512m -XX:SoftMaxHeapSize=384m -XX:+UseZGC -jar app.jar
~~~

`-XX:SoftMaxHeapSize` is a **soft target** ZGC tries to respect, yet it **is permitted to expand up to `-Xmx`** when necessary so the application does not stall waiting for GC. It **does not replace** `-Xmx`, does not cap native memory, and does not prevent OOMKilled. Never use a soft max to claim the container will stay within its memory limit.

### 5.3. GC Logging and Container Logging

~~~bash
java -Xms64m -Xmx384m -XX:+UseZGC -Xlog:gc* -jar app.jar
~~~

`-Xlog:gc*` logs GC events and related phases for analysis. In Linux container environments supporting cgroup reporting, add:

~~~bash
java -Xlog:os+container=debug -XshowSettings:system -version
~~~

This helps verify **which CPU/memory limits the JVM actually detects**. `-XshowSettings:system` is primarily useful on Linux; do not expect Linux cgroup reporting on Windows/macOS.

Inspect effective options with:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

The output is long; filter/check specific flags such as `MaxHeapSize`, `ActiveProcessorCount`, `UseContainerSupport`, and the enabled collector. Do not use development-machine defaults to guess what settings apply inside a production Pod.

**Observability note:** not every GC log tag reflects "time a request waited". Use service latency histograms, GC/safepoint timestamps, and CPU throttling metrics to align spikes over time.

## 6. Kubernetes Illustration: Requests vs Limits

This is a **container manifest snippet**, not a complete Pod/Deployment file. It illustrates only the `resources` and `env` fields of a container spec:

~~~yaml
containers:
  - name: java-service
    image: your-registry/java-service:tested
    resources:
      requests:
        cpu: "1"
        memory: "512Mi"
      limits:
        cpu: "2"
        memory: "768Mi"
    env:
      - name: JAVA_TOOL_OPTIONS
        value: "-Xms128m -Xmx384m -XX:+UseZGC -Xlog:gc*"
~~~

**Explanation:**

- `requests.cpu: "1"` guides the Kubernetes scheduler and affects CPU share/priority under contention; it **does not cap** the container at one CPU.
- `limits.cpu: "2"` imposes the corresponding **CPU ceiling**, potentially causing throttling if the app and GC together exceed the quota.
- `requests.memory: "512Mi"` is used for Pod placement and resource management; it **does not** mean Java gets a 512MiB heap.
- `limits.memory: "768Mi"` is the cgroup memory ceiling; if exceeded under pressure, the process can be **OOM-killed**.
- `-Xmx384m` allocates up to 384MiB for the heap, leaving room on paper for metaspace, direct buffers, code cache, stacks, and other overhead. **There is no guarantee** those costs always stay under the remainder.
- `JAVA_TOOL_OPTIONS` passes JVM options via the environment; verify the runtime/image does not add conflicting options from entrypoints or other environment variables.

**Do not copy this template straight to production** without accounting for thread counts, direct memory, native libraries, live set, and peak RSS. If CPU throttling drives up p99, adjusting `limits.cpu` or limit policies may need to be evaluated alongside resource isolation requirements, rather than assuming a 2-CPU limit is always optimal.

### Illustrative Docker Test

On a machine with Docker, a bash/Linux shell, and a directory containing `ContainerGcProbe.java` from Section 7:

~~~bash
docker run --rm --cpus=2 --memory=512m \
  -v "$PWD:/work" -w /work eclipse-temurin:25-jdk \
  sh -c 'javac --release 17 ContainerGcProbe.java && java -Xms64m -Xmx192m -XX:ActiveProcessorCount=2 -XX:+UseZGC -Xlog:gc=info -Xlog:os+container=debug ContainerGcProbe'
~~~

This snippet is **solely a deployment recipe for learners to run in a Linux Docker environment**; verification during authoring ran on a local JVM and **does not pretend to have measured real cgroups/containers**. Setting both `--cpus=2` and `ActiveProcessorCount=2` produces repeatable output; it **does not independently prove CPU-limit autodetection**.

To verify cgroup autodetection, run **another test omitting `-XX:ActiveProcessorCount`**, then inspect `-XshowSettings:system`, `-Xlog:os+container=debug`, and `Runtime.availableProcessors()` against the actual container limit.

## 7. Standalone Java 17+ Example to Check JVM Ergonomics

`ContainerGcProbe` checks **effective CPU count**, **maximum heap**, presence of GC MXBeans, and an allocation loop retaining a small set of objects in memory. It intentionally **does not print fabricated GC pause milliseconds**. Real GC durations must be read from GC logs/JFR, and request p99 measured on real workloads.

Create **`ContainerGcProbe.java`**:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;

public class ContainerGcProbe {
    private static final long MIB = 1024L * 1024L;
    private static volatile long checksum;
    private static int passed;

    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        passed++;
        System.out.println(name + "=PASS");
    }

    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        long maxHeap = runtime.maxMemory();
        int cpus = runtime.availableProcessors();

        check("activeProcessorOverride", cpus == 2);
        check("heapLimitApplied", maxHeap >= 64L * MIB && maxHeap <= 192L * MIB);

        List<GarbageCollectorMXBean> collectors =
                ManagementFactory.getGarbageCollectorMXBeans();
        check("gcBeansPresent", !collectors.isEmpty());

        Deque<byte[]> retained = new ArrayDeque<>();
        for (int i = 0; i < 128; i++) {
            byte[] block = new byte[512 * 1024];
            block[0] = (byte) i;
            retained.addLast(block);
            if (retained.size() > 16) retained.removeFirst();
            checksum += block[0] & 0xff;
        }

        check("retainedBlocks", retained.size() == 16);
        check("checksum", checksum == 8128L);
        System.out.println("ALL_CHECKS_PASS=" + passed);
    }
}
~~~

Compile with JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 ContainerGcProbe.java
~~~

Run with G1:

~~~bash
java -Xms64m -Xmx192m -XX:ActiveProcessorCount=2 -XX:+UseG1GC ContainerGcProbe
~~~

Run with ZGC:

~~~bash
java -Xms64m -Xmx192m -XX:ActiveProcessorCount=2 -XX:+UseZGC ContainerGcProbe
~~~

If your JDK build includes Shenandoah:

~~~bash
java -Xms64m -Xmx192m -XX:ActiveProcessorCount=2 -XX:+UseShenandoahGC ContainerGcProbe
~~~

**Exact stdout verified on JDK 24:** G1, ZGC, and Shenandoah all produced the exact same output:

~~~text
activeProcessorOverride=PASS
heapLimitApplied=PASS
gcBeansPresent=PASS
retainedBlocks=PASS
checksum=PASS
ALL_CHECKS_PASS=5
~~~

Meaningful checks:

1. `activeProcessorOverride`: `Runtime.availableProcessors() == 2` because the launcher passed `-XX:ActiveProcessorCount=2`. This demonstrates the JVM flag works, **not** a Linux cgroup quota measurement.
2. `heapLimitApplied`: `Runtime.maxMemory()` falls within the checked range when given `-Xmx192m`. Exact effective bytes can differ across collectors/JDKs due to alignment/ergonomics, so the code avoids comparing an exact byte count.
3. `gcBeansPresent`: the JVM exposes GC management beans. Bean names and how a collector accounts counts/times **are not necessarily identical across G1, ZGC, and Shenandoah**; do not rely on a single bean count to judge GC latency.
4. `retainedBlocks`: keeps only the 16 most recent byte blocks, generating allocation load without retaining all allocated data.
5. `checksum`: verifies the program actually executed all 128 iterations, maintaining a deterministic accumulator (`8128` is the sum `0 + 1 + ... + 127`).

**Do not turn this program into a p99 benchmark:** it allocates a small amount of memory and does not simulate request rates, I/O, service live sets, or heavy load phases. Passing once only proves **basic flags and code work**, not which GC gives the best p99.

The example hardcodes expected values, so running **without `-XX:ActiveProcessorCount=2`** can fail `activeProcessorOverride`; that is intentional to demonstrate the flag's effect. Likewise, changing `-Xmx` without adjusting the assertion bounds can fail `heapLimitApplied`.

## 8. Inspecting Real Containers via cgroups, Logs, and JVM Tools

### 8.1. Linux cgroups v2

On a Linux host/container with cgroup v2 mounted at the standard location, typical diagnostic files are:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

Meaning:

- `cpu.max`: CPU quota and period; a value like `max 100000` indicates **no hard quota** in that file.
- `cpu.stat`: contains metrics like `nr_throttled` and `throttled_usec` for observing throttling when the controller is enabled.
- `memory.max`: cgroup memory ceiling; `max` means no limit imposed at this level.
- `memory.current`: memory currently accounted by the cgroup, not identical to `Runtime.maxMemory()`.
- `memory.events`: memory high/max/oom/oom_kill event counters for diagnostics.

**Paths may differ** if cgroups are mounted or namespaced differently; the paths above apply to **cgroups v2**, not verbatim to cgroups v1 or Windows containers. If the runtime lacks permission to read these files, rely on platform telemetry rather than guessing.

### 8.2. Complete Recording to Diagnose p99 Causes

During a latency incident, simultaneously check:

- **End-to-end p95/p99/p99.9** histograms by endpoint and deployment version.
- `-Xlog:gc*` or JFR for pause durations, concurrent cycles, and **allocation stalls** when reported by the collector.
- `-Xlog:safepoint` if non-GC safepoints need separation from GC phases.
- CPU usage, **CPU throttling rate/time**, runnable threads, and vCPUs detected by the JVM.
- Heap used/committed/max, allocation rate, post-GC live set, direct/native memory, and RSS/container `memory.current`.
- Container restarts, **OOMKilled** status, `memory.events`, exit reason, and metrics captured right before termination.

You can enable **Native Memory Tracking** when investigating native memory:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Then, if the environment permits attaching diagnostic tools, run:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

`<pid>` is the process's **actual PID**; this is a placeholder in an explanatory command, not a ready-to-paste standalone command. Native Memory Tracking has its own overhead and scope, does not fully replace OS RSS/cgroup metrics, and is not guaranteed to track every single native allocation. In tightly constrained containers, weigh the overhead of enabling telemetry.

### 8.3. A GC Comparison Experiment Matrix

When benchmarking, hold **application version, dataset, request rate, CPU/RAM profile, and network** constant; vary one factor at a time:

| Scenario | CPU Limit | Memory Limit | GC / Heap | What to Compare |
| --- | --- | --- | --- | --- |
| Baseline | 2 vCPU | 768Mi | G1, `-Xmx384m` | p99, GC pause, CPU throttling, RSS |
| Test ZGC | 2 vCPU | 768Mi | ZGC, `-Xmx384m` | p99, allocation stalls, concurrent GC CPU |
| Test Shenandoah | 2 vCPU | 768Mi | Shenandoah if present, same heap | p99, GC cycles, CPU/RSS |
| Tight CPU test | 1 vCPU | 768Mi | same GC and heap | changes in throttling, throughput, p99 |
| Tight heap test | 2 vCPU | 512Mi | adjust heap for native headroom | pauses/alloc stalls/OOM, RSS, live set |

**Do not run destructive OOM tests in production.** Use dedicated staging/benchmark environments; ramp load safely, collect telemetry, and enforce safety limits. If a machine lacks Shenandoah, mark it **unsupported/skipped** rather than claiming it passed benchmarking.

## 9. Failure Modes and How to Distinguish Them

| Symptom | Possible Cause | How to Verify / Remediate |
| --- | --- | --- |
| **High p99 with short GC pauses** | CPU throttling, queuing, I/O, lock contention, application thread starvation | Correlate throttle metrics with application latency; inspect thread pools and CPU requests/limits. |
| **ZGC allocation stalls increase** | Heap lacks headroom for live set/allocation rate, or GC lacks concurrent CPU | Inspect allocation rate, concurrent cycles, CPU quota; raise heap or CPU appropriately before forcing GC thread counts. |
| **Pod OOMKilled without Java OOME** | Total cgroup memory (heap + native/direct/stacks/...) exceeded limit | Inspect container exit reason and `memory.events`/RSS; lower heap/native footprint or raise container limit in a controlled way. |
| **`OutOfMemoryError: Java heap space`** | Heap cap insufficient for live set, leak, or allocation spike | Heap dump/profiling in an appropriate environment; check `-Xmx`, retention, and leaks; do not merely raise the cgroup memory limit. |
| **Frequent GC with a small heap** | Live set near max heap or high allocation rate | Measure post-GC heap occupancy, reduce allocations/retention, tune heap within container budget. |
| **Slow startup / immediate memory-limit hit** | `-Xms` near `-Xmx`, pre-touch, or early native allocations | Evaluate `-Xms` and `-XX:+AlwaysPreTouch`; do not blindly copy large-server pre-touch optimizations into small Pods. |
| **JVM sees far more CPUs than the container limit** | Version/runtime/container detection disabled or unexpected cgroup limit | Inspect `-XshowSettings:system`, `-Xlog:os+container=debug`, `Runtime.availableProcessors()`, and cgroup files. |
| **Shenandoah flag unsupported** | JDK build/provider omits the collector | Check distribution/JDK; do not require Shenandoah unconditionally when building images. |
| **Heap below soft max while cgroup memory remains high** | Native memory, direct buffers, code cache, page cache, or RSS differing from committed heap | Compare heap metrics, NMT, and container memory; `SoftMaxHeapSize` is not a container limit. |
| **G1 `MaxGCPauseMillis` missed** | Target is only a hint and workload/CPU/heap cannot meet it | Inspect GC pauses, live set, heap size, CPU throttling, throughput; tune via benchmarks. |

### Statements That Should Never Appear in Operational Docs

- "Small GC pauses guarantee small request p99" — **false**.
- "Container memory limit equals Java `-Xmx`" — **false**.
- "`MaxRAMPercentage=100` is always better than a lower heap" — **false**, leaves zero native headroom.
- "`SoftMaxHeapSize` guarantees staying under the memory limit" — **false**, it is only a ZGC soft target.
- "Raising `ConcGCThreads` always helps ZGC under a low CPU quota" — **false**, concurrent GC competes for CPU with the application.
- "CPU throttling causes `OutOfMemoryError`" — **not a direct mechanism**; throttling slows execution, whereas OOM is a memory issue.
- "`-XX:ActiveProcessorCount` caps physical CPU" — **false**, it only adjusts the CPU count the JVM uses for ergonomics.
- "Using ZGC means never hitting STW" — **false**, low-pause GC is not a hard real-time guarantee.
- "Modern Java 15 apps must add flags selecting non-generational ZGC" — **obsolete on JDK 24+**.

## 10. Actionable Deployment Checklist

1. **Classify SLOs:** what are required p99 latency ms, minimum throughput, memory/RSS budget, and CPU budget?
2. **Choose a baseline GC:** measure G1 first; try ZGC/Shenandoah when GC pauses must drop and the JDK build supports them.
3. **Compute heap headroom:** `-Xmx` large enough for live set + allocations during GC, yet **lower** than the container memory limit to reserve native budget.
4. **Check real cgroups:** confirm memory limits/quotas, CPU throttling, and JVM-detected CPU count before tuning GC.
5. **Do not abuse CPU flags:** prefer default ergonomics; override `ActiveProcessorCount`/`ConcGCThreads` only with clear measurements.
6. **Verify JVM flags:** run `-XX:+PrintFlagsFinal` and `-XshowSettings:system` inside the exact deployment image/container.
7. **Monitor both GC and system:** GC logs/JFR, RSS, native memory, cgroup events, and application p99.
8. **Use controlled benchmarks:** same workload at 2 CPU vs 1 CPU, and same heap at two memory limits; run multiple trials to avoid noisy single-run conclusions.
9. **Distinguish failures:** Java heap OOME requires heap analysis; OOMKilled requires total memory-limit analysis; CPU throttling requires quota/contended-CPU analysis.
10. **Roll out safely:** change one variable at a time, stay rollback-ready, avoid near-OOM tuning in production, and watch p99 and error rate after changes.

## 11. Current Authoritative Sources

- [Java SE 26 — HotSpot Garbage Collection Tuning Guide, Available Collectors](https://docs.oracle.com/en/java/javase/26/gctuning/available-collectors.html): choosing G1/ZGC by latency/throughput and heap/CPU size.
- [Java SE 25 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): GC pause goals, concurrent work, and throughput trade-offs.
- [Java SE 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): generational ZGC, heap headroom, `SoftMaxHeapSize`, and concurrent collection.
- [Java SE 26 — The java Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `-Xmx`, `-Xms`, `MaxRAMPercentage`, `ActiveProcessorCount`, `UseContainerSupport`, `-Xlog`.
- [JEP 377 — ZGC: A Scalable Low-Latency Garbage Collector (Production)](https://openjdk.org/jeps/377): production ZGC starting in Java 15.
- [JEP 379 — Shenandoah: A Low-Pause-Time Garbage Collector (Production)](https://openjdk.org/jeps/379): production Shenandoah starting in Java 15.
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): current ZGC change in JDK 24.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU requests/limits, throttling, memory limits, and OOM kills.
- [Java SE 26 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): observing collectors via the JVM management API.

**Conclusion:** Low-latency GC cannot bypass a container's CPU/RAM limits. You must provision **heap and native headroom**, provide enough **CPU for concurrent GC**, and properly read **cgroups, RSS, GC pauses, allocation stalls, and application p99**. Select your GC based on **measurements under the actual container configuration**, not merely on collector names or advertised pause targets.