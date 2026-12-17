# Distinguishing Parallel, Concurrent, and Stop-the-World Collection

## Lesson objectives

After this lesson, you will be able to:

- Distinguish `parallel`, `concurrent`, and `stop-the-world` (STW) in garbage collection activity.
- Explain why a parallel GC can still pause application threads during collection.
- Distinguish GC worker threads from application threads (mutators) and describe how they run in each mode.
- Recognize that a collector can combine STW, parallel, and concurrent phases within the same cycle.
- Read GC logs to identify pauses, concurrent phases, safepoint synchronization times, and signs of stalling progress.
- Compare the effects of each mode on latency, throughput, CPU, and memory footprint.
- Understand the role of write barriers, remembered sets, and reference-change tracking in concurrent GC.
- Select appropriate metrics and tools to investigate GC pauses or CPU overhead.

## 1. Three concepts describing three different dimensions

When describing a garbage collector as parallel, concurrent, or stop-the-world, we are describing how GC coordinates with threads and when GC runs relative to the application. These are not three mutually exclusive choices.

- **Parallel:** multiple GC worker threads execute collection work at the same time. Parallel describes concurrency within GC's own work.
- **Concurrent:** GC performs work while application threads continue running. Concurrent describes time overlap between GC and the application.
- **Stop-the-world (STW):** relevant application threads are paused so the JVM can perform a phase requiring consistent state. STW describes whether mutators are halted during that phase.

Therefore, a GC phase can be both **parallel** and **STW**: multiple GC workers run in parallel while application threads are paused. Another phase can be both **parallel** and **concurrent**: multiple GC workers run concurrently with application threads. A concurrent phase can also use one or multiple GC workers; concurrent does not automatically imply parallel.

In GC terminology, application threads are sometimes called *mutators* because they allocate objects and mutate references in the heap. GC must coordinate with mutators to determine which objects remain alive and avoid reclaiming objects still used by the application.

## 2. Visualizing two axes: GC workers and application threads

Separate two questions:

1. How many GC workers execute a phase together? One worker is serial; multiple workers can process in parallel.
2. Are application threads allowed to run while that phase occurs? If yes, the phase is concurrent; if paused, the phase is STW.

```mermaid
flowchart TB
    A[A GC phase] --> B{Do application threads keep running?}
    B -->|No| C[Stop-the-world]
    B -->|Yes| D[Concurrent with application]
    C --> E{Number of GC workers?}
    D --> F{Number of GC workers?}
    E -->|One| G[Serial STW]
    E -->|Multiple| H[Parallel STW]
    F -->|One| I[Single-worker concurrent GC]
    F -->|Multiple| J[Parallel concurrent GC]
```

The diagram classifies a single phase along two independent properties. A real collector typically has multiple distinct phases, so you cannot attach one single label to the entire GC lifecycle and assume every phase behaves the same way.

## 3. What does Stop-the-World mean?

### 3.1. Application threads pause at a safe point

Some GC work requires the JVM to determine root references and object graph state accurately. To achieve that state, the JVM asks relevant Java threads to reach a safepoint or a state considered safe. Once all required threads have coordinated, the VM operation can execute the STW phase.

During STW:

- Java application threads do not continue executing regular Java code.
- GC workers, the VM thread, and certain runtime threads may still run to perform JVM work.
- The OS still schedules process threads; STW does not mean the entire process or all OS threads are frozen.
- In-flight requests may experience extended latency because request-handling threads must pause.

An STW pause can be very brief or long depending on the collector, heap size, object count, root set, configuration, and system state.

### 3.2. STW does not mean GC uses only one thread

In a parallel STW phase, application threads are stopped, yet multiple GC workers can simultaneously mark, copy, evacuate, or process regions. For instance, Parallel GC uses multiple workers to execute collection during the application pause.

This reduces the time needed to complete the GC phase on multi-core machines, but does not eliminate the pause. The application resumes only after the STW phase completes and the JVM unpauses the threads.

### 3.3. STW is a measurable duration

GC logs typically record pause events, for example:

```text
[info][gc] GC(12) Pause Young (Normal) (G1 Evacuation Pause) 512M->180M(1024M) 8.4ms
```

This is a format-illustration line, not metrics from a specific application. It indicates a G1 Young evacuation pause, heap size before/after, and pause duration. During this phase, application threads are stopped while GC workers may run in parallel.

Do not look at total GC time over an interval and call all of it STW. A GC cycle may contain several short pauses interspersed with longer concurrent phases that do not stop all application threads.

## 4. Parallel GC: multiple workers collecting together

### 4.1. Parallel describes how GC divides work

In parallel collection, the JVM divides GC work into chunks for multiple worker threads to process simultaneously. For example, workers can traverse different heap regions, mark objects, copy live objects, or process remembered sets.

In a parallel STW phase:

1. The JVM requests application threads to stop at safepoints.
2. GC workers receive work items to process.
3. Multiple workers execute concurrently across different CPU cores.
4. The JVM waits for the workers to finish and ends the VM operation.
5. Application threads resume.

### 4.2. Benefits and costs

Benefits:

- Leverages multiple CPU cores to finish GC phases faster.
- Can increase overall throughput in workloads prioritizing completed work volume.
- Reduces pauses compared to serial collection in some workloads and configurations.

Costs:

- The application is still paused during STW phases.
- GC workers consume CPU; adding more workers does not always reduce pauses linearly.
- Workers may contend for CPU with other processes or hit container CPU limits.
- Work sharing, synchronization, and memory bandwidth can become bottlenecks.

Parallel does not mean every piece of work divides evenly. Some phases can be dominated by the slowest thread, unbalanced work, or sequential steps.

### 4.3. Serial GC and Parallel GC

| Characteristic | Serial GC | Parallel GC |
|---|---|---|
| GC worker count for main phases | Usually one worker | Multiple workers |
| Application threads during collection | STW | STW |
| Common goal | Lower runtime overhead for small heaps/few threads | High throughput by utilizing multiple cores |
| Limitation | Collection phases can lengthen as heap grows | Still pauses; can use substantial CPU during pauses |

The name "Parallel GC" in HotSpot generally refers to the throughput-oriented collector, but conceptually "parallel" applies to any GC phase using multiple workers—it is not a promise that all phases are parallel or concurrent.

## 5. Concurrent GC: collecting while the application keeps running

### 5.1. Concurrent describes overlap

In a concurrent phase, GC workers operate while application threads continue executing. For example, GC can mark live objects while the application continues allocating new objects and updating references.

Because mutators continue changing the object graph, GC needs mechanisms to track those modifications so live objects are not missed. Depending on the collector, mechanisms may include write barriers, card marking, remembered sets, snapshot-at-the-beginning, or load barriers.

### 5.2. Concurrent does not mean GC runs for free

GC workers and application threads share and consume resources:

- Competing for CPU cores and CPU time.
- Competing for caches, memory bandwidth, and heap access.
- Write barriers or load barriers add work along application execution paths.
- GC may need extra heap headroom so the application can keep allocating while a collection is still in flight.

Consequently, concurrent GC can eliminate long pauses while increasing CPU overhead or lowering throughput. When CPU is constrained, concurrent phases stretch out and may fail to keep pace with allocation rates.

### 5.3. Concurrent phases can still accompany STW pauses

Concurrent collectors typically still need brief pauses to set up or finalize work:

- Initial mark or root snapshot.
- Remark/final marking to process remaining reference updates.
- Certain relocation/evacuation steps or metadata updates.
- Runtime operations requiring consistent thread state.

Phase names and STW duration vary by collector. Do not assume that because a collector is called concurrent, its entire GC cycle has zero STW pauses.

## 6. Why does concurrent GC need barriers?

### 6.1. The problem when mutators modify the object graph

Suppose GC is marking from object A and has not yet scanned field `A.next`. Meanwhile, an application thread modifies references. If GC does not record the modification, it may mis-mark the object graph and reclaim an object still referenced by the application.

GC needs a protocol to coordinate with mutators so the live object set remains accurate.

### 6.2. Write barriers

A write barrier is logic executed when the application writes a reference, recording changes needed by GC. For example, the collector may mark the card containing the modified field to rescan that area, or save old/new references into a tracking structure.

In generational collectors, a card table/remembered set typically helps GC locate old-generation regions referencing the young generation. In concurrent marking, barriers can help maintain marking invariants as mutators change the graph.

Not all write barriers share the same purpose or algorithm. Details depend on the collector and GC phase.

### 6.3. Snapshot-at-the-beginning and SATB

Some collectors use Snapshot-at-the-Beginning (SATB) for concurrent marking. The idea is to ensure GC marks objects alive in a logical snapshot taken at the start of the mark phase, even if mutators modify references while GC runs.

One form of SATB barrier records the old reference before a field is overwritten, preventing GC from missing objects that the initial snapshot must consider reachable. The collector later processes the recorded references.

SATB is one example of how concurrent collectors preserve correctness; not every collector uses the same algorithm.

## 7. A single GC cycle can combine all three modes

### 7.1. Conceptual example with G1

G1 divides the heap into regions and organizes collection across multiple phases. A cycle may include:

1. **Young evacuation pause:** STW; multiple GC workers can evacuate young regions in parallel.
2. **Concurrent marking:** GC workers run while application threads continue; the collector tracks reference changes via barriers.
3. **Remark/cleanup:** includes steps requiring STW or short processing phases; exact splits depend on version and heap state.
4. **Mixed evacuation pause:** STW; parallel evacuation of selected young and old regions.

Therefore, saying "G1 is a concurrent collector" does not mean all G1 collection events are concurrent. G1's evacuation pauses remain STW.

### 7.2. Different collectors make different trade-offs

| Collector in HotSpot | Typical Coordination | General Goal/Characteristics |
|---|---|---|
| Serial GC | Main collection phases are STW, single/few workers | Simple, suited to some small heaps or low-CPU environments |
| Parallel GC | Main collection phases are STW, multiple parallel GC workers | Prioritizes throughput |
| G1 | Combines STW parallel evacuation with concurrent marking and helper phases | Balances throughput/latency across medium and large heaps |
| ZGC | Many concurrent mark/relocate phases, with brief STW phases | Targets very low pauses using barriers and dedicated relocation mechanics |
| Shenandoah | Many concurrent marking/evacuation/compaction phases, still has some STW phases | Targets low pauses via concurrent relocation/compaction |

This table outlines architectural tendencies, not an exhaustive phase schedule or latency guarantee. Phase names, features, and support status depend on JDK, platform, and configuration. Read the documentation for the specific JDK and collector you run.

### 7.3. Do not equate a collector's name with a single mode

A single collector can:

- Use STW for root processing while marking concurrently.
- Use parallel workers inside an STW pause.
- Use concurrent workers to relocate objects while mutators keep running.
- Use barriers to track changing references.

When reading logs, classify each event/phase rather than looking only at the collector name.

## 8. Stop-the-world pauses and application latency

### 8.1. How do pauses affect requests?

If a request thread is paused for 30 ms mid-processing, that request typically waits at least the duration of the pause before resuming. Frequent pauses can push p95/p99 latency up even if average processing time barely changes.

In real-time or user-interactive services, tail latency can matter more than average throughput. Hence, a high-throughput collector with long pauses may fail to meet the application's latency objectives.

### 8.2. Concurrent GC reduces pauses but can raise total CPU

Concurrent collectors shift part of the work to run while the application executes. Requests are not paused during concurrent work, yet GC workers still consume CPU and memory bandwidth. If the machine is already near CPU saturation, requests may slow down due to resource contention even without long pauses.

### 8.3. Pause time is not the entire cost of GC

To evaluate GC, examine:

- Total time the application is paused.
- Total CPU time consumed by GC workers.
- Application throughput.
- Concurrent cycle duration and ability to keep up with allocations.
- Heap occupancy, live set, and memory headroom.
- Allocation failures, evacuation failures, or Full GCs.

A collector with short pauses whose concurrent cycles drag on and consume heavy CPU may still fail operational requirements.

## 9. Reading GC logs to distinguish modes

### 9.1. Enabling unified GC logging

On JDK 9 and later:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar application.jar
```

This option writes GC and safepoint logs to a file. Granularity and tags can be adjusted to the question at hand; more verbose logging can increase write volume.

### 9.2. Identifying STW pauses

Events shaped like `Pause Young`, `Pause Full`, or `Pause Remark` typically indicate a pause. Read the event name, collector, duration, and details to know exactly which phase ran.

Illustrative example:

```text
[info][gc] GC(21) Pause Young (Normal) (G1 Evacuation Pause) 640M->220M(2048M) 11.2ms
[info][gc] GC(22) Pause Remark 310M->310M(2048M) 3.1ms
```

These are simulated logs illustrating how to read them. Both lines are pause events. In G1, evacuation pauses are typically STW and can use multiple workers; remark is also an application-stopping phase within the marking cycle.

### 9.3. Identifying concurrent phases

Concurrent phases may be logged with lines like `Concurrent Mark`, `Concurrent Rebuild Remembered Sets`, `Concurrent Cleanup`, or equivalent collector/JDK names.

Illustrative example:

```text
[info][gc] GC(20) Concurrent Mark Cycle
[info][gc] GC(20) Concurrent Mark 145.6ms
[info][gc] GC(20) Concurrent Mark Cycle 162.0ms
```

These lines show part of the marking work running concurrently over a longer span than a brief pause. Concurrent phase duration does not mean the application was stopped for that whole span.

Event names and formatting differ across collectors and JDK versions. Do not parse logs with a single fixed regex across all versions without verifying the format.

### 9.4. Reading safepoint logs separately

GC pauses typically involve safepoints, but time to reach a safepoint and VM operation time are two separate components. Unified logging can enable detailed safepoint logs:

```bash
java -Xlog:safepoint*=debug,gc*=info:file=gc-safepoint.log:time,uptime,level,tags -jar application.jar
```

When analyzing long pauses, separate:

- **Time to reach safepoint:** time waiting for required threads to coordinate and reach a safe state.
- **At-safepoint/VM operation time:** time GC or the VM operation takes to execute its work while application threads are stopped.
- **Resume/cleanup:** finishing work and allowing the application to resume.

If time to reach safepoint is large, investigate threads slow to hit polling points, scheduling, native transitions, or JNI critical regions. If VM operation time is large, examine the specific GC phase and which tasks dominate it.

## 10. Abnormal signs in GC logs

| Symptom | Possible Interpretation | Investigation Direction |
|---|---|---|
| Long STW pauses | Collection has many objects/regions to process, slow copying, or heavy root processing | GC phase details, live set, object count, worker utilization |
| Drawn-out concurrent cycles | GC contending for CPU, large heap, or heavy marking/relocation work | CPU, allocation rate, concurrent worker activity, heap headroom |
| Concurrent cycle cannot keep up with allocation | Application allocates objects faster than GC completes | Allocation rate, heap sizing, collector pacing, and cycle duration |
| Frequent short consecutive pauses | High collection frequency or heap region pressure | Pause frequency, allocation rate, young generation/region sizing |
| Full GC | Collector needs whole-heap handling or allocation/evacuation paths no longer suffice | Full GC cause, post-GC heap occupancy, promotion/evacuation failure |
| High CPU during concurrent phases | GC and application competing for CPU | GC worker CPU, container quota, application throughput |
| High safepoint reaching time | One or more threads slow to coordinate to safepoint | Safepoint logs, thread dumps, native calls, and scheduler |

A single isolated log line is usually insufficient to identify root cause. Inspect the preceding/subsequent sequence of events, before/after heap sizes, allocation rate, and workload at that time.

## 11. Observing GC workers and application threads

### 11.1. Thread dumps

Capture a thread dump:

```bash
jcmd <pid> Thread.print -l
```

A thread dump can show GC workers, the VM thread, and application threads depending on the JDK. During STW, application threads may appear in safepoint-related states or runtime stacks; GC workers executing a phase may appear inside GC code.

Thread dumps are only snapshots and do not replace GC logs. To learn which threads consume CPU over an interval, use JFR or an OS profiler.

### 11.2. Java Flight Recorder

JFR can record events related to GC, safepoints, thread CPU, allocations, and execution samples. Start a recording:

```bash
jcmd <pid> JFR.start name=gc-analysis settings=profile duration=60s filename=gc-analysis.jfr
```

Open the recording in Java Mission Control and inspect:

- GC pause events and durations.
- GC phase events if included in the recording.
- Concurrent phase durations.
- CPU load and execution samples of GC and application threads.
- Allocation rate and object allocation samples.
- Safepoint events if recorded.

Event names and fields vary by JDK/settings. JFR helps correlate GC activity with CPU and workload, while GC logs remain a direct source for reading phase sequences and pauses.

### 11.3. OS CPU and container quotas

Concurrent GC can use considerable CPU. On Linux, correlate process/thread CPU with container CPU quotas and throttling. In Kubernetes/containers, a JVM seeing many host CPU cores yet restricted by a quota may not receive the CPU suggested by the processor count.

When concurrent GC fails to keep pace with allocations, do not simply increase GC worker counts. Check CPU quota, CPU throttling, application CPU demand, and memory bandwidth first.

## 12. Comparing trade-offs by operational goal

| Criterion | Serial STW | Parallel STW | Concurrent collector/phase |
|---|---|---|---|
| Application pauses | Present during collection phases | Present during collection phases | Still present in some phases, but concurrent work overlaps with application |
| GC worker CPU | Few workers | Multiple workers during pause | Uses CPU while application runs |
| Throughput | Can drop when heap/collections grow | Typically prioritizes throughput | Can drop due to barriers and CPU contention |
| Tail latency | Can increase with pauses | Depends on pause duration | Usually targets shorter pauses, though not zero pause |
| Memory headroom | Collector-dependent | Collector-dependent | May need extra headroom so GC finishes while application keeps allocating |
| Runtime complexity | Generally simpler | Requires worker coordination | Requires barriers, concurrent phases, and correctness mechanisms |

There is no universally optimal mode. Choose a collector based on:

- Heap size and live set.
- Allocation rate and object lifetimes.
- Actually allocated CPU cores, not merely visible host CPUs.
- Throughput or tail-latency targets.
- Maximum acceptable pause duration.
- Memory headroom and container limits.
- JDK version, platform, and collector support.

## 13. Common misconceptions

| Misconception | Correct Understanding |
|---|---|
| Parallel and concurrent are the same | Parallel means multiple GC workers work together; concurrent means GC overlaps in time with the application |
| Parallel GC does not pause the application | Throughput-oriented Parallel GC typically uses parallel STW phases |
| Concurrent GC has zero pauses | Concurrent collectors may still require brief STW pauses |
| STW means the whole process/all OS threads stop | Primarily relevant application threads stop; VM/GC workers may still run |
| Concurrent is always faster | It can increase CPU overhead, barrier costs, and lower throughput |
| More GC workers always shrink pauses linearly | Sequential bottlenecks, contention, memory bandwidth, and CPU quotas limit scaling |
| G1 is concurrent so every phase is concurrent | G1 has concurrent marking, yet evacuation pauses are still STW |
| Concurrent cycle duration equals pause time | A concurrent cycle can span a long duration while the application continues running |
| Short pauses mean GC causes no overhead | GC can still consume CPU and memory bandwidth outside pauses |
| Looking only at before/after heap is enough | You need to inspect phases, durations, allocations, CPU, and safepoint timings |

## 14. Workflow for analyzing a GC cycle

When latency spikes or GC uses high CPU, follow this order:

1. **Identify collector and JDK:** record runtime version, actual collector, and flags.
2. **Collect representative logs:** enable GC/safepoint logging during a representative workload window.
3. **Separate events:** tag STW pauses, concurrent phases, Full GCs, and resume timestamps.
4. **Measure pauses:** calculate total STW time, pause count, max/p95, and breakdown by event type.
5. **Measure concurrent work:** examine cycle duration, CPU time, allocation rate, and ability to keep up with heap growth.
6. **Inspect phase breakdown:** locate where time goes across root processing, marking, evacuation, cleanup, or relocation.
7. **Correlate with application metrics:** compare latency/throughput against the GC timeline and request rate.
8. **Correlate CPU/memory:** inspect CPU quota, throttling, live set, heap headroom, and native memory.
9. **Form a concrete hypothesis:** pauses from copying objects, concurrent cycle starved of CPU, allocation bursts, or safepoint synchronization?
10. **Test one controlled change:** keep workload and other settings equivalent; re-measure before/after metrics.

Do not switch collectors or grow the heap based on a single anomalous pause. Pinpoint the exact phase and cause before changing configuration.

## 15. Post-lesson self-check

1. Distinguish parallel and concurrent within a GC phase.
2. Why can Parallel GC be both parallel and stop-the-world?
3. Which threads does STW pause? Can GC workers run during that time?
4. Why does concurrent marking need to coordinate with mutators using barriers?
5. How does SATB help concurrent marking maintain correctness?
6. How does G1 combine STW and concurrent phases within a cycle?
7. For what reasons can concurrent GC reduce pauses yet still lower throughput?
8. Distinguish time to reach safepoint from VM operation time.
9. Why cannot concurrent cycle duration simply be added directly to total STW pause time?
10. When GC logs show long concurrent phases, how should you cross-check CPU quotas and allocation rates?

## Key takeaways

Parallel describes multiple GC workers performing work together; concurrent describes GC running with time overlap alongside application threads; stop-the-world describes phases where relevant application threads must pause. The three concepts are independent, and a single collector can combine them in different phases. Parallel GC typically uses multiple workers inside STW pauses; G1 features concurrent marking yet still uses evacuation pauses; ZGC and Shenandoah push much work into concurrent execution yet still retain brief pauses. Concurrent is not free: GC and the application compete for CPU and memory bandwidth, and barriers add work for mutators. When analyzing, separate pause events from concurrent phases, distinguish safepoint reaching time from VM operation time, and cross-reference GC logs, JFR, thread dumps, allocation rates, live set, and CPU quotas before tuning.
