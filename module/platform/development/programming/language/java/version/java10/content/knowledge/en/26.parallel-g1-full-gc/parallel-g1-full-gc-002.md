# Distinguishing Young, Mixed, and Full GC in G1

## 1. Three Common Collection Types in G1

**G1 (Garbage-First Garbage Collector)** is a generational garbage collector of the HotSpot JVM. It divides the Java heap into many **regions**, allowing it to prioritize areas capable of reclaiming memory efficiently without processing the entire heap every time. Three key event groups when reading GC logs:

1. **Young-only collection:** primarily collects regions belonging to the young generation (Eden/Survivor), copies live objects to destination regions, and may promote objects to Old.
2. **Mixed collection:** collects young regions **and a selected set of Old regions**, aiming to reclaim Old memory in multiple small increments.
3. **Full GC:** collects and compacts across the **entire heap**, usually as a fallback path when G1 cannot create free space fast enough or receives a special GC request.

Typical HotSpot log labels:

~~~text
Pause Young (Normal) (G1 Evacuation Pause)
Pause Young (Mixed) (G1 Evacuation Pause)
Pause Full (G1 Compaction Pause)
~~~

**Java 10 focus:** JEP 307, **Parallel Full GC for G1**, was introduced in JDK 10 to make G1's Full GC path **parallel** instead of single-threaded. Parallel here means multiple **GC worker threads** perform the necessary phases together, **not** that application threads continue running during Full GC. Full GC is **still stop-the-world (STW)**.

G1 usually tries to avoid Full GC through Young-only, concurrent marking, and Mixed; there is no guarantee that simply because newer JDKs parallelize Full GC, every pause is short or Full GC cannot happen.

## 2. Region, Eden, Survivor, Old, and Collection Set

In G1, the young and old generations do not have to be two physically contiguous memory ranges. The heap is divided into **regions** of a fixed size within a runtime, yet each region can play different roles.

| Region Type | Typical Contents | Meaning for GC |
| --- | --- | --- |
| Eden | Most newly created objects | Usually a source of short-lived garbage |
| Survivor | Objects surviving one or more Young GCs | Live objects may move onward or be promoted |
| Old | Long-lived or promoted objects | Candidates for partial reclamation in Mixed |
| Humongous | Large objects, usually at least half a region size | Follow special allocation rules, multiple contiguous regions; not copied like ordinary small objects |

G1 selects a **collection set (CSet)** for each evacuation pause. The CSet is the set of source regions G1 intends to process in that collection:

~~~text
Heap composed of multiple regions:
[Eden][Old ][Survivor][Old ][Eden][Old ][Humongous][Old ]

Young-only CSet:
[Eden]     [Survivor]      [Eden]

Mixed CSet:
[Eden][Old candidate][Survivor][Eden][Old candidate]

Full GC:
Whole-heap mark/compact operation, not just a small CSet.
~~~

Looking at the CSet is a **more accurate** way to distinguish than guessing "touching Old means Mixed": Young GC can still **promote** objects to Old, and G1 has optimizations to reclaim some humongous objects early.

### What Is Evacuation?

On the normal Young/Mixed path, G1 moves live objects out of source regions:

1. Identify reachable objects via roots/references.
2. Copy live objects to suitable destination regions (Survivor or Old).
3. Adjust references pointing to moved objects.
4. Free successfully evacuated source regions for future allocations.

Not all objects can always move. Humongous objects are managed specially; cases where regions/objects are pinned or destination regions are insufficient can cause **evacuation failure**.

## 3. Young-Only GC: Collecting the Young Generation

### 3.1. Scope and Purpose

Young-only usually cleans **Eden and Survivor** regions. Many Java objects are short-lived, so frequent young collection lets G1 maintain the heap without touching many Old regions.

A Young-only collection:

- Is a **stop-the-world evacuation pause**, not a fully concurrent collection.
- Typically collects Young regions in the CSet.
- Copies live objects to Survivor or Old depending on age/policy.
- Reclaims young regions upon completion.
- Can cause **Old capacity used to grow** due to promotion.

Do not say Young-only "only collects Eden": Survivor regions are also part of the young generation.

### 3.2. When Does It Occur?

As the application allocates many objects, Eden gradually fills. G1 uses heuristics based on the heap, allocation rate, object age, and pause-time goal to decide timing and workload.

An **illustrative** log, not output that every machine must produce:

~~~text
[0.240s][info][gc] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 70M->15M(256M) 4.200ms
~~~

- `Pause Young (Normal)`: normal young collection type.
- `70M->15M(256M)`: heap used before/after along with heap size per the log.
- `4.200ms`: pause time of the event.
- `GC(0)`: ID to group log lines belonging to the same event.

Do not infer the byte difference is "exact Eden garbage" because heap statistics are affected by copying, promotion, and other reclamation mechanisms.

### 3.3. Normal, Concurrent Start, Prepare Mixed All Contain "Young"

You may encounter:

~~~text
Pause Young (Normal) (G1 Evacuation Pause)
Pause Young (Concurrent Start) (G1 Evacuation Pause)
Pause Young (Prepare Mixed) (G1 Evacuation Pause)
~~~

All three are **Young-only** events with respect to normal Old CSet selection:

- **Normal**: normal young collection pass.
- **Concurrent Start**: a Young GC that simultaneously initiates a **concurrent marking** cycle to prepare for later Old reclamation; the event itself is not Mixed yet.
- **Prepare Mixed**: a transitional Young GC after marking, preparing to enter Mixed collections; do not call it Mixed just because `Mixed` is in the name.

A naive log parser checking `line.contains("Mixed")` will mistakenly lump **Prepare Mixed** into **Mixed**.

### 3.4. Why Can Old Grow After Young-Only?

An object surviving long enough can be **promoted** to Old. Therefore, detailed logs may show `Old regions` increasing after a Young-only. This is not a sign of Mixed; Mixed requires the CSet to include **selected Old regions to evacuate**, not merely promotion into Old.

Young-only must also examine references from Old into Young to preserve live objects. Processing cross-region references **does not mean** Old regions are added to the CSet as in Mixed.

## 4. Mixed GC: Collecting Young Plus Selected Old Regions

### 4.1. Characteristics

A Mixed collection is a G1 evacuation pause whose CSet contains **Young and selected Old regions**. It helps reclaim Old-generation memory incrementally, avoiding piling all Old work into a single Full GC.

Typical log line:

~~~text
[2.680s][info][gc] GC(7) Pause Young (Mixed) (G1 Evacuation Pause) 183M->126M(256M) 7.400ms
~~~

**Common point of confusion:** the label starts with `Pause Young`, but the `(Mixed)` part is the key classification info. Call it **Mixed GC**, not Young-only.

### 4.2. Why Doesn't Mixed Process All of Old?

G1 prioritizes Old regions with a low live-object ratio and good reclamation yield. Using liveness information from the marking cycle, G1 picks candidates by cost prediction:

- Old regions containing many dead objects can free many empty regions.
- Old regions packed almost full of live objects are usually less worthwhile given copy cost.
- Pause-time limits make G1 split Old work across **multiple Mixed collections**.
- G1 may end the Old reclamation phase when remaining candidates are not worth collecting in that cycle.

Therefore **Mixed does not mean compacting all of Old**. A single Mixed collection only reclaims a subset of Old candidates alongside Young regions. Unselected Old regions remain untouched until another phase.

### 4.3. Mixed Usually Follows Concurrent Marking

To select Old candidates, G1 needs information on live objects. It gathers this primarily through a **concurrent marking** cycle, which runs mostly concurrently with the application.

Conceptual diagram:

~~~text
Young-only phase
   |
   +-- Young Normal ...
   |
   +-- Young Concurrent Start
   |       |
   |       +-- Concurrent Mark Cycle
   |       +-- Pause Remark        (STW)
   |       +-- Pause Cleanup       (STW)
   |
   +-- Young Prepare Mixed         (still young-only)
   |
   v
Space-Reclamation phase
   |
   +-- Young Mixed                 (young + selected old)
   +-- Young Mixed
   +-- ... while worthwhile candidates remain
   |
   v
Next Young-only phase
~~~

This is not a fixed-count sequence of events. G1 can run Young Normal during marking, may produce no significant Mixed collections if few suitable Old candidates exist, and specific events depend on the JVM/workload.

### 4.4. Concurrent Mark Cycle Is Neither Mixed Nor Full

- **Concurrent marking:** finds live objects, mostly operating while application threads continue running.
- **Remark/Cleanup:** pauses used to finalize the marking cycle/candidate selection.
- **Mixed:** an evacuation pause with a CSet of Young + some Old.
- **Full:** whole-heap compaction path, STW.

If the log shows `Concurrent Mark Cycle`, do not report "Full GC is running." If the log shows `Pause Remark`, that is also not a Mixed eviction/evacuation.

### 4.5. Why Can Mixed GC Be Slow?

Mixed must process young regions **plus** the live objects in selected Old regions. Copy/scan speed and the volume of cross-region references can make the pause longer than predicted.

Oracle suggests using `-Xlog:gc+ergo+cset=debug` to inspect how much time G1 estimates for Young and Old parts before considering tuning flags such as:

- `-XX:G1MixedGCCountTarget`: target number of mixed collections in a reclamation phase.
- `-XX:G1MixedGCLiveThresholdPercent`: live occupancy condition for candidate Old regions.
- `-XX:G1HeapWastePercent`: acceptable remaining reclaimable waste before ending the phase.

These flags are **not a universal speedup formula**. Spreading work over more batches may reduce individual pauses while increasing pause count; restricting Old candidates may reduce latency while also reducing reclaimed memory.

## 5. Full GC: Whole-Heap Collection and Stopping the Application

### 5.1. Nature

G1 is designed to avoid having to do Full GC frequently. However, when free regions are insufficient or normal paths fail to make progress, the JVM may need **full heap compaction**.

Example log:

~~~text
[8.200s][info][gc] GC(42) Pause Full (G1 Compaction Pause) 250M->219M(256M) 430.000ms
~~~

This is an **illustrative example** for recognizing the string `Pause Full (G1 Compaction Pause)`. Heap/time numbers vary by environment and cannot be treated as standard stdout.

Full GC is commonly associated with:

- Excessive Old memory pressure.
- Concurrent marking failing to finish soon enough for Mixed reclamation.
- Allocation/promotion rate exceeding reclamation rate.
- Lack of destination regions for evacuation that later collections cannot resolve.
- Humongous allocation/fragmentation.
- Collection requests from the application or tools (depending on configuration).

### 5.2. Full GC Differs from Mixed in Scope

Mixed selects a group of Old regions with reclamation benefit and processes them incrementally; Full GC performs mark/sweep/compact at **whole-heap scope**.

Do not explain that every byte is moved. Certain special objects like **humongous objects** have movement restrictions under G1 mechanisms. "Full" describes the **scope of collection/compaction work**, not a promise that every live object changes address.

If most objects remain reachable, Full GC may free very little capacity and the application can still hit `OutOfMemoryError`.

### 5.3. Does Full GC Always Run Immediately After Evacuation Failure?

No. `Evacuation Failure` is a situation where G1 cannot copy some objects to destination regions. It can finish the rest of the pause and let the application keep running; only when space remains insufficient or progress cannot be made afterward may Full GC appear.

To conclude a Full GC occurred, look for an actual **`Pause Full` event**, not just a single precursor sign.

### 5.4. System.gc() Does Not Guarantee a Full GC

`System.gc()` is only a request. HotSpot configuration can:

- Allow the request to be handled via an appropriate GC path.
- Ignore the request with `-XX:+DisableExplicitGC`.
- Perform a form of concurrent GC with `-XX:+ExplicitGCInvokesConcurrent`.

Do not force `System.gc()` in a test and claim a Full GC definitely happened. A demo may simply observe what G1 decides, without forcing the JVM to emit events by intentionally causing `OutOfMemoryError`.

## 6. What Is New in Java 10: Parallel Full GC for G1 (JEP 307)

### 6.1. Before and After JEP 307

Before this enhancement, G1's Full GC fallback path used a **single-threaded** mark-sweep-compact algorithm. JEP 307 introduced parallelization of Full GC phases in **Java 10** to reduce worst-case latency.

| Criterion | Old Full GC Before Java 10 | Full GC from Java 10+ |
| --- | --- | --- |
| Scope | Whole heap | Whole heap |
| Execution style | Single-threaded path | **Parallel**, multiple GC workers |
| Do application threads run concurrently? | No, STW | **No, still STW** |
| Purpose | Reclaim and compact when needed | Same, reducing worst-case latency |
| Guarantees no more Full GCs? | No | No |
| Guarantees a max pause? | No | No |

**Parallel** means multiple GC threads work at the same time.

**Concurrent** means GC performs part of its work simultaneously with **mutator/application threads**.

Therefore, parallel Full GC since JDK 10 **does not mean** concurrent Full GC. Saying "JDK 10 removed G1's STW Full GC" is false.

### 6.2. Flags Controlling Worker Count

~~~text
-XX:ParallelGCThreads=<number>
-XX:ConcGCThreads=<number>
~~~

- `ParallelGCThreads` affects the number of threads used for GC work **in parallel pauses**, including Young/Mixed/Full.
- `ConcGCThreads` tunes threads doing **concurrent** work, including marking.
- The JVM has its own heuristics based on CPU and heap; do not blindly set both flags to core count.
- If you only want to improve Full GC, raising `ParallelGCThreads` can affect Young/Mixed too, changing throughput, overhead, and CPU contention.

JEP 307 does not turn an ordinary Java call into a Full GC customization API. The benefit is at the **HotSpot collector implementation** level; no source code changes are needed to enable the parallelized Full GC path.

### 6.3. Why Can Full GC Still Be Very Long?

The parallel path must still:

1. Stop the application.
2. Find live objects across the heap.
3. Perform preparation steps and compaction/reference adjustment.
4. Finish to return execution to application threads.

An overly large heap, large live-data set, limited memory bandwidth, low CPU quota, complex object graphs, or many humongous regions can all make Full GC time-consuming. Some phases have costs that do not split evenly across workers.

**Do not treat JEP 307 as a cure for memory leaks**: reachable objects still survive after Full GC, no matter how many threads assist the JVM.

## 7. Summary Comparison Table

| Attribute | Young-only | Mixed | Full GC |
| --- | --- | --- | --- |
| Main regions in target set | Eden + Survivor | Eden/Survivor + **some Old** | **Whole heap** |
| Reclaims Old via CSet selection | Not like Mixed | Yes, Old candidates | Full heap compaction |
| Can promote objects to Old? | Yes | Yes | Whole-heap collection/compaction, not ordinary Young promotion |
| Requires prior completed concurrent mark? | No | Usually yes to have Old candidates | Not a mandatory prerequisite |
| Stop-the-world? | Yes | Yes | Yes |
| Work inside pause is parallel? | Can be | Can be | **Yes, since Java 10** |
| Typical GC log label | `Pause Young (Normal)` | `Pause Young (Mixed)` | `Pause Full` |
| Frequency/purpose | Frequent | During Old reclamation phase | Fallback/special |
| Is pause goal a hard guarantee? | No | No | No |
| Watch out when reading logs | Concurrent Start/Prepare Mixed are still Young | `(Mixed)` selects additional Old | Full STW is not eliminated by parallelization |

### Subtle Exceptions

- Young-only can **promote** objects to Old or reclaim some humongous regions. That does not make it Mixed.
- Mixed does not process **all** Old regions. It avoids doing too much Old work in a single pause.
- `Pause Young (Prepare Mixed)` is a transitional Young-only; `Pause Young (Mixed)` is actually Mixed.
- `Pause Remark` and `Pause Cleanup` phases support marking and must not be called "Full GC" just because they are STW.
- Do not assume G1 will always have a Mixed collection right after every concurrent marking cycle; there may not be enough worthwhile candidates.

## 8. Reading GC Logs on Modern JDKs

### 8.1. Enabling G1 and Unified Logging

Explicitly select G1 when you want to test consistent behavior for a **collector type**:

~~~bash
java -XX:+UseG1GC -Xms128m -Xmx256m -Xlog:gc=info -cp . G1Workload
~~~

To write detailed logs to a file:

~~~bash
java -XX:+UseG1GC -Xms128m -Xmx256m -Xlog:gc*=info:file=g1.log:uptime,level,tags -cp . G1Workload
~~~

When deep diagnostics are needed, increase the level:

~~~bash
java -XX:+UseG1GC -Xms128m -Xmx256m -Xlog:gc*=debug:file=g1-debug.log:uptime,level,tags -cp . G1Workload
~~~

The heap numbers in these commands are **for demo purposes only**, not default recommendations for real applications. `-Xlog` belongs to **Unified Logging** and remains the modern mechanism. `debug` level can produce huge logs or add overhead; do not leave it on all the time in latency benchmarks.

### 8.2. Labels and Meanings

| String Appearing in Log | Classification |
| --- | --- |
| `Pause Young (Normal)` | Young-only |
| `Pause Young (Concurrent Start)` | Young-only starting a mark cycle |
| `Concurrent Mark Cycle` | Marking process; not a Mixed pause |
| `Pause Remark` | Marking pause, neither Mixed nor Full |
| `Pause Cleanup` | Candidate-check/reclaim pause related to mark |
| `Pause Young (Prepare Mixed)` | Transitional Young-only |
| `Pause Young (Mixed)` | **Mixed**: Young + Old candidates |
| `Pause Full (G1 Compaction Pause)` | **Full**: heap compaction |
| `Evacuation Failure: Allocation` | A copy-difficulty reason, does not self-confirm Full |
| `Evacuation Failure: Pinned` | Pinned object/region per modern JVM capability |

Some logs also append a cause after the pause type such as `G1 Humongous Allocation` or `System.gc()`. That is the **trigger reason**, not a replacement for collection classification.

### 8.3. Reading Heap and Pause Duration

~~~text
[2.600s][info][gc] GC(12) Pause Young (Mixed) (G1 Evacuation Pause) 180M->120M(256M) 7.600ms
~~~

This is a **sample log** for analysis, not fixed stdout:

- `[2.600s]`: log uptime/decoration.
- `GC(12)`: ID of a collection.
- `Pause Young (Mixed)`: Mixed GC.
- `180M->120M(256M)`: heap used before/after and logged heap size.
- `7.600ms`: pause duration.

Do not assert the `60M` difference is Old garbage because Mixed processes Young too and may move many objects. To analyze per-region data, enable `gc+heap` or `gc+ergo+cset` as needed.

## 9. Complete Java 17+ Example for Log Classification

A short program **cannot guarantee** the JVM will produce Young/Mixed/Full in a fixed order: decisions depend on heap, allocation/promotion rate, CPU, and timing.

Therefore, the following main example uses fixed **illustrative GC log lines** to teach classification. It **does not pretend to execute a real Full GC**.

Save file **`G1CollectionTypesDemo.java`**:

~~~java
import java.util.List;

public class G1CollectionTypesDemo {

    enum Kind {
        YOUNG_ONLY,
        MIXED,
        FULL,
        OTHER
    }

    record Sample(String name, String logLine) {}

    static Kind classify(String line) {
        if (line.contains("Pause Full")) {
            return Kind.FULL;
        }

        // Check Mixed before general Pause Young.
        if (line.contains("Pause Young (Mixed)")) {
            return Kind.MIXED;
        }

        // Normal, Concurrent Start, Prepare Mixed are all young.
        if (line.contains("Pause Young (")) {
            return Kind.YOUNG_ONLY;
        }

        return Kind.OTHER;
    }

    public static void main(String[] args) {
        var samples = List.of(
                new Sample(
                        "normal",
                        "GC(1) Pause Young (Normal) (G1 Evacuation Pause)"),
                new Sample(
                        "startMark",
                        "GC(2) Pause Young (Concurrent Start)"
                                + " (G1 Evacuation Pause)"),
                new Sample(
                        "mark",
                        "GC(3) Concurrent Mark Cycle"),
                new Sample(
                        "remark",
                        "GC(3) Pause Remark"),
                new Sample(
                        "prepareMixed",
                        "GC(4) Pause Young (Prepare Mixed)"
                                + " (G1 Evacuation Pause)"),
                new Sample(
                        "mixed",
                        "GC(5) Pause Young (Mixed) (G1 Evacuation Pause)"),
                new Sample(
                        "full",
                        "GC(6) Pause Full (G1 Compaction Pause)")
        );

        for (Sample sample : samples) {
            System.out.println(sample.name() + "="
                    + classify(sample.logLine()));
        }

        long young = samples.stream()
                .filter(s -> classify(s.logLine()) == Kind.YOUNG_ONLY)
                .count();
        long mixed = samples.stream()
                .filter(s -> classify(s.logLine()) == Kind.MIXED)
                .count();
        long full = samples.stream()
                .filter(s -> classify(s.logLine()) == Kind.FULL)
                .count();

        System.out.println("youngOnlyCount=" + young);
        System.out.println("mixedCount=" + mixed);
        System.out.println("fullCount=" + full);
        System.out.println("prepareMixedIsYoung="
                + (classify(samples.get(4).logLine())
                        == Kind.YOUNG_ONLY));
        System.out.println("mixedNotYoungOnly="
                + (classify(samples.get(5).logLine())
                        != Kind.YOUNG_ONLY));
    }
}
~~~

Compile and run on **Java 17+**:

~~~bash
javac --release 17 G1CollectionTypesDemo.java
java G1CollectionTypesDemo
~~~

**Exact stdout:**

~~~text
normal=YOUNG_ONLY
startMark=YOUNG_ONLY
mark=OTHER
remark=OTHER
prepareMixed=YOUNG_ONLY
mixed=MIXED
full=FULL
youngOnlyCount=3
mixedCount=1
fullCount=1
prepareMixedIsYoung=true
mixedNotYoungOnly=true
~~~

### Explanation and Limitations of the Example

1. `Normal`, `Concurrent Start`, and `Prepare Mixed` are all Young-only events.
2. `Concurrent Mark Cycle` and `Pause Remark` belong to marking, so `OTHER`.
3. `Pause Young (Mixed)` must be matched before the general `Pause Young` rule.
4. `Pause Full` is classified as FULL.
5. In the seven-sample set, there are three Young-only, one Mixed, one Full, and two other events.
6. This is a **simple educational classifier**, not a production parser for all HotSpot log formats. Real logs can have decorations, multiple lines with the same `GC(id)`, sub-phases, reason tags, and version differences.

When analyzing real logs, use consistent formats/tags on the target JDK, check the exact event summary, and add tests with real log samples.

## 10. Observing Real G1 Behavior Without Forcing GC Counts

Save file **`G1Workload.java`**:

~~~java
import java.util.ArrayList;
import java.util.List;

public class G1Workload {

    private static volatile int checksum;

    public static void main(String[] args) {
        List<byte[]> retained = new ArrayList<>();

        for (int i = 0; i < 20_000; i++) {
            byte[] block = new byte[4 * 1024];
            block[0] = (byte) i;
            checksum += block[0];

            // Retain a fraction; the remaining arrays soon become garbage.
            if (i % 400 == 0) {
                retained.add(block);
            }
        }

        System.out.println("retained=" + retained.size());
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 G1Workload.java
java -XX:+UseG1GC -Xms128m -Xmx256m -Xlog:gc*=info:file=g1.log:uptime,level,tags G1Workload
~~~

**Exact application stdout:**

~~~text
retained=50
~~~

The file `g1.log` may record several events, but there is **no guarantee** that Mixed or Full will appear in a run like this. GC count, reasons, and pause times depend on heap, timing, GC heuristics, and OS. Thus, not seeing `Pause Full` in this small test does not prove the application cannot hit Full GC in production.

### Do Not Use System.gc() to Prove Mandatory Full GC

Flags like `-XX:+DisableExplicitGC` can make the JVM ignore the call, or `-XX:+ExplicitGCInvokesConcurrent` allows taking a concurrent path rather than the assumed Full GC.

If you want to inspect real Full GCs, analyze **GC logs from real incidents** or a reproducible environment; do not design a unit test around the idea that `System.gc()` always produces a Full GC.

### Lessons from Real Logs

- Check whether `Pause Young (Normal)` occurs frequently.
- When G1 hits the marking threshold, inspect `Pause Young (Concurrent Start)`, `Concurrent Mark Cycle`, `Pause Remark`, and `Pause Cleanup`.
- Afterward, if there are Old candidates worth reclaiming, look for `Pause Young (Mixed)`.
- If `Pause Full (G1 Compaction Pause)` occurs, inspect prior events and live heap occupancy.
- Check `Evacuation Failure`, humongous regions, and old occupancy when GC is under pressure.
- Distinguish application metrics (latency, throughput) from observation overhead caused by enabling logging.

## 11. G1 Tuning: Acting on Symptoms

### 11.1. Start with a Simple Configuration

Oracle recommends generally letting G1 tune many parameters automatically. An example selecting collector, heap, and pause goal:

~~~bash
java -XX:+UseG1GC -Xms512m -Xmx2g -XX:MaxGCPauseMillis=200 -jar app.jar
~~~

The levels `512m`, `2g`, and `200` ms are **illustrative only**, not default recommendations. `MaxGCPauseMillis` is a **soft goal**. G1 tries to meet the goal with high probability, rather than guaranteeing a pause never exceeds the threshold.

Do not rush to fix the Young size with `-Xmn`: doing so can take away G1's ability to balance the Young generation around the pause-time goal.

### 11.2. Young GC Too Frequent or Slow

Check:

- Object allocation rate and opportunities to reduce temporary object creation.
- Survival rate and promotion rate to Old.
- Young generation size and JVM self-tuning capability.
- Object copy/root-scan/remembered-set costs.
- CPU budget, actual heap, container quota.
- Application latency and throughput rather than a single GC event.

Do not conclude a bigger Young generation is always better: event count may drop while each pause gets longer.

### 11.3. Mixed GC Too Long

Check `gc+ergo+cset`: how much time is predicted for Young and Old. If needed, consider `-XX:G1MixedGCCountTarget`, `-XX:G1MixedGCLiveThresholdPercent`, `-XX:G1HeapWastePercent` based on logs.

Spreading Old reclamation across more events can reduce individual pause times while increasing GC count; skipping regions with high live ratios reduces cost but may also reduce reclaimed memory. Benchmark under the same workload and track both latency and reclamation effectiveness.

### 11.4. Full GC Too Frequent

Investigate the **root cause**:

1. Is the heap too small for the **live-data set**?
2. Is a cache/collection holding references beyond need, causing retention or a leak?
3. Did promotion rate or humongous allocation increase?
4. Is concurrent marking failing to finish in time?
5. Is `System.gc()` or an external tool requesting Full GC?
6. Is there CPU/quota imbalance, region fragmentation, or container pressure?
7. After Full GC, does the heap drop a little or a lot?

If Full GC frees very little memory, prioritize analyzing the reference graph, heap dump/JFR/profiler, and object-retaining structures. Increasing heap can temporarily relieve pressure but does not fix a leak by itself.

### 11.5. Why Parallelizing Full GC Alone Is Not Enough

A G1 Full GC since Java 10 can use multiple GC workers, yet application threads **must still stop**. If the live set is large, CPU is scarce, or memory bandwidth is limited, pauses can still be very long.

Changing `ParallelGCThreads` affects parallel work across Young/Mixed/Full. `ConcGCThreads` is a separate group for concurrent work. Without data showing the JVM chose an unsuitable worker count, avoid forcing configuration based solely on logical CPU count.

## 12. Common Misconceptions

| Wrong Claim | Why It Is Wrong | Correction |
| --- | --- | --- |
| Young GC only collects Eden | Young CSet also includes Survivor | Understand Eden + Survivor, and promotion |
| Young-only never touches Old | There is promotion/cross-region refs/humongous reclaim | Distinguish Old CSet from indirect impact |
| Mixed processes all of Old | It only selects some Old candidates | Check collection set and liveness |
| Anything with "Young" is Young-only | `Pause Young (Mixed)` is Mixed | Read the full label |
| `Prepare Mixed` is already Mixed | It is a transitional Young collection | Only `(Mixed)` is Mixed |
| `Concurrent Mark Cycle` = Full GC | Marking is mostly concurrent | Do not conflate marking with full compaction |
| G1 Full GC on JDK 17 is still single-threaded | JEP 307 parallelized it since Java 10 | Full is parallel but STW |
| Parallel Full = no app pause | Parallel differs from concurrent | Understand GC workers vs. mutator threads |
| MaxGCPauseMillis is a hard SLA | G1 only tries to meet a soft target | Measure p95/p99 |
| Evacuation Failure means immediate Full | G1 can continue without Full | Verify actual `Pause Full` |
| Full always frees a lot of heap | Reachable objects cannot be reclaimed | Investigate the live set |
| System.gc always triggers Full | JVM has flags to ignore/route to concurrent | Do not use as a mandatory test |
| Raising GC threads only speeds up Full | Affects multiple pauses and CPU overhead | Measure holistically |
| Mixed always appears after every mark | There may not be enough candidates | Check Cleanup and selection criteria |
| Always raising -Xmn reduces pauses | Fixing Young can cause long pauses | Keep adaptive sizing |
| Minor/Major labels in other collectors match G1 | Event names vary by collector | Identify G1 before parsing |

## 13. Checklist and Self-Check

### Checklist When Investigating GC

1. Confirm the JVM actually uses G1; check JDK build and GC flags.
2. Collect `-Xlog:gc*=info`; enable debug only when needed.
3. Separate Young Normal, Young Concurrent Start, Young Prepare Mixed, Young Mixed, and Pause Full.
4. Do not count Remark, Cleanup, or Concurrent Mark Cycle as Full.
5. Read GC ID, heap used before/after, pause duration, and Old changes.
6. Observe `Evacuation Failure` and humongous regions before Full.
7. Record CPU quota, heap, workload, warm-up duration, and JDK.
8. Measure p95/p99 latency and real throughput rather than one typical log.
9. Benchmark without excessive debug logging.
10. If adjusting GC flags, compare before/after under consistent conditions.

### Self-Assessment Questions

**Q1.** Does Young-only only collect Eden?

**Answer:** No, Survivor is also in the Young CSet; surviving objects can promote to Old.

**Q2.** Is `Pause Young (Mixed)` Young-only?

**Answer:** No. It is a Mixed collection because the CSet contains Young and some Old regions.

**Q3.** Does `Pause Young (Prepare Mixed)` already collect Old candidates?

**Answer:** It is a transitional Young collection, not a normal Mixed evacuation.

**Q4.** Does Mixed process all of Old like Full?

**Answer:** No. It selects some Old candidates, typically split across multiple pauses.

**Q5.** Is concurrent marking a Full GC?

**Answer:** No. It is used to identify live objects and mostly runs concurrently with the application.

**Q6.** What did Java 10 change about G1 Full GC?

**Answer:** JEP 307 parallelized the Full GC path to reduce worst-case pause latency.

**Q7.** Is Full GC after Java 10 still STW?

**Answer:** Yes. Parallelism among GC workers does not mean concurrent with the application.

**Q8.** Does an evacuation failure definitely trigger Full immediately?

**Answer:** No. G1 can finish the current pause and continue; Full occurs when progress cannot be made or due to other causes.

**Q9.** What does a Full GC that frees very little heap indicate?

**Answer:** Possibly a large live-data set or objects retained by references; analyze the root/reference graph.

**Q10.** Why not force `System.gc()` and expect `Pause Full` every time?

**Answer:** The JVM may ignore it or use a concurrent mechanism depending on options.

**Q11.** Does `-XX:ParallelGCThreads` only control Full?

**Answer:** No. It affects parallel GC work in Young/Mixed/Full.

**Q12.** Should you increase `-Xmn` so G1 optimizes pauses?

**Answer:** Not by default; fixing the Young size can hinder G1's self-tuning mechanism.

## 14. Current Official Sources

- [Oracle Java SE 26 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/garbage-first-g1-garbage-collector1.html): young-only phase, space-reclamation phase, Mixed, Full GC, CSet, and evacuation failure.
- [Oracle Java SE 25 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html): guide to reading `Pause Full (G1 Compaction Pause)`, finding Full and mixed pause causes.
- [Oracle Java SE 17 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/17/gctuning/garbage-first-g1-garbage-collector1.html): Young/Mixed/Full classification in Java 17's G1 cycle.
- [Oracle Java SE 17 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/17/gctuning/garbage-first-garbage-collector-tuning.html): configuration/diagnostics on Java 17.
- [OpenJDK JEP 307 — Parallel Full GC for G1](https://openjdk.org/jeps/307): Java 10 change making G1 Full GC run in parallel, still STW.
- [Oracle Java SE 17 — The java Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `-XX:+UseG1GC` and `-Xlog`.
- [OpenJDK JEP 423 — Region Pinning for G1](https://openjdk.org/jeps/423): cases of pinned objects/regions in modern G1.
- [Dev.java — The G1 Garbage Collector](https://dev.java/learn/jvm/tool/garbage-collection/g1gc-overview/): overview and current G1 guide.

**Remember:** **Young-only** processes young regions; **Mixed** processes young regions **plus a subset of Old** after marking info is available; **Full GC** compacts the **entire heap** and is **STW**. Since Java 10, JEP 307 makes G1 Full GC **parallel** but does not turn it concurrent. When diagnosing, read the log label, pause time, CSet scope, and actual memory pressure accurately.