# Degenerated GC and Latency Impact in Shenandoah GC

**Degenerated GC** in Shenandoah is a mechanism that **falls back to a stop-the-world (STW) collection cycle** when concurrent garbage collection (*concurrent GC*) cannot continue or cannot reclaim memory fast enough under certain pressure conditions. Instead of letting the application keep allocating while the collector lacks sufficient space to make progress, the JVM can **pause Java application threads** and attempt to finish the GC work under less contention. If the degenerated step fails to make enough progress, or due to other conditions/heuristics, the JVM may have to resort to a **Full GC**.

This lesson belongs to the **Shenandoah** group in the **Java 15** module. Shenandoah became a production feature via **JEP 379 in OpenJDK 15** and continues evolving in modern Java. However, **not every JDK vendor/build integrates Shenandoah**; verify your actual runtime. Starting in **JDK 25**, **Generational Shenandoah** was introduced via **JEP 521**, in which young/old cycle organization differs from traditional non-generational Shenandoah. The Degenerated/Full fallback mechanism remains essential to understand, though exact triggers, phase names, counters, and log messages **may differ across JDKs and modes**.

**Key point:** Shenandoah is optimized for **low-pause concurrent GC**, **not a guarantee that every collection is concurrent**. When `Pause Degenerated GC` appears, the application has entered an **STW** fallback path, which can increase **tail latency** (p95/p99/p99.9). This is a signal to investigate, not automatically a correctness bug or conclusive proof of a memory leak.

## 1. How does Shenandoah operate normally?

A collector must track objects still **reachable** from GC roots to reclaim memory held by unused objects. In a running Java application, **mutator threads** continuously create objects and modify references. Shenandoah strives to execute most stages such as **marking and evacuation/relocation** while mutators continue working.

Conceptual model:

```text
Time ----------------------------------------------------------->

Java mutators:
  RUN --|pause|--------- RUN ----------|pause|-------- RUN ---->

Shenandoah:
        Initial Mark
             |
             +--- Concurrent Marking ------+
                                         Final Mark
                                             |
                                             +-- Concurrent Evacuation -----+
                                             |
                                             +-- finish updating references /
                                                 reclaim per mode and version
```

This diagram is **illustrative**, not a mandatory identical phase sequence across every Shenandoah generation. Generational modes and barrier/reference-update implementations may change. The invariant is that the collector must preserve **object graph correctness** while GC and application threads overlap.

Distinctions to keep clear:

- **Concurrent:** a GC phase runs while mutators **can continue executing**; the collector shares CPU and memory bandwidth with the application.
- **Parallel:** multiple GC workers operate together, possibly **during an STW interval**; parallel does not mean concurrent.
- **STW pause:** relevant application threads are paused so the JVM can perform work requiring a consistent state.
- **Normal Shenandoah cycle:** has multiple concurrent phases and some brief synchronization pauses.
- **Degenerated GC:** the collector leaves the normal concurrent path and runs an **STW** segment/cycle to try to make progress.
- **Full GC:** a more comprehensive collection path, usually carrying higher latency cost; used when needed / prior fallbacks fail or per runtime policy.

Do not assume every phase starting with `Pause` is an error. **Brief pauses in normal cycles are expected.** It is the appearance of **`Pause Degenerated GC`** that signals Shenandoah shifted to a fallback path outside a normal concurrent cycle.

## 2. Fallback mechanism: from concurrent to Degenerated and possibly Full

A common trigger is **allocation failure/pressure**: mutators need more memory regions, yet the collector could not supply space in time. Perhaps the collector started too late, allocation traffic spiked, too many objects remained live, or the collector lacked CPU to run fast enough concurrently.

```text
     Shenandoah concurrent cycle
       marking / evacuation ...
                  |
                  v
    Application keeps allocating objects
                  |
        Enough free/usable space?
           /                 \\
         Yes                  No
          |                    |
          v                    v
   Continue concurrent    Allocation failure/
        normally          concurrent cannot progress
                               |
                               v
                  Evaluate fallback per heuristics
                       /                  \\
                      v                    v
              STW Degenerated GC      Direct STW Full GC
                      |
               Enough progress?
                  /       \\
                Yes        No
                |           |
                v           v
            Return to    STW Full GC
           application        |
            execution    Enough memory?
                              |
                   +----------+----------+
                   |                     |
                  Yes                    No
                   |                     |
                   v                     v
             Keep running         Possible OutOfMemoryError
```

**Do not read this diagram as every version always passing through Degenerated before Full.** In some situations, runtime logic may transition **directly** to Full GC, e.g. based on the type of allocation failure, heap state, or heuristic decision. In generational mode, paths can differ across young, old, or global collections.

### What does Degenerated GC actually do?

By Shenandoah's design, a **degenerated cycle** can reuse state/work already accomplished by the interrupted concurrent cycle and **finish the remaining work in STW**. Depending on where it was interrupted, the JVM completes steps like tracing, evacuation, reference updating, or cleanup. Stopping mutators from mutating the heap simultaneously helps recovery make progress, at the **cost of pausing Java requests**.

Some **degeneration points** seen in Shenandoah logs or source code carry names like:

| Degeneration point | Conceptual meaning |
| --- | --- |
| `Outside of Cycle` | Allocation pressure / processing needed outside a concurrent cycle point |
| `Roots` | Handling needed at a root-related stage |
| `Mark` | Marking cycle could not proceed as expected |
| `Evac` or `Evacuation` | Issue during object relocation |
| `Update Refs` | Issue updating references after relocation, if the mode has that phase |

Names and presence **depend on version/mode**; not every JDK includes every entry in this table. A log entry with `Outside of Cycle` does not mean the application never ran concurrent GC earlier; it describes the **point where failure handling entered** the state machine.

### How does Degenerated differ from Full GC?

- **Degenerated GC** is an **STW fallback path** aimed at salvaging a collection cycle or resolving an allocation failure, potentially reusing work already done. It can still fail or reclaim too little.
- **Full GC** is a broader emergency path that may execute wide-scope marking and compaction in STW; typically more expensive in latency, yet **with no fixed duration**.
- **Degenerated GC does not always lead to Full GC**. A degenerated collection can succeed and return control to the application.
- **Not every Full GC follows a failed Degenerated GC**; trigger types and collector policies differ.

Because both are STW in this context, **both can break low-latency goals**, though actual impact size must be measured on real workloads.

## 3. Why can Shenandoah fall behind the application?

### 3.1. Heap headroom too small

A concurrent collector needs **sufficient free space** so the application can keep allocating while GC marks, relocates, and reclaims objects. If `-Xmx` sits only slightly above the live set, even a brief allocation burst can exhaust usable space.

Hypothetical example:

```text
Heap limit:          128 MiB
Live set:            100 MiB
Theoretical headroom: 28 MiB (excluding GC state/metadata)
Allocation burst:    300 MiB in a short window
```

If the collector cannot free space fast enough, allocation failure and fallback can occur. **This is not an official Shenandoah formula**: usable space depends on heap regions, evacuation reserve, GC speed, object sizes, and generational state. Simple subtraction `Xmx - live set` is merely initial intuition.

### 3.2. Excessive allocation rate

Even with a steady live set, an application can allocate gigabytes of temporary objects per second due to:

- Creating many `String`s, arrays, DTOs, or wrappers on hot paths.
- Uncontrolled serialization/deserialization.
- Reading a large batch and materializing all intermediate objects.
- Cache/stream pipelines creating multiple data copies.
- Rising concurrency where many requests simultaneously allocate and hold temporary buffers.

The issue is not only **total allocated bytes**, but **rate**, burst size, and the time the collector needs to finish a cycle.

### 3.3. High live set or abnormal memory retention

Objects still **reachable** will not be reclaimed by GC. Unbounded caches, undrained queues, collections holding stale references, session leaks, or unregistered listeners can inflate the live set.

If after GCs the baseline heap level **climbs steadily over time**, inspect **retained paths/GC roots**, rather than merely raising `-Xmx` or changing heuristics. A low-pause collector cannot “fix” objects still referenced by application code.

### 3.4. Evacuation reserve or special objects creating pressure

Shenandoah may need space to **relocate live objects** during concurrent evacuation. If insufficient eligible regions remain to proceed, the collector can hit failure/fallback paths. Scenarios involving **humongous objects**, region layout, or fragmentation should also be checked for the **specific JVM version**.

Do not assume every Degenerated GC comes from humongous objects or fragmentation. Check heap regions, logged causes, and the object allocation profile; region naming/management differs across collectors.

### 3.5. Insufficient CPU for concurrent GC

Concurrent GC **shares CPU** with mutators. A container with small CPU capacity, cgroup throttling, or an overloaded host can keep GC threads from keeping pace:

- Concurrent phases stretch out while the application keeps creating objects.
- Workloads with many threads can contend with the collector for CPU.
- An allocation spike occurring while heap is near the limit makes failures likelier.
- Manually increasing GC thread counts may not help when **total CPU quota is already too small**.

Accordingly, inspecting **CPU throttling, GC phase durations, allocation rate, and heap occupancy** together beats judging from a single `Pause Degenerated GC` line.

## 4. Impact on p95/p99/p99.9 latency

**A request's latency** comprises queue wait, scheduler wait, business execution, network/database calls, allocation/GC, and other pauses. An **STW Degenerated GC** can stall all concurrently executing requests, creating a gap that pushes tail latency up.

Conceptual example:

```text
Normal state:
  request A:  8ms
  request B: 11ms
  request C:  9ms

An 80ms STW Degenerated GC occurs while requests are active:
  request A:  8ms + paused time
  request B: 11ms + paused time
  request C:  9ms + paused time

If traffic keeps arriving:
  new requests may also queue up because threads cannot clear backlog immediately
```

**80 ms here is a hypothetical explanatory figure**, not a default duration or guarantee for Shenandoah. A degenerated event can be very brief or long depending on degeneration point, heap size, live set, GC worker threads, and available CPU.

Three distinct effects must be separated:

1. **Direct pause:** Java mutators cannot advance during the STW window.
2. **Post-pause queueing:** newly arriving or queued requests wait longer, extending tail latency even after the JVM resumes.
3. **Throughput/CPU cost:** GC fallback consumes worker threads and resources, adding post-event pressure while the app clears accumulated backlog.

Therefore **never estimate p99 simply by summing GC pause milliseconds**. Correlate events by timestamp with request traces/metrics. If an SLO requires p99 under 50 ms, a relatively long STW event can cause an SLO breach—though severity also depends on frequency and how many requests were impacted.

### Low latency does not mean “no STW”

Even a normal concurrent Shenandoah cycle can include brief coordination pauses. **Degenerated GC** is a **recovery** mechanism when the collector can no longer stay on its expected concurrent path. It can degrade low-pause behavior under pressure—precisely when the application may be under heavy load.

**A Degenerated GC event is not by default a correctness bug:** it is a decision preserving GC operation/correctness. When frequent, however, it is a **performance signal requiring investigation**.

## 5. Reading GC logs accurately: Pause Degenerated GC

On HotSpot builds with Shenandoah, **Unified GC Logging** can be used:

```bash
java -XX:+UseShenandoahGC -Xms128m -Xmx512m \
     -Xlog:gc*:file=shenandoah.log:uptime,level,tags -jar service.jar
```

This is an **illustrative Bash command**. `service.jar` is your real application JAR. `-Xmx512m` is **not a recommended heap size for every workload**. In PowerShell, use a single line or proper PowerShell line continuation.

Shenandoah logs may contain:

```text
[0.138s][info][gc          ] GC(8) Pause Degenerated GC (Outside of Cycle) 43M->41M(61M) 1.055ms
```

The line above is an **event completion actually observed in a JDK 24 run**, not an example guaranteed to appear verbatim in every JVM.

| Log component | Meaning |
| --- | --- |
| `[0.138s]` | Timestamp by **JVM uptime** when using the `uptime` decorator |
| `[info][gc]` | Level and tag; whitespace padding depends on formatter |
| `GC(8)` | GC event/cycle ID in the current log |
| `Pause Degenerated GC` | Shenandoah **STW fallback event** |
| `(Outside of Cycle)` | Degeneration point as recorded by the runtime |
| `43M->41M(61M)` | Heap usage before/after/capacity formatted by the collector |
| `1.055ms` | Logged event duration, **not total request latency** |

If `-Xmx64m` was passed yet logs show capacity like `(61M)`, do not immediately assume the JVM “ignored Xmx”: reported capacity/region counts can reflect how the heap is partitioned and accounted in that build. Inspect the command line, `GC.heap_info`, and corresponding runtime metrics.

### Multiple lines can share the same name for one event

```text
[...][gc,start] GC(8) Pause Degenerated GC (Outside of Cycle)
[...][gc      ] GC(8) Pause Degenerated GC (Outside of Cycle) 43M->41M(61M) 1.055ms
[...][gc,stats] Pause Degenerated GC (G) ... us
```

These three lines **do not represent three separate Degenerated GCs**. They are event start, event completion, and collector statistics. If you search naively:

```bash
grep -c "Pause Degenerated GC" shenandoah.log
```

you can **overcount**. To estimate completed events in this log format, filter lines containing `GC(number)`, `Pause Degenerated GC`, and a duration ending in `ms`:

```bash
grep -E 'GC\\([0-9]+\\) Pause Degenerated GC.*[0-9.]+ms$' shenandoah.log
grep -Ec 'GC\\([0-9]+\\) Pause Degenerated GC.*[0-9.]+ms$' shenandoah.log
```

In PowerShell:

```powershell
$hits = @(Get-Content shenandoah.log |
    Where-Object { $_ -match 'GC\\(\\d+\\) Pause Degenerated GC.*\\d+(?:\\.\\d+)?ms$' })
$hits.Count
$hits | Select-Object -First 5
```

**These filters match the shown log format, not a stable Java API.** When runtimes change phase names, use generational mode, rotate logs, or change decorators/levels, verify and update your parser. Full GC events can also log start/completion/stats lines and require similar care.

## 6. Distinguishing Normal, Degenerated, and Full during investigations

| GC type | Concurrent work? | STW and latency | When notable |
| --- | --- | --- | --- |
| **Normal Shenandoah cycle** | Mostly concurrent marking/evacuation | Brief coordination pauses | Baseline for comparing pauses and throughput |
| **Degenerated GC** | Fallback path, STW processing at degeneration point | Can exceed normal pauses; depends on state and heap | Frequent appearance → resource pressure or heuristics falling behind |
| **Full GC** | Comprehensive/emergency STW path | Usually worst for tail latency; no fixed duration bound | Investigate heap/live set and lack of progress |
| **OutOfMemoryError** | Not a GC type | Allocation cannot be satisfied; app may error | Distinguish heap vs metaspace vs direct/native |
| **OS/container OOM kill** | Not a GC type | Process killed abruptly | Check RSS/cgroup memory limit, not only `-Xmx` |

### Escalation signs

You may see a progression like:

```text
Concurrent collection starts late or falls behind
  -> allocation failure
  -> Degenerated GC
  -> if degenerated still fails to make enough progress
  -> Full GC
  -> if allocation request cannot be satisfied
  -> OutOfMemoryError
```

This is a **possible progression**, not every incident exhibiting every step. Sometimes the runtime jumps straight to Full GC, or succeeds after Degenerated without Full, or gets container-killed due to off-heap memory without a Java OOME.

**Do not look solely for Full GC lines.** If Degenerated occurs repeatedly without Full, the application can still endure frequent STW pauses that severely degrade p99.

## 7. Java 17+ runnable lab: observing fallback without configuring GC manually

The following program uses only standard Java APIs to generate **short-lived allocation load** while retaining a **sliding window of reachable objects**. The JVM runs Shenandoah; Java code never calls `System.gc()`, touches barriers, or forces Degenerated GC.

**Purpose:** observe the difference between total allocated objects and live set, comparing GC logs when varying **heap headroom**. Some runs may trigger Degenerated GC while others may not. **No public API guarantees “running this code always produces exactly N Degenerated GCs.”**

Save as **`ShenandoahDegeneratedLab.java`** (UTF-8):

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public final class ShenandoahDegeneratedLab {
    private static final int BLOCK_SIZE = 16 * 1024;
    private static final int BLOCK_COUNT = 96_000;
    private static volatile byte[][] keepAlive;

    public static void main(String[] args) {
        int slots = Integer.getInteger("retainSlots", 1024);
        if (slots < 1 || slots > 3072) {
            throw new IllegalArgumentException("retainSlots must be 1..3072");
        }

        byte[][] window = new byte[slots][];
        long checksum = 0L;

        for (int i = 0; i < BLOCK_COUNT; i++) {
            byte[] block = new byte[BLOCK_SIZE];
            block[0] = (byte) i;
            window[i % slots] = block;
            checksum += block[0] & 0xff;
        }

        keepAlive = window;

        boolean shenandoahBean =
                ManagementFactory.getGarbageCollectorMXBeans()
                    .stream()
                    .map(GarbageCollectorMXBean::getName)
                    .anyMatch(n -> n.toLowerCase().contains("shenandoah"));

        System.out.println("requestedMiB=" +
                ((long) BLOCK_SIZE * BLOCK_COUNT / 1024 / 1024));
        System.out.println("windowMiB=" +
                ((long) BLOCK_SIZE * slots / 1024 / 1024));
        System.out.println("completedBlocks=" + BLOCK_COUNT);
        System.out.println("checksum=" + checksum);
        System.out.println("lastBlockSize=" +
                keepAlive[(BLOCK_COUNT - 1) % slots].length);
        System.out.println("shenandoahBean=" + shenandoahBean);
    }
}
```

### Why does this program create pressure?

- `96_000 × 16 KiB = 1,500 MiB` is the **total array payload requested over time**, not the simultaneous live size.
- `-DretainSlots=2560` creates an array of 2,560 slots holding the newest blocks: roughly **40 MiB payload** plus object and array overhead.
- Each time `window[i % slots]` is overwritten, the old block can become unreachable and eligible for GC reclamation.
- `checksum` forces the program to read the first byte of every block logically; objects must still be allocated per workload semantics.
- `keepAlive` is a `volatile static` field retaining the final window until output is printed.
- `GarbageCollectorMXBean` checks whether the runtime exposes a bean containing “shenandoah”; this is an **implementation-specific diagnostic**, not certification of all GC properties.

**Caution:** This is a stress lab allocating 1,500 MiB in a short burst. Run only in a test environment with appropriate RAM/CPU bounds, **never in a production service**, and do not set `-Xmx` close to a real workload's live set expecting no OOME.

### Running and comparing two heap sizes

Compile using JDK 17+ supporting the standard APIs used:

```bash
javac --release 17 -encoding UTF-8 ShenandoahDegeneratedLab.java
```

Run A with **64 MiB max heap** and ~40 MiB retained block payload:

```bash
java -Xms32m -Xmx64m -XX:+UseShenandoahGC -DretainSlots=2560 \
     -Xlog:gc*:file=shen-64.log:uptime,level,tags ShenandoahDegeneratedLab
```

Run B with **256 MiB max heap**, keeping all other test parameters identical:

```bash
java -Xms32m -Xmx256m -XX:+UseShenandoahGC -DretainSlots=2560 \
     -Xlog:gc*:file=shen-256.log:uptime,level,tags ShenandoahDegeneratedLab
```

The multi-line commands use **Bash**. In PowerShell, use single-line commands:

```powershell
javac --release 17 -encoding UTF-8 ShenandoahDegeneratedLab.java
java -Xms32m -Xmx64m -XX:+UseShenandoahGC -DretainSlots=2560 "-Xlog:gc*:file=shen-64.log:uptime,level,tags" ShenandoahDegeneratedLab
java -Xms32m -Xmx256m -XX:+UseShenandoahGC -DretainSlots=2560 "-Xlog:gc*:file=shen-256.log:uptime,level,tags" ShenandoahDegeneratedLab
```

Commands assume the runtime **supports Shenandoah**. If the JVM reports `Unrecognized VM option 'UseShenandoahGC'` or `Shenandoah GC is not supported`, use a supported JDK/platform; do not patch Java code with old experimental flags without identifying the true cause.

### Stdout compiled and verified on JDK 24

**Both runs** with `-DretainSlots=2560` printed:

```text
requestedMiB=1500
windowMiB=40
completedBlocks=96000
checksum=12240000
lastBlockSize=16384
shenandoahBean=true
```

`shenandoahBean=true` was observed on **JDK 24 HotSpot with Shenandoah** during the test run. Exact MXBean counts/names may differ across builds; **GC logs** provide more direct evidence of the collector and phases.

### What did the GC log show?

In **one specific trial** on JDK 24:

| Run | Max heap | Completed `Pause Degenerated GC` events in log | Completed `Pause Full` |
| --- | --- | --- | --- |
| A | 64 MiB | **8** | **0** |
| B | 256 MiB | **0** | **0** |

Sample lines observed in Run A:

```text
[0.138s][info][gc] GC(8) Pause Degenerated GC (Outside of Cycle) 43M->41M(61M) 1.055ms
[0.159s][info][gc] GC(11) Pause Degenerated GC (Outside of Cycle) 42M->41M(61M) 1.326ms
```

**These figures come from one checked trial, not expected stdout or an invariant outcome.** On another run, even with identical flags, the JVM may log a different number of Degenerated events or zero. That depends on CPU speed, heap heuristics, JIT warm-up, system load, OS, JDK build, and GC cycle timing. The lab **does not claim 64 MiB always degenerates** or **256 MiB never degenerates**.

Limited yet useful conclusion: in this trial, **lower heap headroom coincided with more STW fallbacks**, consistent with concurrent collection falling behind allocation pressure. For production tuning decisions, perform repeated trials, warm-up, representative traffic, and actual response-latency measurements.

### Why not force Full GC in the lab?

Forcing Full GC/OOME by retaining too many objects inside a tiny heap **is unnecessary to understand Degenerated GC**; it easily turns the lesson into a failing-process test. Instead, the lab retains ~40 MiB payload in a 64 MiB heap so fallbacks can be observed on some runs while still completing normally. In another environment, **OOME can still happen** if memory pressure exceeds collector capacity, which is why isolated test environments and dedicated logs are essential.

## 8. Timeline-based diagnostic practice

An incident with rising p99 should follow an evidence chain:

**Step 1 — Identify collector and JDK.** Check `java -version`, JVM startup args, and `Using Shenandoah` in the GC log. On Java 15, verify whether the JDK build actually includes Shenandoah. On JDK 25+ with generational mode, verify the active mode rather than imposing an old phase model.

**Step 2 — Confirm events.** Locate **`Pause Degenerated GC`** and **`Pause Full`**, durations, event IDs, and generation/causes if logged. Never rely on `GC Count` alone or grep phase names without filtering out duplicate start/stats lines.

**Step 3 — Correlate with p99.** Align GC event timestamps with request traces/timings. Finding a 100 ms Degenerated pause while requests slowed down is a strong indicator; still check queueing, CPU, and downstream services. **A single timestamp overlap does not prove sole causation.**

**Step 4 — Check resource pressure.** Measure heap used/committed/max, live set, allocation rate, temporary object sizes, CPU throttling, container RSS, and memory limits. If plenty of heap remains free yet Degenerated still happens, investigate causes/heuristics/version and runtime bugs rather than assuming insufficient `Xmx`.

**Step 5 — Analyze trends.** Fallbacks occurring only at startup or rare extreme spikes differ from **frequent fallbacks under steady load**. Distinguish recurring issues from isolated anomalies.

**Step 6 — Change one variable at a time.** Raise heap within budget, reduce allocations, lower concurrency, or raise CPU quota (if possible), then compare **event count/duration, request p95/p99, throughput, and RSS**.

### Metrics suite to monitor

| Group | Metric | Meaning |
| --- | --- | --- |
| GC events | Degenerated/Full events, duration, cause | Are STW fallbacks happening; how long do they take? |
| GC phases | Concurrent mark/evacuation timing, pause timing | Is the collector keeping up with mutators? |
| Heap | Live set, occupancy, free/committed/max, reserve | Is real headroom available? |
| Allocation | MiB/s, spikes, object size histogram | How fast are mutators generating garbage? |
| CPU | Per-process CPU, GC threads, cgroup throttling | Does the collector get enough CPU to run concurrently? |
| Memory | RSS, native/direct memory, thread stacks | Is raising `Xmx` risking a container OOM kill? |
| Application | Request p95/p99/p99.9, queue wait, error rate | How much are STW pauses impacting users? |
| Stability | OOME, restarts, Full GC frequency | Are fallbacks escalating toward harder failures? |

Combine **JFR**, Unified GC logs, profilers, and OS/container metrics for a complete picture. Never leave ultra-verbose logging enabled long-term without evaluating overhead, log volume, and data security requirements.

## 9. How to reduce Degenerated GC in priority order

### 9.1. Provision sufficient heap headroom

With concurrent relocation, the heap needs room for **live set + incoming allocations + GC reserve/space**. Increasing `-Xmx` gives GC a better chance to finish concurrent cycles before space runs out.

However:

- `-Xmx` caps only the **Java heap**, not total process RSS.
- Containers still need RAM for native buffers, metaspace, code cache, thread stacks, and JNI.
- Never push `-Xmx` up to or past the container memory limit to fix a degeneration event.
- If the live set grows endlessly because references are retained, raising heap merely delays pressure.

Example raising `Xmx` in an experiment is **purely an example**, not a recommended universal value:

```bash
java -XX:+UseShenandoahGC -Xms256m -Xmx1g -jar service.jar
```

### 9.2. Reduce allocation rate and bursts

Profile to locate object allocations on hot paths:

- Cut redundant array copies and intermediate string/JSON allocations.
- Avoid unbounded queues; apply backpressure during traffic spikes.
- Cap concurrency when each request holds large temporary object graphs.
- Use streaming/batching instead of holding entire large datasets in memory.
- Consider controlled buffer reuse without introducing data races or excessive retention.

**Do not blindly move objects to direct/native memory** to “spare GC”: that shifts pressure to RSS/off-heap, risking container OOM kills despite clean GC logs.

### 9.3. Control live set and memory retention

Find objects still reachable that business logic no longer needs:

- Caches lacking TTLs/size bounds.
- `Map`/`List` structures growing indefinitely without cleanup.
- `ThreadLocal`s or listeners outliving requests.
- Queues whose consumers fall behind.
- Per-request data accidentally retained in singletons.

Heap dumps and retained-path analysis reveal **GC roots** holding objects. GC will not “clean up leaks” while application logic still holds references.

### 9.4. Guarantee CPU for concurrent collection

In containers, raising heap alone may fail if GC gets too little CPU time. Check:

- CPU quotas and cgroup throttling duration.
- Length of concurrent marking/evacuation phases.
- Application thread count and context switching.
- Node contention or autoscaling packing too many CPU-hungry pods together.

Adding CPU, lowering mutator concurrency, or trimming allocations can help the collector finish earlier and reduce fallbacks. Adjusting `-XX:ConcGCThreads` or `-XX:ParallelGCThreads` is **advanced tuning** with trade-offs: more GC threads can steal CPU from request handlers. **Do not copy a magic number from an old blog post onto every machine.**

### 9.5. Review mode/heuristic choices per JDK

Different Shenandoah versions expose different heuristics and modes, and **option names/behaviors vary by JDK version and vendor**. On JDK 25 supporting Generational Shenandoah, you can test:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational \
     -Xmx1g -jar service.jar
```

This is an **option for JDK 25+ supporting that mode**, not a command for Java 15 or JDK 17. Do not assume generational mode is available if a vendor omitted Shenandoah. Before switching modes in production, benchmark realistically and inspect logs/metrics; a new mode does not automatically eliminate all fallbacks.

Avoid disabling **Degenerated GC** just to make the log line disappear: fallback exists to let the collector recover. Disabling or misconfiguring it can push the system straight into Full GC or OOME under pressure. Internal/experimental JVM test flags are not regular application tuning knobs.

## 10. Java 15, JDK 24, and JDK 25+: milestones to distinguish

| Version | Shenandoah-related status | What to keep in mind |
| --- | --- | --- |
| **Java 15 — JEP 379** | Shenandoah became a production feature in OpenJDK 15 | Runs if build/platform supports it; primarily non-generational model |
| **JDK 24 — JEP 404** | Generational Shenandoah entered experimental builds under JEP 404 | Experimental usage must follow exact flags/version and support limits |
| **JDK 25 — JEP 521** | Generational Shenandoah became a production feature | Includes generational mode; young/old layout and fallback paths can differ |
| Modern JDKs | Runtime and collector keep evolving | Check actual running version; do not copy JDK 15 outputs/flags directly onto JDK 25+ |

**Do not confuse Shenandoah milestones with ZGC.** ZGC has separate JEPs/versions; fallback terminology, event names, and flags differ. A ZGC `Allocation Stall` line is not the same event as Shenandoah's `Pause Degenerated GC`.

## 11. Resource shortage signs and easy-to-confuse situations

| Symptom | What to investigate | What not to conclude immediately |
| --- | --- | --- |
| Degenerated events rise as QPS rises | Allocation rate and headroom | “Shenandoah is buggy” |
| Frequent Degenerated + Full | Collector cannot make enough progress under pressure | “Adding GC threads will definitely save it” |
| Post-GC live set rises steadily for hours | Retention leak / cache / queue | “Just switch collectors” |
| Heap has room yet concurrent phases stay long | CPU quota/throttling, heuristics, object layout | “Cannot be GC-related” |
| Request p99 high with zero fallbacks | I/O, lock contention, CPU, or normal pauses | “Definitely needs more Xmx” |
| Process dies with no Java stacktrace | Container/OS OOM kill, native memory | “Always a Java heap bug” |
| Log shows `Pause Degenerated GC (Outside of Cycle)` | Fallback entered at a collector state point | “No concurrent GC ran before” |
| Start/stats lines share name with completion log | Multiple lines describing **one event** | “Each line is a separate GC cycle” |

### Do not conflate Degenerated GC with allocation stalls

Some collectors log distinct **allocation stall** events when running low on allocation space. In Shenandoah, an **allocation failure** can trigger **Degenerated GC** or **Full GC**, yet **you must not apply ZGC event filters to read Shenandoah logs**. A Shenandoah fallback is an **STW collection event**; a ZGC allocation stall is a **mutator thread waiting to allocate**. Both can hurt latency, yet they differ in identity and mechanism.

## 12. Operational checklist when seeing Pause Degenerated GC

- [ ] Confirm the collector is **actually Shenandoah** and supported on the running runtime.
- [ ] Record **JDK version, vendor, OS, container limits**, and JVM flags.
- [ ] Count **completion events** of `Pause Degenerated GC` without double-counting start/stats lines.
- [ ] Inspect **degeneration point**, GC ID, and duration from logs, noting version dependence.
- [ ] Check whether `Pause Full` or `OutOfMemoryError` followed the fallback.
- [ ] Align event timestamps with **request p95/p99 and queue latency**.
- [ ] Measure heap live set, occupancy, available headroom, and allocation rate.
- [ ] Inspect long-lived objects, caches/queues, and humongous allocations if any.
- [ ] Measure CPU quota, throttling, and concurrent collector duration.
- [ ] Compare `-Xmx` against **RSS/container memory limit**, leaving native headroom.
- [ ] Optimize allocations/retention before touching hard-to-control heuristics.
- [ ] Change **one parameter at a time**, A/B benchmark, and keep rollback ready.
- [ ] If generational Shenandoah is needed, use **supporting JDK 25+**, not copying flags to Java 15/17.
- [ ] Never claim “zero pauses” simply because a low-latency collector is enabled.
- [ ] Never run the lesson's stress lab in production.

## 13. Common misconceptions

| Misconception | Correct conclusion |
| --- | --- |
| Shenandoah always collects concurrently so STW never happens | **False:** normal sync pauses and STW Degenerated/Full fallbacks exist |
| Degenerated GC is the same as a normal concurrent cycle | No: it is a **fallback path** when concurrent progress stalls |
| Degenerated GC must always lead to Full GC | **False:** it can complete successfully and resume the application |
| Full GC always comes from a failed Degenerated GC | **False:** Full can be triggered directly per triggers/heuristics |
| Seeing one Degenerated event proves a memory leak | **False:** traffic spikes and scarce headroom/CPU can trigger it |
| All Pause Degenerated GCs take exactly 100 ms | No fixed duration; depends on degeneration point and workload |
| Three lines saying Pause Degenerated means 3 fallbacks | One event can emit start, completion, and stats lines |
| Setting `-Xmx` equal to live set suffices for concurrent GC | **Headroom** is required for allocations and evacuation/GC progress |
| Raising GC thread count always lowers latency | Can heighten CPU contention with mutators |
| Switching GC cleans up still-reachable objects | GC cannot reclaim objects still referenced by code |
| Every JDK supports `-XX:+UseShenandoahGC` | Support depends on build/vendor/platform |
| `ShenandoahGCMode=generational` existed since Java 15 | No: generational Shenandoah arrived later, productized in JDK 25 |
| The 64 MiB lab run always hits 8 Degenerated events | The count is **non-deterministic** and specific to one run |
| Looking at pause length alone reveals request p99 | Event timing, queueing, tracing, and system metrics are needed |

## 14. Exercises and answers

**Question 1.** Why can a collector advertised as low-pause concurrent still produce `Pause Degenerated GC`?

**Question 2.** A log shows `Pause Degenerated GC (Outside of Cycle) 43M->41M(61M) 1.055ms`. What does `1.055ms` mean? Can you conclude request p99 is 1.055 ms?

**Question 3.** An application has a 1.9 GiB live set, `-Xmx2g`, and a very high allocation rate. Why is there still a fallback risk?

**Question 4.** Should every log line containing `Pause Degenerated GC` be counted as a separate event?

**Question 5.** Run A with 64 MiB heap had Degenerated GC while Run B with 256 MiB had none in the same lab. What is a valid conclusion vs an overstatement?

**Question 6.** A system regularly exhibits both `Pause Degenerated GC` and `Pause Full`. What should be investigated?

**Question 7.** CPU quota is only 1 core while the app has many worker threads and long concurrent GC phases. Is raising `ConcGCThreads` to 16 always right?

**Question 8.** A cache holds millions of unused yet still-reachable objects. Will Shenandoah reclaim them just because Degenerated GC occurred?

**Question 9.** A team uses JDK 17 and copies `-XX:ShenandoahGCMode=generational` from a JDK 25 guide. Is that valid?

**Question 10.** Why avoid forcing Full GC/OOME to demonstrate Degenerated GC in a service environment?

**Answers:**

1. Because the collector can still fall behind allocation pressure or encounter conditions blocking concurrent progress, causing the runtime to switch to an STW fallback.
2. That is the logged **GC event duration**; it is neither total request latency nor p99. Correlate timestamps with request metrics.
3. Very little headroom remains for the app to allocate while GC marks/evacuates; allocation bursts can exhaust free space.
4. No. One event can span `gc,start`, `gc` completion, and `gc,stats` lines; filter carefully.
5. Valid: **headroom correlated with fallback count in that trial**. Overstatement: “64 MiB always gets 8 fallbacks” or “256 MiB guarantees zero degeneration.”
6. Inspect live set, allocation rate, heap headroom, evacuation reserves, CPU throttling, object retention, GC cause, and JVM version.
7. No. With limited total CPU, more GC threads can increase contention and cut throughput; measure CPU, GC progress, and app latency.
8. No. GC reclaims only **unreachable** objects, whether during normal, Degenerated, or Full cycles.
9. No. Generational mode became production in JDK 25; use a supported version/distribution and matching flags.
10. It can make the JVM unresponsive, cause business errors, or force restarts; the lab only needs to demonstrate the fallback path and explain memory pressure.

## Still-applicable references

- [OpenJDK — JEP 379: Shenandoah (Production)](https://openjdk.org/jeps/379): Shenandoah became a production feature in Java 15.
- [OpenJDK Wiki — Shenandoah GC](https://wiki.openjdk.org/display/shenandoah/Main): concurrency, Degenerated/Full GC, causes, and tuning principles.
- [OpenJDK — JEP 404: Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): development of generational mode prior to production.
- [OpenJDK — JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521): generational mode promoted to production in JDK 25.
- [Red Hat — OpenJDK 25 release notes, Generational Shenandoah](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_red_hat_build_of_openjdk_25.0.1/openjdk25-features): confirms generational setup on supporting builds.
- [Oracle Java SE 25 — java Command / Unified Logging](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-Xlog`, `-Xms`, `-Xmx`, and HotSpot flag scope.
- [OpenJDK Shenandoah source — DegeneratedGC](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/gc/shenandoah/shenandoahDegeneratedGC.cpp): state machine/fallback source in the active development tree; read for the exact revision during production analysis.
- [Oracle Java SE 25 — GarbageCollectorMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): JMX interface for inspecting runtime-published GC counters.