# Low-Latency GC: Pause Time, Throughput, and Footprint in Java 15+

## 1. Learning Objectives and Context

When choosing a Garbage Collector (GC) for a Java service, three critical questions can lead to **three different choices**:

1. **Pause time:** how long are application threads paused by the JVM for GC, especially at the tail of the distribution such as p95, p99, p99.9, and max?
2. **Throughput:** given the same hardware and load, how many requests/units of work per second does the application complete, and how much CPU capacity remains for business logic?
3. **Footprint:** how much memory/CPU does the process consume, including heap, native memory, GC thread count, headroom during concurrent collection, and actual memory accounted by the OS/container?

**There is no collector that is simultaneously optimal across all three axes.** A GC with short pauses does not automatically yield the highest throughput or the smallest footprint. Conversely, a collector with strong throughput may produce longer stop-the-world pauses, making it unsuitable for services requiring a tight latency tail.

In **Java 15**, G1 is the common balanced default in HotSpot; **ZGC (JEP 377)** and **Shenandoah (JEP 379)** were promoted to production features on supporting JDKs/builds. However, technology does not stand still: **Java 15's ZGC was not yet Generational ZGC**, whereas JDK 23 made generational mode the default and JDK 24 removed non-generational mode. Because the Special Note requires knowledge that **remains applicable today**, this lesson uses Java 15 as the learning milestone while **clearly distinguishing versions**; it does not recommend legacy removed GC options for modern JDKs.

After this lesson, you will be able to:
- Correctly interpret **GC pause duration**, pause time fraction, percentiles, end-to-end request latency, and related safepoint measurements.
- Calculate **throughput** in work units/second and explain the CPU overhead of concurrent GC.
- Measure **heap used/committed/max**, live set, native/off-heap, and RSS/cgroup memory, instead of treating `-Xmx` as total process memory.
- Understand the trade-offs among **G1 / ZGC / Shenandoah / Parallel GC** based on goals, configuration, JDK, and real workloads.
- Use `-Xlog`, Java Flight Recorder (JFR), `MemoryMXBean`, and a program compiled with `javac --release 15` to demonstrate measurements.
- Design methodical A/B experiments, evaluate SLOs and resource costs, and avoid drawing conclusions from synthetic benchmarks.

## 2. What Is a Stop-the-World Pause?

GC reclaims Java heap memory that is no longer in use. Many collectors require certain **stop-the-world (STW)** phases: Java application threads (*mutator threads*) are temporarily paused so the JVM can perform or synchronize a collection step. **Pause duration** is the length of that pause.

Example timeline:

```text
Time ---------------------------------------------------->

Mutator  ======RUN====== [PAUSE 4 ms] ====RUN==== [PAUSE 1 ms] ===RUN===
GC                   concurrent work ----------- concurrent work

       |<---- application and GC may share CPU here ----->|
```

**Concurrent GC** tries to move as much work as possible to when application threads are running. This reduces the length of individual STW pauses, but still consumes CPU and may require headroom memory while the application continues allocating objects. "Concurrent" **does not mean never pausing at all**.

Distinctions to keep in mind:
- **A GC cycle** can consist of multiple short pauses along with a longer concurrent processing window. *Cycle duration* is not *pause duration*.
- **GC STW pause** is not identical to **every application latency spike**: JIT compilation, locks, I/O, CPU throttling, paging, OS scheduling, network, and other safepoints can also cause slowdowns.
- **A 2 ms pause** does not guarantee an HTTP request is delayed by only 2 ms: queuing and thread synchronization can amplify the impact at the service layer.
- **G1 `-XX:MaxGCPauseMillis`** is a *goal/heuristic*, **not a hard guarantee**; even a low-latency collector does not turn the JVM into a hard real-time system.
- If a workload does not allocate or the collector has not run within a short window, "seeing no GC pauses" **does not mean** the application has been proven safe at p99.99.

### Which Metrics Should Be Reported?

| Metric | Meaning | How to Use |
| --- | --- | --- |
| Pause count | Number of pause events measured in the window | Determine pause frequency |
| Pause p50 / p95 / p99 / p99.9 | Percentiles of pause duration | Read tail behavior; avoid looking only at the average |
| Pause max | Longest pause in the measurement interval | Useful for finding outliers; depends on sample size |
| Total GC pause time | Total time threads were paused due to GC in the interval | Estimate STW disruption |
| GC pause fraction | Total paused time / wall-clock observation time | An STW metric, **not total concurrent GC overhead** |
| Application p99 response latency | Percentile of **end-to-end** request processing time | User-facing SLO metric; cannot be substituted with GC p99 |

When collecting metrics across multiple threads or instances, explicitly record the **time window**, sample count, workload, collector configuration, and aggregation method; do not average separate p99 values and call the result the system-wide p99.

## 3. Percentiles, Averages, and the Tail Problem

Suppose there are **100 synthetic pause events**:
- 95 pauses of 1 ms;
- 4 pauses of 10 ms;
- 1 pause of 100 ms.

Sort them in ascending order and use the **nearest-rank percentile**: position `ceil(p × N / 100)`, 1-indexed.

Result:
- **p50 = 1 ms**;
- **p95 = 1 ms**;
- **p99 = 10 ms**;
- **max = 100 ms**;
- **mean = 2.35 ms**, because `(95×1 + 4×10 + 100)/100 = 2.35`.

Looking only at the mean of 2.35 ms can hide a 100 ms outlier. Looking only at p99 of 10 ms also **misses** the rarest event when the sample count is 100. When SLOs are strict, you must inspect p99.9, max, histograms, load levels, and a sufficiently large sample size.

Also note:
- **GC pause p99 is not request latency p99.** A single request may experience multiple pauses, or experience no GC at all and still be slow due to database/CPU.
- When the system records far more **requests** than pauses, the distributions of the two measured entities do not share the same denominator. Do not directly compare the two p99 values as if they were the same quantity.
- Percentile formulas have multiple variants (nearest-rank, interpolation, histogram approximation). State the method and tool clearly; when using histograms, verify tail accuracy.
- Insufficient samples can produce very noisy p99/p99.9 values. Compare across multiple runs rather than deciding from a handful of pauses.

## 4. Throughput: Useful Work Over Time

**Application throughput** is typically expressed as `requests/s`, `transactions/s`, `messages/s`, or `operations/s`:

```text
Throughput = number of completed units of work / measurement interval

Example: 1000 requests completed in 5 s:
Throughput = 1000 / 5 = 200 requests/s
```

The number of **started** requests is not the same as the number of **successfully completed** requests. When evaluating a system, report errors, timeouts, retries, and latency alongside throughput; a system returning errors quickly does not have good business throughput.

Some documentation also uses **mutator utilization** or percentage of non-STW time. For a predominantly STW collector, `T_mutator/(T_mutator + T_pause)` can illustrate the fraction of time threads are allowed to run. However, with **concurrent GC**, this is **insufficient** to account for GC cost:
- GC runs **concurrently** with the application, competing for CPU cores, memory bandwidth, and caches, and incurring write/read barriers.
- When CPU has a low quota or is throttled, background GC increases request processing time even when STW pauses are extremely short.
- Even when total STW pause time is near 0, **requests/s can still drop** or end-to-end p99 can degrade.

Measure **actual application throughput**, CPU utilization, allocation rate, and GC CPU/concurrent activity at **the same offered load, hardware, and CPU conditions**.

### Trade-Off Example

| Hypothetical Config | GC pause p99 | Throughput | Process peak RSS | Correct Conclusion |
| --- | ---: | ---: | ---: | --- |
| Config A | 3 ms | 8,000 req/s | 5.5 GiB | Prioritizes low GC pause, consumes more resources |
| Config B | 25 ms | 10,000 req/s | 3.8 GiB | Prioritizes throughput/footprint, higher pauses |

**All figures in this table are hypothetical for explanation**, not a G1/ZGC benchmark or a guarantee from any JDK. If the app SLO requires p99 response under 100 ms and B still meets it, B may save cost. If a real-time service cannot tolerate 25 ms pauses, A may be worth the extra cost. Base decisions on **real SLOs and budget**, not collector names.

## 5. Footprint: Heap Is Not Total Process Memory

Concepts that are frequently conflated:

| Metric | Interpretation | Note |
| --- | --- | --- |
| **Live set** | Total objects still alive after the corresponding collection | Depends on workload/retention; not synonymous with heap used at every instant |
| **Heap used** | Space in the Java heap currently occupied by objects considered in use | Rises/falls with allocation and GC; before GC it includes uncollected garbage |
| **Heap committed** | Memory the JVM has committed for the heap | Can exceed used; normally does not exceed max |
| **Heap max** / `-Xmx` | Maximum limit for the **Java heap** | Not the RSS/cgroup ceiling of the **entire JVM** |
| **Native/off-heap** | Direct buffers, thread stacks, metaspace, code cache, JNI/native allocations, GC metadata, etc. | Not fully covered by the Java heap |
| **Process RSS** | Resident Set Size reported by the OS for the process | Differs from committed and from virtual address-space size |
| **Container/cgroup memory** | System memory charged against the container/pod limit | May include page cache and memory categories accounted by cgroup; check peak |

**Do not assume:** `-Xmx4g` means a 4 GiB container limit is sufficient. The JVM also has stacks, native memory, metaspace, code cache, direct memory, GC memory, agents, JNI, libraries, and commit/return-to-OS behavior. In a container, actual peak RSS/cgroup memory determines whether it gets OOM-killed for exceeding the limit.

**Do not infer from `Runtime.totalMemory()` that it equals RSS.** `Runtime.totalMemory()` and `MemoryMXBean.getHeapMemoryUsage().getCommitted()` reflect the heap memory view; they do not fully measure native memory. Collectors differ in how they reserve/commit/return memory to the OS, and a large address-space reservation is not necessarily resident physical memory.

### Native Memory Tracking (NMT)

On supported HotSpot builds, it can be enabled at startup:

```bash
java -XX:NativeMemoryTracking=summary -Xms128m -Xmx256m \
  -XX:+UseG1GC GcTradeoffDemo --load 60000
```

While the JVM is running, use the JDK-bundled tool:

```bash
jcmd <pid> VM.native_memory summary
jcmd <pid> GC.heap_info
```

These commands describe **administrative tools with a real PID**, not part of a self-contained program run in one shell session; `<pid>` is a placeholder for the running Java process. Enabling NMT must be configured before the JVM starts and carries tracing-level overhead; NMT also does not replace reading **OS RSS/cgroup peak**. On Linux, you can inspect `/proc/<pid>/status` (`VmRSS`) and environment-specific cgroup memory metrics; on Windows, use the appropriate Process/Performance counters.

### Footprint Also Includes CPU and Reserve Capacity

Low-latency collectors typically move work from STW into concurrent phases. This may require:
- **CPU headroom** for GC to finish a cycle while mutators keep allocating.
- **Heap headroom** to hold live objects plus objects created during concurrent collection.
- Overhead for barriers/metadata and memory layout.

A collector with very short GC pauses that consumes heavy background CPU can still cause **allocation stalls** when the allocation rate outpaces memory reclamation under tight CPU/heap conditions.

## 6. Why Reducing Pauses Can Increase Cost

Imagine an application with a live set of about **1 GiB** allocating an additional **200 MiB/second**. A GC cycle performs most of its work concurrently over about **2 seconds**.

```text
Live objects                          ~ 1,000 MiB
New objects created in 2 seconds      ~   400 MiB
                                      -------------
Space needed for concurrent operation > 1,400 MiB
(excluding reserve, fragmentation, metadata, and collector differences)
```

**This is a mental estimation example, not a formal formula for calculating `-Xmx`.** In practice, some objects are reclaimed during execution, concurrent phase length varies, allocation rates have bursts, and different collectors manage generations/headroom differently. Therefore, use **measured** heap occupancy, allocation rate, GC cycle time, and stalls when sizing the heap.

If heap or CPU is too small:
- Concurrent collection cannot finish fast enough for the allocation rate.
- The collector must alter its strategy, increasing GC pressure, causing **allocation stalls**, or in severe cases leading to OOM.
- Small GC pause percentiles are **not enough** to conclude the application meets its SLO.

If the heap is very large:
- There is more headroom and collection frequency may drop.
- However, RSS/committed/cgroup peak may rise, increasing infrastructure cost.
- Certain heap size changes can affect locality, caches, and different collection phases.

**Do not choose "the biggest heap possible"** without measuring real memory cost and container limits. You must optimize **latency + throughput + footprint + reliability** within budget.

## 7. G1, ZGC, Shenandoah, and Parallel GC in Proper Version Context

| Collector | Primary Goal | Strengths | What to Measure / Trade-Offs |
| --- | --- | --- | --- |
| **G1** | Balance pause/throughput with region-based collection | Common HotSpot default; provides pause targets and rich heuristics | Still has STW evacuation pauses; some Full GC or humongous allocation cases worsen the tail |
| **ZGC** | Very low pauses with most work concurrent | Suits pause-sensitive workloads and large heaps; pause length has low dependence on heap size | Background GC CPU, heap headroom, stalls under overload, and footprint under cgroups |
| **Shenandoah** | Low-pause concurrent collection | Moves significant work out of STW; useful where supported by the distribution | CPU/barrier overhead, workload, and specific collector mode; not present in every JDK build |
| **Parallel GC** | High throughput for batch jobs | Simpler, can be efficient when pauses are tolerable | STW collections can be longer; unsuitable for all latency SLOs |

**Historical milestones with practical relevance today:**
- **Java 15:** ZGC became production (JEP 377); Shenandoah became production (JEP 379). This is the milestone where they appeared in the Java 15 module, **which does not mean the algorithms and options remained identical in all later JDKs**.
- **JDK 21:** Generational ZGC was introduced.
- **JDK 23:** Generational ZGC became the default mode.
- **JDK 24+:** Non-generational ZGC was removed; **do not instruct enabling legacy non-generational flags on modern JDKs**. Use `-XX:+UseZGC` with documentation matching your JDK version.
- **G1** remains the default collector in common HotSpot guidance. On other JVMs or specialized JDK builds, verify which collectors are actually supported.
- **Shenandoah** is an option whose build/OS/platform availability must be verified. Do not write documentation assuming every JDK accepts `-XX:+UseShenandoahGC`.

Choose a collector based on **SLOs and empirical results**:
- If a real service's p99/p99.9 is dominated by GC pauses, consider evaluating **ZGC/Shenandoah**.
- If you need a balance of throughput, resources, and target pauses in tens/hundreds of ms, start with **G1**.
- If an offline batch job maximizes task completion rate and tolerates STW pauses, try **Parallel GC**.
- If high tail latency comes from DB, lock contention, or CPU quota, switching collectors may **not** solve the problem.

### Do Not Confuse the MaxGCPauseMillis Target with an SLA

With G1 you can set:

```bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=100 \
  -Xms128m -Xmx256m GcTradeoffDemo --load 60000
```

The 100 ms figure is a **hint/goal** for G1 to adjust the scope of pause work, not a hard upper bound. A very low target can sometimes force GC to collect more frequently, reducing throughput or increasing overhead. Test with reasonable values and **re-measure**, rather than applying one nice-looking number to every application.

## 8. Collecting Real GC Pauses with Unified Logging and JFR

### 8.1. Unified JVM Logging

In HotSpot Java 15+:

```bash
java -XX:+UseG1GC -Xms128m -Xmx256m \
  '-Xlog:gc*,safepoint=info:file=gc-g1.log:uptime,level,tags' \
  GcTradeoffDemo --load 60000
```

The command produces logs containing GC phases and related safepoint events, such as `Pause Young`, `Pause Full`, duration, and heap before/after; the level of detail depends on the collector/JDK. The command above has been tested with G1 on a modern JDK and the log file is created. On Windows PowerShell, you can also wrap the entire `-Xlog:...` value in double quotes.

To compare another collector, swap in the appropriate GC flag and a **separate log file name**:

```bash
java -XX:+UseZGC -Xms128m -Xmx256m \
  '-Xlog:gc*,safepoint=info:file=gc-zgc.log:uptime,level,tags' \
  GcTradeoffDemo --load 60000

# Run only if the JDK/build actually supports Shenandoah:
java -XX:+UseShenandoahGC -Xms128m -Xmx256m \
  '-Xlog:gc*,safepoint=info:file=gc-shenandoah.log:uptime,level,tags' \
  GcTradeoffDemo --load 60000
```

**These are observation commands**, not a fair single-run benchmark suite. Phase names and GC tags differ across G1, ZGC, Shenandoah, and JDK versions. Do not hardcode parsing only the string `Pause Young` and treat it as all GC pauses for every collector.

**Operational note:** `gc*` can generate large logs. Use proper file rotation/log retention, measure logging overhead, avoid logging sensitive information, and do not leave extremely verbose debug logging enabled continuously without evaluating the cost.

### 8.2. Java Flight Recorder (JFR)

JFR is a JVM observability tool supported in both modern JDKs and Java 15. You can start a recording with:

```bash
java -XX:+UseG1GC -Xms128m -Xmx256m \
  -XX:StartFlightRecording=filename=gc-g1.jfr,settings=profile,dumponexit=true \
  GcTradeoffDemo --load 60000

jfr print --events jdk.GCPhasePause,jdk.GarbageCollection gc-g1.jfr
```

Events such as `jdk.GCPhasePause` contain `duration`, `gcId`, and phase name; `jdk.GarbageCollection` contains cycle information. Use JFR or analysis tools compatible with your actual JDK to compute pause distributions and correlate them with application latency, CPU, and allocations. **Do not treat the full duration of a concurrent GC cycle as pause duration.**

JFR has sampling settings and overhead; compare test runs using **the same instrumentation configuration**. Newer JDK versions may provide more convenient summary commands; do not place options introduced only in JDK 25 into commands claimed to be Java 15-compatible.

### 8.3. What Counts as Evidence That GC Causes Slow Requests?

A sound analysis workflow:

1. Collect **request latency histograms/traces** and throughput with timestamps.
2. Collect **GC pause events, safepoints, allocations, CPU usage, and heap pressure** over the same time window.
3. Correlate slow request timestamps against pause/safepoint timestamps and scheduler/CPU throttling states.
4. If spikes do not coincide with GC or GC pauses are tiny, investigate **I/O, lock contention, queuing, DB, JIT, paging, and CPU** before blaming the collector.

Two charts rising together do not prove causality by themselves. Re-run with controlled changes and verify whether tail latency and error rate improve consistently.

## 9. Two-Mode Java 15 Program: Deterministic Math and Measurement Workload

The goal of this example is to **distinguish measurement formulas** from **real experiments**:
- `--math` creates **100 synthetic pause samples** to explain nearest-rank percentiles and throughput. Stdout is **deterministic**; these are not JVM-generated GC events.
- `--load N` allocates byte arrays into a ring buffer, measures loop elapsed time, percentiles of **loop operation times**, and heap used/committed/max via `MemoryMXBean`, plus `GarbageCollectorMXBean` names/counts/times. This is a **workload to generate GC/logs and learn the API**, **not a benchmark for drawing conclusions about GC pauses or production performance**.

Save with the exact filename **`GcTradeoffDemo.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.Arrays;
import java.util.Locale;

public final class GcTradeoffDemo {
    private static volatile long sink;

    public static void main(String[] args) {
        if (args.length == 0 || "--math".equals(args[0])) {
            deterministicExample();
        } else if ("--load".equals(args[0])) {
            int operations = args.length >= 2
                    ? Integer.parseInt(args[1]) : 60000;
            if (operations < 1000 || operations > 1000000) {
                throw new IllegalArgumentException(
                        "operations must be 1000..1000000");
            }
            allocationExample(operations);
        } else {
            throw new IllegalArgumentException(
                    "Usage: GcTradeoffDemo [--math | --load N]");
        }
    }

    private static void deterministicExample() {
        long[] syntheticPauseMs = new long[100];
        Arrays.fill(syntheticPauseMs, 1);
        for (int i = 95; i < 99; i++) {
            syntheticPauseMs[i] = 10;
        }
        syntheticPauseMs[99] = 100;
        Arrays.sort(syntheticPauseMs);
        System.out.println("synthetic samples: " + syntheticPauseMs.length);
        System.out.println("p50 pause (ms): " + percentile(syntheticPauseMs, 50));
        System.out.println("p95 pause (ms): " + percentile(syntheticPauseMs, 95));
        System.out.println("p99 pause (ms): " + percentile(syntheticPauseMs, 99));
        System.out.println("max pause (ms): " + syntheticPauseMs[99]);
        System.out.printf(Locale.ROOT, "mean pause (ms): %.2f%n",
                Arrays.stream(syntheticPauseMs).average().orElse(0.0));
        System.out.println("1000 requests / 5 seconds: "
                + (1000 / 5) + " req/s");
    }

    private static void allocationExample(int operations) {
        final byte[][] ring = new byte[256][];
        final long[] operationNanos = new long[operations];
        final long start = System.nanoTime();
        for (int i = 0; i < operations; i++) {
            long startOperation = System.nanoTime();
            byte[] data = new byte[4096 + (i % 8) * 256];
            data[0] = (byte) i;
            ring[i % ring.length] = data;
            operationNanos[i] = System.nanoTime() - startOperation;
        }
        final long elapsed = System.nanoTime() - start;
        long checksum = 0L;
        for (byte[] value : ring) {
            if (value != null) {
                checksum += value[0];
            }
        }
        sink = checksum;

        Arrays.sort(operationNanos);
        MemoryUsage heap = ManagementFactory
                .getMemoryMXBean().getHeapMemoryUsage();
        System.out.println("operations: " + operations);
        System.out.printf(Locale.ROOT, "throughput (ops/s): %.1f%n",
                operations * 1_000_000_000.0 / elapsed);
        System.out.printf(Locale.ROOT, "loop p99 (us): %.1f%n",
                percentile(operationNanos, 99) / 1000.0);
        System.out.printf(Locale.ROOT,
                "heap used/committed/max (MiB): %.1f / %.1f / %.1f%n",
                mib(heap.getUsed()), mib(heap.getCommitted()),
                mib(heap.getMax()));
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.println("collector: " + gc.getName()
                    + " count=" + gc.getCollectionCount()
                    + " timeMs=" + gc.getCollectionTime());
        }
        if (sink == Long.MIN_VALUE) {
            System.out.println("unexpected checksum");
        }
    }

    private static double mib(long bytes) {
        return bytes / (1024.0 * 1024.0);
    }

    private static long percentile(long[] sorted, int percent) {
        if (sorted.length == 0 || percent < 1 || percent > 100) {
            throw new IllegalArgumentException("invalid sample/percentile");
        }
        int rank = (int) Math.ceil(sorted.length * percent / 100.0);
        return sorted[rank - 1];
    }
}
```

### 9.1. Compiling and Running Math Mode

```bash
javac --release 15 GcTradeoffDemo.java
java GcTradeoffDemo --math
```

**Exact stdout, compiled and verified:**

```text
synthetic samples: 100
p50 pause (ms): 1
p95 pause (ms): 1
p99 pause (ms): 10
max pause (ms): 100
mean pause (ms): 2.35
1000 requests / 5 seconds: 200 req/s
```

These are **100 synthetic samples**, not ZGC or G1 measurements. The value `mean=2.35` is calculated from this exact simulated dataset.

### 9.2. Running Allocation Mode

```bash
java -XX:+UseG1GC -Xms128m -Xmx256m GcTradeoffDemo --load 60000
```

Stdout **depends on machine, JDK, CPU, heap, and JIT**. One verified run on a modern JDK produced output of the following form:

```text
operations: 60000
throughput (ops/s): 1792794.8
loop p99 (us): 2.9
heap used/committed/max (MiB): 45.1 / 130.0 / 256.0
collector: G1 Young Generation count=4 timeMs=3
collector: G1 Concurrent GC count=0 timeMs=0
collector: G1 Old Generation count=0 timeMs=0
```

**This is output from one specific run, not a target that must match**: throughput, heap, and collector names/counts/times can differ greatly across JDKs. On modern JDKs, additional GC MXBeans may appear; `getCollectionCount()` or `getCollectionTime()` may return `-1` if the collector does not provide the corresponding metric. With concurrent collectors, these MXBean statistics **should not be mechanically interpreted as total STW pause duration**.

**Crucially important:** `loop p99 (us)` measures Java loop operation duration using `System.nanoTime()`, including measurement overhead and environmental effects. It is **NOT GC pause p99**. To measure real GC pause p99, use `-Xlog`/JFR and aggregate from the corresponding pause events.

### 9.3. Why This Example Must Not Be Used to Rank Collectors

This loop is short, runs while JIT compilation/warmup is occurring, retains only a small ring buffer, and does not simulate real application traffic, queuing, I/O, or live set. Running G1 once and ZGC once for a few tens of milliseconds can be dominated by startup, initialization, OS scheduling, and instrumentation rather than long-term collector behavior.

The program only illustrates **how to measure** and generates a few GC events for learning logs. It is not positioned as a JMH benchmark, production load test, or standard workload. Meaningful metrics for choosing a GC must come from the **real application/load** or a benchmark designed with warmup, forks, repeated trials, resource limits, and sufficiently long intervals.

## 10. Designing Comparable G1 / ZGC / Shenandoah Experiments

A meaningful GC comparison must hold all other conditions as identical as possible.

**Step 1 — Define SLOs and budgets.** For example: the application must achieve request p99 ≤ 80 ms at 3,000 req/s, error rate below a threshold, and container peak ≤ 4 GiB with 2 CPU cores. **This is an illustrative SLO**, not a universal rule.

**Step 2 — Choose a representative workload.** Include request mix, read/write ratio, payload size, allocation rate, retained live set, bursts, cache/DB events, connection count, and warm vs cold cache. Avoid choosing only a small byte-allocation loop.

**Step 3 — Fix the environment.** Same JDK version/build/vendor, CPU quota, RAM/cgroup limit, heap `-Xms/-Xmx`, workload generator, thread count, runtime config, and run duration. Comparing Java 15 with Java 25 is a **JDK version + collector** experiment, not a collector-only comparison.

**Step 4 — Warmup and steady state.** Allow a sufficiently long JIT/class-loading warmup phase; measure at steady state over clear intervals, including load ramp-up and spikes to observe tails and stalls.

**Step 5 — Measure all three axes:**

| Category | What to Collect |
| --- | --- |
| Pause/latency | GC pause p50/p95/p99/p99.9/max; request p95/p99/p99.9, queue delay, safepoints |
| Throughput/CPU | Completed successful requests/s, GC CPU, app CPU, throttling, allocation MB/s, error rate |
| Footprint | Live set, heap used/committed/max, non-heap, native, process RSS, cgroup peak, allocation stalls |
| Stability | GC failure, Full GC, OOM/OOM kill, tail under spikes, warm/cold behavior, startup |
| Cost | CPU cores and memory limit that must be provisioned/reserved to meet the SLO |

**Step 6 — Repeat and report distributions.** Run multiple independent trials, use fixed time intervals, and report trial-level medians/p95 as well as any anomalous runs. Do not cherry-pick the best run or a partial chart.

**Step 7 — Experiment in order.** Start with the default GC and a reasonable heap; if SLOs are not met, identify the bottleneck (heap pressure, humongous objects, allocation hot spots, OS throttling, native memory). Change **one parameter group per iteration** and re-measure. Do not enable dozens of poorly understood options just because you saw them on a forum.

**Step 8 — Decide using the Pareto frontier.** A configuration is considered good if no other configuration has **both** lower latency **and** higher throughput **and** lower footprint under equivalent conditions. Pick the balance point according to SLOs, safety margin, and operational cost.

## 11. Troubleshooting Scenarios

### 11.1. Good GC Pauses, Poor API p99

**Symptom:** `jdk.GCPhasePause` is typically 1–2 ms; HTTP p99 is 700 ms.

**Do not conclude:** "ZGC is ineffective, switch collectors immediately." Check request traces, thread dumps, CPU saturation, cgroup throttling, blocking I/O, DB queries, lock contention, connection pools, and queue lengths. If request p99 does not correlate with pause timestamps, most of the latency may not come from GC.

**Action:** compare load/RPS at the same error rate and CPU. Reducing GC pauses may have value, but it will not solve the primary bottleneck.

### 11.2. High Throughput, Occasional Very Long GC Pauses

**Symptom:** a batch job processes many records/s, but experiences 0.5–2 second STW pauses.

**Question:** is there a per-request latency SLO, or can the batch tolerate periodic slowdowns? If it is a batch job, high throughput may matter more than short pauses. If it is an interactive service, a few long pauses can trigger timeout errors and queue buildup.

**Action:** inspect Full GCs, heap pressure, and allocation rate; evaluate G1/ZGC and GC logs with the same dataset and workload, without treating a low `MaxGCPauseMillis` as a hard guarantee.

### 11.3. Low GC Pauses, Container Gets OOM-Killed

**Symptom:** `-Xmx3g`, cgroup limit 3.5 GiB, GC logs show clean pauses, yet the process is killed.

**Possible cause:** committed heap + thread stacks + direct buffers + metaspace + code cache + GC/native allocations + container environment collectively exceed the budget.

**Action:** measure process RSS/cgroup peak and NMT where possible, and adjust heap/native/container budgets. Do not look solely at heap used or increase `-Xmx` just because pauses look small.

### 11.4. Concurrent GC Cannot Keep Up with Allocation Rate

**Symptom:** allocation rate spikes, GC CPU runs continuously, heap stays nearly full, throughput drops, and allocation stalls appear.

**Action:** curb allocations, reduce retained objects, ensure CPU quota/headroom, increase heap reasonably within the memory budget, and consult the tuning guide for your exact JDK/version. If every heap increase pushes RSS past the container limit, change the workload/architecture rather than just picking a "stronger GC".

### 11.5. Java 15 and Java 25 Produce Different Results

**Symptom:** using the same `-XX:+UseZGC`, GC logs and throughput differ noticeably.

**Explanation:** the collector implementation has changed. Java 15 ZGC is non-generational, while JDK 24+ only has Generational ZGC. This comparison simultaneously changes the JDK, collector implementation, compiler, runtime, and defaults; you cannot attribute all variation to a single flag.

## 12. Common Misinterpretation and Tuning Mistakes

1. **"Pause p99 = request latency p99."** False: different quantities and sample sets.
2. **"Total GC cycle time is total application pause time."** False for concurrent collectors; measure actual STW phases.
3. **"Smallest GC pause means best GC."** Insufficient: throughput, footprint, stability, and cost matter.
4. **"GC count/time from MXBean is always exact pause time."** False: semantics can differ across collectors, many metrics are unsupported (`-1`), or include other activities.
5. **"Same `-Xmx` means same footprint."** False: committed heap, live set, and native memory can differ.
6. **"Setting Xmx equal to the container limit is safe."** False: native/off-heap, stacks, code cache, metadata, and OS accounting remain.
7. **"Just setting `-XX:MaxGCPauseMillis=10` guarantees all GC pauses ≤ 10 ms."** False: this is an advisory target, not a hard deadline.
8. **"Concurrent GC uses no CPU while the app runs."** False: it competes for CPU/memory bandwidth with the app.
9. **"A short run with `System.nanoTime` suffices to rank G1 and ZGC."** False: warmup, repeated trials, and representative workloads are required.
10. **"A p99 computed from very few GC events is stable."** False: tail percentiles need sufficient data, especially p99.9.
11. **"Heap used before GC equals live set."** False: it includes uncollected dead objects.
12. **"Java 15 ZGC and JDK 25 ZGC are identical."** False: generational mode replaced non-generational mode in JDK 24.
13. **"Seeing a huge VSZ means the JVM used all RAM."** False: virtual address reservation is not RSS/physical resident memory.
14. **"GC logs alone explain every latency cause."** False: request tracing, CPU, I/O, locks, and JFR/safepoints are also needed.
15. **"No need to watch throughput when tuning for low latency."** False: concurrent GC CPU usage can cause requests to queue up.
16. **"Increasing heap always lowers cost."** False: it may reduce GC pressure, but increases footprint and RAM cost; measure it.
17. **"Identical heap size guarantees fair comparison everywhere."** Insufficient: live set, CPU quota, native allocations, JDK, and collector mode must match.
18. **"Shenandoah is always present in every JDK."** False: verify build/OS and flag support.
19. **"No need to measure during load spikes, only steady state."** False: tail SLOs can break during bursts/CPU throttling.
20. **"Call `System.gc()` between requests to keep latency low."** Do not do this. Forced full/explicit GC can create pauses and distort workloads; do not use it as arbitrary periodic tuning.

## 13. Self-Check Exercises (with Answers)

**Question 1.** GC has 100 pauses: 95 × 1 ms, 4 × 10 ms, 1 × 100 ms. Compute p95, p99, max, and mean using nearest-rank.

**Answer:** p95 = **1 ms**, p99 = **10 ms**, max = **100 ms**, mean = **2.35 ms**. p99 does not reflect the largest outlier when N=100.

**Question 2.** Two collectors produce GC pause p99 of 2 ms and 20 ms respectively, yet request p99 is 500 ms for both. Should you claim collector 2 makes requests 10× slower?

**Answer:** **No.** GC pause and request latency are two different distributions. You must correlate traces, CPU, I/O, and latency components at the same load level before concluding causality.

**Question 3.** A service must complete 3000 requests/s. Config A has tiny pauses but only achieves 2500 req/s; B has larger pauses but achieves 3500 req/s and still meets the request latency SLO. Which do you choose?

**Answer:** Provided other conditions fit and B still meets the tail SLO and footprint limits, **B may be better**. Low pauses do not replace the throughput requirement.

**Question 4.** Setting `-Xmx4g` inside a container with a 4 GiB limit—is the JVM guaranteed not to be OOM-killed?

**Answer:** **No.** Xmx only limits the Java heap; native/off-heap, stacks, metaspace, code cache, GC metadata, and cgroup accounting also consume memory.

**Question 5.** A collector has a 0.5 ms GC pause p99, but requires very high concurrent GC CPU when the CPU quota is only 1 core. Can it slow down the API?

**Answer:** **Yes.** GC competes for CPU with the application, which can increase queuing, reduce throughput, or cause allocation stalls; measure CPU, throttling, and request p99.

**Question 6.** Does setting `-XX:MaxGCPauseMillis=20` for G1 guarantee every pause is under 20 ms?

**Answer:** **No.** It is a heuristic goal, not a hard real-time upper bound.

**Question 7.** What does the variable `loop p99 (us)` in the demo measure?

**Answer:** The duration of one allocation/ring-write loop iteration measured with `nanoTime()`, **not GC pause p99**. GC pauses must be obtained from JFR/GC logs.

**Question 8.** If you see a GC cycle lasting 200 ms on ZGC while pause events are only a few ms, should you report pause = 200 ms?

**Answer:** **No.** A GC cycle can include concurrent phases while the app continues running; only STW phases are pauses.

**Question 9.** Why do two charts both say "heap 2 GiB" while RSS differs?

**Answer:** They may have the same `-Xmx` yet differ in committed heap, native allocations, thread stacks, code cache, GC metadata, memory-mapping, and OS accounting. Measure RSS/cgroup directly rather than inferring from max heap.

**Question 10.** Can Java 15 low-latency ZGC figures be used to directly predict `-XX:+UseZGC` behavior on JDK 25?

**Answer:** **No.** Java 15 used a non-generational design, whereas JDK 24+ only has Generational ZGC; you need documentation and benchmarks for the exact version.

**Question 11.** A service runs only an overnight batch job with no waiting users. Why is Parallel GC still worth testing?

**Answer:** If jobs/hour is the priority and pauses are acceptable, Parallel GC can offer suitable throughput and cost; decide from the real workload, not from a collector's "low latency" label.

**Question 12.** What must be controlled before comparing collectors?

**Answer:** Keep the same JDK/build, CPU/RAM quotas, heap settings, workload and live set, warmup/measurement durations, and instrumentation; collect request latency, throughput, CPU, peak memory, and GC pauses; run multiple trials.

**Pass Criteria:** You can explain **pause time – throughput – footprint** as three distinct axes, compute p99 on the right sample set, avoid treating loop microbenchmarks as production results, choose appropriate GC/JFR observation commands, and design controlled collector comparisons.

## 14. Official and Current Documentation

- [JEP 377 – ZGC: A Scalable Low-Latency Garbage Collector (Production)](https://openjdk.org/jeps/377): ZGC production milestone starting in Java 15.
- [JEP 379 – Shenandoah: A Low-Pause-Time Garbage Collector (Production)](https://openjdk.org/jeps/379): Shenandoah production milestone in Java 15.
- [JEP 439 – Generational ZGC](https://openjdk.org/jeps/439): new generational ZGC introduced after Java 15.
- [JEP 474 – ZGC: Generational Mode by Default](https://openjdk.org/jeps/474): default change in JDK 23.
- [JEP 490 – ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): removal of the legacy ZGC mode in JDK 24.
- [Oracle JDK 25 – G1 Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): pause goal, throughput, concurrent overhead, and default collector.
- [Oracle JDK 25 – G1 Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html): guidance on reading GC logs and tuning pause goals against throughput risks.
- [Oracle JDK 25 – Z Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/z-garbage-collector.html): generational ZGC, heap headroom, and currently applicable low-latency mechanisms.
- [Oracle JDK 25 – Parallel Collector](https://docs.oracle.com/en/java/javase/25/gctuning/parallel-collector1.html): throughput-oriented collector and heap/pause goals.
- [Oracle JDK 17 – Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/17/troubleshoot/troubleshoot-performance-issues-using-jfr.html): `jdk.GCPhasePause`, computing total pauses, and distinguishing GC cycle from pause.
- [Java SE 25 – GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): `getCollectionCount()`, `getCollectionTime()`, and `-1` when unsupported.
- [Java SE 25 – MemoryMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap/non-heap management metrics.
- [Java SE 25 – MemoryUsage](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryUsage.html): used/committed/max and their applicability conditions.
- [Java SE 25 – java launcher, `-Xlog` and JFR options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): version-appropriate JVM command options.
- [OpenJDK – Unified JVM Logging (JEP 158)](https://openjdk.org/jeps/158): log tags/levels/output decorators mechanism.
- [OpenJDK – Native Memory Tracking](https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html): HotSpot native memory tracking by configuration and tool overhead.

**Remember:** **Low GC pause** is an important goal, but **it does not mean fast requests, high throughput, or low RAM usage**. To choose or tune a GC, simultaneously measure **pause percentiles + application throughput/latency + heap/native/RSS footprint** under the same workload, CPU, and JDK version; decide only after verifying real SLOs and resources.