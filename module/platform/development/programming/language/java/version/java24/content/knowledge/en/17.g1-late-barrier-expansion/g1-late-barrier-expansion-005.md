# Evaluating G1 Workloads with GC Logs and Performance Metrics

> **Currency scope — November 29, 2026.** [JEP 475 — Late Barrier Expansion for G1](https://openjdk.org/jeps/475) was **officially integrated in JDK 24**; it is an **internal HotSpot C2 JIT enhancement**, not a preview API, and requires no separate `late barrier` option from applications. This guide prioritizes practical evaluation workflows on **JDK 25 LTS or JDK 27**, using **Unified JVM Logging, JDK Flight Recorder (JFR), `jcmd`, and current application metrics**. Do not rely on legacy GC logging flags such as `-XX:+PrintGCDetails` as primary guidance.

## 1. Questions an Evaluation Must Answer

**G1 (Garbage-First GC)** is the default garbage collector on common HotSpot server configurations, balancing throughput with a *pause-time goal*. A new JDK release can improve the JIT, GC, libraries, thread scheduling, and runtime together. Consequently, when evaluating a workload running G1, it is **not enough** merely to observe that the application seems “faster” or the GC log has “fewer lines.”

A sound evaluation answers:

1. **Correctness:** does the new version execute the same business logic without `OutOfMemoryError`, data corruption, or semantic drift?
2. **Startup and warm-up:** how long does it take to reach readiness and stable throughput; how much CPU and memory are spent during C2 compilation?
3. **Throughput:** how many requests/s or operations/s are sustained at representative load after stabilizing?
4. **Latency:** do request p50/p95/p99, **GC pauses**, and safepoints satisfy your SLOs?
5. **Memory:** what do allocation rate, heap occupancy, RSS, Full GC count, and old/humongous region trends look like?
6. **Attribution:** are differences driven by the JDK build, heap changes, workload shifts, compiler warm-up, or logging overhead rather than a single JEP?

### Three Observation Tool Groups

| Group | Tools | Type of evidence |
|---|---|---|
| **GC / safepoint** | `-Xlog:gc*,safepoint=info`, `-Xlog:gc*=debug` | GC type, duration, memory before/after, pause phases, CPU in pauses, humongous regions, full collections. |
| **Runtime / compiler** | JFR, `jcmd`, `jstat` (as needed) | CPU, heap, allocation, JIT compilation/code cache, timestamped JVM events. |
| **Application / OS** | Load generator, service metrics, OS/container telemetry | RPS/ops/s, request latency, error rate, readiness, process CPU, RSS, cgroup memory/CPU throttling. |

**The goal of this lesson** is to build a **workload + logs + metrics** correlation workflow sufficient to decide whether to stay on default G1, tune sensible bounds, or investigate another bottleneck.

## 2. What Does JEP 475 Change—and What Does It Not Change?

### 2.1. What Are G1 Barriers?

While an application runs, G1 needs to track object references relevant for identifying live memory and managing relationships across heap regions.

**Barriers** are inserted by the JVM/JIT around certain reference accesses/writes to maintain information required by the collector. Broadly:

- **Pre-write barriers** preserve data needed for *snapshot-at-the-beginning* (SATB) concurrent marking when applicable.
- **Post-write barriers** support recording reference updates—especially cross-region relationships—so G1 can update tracking structures like the card table and remembered sets.
- Not **every** assignment runs the same barrier sequence: the JIT can prove certain steps unnecessary or optimize based on context.

```text
Java: olderNode.child = newlyAllocatedNode;
               |
               v
    C2 represents the object reference write
               |
               v
    IR analysis / optimization
               |
               v
    Insert / expand barrier logic during code emission
               |
               v
    Machine instructions + G1 bookkeeping when needed
```

In the older implementation, much of the barrier logic was **expanded early in the C2 intermediate representation (IR)**. Those complex barrier nodes had to pass through multiple optimization passes, increasing compiler processing cost.

**JEP 475** moves **barrier expansion** to a **later stage** in C2, keeping the IR leaner and easier to optimize across most of the compilation pipeline. According to [Inside Java — Performance Improvements in JDK 24](https://inside.java/2025/03/19/performance-improvements-in-jdk24/), a notable observed benefit is reduced **time and memory spent on C2 compilation**, especially during **startup/warm-up**.

### 2.2. Conclusions You Must Not Draw

| Claim | Accurate assessment |
|---|---|
| “JEP 475 is a new GC algorithm.” | **False.** G1 is still G1; the change lies mainly in how **C2 JIT implements barriers**, not replacing the collector or heap structure. |
| “JEP 475 guarantees shorter GC pauses everywhere.” | **No guarantee.** G1 pauses depend on heap/live-set size, evacuation, remembered sets, reference processing, CPU, heap config, and workload. |
| “You can toggle JEP 475 with an application flag to A/B test it.” | **Not a recommended user-facing tuning flag.** Isolating that compiler change requires specialized comparison builds, not flipping `-XX:+UseG1GC`. |
| “Interpreter/C1 workloads get the same C2 benefit as C2-heavy apps.” | **No.** Impact depends on compilation tier and how much code C2 optimizes. |
| “GC logs will directly print ‘late barrier expansion = X ms’.” | **No.** GC logs report collector activity; measuring C2 compile-cost reductions requires JFR/compiler telemetry or warm-up benchmarks. |
| “JDK 25 and JDK 27 differ mainly because of JEP 475.” | **Wrong attribution.** Both already include JEP 475; other changes between JDK releases drive differences. |

Because only **currently applicable** guidance should be used, this lesson treats JEP 475 as **architectural context**. When upgrading, the right practice is **measuring end-to-end on supported JDKs**, not hunting for internal flags or trying to recreate pre-Java 24 compiler pipelines in production.

## 3. What GC Logs Show—and What They Do Not Show

### Common G1 Log Lines

With Unified Logging, a snippet of G1 output might look like this (**purely illustrative numbers, not a real benchmark**):

```text
[0.410s][info][gc] Using G1
[5.102s][info][gc,start] GC(7) Pause Young (Normal) (G1 Evacuation Pause)
[5.113s][info][gc,heap] GC(7) Eden regions: 78->0(65)
[5.113s][info][gc,heap] GC(7) Survivor regions: 7->10(11)
[5.113s][info][gc,heap] GC(7) Old regions: 29->31
[5.113s][info][gc] GC(7) Pause Young (Normal) (G1 Evacuation Pause) 230M->86M(512M) 11.200ms
[5.113s][info][gc,cpu] GC(7) User=0.06s Sys=0.01s Real=0.01s
```

**How to read this:**

- `GC(7)` is the **GC event ID**, tying related lines to the same collection; it is not a request sequence number.
- `Pause Young` is a **stop-the-world (STW)** young-generation collection; `Pause Young (Mixed)` (when present) also reclaims some old regions.
- `230M->86M(512M)` indicates **heap used before → after GC (JVM heap size at that point)**; it is **not total process RSS**.
- `11.200ms` is the duration of that pause; it is **not p99**, nor total GC time across the run.
- `User/Sys/Real` are user/kernel CPU time and elapsed wall time of **GC workers during the pause**. When GC runs in parallel, `User` can **exceed `Real`** without any error.

### Signals to Look For Before Tuning

| Log signal | Investigation direction |
|---|---|
| Frequent `Pause Young (Normal)` | High allocation rate, young-gen/heap sizing, or short-lived object churn. |
| Long `Pause Young (Mixed)` | Evacuation handling old regions as well; inspect `gc+phases` and live set. |
| `Pause Full (G1 Compaction Pause)` | Serious condition to investigate; often old-generation pressure, allocation/evacuation failure, or `System.gc()`. |
| `to-space exhausted` / `Evacuation Failure` | Insufficient space to relocate objects; inspect heap occupancy, live set, pinning/humongous objects, allocation speed. |
| Large `Humongous regions: X->Y` | Very large objects spanning multiple regions, adding fragmentation and marking pressure. |
| High `Scan Heap Roots` / `Merge Heap Roots` | Significant remembered-set/card scanning; may reflect heavy cross-region reference updates. |
| Long or frequent `Concurrent Mark Cycle` | Large old/live set, allocation pressure, or insufficient CPU for background GC work. |
| `gc,cpu`: high `Sys` or `Real` far exceeding CPU work | Suspect OS overhead, page faults, contention, log I/O, or container CPU throttling. |

**Note:** exact GC phase names and log formats can change across JDK releases; logs are **not an immutable API**. When building automated log parsers, version your parser, archive raw logs, and test against your exact JDK/vendor.

## 4. Designing Proper Measurements Before Optimizing

GC logs are **one piece of evidence among many**. Concluding from a single log easily misleads when workloads differ, warm-up is incomplete, CPU is throttled, or other JVM flags interfere.

### Minimum Metric Matrix

| Category | Metric | How to collect | Meaning |
|---|---|---|---|
| **Business outcome** | Throughput (`requests/s`, `ops/s`); error rate | Load generator and application metrics | **Actual** processing capacity under the same load. |
| **Latency** | Request p50/p95/p99/p99.9, timeouts | Service / load-test histograms | SLO compliance, including non-GC wait times. |
| **GC latency** | Pause p50/p95/p99/max, STW event count | Parse `-Xlog:gc*` or JFR GC pause events | Collector frequency and tail latency. |
| **GC cost** | Total pause duration / wall-clock, GC CPU, concurrent work | GC logs, JFR, OS metrics | GC cost relative to runtime; separate STW and concurrent work. |
| **Memory** | Allocation `bytes/s`, heap before/after, live set, old/humongous occupancy | JFR, GC logs, `jcmd GC.heap_info` | Allocation rate and heap pressure. |
| **Runtime / compiler** | Compiler CPU/time, compilation count, code cache, warm-up time | JFR compilation events, `jcmd Compiler.codecache`, CPU telemetry | Especially important when checking effects related to **JEP 475**. |
| **Process / OS** | CPU utilization, RSS, container memory, CPU throttling | OS/cgroup/container metrics | Distinguishes GC/JIT bottlenecks from infrastructure limits. |
| **Deployment** | Startup / time to ready / first-request latency | Readiness probes and timestamps | Measures impact from launch to serving traffic. |

### Variables to Hold Constant Across Runs

1. **Same workload:** data, endpoint mix, request rate/concurrency, payloads, read/write ratio, and ramp-up profile.
2. **Same resources:** CPU quota, RAM, NUMA/architecture, OS, container base image, cgroup limits, I/O subsystem, and background tasks.
3. **Same application:** dependencies, feature flags, DB/cache configuration, dataset, JVM arguments, and monitoring/tracing agents.
4. **Same collector:** pass `-XX:+UseG1GC` explicitly across test runs instead of assuming defaults, especially across vendors/runtimes.
5. **Same heap:** start with fixed `-Xms`/`-Xmx` to reduce noise; evaluate elastic production sizing in a separate experiment.
6. **Same phase:** separate **cold start**, **warm-up** (heavy C2/JIT activity), and **steady-state**; never blend startup into final-minute throughput numbers.
7. **Multiple independent runs:** interleave A/B JDK order randomly, report medians/dispersion, and inspect outliers; never treat “the second run was faster” as proof.

**A sensible modern comparison** pairs a supported **JDK 25 LTS** release with a **newer JDK** (e.g., 27) under your upgrade policy, since both include JEP 475. Results reflect **the overall JDK upgrade effect**, not JEP 475 in isolation. Attributing impact solely to one JEP requires **controlled HotSpot builds identical except for the compiler patch**, which is outside normal product workflows.

## 5. Sample Workload: Allocating Objects and Updating References

To practice reading GC logs, we create a program that **allocates many short-lived objects** while retaining an array of longer-lived objects. Those long-lived objects continuously update a reference field, exercising operations tied to G1 barrier work.

This is a **synthetic learning workload**, not a faithful model of a real web service or database. Having many reference writes does not guarantee observing JEP 475 in isolation; JEP 475 affects **how C2 compiles barriers**, whereas GC logs show allocation and collection behavior at runtime.

Create **`G1Workload.java`**:

```java
import java.util.Locale;
import java.util.concurrent.TimeUnit;

public final class G1Workload {
    private static final int SLOT_COUNT = 1 << 15; // 32,768
    private static final int SLOT_MASK = SLOT_COUNT - 1;

    private static final class Slot {
        final int index;
        Object reference;

        Slot(int index) {
            this.index = index;
        }
    }

    private static final class Payload {
        final long id;
        final byte[] data = new byte[128];

        Payload(long id) {
            this.id = id;
            data[0] = (byte) id;
        }
    }

    // Keep live data observable outside main.
    private static volatile Slot[] retained;
    private static volatile long checksum;

    public static void main(String[] args) {
        int seconds = args.length > 0
                ? Integer.parseInt(args[0])
                : 60;
        if (seconds <= 0 || seconds > 3600) {
            throw new IllegalArgumentException("seconds must be 1..3600");
        }

        Slot[] slots = new Slot[SLOT_COUNT];
        for (int i = 0; i < slots.length; i++) {
            slots[i] = new Slot(i);
        }
        retained = slots;

        long operations = 0L;
        long check = 0L;
        long start = System.nanoTime();
        long deadline = start + TimeUnit.SECONDS.toNanos(seconds);

        while (System.nanoTime() < deadline) {
            // Check the clock in batches to reduce measurement overhead.
            for (int j = 0; j < 4096; j++) {
                int index = (int) operations & SLOT_MASK;
                Payload payload = new Payload(operations);

                // Write reference into a long-lived holder (G1 barriers when needed).
                slots[index].reference = payload;

                if ((operations & 1023) == 0) {
                    Payload observed = (Payload) slots[index].reference;
                    check += observed.id + observed.data[0]
                            + slots[index].index;
                }
                operations++;
            }
        }

        checksum = check ^ operations;
        double elapsed = (System.nanoTime() - start) / 1_000_000_000.0;
        System.out.printf(Locale.ROOT,
                "operations=%d elapsed=%.3fs ops_per_sec=%.0f checksum=%d%n",
                operations, elapsed, operations / elapsed, checksum);
    }
}
```

### Understanding Each Part Accurately

- `Payload` is allocated continuously: it triggers young collections and generates allocation metrics.
- `Slot[]` is retained via the `volatile retained` field: objects holding references can outlive newly allocated objects across GC cycles.
- `slots[index].reference = payload` is a **reference write**, suitable for discussing G1 barrier mechanics. C2 still retains full authority to optimize; the program does not force every write to execute every barrier path.
- `checksum` prevents the computation from collapsing into completely dead work under optimization. Even so, this **does not replace** proper microbenchmarking tools like JMH.
- `seconds` controls **duration**, not total operation count. When CPU/GC are faster, the program executes more operations; use `ops_per_sec` to compare throughput.

**Never** treat this program as a “100% G1 barrier cost” benchmark: allocation, loops, JIT, cache hierarchy, GC, CPU, and the memory subsystem all participate. To examine compiler costs specifically, add **JFR compilation events** and targeted C2/JIT benchmarks.

### Compiling on JDK 25 LTS or Newer

```bash
java -version
javac -version
javac --release 25 G1Workload.java
```

No preview APIs are used. When running on JDK 27 while targeting Java 25 bytecode compatibility, `--release 25` sets the class/API baseline; it **does not** lock HotSpot's runtime optimizations to JDK 25 behavior. To compare JVMs, compile **once** and run **the same `.class` file** on each target runtime.

## 6. Collecting Modern GC Logs with Unified Logging

### 6.1. Single Measurement Run with G1

Create the `logs` directory first. On **Bash (Linux/macOS)**:

```bash
mkdir -p logs
java -Xms512m -Xmx512m -XX:+UseG1GC \
     '-Xlog:gc*,safepoint=info:file=logs/g1-run.log:time,uptime,level,tags:filecount=5,filesize=20M' \
     G1Workload 60
```

On **PowerShell (Windows)**:

```powershell
New-Item -ItemType Directory -Force logs | Out-Null
java -Xms512m -Xmx512m -XX:+UseG1GC "-Xlog:gc*,safepoint=info:file=logs/g1-run.log:time,uptime,level,tags:filecount=5,filesize=20M" G1Workload 60
```

Explanation:

| Option | Effect | Things to remember |
|---|---|---|
| `-Xms512m -Xmx512m` | Fixes heap size at 512 MiB for the experiment. | For controlled comparisons; **not automatically appropriate** for every service, especially RAM-constrained containers. |
| `-XX:+UseG1GC` | Selects the **G1** collector explicitly. | Logs `Using G1`; never infer collector solely from Java version. |
| `-Xlog:gc*` | Logs messages tagged `gc` (and combined tags) at `info` level. | Sufficient to start analyzing pauses, memory, events, and phase summaries. |
| `safepoint=info` | Logs safepoint events. | **Do not** equate every safepoint with a GC pause. |
| `file=...` | Writes logs to a dedicated file. | Directory must exist and the process must have write permissions. |
| `time,uptime,level,tags` | Includes wall-clock time, JVM uptime, level, and tags. | Helps correlate with application/server metrics and classify log lines. |
| `filecount=5,filesize=20M` | Rotates logs, keeping up to 5 files of ~20 MiB each. | Long runs can **overwrite older events**; increase retention before lengthy tests. |

**These flags are valid for G1 evaluation on JDK 25–27.** Flags such as `-XX:+PrintGCDetails` or `-Xloggc:old.log` belong to older/deprecated logging syntax; use current `-Xlog` to avoid obsolete parsers and configs.

### 6.2. When Deeper Investigation Is Needed

Enable `debug` level only in a separate diagnostic run:

```bash
java -Xms512m -Xmx512m -XX:+UseG1GC \
     '-Xlog:gc*=debug,safepoint=info:file=logs/g1-debug.log:time,uptime,level,tags:filecount=5,filesize=40M' \
     G1Workload 60
```

Depending on the JDK and workload, output will include additional detail on **GC phases**, workers/regions, heuristics, and remembered sets. Per Oracle G1 guidance, `-Xlog:gc*=debug` is a solid starting point when investigating GC issues in detail.

**Note:** `debug` produces large logs, adds I/O/CPU overhead, and can distort throughput measurements. **Never** compare throughput from a `debug` run directly against an `info` run and claim a regression. Keep logging level constant across primary benchmark runs, and run `debug` separately for diagnosis.

### 6.3. Separating Logs Across Runs

Do not reuse the same `logs/g1-run.log` across runs where rotation or overwriting could occur. Example layout:

```text
results/
  jdk25-run01/gc.log
  jdk25-run01/workload.txt
  jdk25-run01/metadata.txt
  jdk27-run01/gc.log
  jdk27-run01/workload.txt
  jdk27-run01/metadata.txt
```

This is a **recommended storage convention**, not files generated automatically by the sample. `metadata.txt` should record version/vendor/OS/CPU/heap/cgroup/JVM flags and code digests to aid root-cause checks when runs differ. Never publish logs containing sensitive arguments, paths, or metadata if your operational security policies restrict them.

## 7. Reading Logs Systematically: Events, Phases, Heap, and CPU

### 7.1. Isolating Distinct GC Events

`gc,start` lines mark the **beginning** of a GC; the `gc` summary line at the end usually contains **collection name + heap before/after + duration**. Summing every line containing `Pause` in a file can **double-count** collection time or mix in sub-phases.

Reading workflow:

1. Group lines by `GC(n)` event ID.
2. Extract the corresponding collection summary line (`Pause Young`, `Pause Full`, ...).
3. Parse duration and heap before/after according to the log format.
4. Correlate `gc,phases`, `gc,heap`, and `gc,cpu` lines with the **same ID** to analyze causes.
5. Separate **STW** pauses from **concurrent** work; never add concurrent-mark duration into total STW pause time.

On **Bash**:

```bash
grep -E 'Pause Young|Pause Full|Evacuation Failure|to-space exhausted' logs/g1-run.log
grep -E 'Humongous regions|Scan Heap Roots|Merge Heap Roots' logs/g1-run.log
```

On **PowerShell**:

```powershell
Select-String -Path logs/g1-run.log -Pattern 'Pause Young','Pause Full','Evacuation Failure','to-space exhausted'
Select-String -Path logs/g1-run.log -Pattern 'Humongous regions','Scan Heap Roots','Merge Heap Roots'
```

These commands merely **filter lines for inspection**; they do not build histograms or compute p99. Empty output is normal if the workload did not trigger those events—for instance, **zero Full GCs** is typically good news in a long test, not a `grep` failure.

### 7.2. Distinguishing High-Latency GC Phases

G1 performs multiple steps when moving objects in the collection set. `gc,phases` lines can show:

| Phase / field | Typical meaning | Investigation focus |
|---|---|---|
| `Pre Evacuate Collection Set` | Setup before moving objects. | Inspect `gc+phases=debug` details if unusually high. |
| `Evacuate Collection Set` | Relocates live objects out of collected regions. | High live data, complex references, GC worker count, and memory bandwidth. |
| `Post Evacuate Collection Set` | Completion work after evacuation, including cleanup and reference processing. | Analyze sub-phases such as reference processing. |
| `Merge Heap Roots` | Combines heap-root/remembered-set data for evacuation. | Cross-region reference volume and remembered-set cost. |
| `Scan Heap Roots` | Scans references from other heap areas into the collection set. | Check scanned/pending cards, reference-update volume, region size. |
| `Object Copy` | Copies surviving objects. | High survivor/live-set ratio; may need lower retention or heap adjustment. |
| `gc+cpu: User/Sys/Real` | CPU and wall time of a GC pause. | CPU contention, swapping/page faults, log storage I/O, oversubscription. |

Because this lesson's sample workload repeatedly writes `slots[index].reference`, it **can** stress remembered-set mechanisms as objects age across regions. However, **never conclude** “increased `Scan Heap Roots` is a JEP 475 bug”: that phase belongs to G1 GC runtime work, whereas JEP 475 changes **when C2 expands machine-code barriers**.

### 7.3. Reading Occupancy Properly

The line:

```text
GC(7) Pause Young (...) 230M->86M(512M) 11.200ms
```

shows **heap used decreased** across a collection. `86M` is **not always the exact live set** of the entire heap: a young GC does not collect every old region and may leave reclaimable garbage in the old generation. If `heap after GC` climbs steadily across **many comparable GC cycles**, investigate long-lived object retention, application caches, queue backlogs, or leaks—never diagnose a leak from just two consecutive events.

With G1, also monitor `Eden regions`, `Survivor regions`, `Old regions`, and `Humongous regions`. An application with a large heap may experience **zero** GC pressure if allocation rate is low and live set is stable; conversely, a tight heap can force frequent G1 collections even before RSS approaches container limits.

## 8. Computing Metrics Correctly from Logs—Don't Confuse Samples with Reality

### 8.1. Total Duration and GC Pause Percentiles

Suppose a run has `N` STW pauses with durations `d1, d2, …, dN` (milliseconds). Basic metrics:

```text
Total pause time (ms) = d1 + d2 + ... + dN
Mean pause (ms)       = Total pause time / N
Max pause (ms)        = max(d1, ..., dN)
STW pause ratio (%)   = Total pause time / elapsed wall time * 100
```

In the last formula, **wall time must also be in milliseconds**. This ratio measures the share of application execution halted by **the measured STW GC events**, **not** total CPU spent on concurrent GC, JIT, or non-GC safepoints.

To compute p95/p99:

1. Select the exact pause set (e.g., **all STW G1 pauses**, or separate young/mixed/full).
2. Sort durations in ascending order.
3. Apply a consistent quantile definition (nearest-rank, linear interpolation, or your tool's definition) and document it.
4. Report **N**, **max**, and the measurement window. A p99 computed from 10 GCs is statistically noisy.

As a **hypothetical example**, if a 60-second run accumulates **1,200 ms** of STW GC pauses:

```text
STW pause ratio = 1,200 ms / 60,000 ms × 100 = 2%
```

That `2%` refers only to total pause time in the example; **it does not mean** “GC consumed only 2% of CPU,” because GC workers run in parallel and G1 performs concurrent work.

### 8.2. Throughput and Allocation Rate

In `G1Workload`:

```text
ops_per_sec = operations / elapsed_seconds
```

This is **average throughput across the full 60 seconds**, including initial JIT warm-up. If JDK A compiles faster with C2, this metric can respond to warm-up; that is **plausible**, yet insufficient alone to separate compiler improvements from GC changes.

**Allocation rate** measures bytes allocated per unit of time:

```text
allocation_rate_MBps = allocated_bytes_in_interval / interval_seconds / 1_000_000
```

GC logs show heap and region changes, but **do not give an exact count of every application-allocated byte in all scenarios**. To measure allocation more accurately by thread or type, use **JFR allocation events**, a profiler, or well-defined counters, checking measurement overhead. **Never** compute allocated bytes as `heap_before - heap_after`: that is the drop in heap usage during a collection, not total allocation.

### 8.3. Why Application Latency and GC Pause p99 Differ

Suppose a request takes 300 ms while the longest GC pause is 20 ms. Most of that 300 ms may lie in database calls, network I/O, lock contention, or CPU queuing. GC pause time is just one latency component. Conversely, a GC pause occurring when no requests are in flight may leave no obvious spike in request latency charts.

**Always align GC events and application metrics on the same timeline**, comparing timestamps, load levels, and CPU usage. If request p99 rises while GC pauses remain flat, shift your investigation to I/O, queues/thread pools, locks, JIT warm-up, OS scheduling, or infrastructure—stop tweaking G1 flags just because the service runs on Java.

## 9. Collecting Additional Data with JFR, `jcmd`, and `jstat`

### 9.1. JFR: Adding Compiler and Allocation Telemetry

JDK Flight Recorder (*JFR*) captures timestamped JVM events at relatively low overhead when configured sensibly. Record **a dedicated run** with JFR (avoid mixing throughput from JFR-enabled runs with non-JFR runs unless overhead is accounted for):

```bash
java -Xms512m -Xmx512m -XX:+UseG1GC \
     '-Xlog:gc*:file=logs/g1-jfr.log:time,uptime,level,tags:filecount=3,filesize=20M' \
     '-XX:StartFlightRecording=filename=logs/g1-run.jfr,settings=default,dumponexit=true' \
     G1Workload 60
```

PowerShell:

```powershell
java -Xms512m -Xmx512m -XX:+UseG1GC "-Xlog:gc*:file=logs/g1-jfr.log:time,uptime,level,tags:filecount=3,filesize=20M" "-XX:StartFlightRecording=filename=logs/g1-run.jfr,settings=default,dumponexit=true" G1Workload 60
```

Inspect results:

```bash
jfr summary logs/g1-run.jfr
jfr print --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.Compilation logs/g1-run.jfr
```

Some events will not appear if they never occurred or are disabled in the `.jfc` profile. For **short-duration deep profiling**, you can use `settings=profile`, inspect in **JDK Mission Control (JMC)**, or print targeted events; expect slightly higher overhead than `settings=default`. Do not enable heap statistics/histograms solely while measuring pauses, as those can trigger extra GCs.

**Evaluating JEP 475:** JFR compilation events, compiler CPU, and warm-up behavior **relate more directly** to JEP 475 than raw GC log line counts. You can combine JFR with a profiler/JMH to analyze CPU samples and compilation overhead, while avoiding causal claims from a single metric.

### 9.2. `jcmd`: Inspecting a Live JVM

For a running process with PID `12345` (substitute the real PID):

```bash
jcmd 12345 VM.version
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
jcmd 12345 Compiler.codecache
jcmd 12345 Compiler.queue
jcmd 12345 JFR.check
```

These commands **require no introspection code in your Java program**, though they require proper permissions and `jcmd` availability in the JDK/container. `GC.heap_info` is a point-in-time snapshot and cannot prove the absence of leaks. `Compiler.codecache` and `Compiler.queue` reveal code cache and compilation queue state as snapshots; correlate them against the warm-up timeline.

If JFR was not started at launch, you can start a timed recording externally:

```bash
jcmd 12345 JFR.start name=g1check settings=default duration=60s filename=g1check.jfr
```

Run this only with process-management authorization and permission to capture diagnostics. Recordings can include stack traces, paths, and sensitive metadata. If a container image omits `jcmd`, do not swap production runtime images just for a demo command; use your environment's approved profiling/admin tooling.

### 9.3. `jstat`: Quick Counter Sampling

```bash
jstat -gcutil 12345 1000 10
```

This collects **10 samples**, roughly **1,000 ms** apart, of available GC utilization counters. It helps observe YGC/FGC trends and generation occupancy, though it **does not provide a p99 GC pause histogram** or phase context like `gc+phases`. Exact columns and meanings vary by collector/JDK; check the tool help for your target version.

**Never run `jcmd GC.run` to “normalize” before every benchmark**: that triggers a manual GC, skewing results and misrepresenting production behavior. To establish consistent heap state, design controlled warm-up and comparison procedures.

## 10. Comparing JDK 25 LTS and Newer JDKs Without Misattributing to JEP 475

### 10.1. Separate Three Observation Phases

| Phase | What to measure | Why |
|---|---|---|
| **Cold start** | Time to ready, first-request latency, process CPU/RSS, compilation activity, early GCs. | JDK/runtime/class loading and startup pressure can dominate. |
| **Warm-up** | Time to reach stable throughput/latency, JFR `jdk.Compilation`, compiler queue/code cache, GC behavior. | JEP 475 targets reducing **C2 compile time and memory** overhead; focus on this phase. |
| **Steady-state** | Throughput, request latency histogram, GC pause distribution, allocation rate, process CPU/RSS. | Shows how the application handles sustained load; avoids short-term gains followed by long-term degradation. |

`G1Workload` in section 5 reports average `ops_per_sec` **over an entire run**, including warm-up. For reliable **steady-state** measurements on real services, drive steady traffic with a load generator and analyze **the window after metrics have stabilized**. Never run a JVM for 15 seconds, exit, and assume the next JVM launch is “already warm”: a process's JIT compilation state is discarded on exit unless compatible AOT mechanisms are configured.

### 10.2. Repeatable A/B Workflow

1. **Freeze the application build:** compile one artifact using JDK 25-compatible APIs (e.g., `--release 25`) and record its checksum.
2. **Select two JVMs:** a maintained JDK 25 LTS build and the newer target JDK. Record vendor, patch/build, OS, architecture, and container image.
3. **Hold valid settings constant:** `-XX:+UseG1GC`, `-Xms/-Xmx`, workload source, service dependencies, network, CPU quota, memory limit, and logging level.
4. **Eliminate unnecessary confounding changes:** do not simultaneously change AOT cache, GC collector, heap size, tracing agents, or framework settings. Test such changes in separate experiments.
5. **Controlled warm-up:** for services, apply a fixed warm-up period of traffic and record when stability begins; for microbenchmarks, prefer JMH over a custom loop.
6. **Run multiple independent trials:** alternate JDK order (A, B, B, A, …) to mitigate thermal, filesystem-cache, or background-load drift; if only one trial was run, mark results preliminary.
7. **Capture both datasets:** GC logs + JFR/JIT + application load-test metrics; analyze using the same parser and percentile method.
8. **Evaluate against SLOs:** never declare a winner from one metric alone. If request p99 degrades even as throughput climbs, suitability depends on product goals.
9. **Account for changes beyond JEP 475:** newer JDKs may change heuristics, compiler optimizations, runtime support, or log formats; read release notes for both versions.
10. **Rollback-ready rollout:** canary with identical heap/CPU policies, monitoring errors, GC, CPU/RSS, and actual SLOs before ramping traffic.

### 10.3. Reporting Table for Results

Fill in **actually measured** numbers—never substitute “feels faster”:

| Metric | JDK 25 LTS | Newer JDK | Assessment / caveats |
|---|---|---|---|
| Run count and measurement window | … | … | Same duration and load level |
| Median throughput (requests/s) | … | … | Higher is better given comparable error rates |
| Request p95/p99 (ms) | … | … | Compared against latency SLO |
| GC pause p95/p99/max (ms) | … | … | Enough pause samples for stability? |
| Total STW pause ratio (%) | … | … | Reflects STW only, not total GC CPU |
| Young / mixed / full GC count | … | … | Investigate cause if Full GC increases |
| Allocation (MB/s), old/humongous regions | … | … | Distinguish workload shifts |
| CPU / RSS / cgroup throttling | … | … | Any infrastructure bottlenecks? |
| Compiler activity / warm-up time | … | … | Key for JEP 475 expectations |
| Time to ready and error rate | … | … | Upgrade acceptance criteria |

If the test used only the synthetic `G1Workload`, clearly label it a **micro/workload demonstration**; do not convert `ops/s` into promised `requests/s` gains for production systems.

### 10.4. Want to Know How Much **JEP 475 Alone** Contributed?

Both **JDK 25** and **JDK 27** already include JEP 475. Comparing them measures **the net change across HotSpot/JDK**, not a before/after test of JEP 475 alone. Causal attribution requires controlled builds with/without the JEP 475 patch under identical conditions, profiling C2 compilation, startup/warm-up, and memory usage. That is specialized JVM engineering work, **not** something achievable with standard GC flags.

In reports, write: **“The G1 workload on the newer JDK changed metric X under configuration Y”**; avoid saying **“JEP 475 cut p99 GC pauses by X%”** unless backed by isolated controlled evidence.

## 11. When to Tune G1—and What to Tune

Per [Oracle G1 Tuning for JDK 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html), the recommended starting point is **G1 with default settings**, optionally specifying `-Xmx` and an appropriate **pause-time goal**. Never blindly copy tuning flags from an older collector or JDK into a new environment without log evidence.

### Change Only One Variable at a Time

| Observed behavior | Priority direction | What NOT to do immediately |
|---|---|---|
| **High GC pause p99** with good throughput | Classify young/mixed/full; inspect `gc+phases` and CPU contention; consider `-XX:MaxGCPauseMillis` **as a soft goal**. | Do not set an impossibly tiny target expecting every pause below it. |
| **Low throughput** and frequent GCs | Check allocation rate/object churn, heap size, GC CPU. Try a larger heap or relax the pause goal **after measuring**. | Do not pin a tiny young gen just to make individual GCs “faster.” |
| **Full GC** or evacuation failure | Check old occupancy, humongous allocations, allocation/marking balance; consider cutting live set or raising heap. | Do not mask leaks by raising heap indefinitely. |
| **Abnormal GC `Sys` or `Real`** | Check CPU throttling, swapping/page faults, memory commits, log I/O, and OS metrics. | Do not tweak remembered-set flags before checking infrastructure. |
| **Excessive humongous regions** | Locate oversized objects, shrink or split payloads; evaluate `G1HeapRegionSize` only with clear justification. | Do not raise region size across every workload as a blanket trick. |
| **Long C2 warm-up, large compile queue**, normal GC pauses | Profile JIT/compiler, startup CPU, and code cache; benchmark the right phase. | Do not try to “fix” compile cost via `MaxGCPauseMillis`. |
| **High request p99** with normal GC logs | Inspect DB, network, queuing, lock contention, thread pools, virtual-thread scheduling. | Do not blame G1 merely because GC log lines exist. |

### Flags Used in Appropriate Context

| Flag | Meaning | Caveats when applying |
|---|---|---|
| `-XX:+UseG1GC` | Selects G1. | Fix explicitly in benchmarks to prevent silent collector changes. |
| `-Xmx` / `-Xms` | Maximum / initial heap limits. | Too small causes frequent GC; too large can raise RSS or breach container cgroup memory. |
| `-XX:MaxGCPauseMillis=200` | Sets a **soft goal** for GC pauses at 200 ms; not a hard cap. | G1 resizes young generation to try to meet it; overly aggressive targets can hurt throughput. |
| `-XX:+AlwaysPreTouch` | Requests OS-backed pages earlier when appropriate for heap sizing. | Can raise startup time and initial RSS; measure before enabling. |
| `-XX:G1HeapRegionSize=...` | Adjusts heap region size. | Advanced tuning flag; use only when logs demonstrate need, especially for humongous objects or remembered sets. |
| `-XX:G1IHOP=...` | Current option name for IHOP in **JDK 27**. | Legacy `InitiatingHeapOccupancyPercent` is a **deprecated** alias in JDK 27; override only when logs show need, preferring default adaptive IHOP. |

**Avoid flags that lock young-generation size** such as `-Xmn` or `-XX:NewRatio` with G1 in baseline tests: per Oracle guidance, they disable or limit G1's ability to **adapt young generation sizing toward the pause goal**. Likewise, never rely on undocumented internal C2/GC flags to “enable JEP 475”: the feature has been built into the implementation since JDK 24.

### Example Pause-Time Goal Experiment

Keep app, heap, JDK, and logging level constant, changing just one flag:

```bash
# Run A: do not override pause goal, let G1 use its default.
java -Xms512m -Xmx512m -XX:+UseG1GC G1Workload 60

# Run B: set a lower soft pause goal to inspect the trade-off.
java -Xms512m -Xmx512m -XX:+UseG1GC \
     -XX:MaxGCPauseMillis=100 G1Workload 60
```

These two commands illustrate **a single-variable comparison**; for actual GC analysis, pass **the same `-Xlog` options** to both and save to **distinct log files**. Never assume Run B is “better” without comparing throughput, pause distributions, and CPU. `100` ms is simply a soft target chosen for the experiment, not a universal recommendation.

## 12. Mapping Workload Types to Priority Metrics

| Workload type | Signals to prioritize | Risk of misjudgment |
|---|---|---|
| **Startup / warm-up with many classes/methods** | Time to ready, compilation time, compiler CPU/memory, JFR `jdk.Compilation`, early GCs. | Measuring only GC pauses misses JEP 475's C2 benefits. |
| **Reference-write-heavy** (object graphs, caches/queues, actor state) | `ops/s`, CPU, GC `Scan Heap Roots`/`Merge Heap Roots`, heap/old regions. | Assuming every reference write incurs identical barrier cost. |
| **Short-lived allocation-heavy** (serialization, data streaming) | Allocation rate, young GC frequency, pause p95/p99, live set. | Enlarging heap to hide object churn without measuring memory cost. |
| **High retention / large caches** | Old occupancy, mixed GC, concurrent marking, Full GC, RSS. | Equating post-young-GC heap size with exact live set. |
| **Very large objects** | Humongous regions, fragmentation, old pressure, Full GC. | Reusing the same region size/heap flags across all apps. |
| **Web I/O, many virtual threads** | Request latency, blocking/scheduling, network/DB times, GC CPU, heap. | Blaming all request latency on GC. |
| **Pure compute, low allocation** | CPU profiles, C2 optimization, throughput, code cache, compiler warm-up. | Using GC logs as the sole performance lens. |

A single service often mixes several profiles, so **segment workloads by endpoint and traffic mix**. A handful of small read requests does not represent importing 100,000 records and building an object graph. If traffic-mix differences outweigh JDK optimization gains, performance conclusions will be unreliable.

## 13. Triage Workflow for Abnormal GC Logs and Performance

### Scenario A — Seeing `Pause Full` During Peak Hours

1. Confirm it is a true **G1 Full GC** via the event name `Pause Full (G1 Compaction Pause)`, not merely another phase containing the word Full.
2. Check preceding events: `Evacuation Failure`, `to-space exhausted`, `Humongous regions`, or `System.gc()`.
3. Compare memory metrics against **heap size**, old/live occupancy, allocation rate, and application caches/queues.
4. Check container OOM/throttling, not just JVM heap. Native memory, metaspace, and code cache also consume process memory outside the Java heap.
5. Propose **a single targeted change** (e.g., trim long-lived retention, cap queues, increase heap if RAM allows) and re-benchmark; touch G1 reserve or region-size flags only with detailed evidence.

### Scenario B — Request p99 Spikes While GC Pauses Stay Flat

1. Align GC log timestamps against request-latency graphs.
2. Inspect DB/network p99, lock waits, thread-pool queues, CPU saturation, and container throttling.
3. Use JFR/JMC to inspect stalls, allocation hotspots, and compiler activity.
4. Check startup/warm-up separately if spikes occur right after launch; **JEP 475 relates more to compilation than to isolated pause metrics**.
5. Do not change GC flags without evidence that GC is the bottleneck.

### Scenario C — Throughput Increases, but RSS Also Rises

1. Inspect **committed/resident heap**, native memory, metaspace, code cache, threads, and `-Xms/-Xmx`; **RSS differs from heap used**.
2. Compare equal request counts and datasets. If the newer JDK processes more traffic per second, total allocated bytes per second can rise even if allocation **per operation** is unchanged.
3. Compare `bytes allocated/request` and `RSS at steady state`, not just MB/s.
4. Check JDK release notes for heap sizing or GC ergonomics changes; keep a rollback path ready if container memory budgets are exceeded.

### Scenario D — G1 Spends Excessive Time in `Scan Heap Roots`

1. Enable `gc*=debug` in an isolated run and inspect `Pending Cards`, `Scanned Cards`, `Merge Heap Roots`, and `Object Copy`.
2. Determine whether the workload mutates many **cross-region references** or holds complex object graphs.
3. Inspect allocation rate, region size, live set, and CPU/GC workers—do not blame a compiler barrier optimization for a bug.
4. Prefer reducing unnecessary object-graph creation/mutation in the application; adjust G1 region or refinement settings only under controlled experiments.

## 14. Checklist for Completing a G1 Performance Report

- [ ] Record exact **JDK version/vendor/build**, OS/CPU, container limits, and JVM flags; confirm `Using G1`.
- [ ] Document **test data**, traffic levels, endpoint mix, concurrency, warm-up duration, and measurement window.
- [ ] Ensure runs use the **same application and artifact**, identical heap/tuning/logging levels, and no concurrent flag changes.
- [ ] Collect and store **timestamped GC logs** via `-Xlog`; manage file rotation and size so critical events are not overwritten.
- [ ] Classify **young/mixed/full GCs**, STW vs. concurrent, GC pause distributions, GC CPU, and heap before/after.
- [ ] Inspect **allocation rate**, old/humongous occupancy, and heap trends across multiple cycles.
- [ ] Record throughput, request p50/p95/p99, error rate, readiness, CPU, RSS, and container throttling.
- [ ] Include JFR/compiler data to evaluate **warm-up/C2** if referencing JEP 475.
- [ ] Compute GC pause ratio in **consistent units** and distinguish it from total GC CPU or request latency.
- [ ] Run **multiple independent trials**, reporting medians/distributions and anomalies; keep the quantile method constant.
- [ ] Separate **overall JDK upgrade impact** from **JEP 475's isolated contribution**; avoid unsupported causal claims.
- [ ] Propose one targeted change, measure before/after, and specify a rollback plan if p99, CPU/RSS, or error rates miss SLOs.

### Appropriate Conclusion Template

> On workload W, with heap H and load C, the G1 configuration on the newer JDK yielded the throughput/latency/CPU/RSS metrics recorded in the table. GC logs show collection types and pause durations as analyzed; JFR provides compiler/warm-up evidence. Because both JDKs already include JEP 475, this represents an **overall JDK upgrade evaluation**, **not** an isolated measurement of JEP 475 alone. Deployment is gated on SLOs and resource budgets, with an explicit rollback path.

Never fill in `“20% lower pause”` or `“15% higher throughput”` unless actually measured in the target environment. The most useful conclusions **trace directly back to archived logs, application metrics, and recorded configurations**.

## 15. Self-Check Questions and Exercises

1. **Which C2 step does JEP 475 change?** Why do GC pause logs not directly measure compiler IR cost?
2. In `GC(7) Pause Young ... 230M->86M(512M) 11.200ms`, what do the three heap numbers represent? Is `11.200ms` request p99?
3. If a GC log shows `User=0.18s` and `Real=0.02s` for one pause, is that a timing bug? Explain the relationship to parallel GC workers.
4. Distinguish **STW pause ratio**, **GC CPU usage**, **allocation rate**, and **request p99**. Which metric helps evaluate throughput dips caused by compiler warm-up?
5. Why can `-Xlog:gc*=debug` distort throughput benchmarks if enabled on only one of two tested JDKs?
6. What does the reference workload in section 5 illustrate by retaining `Slot[]` and overwriting `reference` repeatedly? Why is it still insufficient to prove a specific percentage speedup from JEP 475?
7. A log shows many `Pause Young` events and zero `Pause Full` events. What information is still missing before deciding to raise `-Xmx`?
8. If GC pause p99 is low yet service request p99 doubles after a JDK change, which data would you examine before tuning G1?
9. Why avoid locking the young generation with `-Xmn` when you want G1 to adapt to a pause-time goal?
10. When JDK 27 marks `-XX:InitiatingHeapOccupancyPercent` deprecated, what is the current replacement option name? Should default IHOP be overridden in every system?
11. Design three test suites for a service—**cold start**, **warm-up**, and **steady-state**—specifying metrics and measurement windows for each.
12. Both JDK 25 and JDK 27 already include JEP 475. If their throughput differs, what kind of controlled comparison would be needed before attributing the cause specifically to JEP 475?

## 16. Official Documentation and Verification Sources

- [OpenJDK — JEP 475: Late Barrier Expansion for G1](https://openjdk.org/jeps/475): design and goals for moving G1 barrier expansion to the end of the C2 pipeline; **official in Java 24**.
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms JEP 475 under **performance and runtime improvements**, not a preview API.
- [Inside Java — Performance Improvements in JDK 24](https://inside.java/2025/03/19/performance-improvements-in-jdk24/): describes reduced **C2 compilation time/memory** overhead at startup and warm-up.
- [Oracle — G1 Garbage Collector Tuning, JDK 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html): guidance on default tuning, `gc*=debug`, Full GC, humongous objects, pause phases, throughput, and heap sizing.
- [Oracle — Garbage-First (G1) Garbage Collector, JDK 27](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html): G1 structure, heap regions, pause phases, and concurrent work.
- [Oracle — GC Logging Examples, JDK 25](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-collector-implementation.html): Unified Logging `gc*`, GC event, and `gc+cpu` examples.
- [Oracle — `java` launcher, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-Xlog`, file rotation, JVM options, and enabling G1.
- [Oracle — `java` launcher, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): verifies current logging syntax and GC flags.
- [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): `-XX:G1IHOP` option rename; `-XX:InitiatingHeapOccupancyPercent` becomes a deprecated alias.
- [Oracle — Troubleshoot Performance Issues Using JFR, JDK 25](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): analyzing GC pauses, CPU, allocation, and non-GC causes.
- [Oracle — Diagnostic Tools, JDK 27](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): using `jcmd`, `jfr`, and JVM diagnostic tools.
- [Dev.java — Getting Started with JDK Flight Recorder](https://dev.java/learn/jvm/jfr/getting-started/): examples of starting, stopping, and reading JFR via launcher/`jcmd`.
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://openjdk.org/projects/code-tools/jmh/): benchmark framework for micro-level studies instead of relying on custom loops.

**Key takeaway:** JEP 475 lets HotSpot **expand G1 barriers later in C2**, with key benefits around **compilation time and memory during startup/warm-up**. Evaluating **G1 workloads** requires combining **GC logs, JFR/compiler telemetry, throughput, latency, and process resources**. Measure on a maintained JDK under controlled settings, separate **GC pauses** from **GC CPU** and **compiler overhead**, and base tuning or rollout decisions on SLOs rather than expectations about a single JEP.
