# Pause-Time Guarantee Limits in G1 Parallel Full GC (Java 10+)

## 1. Core Question: Can You Guarantee "GC Never Pauses Over 50 ms"?

**No.** With G1 (Garbage-First Garbage Collector), the flag `-XX:MaxGCPauseMillis=50` only sets a **soft pause-time goal**. HotSpot tries to adjust routine GC activities to meet the target with high probability, **not guaranteeing all pauses stay at or below 50 ms**.

Even when using **Parallel Full GC for G1**, introduced in **Java 10 via JEP 307**, a **Full GC remains stop-the-world (STW)**: application threads must pause while multiple GC workers execute cleanup/compaction work together. **Parallelizing work inside Full GC** can shorten pause duration compared to the pre-Java-10 single-threaded approach, yet **does not turn Full GC into a concurrent collection**, does not establish a hard deadline, and does not replace application-level latency management.

### Three Most Important Conclusions

1. **`-XX:MaxGCPauseMillis=N` is not an SLA.** A G1 pause can exceed N ms, both for Young/Mixed GC and when Full GC occurs.
2. **Parallel does not mean not stopping the application.** Multiple workers process Full GC simultaneously, yet application threads still must wait until STW finishes.
3. **The primary strategy is limiting Full GC**, rather than merely trying to raise GC worker count: size the heap sensibly, reduce allocation/retention pressure, allow concurrent marking to finish in time, and track logs/latency on real workloads.

In this lesson, "**pause-time guarantee limits**" accurately means **G1 does not provide a hard bound for every pause**. If a product has strict latency requirements, measure, choose an appropriate GC/runtime, and design the system accordingly; a single flag cannot stand in for SLO evidence.

## 2. How Does G1 Work Normally?

G1 divides the Java heap into many **regions** and tries to reclaim high-yield regions first. It uses work running **concurrently with the application** (*concurrent*) to track live objects and plan reclamation, along with **STW evacuation** passes to copy live objects out of selected regions.

Key concepts:

| Mechanism | Does the Application Stop? | Role |
| --- | --- | --- |
| **Young GC / G1 Evacuation Pause** | Yes, STW | Reclaims young regions; copies live objects using GC workers |
| **Mixed GC** | Yes, STW | Evacuates young regions alongside selected old regions |
| **Concurrent marking** | Mostly runs with app, yet has STW points | Analyzes live data and prepares to reclaim old regions |
| **Remark/Cleanup** | Has STW stages | Completes concurrent cycle work and prepares collection sets |
| **Full GC / G1 Compaction Pause** | **Yes, whole-heap STW** | Fallback when G1 cannot reclaim enough memory via normal mechanisms or upon other requests |

G1 tries to split reclamation work into small steps to improve the odds of meeting the pause goal. These small steps still carry overhead and can still run longer than predicted.

### 2.1. Distinguishing "Concurrent" and "Parallel"

- **Concurrent:** GC performs work while application threads remain active. This shrinks work inside pauses, though it can consume extra CPU.
- **Parallel:** multiple GC workers perform one GC task together; it **can** happen inside an STW pause.
- **Stop-the-world:** application Java execution threads are paused so GC completes a stage requiring consistency.

Therefore, "**G1 Parallel Full GC**" does not contradict "**Full GC still stops the entire application**."

### 2.2. G1 Is Not a Real-Time Collector

The **Java SE 27 — Garbage-First (G1) Garbage Collector** documentation states G1 **is not a real-time collector**. It tries to meet the pause-time target with high probability over a sustained operating period, **without providing an absolute guarantee for each individual pause**.

This is inherent to a collector balancing **throughput, heap efficiency, and latency**, not a bug unique to Java 10 or any particular JDK release.

## 3. What Did Java 10 Change? JEP 307

Before **Java 10**, when G1 had to execute a fallback Full GC, it used a **single-threaded** mark-sweep-compact algorithm. Because Full GC can scan and compact the entire heap, this caused particularly adverse long pauses when G1 had been chosen specifically to curb latency.

**JEP 307 — Parallel Full GC for G1**, delivered in Java 10, brought parallelism into **G1 Full GC** phases. As a result, multiple GC workers can participate in marking, computing compaction locations, and moving/processing objects during a single Full GC.

### 3.1. What Improved

- Utilizes multiple CPU workers instead of forcing one worker to handle the whole Full GC.
- Can reduce **wall-clock pause duration** of Full GC when workload size fits and parallelization overhead is offset.
- Mitigates the impact of certain fallback Full GC scenarios compared to historical single-threaded G1.

### 3.2. What Is Not Guaranteed

- **Does not** eliminate STW.
- **Does not** turn Full GC into a concurrent GC.
- **Does not** guarantee Full GC is always faster across all heap sizes, CPU counts, container quotas, or object-graph shapes.
- **Does not** guarantee pause ≤ `MaxGCPauseMillis`.
- **Does not** guarantee application response time ≤ GC pause target.
- **Does not** fix root causes like heap exhaustion, promotion/evacuation failure, or humongous-object fragmentation.

Thus, if a product suffers prolonged Full GCs, the durable solution is rarely "turn on a parallel flag" — G1 on modern JDKs already has it. You need to find **why Full GC occurs** and **how much it affects latency**.

### 3.3. How Does `-XX:ParallelGCThreads` Affect It?

```text
-XX:ParallelGCThreads=N
```

This flag sets the maximum GC workers for **parallel stop-the-world** phases in supporting collectors, including G1's Young/Mixed and Full GC tasks. In current G1, actual workers used can still be **adjusted by JVM ergonomics** based on CPU/heap and per-pause conditions.

**Important:** raising `ParallelGCThreads` is not a "linear pause-reduction" solution. Limiting factors include:

- actual parallelizability of the algorithm;
- volume of live objects and references to traverse;
- coordination/synchronization overhead across workers;
- memory, cache, NUMA, and bandwidth performance;
- container CPU quota/throttling;
- phases that cannot be divided completely evenly.

The lab example below uses `-XX:ParallelGCThreads=2` **only to make logs easy to inspect**, not as a recommendation to set 2 threads in production.

### 3.4. Difference from `-XX:ConcGCThreads`

`-XX:ConcGCThreads` partly controls **concurrent marking** thread count; it is not the same parameter as the GC worker count for STW Full GC. When concurrent marking falls behind allocation rate, concurrent workers may be worth investigating, yet do not arbitrarily raise both thread types without measuring CPU and GC phases.

## 4. `-XX:MaxGCPauseMillis` Is a Goal, Not a Hard Bound

Example:

```bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=50 MyApplication
```

This command is a **configuration illustration**; `MyApplication` is just an example class name, not part of the hands-on exercise. Meaning:

> Sets a **target of about 50 ms for the GC pauses G1 regulates**; the JVM tries to optimize collection set size and GC decisions using a cost model to approach the goal.

It **does not** mean:

> The JVM will cap every GC pause at exactly 50 ms, and a Full GC will stop itself when 50 ms elapses.

### 4.1. Why Can't GC "Stop Mid-Way" to Keep an Appointment?

During an STW phase, the JVM must preserve heap and object-reference correctness. Once it starts work that must finish for safety — especially **Full GC compacting the entire heap** — it cannot simply resume the application with unadjusted pointers just because a target timer expired.

G1 **predicts** the cost of routine collections, adjusting how many regions to collect and many dynamic parameters. This is an **adaptive heuristic**, not a hard real-time scheduler able to safely preempt any GC operation by deadline.

### 4.2. Young/Mixed Can Still Exceed the Goal

Even in Young/Mixed GC, actual time can exceed predictions due to:

- unexpectedly high object survival, forcing copying of many live objects;
- many references/remembered-set entries and root scanning;
- costly reference processing or class unloading;
- OS scheduling, CPU throttling, page faults, or memory pressure;
- concurrent work falling behind, leaving larger processing volume;
- insufficient memory for normal evacuation.

Therefore, a Young GC log showing a **1.92 ms** pause despite a **1 ms** target is entirely possible; the JVM does not view that as breaking a hard deadline.

### 4.3. Full GC Is Not Bound by the Pause Target

**Fallback Full GC is an especially hard-to-bound scenario**: it may need to inspect and compact a huge share or all of the heap, depending on live data volume, heap fragmentation, memory, and parallelizability.

JEP 307 can make that process **shorter by splitting work across multiple workers**, yet `MaxGCPauseMillis` does not turn Full GC into a series of small pauses automatically capped at N ms.

An operator seeing:

```text
-XX:MaxGCPauseMillis=50
GC(...) Pause Full (...) ... 470.123ms
```

must not immediately conclude HotSpot "ignored a hard constraint" or has a "GC bug." This is a **hypothetical example** of a prolonged Full GC whose cause needs investigating; G1 never promised every Full GC stays under 50 ms.

### 4.4. The 200 ms Default Is Not a Default SLA

Modern JDK G1 documentation states **`-XX:MaxGCPauseMillis=200`** is the **default goal**, not "every 200 ms the application runs at least once," nor "GC must always finish within 200 ms."

Measure **the application's own** latency; do not use the 200 ms default to conclude a product meets its SLO.

## 5. Why Must G1 Still Run Full GC?

G1's design prioritizes **avoiding Full GC** via concurrent marking cycles and incremental region reclamation. Yet this is a finite system: when an application allocates/retains memory faster than G1 can clean, it may need **Full GC** to find and compact free space.

### 5.1. Evacuation Failure Due to Lack of Destination Regions

During a Young/Mixed evacuation, G1 needs destination regions to relocate live objects. If the heap lacks enough destination regions, GC may hit **Evacuation Failure: Allocation**.

This is a risk signal: if G1 cannot reclaim enough to continue allocating, it may have to execute fallback Full GC. In newer JDK logs, failures may also involve **Pinned** objects held stationary by certain native/JNI interactions; read both cause types according to the specific log.

**Do not assume every Evacuation Failure immediately produces a Full GC**: G1 has other handling/fallback steps. Read the actual event sequence and outcomes.

### 5.2. Concurrent Marking Not Finishing in Time

G1 wants to finish marking while the application runs to identify reclaimable old regions. If allocation/promotion rate climbs rapidly or marking starts too late, G1 may lack enough info/time to reclaim old gen before the heap nearly fills.

Signs can include:

- old-generation occupancy climbing continuously;
- multiple back-to-back mixed/young pauses;
- prolonged concurrent cycles;
- evacuation failures or Full GC due to allocation failure;
- low free regions while the application still needs to allocate.

The tuning goal is **allowing reclamation to keep up with live-data creation**, not merely adjusting the pause target.

### 5.3. Humongous Objects and Fragmentation

G1 splits the heap into regions; a **humongous object** is usually an object **larger than half a G1 region**, allocated in special regions. Large/long-lived objects can exhaust contiguous free regions while total free memory is not completely zero.

As a result, you may see:

- rising humongous region count;
- no sufficiently long contiguous sequence of free regions;
- Full GC due to allocation/fragmentation pressure;
- OutOfMemoryError if Full GC cannot free enough room.

Do not raise `-XX:G1HeapRegionSize` as a "secret recipe" for every workload. Inspect **humongous-region metrics, object sizes, and throughput/latency** to weigh reducing humongous objects or adjusting region size.

### 5.4. Full GC Due to Explicit Requests

A `System.gc()` call or an external tool can request a full-heap collection. Yet `System.gc()` is only a **request**, not a contract saying "every call definitely produces one STW Full GC" on all JVMs/configurations.

HotSpot has options such as:

- `-XX:+ExplicitGCInvokesConcurrent`: can redirect explicit GC to a concurrent cycle in supported scenarios.
- `-XX:+DisableExplicitGC`: ignores explicit GC requests.

**Do not add `System.gc()` to production code to "avoid long Full GCs."** That can trigger unnecessary pauses. The hands-on exercise below uses this call **only to create an observable diagnostic event**, and explains clearly why not to use it as a GC strategy.

## 6. Reading Logs to Distinguish Pause Target from Actual Results

Modern JDKs support **unified logging**. A common setup:

```bash
java -XX:+UseG1GC -Xlog:gc*=info:file=gc.log:uptime,level,tags MyApplication
```

This is a sample command; `MyApplication` is an illustrative class name. Check shell syntax/quoting and log-file write permissions in your environment.

In GC logs, distinguish:

| Signal | Interpretation |
| --- | --- |
| `Pause Young (Normal) (G1 Evacuation Pause)` | STW young collection |
| `Pause Young (Mixed) (G1 Evacuation Pause)` | Mixed collection with young and some old regions |
| `Pause Full (G1 Compaction Pause)` | Fallback Full GC heap compaction |
| `Pause Full (System.gc())` | Full GC recorded when JVM handles an explicit GC request in STW form |
| `Using N workers of M for full compaction` | Number of workers JVM used for parallel Full GC work |
| `Evacuation Failure: Allocation` | Insufficient destination regions to move objects during evacuation |
| `Humongous regions: X->Y` | Change in regions occupied by humongous objects |
| `User=... Sys=... Real=...` | CPU user/system and wall-clock time aiding pause diagnosis |

**The duration at the end of `Pause ... 3.590ms` is the actual measured pause of that event**, not the flag's target. Overall request duration is also affected by application code, network, I/O, thread scheduling, and other safepoints.

### 6.1. Example of a Log Exceeding the Pause Target

Suppose the JVM runs with:

```text
-XX:MaxGCPauseMillis=1
-XX:ParallelGCThreads=2
```

A log snippet **actually observed on OpenJDK 24.0.2**:

```text
GC(6) Pause Full (System.gc())
GC(6) Using 2 workers of 2 for full compaction
GC(6) Pause Full (System.gc()) 32M->25M(64M) 3.590ms
```

**Correct conclusion:** the JVM used 2 workers during Full GC, yet the actual pause was **3.590 ms**, exceeding the **1 ms soft goal**. No hard guarantee was broken; GC still had to complete safe work.

**Do not wrongly conclude** every Full GC takes 3.590 ms or 2 workers is always optimal. Numbers vary by JDK, CPU, heap, object graph, and environment. Real logs also include time prefixes, log levels, and tags.

### 6.2. A Young GC Can Also Exceed the Target

In that same test run, the Young GC log recorded:

```text
GC(0) Pause Young (Normal) (G1 Evacuation Pause) 3M->3M(64M) 1.920ms
```

This is a **specific run observation**, illustrating that the 1 ms target is a **soft goal even for routine pauses**. Setting a tiny target does not make the JVM abort GC when the timer expires.

### 6.3. Checking `Real` When Analyzing OS-Related Slowdowns

Oracle docs recommend inspecting the `gc+cpu=info` line:

```text
User=0.19s Sys=0.00s Real=0.01s
```

This is an **illustrative example from documentation**, not a measurement of this lesson's program. When `Real` is unusually high compared to CPU time consumed, inspect CPU sharing/quotas, OS scheduling, page faults, or I/O. Conversely, with multiple GC threads, total `User` time can **exceed** wall-clock `Real`; that is not proof of miscalculated time.

## 7. Standalone Java 17+ Program to Test Soft Limits

The program creates a set of referenced objects, prints **deterministic** counts, and **requests** explicit GC once purely to observe lab logs.

**Warning:** Do not put `System.gc()` into production business code. The demo goal is not benchmarking, does not prove all environments emit Full GC, and does not provide speedup ratios when changing worker counts.

Save file **`G1PauseDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public final class G1PauseDemo {
    public static void main(String[] args) {
        List<byte[]> retained = new ArrayList<>();
        for (int i = 0; i < 96; i++) {
            byte[] block = new byte[256 * 1024];
            block[0] = (byte) i;
            retained.add(block);
        }

        System.out.println("retainedBlocks=" + retained.size());
        System.out.println("retainedMiB=" + (retained.size() * 256 / 1024));

        System.gc(); // Only for demo/diagnostics, do not use for production tuning.

        System.out.println("explicitGcRequested=true");
        System.out.println("retainedStillReachable=" + !retained.isEmpty());
    }
}
```

### 7.1. Compile

```bash
javac --release 17 -encoding UTF-8 G1PauseDemo.java
```

### 7.2. Run with an Experimental Config Having a Tiny Target

```bash
java -Xms64m -Xmx64m -XX:+UseG1GC \
     -XX:MaxGCPauseMillis=1 -XX:ParallelGCThreads=2 \
     "-Xlog:gc*=info:file=g1-demo.log:uptime,level,tags" \
     G1PauseDemo
```

The `\` line continuation is for **POSIX shells**. On PowerShell/Windows CMD, run on a single line:

```powershell
java -Xms64m -Xmx64m -XX:+UseG1GC -XX:MaxGCPauseMillis=1 -XX:ParallelGCThreads=2 "-Xlog:gc*=info:file=g1-demo.log:uptime,level,tags" G1PauseDemo
```

**Why `1 ms`?** Purely to make the boundary of a **soft goal** clear in a small experiment. This is an ultra-low target, not recommended for production servers. Likewise, `-Xms64m -Xmx64m` and `ParallelGCThreads=2` are for lab use only, not good defaults for every application.

### 7.3. Exact Program Stdout

```text
retainedBlocks=96
retainedMiB=24
explicitGcRequested=true
retainedStillReachable=true
```

These lines are determined by code, **independent of whether the JVM ran a Full GC**. `retainedMiB=24` is the total **payload size of 96 byte arrays**, not total heap footprint: Java object headers, alignment, `ArrayList`, and other objects make actual heap used larger.

### 7.4. Reading the GC Log

On POSIX shells:

```bash
grep -E "Pause Full|Pause Young|full compaction" g1-demo.log
```

On PowerShell:

```powershell
Select-String -Path g1-demo.log -Pattern 'Pause Full','Pause Young','full compaction'
```

With **OpenJDK 24.0.2, Windows**, the test run recorded:

```text
GC(6) Pause Full (System.gc())
GC(6) Using 2 workers of 2 for full compaction
GC(6) Pause Full (System.gc()) 32M->25M(64M) 3.590ms
```

These lines are a **log excerpt with prefixes stripped** to focus on the signals. Each run can produce different GC IDs, worker counts, heap usage, and pause durations.

**Why isn't reproducing the exact Full GC guaranteed across all runtimes?**

- `System.gc()` is a **request**, which can be ignored or handled concurrently depending on JVM options.
- Different JVMs/distributions/versions can behave differently from the tested HotSpot build.
- GC ergonomics and CPU/thread availability can differ.
- Order and length of GC events vary by environment.

If running the demo shows no `Pause Full`, do not alter the doc to claim the JVM is broken. Check `UseG1GC`, startup flags, explicit-GC policy, and GC logs. The goal of this lesson is **observation**, not forcing a dangerous OOM state to produce Full GC logs.

### 7.5. Conclusions from the Demo

- Program stdout proves the simulated data was created.
- GC logs, **not stdout**, prove which GC events occurred.
- In the test, a Full GC used **2 workers** yet still lasted longer than `MaxGCPauseMillis=1`.
- Parallel Full GC can shorten STW work, yet has **no hard limit** on pause duration.
- A tiny demo **is not proof** of production application performance; further measurement on real workloads is required.

## 8. How Should `MaxGCPauseMillis` Be Configured Meaningfully?

A useful latency goal should be chosen from the **application's SLO**, not from a hunch that "smaller is always better."

For example, an API needs p99 response time under 200 ms. This is an SLO for **most requests**, not a hard GC deadline. Within a 200 ms budget, there are also:

- CPU time executing business logic;
- network, database, disk I/O;
- scheduling, thread contention;
- safepoint/GC pauses and concurrent GC overhead;
- serialization/deserialization;
- queueing, retries, and downstream dependencies.

Setting `-XX:MaxGCPauseMillis=50` is **a signal to G1 to aim for short pauses**, not granting the application "exactly 150 ms for everything else."

### 8.1. Distinguishing Three Requirement Layers

| Layer | Example | Guaranteed by One G1 Flag? |
| --- | --- | --- |
| **GC target** | `MaxGCPauseMillis=50` | No, soft goal |
| **Observed GC behavior** | p99 GC pause = 34 ms, max = 410 ms in a measurement window | Must collect real metrics, not infer from flag |
| **Application SLO** | p99 HTTP request < 200 ms | Must measure end-to-end request latency; not guaranteed by GC flag |

The numbers in the table are **hypothetical illustrations**, not real benchmarks. When writing acceptance criteria, specify **workload, time window, percentile, resources, and sample count**.

### 8.2. Why Can Lowering the Target Too Far Backfire?

G1 may shrink the young generation or collection set to shorten each pause. When it does, the application can experience:

- more frequent GCs;
- higher CPU/GC overhead;
- less useful CPU time for business code;
- higher promotion pressure or old-gen pressure in some workloads;
- lower throughput even if some Young GCs become shorter.

If G1 cannot meet the goal due to live set and memory pressure, **continuing to lower the target will not make Full GC happen less often**. Examine GC count, pause distribution, CPU, and throughput together.

### 8.3. Avoid Mechanically Locking the Young Generation with Legacy Flags

Current Oracle G1 tuning docs advise **against fixing the young generation size** with options like `-Xmn`/`-XX:NewRatio` if you want adaptive pause-time control to work well.

If you force a fixed young generation size, G1 loses one of its primary levers for regulating pause length. Start with **default ergonomics** alongside a reasonable heap size and pause goal, and only fine-tune deeply after logs pinpoint an issue.

## 9. When Seeing Full GC: Investigate the Cause, Do Not Just Add Threads

### 9.1. Initial Diagnostic Workflow

1. Enable adequate GC logging, e.g., `-Xlog:gc*=info` or log to files with appropriate rotation.
2. Search for **`Pause Full`**, especially `Pause Full (G1 Compaction Pause)` if it is a fallback.
3. Check the **cause**: `Allocation Failure`, `System.gc()`, external tool, fragmentation, or repeated evacuations running out of space.
4. Read pre/post-GC occupancy, old-generation/humongous regions, and free region counts.
5. Check whether concurrent marking cycles finished in time before the heap got nearly full.
6. Inspect live set, allocation rate, promotion rate, and application retained objects.
7. Evaluate CPU quota/throttling, OS memory pressure, and GC worker counts.
8. Correlate GC events with user-request latency spikes.
9. Run A/B benchmarks **changing one group of variables at a time** to measure real impact.
10. If the heap is consistently too small to hold the live set, raising worker counts will not resolve OutOfMemoryError.

### 9.2. When Old Gen Grows Too Fast

First check whether **the application retains too many live objects**. Examples:

- unbounded caches or poor eviction policies;
- continuously growing queue backlogs;
- loading too much batch/data in a single request;
- unintended retention via static collections/listeners;
- heap too small for live set under real load;
- allocations and promotions spiking after a code change.

If the cause lies in storage/retention logic, tuning GC flags can only mask symptoms temporarily. Profile allocations/heap and fix object lifecycles.

### 9.3. Giving Concurrent Marking Enough Time

Oracle G1 tuning suggests investigating:

- heap headroom, `-Xmx`;
- allocation rate into old generation;
- concurrent marking workers `-XX:ConcGCThreads`;
- adaptive IHOP and reserve headroom;
- count/volume of humongous objects.

**There is no "standard speedup flag bundle" for every application.** For example, `G1ReservePercent`/IHOP carry trade-offs and must rely on logs. Try them only after confirming concurrent marking cannot finish in time; then re-measure pause tails and throughput.

### 9.4. When Humongous Allocations Appear

Use `Humongous regions: X->Y` in GC logs to gauge extent. If regions occupied by humongous objects are high, consider:

- reducing allocations of huge arrays/objects;
- splitting objects/buffers if valid for business logic;
- shortening retention/lifetimes of those objects;
- considering adjusting `G1HeapRegionSize` based on profiling;
- increasing heap carefully if the memory budget allows.

Do not raise region size just because you "read it online." Changing region size affects both region management costs and evacuation. Benchmarks must reflect real workloads.

### 9.5. When `System.gc()` Causes Pauses

Look for `Pause Full (System.gc())` in logs; trace the call site in application code, libraries, or operational tools. Calling `System.gc()` as "periodic memory cleanup" is usually an antipattern that can create needless STW pauses.

You can evaluate `-XX:+ExplicitGCInvokesConcurrent` or `-XX:+DisableExplicitGC` **if you understand the consequences and have supporting evidence**. However, do not blindly enable ignoring explicit GC when an app/library depends on its behavioral contract. Every change needs testing and target-version HotSpot docs.

## 10. Monitoring and Evaluating SLOs/Latency

### 10.1. Metrics to Collect

| Metric Group | Meaning |
| --- | --- |
| `Pause Full` count and total time | Is Full GC still a rare fallback or happening frequently? |
| Pause duration histogram (p50/p95/p99/max) | Is the latency tail problematic? |
| Young/Mixed pause frequency | Is GC running too densely? |
| Old occupancy, allocation/promotion rate | Does the heap have enough headroom? |
| Humongous region count, evacuation failures | Is there fragmentation / missing destination regions? |
| Concurrent marking duration | Is G1 finishing marking in time? |
| GC CPU & process CPU | Did tuning trade throughput for latency? |
| End-to-end request p95/p99/p99.9 | What latency do users actually experience? |

If Full GC happens once in 10 million requests, looking only at p99 request latency may **miss the worst tail**. When availability/latency requirements are very strict, track **max pause**, out-of-percentile events, and distributions under load as well.

### 10.2. GC Logs and JFR

JDK Flight Recorder (**JFR**) supports observing GC pauses, allocations, and many runtime events; GC unified logging reveals phase-by-phase detail. Combine:

- **JFR/metrics** to correlate pauses with request latency and CPU;
- **GC logs** to identify Full GCs, causes, and phases;
- **heap/allocation profilers** to locate allocation/retention sources;
- **load tests** under production-like heap, CPU quotas, and deployment settings.

Do not use `System.gc()` duration from a tiny example as a benchmark for a server handling thousands of requests.

### 10.3. Reading the Right Pause Type

A Young GC log exceeding the goal does not prove Full GC happened. Conversely, a long Full GC is not "fixed" simply by lowering `MaxGCPauseMillis`.

Every analysis must clearly state **GC event type**, **actual duration**, **cause**, **before/after heap**, and **load context**.

### 10.4. Safepoints and End-to-End Latency

GC pauses are only **one part** of execution stops an application can experience. Safepoint synchronization, OS scheduling, CPU starvation, locks, blocking I/O, and networking can all add to latency.

Thus, a product with `MaxGCPauseMillis=50` still seeing 2-second requests does not prove GC is the culprit; **correlate timelines**. Likewise, a 500 ms GC pause can affect different numbers of requests depending on workload and scheduling.

## 11. Impact of CPU and Heap Configuration

### 11.1. CPU Limits in Containers

In containers, `-XX:ParallelGCThreads` may be bounded by the CPUs the JVM detects or configured manually, yet even when many workers are reported, **CPU quotas and throttling** can prevent workers from progressing as fast as expected.

Check container CPU limits, cgroup stats, host load, and JVM ergonomics. **Do not assume 8 workers are always 4× faster than 2 workers**.

### 11.2. Heap Too Small

A heap very small relative to the live set causes frequent GC, high promotion pressure, and high risk of Full GC. At the other extreme, raising heap can enlarge memory footprint and lengthen certain GC work if many live objects must be processed.

Do not put a formula like "larger Xmx guarantees smaller pauses" into operational playbooks. Choose heap size based on **live set, allocation rate, container memory budget, and SLOs**.

### 11.3. `Xms`, `Xmx`, and Pretouch

Oracle docs note setting `-Xms` equal to `-Xmx` can avoid runtime heap expansion/shrinking overhead; `-XX:+AlwaysPreTouch` shifts part of physical page allocation cost to startup. This is a **trade-off**: startup may slow down and resident memory rises earlier, yet it reduces runtime page-allocation jitter.

Use it only if OS memory operations are confirmed to contribute noticeably to pauses/latency. Do not treat `AlwaysPreTouch` as a default fix for every small container.

## 12. Why Does Parallel Full GC Still Have Physical Limits?

G1 Full GC is not merely "doing one calculation" divisible cleanly across N CPUs. It must traverse the object graph, identify live objects, arrange/compact data, update references, and ensure heap consistency.

That imposes limits:

1. **Work does not divide evenly.** Certain phases or object-graph shapes keep some workers busier than others.
2. **Finite memory bandwidth.** Multiple workers moving data concurrently can saturate memory bandwidth.
3. **Synchronization overhead.** GC workers must coordinate and update metadata accurately.
4. **Live object volume.** Full GC cannot avoid the cost of handling large amounts of live data.
5. **JVM safepoint/OS time.** Real pause duration can suffer effects outside the compaction algorithm.
6. **GC workers also use CPU.** Increasing parallelism can impact overall system throughput and co-located workloads.
7. **Heap fragmentation and humongous data.** Not every problem can be solved by adding threads.

Hence JEP 307 is an improvement that **reduces fallback Full GC impact**, not **proof of a hard latency guarantee**.

## 13. Strategies When a Product Requires Very Low Latency

If a product requirement is "p99 request latency under 100 ms," choose an approach based on measurements. If the requirement is "never have a pause over 10 ms," recognize G1 does not provide that hard guarantee, and low-latency GC technologies must also be evaluated **within their actual commitment scope**.

Steps to consider:

- reduce allocation and retention in the application;
- choose a heap with enough headroom;
- avoid Full GC fallback;
- optimize individual Young/Mixed GCs based on logs;
- measure GC pause tails alongside request latency;
- test another collector if the priority is ultra-low latency (e.g., ZGC on supported JDKs), yet **do not assume it is a hard real-time collector**;
- account for CPU, heap footprint, throughput, and cost trade-offs;
- test on the exact deployed JDK/OS/CPU/container workload.

**Do not compare "collector A max pause = x ms" from an online benchmark against "collector B max pause = y ms" on a different machine and treat it as a conclusion.** Measure under the same workload, hardware, constraints, and sufficient duration.

## 14. Common Mistakes

**Mistake 1 — Treating `MaxGCPauseMillis=50` as a 50 ms guarantee.**  
False: it is a **soft goal**; G1 provides no hard bound on individual pauses.

**Mistake 2 — Treating parallel Full GC as concurrent with the application.**  
False: GC workers run in parallel **inside an STW phase**.

**Mistake 3 — Thinking Java 10 removed G1 Full GC.**  
False: JEP 307 parallelized fallback Full GC, it did not eliminate it.

**Mistake 4 — Lowering the target as far as possible.**  
False: this can increase GC frequency/overhead and hurt throughput; Full GC can still be long.

**Mistake 5 — Raising `ParallelGCThreads` shrinks pauses linearly.**  
False: bounded by CPU, work distribution, object graph, and memory bandwidth.

**Mistake 6 — Confusing `ParallelGCThreads` with `ConcGCThreads`.**  
These two parameter groups govern distinct parallel STW and concurrent marking tasks.

**Mistake 7 — Seeing `Pause Full` and only tweaking the pause target.**  
False: investigate heap occupancy, allocation rate, fragmentation, and concurrent marking.

**Mistake 8 — Treating `System.gc()` as periodic memory cleanup.**  
False in most apps: it can trigger unexpected STW Full GCs.

**Mistake 9 — Treating a long Young GC as proof Full GC occurred.**  
False: logs use different event labels; read the pause type properly.

**Mistake 10 — Using application stdout to measure GC pauses.**  
False: stdout omits full GC events; use GC logs/JFR.

**Mistake 11 — G1 missed 1 ms in the lab so the JVM is broken.**  
Incorrect: an ultra-low target is just a tuning signal, not a deadline.

**Mistake 12 — Equating p99 GC pause with p99 HTTP response time.**  
False: the two metrics differ in scope; measure requests end-to-end.

**Mistake 13 — Forcing young generation size with `-Xmn` to "stabilize" pauses.**  
Can disable G1's ability to size young around the pause goal.

**Mistake 14 — Parallel Full GC means OOME is impossible.**  
False: if the live set is too large or no suitable allocation region exists, Full GC may still fail to free enough.

**Mistake 15 — Enabling many GC threads despite a CPU-starved container.**  
Can raise overhead and contention without proving latency improvement.

**Mistake 16 — Treating demo results on one JDK as a commitment across the Java ecosystem.**  
False: demos verify mechanics/logs; measurements change by version and environment.

## 15. Self-Check Questions

**Q1.** Does `-XX:MaxGCPauseMillis=100` guarantee every GC pause ≤ 100 ms?  
**Answer:** No. It is a soft pause-time goal, not a hard deadline.

**Q2.** Does parallel G1 Full GC allow application threads to keep running during Full GC?  
**Answer:** No. It remains stop-the-world; only GC work is shared across multiple workers.

**Q3.** Which JEP introduced Parallel Full GC for G1 in Java 10?  
**Answer:** **JEP 307 — Parallel Full GC for G1**.

**Q4.** What does the log `Using 2 workers of 2 for full compaction` indicate?  
**Answer:** The JVM used 2 workers during a Full GC compaction; it does not state whether the pause met the target.

**Q5.** If the target is 1 ms yet the Full GC log shows 3.590 ms, did the JVM violate a hard guarantee?  
**Answer:** No. The target is not a hard commitment.

**Q6.** If logs have no `Pause Full` yet p99 request latency is high, can you conclude G1 Full GC is the cause?  
**Answer:** No. Cross-check Young/Mixed pauses, OS/CPU, application code, and downstream dependencies.

**Q7.** Why can Full GC happen before the heap runs completely out of every free byte?  
**Answer:** Fragmentation, humongous objects, and lacking contiguous/usable regions for evacuation/allocation can cause trouble.

**Q8.** Does `System.gc()` always cause an STW Full GC on every JVM?  
**Answer:** No. The JVM may ignore it or use a concurrent mechanism; this lesson only uses it for observation in a HotSpot lab.

**Q9.** With an evacuation failure, is the next GC guaranteed to be a Full GC?  
**Answer:** No. Evacuation failure is a warning sign; check actual logs and heap state.

**Q10.** Why is G1 not a real-time collector?  
**Answer:** It aims at pause targets with high probability, yet lacks mechanisms to guarantee every pause absolutely.

**Q11.** With a 200 ms API p99, is setting `MaxGCPauseMillis=50` enough to sign an SLA?  
**Answer:** No. Measure end-to-end latency and control network, business logic, DB, OS, and GC, along with violation rates.

**Q12.** What is the sensible first step when seeing frequent Full GCs?  
**Answer:** Collect GC logs/metrics, check cause and allocation/live-set pressure; do not rush to increase `ParallelGCThreads`.

## 16. Key Takeaways

1. **Java 10 / JEP 307** brought **Parallel Full GC for G1** into HotSpot; this mechanism **still applies** on newer JDKs.
2. Parallel Full GC **still stops all application threads**. Parallelization only reduces the risk of one worker doing all the work.
3. **`-XX:MaxGCPauseMillis` is a soft goal**, not guaranteeing a hard cap for all Young/Mixed/Full GCs.
4. **G1 is not a real-time collector.** Hard deadline requirements cannot be met simply by adding a JVM flag.
5. Full GC can stem from memory pressure, evacuation failures, marking falling behind, humongous fragmentation, or explicit GC requests.
6. **Read real logs**: `Pause Full`, `Using N workers for full compaction`, `Evacuation Failure`, heap before/after, and duration.
7. `-XX:ParallelGCThreads` does not yield linear speedup; `-XX:ConcGCThreads` serves a different role.
8. The operational objective is **avoiding Full GC fallback and meeting application SLOs based on metrics**, not "forcing Full GC to finish in N ms."
9. The lab code demonstrates exceeding a 1 ms target; **do not** put `System.gc()` or lab configs into production as optimization tricks.
10. Tuning must balance latency, throughput, memory footprint, CPU, and operational cost on real workloads.

## Current Official References

- OpenJDK **JEP 307 — Parallel Full GC for G1**, delivered in Java 10: https://openjdk.org/jeps/307
- Oracle Java SE 27 — **Garbage-First (G1) Garbage Collector** (G1 is not a real-time collector, Full GC fallback, ergonomics): https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html
- Oracle Java SE 27 — **Garbage-First Garbage Collector Tuning** (soft goal, Full GC diagnosis, humongous objects, logs): https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html
- Dev.java — **The G1 Garbage Collector**, soft pause goal and trade-offs: https://dev.java/learn/jvm/tool/garbage-collection/g1gc-overview/
- Oracle Java SE — **The java Command**, `-XX:MaxGCPauseMillis` and unified logging `-Xlog`: https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html
- Java SE 27 — **JDK Flight Recorder**, observing runtime/GC events: https://docs.oracle.com/en/java/javase/27/jfapi/
- OpenJDK **JEP 423 — Region Pinning for G1**, context on evacuation failure with pinned objects: https://openjdk.org/jeps/423
