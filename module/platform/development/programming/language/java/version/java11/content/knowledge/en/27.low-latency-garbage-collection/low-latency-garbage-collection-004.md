# Trade-offs Between Latency, CPU, and Footprint in Low-Latency GC (Java 11+)

**Parent topic: Low-Latency GC.** The garbage collector (GC) determines not only how long the JVM must pause the application to reclaim garbage, but also how much CPU, heap, and off-heap memory are required to sustain the work. **Shorter GC pauses do not automatically mean lower request latency, higher throughput, or a smaller RSS.** A collector that runs most of its work *concurrently* with Java threads can reduce stop-the-world (STW) pauses, but it must dedicate CPU to GC threads and maintain enough heap headroom for the application to continue allocating during collection.

From Java 11 through modern JDKs, the choice primarily revolves around **G1** (balanced), **ZGC** and **Shenandoah** (low-pause oriented when supported by the runtime), **Parallel GC** (throughput oriented), and occasionally **Serial GC** for small workloads. This lesson explains the trade-offs among **latency, CPU, and memory footprint**, how to measure accurately, the effects of `-Xmx`/`-Xms`/CPU quotas, runnable Java 11 examples, GC logs/JFR, and a process for comparing configurations. Only techniques **still applicable today** are used; legacy collectors or flags are not options for new systems.

## 1. Three Distinct Goals

| Goal | Observed Metrics | Key Question |
| --- | --- | --- |
| **Latency** | End-to-end response p50/p95/p99/p99.9, GC STW pause distribution | How many requests meet their deadline? |
| **CPU / throughput** | Requests/s, CPU-seconds/request, GC CPU, core utilization, throttling | Are CPU cost and serving capacity acceptable? |
| **Footprint** | Heap used/committed, process RSS, container working set/limit, native memory | Does the JVM fit within the RAM budget and operate stably? |

**Latency** and **throughput** do not share the same denominator. A system handling 100,000 requests/s can still suffer poor p99 latency if long STW pauses occur or queues saturate. Conversely, a collector that lowers p99 pauses may use slightly more CPU while throughput at the target load remains unchanged.

### Where Is Latency Measured?

- **GC pause:** the interval during which the JVM stops application threads due to GC, recorded by GC logs or JFR.
- **Request latency:** from the moment a request arrives until the response completes, encompassing CPU, DB, network, locks, queues, scheduling, and GC.
- **Tail latency:** p99 or p99.9; essential for applications with deadlines.
- **SLO:** for example, “99% of requests under 80 ms” — this is a business/service target, not a JVM flag.

Two mistakes are common: comparing **maximum GC pause** to **p99 response** as if they were the same statistic, and assuming concurrent GC duration adds directly to every request's duration. Concurrent work does not fully stop the application, yet it can **contend for CPU**, indirectly hurting throughput, queueing, and p99.

### In What Units Is CPU Measured?

Distinguish between:

- **CPU time:** actual time CPU cores spend executing a category of work; can exceed elapsed wall time when running in parallel.
- **CPU utilization:** share of core capacity or quota currently consumed.
- **Throughput:** business operations per second; high throughput does not automatically mean high cost efficiency.
- **CPU-seconds/request:** total CPU consumption divided by processed requests, useful for comparing cost.

Illustrative example: server A handles 40,000 requests/s on 2 cores, while B handles 43,000 requests/s using 4 cores. B has higher absolute throughput, yet its **CPU efficiency may be worse**. Concurrent GC can contribute to such differences, but you must measure rather than guess.

## 2. The Latency–CPU–Footprint Triangle

```text
                       LOW LATENCY
                       /         \
                      /           \
    Concurrent GC needs CPU       Needs headroom while app
    while the app is running      continues allocating
                    /               \
                   /_________________\
           CPU / THROUGHPUT     MEMORY FOOTPRINT

   No single collector / flag always optimizes all three.
```

A **hypothetical dataset for practicing decision-making**, **not a real benchmark**:

| Candidate | Request p99 | Requests/s | Average CPU | Peak RSS |
| --- | ---: | ---: | ---: | ---: |
| A | 105 ms | 24,000 | 2.4 cores | 1.7 GiB |
| B | 68 ms | 22,500 | 2.9 cores | 2.3 GiB |
| C | 130 ms | 21,000 | 2.2 cores | 1.3 GiB |

If the SLO is **p99 under 80 ms** and the memory budget is at least 2.5 GiB, B is worth choosing. However, if container RAM is only 1.8 GiB, B **fails the constraint** regardless of its attractive p99. If the SLO is 150 ms and cost is the primary objective, C may make sense. A may also be better when high throughput is required.

**Do not permanently map A/B/C to G1/ZGC/Parallel**: only measuring on your actual machine and workload reveals the real ordering. A well-suited collector can sometimes improve two metrics at once; do not turn trade-offs into a rigid rule like “you must always spend X% CPU to gain Y ms”.

## 3. Comparing Still-Supported Collectors

| Collector | Optimization Focus | Pauses / Concurrent Work | What to Verify |
| --- | --- | --- | --- |
| **G1 GC** | Balances pauses and throughput | Young/mixed STW, with concurrent phases | Common HotSpot default since JDK 9; good starting point for Java 11+ |
| **ZGC** | Very short GC pauses largely independent of heap size | Heavy work mostly concurrent | CPU/headroom and JVM version; production since JDK 15 |
| **Shenandoah** | Very short GC pauses with concurrent evacuation | Substantial concurrent work | Whether the specific vendor/build/JDK supports it |
| **Parallel GC** | Throughput on multi-core systems | Multi-threaded STW GC cycles | Whether longer pauses are acceptable |
| **Serial GC** | Minimal overhead/footprint for small workloads | Single-threaded STW | Not a good default for large heaps and many cores |

### Version Milestones to Get Right

- **G1** is the default on many server-class HotSpot configurations, including Java 11 and modern JDKs.
- **ZGC** arrived as an **experimental feature in JDK 11 (JEP 333)** and became **production in JDK 15 (JEP 377)**.
- **Generational ZGC** appeared in **JDK 21 (JEP 439)**; since **JDK 24**, non-generational ZGC has been removed (**JEP 490**). On JDK 24+, do not use the old `ZGenerational` option to pick a mode.
- **Shenandoah** entered mainline in **JDK 12 (JEP 189)** and became a product feature in **JDK 15 (JEP 379)**. Some JDK 11 builds include backports, though you should not assume every JDK/vendor provides it.
- **CMS** previously targeted low pauses, was deprecated, and **was removed from HotSpot in JDK 14**. Do not choose CMS or its flags for new systems.
- Parallel and Serial remain current options, not obsolete simply because they are STW.

**Special Note reminder:** do not take experimental ZGC startup commands from JDK 11 as current production deployment instructions. If operating Java 11, benchmark stable G1 first and use other collectors only as supported by the exact build; new projects can adopt modern LTS JDKs with vendor-supported production collectors.

## 4. G1: The Pause Target Is a Soft Goal

G1 splits the Java heap into regions, collects selected collection sets, and tunes young-generation/collection-set sizes to try to meet its **pause-time goal**. It also performs some marking and refinement concurrently, so it is not a “STW-only GC”.

Example running a service on HotSpot supporting G1:

```bash
java -Xms512m -Xmx2g -XX:+UseG1GC \
  -XX:MaxGCPauseMillis=200 -jar app.jar
```

This is an **illustrative command**; `app.jar` must exist and RAM/container memory must be sufficient. `-XX:MaxGCPauseMillis=200` means the JVM **attempts** to keep GC pauses near a 200 ms target; it does **not guarantee** every pause stays under 200 ms, nor does it set a 200 ms HTTP SLO.

### What Can Lowering the Pause Target Do?

```text
MaxGCPauseMillis: 200 -> 50 ms
          |
          v
G1 tries to keep each STW collection smaller
          |
          +-- typically selects smaller collection sets / young gen
          +-- may have to run GC more frequently
          +-- increases CPU overhead / metadata / barrier work
          +-- throughput may drop
          +-- p99 may or may not improve
```

This adjustment only helps when logs show G1 can effectively break up the work. If the heap is too tight or concurrent marking falls behind, G1 can still hit **evacuation failures, to-space exhausted, or Full GC** with large pauses.

**Oracle's recommendation remains sound:** start with G1 defaults, set a well-reasoned `-Xmx`, and adjust the pause target only after measuring. **Avoid manually pinning the young generation with `-Xmn` or `-XX:NewRatio`** when you want G1 to keep resizing the young generation to meet its pause goal.

### Raising the Pause Target Sometimes Makes Sense

For batch applications that tolerate pauses of a few hundred milliseconds, setting the pause goal too low can force GC to run excessively often. Relaxing the target from 50 to 200 ms can cut overhead and raise throughput, at the cost of potentially longer tail pauses.

**There is no formula saying “50 is better than 200”.** Decide using request SLOs, CPU budgets, and observed measurements rather than flag names.

## 5. ZGC: Minimal STW, Paid in Concurrent Work

ZGC executes heavy GC tasks like marking and object relocation mostly **concurrently** with Java threads. STW checkpoints are designed to be very brief; modern HotSpot releases maintain low pauses across a wide range of heap sizes.

However:

1. **GC CPU:** concurrent workers and runtime barriers consume CPU while the application runs.
2. **Heap headroom:** Java threads keep allocating while the collector finds and frees objects, so spare heap beyond the live set is required.
3. **Keeping up with allocation:** if allocation rate outpaces reclamation or the heap is too small, allocation stalls or memory exhaustion can occur depending on the runtime.

Basic configuration example on a **JDK with production ZGC**:

```bash
java -Xms1g -Xmx4g -XX:+UseZGC -jar app.jar
```

`-Xmx` is usually the single most important parameter for giving ZGC headroom. In a container with 2 vCPUs and a workload near 100% CPU, switching to a concurrent collector **creates no free cores**. If GC needs 0.5 vCPU, the app can suffer CPU contention/throttling and growing request queues even as max STW pause drops.

### Note on JDK 24+

Starting in JDK 24, ZGC is **generational-only** and the `ZGenerational` option has been removed. Therefore, do not include configurations like `-XX:+ZGenerational`/`-XX:-ZGenerational` in recipes for JDK 24+. When studying Java 11, note that ZGC was experimental then; do not equate Java 11 supportability with the collector in modern JDK 21/25.

## 6. Shenandoah and Parallel GC: Two Different Strategies

**Shenandoah** also marks and relocates objects with substantial concurrent phases to limit STW pauses. It fits when tail pauses are a priority and operators accept higher CPU + heap headroom usage. Basic enablement on a **supporting JDK**:

```bash
java -Xms1g -Xmx4g -XX:+UseShenandoahGC -jar app.jar
```

With Shenandoah, **check vendor and build first**. Not every JDK 11 includes it or uses the same mode/version; do not carry an internal tuning flag from an older Shenandoah build to another without checking documentation.

**Parallel GC** uses multiple GC threads to clean the heap during stop-the-world pauses, optimizing for throughput. It remains actively usable in modern Java:

```bash
java -Xms1g -Xmx4g -XX:+UseParallelGC -jar app.jar
```

In batch ETL, a longer pause yielding higher jobs/hour can be advantageous. In a synchronous API with a 50 ms deadline, a 300 ms pause may be unacceptable. **Business metrics decide the choice**, not a bias that “concurrent GC is always faster”.

## 7. Heap Headroom, Live Set, and CPU

Three concepts:

- **Live set:** objects still reachable after appropriate collections.
- **Allocation rate:** speed of object creation, e.g., MB/s or GB/s.
- **Headroom:** room to keep allocating while GC reclaims; must cover bursts, promotion, fragmentation, and collector internals.

Illustrative example:

```text
-Xmx = 4 GiB
  steady live set        ~2.5 GiB
  nominal free space     ~1.5 GiB

-Xmx = 2.7 GiB
  steady live set        ~2.5 GiB
  nominal free space     ~0.2 GiB
```

**Nominal free space is not all usable headroom.** GC requires internal room for regions, evacuation, metadata, and allocation variance; do not treat that subtraction as a final sizing formula.

### Why Can Shrinking the Heap Increase Both CPU and Latency?

When the heap is smaller:

- GC may have to run more often;
- A concurrent collector must start and finish cycles faster;
- CPU spent on GC rises and application throughput may drop;
- If reclamation cannot keep pace with allocation, stalls, Full GCs, or OOME appear;
- Request p99 can worsen even while RSS drops.

Conversely, enlarging the heap can ease GC/CPU pressure and tail latency, while **increasing footprint/cost**. The optimum provides adequate headroom at acceptable cost, not “the bigger `-Xmx`, the better”.

## 8. Footprint: Xmx Differs from RSS and Container Limits

**`-Xmx` bounds only the Java heap.** Process memory also includes:

- Metaspace and class metadata;
- JIT code cache;
- Java thread stacks and native stacks;
- Direct/off-heap buffers and JNI allocations;
- GC bookkeeping, remembered sets, and runtime metadata;
- Mapped memory regions, native libraries, and miscellaneous allocations.

With a 3 GiB container memory limit and `-Xmx3g`, the JVM **can exceed the limit** because native memory was omitted. The kernel/cgroup OOM killer can terminate the process before Java throws an `OutOfMemoryError`, without necessarily producing a heap dump.

| Metric | What Does It Measure? | What Should Not Be Assumed |
| --- | --- | --- |
| Heap **used** | Java heap space in use at sample time | Total JVM footprint |
| Heap **committed** | Heap memory committed by the VM | Exact RSS |
| Heap **max** | Java heap limit | Container memory limit |
| Process **RSS** | Resident memory of the process | Java heap alone |
| Container memory | Consumption at cgroup/container level per specific metric | Always equal to process RSS |
| NMT summary | Native/JVM categories tracked by HotSpot | Covers all allocations by external libraries |

### Xms = Xmx and AlwaysPreTouch

Example:

```bash
java -Xms2g -Xmx2g -XX:+AlwaysPreTouch -jar app.jar
```

This can reduce heap resizing and page faults during load handling and stabilize latency on **some** workloads. In return, startup is slower, heap pages are touched upfront, and initial RSS and memory cost increase. Do not default to this in RAM-constrained containers or scale-to-zero workloads.

Some low-latency collectors can **uncommit** unused heap to return memory to the OS. Committing and uncommitting also carries cost and can affect latency. If low footprint is desired, track RSS **both during low load and at peak**, not just in one post-startup snapshot.

## 9. CPU Quota: Concurrent Work Is Not Free

Suppose:

```text
Application needs              1.7 vCPU
Concurrent GC needs            0.6 vCPU
Total demand                   2.3 vCPU
Container quota                2.0 vCPU
                           -------------
Shortfall ~0.3 vCPU, prone to throttling/queueing
```

Numbers are purely conceptual. When hitting the CPU quota, GC threads and request threads compete for execution time. **Tail latency from scheduling/queueing can rise even if STW pauses are near zero.**

Consequently, there is no universal recipe to “crank concurrent GC threads high for speed” or “drop to 1 to save CPU”. VM heuristics are usually a sensible starting point; adjusting `ConcGCThreads` requires data on GC throughput, CPU quota, and failure modes.

In Kubernetes, monitor **CPU throttling** (cgroup CPU stats, metrics exporters), not only average CPU utilization. A process averaging 1.9/2 vCPU can still experience heavy throttling during bursts.

## 10. Measuring Correctly: GC Pause Is Not Request p99

Suppose a GC log shows:

```text
20 GC pauses, ~50 ms each
vs
1000 GC pauses, ~1 ms each
```

Total pause time may be similar, yet the request latency distribution feels very different. When reviewing a recording:

1. **Count:** number of pauses, and how many young/mixed/full collections.
2. **Pause distribution:** p50/p95/p99/max STW, not just averages.
3. **Application latency:** end-to-end p50/p95/p99 at a defined load.
4. **Throughput and CPU:** requests/s, CPU-seconds/request, concurrent GC time.
5. **Memory:** heap used/committed, peak RSS, and cgroup memory limit.
6. **Failure signals:** Full GC, evacuation failures, allocation stalls, OOM, throttling.

**A GC with better pauses losing on request p99 is not a paradox.** It may consume more CPU, trigger queueing, or the workload may already be dominated by another component.

### Beware Nested GC Phases

Some JFR events record the **entire GC cycle**, while others record **STW pauses/subphases**. Do not blindly sum durations across every GC event to claim “total time the JVM was stopped”; you can double-count nested intervals or accidentally include concurrent phases.

## 11. Unified GC Logging in Java 11

HotSpot Java 11 already uses **Unified JVM Logging** with `-Xlog`. This syntax remains valid in modern Java and is preferable to reviving legacy Java 8 GC logging flags.

### G1 Logging to a File

```bash
java -Xms256m -Xmx1g -XX:+UseG1GC \
  '-Xlog:gc*,safepoint:file=gc-g1.log:time,uptime,level,tags' \
  -jar app.jar
```

In **Bash**, quotes preserve `*`; the log path must be writable. This command is an example assuming a real `app.jar`.

To inspect GC CPU/user/sys timings:

```bash
java -Xms256m -Xmx1g -XX:+UseG1GC \
  '-Xlog:gc*,gc+cpu=info,safepoint:file=gc-g1-cpu.log:time,uptime,level,tags' \
  -jar app.jar
```

**Reading logs to identify key events:**

| Pattern | Meaning |
| --- | --- |
| `Using G1` / `Using ZGC` | Actual GC chosen by the VM |
| `Pause Young` | Young collection and its duration |
| `Pause Mixed` | G1 mixed collection |
| `Pause Full` | Full GC, usually requiring investigation if latency spikes |
| `Concurrent ...` | GC working concurrently with the application |
| `User=..., Sys=..., Real=...` | CPU/wall times logged by the VM for applicable phases |
| `to-space exhausted` or evacuation failure | Space/promotion pressure |
| `Allocation Stall` | Concurrent collector may be unable to satisfy allocations in time, collector-dependent |
| `Safepoint` | JVM-wide pause, not necessarily caused by GC alone |

Collectors do not share identical log vocabulary. Do not write a parser assuming G1, Parallel, ZGC, and Shenandoah all emit “Pause Mixed”. Analyze the exact event/phase types of the active collector.

### Do Not Forget Log Retention

Long-running production services need rotation and size caps for GC logs. Unified Logging supports output options such as `filecount`/`filesize`; enforce disk quotas and safeguard diagnostic details.

## 12. JFR: Correlating GC with CPU, Threads, and Requests

JDK 11 includes built-in Java Flight Recorder. When diagnosing a running JVM with attach permissions:

```bash
jcmd 12345 JFR.start name=gc-diagnosis settings=profile duration=60s filename=/var/tmp/gc-diagnosis.jfr
jcmd 12345 JFR.check name=gc-diagnosis
```

After the recording completes:

```bash
jfr summary /var/tmp/gc-diagnosis.jfr
jfr print --events jdk.GarbageCollection /var/tmp/gc-diagnosis.jfr
jfr print --events jdk.GCPhasePause /var/tmp/gc-diagnosis.jfr
```

**PID=12345 is illustrative only**; use the actual PID. The file resides in the target JVM's filesystem. Event names, fields, and emission depend on the JDK, collector, and settings; absence of `jdk.GCPhasePause` does not prove no pauses occurred. Use `JFR.check verbose=true` and metadata to verify settings when needed.

**Takeaway:** if response p99 is slow while JFR shows tiny GC pauses, cross-check CPU samples, thread blocking, disk I/O, and workload rather than continuing to tweak GC just because “garbage collection” appears in metrics.

## 13. Java 11 Lab: Same Workload, Different GC

The following program intentionally allocates many byte arrays so the JVM must collect short-lived objects quickly. Part of the allocations are retained in a ring buffer to maintain a small live set. It measures throughput and per-operation duration distribution via `System.nanoTime()`, alongside GC MXBean metrics.

**This is an educational workload, not an HTTP/production benchmark.** It does not measure max GC pause directly, does not perform rigorous warm-up, and results depend on machine and JDK.

### File `GcTradeoffLab.java`

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Locale;

public final class GcTradeoffLab {
    private static volatile byte[][] retained;
    private static volatile long checksum;

    static double percentileMillis(long[] sorted, double p) {
        int index = (int)Math.ceil(sorted.length * p) - 1;
        index = Math.max(0, Math.min(index, sorted.length - 1));
        return sorted[index] / 1_000_000.0;
    }

    public static void main(String[] args) {
        int ops = args.length > 0
                ? Integer.parseInt(args[0]) : 20_000;
        int bytes = args.length > 1
                ? Integer.parseInt(args[1]) : 8192;

        if (ops < 1 || ops > 200_000
                || bytes < 128 || bytes > 1_048_576) {
            throw new IllegalArgumentException(
                    "ops 1..200000; bytes 128..1048576");
        }

        long[] times = new long[ops];
        byte[][] ring = new byte[256][];
        long sum = 0L;
        long began = System.nanoTime();

        for (int op = 0; op < ops; op++) {
            long start = System.nanoTime();

            for (int j = 0; j < 8; j++) {
                byte[] data = new byte[bytes];
                data[0] = (byte)(op + j);
                sum += data[0];

                if ((j & 1) == 0) {
                    ring[(op + j) & 255] = data;
                }
            }
            times[op] = System.nanoTime() - start;
        }

        long total = System.nanoTime() - began;
        retained = ring;
        checksum = sum;

        Arrays.sort(times);
        double seconds = total / 1_000_000_000.0;

        System.out.println("operations: " + ops);
        System.out.println("bytes/array: " + bytes);
        System.out.printf(Locale.ROOT,
                "requested payload MiB: %.1f%n",
                ops * 8.0 * bytes / (1024 * 1024));
        System.out.printf(Locale.ROOT,
                "throughput ops/sec: %.1f%n", ops / seconds);
        System.out.printf(Locale.ROOT, "p50 ms: %.3f%n",
                percentileMillis(times, 0.50));
        System.out.printf(Locale.ROOT, "p95 ms: %.3f%n",
                percentileMillis(times, 0.95));
        System.out.printf(Locale.ROOT, "p99 ms: %.3f%n",
                percentileMillis(times, 0.99));

        long gcCount = 0L;
        long gcTime = 0L;
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            if (bean.getCollectionCount() >= 0) {
                gcCount += bean.getCollectionCount();
            }
            if (bean.getCollectionTime() >= 0) {
                gcTime += bean.getCollectionTime();
            }
        }
        System.out.println("reported GC count: " + gcCount);
        System.out.println("reported GC time ms: " + gcTime);
        System.out.println("checksum observed: " + checksum);
    }
}
```

```bash
javac --release 11 -encoding UTF-8 GcTradeoffLab.java
java -Xms128m -Xmx256m -XX:+UseG1GC GcTradeoffLab
```

With default arguments, the first two lines and total payload are:

```text
operations: 20000
bytes/array: 8192
requested payload MiB: 1250.0
```

The remaining lines—`throughput ops/sec`, `p50/p95/p99`, GC count/time, and checksum—vary by data and run; **do not hardcode fixed numbers for performance assertions**. `1250.0 MiB` is the total **requested payload** (20,000 × 8 × 8,192 bytes), excluding headers and alignment; it does not mean the heap held 1,250 MiB simultaneously.

**Measurement limitations:**

- `p99` here is the tail of **in-example operation durations**, not end-to-end HTTP latency.
- `GarbageCollectorMXBean.getCollectionTime()` reports whatever metric the collector exposes; it is not automatically **total GC CPU** or exact total STW pause when a collector has concurrent phases.
- JIT, safepoints, and scheduling can also slow operations, so compare against GC logs and JFR.
- The loop retains some arrays in a ring and computes an observable checksum; JIT optimizations may still vary by version. Better measurements require multiple runs and/or JMH.

## 14. Running the Same Program with G1 and Parallel

To observe two collectors available in Java 11, use the **same JDK and heap cap**:

```bash
javac --release 11 -encoding UTF-8 GcTradeoffLab.java

java -Xms128m -Xmx256m -XX:+UseG1GC \
  '-Xlog:gc*:file=g1.log:uptime,level,tags' \
  GcTradeoffLab 20000 8192

java -Xms128m -Xmx256m -XX:+UseParallelGC \
  '-Xlog:gc*:file=parallel.log:uptime,level,tags' \
  GcTradeoffLab 20000 8192
```

Evaluation steps:

1. Run at least several iterations to reduce startup/JIT noise.
2. Compare p95/p99, throughput, and GC counts/total time **on the same workload**.
3. Inspect logs for long pauses and failure modes.
4. For real services, apply a representative mixed-traffic profile long enough with warm-up, comparing at **identical offered load**.
5. Use OS process CPU and RSS / container metrics because Java MXBeans do not measure total native footprint.
6. Assess repeatability and variance; never choose a GC from a single best run.

**One variable at a time:** do not compare G1 on JDK 11 against ZGC on JDK 25 and attribute every difference to the collector. Differences in JIT, class libraries, G1/ZGC implementations, and heap ergonomics all contribute.

## 15. Java 11 Example: Inspecting Used/Committed/Max Heap

`java.lang.management` provides current APIs to take heap/GC snapshots. They **do not replace RSS or cgroup metrics** but offer visibility inside the JVM.

### File `GcMemoryView.java`

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public class GcMemoryView {
    static long mib(long bytes) {
        return bytes < 0 ? -1 : bytes / (1024L * 1024);
    }

    public static void main(String[] args) {
        MemoryMXBean mx = ManagementFactory.getMemoryMXBean();
        MemoryUsage heap = mx.getHeapMemoryUsage();
        MemoryUsage nonHeap = mx.getNonHeapMemoryUsage();

        System.out.println("heap used MiB: " + mib(heap.getUsed()));
        System.out.println("heap committed MiB: "
                + mib(heap.getCommitted()));
        System.out.println("heap max MiB: " + mib(heap.getMax()));
        System.out.println("nonheap used MiB: "
                + mib(nonHeap.getUsed()));

        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.println("GC name: " + gc.getName());
            System.out.println("GC count: " + gc.getCollectionCount());
            System.out.println("GC time ms: "
                    + gc.getCollectionTime());
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 GcMemoryView.java
java -Xmx256m -XX:+UseG1GC GcMemoryView
```

Output depends on the JVM, heap ergonomics, and host machine. `nonHeap used` reflects only JVM-managed memory pools and **does not** capture all direct buffers or native allocations. Some GC beans report `-1` if a metric is unsupported. Avoid hardcoding collector names in multi-JDK parsers.

### Native Memory Tracking

When permitted to launch with NMT:

```bash
java -XX:NativeMemoryTracking=summary -Xmx2g -jar app.jar
```

While the JVM is running:

```bash
jcmd 12345 VM.native_memory summary
```

NMT has overhead and does not necessarily track **every** native allocation made by third-party code; it does not replace OS RSS. `jcmd` requires the correct PID/user/namespace and attach permissions.

## 16. Production Benchmarking: Fair Comparison by RAM and CPU

When testing a collector change, compare in **two modes**:

1. **Same heap cap:** identical `-Xmx` to see which collector achieves better CPU/throughput/latency within that heap ceiling.
2. **Same memory budget:** identical **peak RSS/container limit** to compare true operating cost, since collectors differ in native metadata and committed memory.

Record all of:

- JDK vendor, full version/update, architecture/OS, actual active GC;
- CPU quota, core count, throttling, heap `-Xms/-Xmx`;
- Live set and allocation rate, retained heap, old-gen pressure;
- Request p99, throughput, CPU-seconds/request;
- GC pause p95/p99/max, Full GC / allocation stall counts;
- RSS high-water mark and container memory headroom.

### When to Use G1?

When latency requirements are moderate, throughput matters, the default GC already meets SLOs, or you need predictable behavior across diverse JDKs/vendors. Before switching collectors, try cutting code allocation rates and right-sizing the heap.

### When to Try ZGC/Shenandoah?

When tail GC pauses are **proven** to violate SLOs, the runtime provides production support, and spare CPU/RAM is available—or when deadline violations cost more than extra cores/RAM. Set CPU/memory limits upfront and benchmark in a real container.

### When to Try Parallel?

When batch/streaming workloads prioritize jobs/s, longer GC pauses do not break deadlines, and CPU throughput is central. If synchronous APIs require fast responses, examine worst-case pauses carefully.

### When to Optimize Code Before Changing GC?

When allocation rate spikes due to excessive temporary objects, retained heap balloons from unbounded caches or memory leaks, CPU is starved by locking/database contention, or request queues run too deep. Switching GCs **does not** fix these root causes.

## 17. Common Mistakes

| Mistake | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| “GC pause = request latency” | Requests also include I/O, locks, queueing | Measure end-to-end p99 |
| “ZGC uses no CPU because it is concurrent” | Concurrent work competes with the app for CPU | Measure CPU-seconds and throttling |
| “Lowering MaxGCPauseMillis always speeds things up” | Can increase GC frequency and overhead | Benchmark with G1's soft goal |
| “`-Xmx` equals process RSS” | Heap is only part of process memory | Track RSS and native memory |
| “Xms=Xmx is always best” | RAM and startup cost can rise | Use only when latency benefits and RAM allows |
| “Raising heap has no downsides” | Increases footprint and cost | Provision adequate headroom without waste |
| “G1 is strictly STW” | G1 has concurrent phases | Distinguish the two phase types |
| “Low max GC pause suffices for SLO” | CPU queues, DB, and network still contribute | Measure real p99 |
| “Experimental JDK 11 ZGC equals JDK 25 ZGC” | Collector generation and production support differ | Match guidance to the active version |
| “JDK 24+ still uses non-generational ZGC” | That mode was removed | Use current generational ZGC |
| “Shenandoah is in every Java 11” | Vendors and backports vary | Check the target JVM |
| “CMS is a current low-pause choice” | CMS has been removed | Do not use CMS or legacy flags |
| “One benchmark run suffices to pick a GC” | JIT, workload variance, scheduling | Multiple runs, warm-up, realistic load |
| “CollectionTime is total GC CPU” | MXBean semantics vary by collector | Combine logs, JFR, and OS metrics |
| “Container OOMKilled = Java heap OOME” | RSS/cgroup includes native memory | Compare heap and RSS |
| “Fewer GCs = better performance” | Infrequent GCs can have huge pauses | Inspect distribution and throughput |
| “Average idle CPU means no throttling” | Bursts and periodic quotas exist | Read CPU throttling metrics |

## 18. SLO-Driven Decision Workflow

**Step 1 — Define constraints.** Hypothetical example:

```text
SLO p99 <= 80 ms at 15,000 requests/s
CPU budget <= 4 vCPU
Peak RSS <= 3.0 GiB
No OOMKilled / prolonged Full GCs
```

Values only illustrate a multi-objective decision.

**Step 2 — Baseline.** Hold workload steady; collect GC logs, JFR, request latency histograms, CPU, RSS, and cgroup metrics. Verify whether the service bottleneck is genuinely GC.

**Step 3 — One change.** For example, adjust G1 pause target 200 → 100 ms or heap cap 2 → 3 GiB. If G1 still breaches the SLO due to pauses, test production ZGC/Shenandoah where permitted and supported. Do not change GC + JDK + memory limit simultaneously.

**Step 4 — Measure repeatedly.** Run sufficiently long multiple trials with representative traffic mix and concurrency. Record p50/p95/p99, throughput, CPU-seconds/request, max GC pause, RSS high-water mark, and failure events. Plot candidates A/B/C on a **Pareto frontier**: a candidate should only be discarded if another is no worse on any objective and strictly better on at least one.

**Step 5 — Canary/rollback.** Deploy to a small share of instances, monitor SLOs and memory/CPU before rolling out. If RSS approaches limits or throttling surges, roll back per policy. Never roll out cluster-wide based solely on a synthetic lab test.

### Post-Benchmark Scorecard

| Criterion | Baseline | Candidate | Pass? |
| --- | --- | --- | --- |
| Request p99 below SLO | Measured | Measured | Yes/no |
| Peak RSS within limit | Measured | Measured | Yes/no |
| CPU-seconds/request | Measured | Measured | Acceptable increase? |
| Throughput at target load | Measured | Measured | Sufficient? |
| GC pause max / p99 | Measured | Measured | Tail cause reduced? |
| Full GC / allocation stalls | Measured | Measured | No increase? |
| Container throttling | Measured | Measured | Under control? |

**Cutting p99 by 25% while raising RSS by 70% and OOM-killing pods is not a successful improvement.**

## 19. Self-Check

**1.** Does a 1 ms GC pause guarantee response p99 under 1 ms?

**2.** Why can a concurrent collector reduce STW pauses yet increase CPU usage?

**3.** With a 3 GiB live set, is `-Xmx3g` enough for ZGC?

**4.** Why does `-Xmx2g` not guarantee RSS stays under 2 GiB?

**5.** If you reduce `-XX:MaxGCPauseMillis` from 200 to 50, will G1 always achieve pauses under 50 ms?

**6.** On JDK 24+, do you need to enable `ZGenerational`?

**7.** Two instances run the same code: one in a 1 vCPU container, one on 8 cores. Should you assume identical GC benchmark behavior?

**8.** A batch job has no request latency SLO and prioritizes throughput. Is Parallel GC worth testing?

**9.** Can `GarbageCollectorMXBean.getCollectionTime()` fully replace a CPU profiler and GC logs?

**10.** If request p99 is bad while GC pauses look good, should you keep lowering the pause target indefinitely?

**Answers:** (1) No; many other components contribute. (2) GC threads and barriers require CPU. (3) No; headroom is needed for allocations and concurrent cycles. (4) Native/non-heap/GC metadata add on top. (5) No; it is a soft goal. (6) No; non-generational mode was removed and the old option is unused. (7) No; CPU quota and throttling differ sharply. (8) Yes, it remains a supported throughput collector. (9) No; semantics depend on JVM/collector and do not capture total CPU/STW. (10) No; investigate CPU, locks, queues, DB, and network.

## 20. Implementation Checklist

- [ ] Clearly rank **latency, CPU, footprint** priorities and constraints.
- [ ] Track request p99/p99.9 without equating it to GC pauses.
- [ ] Know the exact JVM vendor, JDK update, and active collector.
- [ ] Measure heap used/committed/max, live set, and allocation rate.
- [ ] Measure RSS/container limits, CPU quota, and throttling.
- [ ] Inspect GC logs/JFR for Full GC, evacuation failures, or stalls.
- [ ] Do not use CMS or experimental Java 11 ZGC flags as modern recipes.
- [ ] Enable Shenandoah/ZGC only when the target JVM genuinely supports them.
- [ ] Treat the G1 pause target as a **goal**, not a guarantee.
- [ ] Compare collectors under identical load, JDK, and memory/CPU budgets.
- [ ] Run repeated measurements with warm-up and check cost efficiency.
- [ ] Maintain canary rollout, rollback triggers, and ongoing post-change monitoring.

## Conclusion

**There is no “free” low-latency GC.** G1 is usually a sensible, balanced baseline. ZGC and Shenandoah can cut STW pauses dramatically, but they require CPU for concurrent GC and heap headroom to absorb allocations. Parallel GC can deliver higher throughput when longer pauses are acceptable. Container CPU quotas and RSS constraints can flip results seen on a generously provisioned dev box.

The real goal is **meeting the SLO at an acceptable CPU and memory cost**, not chasing a single GC pause number. Measure with GC logs, JFR, and application metrics, change one variable at a time, test on your actual JDK/vendor, and canary before full rollout.

## Official References

- [Java SE 11 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/11/gctuning/garbage-first-garbage-collector-tuning1.html).
- [Java SE 25 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html).
- [Java SE 25 — Available Collectors](https://docs.oracle.com/en/java/javase/25/gctuning/available-collectors.html).
- [Java SE 24 — The Z Garbage Collector (generational, heap headroom)](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html).
- [Java SE 11 — java command, Unified JVM Logging](https://docs.oracle.com/en/java/javase/11/tools/java.html).
- [JDK 11 Release Notes — JEP 333 ZGC experimental, for version differences](https://www.oracle.com/java/technologies/javase/11-relnote-issues.html).
- [JDK 15 Release Notes — JEP 377 ZGC production](https://www.oracle.com/java/technologies/javase/15-relnote-issues.html).
- [Java SE 24 Migration Guide — removal of non-generational ZGC](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html).
- [Inside Java — Generational ZGC, JEP 439](https://inside.java/2023/11/28/gen-zgc-explainer/).
- [Java SE 11 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html).
- [Java SE 11 — MemoryMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/MemoryMXBean.html).
- [Java SE 11 — jcmd](https://docs.oracle.com/en/java/javase/11/tools/jcmd.html).
- [Java SE 11 — jfr](https://docs.oracle.com/en/java/javase/11/tools/jfr.html).