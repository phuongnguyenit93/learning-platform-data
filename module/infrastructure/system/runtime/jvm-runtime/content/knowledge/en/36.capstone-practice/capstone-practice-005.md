# Comparing Allocation Load, Live Data, and GC Phases

A Java application may allocate gigabytes of objects in a single minute while retaining only a few hundred megabytes after garbage collection. Another application may have a lower allocation rate yet maintain a large live set, keeping the heap constantly near its limit. These two cases exhibit very different GC behavior, heap requirements, and latency risks. Therefore, looking at heap used or GC count alone is insufficient to understand memory pressure.

To evaluate accurately, distinguish three concepts: **allocation load** is the rate at which the application creates new objects; **live data** consists of objects that remain reachable and must be retained; **GC phases** are the sequence of operations a collector performs to identify, relocate, reclaim, or reuse memory regions. These concepts are related, yet none can substitute for another. A high allocation rate can generate short-lived objects that the collector reclaims efficiently; a large live set can shrink headroom even when allocation rate is modest; a concurrent collector can consume substantial CPU while keeping pauses short.

This lesson belongs to the Capstone Practice section of the RUNTIME_JVM_RUNTIME module. It guides you through measuring allocation rate, live set, survival/promotion, reading GC phases and JFR, comparing controlled workloads, recognizing common behavioral patterns, and making data-driven optimization decisions.

## Objectives

After this lesson, you can:

- Distinguish allocation volume, allocation rate, heap occupancy, and live set.
- Explain why pre-GC heap used differs from post-GC live data.
- Measure allocation using JFR, GC logs, and JVM tools.
- Estimate live set across appropriate post-collection checkpoints.
- Identify surviving objects, promotion, and old-generation growth.
- Read G1 GC phases and understand conceptual differences in concurrent collectors.
- Relate allocation pressure to pause time, concurrent CPU, and throughput.
- Design before/after comparisons under identical workloads.
- Distinguish allocation churn, memory retention, and collector overhead.
- Write reports containing metrics, timelines, hypotheses, and conclusion limits.

## 1. Three Quantities to Separate

### 1.1. Allocation Load

Allocation load describes the amount of new objects an application creates over a period of time. It can be expressed as:

\[
\text{Allocation rate} =
\frac{\text{Bytes allocated during interval}}
{\text{Interval duration}}
\]

Common units are MiB/s or GiB/s. You can also measure objects allocated per second, though byte rate is usually more useful for estimating heap consumption speed.

A high allocation rate does not equate to a memory leak. A parser may allocate many temporary objects and discard them immediately after a request. The collector can reclaim these short-lived objects without increasing the live set.

### 1.2. Live Data / Live Set

Live data consists of objects still reachable from GC roots at a given point in time that must be retained. This includes objects referenced by thread stacks, static fields, JNI references, and other objects.

Live set is typically better estimated after an appropriate collection cycle, once dead objects have been reclaimed. However, with concurrent or incremental collectors, not every snapshot corresponds to an exact live set measurement. Always state the collector, GC phase, and measurement timing.

A large live set may stem from:

- Caches or registries retaining objects long-term.
- Queues accumulating unprocessed work.
- Long-lived session/request state.
- Static references or unregistered listeners.
- JNI global references keeping objects alive.
- Retained class loaders or unexpected object graphs.

### 1.3. GC Phases

GC phases are the stages a collector executes to reclaim and manage memory regions. Phase names and the degree of stop-the-world vs. concurrent work vary by collector.

For example, G1 may execute Young GC, a concurrent marking cycle, Remark, Cleanup, and Mixed GC. ZGC or Shenandoah perform extensive concurrent work to keep pauses short; their phase divisions and logs differ from G1.

### 1.4. Distinction Table

| Quantity | Question Answered | Common Tools |
|---|---|---|
| Allocation rate | How fast is the application creating objects? | JFR allocation events, profilers, workload metrics |
| Heap occupancy | How much heap is used/committed at a snapshot? | MemoryMXBean, jcmd GC.heap_info, GC logs |
| Live set | How many objects must remain after collection? | Post-GC occupancy, heap dumps, collector metrics |
| Survival/promotion | How do objects survive young collections and get promoted? | GC logs, age distribution, JFR/collector telemetry |
| GC phases | What is the collector doing and how long does it take? | GC logs, JFR GC events |
| GC overhead | How much CPU/time is spent on GC? | JFR, GC logs, process CPU metrics |

## 2. Heap Used Is Not Live Set

Heap used is the amount of heap occupied at the time of observation. Before GC, it can include objects that are no longer reachable but have not yet been reclaimed.

~~~text
Before collection:
Heap used
|------------------------------------|
| live objects | dead objects awaiting GC |
|------------------------------------|

After collection:
Heap used
|--------------|
| live objects |
|--------------|
~~~

This is a simplified model. Real collectors may relocate objects, retain empty regions within committed heap, run concurrent collections, or have an incomplete marking cycle.

### 2.1. Used, Committed, and Max

Heap usage typically has three values:

- **Used:** the amount of heap currently in use at sampling time.
- **Committed:** the amount of heap the JVM has committed for use.
- **Max:** the maximum heap limit reported by the runtime.

Typical relationship:

\[
\text{used} \leq \text{committed} \leq \text{max}
\]

Max may be undefined in some environments; APIs may return -1. Do not interpret -1 as zero.

### 2.2. Pre- and Post-GC Occupancy Example

Suppose heap used before Young GC is 700 MiB and after GC is 250 MiB. That does not mean the allocation rate was 450 MiB. It only tells you that at this snapshot, occupancy dropped by roughly 450 MiB after collection.

To compute allocation rate, you need total bytes allocated over a time interval—do not use heap-used deltas as a substitute.

### 2.3. Post-GC Occupancy Can Still Fluctuate

After a collection, heap used can still vary due to:

- Some regions not being collected in the current cycle.
- Concurrent or incremental collector behavior.
- Objects allocated while GC is running.
- Humongous objects or special regions with distinct handling rules.
- Snapshots taken before a collection phase completes.

Therefore, live-set comparisons must use matching checkpoints and account for collector semantics.

## 3. Measuring Allocation Rate

### 3.1. Java Flight Recorder

JFR is a valuable source for observing allocation over time and by stack trace. Depending on the JDK and settings, events may include allocation sampling, object allocation in TLAB/outside TLAB, and GC-related information.

Start a recording:

~~~bash
java -XX:StartFlightRecording=filename=/evidence/allocation.jfr,settings=profile,dumponexit=true -jar application.jar
~~~

Or on a running JVM:

~~~bash
jcmd <pid> JFR.start name=allocation settings=profile duration=5m filename=/evidence/allocation.jfr
~~~

Then open the recording in Java Mission Control or a suitable JFR analyzer. Inspect allocation by class, allocation by thread, and stack traces to locate where objects are created.

JFR `profile` settings often sample certain allocation events. As a result, sampled figures can be estimates rather than exact counts of every allocation. Check event definitions and recording settings before calculating rates.

### 3.2. Distinguishing Sampling from Exact Accounting

Some JFR events record allocation samples rather than every single object. Sampling lowers overhead at the cost of estimation error. When comparing two builds, use identical JDK, settings, and duration; never compare a sampled recording against one with different configuration.

If you need finer allocation profiling, use a profiler supporting allocation instrumentation and accept the corresponding overhead. Do not enable heavy instrumentation during primary latency benchmarks without evaluating its impact.

### 3.3. Estimating Allocation Rate from JFR

If a tool reports estimated total allocated bytes over a 60-second window:

\[
\text{Rate (MiB/s)} =
\frac{\text{Allocated bytes}}{60 \times 1024^2}
\]

For example, 6 GiB allocated in 60 seconds equals roughly 102.4 MiB/s. This is allocation volume, not heap growth or live-set growth.

### 3.4. Allocation by Thread and Class

Analyze:

- Which threads allocate the most objects?
- Which classes account for the largest allocation bytes?
- Does allocation happen on the request path or in background workers?
- Are the objects short-lived or retained?
- Did a change reduce object count while increasing object size?

Looking at object count alone can mislead: 1 million 16-byte objects differ greatly from 1 million 1 KiB objects.

## 4. Measuring Heap Occupancy and Live Set

### 4.1. Using jcmd

On HotSpot:

~~~bash
jcmd <pid> GC.heap_info
~~~

This command reports heap details depending on the collector and JDK. Output differs across G1, Parallel, ZGC, Shenandoah, and distributions.

### 4.2. Using MemoryMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public final class HeapUsageReport {
    public static void print() {
        MemoryUsage usage =
                ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
        System.out.printf(
                "used=%d committed=%d max=%d%n",
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax());
    }
}
~~~

This snippet prints a heap usage snapshot; it does not determine the live set on its own. To estimate live set, correlate appropriate post-collection snapshots with GC logs.

### 4.3. Do Not Force GC in Primary Measurements

System.gc() or jcmd GC.run can request a collection, but behavior depends on collector and flags. Forcing GC:

- Alters the state being measured.
- Can introduce pauses or significant overhead.
- Does not guarantee equivalent live-set measurements across all collectors.
- Can distort production workloads.

Prefer observing natural GC cycles. If forced-collection experiments are needed, isolate them as separate experiments and document the methodology.

### 4.4. Heap Histograms and Heap Dumps

Histogram:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Heap dump:

~~~bash
jcmd <pid> GC.heap_dump /evidence/heap.hprof
~~~

Histograms show instance counts and shallow sizes by class. Heap dumps allow analyzing object graphs, dominator trees, and paths to GC roots. Both can take time or impact the process; heap dumps require substantial disk space and may contain sensitive data.

## 5. Survival Rate and Promotion

New objects are typically allocated in the young-object region of generational collectors. Objects that die early are reclaimed during young collections. Objects surviving multiple collections may be promoted to the old generation or retained in the collector's corresponding region.

### 5.1. Survival Rate

Survival rate describes the proportion of allocated objects/bytes remaining alive after one or more young collections. By bytes, it can be approximated as:

\[
\text{Survival rate} =
\frac{\text{Bytes surviving after collection}}
{\text{Bytes before collection}}
\times 100\%
\]

This is a conceptual formula. To compute accurately, match exact memory region scopes and collector semantics; do not substitute arbitrary heap occupancy snapshots.

### 5.2. Promotion

Promotion is the process of moving surviving objects into the old generation in a generational collector. A high promotion rate can cause the old generation to grow rapidly, leading to more frequent marking, mixed, or old collections.

Possible causes:

- Objects are genuinely long-lived.
- Caches or session state are growing.
- Queue backlogs are holding objects.
- Temporary objects live longer due to slow requests/workers.
- Frequent young collections cause objects to age across multiple cycles.

### 5.3. High Allocation with Low Promotion

This is typically an allocation churn pattern: the application creates many short-lived objects, most of which die in the young generation. Primary effects may be higher young GC frequency and copy/scan CPU, not necessarily old-gen growth.

### 5.4. Moderate Allocation with High Promotion

This pattern can pressure the old generation even when allocation rate is not extreme. Look for object retention, cache growth, queue backlogs, or request lifetimes.

### 5.5. Age Distribution

G1 tracks object age and makes survivor/tenuring decisions based on occupancy and policy. Logs or telemetry showing age distribution help reveal how many young collections objects survive. Do not assume a fixed threshold applies across all collectors or JDK versions.

## 6. GC Phases in G1

G1 divides the heap into regions and collects toward pause-time goals. Common phases help explain allocation, live data, and collector work.

### 6.1. Young GC

Young GC collects regions holding young objects. This is typically a stop-the-world pause. G1 identifies live objects, copies survivors to survivor regions or promotes them to old regions, and reclaims the collected regions.

If allocation rate is high, Eden fills quickly and Young GC runs frequently. If survival rate is high, the volume of copied/promoted objects grows, increasing pause time and cost.

### 6.2. Concurrent Marking Cycle

When old-generation occupancy reaches an initiation threshold, G1 can begin a concurrent marking cycle. The goal is to identify which objects remain live in the old generation so profitable regions can be chosen for collection.

Commonly observed phases:

- Initial Mark: usually piggybacked onto an STW pause to mark required roots.
- Concurrent Mark: traces the object graph while the application continues running.
- Remark: completes processing of remaining updates/references and finishes marking in an STW pause.
- Cleanup: aggregates region accounting information and prepares next steps.

Log labels and display vary across JDKs. Concurrent marking consumes CPU alongside application threads.

### 6.3. Mixed GC

After a marking cycle, G1 can perform Mixed GCs, collecting young regions together with selected old regions. The goal is reclaiming old-generation garbage while staying within pause targets.

If live data in old regions is high, reclaimed memory per collection may be small. If there is substantial garbage and suitable regions, Mixed GC can reclaim significant space.

### 6.4. Full GC

Full GC typically signals severe pressure or failure to meet normal collection goals. It can cause long pauses. Causes vary by collector/JDK—for example, allocation outpacing reclamation, evacuation failures, humongous allocation pressure, or a heap too small for the live set.

Do not conclude every Full GC is a memory leak. Read the cause logs and preceding events.

## 7. Different Collectors Have Different Phases

Do not apply a G1 diagram to every collector.

### 7.1. Parallel GC

Parallel GC generally performs stop-the-world collections using multiple parallel GC workers. Analysis focuses on:

- Young/Minor collection frequency.
- Old/Full collection frequency.
- Pause duration.
- Allocation pressure.
- Heap occupancy before/after collection.

### 7.2. ZGC

ZGC performs extensive concurrent work to keep pauses short. Different ZGC versions vary in generational mode and implementation details. Read logs for your exact JDK, checking allocation stalls, concurrent cycles, relocation, and heap capacity/occupancy from provided telemetry.

### 7.3. Shenandoah

Shenandoah also relies on concurrent work with phases such as concurrent marking, evacuation, and update references depending on version. Read event/phase logs for the exact runtime rather than imposing G1 phase names.

### 7.4. General Principles

For any collector, answer:

- When did the cycle start and why?
- Which work is stop-the-world?
- Which work is concurrent?
- How many objects/bytes were allocated during the cycle?
- How much data remained live?
- How many regions/bytes were reclaimed or reused?
- What were the pause and concurrent CPU costs?
- Were there allocation stalls, evacuation failures, or fallbacks?

## 8. Reading GC Logs

HotSpot unified logging can record GC events:

~~~bash
java -Xlog:gc*=info:file=/evidence/gc.log:time,uptime,level,tags -jar application.jar
~~~

You can add finer details:

~~~bash
-Xlog:gc+heap=debug
-Xlog:gc+age=trace
-Xlog:safepoint=info
~~~

Verify tags and levels using:

~~~bash
java -Xlog:help
~~~

Do not enable trace/debug for all tags in production without evaluating overhead and log volume.

### 8.1. What to Read in Each Event

- Wall-clock timestamp and uptime.
- Collection/phase type.
- Trigger cause if logged.
- Heap occupancy before and after.
- Eden/survivor/old region or generation stats.
- Pause duration.
- Concurrent phase duration.
- Worker count and CPU behavior if recorded.
- Signs of allocation failure or fallback.

### 8.2. Comparing Events of the Same Kind

Do not compare a Young GC against a Mixed GC as if they performed the same work. Group events by type, workload, and phase. Compare median/p95 pause, bytes reclaimed, allocation interval, and post-GC occupancy.

### 8.3. Conditionally Estimating Allocation Rate from GC Logs

If logs show two consecutive occupancy snapshots, you can estimate heap occupancy growth between those two points, but that is not the true allocation rate because GC, object death, promotion, and concurrent work may occur within the interval.

To calculate allocation rate, prefer JFR, profilers, or collector telemetry reporting allocated bytes. If only GC logs are available, state clearly that the figure is an estimate based on occupancy deltas and do not interpret it as total allocation.

## 9. Using JFR to Connect Allocation with GC

JFR lets you plot allocation events, GC events, thread activity, and CPU samples on the same timeline.

### 9.1. Questions JFR Helps Answer

- Which classes/threads generate the allocated bytes?
- During which intervals do allocation hotspots appear?
- Which allocation bursts precede Young GCs?
- Is object allocation tied to specific request paths?
- How do GC workers and application threads consume CPU?
- Which threads pause or wait during GC?

### 9.2. Starting a Recording

~~~bash
jcmd <pid> JFR.start name=gc-study settings=profile duration=10m filename=/evidence/gc-study.jfr
~~~

Check recordings:

~~~bash
jcmd <pid> JFR.check
~~~

Dump an active recording:

~~~bash
jcmd <pid> JFR.dump name=gc-study filename=/evidence/gc-study-snapshot.jfr
~~~

### 9.3. Event Settings and Sampling

The JFR event set depends on the JDK and recording settings. Some allocation events are sampled. Inspect event metadata and sampling intervals before extrapolating total bytes. Use identical settings across baseline and candidate runs.

### 9.4. Overhead

JFR `profile` has overhead. For latency benchmarks, you can separate:

- Performance runs with minimal instrumentation.
- Diagnostic runs with JFR/GC logs to explain mechanisms.

Do not compare two runs with differing instrumentation without accounting for overhead.

## 10. Designing Comparison Experiments

The goal is separating allocation churn from live-data growth and changes in GC behavior.

### 10.1. Holding the Workload Constant

Between baseline and candidate, hold constant:

- JDK vendor/version/build.
- GC collector and JVM flags, except the variable under test.
- Heap size and container memory limit.
- Application build or the single allocation change being studied.
- Request mix, payload, and concurrency.
- Warm-up and measurement durations.
- Host/CPU quota and dependency state.

### 10.2. Selecting Measurement Phases

A test run may include:

1. Startup and warm-up.
2. Steady-state load.
3. Burst load.
4. Idle/recovery.
5. Repeated burst.

Record allocation rate, heap occupancy, post-GC occupancy, old-gen growth, GC frequency, pauses, and CPU for each phase.

### 10.3. Repeating and Keeping Raw Data

Run multiple trials and record run IDs, timestamps, and conditions. Do not save only an average. Use medians and percentiles for pauses/latency while keeping individual GC events for analysis.

### 10.4. Do Not Change Multiple Variables at Once

If you simultaneously alter collector, heap size, and allocation code, you cannot determine which change produced the result. Vary one factor at a time, or design a factorial experiment with a clear analysis plan.

## 11. Three Example Behavioral Patterns

### 11.1. High Allocation, Low Live Set

Suppose a service allocates 500 MiB/s, yet after Young GCs, post-GC occupancy stays stable around 300 MiB and the old generation shows no long-term growth.

Interpretation:

- Substantial allocation churn exists.
- Most objects die young.
- Young GCs may occur frequently.
- There is no evidence of a live-data leak.

Investigation path:

- JFR allocation by class/stack.
- Temporary objects in serialization, logging, or collection conversions.
- Young GC frequency and pauses.
- GC CPU time relative to application CPU.

Optimization might reduce temporary objects or improve batching, though benchmarking is required because allocation churn is sometimes cheaper than complex code.

### 11.2. Moderate Allocation, Rising Live Set

Suppose allocation rate is only 80 MiB/s, yet post-GC occupancy increases after every batch and the old generation grows continuously.

Interpretation:

- Objects are being kept alive longer.
- Caches, queues, or session state may be growing.
- Promotion may be driving old-generation growth.
- A memory leak or legitimate workload growth may be occurring.

Investigation path:

- Heap dump and dominator tree.
- Path to GC roots.
- Cache size, queue depth, session count.
- Class loaders and JNI global references.
- Compare live set after matching collection types.

### 11.3. Stable Allocation and Live Set, Rising GC CPU

If allocation rate and post-GC live set remain steady while GC CPU rises, check:

- CPU quota/throttling.
- Collector worker count.
- Heap/region geometry.
- Concurrent marking duration.
- Reference processing or humongous regions.
- Background load and effective core count.

A CPU-bound workload or container throttling can make GC take longer wall-clock time even for the same data volume.

## 12. Sample Timeline Analysis

The table below shows hypothetical numbers for illustration:

| Phase | Allocation Rate | Post-GC Live Set | GC Behavior |
|---|---:|---:|---|
| Warm-up | 220 MiB/s | 260 MiB | Frequent Young GCs, elevated class loading |
| Steady load | 140 MiB/s | 280 MiB | Steady Young GCs, old-gen roughly flat |
| Burst | 420 MiB/s | 310 MiB | Denser Young GCs, slight pause increase |
| Post-burst | 65 MiB/s | 305 MiB | Occupancy drops slowly, concurrent marking completes |
| Idle | 8 MiB/s | 300 MiB | Few GCs, live set stable |

Interpretation:

- The burst produced a high allocation rate, yet live set grew by only ~30 MiB.
- Most allocations appear to be short-lived objects.
- Post-burst live set remains above steady-load baseline; verify whether that is valid warm cache state or unwanted retention.
- Higher GC frequency during a burst does not by itself prove a misconfigured collector.

To conclude definitively, verify across repeated runs under the same workload and inspect heap root paths if live set keeps climbing.

## 13. Distinguishing Allocation Churn from Memory Retention

### 13.1. Allocation Churn

Typical characteristics:

- High allocation rate.
- Frequent Young GCs.
- Relatively stable post-GC live set.
- No long-term old-generation growth.
- Object allocation concentrated in temporary classes.

Optimization targets eliminating unnecessary objects, reducing copying/boxing, reusing buffers where sensible, or improving data structures. Avoid indiscriminate object pooling, which can keep objects alive longer and inflate the live set.

### 13.2. Memory Retention

Typical characteristics:

- Post-GC occupancy climbs across equivalent cycles.
- Old generation grows.
- Object graphs contain large dominators.
- Cache/queue/listener/session counts grow.
- Objects are not released after business operations complete.

Optimization targets lifecycle management, eviction, unregistering, queue bounds, weak/soft references only where semantics fit, and fixing unintended root paths.

### 13.3. Do Not Infer a Leak Solely from a Large Live Set

A large live set can be a valid design if the application needs to hold caches or active working data. Compare against workload, memory limits, expected cardinality, and trends over time.

## 14. Impact of Live Set and Allocation on GC

### 14.1. Headroom

Heap capacity minus live set provides headroom to absorb allocations before collection or heap expansion is needed. When the live set consumes a large share, headroom shrinks and GC may need to run more frequently.

### 14.2. Copy/Evacuation Cost

Collectors that move live objects must read/write data and update references. High survival rates increase copied bytes, making Young GC or evacuation phases more expensive.

### 14.3. Concurrent Marking Cost

A large live object graph increases marking CPU and extends cycles. Application mutators keep running during concurrent phases, raising total CPU demand.

### 14.4. Pauses and Throughput

Reducing pause times does not necessarily reduce total GC CPU. Concurrent collectors can keep pauses short by spending CPU in the background. Evaluate:

- Pause distribution.
- Total GC CPU.
- Application throughput.
- Allocation stalls.
- Tail latency.
- Memory footprint.

### 14.5. Promotion and Old-Generation Pressure

High promotion rates make the old generation grow rapidly. If marking/old collections cannot reclaim enough space or keep pace with growth, the JVM can approach Full GC or allocation failures depending on the collector.

## 15. Reading Logs by Collector

### 15.1. G1

In G1, track:

- Young GC frequency and pauses.
- Eden/survivor/old region occupancy.
- Concurrent marking start, Remark, and Cleanup.
- Mixed GC count and old regions reclaimed.
- Humongous allocations/regions.
- Evacuation failures or Full GCs.

Do not treat every concurrent phase as a pause. Distinguish STW pauses from concurrent durations.

### 15.2. Parallel

Track:

- Young collection frequency.
- Old/Full collection duration.
- Heap before/after.
- GC worker CPU and pauses.
- Allocation rate between collections.

Parallel GC typically prioritizes throughput using parallel STW collections; pauses may be longer than with concurrent collectors.

### 15.3. ZGC and Shenandoah

For concurrent collectors, examine:

- Cycle start/end.
- Marking/relocation/evacuation phases per the version's log format.
- Allocation stalls or failures.
- Concurrent CPU usage.
- Heap occupancy and headroom.
- Pause duration and tail latency.

Do not compare phase names or event counts across different collectors without understanding their semantics.

## 16. Common Interpretation Mistakes

1. **"Heap used equals live set."** False. Pre-GC heap used can include unreachable dead objects not yet reclaimed.
2. **"Allocation rate equals heap growth rate."** False. Objects may die and be reclaimed within the same interval.
3. **"High allocation means a leak."** False. Many objects may die young.
4. **"A large live set means a leak."** Incomplete. Caches or working sets can legitimately be large.
5. **"High promotion rate is always a bug."** False. Long-lived objects may be required business data.
6. **"Frequent Young GCs prove the heap is too small."** Incomplete. Allocation rate and Eden sizing also drive frequency.
7. **"Concurrent GC uses no CPU."** False. Concurrent work consumes CPU while the application keeps running.
8. **"Short pauses mean low GC overhead."** False. Total concurrent CPU can be high despite short pauses.
9. **"Forced GC gives exact live set on every collector."** False. Semantics and impact vary by collector and runtime.
10. **"JFR allocation bytes are always exact."** False. Some events use sampling; inspect recording settings.
11. **"GC log occupancy delta equals allocation rate."** False. Allocation, death, promotion, and collection may occur within the interval.
12. **"A Full GC definitely means a memory leak."** False. Inspect the cause, heap sizing, and collector behavior.
13. **"Object pooling always reduces GC."** False. Pools can inflate live set and retain objects longer.
14. **"Comparing any two GC events is valid."** False. Match phase type, collector, workload, and conditions.

## 17. Comparison Report Template

~~~text
Service / build:
JDK vendor/version/build:
Collector and flags:
Heap max / container memory:
Workload and concurrency:
Warm-up / measurement duration:
Run ID:

Allocation:
  Allocated bytes:
  Allocation rate:
  Top classes/stacks:
  Top allocating threads:
  Event sampling/settings:

Live data:
  Heap used before collection:
  Post-collection occupancy:
  Old-generation trend:
  Survivor/age/promotion evidence:
  Heap dump/root path if available:

GC:
  Collection counts by type:
  Pause median/p95/max:
  Concurrent phase duration:
  Total GC CPU:
  Bytes/regions reclaimed:
  Allocation stalls/failures:

Interpretation:
  Allocation churn or retention:
  Evidence:
  Uncertainty:
  Next experiment:
~~~

Record clear units, timestamps, and collector details. Do not fill in guessed numbers when telemetry is absent; write N/A.

## 18. Practice Checklist

- Verified JDK, collector, flags, and heap limits.
- Held workload, payload, concurrency, and duration constant.
- Separated warm-up, steady load, burst, and idle phases.
- Measured allocation rate with appropriate JFR/profiler tools.
- Recorded event settings and sampling semantics.
- Captured heap used/committed/max.
- Distinguished pre-GC snapshots from post-GC occupancy.
- Tracked old-generation growth and promotion.
- Read GC phases according to the exact collector.
- Distinguished STW pauses from concurrent work.
- Measured pause distribution and GC CPU.
- Kept recordings and logs aligned to the same workload timeline.
- Used heap histograms/dumps when investigating retention.
- Repeated the workload and preserved raw data.
- Avoided forced GC in primary measurements.
- Distinguished allocation churn from live-data growth.
- Documented limitations of JFR sampling and collector telemetry.

## Conclusion

Allocation rate, live set, and GC phases describe three distinct facets of memory behavior. Allocation rate shows how fast the application creates objects; live set shows how many objects must stay alive; GC phases show how the collector reclaims dead objects and manages memory regions. High allocation can be harmless churn if objects die young, whereas modest allocation can still create pressure if objects are retained and the old generation grows.

For meaningful comparisons, measure allocation with JFR or profilers under explicit settings, track heap occupancy and post-GC trends, read GC logs per collector, and align events on the same workload timeline. Evaluate pauses, concurrent CPU, throughput, promotion, and live-set growth together. Conclude a leak or collector change only when repeatable trends and object/root-path evidence support the hypothesis; a single heap-used snapshot or single GC event is never enough to decide.
