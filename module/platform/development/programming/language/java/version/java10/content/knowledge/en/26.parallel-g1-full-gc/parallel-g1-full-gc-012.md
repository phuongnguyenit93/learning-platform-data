# Prioritize Identifying the Cause of Full GC Before Tuning Parameters (G1, Java 10+)

## 1. Problem to Solve

Seeing a **Pause Full** line in GC logs does not mean the next step must always be increasing **-Xmx**, lowering **-XX:MaxGCPauseMillis**, or raising **-XX:ParallelGCThreads**. These options solve different problems. If Full GC results from **System.gc()** called by the application, adjusting marking thresholds will not necessarily help. If Full GC repeats because the heap holds too many live objects, increasing GC worker count does not turn those objects into garbage.

**Principle:** Confirm the event → gather evidence → form root-cause hypotheses → pick the matching action → re-measure under the same workload. Never jump straight from a single symptom to a bundle of rumored JVM flags.

This lesson belongs to **Parallel G1 Full GC** in **Java 10**. **JEP 307** from Java 10 enabled G1 to execute Full GC with **multiple GC worker threads** to cut worst-case latency. Yet Full GC remains **stop-the-world (STW)**: application threads must stop. Parallel work inside GC does not mean collection runs concurrently with the application.

The material remains applicable on modern HotSpot/JDKs such as **JDK 17, JDK 21, and JDK 25**. Hands-on parts use Java 17+; GC logging uses **Unified GC Logging (-Xlog)**, not recommending legacy GC logging flags that have been replaced.

After studying, you will be able to:
- Identify Full GC and distinguish it from Young/Mixed GC.
- Distinguish **cause** from **symptom**.
- Read event sequences by GC ID and timestamps.
- Formulate hypotheses about evacuation failure, concurrent marking, humongous objects, high live set, explicit GC, or native/container memory.
- Choose the right action: fix code/lifetimes, adjust resource limits, or test a single JVM flag.
- Use a standalone Java 17+ program to practice reading simulated GC logs and recognizing data limits.

## 2. Full GC in the G1 Cycle

G1 divides the Java heap into many **regions**. They can serve as Eden, Survivor, Old, Humongous, or Free. Young GC handles mostly young objects; Mixed GC can additionally process selected old regions. G1 also runs **concurrent marking** to gather information about live objects in Old.

During young/mixed evacuation, live objects are normally **moved to destination regions**; source regions are reclaimed if the process succeeds.

| G1 Event | Primary Work | Is It Full GC? |
| --- | --- | --- |
| Pause Young (Normal) | Collects young collection set | No |
| Pause Young (Concurrent Start) | Young GC, starts marking | No |
| Concurrent Mark Cycle | Identifies live objects in Old | No |
| Pause Remark, Pause Cleanup | Pause stages of marking | No |
| Pause Young (Mixed) | Young and selected old regions | No |
| Pause Full | Whole-heap collection/compaction | **Yes** |

Young and Mixed GCs also have **STW pauses**, so seeing the application pause is not enough to claim Full GC happened. Look specifically for **Pause Full**.

A typical out-of-memory chain:

~~~text
Allocation / promotion spikes
                │
                ▼
Old occupancy rises, Free regions shrink
                │
                ▼
Marking / Mixed GC cannot clean in time
                │
                ▼
Evacuation lacks destination space
                │
                ▼
G1 tries to keep collecting
                │
                ├─ Reclaims enough → continues
                └─ Insufficient → Full GC may occur
                                    │
                                    ├─ Room found → continues
                                    └─ Still short → possible OutOfMemoryError
~~~

This is a **situational model**, not a mandatory state machine in every JDK. G1 can still run Full GC due to explicit requests or other mechanisms without passing through this entire chain.

## 3. First Step: Identify the Real Impact

Before reading GC logs, know why intervention is needed:
- Are users hitting **request timeouts** or rising p99 latency?
- Are batches finishing slower? Are services failing readiness? Are containers restarting?
- Is the issue on a single instance or across multiple instances?
- Did application version, traffic, payloads, batch size, JDK, or container quotas change recently?
- Is the goal reducing **wall-clock pauses**, avoiding OOM, raising throughput, or keeping memory footprint down?

Example minimal incident table:

| Information | Purpose |
| --- | --- |
| JDK vendor/version/build | Distinguish GC heuristics and log formats |
| GC collector and VM flags | Confirm G1 is actually used |
| Heap size and container limit | Assess headroom |
| GC ID, cause, pause duration | Confirm Full GC |
| Heap occupied before/after | Measure reclamation yield |
| Old/Humongous region count | Analyze fragmentation/pressure |
| Allocation/promotion rate | Correlate with data-creation speed |
| Workload, queues, caches | Locate application-side causes |
| p95/p99 latency, CPU, throughput | Measure success of changes |

**Do not optimize Full GC count alone.** A setup with fewer Full GCs yet higher CPU, longer Young GCs, or lower throughput can still make the service worse.

## 4. Gathering Evidence with Unified GC Logging

On HotSpot JDK 17+, example enabling GC logging when launching a JAR:

~~~bash
java -XX:+UseG1GC -Xlog:gc*=info:file=g1.log:time,uptime,level,tags:filecount=5,filesize=20M -jar app.jar
~~~

This is an **illustrative** command. It requires a real JAR and log write permission. Keeping timestamp, uptime, level, and tags helps correlate GC events with application logs. File rotation is configured to keep logs from growing unboundedly.

During deep analysis, you can use:

~~~bash
java -XX:+UseG1GC -Xlog:gc*=debug:file=g1-debug.log:time,uptime,level,tags:filecount=5,filesize=20M -jar app.jar
~~~

**Do not enable wide debug/trace logging in primary benchmarks**: logging adds CPU/I/O overhead and can skew measurements. These flags belong to **HotSpot** and are not guaranteed identical across all Java SE JVMs.

If suitable **jcmd** and permissions exist, commands for inspecting a live process:

~~~text
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
~~~

Replace **<pid>** with the real PID. These commands depend on access rights/attach policy and can incur overhead. They do not replace time-series GC logs; **GC.heap_info** is only a point-in-time snapshot.

Heavy commands like **GC.heap_dump** or **GC.class_histogram** can trigger safepoints/GCs, consume substantial CPU/disk, or hold sensitive data. Run them only when authorized, after assessing impact, and protect the resulting artifacts properly.

Alongside GC logs, gather:
- Request/batch volume, queue length, cache size;
- Allocation rate and retained objects if appropriate profiling is available;
- CPU throttling/container memory limits;
- OutOfMemoryError exceptions and container OOM events;
- p95/p99 latency and throughput.

## 5. Confirming Pause Full and Reading Its Meaning Accurately

A **simulated GC log format** example:

~~~text
[12.345s][info][gc] GC(72) Pause Full (G1 Compaction Pause) 980M->945M(1024M) 430.0ms
~~~

Explanation:
- **GC(72):** ID linking detailed lines of the same event.
- **Pause Full:** actual Full GC event.
- **G1 Compaction Pause:** work type, not yet the root cause.
- **980M->945M(1024M):** heap used before/after, current capacity.
- **430.0ms:** pause duration.

From the example, GC reclaimed ~**35 MiB**, yet post-collection heap stayed nearly full. This points to **high live set/retention**; it is not enough proof to automatically conclude a memory leak.

Key patterns:

| Log Pattern | What You Can Know | What You Cannot Conclude Yet |
| --- | --- | --- |
| **Pause Full** | Full GC occurred | All Full GCs come from heap exhaustion |
| **Pause Young (Mixed)** | Mixed GC | This is Full GC |
| **Pause Remark** | A marking pause | This is Full GC |
| **To-space exhausted** | Evacuation had destination-space trouble on some JDKs | Full GC happened right afterward |
| **Evacuation Failure: Allocation** | Evacuation lacked destination regions | Definitely a memory leak |
| **Evacuation Failure: Pinned** | Pinning blocked relocation | Same root cause as space shortage |
| **G1 Humongous Allocation** | GC activity tied to large objects | This event itself is Full GC |
| **System.gc()** | Explicit request/cause occurred | Heap is definitely nearly full |

**Specifically:** a **Pause Young (Concurrent Start) (G1 Humongous Allocation)** line is a Young GC, not a Full GC.

## 6. Reconstructing a Timeline Instead of Reading One Line

A **hypothetical** sequence example:

~~~text
T-30s  Old regions climb steadily
T-12s  Concurrent marking starts
T-2s   Evacuation Failure: Allocation
T      Pause Full (G1 Compaction Pause)
T+1s   Post-Full heap remains near capacity
~~~

A fitting hypothesis is that live objects/promotions grew faster than G1 could reclaim. Even so, check region counts, GC causes, and workload to verify.

Another sequence:

~~~text
T-10s  Heap still has headroom
T-1s   Agent or admin task sends explicit GC request
T      Pause Full (System.gc())
T+1s   Application continues normally
~~~

Here you should investigate the **caller/agent**, not blindly increase heap or adjust IHOP.

G1 marking can span multiple Young GCs, so inspect a wide enough time window rather than a few lines right next to the event.

## 7. Cause Group A — Evacuation Failure and Lack of To-Space

During a Young/Mixed collection, G1 must copy live objects to Survivor or Old destination regions. If not enough destination regions can be found, **evacuation failure** may occur.

JDK-dependent signals:

~~~text
To-space exhausted
Evacuation Failure: Allocation
~~~

Commonly related factors:
- Few free regions;
- High survival of young objects, high promotion;
- Excessive old occupancy;
- Concurrent marking/mixed collections not cleaning enough;
- Allocation spike or rising live set;
- Humongous regions occupying significant space.

**Do not equate evacuation failure with Full GC:** G1 can continue handling failed regions in later collections. Only a **Pause Full** line confirms Full GC.

Investigation direction:
1. Is old occupancy climbing steadily?
2. Does G1 have enough free regions before evacuation?
3. Is concurrent marking finishing in time?
4. Did batches/traffic spike at the same time?
5. How much does heap drop after Young/Mixed GCs?

**Prioritize the application**: reduce live objects, limit batch size/concurrency, and use bounded queues/caches. If the live set is legitimate and RAM headroom exists, consider raising heap. Flags like **G1ReservePercent** should only be evaluated with mechanism-matching evidence.

## 8. Cause Group B — Concurrent Marking Cannot Keep Up

G1 uses concurrent marking to identify old regions reclaimable during the **space-reclamation phase**. **IHOP** (*Initiating Heap Occupancy Percent*) helps decide when marking begins; modern HotSpot typically uses **adaptive IHOP**.

If allocation/promotion speed jumps abruptly:
- Old occupancy climbs faster than predicted.
- Marking starts or finishes too late.
- Mixed collections have not reclaimed enough.
- Subsequent evacuation lacks destination regions.
- G1 may have to fall back to Full GC.

~~~text
Old/promotion spike
       │
       ▼
Marking does not finish in time
       │
       ▼
Mixed GC has not freed enough regions
       │
       ▼
Allocation/Evacuation pressure
       │
       ▼
Possible Full GC
~~~

**Concurrent Mark Cycle appearing does not mean an incident.** It is routine G1 activity. Check timing and actual reclamation yield.

Remediation order:
1. Check batch sizes, queues, object lifetimes, and caches.
2. Evaluate CPU/concurrent GC thread headroom.
3. Raise heap when the live set is valid and RAM suffices.
4. If evidence shows marking lags behind, examine **-XX:ConcGCThreads** or **-XX:G1ReservePercent**.
5. Avoid turning off adaptive IHOP or setting manual thresholds upfront.

Raising concurrent threads can steal CPU from the application and cut throughput, so benchmark under the same workload.

## 9. Cause Group C — Humongous Objects and Fragmentation

G1 treats objects sized roughly **half a heap region or larger** as **humongous**. They are usually allocated directly in Old and may need **multiple contiguous regions**.

Illustrative diagram:

~~~text
[Free][Old][Free][Old][Free][Free][Old][Free]
~~~

Total Free regions look plentiful yet **there are no three contiguous Free regions**. A large allocation needing three regions can fail due to fragmentation.

Signals:

~~~text
Pause Young (Concurrent Start) (G1 Humongous Allocation)
Humongous regions: 16->14
~~~

These are only **log-format examples**, not real measurements. The first line is a Young GC and **is not itself a Full GC**.

Before changing region size:
- Find large objects: **byte[]**, buffers, strings, or giant serialized payloads;
- Check whether they are kept alive too long;
- Inspect oversized caches/batches;
- Check humongous region counts and actual region size.

Application fixes usually involve **streaming, chunking, and bounding payloads/batches/caches**. Flag **-XX:G1HeapRegionSize** can raise the humongous threshold and reduce objects in that class, yet alters granularity and carries trade-offs requiring measurement.

## 10. Cause Group D — High Live Set or Leak

Full GC **cannot reclaim** objects still reachable.

Two **simulated** lines:

~~~text
GC(101) Pause Full (G1 Compaction Pause) 992M->958M(1024M)
GC(105) Pause Full (G1 Compaction Pause) 1008M->990M(1024M)
~~~

Heap dropped by **34 MiB** and **18 MiB** respectively, staying nearly full afterward. This signals high live-object retention.

Possible causes:
- Legitimate live set too big for the heap budget;
- Unbounded caches;
- Queue backlogs;
- Batches holding entire datasets;
- Reference leaks, improper object lifecycles.

Combine **heap dumps**, retained-size analysis, object histograms, and GC roots where appropriate, plus object-count trends over time. **No single occupied percentage proves a leak.**

| Finding | First Action |
| --- | --- |
| Unbounded cache | Bounded cache, TTL, eviction |
| Accumulating queue | Backpressure, limit concurrency |
| Batch holding all objects | Streaming, pagination, chunking |
| Reference leak | Fix lifecycle/reference paths |
| Large legitimate live set | Consider Xmx/capacity or sharding workload |

Raising **-Xmx** can help a legitimate live set, yet for a genuine leak it only postpones running out of heap.

## 11. Cause Group E — Explicit GC and External Requests

The call:

~~~java
System.gc();
~~~

is merely a **request to the JVM to collect**, not a contract guaranteeing an identical Full GC on every JVM. HotSpot/G1 may print **Pause Full (System.gc())** depending on configuration.

Reference flags:

~~~text
-XX:+ExplicitGCInvokesConcurrent
-XX:+DisableExplicitGC
~~~

**ExplicitGCInvokesConcurrent** asks explicit GC to take a suitable concurrent path on G1. **DisableExplicitGC** makes the JVM ignore `System.gc()` calls from the application, **without disabling automatic GC when needed**.

**Do not toggle flags before knowing who calls System.gc().** Callers may be app code, libraries, agents, or admin tools; evaluate side effects before changing behavior. Some G1 periodic GC configurations can also request GC when idle, yet periodic Full GC is not default on all JVMs.

If Full GC only appears during admin tasks while the heap still has headroom, investigate the explicit cause first instead of rushing to tune IHOP or raise heap.

## 12. Cause Group F — Pinning on Newer HotSpot

On JDKs with improved G1 region pinning (JEP 423), you may see:

~~~text
Evacuation Failure: Allocation
Evacuation Failure: Pinned
Evacuation Failure: Allocation/Pinned
~~~

**Allocation** relates to missing destination regions. **Pinned** relates to objects/regions unable to move due to native/JNI interactions at that moment. They are distinct situations.

When seeing Pinned:
1. Investigate native libraries/JNI interactions.
2. Check pinning duration and subsequent recovery.
3. Do not automatically conclude a heap leak or lack of destination space.
4. Read docs for your exact runtime; JDK 17 and newer JDK log formats can differ.

**Evacuation failure is not itself Full GC.** Look for a separate **Pause Full** event.

## 13. Do Not Confuse Container OOM Kill with Java Heap Full GC

A Java process uses many areas outside the Java heap:
- Metaspace;
- Direct/native buffers;
- Thread stacks;
- JIT code cache, GC native metadata;
- JNI and memory-mapped pages.

If a container/OS kills the process for exceeding its memory limit, **Pause Full is not guaranteed to exist**. OutOfMemoryError from **Metaspace** or direct buffers also needs different diagnostics than Java heap pressure.

Distinguishing steps:
- **Pause Full** in GC logs confirms Full GC.
- **OutOfMemoryError: Java heap space** points to heap allocation failure.
- **OutOfMemoryError: Metaspace** points to metadata/classes.
- **Container OOM kill** requires reading events/cgroup memory/OS logs.

Raising Xmx without accounting for native headroom can make containers get killed sooner. Never use Full GC as the sole explanation for every process restart.

## 14. Choose a JVM Flag Only After Evidence Supports It

| Signal | Hypothesis to Verify | Priority Action | Flag to Consider Later |
| --- | --- | --- | --- |
| Pause Full (System.gc()) | Explicit request | Find caller, review policy | ExplicitGCInvokesConcurrent or DisableExplicitGC |
| Evacuation Failure: Allocation | Missing destination regions | Cut live set/batches, review capacity | G1ReservePercent/ConcGCThreads |
| Slow marking, Old growing | Marking falling behind | Cut promotion, check CPU | ConcGCThreads, IHOP with evidence |
| High Humongous regions | Large objects and fragmentation | Streaming/chunking/caching | G1HeapRegionSize |
| Repeated Full GC, high after-GC heap | Live set/retention | Heap dump, fix caches/queues | Xmx if data is legitimate |
| Evacuation Failure: Pinned | Native/JNI pinning | Investigate native interactions | Do not pick Allocation flags |
| Long Young GC yet no Full | Young pause issue | Analyze phases separately | MaxGCPauseMillis if appropriate |
| OOM kill without Full GC | Container/native memory | Check total memory | May need to lower Xmx |

This is an **investigation suggestion matrix**, not sufficient grounds to flip flags. Cases can overlap: a large cache both raises Old occupancy and creates humongous allocations.

### Easily Misunderstood Flags

- **-XX:MaxGCPauseMillis** is a soft goal, not guaranteeing Full GC stays under that mark.
- **-XX:ParallelGCThreads** does not turn live objects into garbage; too many threads can raise overhead.
- **-XX:ConcGCThreads** can help marking when CPU suffices, yet competes with the app for CPU.
- **-XX:G1ReservePercent** relates to region reserve and adaptive IHOP; does not fix leaks.
- **-XX:G1HeapRegionSize** has trade-offs in region granularity.
- **-Xmn**, mechanically fixing young generation can prevent G1 from self-sizing toward the pause target.
- **-Xms = -Xmx** or **AlwaysPreTouch** serve specific memory commitment/page-fault goals; they do not fix a high live set.

Oracle recommends **starting from G1 defaults** and tuning parameters only when evidence warrants.

## 15. Three Decision Scenarios

### Scenario A — Repeated Full GCs with Low Reclamation

**Assumption:** After Full GC, heap stays above 90% capacity repeatedly, and caches grow with traffic.

**Wrong:** keep increasing Xmx.

**Right:** inspect retained objects and check whether caches/queues keep data too long. If there is a leak, fix the lifecycle; if the live set is legitimate and truly needs more RAM, consider raising heap within container budget.

**Verification:** post-GC heap has stable headroom, fewer Full GCs, and improved latency/error rate.

### Scenario B — Full GC Happens Right on Admin Task Schedule

**Assumption:** logs show Pause Full (System.gc()) when heap is not overly full.

**Wrong:** tune G1ReservePercent or ConcGCThreads.

**Right:** find the explicit caller. If unnecessary, remove it. If a valid reason exists, evaluate concurrent explicit GC configuration per runtime and business requirement.

**Verification:** no unexpected Full GCs and the application remains functionally correct.

### Scenario C — Batch Spike Causes Marking to Lag Behind

**Assumption:** a new batch raises promotion rate; evacuation failure hits before marking finishes.

**Wrong:** raise ParallelGCThreads right away.

**Right:** lower batch concurrency or bound queues; check CPU quota/heap headroom. If still insufficient, test exactly one relevant tuning parameter on staging.

**Verification:** marking finishes in time, destination regions suffice, and throughput/p99 latency meet requirements.

## 16. Standalone Java 17+ Example for Practicing Diagnosis

This example uses **fixed simulated logs**. It **does not attempt to cause Full GC or OutOfMemoryError** on the learner's machine, so it is safe and has reproducible stdout. It counts Full events, explicit requests, evacuation warnings, and humongous signals, then flags Full GCs with **after-GC occupancy at or above 90% capacity per the example rule**. The 90% threshold **is not a mandatory G1 trigger for Full GC**.

Create file **G1FullGcDiagnosisDemo.java**:

~~~java
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class G1FullGcDiagnosisDemo {
    private static final Pattern HEAP = Pattern.compile(
            "(\\d+)M->(\\d+)M\\((\\d+)M\\)");

    static void analyze(List<String> lines) {
        int full = 0;
        int explicit = 0;
        int evacuation = 0;
        int humongous = 0;
        int highAfter = 0;

        for (String line : lines) {
            if (line.contains("To-space exhausted")
                    || line.contains("Evacuation Failure: Allocation")) {
                evacuation++;
            }
            if (line.contains("G1 Humongous Allocation")) {
                humongous++;
            }
            if (!line.contains("Pause Full")) {
                continue;
            }

            full++;
            boolean isExplicit = line.contains("System.gc()");
            if (isExplicit) {
                explicit++;
            }

            Matcher matcher = HEAP.matcher(line);
            if (matcher.find()) {
                long before = Long.parseLong(matcher.group(1));
                long after = Long.parseLong(matcher.group(2));
                long capacity = Long.parseLong(matcher.group(3));

                // Only an example threshold for this program!
                if (capacity > 0
                        && (double) after / capacity >= 0.90) {
                    highAfter++;
                }

                System.out.printf(Locale.ROOT,
                        "full #%d: reclaimed=%d MiB; "
                                + "after=%d/%d MiB; explicit=%s%n",
                        full, before - after,
                        after, capacity, isExplicit);
            }
        }

        System.out.println("full events = " + full);
        System.out.println("explicit full events = " + explicit);
        System.out.println("evacuation warning lines = " + evacuation);
        System.out.println("humongous allocation signals = " + humongous);
        System.out.println(
                "high after-full events (example 90%) = " + highAfter);
        System.out.println("warnings alone prove root cause = false");
    }

    public static void main(String[] args) {
        List<String> sample = List.of(
                "GC(20) Pause Young (Normal) "
                        + "(G1 Evacuation Pause) 720M->600M(1024M)",
                "GC(21) Evacuation Failure: Allocation",
                "GC(21) Pause Young (Normal) "
                        + "(G1 Evacuation Pause) 960M->940M(1024M)",
                "GC(22) Pause Full (G1 Compaction Pause) "
                        + "1000M->955M(1024M)",
                "GC(23) Pause Full (System.gc()) "
                        + "610M->530M(1024M)",
                "GC(24) Pause Young (Concurrent Start) "
                        + "(G1 Humongous Allocation) "
                        + "900M->820M(1024M)",
                "GC(25) Pause Full (G1 Compaction Pause) "
                        + "1010M->990M(1024M)"
        );

        analyze(sample);
    }
}
~~~

Compile and run on **JDK 17+**:

~~~bash
javac --release 17 G1FullGcDiagnosisDemo.java
java G1FullGcDiagnosisDemo
~~~

**Exact stdout:**

~~~text
full #1: reclaimed=45 MiB; after=955/1024 MiB; explicit=false
full #2: reclaimed=80 MiB; after=530/1024 MiB; explicit=true
full #3: reclaimed=20 MiB; after=990/1024 MiB; explicit=false
full events = 3
explicit full events = 1
evacuation warning lines = 1
humongous allocation signals = 1
high after-full events (example 90%) = 2
warnings alone prove root cause = false
~~~

**Explanation:**
- There are **3 Pause Full lines**; one has cause System.gc().
- Evacuation warning appears once, **not directly proving Full GC**.
- G1 Humongous Allocation is inside **Pause Young**, not incrementing Full count.
- Full events reclaim **45, 80, 20 MiB** per the simulated numbers.
- Two Full events have high after-GC occupancy under the **example 90% threshold**, not a default HotSpot rule.

**Limitations:** This is a **simulated-line reader for learning**, not a production-ready GC log parser. Real logs can use K/M/G units, multiple lines sharing a GC ID, varied timestamps/decorators, and JDK-dependent syntax. Production tools must **group by event**, normalize units, and assemble timelines; never conclude root cause merely from keyword counting.

## 17. Measuring Change Effectiveness Rigorously

### Formulating a Hypothesis

Example:
- **Evidence:** old occupancy rises during batches, marking fails to finish, Evacuation Failure: Allocation occurs, followed by Pause Full.
- **Hypothesis:** too many live objects simultaneously starve G1 of headroom.
- **Action:** lower batch concurrency or cache retention before tuning.
- **Falsification signal:** after cutting batch pressure, Full GCs still appear on the System.gc() schedule while old occupancy remains normal.

A good hypothesis must be **testable or falsifiable** with data.

### Choosing the Right Metrics

At a minimum, measure:
- Full GC frequency/duration and causes;
- p95/p99 request latency, timeout/error rate;
- Post-GC heap occupied, old occupancy;
- Allocation/promotion rate, humongous regions;
- CPU, CPU throttling, throughput;
- Java/native memory and container limits.

**Cutting Full GC count is not enough** if user errors or CPU increase.

### Fair Control Comparison

Keep identical:
- JDK build, JAR, dependencies, and GC collector;
- Workload, input data, run duration;
- CPU/RAM/container limits;
- Log level with equivalent overhead;
- Enough runs to report medians and variance.

Change only **one variable group matching the hypothesis**. If changing Xmx, record old/new heap budgets and verify memory headroom.

### Safe Testing

Run staging/canary with representative load, watch for regressions, and keep a rollback config ready. **Do not force a heavy Full GC chain in production** just to verify a logger works.

After the change, record:
- Verified initial events;
- Confirmed root cause vs. remaining hypothesis;
- Specific code/config change;
- Before/after metrics and confidence;
- Risks, rollback conditions, and monitoring plan.

## 18. Common Mistakes

**Mistake 1 — Seeing Full GC and immediately raising Xmx.** Wrong when the cause is explicit GC or an unfixed leak.

**Mistake 2 — Calling every STW a Full GC.** Young/Mixed are also STW pauses.

**Mistake 3 — Reading only a single Pause Full line.** The root cause usually lies in the preceding minutes.

**Mistake 4 — Evacuation Failure definitely means a memory leak.** Allocation failure and pinned failure require different investigations.

**Mistake 5 — G1 Humongous Allocation is Full GC.** It can be a Young Concurrent Start.

**Mistake 6 — Java 10 Full GC is parallel so it is no longer STW.** Parallel GC workers do not mean application concurrency.

**Mistake 7 — MaxGCPauseMillis is a hard guarantee.** It is a soft goal, not enforced on every Full GC.

**Mistake 8 — Raising ParallelGCThreads eliminates Full GC.** Does not resolve live set or allocation pressure.

**Mistake 9 — Tuning IHOP without checking the marking timeline.** Completely misguided for explicit GC.

**Mistake 10 — Leaving heavy GC debug logs on during benchmarks.** Adds overhead and skews measurements.

**Mistake 11 — Low Full GC reclamation definitely means a leak.** Could be a legitimately large live set.

**Mistake 12 — Raising Xmx while forgetting container/native RAM.** Can cause OOM kills.

**Mistake 13 — Changing multiple flags at once.** Loses ability to isolate effects.

**Mistake 14 — Taking production heap dumps casually.** Can stall the app and capture sensitive data.

**Mistake 15 — Looking only at Full GC count.** Must monitor user latency, error rate, and throughput.

## 19. Checklist Before Tuning G1

1. Verify HotSpot/JDK build and that the process uses G1.
2. Confirm business impact and measurement baselines.
3. Locate exact **Pause Full** events.
4. Record GC ID, cause, duration, and before/after heap.
5. Inspect events preceding Full GC and the marking timeline.
6. Look for To-space exhausted/Evacuation Failure if present.
7. Distinguish Allocation from Pinned.
8. Check old/humongous regions and free space.
9. Correlate with batches/concurrency/allocation rate.
10. Check whether post-GC heap remains very high across multiple Full GCs.
11. Investigate heap retention/leaks when evidence points there.
12. Rule out System.gc() or administrative requests.
13. Distinguish Java heap OOME from container/native OOM.
14. State **one concrete hypothesis**, verification, and falsification criteria.
15. Prioritize fixing code/workload when that is the cause.
16. Test a single VM flag only after gathering sufficient evidence.
17. Benchmark under the same workload and runtime.
18. Compare p99 latency, throughput, CPU, memory, and Full GC.
19. Roll out via canary and prepare rollback.
20. Save logs/versions/configurations for reproducibility.

## 20. Knowledge Self-Check

**1. Why shouldn't you change flags immediately upon seeing Full GC?**  
Because Full GC can have many causes. Wrong tuning may fail to help and add overhead.

**2. When did parallel G1 Full GC begin?**  
Java 10, JEP 307; multiple GC workers process in parallel, yet it remains stop-the-world.

**3. Does To-space exhausted prove Full GC happened immediately?**  
No. A separate Pause Full event is needed.

**4. Why can slow marking lead to Full GC?**  
Old occupancy rises faster than region identification/reclamation progress, exhausting headroom.

**5. How does humongous allocation relate to fragmentation?**  
Large objects can require multiple contiguous free regions, even when total free regions are not zero.

**6. Does System.gc() always indicate heap shortage?**  
No, it is an explicit request and does not guarantee a fixed GC type.

**7. Does nearly full after-Full heap definitely mean a leak?**  
No. It is evidence of high live set/retention, requiring heap analysis.

**8. Why can raising Xmx cause container OOM kills?**  
Because native/process memory still needs headroom within the total RAM limit.

**9. Is G1 Humongous Allocation a Full GC?**  
Not by itself; it can belong to Pause Young.

**10. Does MaxGCPauseMillis guarantee Full GC duration?**  
No, it is a soft pause-time goal.

**11. When should ConcGCThreads be examined?**  
When marking falls behind, CPU has headroom, and measurements support the hypothesis.

**12. What else should you read besides a single Full GC line?**  
GC IDs, timestamps, old/humongous regions, marking progress, and workload.

**13. If Full GC is caused by System.gc(), what is the first step?**  
Find the caller/agent and the request's purpose, rather than raising heap right away.

**14. Can a parser search only for Allocation Failure across all JDKs?**  
No. Causes and log formats vary; look accurately for Pause Full events with context.

**15. Is a lower Full GC count enough to prove better performance?**  
No. Latency, throughput, CPU, memory, and error rate are needed.

## 21. Final Takeaways

- **Full GC is an event to verify; the root cause must be investigated.**
- **Evacuation failure, marking falling behind, humongous fragmentation, and high live set** are key cause groups, though not the only ones.
- **System.gc()/external GC requests** can trigger Full GC unrelated to heap shortage.
- **JEP 307 from Java 10** made G1 Full GC parallel, yet it remains STW.
- **To-space exhausted** and **G1 Humongous Allocation** do not prove Full GC by themselves.
- **High after-GC occupancy** calls for inspecting retained objects, not jumping to leak conclusions.
- **Unified GC Logging, GC IDs, and workload data** are the foundation for decisions.
- Change **Xmx, G1ReservePercent, ConcGCThreads, G1HeapRegionSize** only with matching hypotheses and metrics.
- Keep controls, test safely, and maintain rollback capability.

**Official documentation, still applicable:**
- [Oracle Java SE 25 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html).
- [Oracle Java SE 25 — G1 Collector: Evacuation Failure, Humongous Objects](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html).
- [Oracle Java SE 17 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/17/gctuning/garbage-first-garbage-collector-tuning.html).
- [Oracle Java SE 21 — JVM Options and Unified Logging](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html).
- [Oracle JDK 10 Release Notes — JEP 307](https://www.oracle.com/java/technologies/javase/10all-relnotes.html).
- [OpenJDK — JEP 307: Parallel Full GC for G1](https://openjdk.org/jeps/307).
- [OpenJDK — JEP 423: Region Pinning for G1](https://openjdk.org/jeps/423).
