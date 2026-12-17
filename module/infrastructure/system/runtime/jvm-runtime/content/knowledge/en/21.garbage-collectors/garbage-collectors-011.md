# Identifying CMS and Legacy Options in Older Documentation

When reading older Java operations documentation, you may encounter terms such as CMS, Concurrent Mark Sweep, ParNew, `CMSInitiatingOccupancyFraction`, or `UseConcMarkSweepGC`. These terms belong to a generation of HotSpot Garbage Collectors previously used to reduce application pause times in the old generation. They still appear in runbooks, startup scripts, dashboards, and logs of long-lived systems, even though CMS was deprecated and eventually removed from modern JDKs.

CMS stands for **Concurrent Mark Sweep**. It was an old-generation collector that performed most marking and sweeping concurrently with application threads. In common historical generational setups, ParNew handled the young generation while CMS handled the old generation. CMS reduced some long pauses compared to older stop-the-world collectors, yet still had pause phases, consumed concurrent CPU, could suffer concurrent mode failures, and was prone to fragmentation because normal sweep cycles did not compact the entire old generation.

This lesson helps you accurately interpret CMS and legacy options when reading historical documentation. The goal is to understand how a system was configured and operated, recognize which flags apply only to older JDKs, and avoid copying old configurations blindly onto modern runtimes.

This lesson belongs to the **Garbage Collectors** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading and resource management, while practicing how to read GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain failures and optimize runtime behavior.

After this lesson, you will be able to:

- Identify CMS and understand its role in the old generation.
- Explain the historical relationship between CMS and ParNew.
- Describe the main phases of a Concurrent Mark Sweep cycle.
- Distinguish stop-the-world pauses from concurrent phases.
- Explain floating garbage, fragmentation, promotion failure, and concurrent mode failure.
- Read the meaning of common CMS flags in legacy documentation.
- Recognize differences across JDK 8, JDK 9, and JDK 14 regarding CMS.
- Understand why legacy flags may emit warnings or fail recognition on newer JVMs.
- Read legacy GC logs to spot CMS cycles, Full GCs, and pause causes.
- Plan audits of historical configurations and migrations to supported collectors.

## 1. What Is CMS?

CMS was a HotSpot garbage collector whose full name is **Concurrent Mark Sweep**. It was designed to reduce application pause times when collecting the old generation by performing most marking and sweeping work concurrently with application threads.

CMS was typically described as a collector prioritizing response time (low-pause) over maximizing throughput. This was a relative design goal compared to contemporaneous collectors; CMS did not guarantee short pauses in all cases or eliminate stop-the-world pauses.

### Role of CMS in a Generational Heap

In common HotSpot generational configurations of the CMS era:

- The young generation was collected by ParNew.
- The old generation was collected by CMS.
- Objects surviving young collections could be promoted to the old generation.
- CMS ran concurrent cycles when needed to reclaim the old generation.

~~~text
Java Heap
+------------------------------------+
| Young Generation                   |
| Eden | Survivor 0 | Survivor 1     |
|          ParNew                    |
+------------------------------------+
| Old Generation                     |
|          CMS                       |
+------------------------------------+
~~~

This is a conceptual diagram of the historical configuration. Exact heap partitioning, promotion rules, and collector pairing depended on the HotSpot version and flags.

### Why Was CMS Used?

Server applications with large heaps and low-latency requirements sought to avoid long Full GCs. CMS attempted to run marking and sweeping while the application kept running, thereby trimming some long pauses compared to collectors performing old-generation collection strictly stop-the-world.

In exchange, CMS required CPU and spare memory headroom to run concurrently, and it did not compact the old generation during ordinary sweep cycles. These trade-offs made CMS unsuitable for some workloads.

## 2. CMS and ParNew: Two Parts of a Historical Setup

ParNew was a young-generation collector using parallel copying collection for young areas. In typical generational CMS setups, ParNew collected the young generation while CMS collected the old generation.

### Why Was ParNew Needed?

Young collections normally needed to pause application threads briefly to identify live objects in Eden/Survivor and move them. ParNew used multiple GC workers to perform this work in parallel.

CMS handled the old generation via largely concurrent mark and sweep phases. The two collectors served different areas in the generational heap configuration.

### Reading an Old Configuration Snippet

~~~bash
-XX:+UseConcMarkSweepGC
-XX:+UseParNewGC
~~~

In JDK 8 documentation or older HotSpot environments, this usually indicates the system selected CMS for the old generation and ParNew for the young generation.

Do not assume these two flags remain valid on newer JDKs. CMS and its associated options were deprecated and then removed; on modern JDKs, the JVM can fail with unrecognized option errors.

### Do Not Confuse CMS with G1

Both CMS and G1 aimed to cut pauses compared to traditional stop-the-world collectors, yet their designs differ fundamentally:

- CMS was an older-style generational collector handling the old generation via concurrent mark-sweep, commonly paired with ParNew.
- G1 divides the heap into regions and picks collection sets based on collector policy.
- G1 performs evacuation/compaction while collecting regions; CMS suffered fragmentation because ordinary sweeps did not compact regularly.

Do not use CMS flags to configure G1, and do not interpret G1 logs using CMS phase names.

## 3. The Concurrent Mark Sweep Cycle

A classic CMS cycle typically consisted of these main phases:

1. Initial mark.
2. Concurrent mark.
3. Concurrent preclean.
4. Remark.
5. Concurrent sweep.
6. Concurrent reset.

Exact naming and log output varied by JDK version and settings. Some phases could be skipped, repeated, or represented differently in logs.

~~~text
Application running
       |
       v
Initial Mark (STW)
       |
       v
Concurrent Mark
       |
       v
Concurrent Preclean
       |
       v
Remark (STW)
       |
       v
Concurrent Sweep
       |
       v
Concurrent Reset
       |
       v
Application continues; next cycle when needed
~~~

STW stands for stop-the-world: application threads pause so the JVM can execute a phase requiring a consistent state. Concurrent means GC threads work while application threads keep running.

### Initial Mark

Initial mark identified roots and marked objects directly reachable from roots at phase start. This phase was normally stop-the-world, though designed to be shorter than marking the entire old generation.

### Concurrent Mark

GC threads traversed the object graph starting from marked objects. Because application threads kept running, the reference graph could change while marking proceeded.

CMS used reference-change tracking mechanisms (write barriers/card marking) to handle mutations occurring during concurrent mark. Exact implementation depended on the HotSpot version.

### Concurrent Preclean

The preclean phase processed part of the reference mutations occurring during concurrent mark, aiming to shrink the work left for remark. This phase ran concurrently in typical CMS setups.

### Remark

Remark completed marking after application threads continued mutating the object graph during concurrent phases. This was typically a significant stop-the-world pause; it ensured no live objects were missed.

Historical options allowed running remark in parallel across multiple GC threads to reduce pause duration on multi-CPU machines.

### Concurrent Sweep

The collector swept old-generation areas to reclaim dead objects. Most sweeping ran concurrently with the application.

Ordinary CMS sweeps did not compact the entire old generation. Free gaps freed by reclaiming objects could remain scattered throughout the heap.

### Concurrent Reset

Once sweeping finished, CMS reset internal state to prepare for the next cycle.

## 4. Stop-the-World and Concurrent Do Not Mean the Same Thing

The name Concurrent Mark Sweep can mislead readers into thinking the entire cycle never paused the application. In reality, CMS combined stop-the-world phases and concurrent phases.

| Phase | Typical Nature | Purpose |
|---|---|---|
| Initial mark | STW | Marks roots and directly referenced objects |
| Concurrent mark | Concurrent | Traverses the object graph |
| Concurrent preclean | Concurrent | Processes a portion of reference mutations |
| Remark | STW | Completes accurate marking |
| Concurrent sweep | Concurrent | Reclaims areas holding dead objects |
| Concurrent reset | Concurrent | Prepares state for the next cycle |

Actual pause times also depended on heap size, object graph, reference mutation rate, GC thread count, CPU contention, and workload.

### Why Could Remark Be Long?

If the application mutated references rapidly, the volume of dirty cards or work needing processing during remark grew. Heaps with many objects/references or CPU-starved GC threads could also prolong this phase.

### Concurrent Work Still Consumes Resources

During concurrent mark/sweep, application threads and GC threads shared CPU, memory bandwidth, and caches. On CPU-constrained machines or containers, concurrent GC could stretch out and compete with application work.

Thus, CMS reduced certain pauses while potentially lowering overall throughput.

## 5. Floating Garbage

While concurrent mark ran, application threads kept executing. An object already marked live could become unreachable after the collector passed it.

That object might not be reclaimed during the current CMS cycle. It was called **floating garbage**: objects no longer needed yet retained until a subsequent cycle.

Conceptual example:

~~~text
Initial mark / concurrent mark:
Root ---> A ---> B
                 B is marked live

Application updates reference:
Root ---> A
B is no longer reachable

CMS already marked B:
B may remain retained until the next cycle
~~~

Floating garbage is a natural consequence of concurrent collection and not necessarily a memory leak. Once unreferenced, a later cycle can reclaim it.

### Distinguishing Floating Garbage from a Retention Leak

- Floating garbage: an object became unreachable after the collector already marked it in the current cycle; it can be reclaimed in a later cycle.
- Retention leak: an object remains reachable via an unintended reference path, such as a static cache or an unregistered listener.

If heap used fails to drop as expected, inspect heap dumps/paths to GC roots to separate the two cases.

## 6. Fragmentation in CMS

CMS reclaimed objects by sweeping dead regions. Ordinary sweep cycles did not compact the entire old generation. Consequently, the heap could retain substantial total free space broken into many small non-contiguous gaps.

~~~text
Old generation (illustrative)
+----+----+----+----+----+----+----+
|Live|Free|Live|Free|Live|Free|Live|
+----+----+----+----+----+----+----+

Total free space can be large,
yet no single contiguous chunk is large enough for the requested allocation.
~~~

### Why Did Fragmentation Matter?

A large object or promotion required an adequately sized contiguous region. If free space was fractured into small pieces, CMS could run into trouble even when total free bytes appeared sufficient.

This could cause promotion failures or trigger a runtime fallback Full GC/compaction.

### Symptoms to Watch

- Old generation shows abundant free space yet allocations/promotions fail.
- Full GC occurs following CMS cycles.
- Pauses spike sharply when the runtime is forced to compact.
- CMS cycles run more frequently because the heap lacks adequate contiguous free space.

### Do Not Confuse Fragmentation with a Memory Leak

Fragmentation relates to the physical layout of free spaces in the heap. A memory leak relates to unneeded objects remaining reachable. Both issues can coexist yet require distinct investigative steps.

## 7. Concurrent Mode Failure and Promotion Failure

These two conditions are critical indicators when reading legacy CMS logs.

### Concurrent Mode Failure

Concurrent mode failure occurred when CMS failed to finish a concurrent cycle before the old generation ran out of space for new allocations or promotions.

When that happened, the JVM could fall back to a stop-the-world Full GC to recover space. Pauses could be long and cause severe latency spikes.

Common causes:

- High allocation/promotion rates.
- CMS starting cycles too late.
- Concurrent GC starved of CPU.
- Too little headroom in the old generation.
- Fragmentation making available gaps unusable.

### Promotion Failure

Promotion failure occurred when objects surviving young generation needed promotion, yet the old generation lacked suitable contiguous space to receive them.

This condition could trigger fallback handling and Full GC. It could stem from a full old generation, fragmentation, or promotion rates outpacing reclamation.

### Distinguishing the Concepts

| Phenomenon | Meaning |
|---|---|
| Concurrent mode failure | CMS failed to finish its concurrent cycle ahead of allocation demand |
| Promotion failure | Unable to promote surviving objects from young generation into old generation |
| Full GC fallback | Runtime executes a stop-the-world collection path to restore allocation capability |
| Fragmentation | Free space broken into small gaps, impeding allocation/promotion despite total free space remaining |

Exact event names and log formatting varied across HotSpot versions. When investigating, inspect GC cause, heap occupancy, and events immediately preceding Full GC.

## 8. Why Did CMS Have to Start Cycles Early?

Because most CMS work ran concurrently, the collector needed time to finish while the application kept allocating and promoting objects.

If the old generation grew rapidly while CMS was marking/sweeping, the heap could fill up before the cycle finished.

CMS therefore needed an early initiation threshold and adequate headroom.

### `CMSInitiatingOccupancyFraction`

A commonly seen legacy option:

~~~bash
-XX:CMSInitiatingOccupancyFraction=70
~~~

It indicated the old-generation occupancy threshold used to decide when to initiate a CMS cycle in applicable configurations. Exact values and behavior depended on the JDK and accompanying flags.

### `UseCMSInitiatingOccupancyOnly`

~~~bash
-XX:+UseCMSInitiatingOccupancyOnly
~~~

This option told CMS to rely strictly on the configured occupancy fraction rather than an adaptive policy adjusting the threshold at runtime.

Setting `CMSInitiatingOccupancyFraction` without understanding adaptive initiation could result in thresholds behaving differently from what operators expected.

### No Single Threshold Fits Every Application

Too high a threshold risked starting CMS late, raising the chance of concurrent mode failure. Too low a threshold could make CMS run overly often, burning CPU and lowering throughput.

Determine allocation rate, promotion rate, cycle duration, old-gen occupancy, and CPU headroom before adjusting thresholds.

## 9. Common Legacy CMS Options

Older documentation may list many CMS flags. Understand their historical purpose and check whether any flag still exists on your target JDK.

| Legacy Flag | High-Level Meaning in Older HotSpot | Notes |
|---|---|---|
| **`UseConcMarkSweepGC`** | Selects CMS for the old generation | CMS was deprecated and then removed |
| **`UseParNewGC`** | Selects ParNew for the young generation in applicable setups | Tied to legacy generational CMS setups |
| **`CMSInitiatingOccupancyFraction=N`** | Sets occupancy threshold to start a CMS cycle | Requires understanding adaptive initiation |
| **`UseCMSInitiatingOccupancyOnly`** | Uses configured occupancy strictly instead of adaptive policy | CMS-only option |
| **`CMSClassUnloadingEnabled`** | Allows class unloading during CMS cycles per config | Relates to class metadata/class loaders |
| **`CMSParallelRemarkEnabled`** | Uses multiple threads for remark on supported builds | Aimed to reduce remark pauses |
| **`ExplicitGCInvokesConcurrent`** | Requests explicit GC to trigger concurrent CMS path where supported | Not handled identically across all collectors/JDKs |
| **`UseCMSCompactAtFullCollection`** | Controls compaction during CMS-related Full GCs | Tied to legacy CMS behavior |
| **`CMSFullGCsBeforeCompaction=N`** | Controls number of Full GCs before compaction under legacy policy | Not for modern tuning |
| **`ParallelCMSThreads=N`** | Thread count for certain CMS concurrent tasks | Exact name/meaning depended on JDK |

This table is a reference for interpreting historical documents, not a recommended configuration to copy into modern production.

### Grouping Flags by Function

Flags can be grouped as:

- **Collector selection:** `UseConcMarkSweepGC`, `UseParNewGC`.
- **Cycle initiation timing:** `CMSInitiatingOccupancyFraction`, `UseCMSInitiatingOccupancyOnly`.
- **Parallelism and pauses:** `CMSParallelRemarkEnabled`, `ParallelCMSThreads`.
- **Class unloading:** `CMSClassUnloadingEnabled`.
- **Explicit collection:** `ExplicitGCInvokesConcurrent`.
- **Compaction fallback:** `UseCMSCompactAtFullCollection`, `CMSFullGCsBeforeCompaction`.

When encountering an unfamiliar flag, determine the target JDK version before inferring its behavior. A flag's name does not guarantee it still exists or retains the same semantics across versions.

## 10. PermGen Flags in Very Old Documentation

Even older CMS documentation sometimes mentions PermGen, such as:

- `CMSInitiatingPermOccupancyFraction`
- `CMSPermGenSweepingEnabled`
- `CMSClassUnloadingEnabled`

PermGen was the area managing class metadata in older HotSpot JDKs. Starting in JDK 8, PermGen was replaced by Metaspace. Hence, PermGen-related flags signal documentation written for an even older JDK generation.

### Do Not Rename Flags by Guesswork

Metaspace and PermGen are not merely two names for the exact same region with identical behavior. Sizing policies, class metadata allocation, and control flags changed.

If you spot `MaxPermSize`, `PermSize`, or `CMSInitiatingPermOccupancyFraction` in a runbook, identify the JDK the document targeted. Do not carry those settings into JDK 8+ unchecked.

## 11. How Was CMS Deprecated and Removed?

Keeping CMS's support history in mind is essential when reading old docs:

- **JDK 8:** CMS could still be used on HotSpot, commonly paired with ParNew in generational setups.
- **JDK 9:** CMS was deprecated via JEP 291. Users were advised to evaluate replacement collectors.
- **JDK 14:** CMS was removed from HotSpot via JEP 363. Corresponding CMS options stopped working.

### JEP 291 — Deprecate the Concurrent Mark Sweep (CMS) Garbage Collector

JEP 291 marked CMS deprecated in JDK 9. Main reasons included the maintenance burden of a complex collector, scalability limits, and the availability of modern alternatives.

### JEP 363 — Remove the Concurrent Mark Sweep (CMS) Garbage Collector

JEP 363 removed CMS from HotSpot in JDK 14. Afterward, applications launched with legacy CMS flags can fail at startup because the JVM rejects unrecognized options.

### Impact on Operations Documentation

If a runbook states:

~~~bash
java -XX:+UseConcMarkSweepGC -XX:+UseParNewGC -jar app.jar
~~~

you cannot assume this command runs on JDK 14 or newer. Verify the actual JDK, JVM distribution, and passed flags.

Do not simply delete the two flags and declare the system safely migrated. Default collectors, heap sizing, pause behavior, and throughput may change.

## 12. Recognizing Errors When Running CMS Flags on Newer JDKs

Startup symptoms can include:

- JVM reporting an unrecognized VM option.
- JVM exiting before the application starts.
- Startup scripts emitting warnings about deprecated options on intermediate JDKs.
- Container images upgrading JDKs while runbooks retain CMS flags.
- Removed, aliased, or altered flag behaviors.

An error message may look like:

~~~text
Unrecognized VM option 'UseConcMarkSweepGC'
Error: Could not create the Java Virtual Machine.
Error: A fatal exception has occurred. Program will exit.
~~~

Exact output depends on the JVM build and launcher. When troubleshooting, verify:

1. Actual Java executable path.
2. JVM version and vendor.
3. Full command line and environment variables injecting flags.
4. Startup scripts or service wrappers.
5. Target JDK inside containers or VMs.
6. Relevant release notes.

### Runtime Inspection Commands

~~~bash
java -version
java -XX:+PrintFlagsFinal -version
~~~

For a running process:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

Some commands and flag outputs depend on JDK. The goal is observing the live runtime rather than trusting config files alone.

## 13. Reading Legacy CMS GC Logs

Older HotSpot GC logs typically contained distinct events such as:

- ParNew collection.
- CMS initial mark.
- CMS concurrent mark.
- CMS remark.
- CMS concurrent sweep.
- `CMS-concurrent-abortable-preclean`.
- Concurrent mode failure.
- Promotion failed.
- Full GC.

Event names and log formats varied across JDKs, especially between JDK 8's legacy logging and unified logging from JDK 9 onward.

### Illustrative Log Example

~~~text
[GC (CMS Initial Mark) ...]
[CMS-concurrent-mark-start]
[CMS-concurrent-mark: ...]
[GC (CMS Final Remark) ...]
[CMS-concurrent-sweep-start]
[CMS-concurrent-sweep: ...]
~~~

This is a simplified illustration for recognizing phase names; actual formatting varies.

### Interpretation

- **Initial Mark:** CMS begins a cycle and runs a stop-the-world initial mark phase.
- **Concurrent Mark:** GC threads traverse the object graph while the application runs.
- **Final Remark:** completes marking, normally with a pause.
- **Concurrent Sweep:** sweeps dead objects.
- **Concurrent Mode Failure:** CMS fell behind allocation/promotion demand.
- **Promotion Failed:** surviving objects could not be promoted to the old generation as required.
- **Full GC:** inspect cause, duration, and whether compaction ran.

Never read a CMS event line in isolation. Inspect surrounding events, occupancy, promotion rate, concurrent cycle duration, and CPU availability.

## 14. Unified Logging and Limits When Comparing Logs Across JDKs

JDK 8 commonly used logging flags like:

~~~bash
-XX:+PrintGCDetails
-XX:+PrintGCDateStamps
-Xloggc:gc.log
~~~

From JDK 9 onward, HotSpot adopted unified logging. Common syntax:

~~~bash
-Xlog:gc*
~~~

File output configuration example:

~~~bash
-Xlog:gc*:file=gc.log:time,uptime,level,tags
~~~

This applies to JDKs supporting unified logging. Do not pass `-Xlog` syntax to JDK 8.

### Why Can Logs Not Be Compared One-to-One?

- Event names differ.
- Timestamp formats differ.
- Heap region/generation reporting differs.
- Causes and phases are described at different levels of detail.
- Collectors use different heap models.
- Several metrics have no strict one-to-one mapping.

When comparing legacy CMS logs against G1/ZGC/Shenandoah, compare operational questions—pause distribution, allocation rate, live-set size, CPU overhead, and throughput—rather than trying to match phase names one-to-one.

## 15. When Could CMS Trigger a Full GC?

CMS did not eliminate Full GCs. Situations leading to Full GC or fallback included:

- Concurrent mode failure.
- Promotion failure.
- Fragmentation preventing allocations from finding suitable gaps.
- Explicit GC requests handled per configuration.
- Certain class unloading/metadata conditions or heap exhaustion in legacy runtimes.
- Collector fallbacks needed to restore allocation capability.

### Full GC Could Compact

Ordinary CMS sweeps did not compact the old generation. However, fallback Full GCs could use another collection/compaction path depending on HotSpot version and flags.

When reading older documents, do not equate "CMS does not compact" with "the JVM never compacts." Distinguish ordinary concurrent CMS cycles from Full GC fallbacks.

### Operational Signs

- Full GC pauses vastly longer than CMS remark pauses.
- Old-gen occupancy hovering near the threshold.
- Promotion failure or concurrent mode failure preceding Full GC.
- Heap drops after Full GC yet CMS cycles continue running frequently.
- Throughput and tail latency suffer.

## 16. CMS and Replacement Collectors

Following CMS's removal, other collectors address different operational goals.

| Collector | High-Level Characteristics | What to Consider |
|---|---|---|
| Serial GC | Simple, often suits small heaps or light workloads | Pauses and throughput with a single GC thread |
| Parallel GC | Prioritizes throughput via parallel collection and STW pauses | Total GC time and pause lengths |
| G1 GC | Region-based, balances throughput and pause target | Mixed collections, evacuation, humongous allocations |
| ZGC | Low-latency collector with many concurrent phases; capabilities vary by JDK | CPU overhead, heap headroom, version |
| Shenandoah | Concurrent compacting collector targeting low pauses | CPU, memory headroom, and vendor/JDK support |

There is no single best collector for every application. Replacing CMS must account for workload, heap size, allocation rate, live set, latency SLA, CPU quota, and JDK version.

### G1 Is Often Evaluated First

In many modern HotSpot applications, G1 is the default in common server-class setups. It serves as a sensible starting point when migrating off CMS, though migration does not automatically guarantee identical latency or throughput.

Measure on a representative workload and tune for the new collector instead of translating CMS flags into similarly named G1 flags.

### ZGC and Shenandoah

If the primary goal is trimming tail latency on large heaps, evaluate ZGC or Shenandoah when supported by your JDK/vendor. Their architectures differ from CMS and may require extra CPU or memory headroom for concurrent work.

Confirm your exact JDK because capabilities, generational modes, platform support, and flags vary across releases.

## 17. Migrating Off CMS: A Safe Approach

When an application still carries CMS flags, migration should be a controlled change.

### Step 1: Capture Baseline

Collect:

- JDK vendor/version.
- Current collector and flags.
- Initial/max heap.
- Allocation rate.
- Post-GC live set.
- Young/old collection frequency.
- p50/p95/p99/max pauses.
- GC CPU time.
- Throughput and request latency.
- Concurrent mode failures/promotion failures, if any.

### Step 2: Eliminate CMS Assumptions

Search across:

- Startup scripts.
- Dockerfiles and container environments.
- Kubernetes manifests.
- Service managers.
- Deployment pipelines.
- Runbooks and operations documentation.
- Monitoring alerts and log parsers.

Do not search only for `UseConcMarkSweepGC`; other CMS flags often linger alongside it.

### Step 3: Select Candidate Collector

Pick a candidate matching your SLA and workload profile. G1 is a common modern HotSpot baseline; ZGC/Shenandoah can be evaluated when latency targets demand them.

### Step 4: Build New Configuration

Remove removed flags. Add flags for the new collector only when supported by a clear goal and measurement evidence.

### Step 5: Test on a Representative Workload

Cover startup, warm-up, steady state, traffic bursts, batch jobs, cold/hot caches, and peak allocation.

### Step 6: Compare Results

Compare pause distribution, throughput, CPU, memory headroom, allocation failures, and tail latency. Never rely solely on average pause.

### Step 7: Roll Out and Roll Back

Deploy via canary or small groups first. Keep a rollback path to the prior runtime/configuration during validation. If the newer JDK no longer supports CMS, rolling back may require reverting the JDK/image as well, not just changing a flag.

## 18. Misinterpretations of Legacy CMS Documentation

| Statement in Legacy Docs | Accurate Understanding |
|---|---|
| CMS is concurrent so it has no pauses. | Initial mark and remark are STW phases; young GC also pauses. |
| CMS uses only one GC thread. | CMS can use multiple threads in some phases; counts depend on flags/runtime. |
| CMS never runs Full GC. | Concurrent mode failure, promotion failure, or other cases can trigger Full GC. |
| CMS compacts the old generation every cycle. | Ordinary concurrent sweeps do not compact the entire old gen; fragmentation can build up. |
| `CMSInitiatingOccupancyFraction` is always the sole threshold. | Adaptive policies and companion flags can govern initiation timing. |
| `UseParNewGC` is a generic flag for every collector. | It was a historical option tied to legacy CMS/HotSpot young-gen configs. |
| CMS flags work on every JDK. | CMS was deprecated in JDK 9 and removed from HotSpot in JDK 14. |
| Deleting CMS flags completes migration. | You must pick a collector and test heap sizing, pauses, throughput, and new flags. |
| CMS and G1 logs can be compared phase by phase. | Heap models and phases differ; compare via operational metrics. |
| CMS failure always means the heap is too small. | Causes include allocation rate, CPU contention, late initiation, or fragmentation. |
| Full GC after CMS is always an application bug. | Check cause and frequency; sometimes it is a collector fallback, though long pauses still warrant investigation. |
| `CMSClassUnloadingEnabled` is merely a class-loader flag. | It affected class unloading during CMS cycles per config; understand class-loader lifecycles. |

## 19. Workflow for Auditing a Legacy Runbook or Startup Script

When taking over an older Java service, address CMS indicators in order:

1. **Identify the JDK:** check `java -version` and the process's actual executable.
2. **Capture command line:** use `jcmd VM.command_line` or inspect wrappers/container configs.
3. **Identify flags:** look for `UseConcMarkSweepGC`, `UseParNewGC`, and CMS-related options.
4. **Confirm active collector:** check `VM.flags`, `VM.info`, and GC logs.
5. **Read historical logs:** distinguish ParNew, CMS phases, Full GC, and failure events.
6. **Check historical goals:** was the doc optimizing pauses, throughput, or heap bounds?
7. **Compare against current workload:** do heap, allocation, promotion, and CPU still resemble when the config was written?
8. **Check compatibility:** are the flags still supported on the target JDK?
9. **Design replacement config:** pick a modern collector and evidence-backed flags.
10. **Measure and roll out:** compare before/after metrics under a representative workload.

Do not change many flags at once without a baseline. Changing collector and heap sizing together makes it hard to tell what caused differences.

## 20. Self-Check Exercises

### Exercise 1: Identifying a CMS Configuration

A startup script contains:

~~~bash
-XX:+UseConcMarkSweepGC
-XX:+UseParNewGC
-XX:CMSInitiatingOccupancyFraction=70
~~~

**Question:** Which collector handles the young generation and which handles the old generation? Why should this configuration not be copied to a modern JDK?

**Hint:** This is a historical HotSpot generational setup; CMS was removed from HotSpot in JDK 14.

### Exercise 2: Distinguishing CMS Phases

A log shows Initial Mark, Concurrent Mark, Final Remark, and Concurrent Sweep.

**Question:** Which phases are typically stop-the-world? Why must remark finalize marking?

**Hint:** Application threads mutate references during concurrent mark.

### Exercise 3: Concurrent Mode Failure

The old generation nears capacity while CMS is still running concurrent mark. Logs then report concurrent mode failure and Full GC.

**Question:** Why did CMS fall behind? Examine allocation rate, promotion rate, CPU headroom, and cycle initiation.

**Hint:** Concurrent cycles need time and free space to finish.

### Exercise 4: Fragmentation and Promotion Failure

The heap still shows sizable total free space, yet large objects fail to allocate or surviving objects cannot be promoted.

**Question:** How can fragmentation explain this situation? Why can a compacting Full GC occur?

**Hint:** Total free bytes do not guarantee a large enough contiguous region.

### Exercise 5: Reading Historical Flags

Legacy documentation lists `CMSInitiatingOccupancyFraction` and `UseCMSInitiatingOccupancyOnly`.

**Question:** How do these two flags relate? What are the risks of setting the threshold too high or too low?

**Hint:** One flag sets the occupancy fraction, while the other instructs CMS to use that threshold instead of an adaptive policy.

### Exercise 6: JDK 8 to JDK 17

A service upgrades from JDK 8 to JDK 17 while keeping `UseConcMarkSweepGC`.

**Question:** What can happen at startup? Where besides the script's command line should you check for flags?

**Hint:** CMS was removed in HotSpot JDK 14; flags may reside in ENV variables, containers, or service managers.

### Exercise 7: Comparing CMS and G1

A team wants to replace CMS with G1 while keeping all legacy tuning flags intact.

**Question:** Why is that approach unsafe? Outline a baseline and benchmark/rollout plan.

**Hint:** G1 is region-based and uses evacuation policies different from CMS mark-sweep.

## 21. Key Takeaways When Seeing CMS in Legacy Documentation

When encountering CMS in a runbook, answer four questions:

1. **Which JDK did the doc target?** CMS was a historical HotSpot collector; deprecated in JDK 9 and removed from HotSpot in JDK 14.
2. **Which part of the heap is the config describing?** In typical generational setups, ParNew handled the young generation and CMS handled the old generation.
3. **What are the operational risks?** CMS had pauses in initial mark/remark, concurrent CPU overhead, floating garbage, fragmentation, and risks of concurrent mode failure/promotion failure.
4. **What must be verified before migrating?** Active collector, flags, GC logs, allocation/promotion rates, pause distributions, CPU headroom, and current workload.

CMS flags in legacy docs are artifacts of a specific runtime design, not universal tuning recipes. Use them to understand configuration history, diagnose legacy GC log causes, and identify compatible JDKs. When migrating to G1, ZGC, or Shenandoah, build a baseline and benchmark on a realistic workload; do not mechanically translate CMS flags onto a new collector.
