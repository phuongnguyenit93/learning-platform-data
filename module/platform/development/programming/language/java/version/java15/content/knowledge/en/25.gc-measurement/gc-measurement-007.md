# GC Measurement: Comparing G1, ZGC, and Shenandoah When Supported by the Environment

> **Java 15 → Current JDK Context:** G1, ZGC, and Shenandoah are all garbage collectors used to manage the Java heap, yet **no single collector is best for every workload**. G1 aims to balance throughput and pauses, while ZGC and Shenandoah focus on **low pause latency through concurrent collection** alongside application threads. For a valid comparison, run on the **same JDK/OS/CPU/heap/workload environment**, verify which collector was actually selected, measure **application latency, GC pauses, throughput, memory footprint, CPU, and stalls**, and evaluate against SLOs. **Shenandoah must be probed because not every JDK distribution/build includes this collector.**

## 1. Learning Objectives and Practical Takeaways

After this lesson, you will be able to:

1. Distinguish **GC collector**, **GC mode**, **JVM build**, **Java heap**, and **total process memory**.
2. Enable G1, ZGC, and Shenandoah using flags **still valid in current JDKs**.
3. Verify runtime support for Shenandoah **before running tests**; avoid reporting "Shenandoah" results when the JVM actually used another GC.
4. Understand why **GC pause p99 differs from application request p99** and why measuring a single metric is insufficient.
5. Design a **fair A/B/C experiment matrix** with warm-up, steady state, repeated runs, GC logs, JFR, and OS/container metrics.
6. Analyze trade-offs: tail latency, throughput, CPU, allocation stalls, RSS/native memory, OOME, and operational complexity.
7. Write a Java 17+ program reproducing an allocation workload without mistaking it for a complete production benchmark.
8. Make collector selection decisions based on **measured evidence**, not hype or technology names.

**Starting commands** for the three cases on a supporting HotSpot runtime:

~~~bash
# G1: can be requested explicitly, independent of VM defaults.
java -XX:+UseG1GC -Xms128m -Xmx512m -jar app.jar

# ZGC: HotSpot JDK 24+ supports Generational ZGC only.
java -XX:+UseZGC -Xms128m -Xmx512m -jar app.jar

# Shenandoah: ONLY when the JVM build/platform actually supports it.
java -XX:+UseShenandoahGC -Xms128m -Xmx512m -jar app.jar
~~~

`app.jar` is an example name; substitute your real application. The three commands above **only select the collector**—they do not produce benchmark results. The heap numbers are also examples, **not fixed recommendations**.

**Version note to remember:** in JDK 27 (released September 2026), **G1 is the default collector in all environments** per JEP 523. For reliable, reproducible tests, select G1 **explicitly** with `-XX:+UseG1GC` instead of relying on default ergonomics.

## 2. Understanding the Three Collectors Before Measuring

| Aspect | G1 | ZGC | Shenandoah |
| --- | --- | --- | --- |
| Design focus | Balances throughput and latency; targets pause goal | Low-latency concurrent GC | Low-pause concurrent compacting GC |
| Generations | Young/old generations | **Generational-only from JDK 24** | **SATB single-generation default on verified JDK 25–27 builds; generational opt-in** |
| How most compaction/reclaim works | Evacuation during STW pauses, with concurrent marking | Most collection/relocation work runs concurrently | Most marking/evacuation/reference updates run concurrently |
| Do stop-the-world pauses disappear completely? | No | No | No |
| Collector selection flag | `-XX:+UseG1GC` | `-XX:+UseZGC` | `-XX:+UseShenandoahGC` |
| Availability | Standard in HotSpot; default in JDK 27 | Build/platform dependent | **Strongly dependent on vendor/build/OS/CPU** |
| Strengths to verify | Balanced throughput, footprint, and pause goal | Short GC pauses, especially with large heaps/strict latency | Short GC pauses, multiple modes with distinct trade-offs |
| Key risks | STW evacuation and full GC can cause tail latency | Concurrent GC CPU, allocation stalls, footprint/headroom | CPU/barrier overhead, degenerated/full GC fallback, availability |
| Is one collector "always faster" than the other two? | No | No | No |

**G1:** uses regions, young/old generations, and tracks a pause-time goal, aiming to keep pauses within the target with high probability. **Not a real-time guarantee.** Depending on the workload, G1 can deliver very strong throughput, yet still incurs GC pauses from copying live objects, mixed collections, or full GCs.

**ZGC:** performs most GC work concurrently, optimizing for very short pauses. This **does not make GC cost zero**: concurrent phases consume CPU, barriers, and memory. Without enough allocation headroom, the application can hit **allocation stalls**, even when measured GC pauses look tiny.

**Shenandoah:** also relocates objects concurrently to minimize pauses. Under memory/CPU pressure, **degenerated or full GCs** can occur; measure rather than assuming pauses always stay small.

**Warning:** never compare GC cycle counts or total collection times from one collector directly against another and conclude "fewer cycles = faster". Definitions of cycles, young/old, concurrent phases, and MXBeans differ across collectors.

## 3. Compatibility Matrix: Choosing the Right Mode by JDK

### 3.1. G1: Easily Reproducible Choice

`-XX:+UseG1GC` remains a standard HotSpot flag on modern JDKs. In JDK 27, G1 is already the default in all environments, yet comparative runs should **specify it explicitly** to avoid hidden overrides from scripts or containers.

A common G1 option is `-XX:MaxGCPauseMillis=200`, though this value is a **heuristic goal, not a hard cap**. Do not force an impossible pause target when comparing against ZGC and consider the test fair.

### 3.2. ZGC: Generational-Only on JDK 24+

- Java 15 brought ZGC to production via **JEP 377**.
- JDK 21 introduced Generational ZGC via **JEP 439**.
- JDK 23 made Generational ZGC the default when selecting ZGC via **JEP 474**.
- JDK 24 **removed non-generational ZGC** via **JEP 490**.

**On JDK 24+**, enable ZGC with:

~~~bash
java -XX:+UseZGC -Xms128m -Xmx512m -jar app.jar
~~~

Do not pass `-XX:+ZGenerational` or `-XX:-ZGenerational` in new configurations: that mode flag has been removed. **Generational ZGC does not replace G1 as the JVM default**: you still need `-XX:+UseZGC` to select ZGC.

### 3.3. Shenandoah: Probe Collector First, Then Mode

- Java 15 brought production Shenandoah via **JEP 379**.
- JDK 25 promoted **Generational Shenandoah to product** via **JEP 521**.
- In OpenJDK/HotSpot JDK 25–27 builds that include Shenandoah, `ShenandoahGCMode=satb` remains the default per `java` command docs; `generational` can be selected **explicitly**, if supported by the build.
- **Not every Java/JDK 25 or 27 distribution supports Shenandoah.** A JVM may be built without this collector.

Test first:

~~~bash
java -XX:+UseShenandoahGC -version
~~~

If exit code is non-zero or the JVM reports unsupported, **do not include Shenandoah in a benchmark column as if it ran**. Record it as **unavailable** and note the vendor/build/platform. Never silently drop the flag to fall back to G1 and label the result "Shenandoah".

To test **Generational Shenandoah** on a supporting JDK 25+ build:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -version
~~~

Evaluate that mode in a **separate** measurement; do not mix SATB and generational results under one generic "Shenandoah" label. Per JDK 25–27 docs, generational mode supports only the `adaptive` heuristic; do not carry incompatible SATB heuristic flags into generational mode.

### 3.4. Java Source Version Does Not Determine the Collector

A program compiled with:

~~~bash
javac --release 15 GcComparisonDemo.java
~~~

can still run on JDK 27 with whichever collector is chosen at runtime. `--release 15` controls source/API/class-file compatibility with Java 15; **it does not force Java 15's GC algorithms**. Comparisons must record **runtime version + vendor + flags**, not just a "Java 15" label.

## 4. What Does "Fair" Mean? Which Variables Stay Fixed?

When comparing G1/ZGC/Shenandoah, the primary varied variable is the **GC collector**; all other factors must be controlled or documented and reported as confounders.

| Factor | How to keep identical? | What gets confounded otherwise? |
| --- | --- | --- |
| JDK vendor/build/patch | Same runtime binary supporting all three, if possible | Different JIT, GC implementation, object layout, runtime behavior |
| OS, kernel, CPU architecture | Same host class, CPU features, clock/cgroup policy | Different memory throughput, scheduling, NUMA |
| CPU limit/throttling | Same core/quota/share and load state | Concurrent GC is directly affected |
| Memory limit | Same container/cgroup budget and native headroom | Unfair OOM or memory pressure |
| `-Xmx` and `-Xms` | Same limits before trying collector-specific tuning | Live set/headroom alters GC workload |
| Application build | Same commit, dependencies, JIT/profile assumptions | Different allocations and business logic |
| Data and traffic | Same payload distribution, concurrency, request types | Different object lifetimes and heap pressure |
| Warm-up | Same criteria for reaching steady state | JIT/class loading and caches skew results |
| Duration | Same post-warm-up measurement duration | Comparing unequal cycles introduces bias |
| Logging/profiling | Same GC log and JFR profile level in direct comparisons | Unequal observer overhead |
| Network/downstream | Same latency, DB state, backpressure | App p99 elevated by I/O rather than GC |
| Execution order | Repeat and alternate/vary run order | Host thermal, caching, and background load drift |

**An important caveat:** if vendor A omits Shenandoah while vendor B includes it, testing Shenandoah requires switching JDK builds. In that case, you cannot attribute the entire difference to the collector. You can:

1. Pick **a single build supporting all three GCs** and run G1/ZGC/Shenandoah on that build.
2. If impossible, clearly report "comparing JVM configuration A/B" rather than a "GC-only experiment".
3. Never mix measurements from different vendors in one table while hiding JIT/runtime differences.

**Two types of fairness to distinguish:**

- **Same heap settings:** compare collectors within an identical `-Xms`/`-Xmx` budget; useful for isolating GC behavior.
- **Same service goal:** tune each collector individually after the baseline round to find the best configuration within **the same RSS/CPU/SLO limits**; this compares **tuned solutions**, no longer GC-only.

Do not mix both rounds without clear labeling.

## 5. Choosing Meaningful Metrics: Pause, p99, Throughput, Footprint

### 5.1. Application Latency: p50, p95, p99, p99.9

**Request latency** is the end-to-end completion time of a real request, including application work, I/O, lock contention, scheduling, GC effects, etc.

- `p50`: median; reflects typical experience.
- `p95`: 95% of samples do not exceed this value (per chosen percentile method).
- `p99`: ~99% of samples do not exceed; focuses on tail latency.
- `p99.9`: very high quantile, requiring large sample counts to be trustworthy.

For example, with 10,000 request samples, p99 describes the boundary of roughly the slowest 100 requests—**it does not mean GC pause p99 equals request p99**.

**Where to measure?** From the load generator or endpoint distributed tracing, using histograms with sufficient resolution. When timeouts/errors occur, **count them separately and never selectively exclude failed requests**, as doing so creates artificially clean results.

**Watch out for coordinated omission:** if a load generator waits for a response before sending the next request, whenever the server stalls it **fails to generate requests that would have arrived**, potentially understating tail latency. Use a load model with a controlled arrival rate or tooling that properly handles coordinated omission.

### 5.2. GC Pause Durations

These are the durations during which the JVM pauses mutator threads for GC phases. Use `-Xlog:gc`, JFR, or verified telemetry.

**Notes:**

- ZGC/Shenandoah may have low pauses while still consuming CPU in **concurrent phases**.
- G1 has longer STW evacuation pauses, yet may achieve higher total throughput on some workloads.
- GC event names and phase definitions **are not identical**; never aggregate every line containing "GC" as a "pause".
- A rare Full GC or degenerated GC can dominate p99.9 even when p50 looks great.

Therefore, inspect both the **GC pause histogram** and **how the application is actually impacted**.

### 5.3. Throughput

General formula:

~~~text
Throughput = successful requests / measurement duration (seconds)
~~~

Measure during **steady state**. For batch workloads, use jobs/s, records/s, or bytes/s. Always report success ratio and error/timeout rate alongside throughput.

Never call a GC "faster" merely because it executes more or fewer GC cycles. Throughput is about **actual completed application work**.

### 5.4. Footprint: Heap, RSS, and Container Memory

Distinguish:

- **Heap used:** memory currently occupied inside the Java heap at a given instant.
- **Heap committed:** memory committed by the VM for the heap.
- **Heap max:** heap upper bound if defined.
- **Process RSS / working set:** physical resident memory of the process; includes regions outside the Java heap, OS-dependent.
- **Container memory:** cgroup accounting/limit, not directly equivalent to `Runtime.totalMemory()`.
- **Native memory:** thread stacks, metaspace, direct buffers, code cache, GC/JVM data structures, and JNI.

**Do not assume:** if all three use `-Xmx2g`, RSS will be identical. Concurrent collection has its own overhead; OS and heap commit/uncommit behaviors also differ.

### 5.5. CPU and Allocation Pressure

Necessary metrics:

- Process CPU and CPU throttling time (especially in containers).
- CPU used by GC threads, if telemetry supports it.
- Allocation rate (MB/s) and live set.
- Old-generation occupancy / promotions if the mode is generational.
- Allocation stalls, degenerated/full GCs, and OOMEs.
- GC cycle/collection count as diagnostic info, **not a standalone ranking metric**.

**Evaluation rule:** claiming "low latency" requires measuring tail request latency + GC pauses + stalls, not reporting a single "GC time" figure.

## 6. Units, Percentages, and Reporting Results

### 6.1. Milliseconds, Nanoseconds, and Seconds

- `System.nanoTime()` is suitable for measuring **elapsed time** within the same process.
- `System.currentTimeMillis()` is wall-clock time, subject to clock adjustments; not preferred for elapsed benchmark timing.
- GC logs may use `uptime`, `time`, `level`, `tags` decorators; verify units carefully.
- Label **ms** or **µs** clearly. `0.5 ms` and `500 µs` are identical durations, not two different results.

### 6.2. MB vs. MiB

~~~text
1 MB  = 1,000,000 bytes
1 MiB = 1,048,576 bytes
1 GiB = 1,073,741,824 bytes
~~~

HotSpot options like `-Xmx512m` use JVM suffixes denoting binary-equivalent sizes, while dashboards may convert to base-10 MB. When comparing footprint, **convert everything to bytes** to avoid unnoticed 5–7% discrepancies.

### 6.3. GC Overhead Is Not Simply Total Pause / Wall Time

Some teams compute:

~~~text
STW pause fraction ≈ sum(GC stop-the-world pauses) / elapsed wall time
~~~

This is a **pause-burden metric**, **not total GC CPU cost**, because ZGC and Shenandoah perform **concurrent CPU work**, and G1 also has concurrent phases.

Concluding "collector A has less total pause time, so it uses fewer resources" is wrong. You also need CPU samples, throughput, and RSS.

### 6.4. Statistical Comparison: Do Not Judge from One Run

For each collector, execute **multiple independent trials** (e.g., at least 5) after warm-up, keeping sampling criteria fixed. Publish:

- Median throughput and range of variation.
- Per-trial p95/p99 latency, not just an aggregated percentile lacking context.
- Peak RSS/container memory.
- GC pause histograms, full/degenerated/stall counts.
- CPU percent/throttling; error rate.
- JDK/version/build, flags, host/container limits, workload, and duration.

If data fluctuates widely, extend runs or add trials; do not claim "2% better" from two runs with 10% noise.

## 7. Step 1: Verify the Exact Runtime Being Measured

Before running any benchmark:

~~~bash
java -version
java -XX:+UseG1GC -version
java -XX:+UseZGC -version
java -XX:+UseShenandoahGC -version
~~~

**Note:** these are probes run **sequentially**, not a request to enable all three at once. If a command is unsupported, record that explicitly; do not proceed as if that collector were active.

Especially when probing Shenandoah:

~~~bash
# On a POSIX shell, fail fast if the collector is unavailable.
if java -XX:+UseShenandoahGC -version >/dev/null 2>&1; then
  echo "Shenandoah supported by this JVM"
else
  echo "Shenandoah unavailable in this JVM build" >&2
fi
~~~

The script checks only that the collector **is accepted at startup**; it does not prove performance. Always confirm the **actual GC** from application startup logs/flags.

If `java -version` reports JDK 27 yet the Shenandoah probe fails, **that is a valid availability finding**. You do not have to switch vendors merely to fill three columns; you can complete G1/ZGC and report Shenandoah as unavailable. If you switch runtimes to obtain Shenandoah, explicitly document the confounding JVM build change.

### Minimum Metadata to Record

~~~text
JDK feature version, update/patch level
JVM vendor, VM implementation, build ID
OS, CPU architecture, CPU cores/quota
RAM/container memory limit
Java application build/version
Dependency versions, workload/data snapshots
Xms/Xmx, collector flags and other JVM args
Observed GC mode from VM flags/startup logs
Logging/JFR profiling configuration
~~~

Do not rely merely on a folder named `jdk-27` as proof of the running binary; wrappers, containers, and environment variables may select a different runtime.

## 8. Step 2: Design the A/B/C Experiment Plan

A two-round approach:

### Round A: Compare Collectors Under Shared Settings

- Choose a JDK build **supporting the target collectors**.
- Use identical `-Xms`/`-Xmx` and container CPU/memory limits.
- Explicitly state Shenandoah mode `satb` or `generational`; if testing both, treat them as separate candidates.
- Use one application binary and identical data and traffic schedule.
- Warm up the JVM/application to stability.
- Collect p99/throughput/RSS/GC logs/JFR over the same steady-state window.
- Repeat runs with rotated order to reduce thermal/cache drift effects.

### Round B: Tune Each Collector for the Same SLO and Resource Budget

After the baseline, adjust only flags supported by **that JDK's documentation**:

- G1: heap sizing, pause target (`MaxGCPauseMillis`) only when truly needed.
- ZGC: heap headroom, `SoftMaxHeapSize` if footprint requires it.
- Shenandoah: SATB/generational if supported, heap headroom, mode-appropriate heuristics.
- All collectors: CPU limit, native memory budget, allocation behavior.
- Maintain the **same acceptance criteria** (e.g., target p99, max RSS, minimum throughput) and pick the configuration meeting SLOs at the best total cost.

These are two distinct questions: "which collector performs better at equal settings?" vs. "which collector+tuning combination best fits the service?" Never mix their answers.

### Example Acceptance Criteria (Not Measured Results)

A service might set targets:

~~~text
p99 request latency <= 80 ms
successful throughput >= 2,000 requests/s
error rate <= 0.1%
peak container memory <= 3 GiB
no unplanned OOME or full-GC latency spikes
~~~

These are **hypothetical targets illustrating experiment design**, not achieved numbers. In practice, replace them with SLOs validated by the product team.

## 9. Step 3: Run All Three Collectors Using the Same Java Class

Assume you have the Java program from Section 12 in `GcComparisonDemo.java`. Compile:

~~~bash
javac GcComparisonDemo.java
~~~

Then launch **three independent JVM processes sequentially**, each with the same heap policy. Do not run all three in one process; the collector is selected at JVM startup and cannot switch modes mid-run.

### 9.1. G1 Trial

~~~bash
java -XX:+UseG1GC -Xms128m -Xmx512m -Xlog:gc=info:file=g1-gc.log GcComparisonDemo
~~~

### 9.2. ZGC Trial

~~~bash
java -XX:+UseZGC -Xms128m -Xmx512m -Xlog:gc=info:file=zgc-gc.log GcComparisonDemo
~~~

### 9.3. Shenandoah Trial When Supported by JVM

~~~bash
java -XX:+UseShenandoahGC -Xms128m -Xmx512m -Xlog:gc=info:file=shen-gc.log GcComparisonDemo
~~~

**Notable flags:**

- `-XX:+UseG1GC`, `-XX:+UseZGC`, `-XX:+UseShenandoahGC` only **select one collector**.
- `-Xms128m -Xmx512m` align initial/max heap budgets in Round A.
- `-Xlog:gc=info:file=...` directs GC logs to separate files; manage log rotation and write permissions in production.
- Run sequentially so the three JVMs do not contend for the same CPU/RAM, **or** provide equivalent isolated lab hosts.

**Do not treat running these three commands as a sufficient benchmark:** the demo class is an illustrative micro-workload. Production decisions require real service workloads, warm-up, sustained load, and large sample sizes.

### 9.4. Testing Generational Shenandoah as a Fourth Candidate

On a supporting JDK 25+ build:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xms128m -Xmx512m -Xlog:gc=info:file=shen-gen-gc.log GcComparisonDemo
~~~

**Explicitly document this as a distinct candidate from default SATB Shenandoah** on verified JDK 25–27 builds. Saying "Shenandoah" without noting the mode is insufficient to reproduce results.

## 10. Step 4: Capture Useful GC Logs Without Overloading

**Unified JVM Logging** uses `-Xlog`, the current approach:

~~~bash
# Concise baseline:
java -XX:+UseG1GC -Xlog:gc=info -jar app.jar

# Adding GC sub-tags and safepoint events:
java -XX:+UseG1GC -Xlog:gc*,safepoint:file=gc-detail.log:time,uptime,level,tags:filecount=5,filesize=10M -jar app.jar
~~~

The second command uses HotSpot unified logging syntax for tag sets and log file rotation. In shells that expand wildcards, quote the option appropriately to prevent shell expansion. Not every logger emits the same phase names or tag combinations; run `-Xlog:help` to see supported tags/levels for your JVM build.

**What to extract:**

- Collector selected at startup.
- Pauses with specific durations (distinguishing STW from concurrent phases).
- Full GCs, degenerated GCs, and allocation stalls if reported by the collector.
- Before/after heap occupancy, free memory, and concurrent cycles.
- Non-GC safepoint pauses if present.
- Time windows coinciding with request-latency spikes.

### Common Parsing Mistakes

A log line containing "concurrent" with a 200 ms duration **does not** mean the application was stop-the-world paused for 200 ms. Conversely, a real 5 ms pause can contribute to request p99 at a critical moment.

Do not sum all durations containing "GC" into STW time. Use event types/phases and timestamps specific to each collector. Whenever upgrading JDK vendor/version, re-verify your parser.

### Logging Also Has Overhead

Verbose `debug/trace` GC logging can raise I/O and CPU usage. For fair comparisons, keep **identical logging levels**, disk I/O conditions, and rotation policies. Never enable detailed JFR profiling for ZGC alone while G1 logs only at info.

## 11. Step 5: Use JFR and OS/Container Tools

### 11.1. Java Flight Recorder (JFR)

JFR collects timestamped JVM events enabling analysis of GC, allocations, safepoints, CPU, and memory per JDK event settings. You can start recording at launch:

~~~bash
java -XX:+UseG1GC -Xms128m -Xmx512m -XX:StartFlightRecording=filename=g1-trial.jfr,settings=profile,dumponexit=true -jar app.jar
~~~

For ZGC or Shenandoah, swap the collector flag and change the JFR filename. Do not use legacy flags from very old JDKs as a "required step to unlock Flight Recorder".

**`settings=profile`** can increase profiling overhead and file size. When comparing absolute throughput/latency, measure JFR overhead and optionally run a **non-profiling** pass alongside. JFR must not unfairly penalize a collector.

### 11.2. JFR via `jcmd`

If the service is already running and JDK tools/permissions permit:

~~~bash
jcmd
jcmd 12345 JFR.start name=gc-trial settings=profile duration=120s filename=gc-trial.jfr
jcmd 12345 JFR.check
~~~

`12345` is an **illustrative PID**; substitute the real PID; `duration=120s` is only an example. `JFR.start` arguments may vary by JDK version. Do not substitute a short recording that misses peak load for steady-state testing.

### 11.3. `jcmd` and MXBeans

~~~bash
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
~~~

These commands inspect JVM args, effective flags, and heap information. Some commands may be unavailable depending on VM/provider or blocked by attach permissions. Never fabricate numbers if a tool fails; document the measurement limitation.

Via the Java Management API you can query:

- `ManagementFactory.getGarbageCollectorMXBeans()`;
- `ManagementFactory.getMemoryMXBean()`;
- `MemoryUsage.getUsed()/getCommitted()/getMax()`;
- `GarbageCollectorMXBean.getCollectionCount()/getCollectionTime()`.

**Warning:** MXBeans can return `-1` when data is undefined; bean names/counts and event semantics vary across collectors. Treat them as **supplementary telemetry**, never as proof of total `collectionTime` CPU cost.

### 11.4. OS/Container Metrics

Java heap metrics do not show total process memory footprint. Supplement with:

- Process RSS, container working set/usage, cgroup memory peak.
- CPU used/CPU throttling; CPU quota ratio.
- GC/JVM native memory when needed; NMT can be enabled per JDK docs.
- Network I/O, DB latency, event-loop queue depth, and backpressure.
- Pod restarts/OOMKilled, page faults, and disk I/O.

NMT (Native Memory Tracking) helps inspect certain native regions if enabled at startup; because it has overhead, record which experiments enabled it:

~~~bash
java -XX:NativeMemoryTracking=summary -XX:+UseG1GC -Xmx512m -jar app.jar
~~~

Once running, inspect with the real PID:

~~~bash
jcmd 12345 VM.native_memory summary
~~~

Do not call NMT an RSS measurement or a complete native memory meter: NMT tracks only allocations the JVM can account for, not every native allocation from every library.

## 12. Runnable Java 17+ Example: Controlled Allocation Workload

The demo's goal **is not** to declare a winning collector. It creates an identical object/array allocation pattern, warms up, measures multiple runs using `System.nanoTime()`, and logs heap and GC MXBean diagnostics so learners see how to structure experiments. To measure latency SLOs, you still need a real workload and load generator.

Create **`GcComparisonDemo.java`**:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.List;
import java.util.Locale;

public final class GcComparisonDemo {
    private static final int ROUNDS = 12_000;
    private static final int BLOCK_BYTES = 8 * 1024;
    private static final int RETAINED_SLOTS = 128;
    private static final int WARMUPS = 2;
    private static final int MEASUREMENTS = 5;

    private static volatile long sink;

    private static long work(int seed) {
        byte[][] retained = new byte[RETAINED_SLOTS][];
        long checksum = 0;

        for (int i = 0; i < ROUNDS; i++) {
            byte[] block = new byte[BLOCK_BYTES];
            block[0] = (byte) (i + seed);
            block[BLOCK_BYTES - 1] = (byte) (i >>> 6);
            retained[i % RETAINED_SLOTS] = block;
            checksum += block[0] & 0xff;
            checksum += block[BLOCK_BYTES - 1] & 0xff;
        }

        // Keep a read pass across reachable arrays.
        for (byte[] block : retained) {
            checksum += block[0] & 0xff;
        }
        return checksum;
    }

    private static long heapUsed() {
        MemoryUsage usage = ManagementFactory
                .getMemoryMXBean().getHeapMemoryUsage();
        return usage.getUsed();
    }

    public static void main(String[] args) {
        System.out.println(
                "workload=arrays; rounds=12000; bytes=8192; retained=128");
        System.out.println(
                "warmups=2; measured_runs=5");
        System.out.println(
                "run,elapsed_ms,ns_per_array,heap_used_after_bytes");

        for (int i = 0; i < WARMUPS; i++) {
            sink = work(i);
        }

        for (int run = 1; run <= MEASUREMENTS; run++) {
            long started = System.nanoTime();
            sink = work(100 + run);
            long elapsed = System.nanoTime() - started;

            double elapsedMs = elapsed / 1_000_000.0;
            double nsPerArray = (double) elapsed / ROUNDS;

            System.out.printf(Locale.ROOT,
                    "%d,%.3f,%.1f,%d%n",
                    run, elapsedMs, nsPerArray, heapUsed());
        }

        System.out.println("gc_beans:");
        List<GarbageCollectorMXBean> beans =
                ManagementFactory.getGarbageCollectorMXBeans();
        for (GarbageCollectorMXBean bean : beans) {
            System.out.println(bean.getName()
                    + ",collections=" + bean.getCollectionCount()
                    + ",collection_time_ms="
                    + bean.getCollectionTime());
        }
        System.out.println("checksum_positive=" + (sink > 0));
    }
}
~~~

### 12.1. Compile

~~~bash
javac GcComparisonDemo.java
~~~

The `java.lang.management` and `java.util` APIs used are stable; on compilers supporting Java 15 target, you can run:

~~~bash
javac --release 15 GcComparisonDemo.java
~~~

No preview features are used. **The collector is still chosen by runtime flags**, regardless of compiler target.

### 12.2. Run with G1, ZGC, Shenandoah

~~~bash
java -XX:+UseG1GC -Xms128m -Xmx512m GcComparisonDemo
java -XX:+UseZGC -Xms128m -Xmx512m GcComparisonDemo
java -XX:+UseShenandoahGC -Xms128m -Xmx512m GcComparisonDemo
~~~

Run the Shenandoah command only when the probe confirms runtime support. To enable logging, add `-Xlog:gc=info:file=...` as in Section 9.

### 12.3. Stdout: Deterministic vs. Variable Parts

**The first three lines have deterministic content:**

~~~text
workload=arrays; rounds=12000; bytes=8192; retained=128
warmups=2; measured_runs=5
run,elapsed_ms,ns_per_array,heap_used_after_bytes
~~~

Then the program prints **five directly measured data rows** in the format:

~~~text
run,elapsed_ms,ns_per_array,heap_used_after_bytes
~~~

**Exact numeric values for the data rows** cannot be stated without running on a real JVM/OS; they vary with JIT, GC, CPU, scheduling, and heap. Next come `gc_beans:`, actual bean names/counters, and the final line `checksum_positive=true`. Do not invent a fixed timing table or fixed collection count.

**Key points for understanding the code:**

- `ROUNDS=12000` and `BLOCK_BYTES=8192` allocate **98,304,000 nominal array payload bytes per trial** (excluding headers and auxiliary allocations).
- `RETAINED_SLOTS=128` keeps roughly **1 MiB of array payload** live until method end; most older arrays can be reclaimed by GC.
- `WARMUPS=2` gives the JIT and runtime a chance to warm up; **it does not guarantee steady state** for a microbenchmark.
- `MEASUREMENTS=5` are measured runs within **one process**, not a substitute for five **fresh-process trials**.
- `System.nanoTime()` measures elapsed time per run, not request latency.
- `heapUsed()` snapshots heap used **at one instant after a run**, not peak heap/RSS.
- `getCollectionCount()/getCollectionTime()` are telemetry; `-1` means values may be undefined, and semantics vary.
- `sink` is volatile so workload effects stay observable; however, the JIT may still optimize differently across collectors/JDKs, so never use this demo as production performance proof.

### 12.4. Pitfalls Microbenchmarks Can Encounter

- Warm-up too short for JIT/libraries to stabilize.
- Workload overly uniform, lacking real payloads, caches, databases, and concurrent requests.
- GC not stressed on small or overly generous heaps.
- CPU caches and memory allocator behavior causing elapsed run jitter.
- JIT optimizing away operations unnecessary for the observable result.
- Printing to stdout inside the timed region adds I/O overhead; the demo prints only **after** the `nanoTime` interval finishes.
- Measuring without separating application throughput from GC overhead.
- GC bean counters insufficient to characterize STW pause distributions.

For production decisions, use real workloads and a dedicated benchmark harness such as **JMH** for microbenchmarks, combined with end-to-end load tests for SLOs. Never rely on a simple `main` program as final proof.

## 13. Verification Formulas and Reporting Metrics

### 13.1. A Summary Table Must Clarify Measurement Basis

Instead of plugging "plausible-looking" numbers into a report, tie every result row to:

- Collector + mode;
- JDK runtime binary/build ID;
- Heap settings and container CPU/memory budget;
- Traffic shape and duration;
- Number of trials and warm-up criteria;
- **Actually measured** p99 latency, throughput, RSS, CPU, pauses, and error rate;
- Measurement tools and links to GC logs/JFR/metrics.

### 13.2. Throughput Calculation Example

Suppose **one specific trial** completes 120,000 successful requests in 60 seconds. Then:

~~~text
throughput = 120000 / 60 = 2000 requests/s
~~~

This is merely an **arithmetic example** explaining the formula, not a measurement of G1/ZGC/Shenandoah.

### 13.3. Evaluating p99 Focus Properly

A metric `GC pause p99=2 ms` **does not** guarantee `request latency p99≤2 ms`. A request may:

- Wait 50 ms on a database;
- Wait 20 ms on a lock;
- Experience CPU scheduling delays;
- Hit a 1 ms GC pause;
- Undergo network retries and serialization;
- Hit allocation stalls/concurrent GC contention.

These components do not always add linearly on every request, yet they show **why end-to-end traces are essential**.

### 13.4. Assessing Variance and Uncertainty

If G1's median throughput is 2,000 requests/s and ZGC's is 1,980 requests/s while runs naturally fluctuate by ±100, there is no basis to claim ZGC is "1% worse". Increase trial counts or reduce noise.

Report:

- Median + min/max or appropriate confidence interval.
- Per-trial p99 and aggregation method.
- Errors/timeouts alongside throughput.
- Peak footprint and CPU throttling.
- GC logs/JFR explaining outliers.
- **Support unavailable** cases rather than silently dropping candidates.

## 14. Reading GC Logs: "Short Pause" Does Not Mean "Cheap GC"

### 14.1. G1

In G1, inspect:

- `Pause Young`, `Pause Mixed`;
- Full GCs if any, and their causes;
- Evacuation failures, humongous allocations, region pressure;
- Pause durations relative to target and application p99;
- Concurrent marking, CPU overhead, and heap usage.

**`-XX:MaxGCPauseMillis` is a target, not a hard cap.** With large live sets, low heap headroom, or throttled CPU, pauses can exceed the target. Never drop outliers from analysis.

### 14.2. ZGC

In modern ZGC, observe:

- Young/old cycles in generational mode (JDK 24+);
- Explicitly named **STW pauses** in logs;
- Concurrent phases and CPU cost;
- Allocation stalls, heap pressure, and footprint;
- Committed/uncommitted memory and container RSS.

If GC pauses are tiny while response p99 is bad, inspect CPU throttling, allocation stalls, lock contention, and memory pressure. Do not conclude ZGC "has no impact" merely because the pause chart looks small.

### 14.3. Shenandoah

When supported, explicitly record:

- SATB or generational mode;
- Concurrent marking/evacuation/update phases;
- Degenerated/full GCs and their causes;
- Allocation pacing/stalls;
- Heap/cgroup headroom and CPU throttling;
- Pauses and application latency.

In particular, a **rare degenerated/full GC** can be critical for SLOs even when most pauses are short. Never exclude unfavorable periods from the data window as "unrepresentative".

### 14.4. Safepoints Differ from GC Pauses

A safepoint can stem from VM operations **other than GC**. Looking only at end-to-end latency cannot attribute every stall to GC. `-Xlog:safepoint` or JFR helps separate causes, mindful of overhead. Comparing collectors without distinguishing pause causes leads to false conclusions.

## 15. Symptom-Based Diagnostic Matrix

| Symptom | Possible causes | What to check first |
| --- | --- | --- |
| High request p99, low GC pauses | DB, locks, network, CPU throttling, allocation stalls | App tracing, CPU, queueing, allocation stalls |
| G1 Young GC pauses exceed target | Large live data, evacuation/root scanning, heap pressure | `gc+phases` logs, heap sizing, CPU |
| Rare but very long G1 Full GC | Heap exhaustion, evacuation failure, humongous objects | Full GC cause, heap dump, allocation profile |
| ZGC experiences many allocation stalls | Concurrent GC cannot reclaim fast enough for allocation | Xmx/headroom, CPU throttling, live set |
| Shenandoah hits degenerated GC | Concurrent GC slow/insufficient free regions | GC logs, CPU/headroom, allocation rate |
| RSS larger than Xmx | Native/metaspace/stacks/direct buffers and mappings | Process RSS, NMT/JFR, container metrics |
| High CPU after switching GC | Concurrent threads, barriers, more frequent cycles | CPU profiles, throughput, GC logs |
| Throughput rises but p99 worsens | Collector favors throughput or causes pause outliers | p99/p99.9, STW pauses, tail tracing |
| Good p99 yet container OOMKilled | Native memory + heap exceed cgroup limit | RSS, cgroup memory, native overhead |
| Shenandoah option unrecognized | Unsupported by vendor/build/platform | `java -version`, probe flag, image digest |
| Generational Shenandoah flag rejected | JDK/mode unsupported | JDK 25+ build and `PrintFlagsFinal` |
| "Unusual" GC bean counts/times | Different semantics/bean naming or `-1` | GC logs/JFR instead of ranking by bean counts |
| Raising `-Xmx` improves p99 | Reduced heap pressure, though memory cost rises | Trade-off RSS/CPU; test memory limits |
| First run is slower | Class loading, JIT compilation, caches | Warm-up, steady state, repeated trials |
| Running all 3 collectors simultaneously hurts numbers | CPU/RAM/network contention | Sequential trials or isolated resources |
| Switching JDK vendor for Shenandoah changes perf | Different runtime/JIT/libraries | Note confounder; re-baseline on same vendor |

## 16. Common Reasoning Errors

### False: "Smallest GC pause = best collector"

GC pause is one metric. A collector may have tiny pauses yet cause **concurrent CPU contention**, lowering throughput or raising request scheduling latency. Decide based on **business SLOs and resource budgets**.

### False: "No GC logs = no GC"

The application may lack sufficient allocation pressure, logging may lack the right tags, logs may be redirected, or the collector may not emit phases in the window. Verify collector/mode via startup logs and flags; do not conclude from silence.

### False: "MXBean `collectionTime` is total GC CPU time"

`getCollectionTime()` is telemetry per the bean contract, **not total CPU of all GC threads**, especially with concurrent phases. Do not compare that metric directly across G1, ZGC, and Shenandoah as a complete overhead measure.

### False: "`System.gc()` makes benchmarks fair"

`System.gc()` is an explicit GC request whose handling depends on collector/flags; it can distort workloads and is not equivalent across collectors. Do not call it in a loop to force "equal GC counts" when comparing production performance.

### False: "Blog X showed G1 had higher p99 than ZGC, so our system will too"

Workloads, live sets, heaps, CPUs, runtime versions, OS, and JDK implementations differ. GC performance can flip when object lifetime patterns or traffic change. **Measure your actual application.**

### False: "A single few-second run is enough"

JIT warm-up, class loading, heap state, caches, and background noise can overwhelm GC effects. You need **repeated trials, steady state, sufficient sample size, and identical workloads**.

### False: "Without Shenandoah, we can still report three collectors"

No. An **unsupported/unavailable** status is an important experimental finding. Never use fallback collector results and re-label them.

### False: "Changing JDK + GC together still isolates GC differences"

No. Across JDKs, JIT, libraries, heap layouts, intrinsics, and defaults can all change. Conclude only "overall configuration A vs. B", not collector alone.

## 17. Proposed Practical Benchmarking Workflow

### Phase 1 — Define Questions and SLOs

State the problem clearly: e.g., "Reduce API p99 latency at 2× traffic without exceeding 4 GiB container memory and CPU quota." Choose metrics and acceptance criteria before running, not after seeing results.

### Phase 2 — Verify Build Support

Run `java -version` and probe G1/ZGC/Shenandoah flags on the exact target container/host. For Shenandoah, proceed only if the probe succeeds. Record JDK vendor/build/OS/arch.

### Phase 3 — Standardize the Experiment

Use the same binary/dependencies, CPU quota, heap min/max, container memory, data, connections, concurrency, and arrival schedule. Do not run experiments when the node suffers noisy-neighbor contention or monitoring drops data.

### Phase 4 — Warm-Up

Let the application start, JIT compile, and caches warm; begin measuring only after throughput/latency stabilize per defined criteria. Record warm-up length separately and exclude warm-up from steady-state numbers when evaluating steady-state latency.

### Phase 5 — Measure Repeated Trials

Test each collector in a fresh process, repeating at least several times and rotating run order (e.g., G1/ZGC/Shenandoah then Shenandoah/G1/ZGC) to avoid time-dependent system bias. Record all errors/timeouts.

### Phase 6 — Collect Observations

GC logs/JFR, p99 API latency, throughput, CPU, RSS, heap, allocation stalls, and OOME/full/degenerated cycles. Use consistent naming and telemetry scripts.

### Phase 7 — Analyze and Tune Separately

Check which candidate meets SLOs, weighing throughput/memory costs. If needed, tune each collector within resource budgets and re-run. Do not keep removed flags merely because they were used on Java 15/21.

### Phase 8 — Canary and Rollback

Deploy a canary with the chosen collector, monitoring GC pauses + **application p99 + RSS + CPU + error rate**, with rollback plans for both flags and image if targets fail. Never decide from one microbenchmark.

## 18. Knowledge Check Exercises

**Question 1.** In HotSpot JDK 27, what is the default collector, and why should benchmarks still specify `-XX:+UseG1GC`?

**Answer:** **G1** per JEP 523. Specifying the flag explicitly eliminates ambiguity when scripts/env vars alter defaults or inject GC options.

**Question 2.** On JDK 27, does `-XX:+UseZGC` use generational or non-generational ZGC?

**Answer:** **Generational-only.** Non-generational ZGC was removed in JDK 24; do not use the legacy `ZGenerational` flag.

**Question 3.** Why can you not assume Shenandoah can be benchmarked on every JDK 27 installation?

**Answer:** Collector support depends on vendor/build/platform. Run `java -XX:+UseShenandoahGC -version` on the exact runtime; if unsupported, report it and never fake a trial.

**Question 4.** On JDK 25–27 builds supporting Shenandoah, how do you select Generational Shenandoah?

**Answer:** `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational`. `satb` mode remains the default per verified documentation.

**Question 5.** Does `GC pause p99=1ms` mean request p99 is also 1ms?

**Answer:** No. Request latency includes I/O, locks, queueing, CPU, and other costs; low GC pauses do not guarantee end-to-end latency.

**Question 6.** Why measure process RSS when all three runs use the same `-Xmx2g`?

**Answer:** `Xmx` bounds the Java heap, excluding native memory, thread stacks, metaspace, code cache, and GC overhead. RSS/working set can differ.

**Question 7.** If ZGC uses more CPU and has lower throughput than G1, yet achieves lower p99, which collector "wins"?

**Answer:** It depends on SLOs and resource budgets. If the app prioritizes latency and still meets throughput/CPU requirements, ZGC may fit; if the cost is unacceptable, G1 may fit.

**Question 8.** Should concurrent GC phase durations be added to total STW pause time?

**Answer:** No. Concurrent phases do not stop all mutators for their full duration; distinguish event types.

**Question 9.** Why not compare only `getCollectionCount()` between G1 and Shenandoah?

**Answer:** GC cycles/generations/beans and semantics differ; many small cycles do not prove worse latency/throughput. Application metrics + logs are required.

**Question 10.** An experiment runs G1 on JDK 27 and Shenandoah on JDK 25 from another vendor. Is that a GC-only comparison?

**Answer:** No. JVM/version/vendor are confounders. Report it as a configuration comparison or find a shared build to isolate the collector.

**Question 11.** Why run trials in multiple rotated orders and repeat them?

**Answer:** To reduce bias from host thermals, caching, background load, GC warm-up, and system variance, providing a spread rather than a lucky single number.

**Question 12.** Does `System.gc()` force every collector to perform "one equal cycle" for a fair comparison?

**Answer:** No. Explicit GC semantics depend on collector/flags and can distort workloads; measure realistic allocations/traffic instead.

**Question 13.** Why can a collector with low pauses still cause allocation stalls?

**Answer:** Concurrent GC needs time and CPU to reclaim memory; if allocation outpaces reclamation or heap lacks headroom, mutators can block waiting to allocate.

**Question 14.** What goes wrong if timed-out requests are excluded from percentiles?

**Answer:** Tail latency is underestimated by omitting the slowest/failed requests. Report error/timeout rates and handle sample policies transparently.

**Question 15.** Is `System.nanoTime()` or `System.currentTimeMillis()` better for measuring trial elapsed time?

**Answer:** `System.nanoTime()`, because it provides monotonic elapsed timing within the JVM, avoiding wall-clock adjustments.

**Question 16.** Why is the Java benchmark code in Section 12 insufficient to choose a production collector?

**Answer:** It measures only a short allocation pattern without modeling real concurrency, I/O, DB, request SLOs, workload variations, or long steady states. Real application load tests are needed.

**Question 17.** If JFR `profile` is enabled only for ZGC and not for G1, is the throughput comparison completely fair?

**Answer:** No. Profiling overhead can differ; measure under identical conditions and separate profiling passes from primary performance passes if needed.

**Question 18.** If the JDK reports `-XX:+UseShenandoahGC` as unsupported, should you drop the flag and still label the trial "Shenandoah"?

**Answer:** No. Report **unavailable** or use a supporting build and disclose the confounder; never falsify collector identity.

## 19. Pre-Report Conclusion Checklist

- [ ] Recorded JDK vendor, version, VM build, OS/architecture.
- [ ] All three trials ran with actual GC options verified at startup.
- [ ] If Shenandoah is absent: reported unavailable, never silently fell back.
- [ ] Understood ZGC is generational-only on JDK 24+.
- [ ] Explicitly recorded Shenandoah SATB vs. generational mode on supporting builds.
- [ ] Used identical `-Xms`/`-Xmx` and container memory/CPU budgets for baseline.
- [ ] Kept application build, traffic schedule, and data fixed across trials.
- [ ] Included warm-up, steady state, sufficient samples, and multiple fresh-process runs.
- [ ] Did not run collectors concurrently if sharing host resources.
- [ ] Collected p50/p95/p99/p99.9 application latency and throughput/errors.
- [ ] Collected GC pause distributions and separated concurrent phases.
- [ ] Collected CPU utilization/throttling, RSS, heap usage, and allocation rate.
- [ ] Checked logs/JFR evidence for OOME, full/degenerated GCs, and allocation stalls.
- [ ] Used consistent time and memory units in the report.
- [ ] Documented logging/JFR overhead.
- [ ] Avoided using MXBean `collectionCount`/`collectionTime` directly for final ranking.
- [ ] Did not claim a short `main` benchmark as production proof.
- [ ] Inspected p99 outliers and explained non-GC causes where present.
- [ ] Separated tuning experiments when needed, without mixing them into GC-only baselines.
- [ ] Based decisions on SLO + cost, with canary/rollback plans.

## 20. Current Official Technical Sources

- **Oracle JDK 27 — HotSpot Garbage Collection Tuning Guide:** https://docs.oracle.com/en/java/javase/27/gctuning/index.html
- **Oracle JDK 27 — Garbage-First (G1) Collector:** https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html
- **Oracle JDK 27 — Java command / Unified GC logging:** https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html
- **Oracle JDK 27 — Significant Changes / G1 default everywhere:** https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html
- **JEP 523 — G1 Default Garbage Collector in All Environments (JDK 27):** https://openjdk.org/jeps/523
- **JEP 490 — ZGC: Remove the Non-Generational Mode (JDK 24):** https://openjdk.org/jeps/490
- **JEP 521 — Generational Shenandoah Product (JDK 25):** https://openjdk.org/jeps/521
- **Oracle JDK 25 — jcmd Tool / JFR commands:** https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html
- **Java SE 17 — GarbageCollectorMXBean:** https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html
- **Java SE 17 — MemoryMXBean:** https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MemoryMXBean.html
- **Java SE 17 — System.nanoTime():** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html
- **OpenJDK — Java Microbenchmark Harness (JMH):** https://github.com/openjdk/jmh

**Conclusion:** comparing G1, ZGC, and Shenandoah is an **experiment in trade-offs**, not a fixed leaderboard. G1 is HotSpot JDK 27's default and typically balances throughput and pauses; ZGC uses generational mode on JDK 24+ and optimizes for low pauses; Shenandoah is a candidate only when **supported by the JDK build/platform**, with SATB vs. generational explicitly noted. To pick the right collector for your application, **hold environmental variables constant**, verify the collector actually running, measure **application p99 + GC pauses + throughput + CPU/RSS + stalls**, repeat trials, and decide based on SLOs, cost, and operability. Never conclude from a single GC log line, an MXBean value, or a short microbenchmark.
