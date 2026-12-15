# Shenandoah: Signs the Collector Is Falling Behind the Application in Java 15+

## 1. Goal and problem to identify

**Shenandoah GC** is a garbage collector aimed at shortening pauses of Java application threads by doing most GC work **concurrently** with the application. However, “short pauses” **does not** mean GC always frees memory as fast as the application allocates, nor that every request responds quickly.

When an application allocates objects rapidly, retains too many live objects, or faces tight CPU/heap limits, Shenandoah may **fail to finish a concurrent cycle in time to supply enough allocation space**. Symptoms can include increased latency from **allocation pacing**, heap pressure, excessive GC cycles, **Degenerated GC**, **Full GC**, falling throughput, or eventually `OutOfMemoryError`. Exact severity and behavior depend on the JDK, Shenandoah mode, and workload.

This lesson focuses directly on **“Signs the collector is falling behind the application”**, not a general comparison table of all GCs. After studying it, you will be able to:

1. Spot **early warning signals**: allocation rate, heap headroom, live set, GC activity, CPU pressure, and application p99.
2. Distinguish mutator **pacing**, **Degenerated GC**, and **Full GC**, without equating them with a normal GC cycle.
3. Tell when the heap genuinely lacks room due to live objects versus when concurrent GC simply lacks time or CPU.
4. Use `-Xlog` logging, JFR, JMX, heap, and container metrics to **verify with data** rather than guessing from a single number.
5. Run a Java example compiled with `javac --release 15`, featuring a deterministic model and two workloads with identical total allocation yet different retention.
6. Understand Shenandoah's **current status**: production in Java 15; JDK 25 moved **Generational Shenandoah** out of experimental status, yet that does not make generational the default across all JDKs.
7. Choose suitable remedies: cut allocations/retention, provision heap/CPU headroom, handle bursts, and tune step by step without legacy flags or unsafe tricks.

**Scope:** Examples are intended for learning and reading GC logs; they do **not** deliberately force `Full GC` or OOM and do **not** replace production-representative load tests.

## 2. What does “GC is falling behind” mean precisely?

An application allocates objects (*mutators allocate*) while Shenandoah marks, relocates, or frees unreferenced objects. Over a time interval:

- **Allocation rate** `A(t)`: Java heap bytes allocated per second.
- **Live/retained set** `L(t)`: bytes of still-reachable objects; GC **cannot** reclaim them.
- **Reclaim/reusable capacity**: space genuinely recovered for allocators to keep using; **not** synonymous with total bytes scanned by GC.
- **Headroom**: remaining usable allocation capacity, accounting for heap occupancy, reserves/generations, and collector limits.
- **Concurrent cycle duration**: time GC needs to complete its phases and return enough usable regions while mutators continue allocating.
- **CPU supply**: actual cores and quotas available to application and GC threads; they can contend for resources.

“**Falling behind**” means **allocation demand needing new space during that window outpaces the collector's ability to supply usable regions**, driving usable free space close to the threshold. If sustained, the JVM must intervene: throttle allocation speed, trigger recovery mechanisms, or fail allocation requests.

This arises from the **interaction of multiple variables**, and cannot be deduced from `GC count` alone. A program with dozens of brief GC cycles, a stable live set, and good request p99 can be completely healthy. Conversely, fewer GC cycles with steadily rising heap-after-GC and stalled requests is cause for concern.

### Process illustration

```text
Application:  alloc ---> alloc ---> alloc ---> alloc
                           |         |          |
Shenandoah GC:      concurrent mark/evac/reclaim ------->
                    ^                            ^
                    |                            |
                  cycle                        regions
                  starts                       returned

Heap headroom:  [ample] --> [less] --> [very low] --> [recovers?]
                                                          |
  if recovers in time -> normal execution                 |
  if falls behind     -> pacing / failure fallback / OOM
```

**Concurrent does not mean GC never pauses.** Shenandoah still has brief synchronization points, and when falling behind in certain situations, fallback steps can produce much longer STW pauses.

## 3. Symptom identification table — severity and verification

| Observation | Alert level | Why it can happen | Evidence to cross-check |
|---|---|---|---|
| Allocation rate (MiB/s) spikes sharply in bursts | **Early**, inconclusive alone | Mutators demand new allocation regions faster | JFR allocation sampling, app traffic, bytes/request |
| Free heap/headroom drops fast while GC runs | **Early** | Collection cycle hasn't returned enough regions yet | GC log heap states, heap used/after-GC, max/committed |
| GC cycles start back-to-back / run almost continuously | **Warning** if paired with pressure | Heuristics work aggressively to keep free space | `-Xlog:gc` and `gc+ergo`, CPU/throttling |
| Mutator **allocation pacing** rises / slow requests yet short STW | **Clear warning** | Collector throttles allocations to buy collection time | Shenandoah logs/stats if present, latency traces, CPU |
| Logs show **Allocation Failure / cancelled cycle** | **Severe** in relevant context | Some allocations lacked space at the current stage | GC cause, timestamp, heap, workload, JDK mode |
| **Degenerated GC** due to allocation failure | **Severe** | Concurrent cycle switched to STW handling | GC logs with cause; pauses and app p99 |
| **Full GC** due to inability to reclaim | **Critical** | Collector resorted to whole-heap fallback or stalled progress | GC logs + Full cause; heap-after, live set |
| Allocation stalls, app timeouts, throughput drop | **Real impact** | Threads waiting on memory/CPU or request queueing | Request latency, timeouts, JFR, GC+OS metrics |
| Heap-after-GC rises steadily despite collections | **Suspect retained data** | Reachable objects, cache/backlog/leak | Heap profiling, dominator tree, old/retained occupancy |
| `OutOfMemoryError` or container OOM kill | **Incident** | Heap/native/cgroup limits exceeded | JVM error logs, heap dump if any, RSS/cgroup peak |

**Important:** Do not treat every “Full GC” as proof “Shenandoah couldn't keep up with allocation.” Full GC can have **other triggers** depending on mode, JDK, or application calls. Inspect the **GC cause** and before/after state. Conversely, the absence of Full GC in logs **does not** prove the application is free of pacing latency.

## 4. Sign 1: allocation rate and headroom imbalance

Simplify the problem as:

```text
Hmax       = heap max (MiB)
U          = estimated heap occupancy at a point in time (MiB)
F_simple   = Hmax - U  (MiB)
A          = average allocation rate in window (MiB/s)
T_cycle    = time until enough reclaimed regions return (s)

D_simple   = A × T_cycle  (MiB allocated while waiting)
If D_simple > F_simple: warning of insufficient headroom.
```

**This is purely a stress-check model, NOT a necessary or sufficient condition for allocation failure in Shenandoah.** At runtime, heap used includes reclaimable garbage, the collector allocates into specific generations/regions, and reserves, fragmentation, refills, and uneven collection progress apply. Some regions may return mid-cycle. Also, a long `T_cycle` does not mean the application paused for that duration.

### Reproducible numerical example

Suppose:
- Heap maximum **512 MiB**;
- Estimated heap occupancy **430 MiB**;
- Remaining by simple subtraction: `512 − 430 = 82 MiB`;
- Burst allocation rate **120 MiB/s**;
- Wait time for GC to free space: **1 second**.

Expected allocation demand: **120 MiB**. Deficit against raw headroom: `120 − 82 = 38 MiB`. The model flags **risk=true**.

If retention/occupancy drops to **300 MiB** and allocation drops to **60 MiB/s** over 1 second:
- Raw headroom = `512 − 300 = 212 MiB`;
- Demand = **60 MiB**;
- Risk per model = **false**.

**Do not interpret** “38 MiB risk” as meaning the JVM will run short by exactly 38 MiB of RAM, or that the collector is guaranteed to trigger a Full GC after 1 second. These numbers illustrate the **capacity × time** relationship, not a simulation of real Shenandoah heuristics.

### Why does peak rate matter more than average?

A service averaging 200 MiB/s can hit 1.5 GiB/s during a 500 ms peak. During that window, other requests may also saturate CPU; concurrent GC has **less spare CPU** and takes longer to finish a cycle. Therefore observe allocations **over short windows aligned** with GC cycles and request SLOs, not merely 24-hour averages.

## 5. Sign 2: pacing begins slowing application threads

**Allocation pacing** is Shenandoah's mechanism to **slow mutator allocation rates** when needed, giving the collector extra chance to catch up. This is an intentional trade-off: the application waits briefly at allocation sites to avoid heavier fallbacks.

An easily misread scenario:

```text
GC STW pause:       p99 = a few ms
HTTP response p99:  jumps from 30 ms to 180 ms
Allocation rate:    spikes sharply
Heap headroom:      shrinks
Pacing delays:      appear/increase
```

These numbers **are purely hypothetical examples**. When pacing affects many threads, end-to-end latency can jump even while logged GC pause events stay short. **Do not add pacing delay into GC STW pause** to claim “the entire app was stopped by GC”—the two durations have different natures.

Useful checks:
- Do logs or Shenandoah stats on the **running JDK/build** show **pacing activity/delays**?
- Do application traces show time spent/blocked around allocations or correlated request queueing?
- Do GC and mutator CPU utilizations rise together? Is the cgroup CPU quota throttled?
- Does heap occupancy recover after cycles, or keep climbing even with throttled allocators?
- After reducing bursts/retention, does pacing drop and app p99 recover?

**Do not “fix” this by blindly disabling pacing.** Removing or weakening throttling can turn moderate request slowdowns into allocation failures, Degenerated GC, or Full GC. Conversely, overly aggressive pacing can worsen user latency. Evaluate against **end-to-end SLOs** and throughput/footprint policies.

## 6. Sign 3: Degenerated GC or Full GC

### 6.1. What fallback is Degenerated GC?

In supporting Shenandoah modes/implementations, when a **concurrent collection fails to finish usefully before an allocation failure**, the collector can **shift the remaining work of the in-progress cycle to stop-the-world** to finish faster without competing with mutators for CPU.

Log lines typically indicate something like:

```text
... Allocation Failure ...
... Pause Degenerated GC (...) ...
```

This is a **pattern to look for in meaning**, not a verbatim output contract guaranteed across every JDK. Inspect your runtime's actual logs, GC phases, triggers, and causes. Seeing Degenerated GC caused by allocation failure is usually a **strong signal the collector was pushed to its limit** by allocation, heap headroom, or CPU supply during that interval.

**Do not treat Degenerated GC as normal, acceptable steady-state behavior** for a low-latency service. It can introduce long pauses hurting p99/p99.9. Yet **an isolated occurrence** after an extreme spike should be judged in context rather than assuming a memory leak.

### 6.2. Full GC

When other measures fall short, Shenandoah may resort to **Full GC** per the specific version/mode's design. This is typically an **expensive stop-the-world event** capable of breaking latency SLOs.

```text
Concurrent cycle falls behind
             |
             v
   allocation failure / emergency
             |
             v
    Degenerated GC (if applicable)
             |
         progress?
        /         \
      yes          no
       |            |
   return to     Full GC / other
    normal       fallback paths
```

This diagram is a **visual model**, not a strict state machine across every JDK. In Generational Shenandoah, global/young/old cycles and fallback paths differ; check JEP 521 and logs from your actual build.

When analyzing a Full GC, record:
- Is the event specifically **Shenandoah Full** caused by `Allocation Failure`?
- Did heap used before/after Full drop noticeably, or is the live set still huge?
- Are there large objects, long-lived caches, queue backlogs, fragmentation, or insufficient CPU headroom?
- Does Full GC repeat with shrinking intervals between occurrences?
- Did request timeouts, GC pause p99, throughput, and CPU/cgroup degrade simultaneously?

If Full GC frees few bytes because too many objects remain live, running more Full GCs **cannot cure it**. Reduce data retention, increase capacity appropriately, or fix memory leaks.

## 7. Sign 4: performance degrades even without Full GC

A system can “fall behind” **before** ever reaching Full GC. Application-tier symptoms include:
- Completed throughput (**requests/s**) drops at the same offered load.
- p95/p99/p99.9 response latency and timeouts climb.
- Concurrent GC CPU rises while CPU available for business logic falls.
- Latency rises around allocation bursts or after cache/retention changes.
- Pending requests/queues grow despite short pause events.
- Container CPU throttling slows both concurrent GC and mutators.
- Heap occupancy stays near ceiling and cycles run back-to-back.

**Do not immediately blame Shenandoah.** High request p99 can also come from databases, networking, lock contention, disk I/O, CPU scheduling, JIT, thread pools, or backpressure. The right approach is timestamp correlation across **GC events + allocations + CPU + request traces**, followed by controlled changes to confirm whether latency recovers.

### GC pause p99 is not application p99

| Metric | What does it measure? | What cannot be inferred |
|---|---|---|
| GC pause p99 | Percentile of **pause events** | Not the percentile of **request durations** |
| Total concurrent GC time | Phases running while the app can continue | Does not mean the app was paused that entire time |
| Request p99 | Completion latency at the tail of requests | Cannot identify GC as root cause without tracing |
| GC bean collection time | Management metric per collector | Not guaranteed to equal STW pause time on concurrent collectors |
| Allocation pacing | Time/work throttled on allocation paths | May not show up on STW pause charts |

These metrics have different denominators; never cite a **5 ms GC p99** to dismiss a **500 ms API p99**, nor assume GC is the sole culprit.

## 8. Sign 5: live set or actual footprint grows too large

**High allocation rate** and **high retention** are two different problems.

- Workload A allocates 1 GiB of short-lived objects whose references are continuously overwritten → lots of reclaimable garbage, costing GC/CPU work.
- Workload B allocates 1 GiB of objects and keeps references in a cache/queue → live set grows, **GC cannot reclaim still-reachable objects**.
- An unbounded cache, queue backlog, over-retained session data, or endlessly growing `static Map` makes heap-after-GC climb steadily. Running more GC cycles does not change reachability.

Observe:
1. Does heap occupancy **after completed cycles** return to a stable baseline?
2. Do old/live objects or cache entries keep rising with request volume?
3. Does heap profiling reveal who holds references? Do bounded caches have working eviction/TTLs?
4. Do queue backlogs or retries push retention upward over time?
5. Does `-Xmx` cover **live set + headroom** for GC to run concurrently?

**Footprint is not just the Java heap**: metaspace, thread stacks, direct buffers, native GC metadata, code cache, and JVM/OS pages also consume RAM. `-Xmx256m` **does not guarantee** process RSS ≤ 256 MiB or that a 256 MiB container limit is enough.

A **container OOM kill** can strike even while Java heap used stays below max. When that happens, inspect RSS/cgroup peaks and native memory, not only heap graphs.

## 9. Reading Shenandoah versions accurately: Java 15 and modern JDKs

### 9.1. Milestones still worth knowing

| Milestone | Status |
|---|---|
| **Java 15** | **Production Shenandoah** via OpenJDK **JEP 379**, in an era when the collector was primarily single-generation |
| **JDK 24** | **Generational Shenandoah** introduced as **experimental** (JEP 404); do not turn this milestone's experimental flags into general operational defaults |
| **JDK 25** | **Generational Shenandoah** became a **production feature** (JEP 521), selectable when supported by the build |
| **JDK 25+ (per consulted launcher docs)** | `satb` (single-generation) mode remains the **default**; to use generational, **select it explicitly** on a supporting JDK |

This differs sharply from **ZGC**. Never infer from “JDK 25 has production Generational Shenandoah” that `-XX:+UseShenandoahGC` **defaults to generational**.

### 9.2. Valid run flags on supporting builds

Standard Shenandoah example:

```bash
java -XX:+UseShenandoahGC -Xms128m -Xmx256m \
  ShenandoahPressureSignsDemo --load 120000 1024
```

On **JDK 25+ supporting Generational Shenandoah**, you can request generational mode:

```bash
java -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xms128m -Xmx256m \
  ShenandoahPressureSignsDemo --load 120000 1024
```

The second command follows **JEP 521 / JDK 25+ guidance** and is **not a command verified in this lesson's test run** (the test environment used OpenJDK 24 with the build's default mode). On JDK 24 generational was experimental; do not copy experimental flags to switch modes in unapproved production environments. A build/vendor/OS may lack Shenandoah; when a flag is rejected, consult that runtime's docs and **never silently fall back while claiming to measure Shenandoah**.

In Generational Shenandoah, the supported heuristic is primarily **adaptive**; manual single-generation tuning options must be re-evaluated against the actual JDK. **Prefer default heuristics and measure the workload before fine-tuning.**

## 10. Observing via GC Unified Logging, JFR, and application metrics

### 10.1. Enable logging to locate exact causes, pacing, and fallbacks

On HotSpot/JDKs with Shenandoah:

```bash
java -XX:+UseShenandoahGC \
  -Xms128m -Xmx256m \
  '-Xlog:gc*,gc+ergo=debug,gc+stats=info:file=shenandoah.log:uptime,level,tags' \
  ShenandoahPressureSignsDemo --load 120000 1024
```

What each part does:
- `gc*`: GC events/phases, including cycle starts/ends, heap states, and pause events depending on build.
- `gc+ergo=debug`: adds heuristic decisions where applicable; helps identify why GC started early/late.
- `gc+stats=info`: Shenandoah statistics if emitted by the runtime; line groups/names can vary by version.
- `file=shenandoah.log:uptime,level,tags`: writes to file with relative uptime, level, and tags.

**This command was actually tested on OpenJDK 24 and generated GC logs.** In PowerShell, use double quotes around `-Xlog:...`; in Unix shells, single quotes work as shown.

After logging, search by theme (without depending on a single rigid string):
- **Concurrent cycles**: is the collector running continuously?
- **Allocation Failure** / cancellation: were any stages starved of allocation space?
- **Degenerated GC** or **Full GC**: were there STW fallbacks, and for what cause?
- **Pacing**/stats: were mutators throttled?
- **Before/after heap occupancy**, free regions, and low-headroom signs.
- **GC duration/cause** aligned with request p99 spikes.

Quick search example:

```bash
grep -Ei 'Degenerated|Full GC|Allocation Failure|Pacing|Concurrent' shenandoah.log
```

This is an **illustrative search command** in shells with `grep`, not a QA requirement that every keyword must appear. If a workload triggers no allocation failures, **that is normal**, not a broken program or log.

**Do not hard-code event names from Java 15 Shenandoah and apply them unchanged to JDK 25+ Generational Shenandoah.** Read version-appropriate docs and logs; check `-Xlog:gc+stats` on builds providing summaries.

### 10.2. Java Flight Recorder

Use JFR to monitor allocations, GC phases, thread states, and CPU:

```bash
java -XX:+UseShenandoahGC \
  -Xms128m -Xmx256m \
  -XX:StartFlightRecording=filename=shenandoah.jfr,settings=profile,dumponexit=true \
  ShenandoahPressureSignsDemo --load 120000 8192
```

Analyze using JDK Mission Control or the JDK's `jfr` tool. Depending on version and recording settings, events may include `jdk.GarbageCollection`, `jdk.GCPhasePause`, allocation sampling, and thread/CPU events. **Do not assume every pacing or allocation-stall event is enabled by default or shares the same name across all builds.**

To identify root causes:
- Correlate GC timestamps with request traces and CPU/OS metrics.
- Use allocation profiling to find classes/call paths allocating the most bytes.
- If heap-after-GC climbs, use heap profiling/heap dumps to locate dominators/retained references.
- Check for CPU throttling or I/O instead of assuming all slow requests come from GC.

### 10.3. JMX/MXBeans: useful but insufficient

Java provides `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage()` and `ManagementFactory.getGarbageCollectorMXBeans()` to query:
- Heap `used`, `committed`, `max`.
- GC bean `getName()`, `getCollectionCount()`, `getCollectionTime()`.

**Do not infer:** `getCollectionTime() == 0` proves “GC spent zero time,” or that summing collection times always equals total STW pauses. With concurrent GCs, values may represent different event types or millisecond rounding, and some metrics may return `-1` if unsupported.

To evaluate whether the collector is falling behind, combine **GC cause logs**, **application latency/throughput**, **allocation rate**, **heap headroom**, **CPU quotas**, and **RSS/cgroup**.

## 11. Standalone Java 15 program: warning model and allocation test

The program has two modes:

- **`--model`:** computes raw headroom and allocation demand over a hypothetical “cycle window.” Output is completely deterministic and **does not measure real GC**.
- **`--load count slots`:** creates `count` arrays of **8192 bytes** each, overwriting a ring buffer of size `slots`. Two runs with the same `count` allocate **identical total payload bytes**, yet retain different payload amounts in the ring. Prints counts, total payload bytes, retained payload size, loop throughput, and heap/GC MXBeans. **Does not intentionally force OOM or Full GC.**

Save the file as **`ShenandoahPressureSignsDemo.java`**:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.Locale;

public final class ShenandoahPressureSignsDemo {
    private static volatile byte[][] keepAlive;
    private static volatile long checksum;

    public static void main(String[] args) {
        if (args.length == 0 || "--model".equals(args[0])) {
            model();
        } else if ("--load".equals(args[0])) {
            int count = args.length > 1
                    ? Integer.parseInt(args[1]) : 120000;
            int slots = args.length > 2
                    ? Integer.parseInt(args[2]) : 1024;
            if (count < 10000 || count > 500000 || slots < 256
                    || slots > 8192 || slots > count) {
                throw new IllegalArgumentException(
                        "invalid count or slots");
            }
            load(count, slots);
        } else {
            throw new IllegalArgumentException(
                    "Usage: ShenandoahPressureSignsDemo "
                    + "[--model | --load count slots]");
        }
    }

    private static void model() {
        final int maxMiB = 512;
        final int usedMiB = 430;
        final int allocationMiBPerSecond = 120;
        final int cycleMillis = 1000;

        int headroomMiB = maxMiB - usedMiB;
        int demandMiB = allocationMiBPerSecond * cycleMillis / 1000;

        System.out.println("model heap maximum (MiB): " + maxMiB);
        System.out.println("model free headroom (MiB): " + headroomMiB);
        System.out.println("model demand during cycle (MiB): " + demandMiB);
        System.out.println("model deficit (MiB): "
                + Math.max(0, demandMiB - headroomMiB));
        System.out.println("model pressure risk: "
                + (demandMiB > headroomMiB));

        int improvedUsedMiB = 300;
        int improvedAllocationMiBPerSecond = 60;
        int improvedHeadroom = maxMiB - improvedUsedMiB;
        int improvedDemand = improvedAllocationMiBPerSecond
                * cycleMillis / 1000;

        System.out.println("improved free headroom (MiB): "
                + improvedHeadroom);
        System.out.println("improved demand during cycle (MiB): "
                + improvedDemand);
        System.out.println("improved pressure risk: "
                + (improvedDemand > improvedHeadroom));
    }

    private static void load(int count, int slots) {
        final int allocationSize = 8192;
        byte[][] retained = new byte[slots][];
        long start = System.nanoTime();

        for (int i = 0; i < count; i++) {
            byte[] bytes = new byte[allocationSize];
            bytes[0] = (byte) (i & 0xff);
            retained[i % slots] = bytes;
        }

        long elapsed = System.nanoTime() - start;
        keepAlive = retained;

        long sum = 0;
        for (byte[] bytes : retained) {
            sum += bytes[0] & 0xff;
        }
        checksum = sum;

        MemoryUsage heap = ManagementFactory.getMemoryMXBean()
                .getHeapMemoryUsage();
        System.out.println("operations: " + count);
        System.out.println("retained slots: " + slots);
        System.out.printf(Locale.ROOT,
                "allocated payload (MiB): %.1f%n",
                count * (double) allocationSize / 1048576.0);
        System.out.printf(Locale.ROOT,
                "retained payload (MiB): %.1f%n",
                slots * (double) allocationSize / 1048576.0);
        System.out.printf(Locale.ROOT,
                "loop throughput (ops/s): %.1f%n",
                count * 1000000000.0 / elapsed);
        System.out.printf(Locale.ROOT,
                "heap used/committed/max (MiB): %.1f / %.1f / %.1f%n",
                mib(heap.getUsed()), mib(heap.getCommitted()),
                mib(heap.getMax()));

        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.println("GC bean: " + gc.getName()
                    + " count=" + gc.getCollectionCount()
                    + " timeMs=" + gc.getCollectionTime());
        }

        if (checksum == Long.MIN_VALUE) {
            System.out.println("unexpected checksum");
        }
    }

    private static double mib(long bytes) {
        return bytes / 1048576.0;
    }
}
```

### 11.1. Compiling and running model mode

On a JDK supporting Java 15 target:

```bash
javac --release 15 ShenandoahPressureSignsDemo.java
java ShenandoahPressureSignsDemo --model
```

**Exact stdout of this mode, tested and verified:**

```text
model heap maximum (MiB): 512
model free headroom (MiB): 82
model demand during cycle (MiB): 120
model deficit (MiB): 38
model pressure risk: true
improved free headroom (MiB): 212
improved demand during cycle (MiB): 60
improved pressure risk: false
```

These eight lines are **illustrative arithmetic**, not observed GC/fallback events. The example merely converts chosen numbers into a raw headroom-deficit indicator; real collectors have more complex heuristics, reserves, and phase behaviors.

### 11.2. Running two Shenandoah workloads with the same total allocation

Once compiled, run on a Java runtime with Shenandoah:

```bash
# Retain 1024 arrays, ~8 MiB payload.
java -XX:+UseShenandoahGC -Xms128m -Xmx256m \
  '-Xlog:gc*,gc+ergo=debug,gc+stats=info:file=shenandoah-1024.log:uptime,level,tags' \
  ShenandoahPressureSignsDemo --load 120000 1024

# Retain 8192 arrays, ~64 MiB payload.
java -XX:+UseShenandoahGC -Xms128m -Xmx256m \
  '-Xlog:gc*,gc+ergo=debug,gc+stats=info:file=shenandoah-8192.log:uptime,level,tags' \
  ShenandoahPressureSignsDemo --load 120000 8192
```

In both runs:
- `120000 × 8192 / 1048576 = 937.5 MiB` of **array payload** is allocated.
- With `slots=1024`, retained payload is about **8.0 MiB**.
- With `slots=8192`, retained payload is about **64.0 MiB**.

**Predictable / exactly verifiable lines**:

```text
# --load 120000 1024
operations: 120000
retained slots: 1024
allocated payload (MiB): 937.5
retained payload (MiB): 8.0

# --load 120000 8192
operations: 120000
retained slots: 8192
allocated payload (MiB): 937.5
retained payload (MiB): 64.0
```

These are **excerpts of stable lines**, not the complete stdout. Subsequent lines report `loop throughput`, `heap used/committed/max`, and GC bean names/counters; values vary by JDK, CPU/JIT, OS, and timing.

**Actually tested:** compiled with `javac --release 15` and executed on **OpenJDK 24** with `-XX:+UseShenandoahGC`. Both runs succeeded and wrote two GC log files. In one run, `slots=1024` showed ~39.2 MiB heap used and 8 GC cycles; `slots=8192` showed ~141.0 MiB heap used and 10 GC cycles. That is a **single measurement**, not proof that “higher retention always makes the collector perform worse by cycle count.”

### 11.3. Boundaries for interpreting the example

- **`allocated payload`** is calculated from loop count × `8192`; the JVM adds object headers/alignment and other allocations. It is not the exact allocated-bytes counter measured by JFR.
- **`retained payload`** reflects only the arrays left in the ring and reachable at loop end, not the JVM's entire live set.
- **`heap used`** is a `MemoryMXBean` snapshot covering much more than retained payload.
- **`loop throughput`** is operations/s of a tight allocation loop, **not** production service request throughput.
- **`GC bean count/time`** does not directly measure “reclaimed MiB/s” or application p99 response latency.
- **Having no Degenerated/Full GC in this workload is completely normal.** The goal is not to push the JVM into a dangerous state just to print an alarming log line.

Only by combining **representative load, sufficient warm-up/measurement duration, repeated trials, timestamps, and GC logs/JFR** can you conclude whether the collector is truly falling behind the application.

## 12. Diagnostic workflow when Shenandoah appears to fall behind

### Step 1 — Scope the exact incident type

Check within the same time window:
- Did request p99 increase? How did throughput/error rate change?
- How did heap used/after-GC, free headroom, and live set behave?
- Were there pacing activity, `Allocation Failure`, `Degenerated GC`, or `Full GC`?
- Was there an `OutOfMemoryError` or container OOM kill?

Separate **symptoms** from **causes**. Frequent GC cycles while the app still meets SLOs may not need a “GC fix.”

### Step 2 — Measure allocation rate and allocation roots

Use JFR or an allocation profiler to find:
- Classes, stacks/call paths, and endpoints allocating the most bytes.
- Temporary arrays/strings, serialization/deserialization, copies, boxing, DTO mapping.
- Peak-hour bursts, retry storms, batch concurrency, and object sizes.
- Allocation rate **per request** and **per second**, not merely total bytes.

If allocation rate jumped after a code update, inspect that code path before endlessly expanding the heap.

### Step 3 — Measure retention and live set

Find objects **not being reclaimed**:
- Unbounded caches, broken TTL/eviction.
- Backlogged processing queues; excessive in-flight requests.
- Session state, global maps, static references, listeners, thread locals.
- Data buffers held too long or redundant copies.
- Request contexts kept alive after completion.

Use heap dumps/retained size/dominator trees per data-security policy to trace references holding objects. **Do not expect GC to delete still-reachable objects.**

### Step 4 — Measure real CPU headroom

Concurrent GC needs CPU while mutators run:
- Is the Kubernetes/container CPU quota being throttled?
- Is the host experiencing core/NUMA/memory-bandwidth contention?
- Are too many threads allocating relative to the CPU budget?
- Do concurrent phases stretch out when traffic climbs?
- Does GC CPU starve business threads, hurting p99/throughput?

Adding heap can **buy extra time**, yet if the collector is severely CPU-starved, cycle completion speed may still fall short.

### Step 5 — Check heap and memory budgets

`-Xmx` must cover **live set plus space needed during concurrent collection**, while staying inside the process/container RAM budget. Track:
- `heap used / committed / max` over time.
- Process RSS, native/off-heap, thread stacks, metaspace, code cache.
- Container/cgroup peak vs limit; with `-Xms = -Xmx`, committed footprint starts high right away.

Never raise `-Xmx` all the way to the memory limit assuming the JVM still has RAM for everything else.

### Step 6 — Change **one** cause per trial

Example sequence:
1. Cap concurrency/bursts and remove duplicated allocations.
2. Fix bounded queues/caches/lifetimes to shrink the live set.
3. If heap headroom is genuinely short and RAM budget permits, raise heap moderately.
4. If concurrent GC lacks CPU, consider CPU quota or thread tuning **after** measuring.
5. Correlate `gc+ergo`, `gc+stats`, and fallback events with application traces.

**Never** change JDK, generational mode, max heap, thread counts, caches, and workload simultaneously and guess which change helped.

### Step 7 — Re-verify on representative load

Keep constant:
- JDK build/vendor/GC mode and flags;
- CPU quota, RAM/cgroup, container placement, dataset, and request mix;
- Warmup, measurement time, load generator, and instrumentation;
- Number of trials, peak/burst shape, and error-rate threshold.

Report **application p99/p99.9 + throughput + GC pacing/degenerated/full counts + heap/CPU/RSS** together. An improvement counts only when it **meets SLOs** without shifting failure onto CPU, RAM, or error rates.

## 13. Cause-driven remediation — avoid blind optimization

| Evidence-backed diagnosis | What to try | What to avoid |
|---|---|---|
| High allocation rate from temporary objects | Cut unnecessary copies/allocations, profile hotspots, consider managed buffer reuse | Pooling every tiny object without measurement; pooling can inflate live set |
| Live set grows due to caches/backlogs | Bounded caches, TTL eviction, queue/in-flight caps, clear references | Calling `System.gc()` repeatedly to “delete” reachable objects |
| Bursts exhaust headroom mid-GC cycle | Admission control, backpressure, reduce batch concurrency, raise heap if RAM allows | Raising `-Xmx` alone while ignoring cgroup peak |
| Concurrent GC starved of CPU | Raise CPU quota/headroom, inspect throttling, optimize mutators, adjust GC threads by data | Assuming “more GC threads is always better” |
| Prolonged pacing despite few Full GCs | Measure pacing delays and app tail, investigate pressure source | Disabling pacing to hide latency without fixing allocations |
| Repeated Degenerated/Full from Allocation Failure | Correlate GC cause, start timing, live set, heap/free, and CPU; cut pressure | Dismissing it because “Shenandoah is low-pause so Full GC doesn't matter” |
| High request p99 yet healthy GC logs | Inspect DB/I/O/locks/thread pools/CPU | Blaming every slow request on GC |
| Java heap fine yet container OOMs | Measure native memory, RSS/cgroup, direct buffers/stacks | Checking only `MemoryMXBean.getHeapMemoryUsage()` |
| GenShen vs single-gen performance differs | Compare on the same build with supported modes and representative load | Assuming defaults match ZGC or using old experimental flags |

**Watch the trade-offs:** raising heap can cut GC frequency/pressure while raising RSS/cost; giving GC more CPU can finish concurrent cycles sooner while slowing mutators; lowering pacing can cut short-term latency while risking fallbacks. Optimize for **latency + throughput + footprint + reliability** together.

## 14. Operational dashboard and alerting recommendations

Instead of alerting on a single log pattern, configure **multi-signal** rules:

| Signal group | Suggested metrics | Purpose |
|---|---|---|
| Request | p95/p99/p99.9, timeout/error rate, throughput | Measure real user impact |
| Allocation | MiB/s, bytes/request, top allocation paths | Identify incoming allocation pressure |
| Heap | used/max, after-GC occupancy, headroom, live set | Separate temporary garbage from retention |
| Shenandoah GC | concurrent cycles, cause, Degenerated/Full, pacing | Identify mechanisms falling behind |
| CPU | app CPU, GC CPU, cgroup throttled time | Check whether GC gets sufficient CPU |
| OS/container | RSS, native memory, cgroup current/peak/limit | Prevent OOM kills and track footprint |
| Backlog | queue depth, in-flight requests, retry rate | Find burst and retention sources |

A practical alert rule might require: **app p99 breaches SLO + heap headroom drops + pacing/fallback events appear** in the same window. This is a multi-signal condition example, **not an absolute universal threshold**. Base thresholds and windows on each workload's baseline, sample volume, and real capacity.

**Actionable alerts need context:** firing “Full GC” alone is insufficient. Include JDK/GC mode, cause, heap snapshot, allocation rate, CPU quota, and links to trace/log dashboards. Avoid alert storms when multiple events stem from one cause.

## 15. Common misconceptions

1. **“Shenandoah is concurrent so there is no stop-the-world.”** False. Pauses and occasional STW fallbacks still exist.
2. **“Low GC pause p99 means the app isn't slowed by GC.”** False. Mutator pacing or GC CPU contention can raise end-to-end latency.
3. **“Seeing Degenerated GC means a JVM bug.”** No. It can be a normal reaction to allocation failure/pressure; inspect cause and heap metrics.
4. **“Full GC is always caused by a memory leak.”** False. Pressure, fragmentation, sizing, or other causes apply; inspect GC cause.
5. **“Rising GC cycle count means the collector is falling behind.”** Not necessarily; it may simply be serving a steady high allocation rate.
6. **“A 100 ms concurrent cycle is a 100 ms STW pause.”** False; concurrent work runs while the app continues.
7. **“Heap used equals live set.”** Not at arbitrary instants; unreclaimed garbage is included.
8. **“GC can reclaim objects still reachable in a cache.”** No; fix retention/eviction.
9. **“Raising Xmx always fixes allocation stalls.”** Not if CPU is lacking, live set grows endlessly, or the container lacks RAM.
10. **“Setting Xmx equal to the container limit is safe.”** False due to native/off-heap memory and JVM overhead.
11. **“Disabling pacing makes Shenandoah faster in every way.”** No; it can trigger more allocation failures and Full GCs.
12. **“Increasing ConcGCThreads always makes APIs faster.”** No; CPU contention can hurt throughput and p99.
13. **“You can compare two different JDK versions and blame every difference on the collector.”** False; compilers, runtime, GC implementation, and defaults all change together.
14. **“JDK 25 defaults to Generational Shenandoah because it is production.”** False per current launcher docs: specify generational mode explicitly on supporting builds.
15. **“Seeing the word Pacing in logs suffices to quantify app latency.”** No; obtain actual delay data and request traces using JDK-appropriate methods.
16. **“GC bean collectionTime=0 proves GC did nothing.”** False; timer resolution and metric contracts are insufficient for that claim.
17. **“Two workloads allocating the same MiB must have identical GC cycles.”** False; retention, timing, CPU/JIT, and scheduling differ.
18. **“GC logs alone are enough; application metrics aren't needed.”** False; SLOs are decided by the application, not GC logs.
19. **“Every project should force OOM/Full GC to test Shenandoah.”** Unnecessary; analyze signs via bounded load, models, and fault injection in safe environments.
20. **“Using obscure tuning flags from old blog posts beats defaults.”** Unfounded; prefer default heuristics and matching JDK documentation.

## 16. Exercises and answers

**Question 1.** Shenandoah reports very short pause p99, yet HTTP p99 jumps 5× during traffic bursts. Can you conclude GC is unrelated?

**Answer:** **No.** Pacing or concurrent GC CPU contention can raise request latency even with tiny STW pauses. Correlate pacing/activity, allocation rate, heap headroom, and traces.

**Question 2.** Logs show Degenerated GC alongside Allocation Failure. Is this a sign the collector may have failed to keep up with allocation speed?

**Answer:** **Yes, it is a strong indicator** in that context. Still check workload, cause, live/used heap, GC timing, and CPU; an isolated event alone does not prove a leak or collector bug.

**Question 3.** Why doesn't Full GC free much memory if a cache still holds millions of objects?

**Answer:** GC never reclaims reachable objects. Adjust cache eviction/TTL, drop references, and bound retention.

**Question 4.** Heap max 512 MiB, used 430 MiB, 1-second demand 120 MiB. What does the simple model report?

**Answer:** Raw headroom = **82 MiB**, demand **120 MiB**, deficit **38 MiB**, flagging **pressure risk**. This is not a law predicting exact Shenandoah allocation failures.

**Question 5.** Two workloads both allocate 937.5 MiB payload while the ring holds 8.0 and 64.0 MiB. Is the 64.0 MiB workload a “memory leak”?

**Answer:** **No.** That is **intentional** retention in the example; inspect lifecycles and business requirements. Identical total allocated bytes do not imply identical live sets or GC costs.

**Question 6.** Seeing `GC bean: Shenandoah Pauses timeMs=0`, can you conclude zero pauses occurred?

**Answer:** **No.** Metrics depend on resolution and provider definitions; 0 ms may reflect rounding or omit certain events. Check logs/JFR for individual pauses.

**Question 7.** If raising `-Xmx` reduces Degenerated GC yet the container starts getting OOM killed, what should you inspect?

**Answer:** Peak RSS/cgroup plus native/off-heap, thread stacks, and the overall memory budget. The heap cannot consume the entire container limit.

**Question 8.** Why can reducing the number of allocating threads help the collector catch up?

**Answer:** It lowers peak allocation pressure, can reduce CPU contention, and leaves more time for concurrent phases—though it may lower throughput. Test within SLO bounds and measure full metrics.

**Question 9.** Is Generational Shenandoah in JDK 25 enabled automatically by `-XX:+UseShenandoahGC`?

**Answer:** Per JDK 25 launcher docs, the default mode is `satb`; on supporting builds, pass `-XX:ShenandoahGCMode=generational` to select generational. “Product feature” does not mean “default.”

**Question 10.** When can `-Xlog:gc+stats` help diagnostics?

**Answer:** When the JDK/build supports those statistics, it can print summaries of cycles, fallbacks, or pacing. Do not treat output line names or formats as a stable contract across all releases.

**Question 11.** Should CPU throttling be treated as an independent cause able to make the collector fall behind?

**Answer:** **Yes.** Concurrent GC needs CPU. With a low quota or saturated node, cycles stretch out and increase headroom pressure even if allocation rate stays unchanged.

**Question 12.** Can a single run of `--load 120000 8192` prove Shenandoah “cannot keep up” with a production workload?

**Answer:** **No.** That is a brief workload illustrating counters and logs, lacking warm-up, request mix, repeated trials, or SLO metrics. Conclude only from real application measurements and controlled correlation.

**Pass criterion:** You can describe and verify the progression **pacing → allocation failure → Degenerated/Full GC** (where applicable to the JDK mode), separate pressure from retention, interpret logs/metrics, and select fixes without degrading latency, throughput, or footprint.

## 17. Reliable sources still valid today

- [OpenJDK JEP 379 – Shenandoah: A Low-Pause-Time Garbage Collector (Production)](https://openjdk.org/jeps/379): Java 15 production milestone.
- [OpenJDK JEP 404 – Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): JDK 24 generational milestone, not a recommended flag across releases.
- [OpenJDK JEP 521 – Generational Shenandoah](https://openjdk.org/jeps/521): JDK 25 promotion of generational mode to a product feature.
- [OpenJDK Shenandoah Wiki – Shenandoah GC](https://wiki.openjdk.org/display/shenandoah/Main): concepts of pacing, Degenerated, Full GC, heap, and allocation pressure; read alongside target-version docs.
- [OpenJDK JDK – java launcher manual source](https://github.com/openjdk/jdk/blob/master/src/java.base/share/man/java.md): `-XX:+UseShenandoahGC`, `ShenandoahGCMode`, `ShenandoahGCHeuristics`, and current defaults.
- [Red Hat OpenJDK 25 – Generational Shenandoah](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features): confirms JDK 25 supplies generational mode.
- [Red Hat OpenJDK 21 – Shenandoah GC Basic Configuration](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/21/html/using_shenandoah_garbage_collector_with_red_hat_build_of_openjdk_21/shenandoah-gc-basic-configuration): `-Xlog:gc`, `-Xlog:gc+ergo`, `-Xlog:gc+stats` syntax; re-verify on actual runtime.
- [OpenJDK JEP 158 – Unified JVM Logging](https://openjdk.org/jeps/158): logging system with tags/levels/decorators.
- [Java SE 25 – GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): counts/times and provider limitations.
- [Java SE 25 – MemoryMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap/non-heap metrics via MXBean.
- [Java SE 25 – MemoryUsage](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryUsage.html): meaning of used/committed/max.
- [Java SE 25 – java command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): JVM flags, recordings, and runtime options.
- [Java Mission Control (OpenJDK)](https://openjdk.org/projects/jmc/): tool for analyzing JFR/GC events, allocations, and CPU.
- [Java SE 25 – Java Flight Recorder API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/module-summary.html): still-supported instrumentation mechanism.

**Key takeaway:** Signs that Shenandoah is falling behind are not merely “GC runs often.” Examine **allocation rate, live set, heap headroom, pacing, allocation failures, Degenerated/Full GC, CPU, and request latency** together over time. When the collector is genuinely pushed to its limits, durable fixes usually start with **reducing allocations/retention, controlling bursts, and provisioning sensible heap/CPU headroom**, followed by tuning the collector for the chosen JDK version.
