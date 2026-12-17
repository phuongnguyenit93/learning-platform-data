# Reading GC Logs to Monitor Pauses, Frequency, and Reclamation

## 1. What questions do GC logs answer?

The Garbage Collector (GC) reclaims heap memory that the application no longer uses. This activity enables the application to continue allocating objects, but it also consumes CPU and can cause application threads to pause. Looking only at heap usage or only at response times makes it hard for operations teams to know whether GC is the cause of latency.

GC logs record garbage collector events: collection type, trigger cause, start/end timestamps, pause duration, heap state before and after collection, and other processing phases depending on the collector and JVM version.

Within the **RUNTIME_RESOURCE_MANAGEMENT** module, GC logs are part of managing heap and memory budgets alongside off-heap memory, thread stacks, metaspace, direct buffers, and container memory. This lesson focuses on three groups of information to read:

- **Pauses:** how long the application is paused per event and how pause intervals are distributed.
- **Frequency:** how many times GC occurs, the interval between occurrences, and which collection types are repeating.
- **Reclaimed amount:** how much heap used changes before/after collection, and what portion is retained or moved to another region.

GC logs help form hypotheses and pinpoint when deeper investigation is needed. They do not by themselves identify which objects hold memory; to find reference paths, combine them with heap dumps, JFR, or profilers.

## 2. Enabling GC logging by JVM version

### 2.1. Unified logging on JDK 9 and later

From JDK 9 onward, HotSpot uses unified logging. GC and safepoint logs can be enabled with a JVM option:

    -Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags:filecount=5,filesize=20M

Meaning:

| Component | Effect |
|---|---|
| gc* | Logs tags belonging to the GC group, including detailed collection and heap information |
| safepoint | Logs safepoint events that can cause application threads to pause |
| file=... | Writes logs to the specified file |
| time | Adds wall-clock timestamp |
| uptime | Adds JVM uptime |
| level | Displays log level |
| tags | Displays tags for each line |
| filecount=5 | Keeps at most 5 rotating log files |
| filesize=20M | Rotates file when reaching approximately 20 MB |

The log path must exist or be creatable by the JVM under the process permissions. Ensure the user running the JVM has write permissions, sufficient disk space, and an appropriate rotation policy. GC logs can grow quickly when using high detail levels or under workloads generating frequent collections.

If only high-level information is needed, start at the info level. When investigating a specific incident, increase detail selectively and for an appropriate window; do not leave overly verbose logging enabled indefinitely without evaluating overhead and disk usage.

### 2.2. HotSpot on JDK 8

On HotSpot JDK 8, commonly used configuration is:

    -XX:+PrintGCDetails
    -XX:+PrintGCDateStamps
    -Xloggc:/var/log/app/gc.log

Additional options like PrintTenuringDistribution can provide object age details in supporting collectors. Exact syntax and detail level depend on the JDK update and active collector.

Do not mix JDK 9+ unified logging syntax with legacy logging flags without checking the runtime version. When upgrading the JDK, re-verify JVM options and log formats in staging.

### 2.3. Verifying actual configuration

After startup, verify:

- Whether the JVM accepted the logging options.
- Whether the log file is created and continues growing as GC runs.
- Whether logs include timestamps or uptime for correlation with application logs.
- Whether rotation works and does not fill the disk.
- Whether the configuration applies to the exact process/replica being observed.

Do not rely solely on deployment configuration files. Inspect the actual process command line or flags because containers, startup scripts, and environment variables can override settings.

## 3. Structure of a GC log line

A GC log line typically contains fields such as timestamp, log level, tags, event ID, phase name, heap figures, and duration.

Illustrative example in unified logging format:

    [2026-12-04T10:15:30.123+0700][12.345s][info][gc] GC(12) Pause Young (Normal) (G1 Evacuation Pause) 512M->128M(1024M) 18.4ms

Read in order:

| Component | Example | Interpretation |
|---|---|---|
| Timestamp | 2026-12-04T10:15:30.123+0700 | Wall-clock time |
| Uptime | 12.345s | How long the JVM has been running |
| Level/tag | info/gc | Log level and event group |
| Event ID | GC(12) | 12th collection ID in the log |
| Event type | Pause Young | A young collection with a pause |
| Cause/phase | G1 Evacuation Pause | Specific G1 phase/mechanism |
| Heap before/after | 512M->128M | Heap used before and after the event |
| Heap capacity | 1024M | Heap capacity reported on this line |
| Duration | 18.4ms | Duration of the pause event |

This is a composite example to illustrate reading; actual format varies by JDK, collector, log level, and enabled tags. One event can span multiple lines sharing the same GC(n). Group lines by event ID and timestamp to understand a full collection.

### 3.1. Timestamp and uptime

Timestamps help correlate GC with request logs, metrics, deployments, traffic spikes, or alerts. Uptime is helpful when comparing different JVM runs or when the system clock changes.

If logs only show uptime, you need the process start time to convert to real time. If logs have timestamps, check timezones and clock synchronization across nodes before correlating distributed logs.

### 3.2. Event ID

GC(12) is the identifier used to link lines belonging to the same GC event. Do not treat the ID number as the pause count. A collection cycle can comprise multiple phases and multiple pauses; some collectors also have concurrent phases that do not stop the entire application.

### 3.3. Heap before/after

In the example 512M->128M(1024M), reported heap used dropped from 512 MB to 128 MB during the event, out of a reported heap capacity of 1,024 MB. The 384 MB difference is the reduction in the used metric in that example.

Do not interpret 384 MB as total memory the process returned to the operating system. Heap capacity may remain unchanged; objects are moved between regions; and GC does not necessarily reduce committed memory or RSS.

## 4. Identifying event types and pauses

Event names depend on the collector. With G1, logs often show types such as:

- **Pause Young:** young-region collection, typically involving Eden and Survivor.
- **Pause Mixed:** G1 collects young regions along with selected old regions.
- **Pause Full:** full-heap collection with longer pauses in many scenarios; usually requires root-cause investigation.
- **Concurrent Mark Cycle:** concurrent marking cycle, which may contain short pause phases interleaved with phases running concurrently with the application.
- **Remark/Cleanup:** phases within G1's marking cycle; some phases involve stop-the-world pauses.

Other collectors like Parallel GC, ZGC, and Shenandoah have their own phase names, pause models, and reporting styles. Do not apply G1 event-name interpretations across all collectors.

### 4.1. Stop-the-world pauses

During stop-the-world (STW), application threads must pause at a safepoint so the JVM can perform certain tasks. GC pauses are a common cause, but not every safepoint pause is caused by GC.

When a pause occurs, in-flight requests on affected threads cannot progress. If pauses coincide with high load, p95/p99 latency can rise even with unchanged application code.

### 4.2. Concurrent phases

Concurrent phases allow part of GC work to run simultaneously with the application. This does not mean zero cost: GC threads still consume CPU and memory bandwidth and can compete with application threads. A concurrent cycle may also include short pauses at start, remark, or completion.

Therefore, separate:

- STW pause time directly affecting whether application threads can execute.
- Concurrent phase duration that can reduce remaining CPU capacity for the application.
- Total GC cycle duration does not equal total pause time.

With ZGC or Shenandoah, most work runs concurrently and pauses are generally designed to be short. Still, read logs according to the collector and observe CPU overhead, allocation pressure, and latency.

## 5. Tracking pauses: total time, distribution, and peaks

Do not look only at average pauses. A few very long pauses can severely impact users even if most other pauses are short.

Metrics to compute within a time window:

- Number of pauses.
- Total pause time.
- Average pause.
- p50, p95, p99, and maximum pause.
- Interval between pauses.
- Total STW time over total wall-clock time of the window.

For example, in one minute with 30 pauses totaling 600 ms:

    STW pause ratio = 600 ms / 60,000 ms = 1%

This ratio is the wall-clock fraction paused per the log in that window. It does not fully reflect CPU used by GC during concurrent phases, nor is it exact overall throughput if other safepoints or multiple processes exist.

### 5.1. Why p99 matters

Suppose 99% of pauses are under 10 ms, but one pause lasts 300 ms. The average may still look fairly low, yet requests overlapping the long pause can see significant latency spikes. For tail-latency-sensitive systems, inspect p99 and max alongside the timestamps of slow requests.

### 5.2. Correlating pauses with request latency

Use timestamps to match GC events against:

- Request p95/p99 spikes.
- Error or timeout increases.
- Traffic spikes.
- CPU throttling.
- Deployments or heap/collector flag changes.
- Database or dependency latency.

If many requests slow down at the exact timestamp of an STW pause, GC may be part of the cause. If requests are slow without corresponding pauses, continue checking locks, pools, I/O, and scheduling.

### 5.3. Safepoint time is not only GC time

Safepoint logs can record the time from when the JVM requests threads to stop until all threads reach a safepoint, as well as the time spent executing operations at the safepoint. Some non-GC JVM operations also require safepoints.

If total request stall time exceeds reported GC pause time, inspect safepoint logs and other runtime events. Do not attribute all safepoint delays to GC.

## 6. Tracking GC frequency

Frequency must be read by event type and relative to the amount of work the application performs.

### 6.1. Counting events per window

You can count events by type per minute or per 5-minute interval:

| Event type | Count/5 min | What to examine |
|---|---:|---|
| Young GC | 45 | Allocation rate, Eden capacity, pause distribution |
| Mixed GC | 8 | Old-region occupancy and reclamation progress |
| Full GC | 1 | Cause, heap before/after, pause duration, and trigger conditions |

Figures in the table are examples only. Frequent Young GC can be normal behavior if the application creates many short-lived objects and each pause stays within budget. A single Full GC does not automatically prove a memory leak, though its cause and context should be read.

### 6.2. Interval between GCs

If Young GC occurs every 2 seconds, evaluate whether that matches throughput and allocation rate. If intervals shrink under steady load, allocations may be rising, Eden may be shrinking, or GC may not be reclaiming fast enough.

Compute:

    GC frequency = event count in window / window duration

And:

    Average interval = window duration / event count

Averages hide bursts. Inspect the distribution of intervals between events, especially when traffic arrives in waves.

### 6.3. GC frequency must be normalized by load

If request volume doubles, a rise in Young GC count can be reasonable. Also monitor:

- GCs per 1,000 requests.
- Bytes allocated per request.
- Allocation rate per second.
- Total requests or jobs completed in the window.
- Error and timeout rates.

If GC count grows proportionally with request rate while bytes allocated/request stays stable, the application may simply be doing more work. If GC count grows faster than load and allocation/request increases, locate code paths creating more objects.

## 7. Reading reclaimed amount and heap state

### 7.1. Heap used before and after collection

In the line:

    GC(12) Pause Young (Normal) (G1 Evacuation Pause) 512M->128M(1024M) 18.4ms

Used dropped by 384 MB in the example. However, this is the change in logged total heap used, not an exact measurement of dead object bytes freed. GC can move live objects, promote objects from young to old, alter region-based accounting, or reclaim regions in collector-specific ways.

Read heap before/after alongside detailed lines on Eden, Survivor, Old, and Humongous regions if provided by the collector.

### 7.2. Distinguishing used, committed, and max

Three frequently confused concepts:

- **Used:** amount of heap currently occupied by objects.
- **Committed:** amount of heap the JVM has committed for use.
- **Max:** maximum heap limit, typically tied to Xmx.

GC can reduce used while committed stays constant to serve upcoming allocations. Thus, a downward-stepping post-GC heap chart does not mean process RSS drops accordingly.

Example:

| Before GC | After GC | Interpretation |
|---|---|---|
| Used 700 MB | Used 250 MB | Many objects died or were moved/re-accounted |
| Committed 1,024 MB | Committed 1,024 MB | JVM keeps committed heap regions |
| Max 2,048 MB | Max 2,048 MB | Heap limit unchanged |

This is an illustrative example. How logs display committed/max varies by collector and JVM version.

### 7.3. Young, Survivor, and promotion

In generational collectors like G1, new objects are typically allocated in the young area. Objects surviving collections may stay in Survivor or be promoted to Old.

Observe:

- Does Eden fill up quickly after each GC?
- Does Survivor grow abnormally?
- At what rate are objects promoted to Old?
- Does post-collection Old occupancy climb steadily?
- Are there unexpectedly many long-lived objects?

A Young GC may reduce total used only slightly if many objects remain alive or get promoted. That is not automatically an error; look at Old occupancy and live-set trends across cycles.

### 7.4. Humongous objects in G1

G1 classifies objects larger than a region-based threshold as humongous objects. These objects can occupy multiple contiguous regions and affect allocation or reclamation capability. If logs show humongous regions growing, check large payloads, byte arrays, buffers, or data structures created abruptly.

Do not conclude every large object causes problems. Correlate count, lifetime, allocation sites, and buffer reuse potential.

## 8. Reading GC trigger causes

A GC event typically includes a name or cause explaining why collection started. Causes depend on the collector and JVM version.

Common causes include:

- Allocation pressure or allocation failure: the application needs to allocate, but suitable space is insufficient.
- System.gc(): the application or a library explicitly requested GC.
- Metadata GC threshold: metaspace hit a threshold triggering collection in certain scenarios.
- G1 evacuation/collection causes: specific reasons related to region collection and relocation.

When seeing a Full GC, answer:

1. What is the cause?
2. How much did heap used drop before and after?
3. Is post-GC Old occupancy still high?
4. Are Full GC events repeating at short intervals?
5. Are there allocation spikes, promotion pressure, or humongous allocations?
6. Is there a System.gc() call or library behavior?
7. Do pauses overlap with request timeouts or latency spikes?

Full GC can occur for several reasons. A single Full GC from an explicit call differs from a chain of Full GCs due to heap pressure. Cause and post-event trend matter more than merely counting event names.

## 9. Distinguishing allocation pressure from memory leaks

GC logs indicate whether collections are frequent and how the heap changes. They do not by themselves prove a memory leak.

### 9.1. Allocation pressure

Allocation pressure occurs when the application creates objects rapidly. Young GC may run frequently, yet after each collection, used heap drops back to a low, stable level.

Common signs:

- High allocation rate.
- Frequent Young GCs.
- Pauses remain short and within targets.
- Post-GC heap does not rise continuously.
- Application throughput remains adequate.

Investigation aims to locate allocation hot spots via JFR or profiler, reduce unnecessary intermediate objects, avoid large data copies, or batch sensibly. Only optimize when gains are measurable.

### 9.2. Retained heap or memory leak

If an object remains reachable from a GC root, GC cannot reclaim it. A notable sign is post-GC heap climbing across multiple cycles under similar load and operating conditions.

Example trend:

| Cycle | Heap used after GC |
|---|---:|
| 1 | 300 MB |
| 2 | 340 MB |
| 3 | 390 MB |
| 4 | 450 MB |
| 5 | 520 MB |

The table is an example. If the trend persists, inspect the live set and reference paths. Causes can be unbounded caches, static collections, sessions holding large objects, queue backlogs, unregistered listeners, or unremoved ThreadLocals.

### 9.3. High but stable post-GC heap

A large yet stable live set is not necessarily a leak. The application may legitimately need caches, sessions, or active working data. Evaluate:

- Is heap after GC stable over time?
- Are session and cache entry counts within limits?
- Is there enough headroom for allocation spikes?
- Do Full GCs or allocation failures occur?
- Do RSS and off-heap memory remain within budget?

The goal is not driving post-GC heap near 0. The goal is keeping the live set intentional, bounded, and leaving adequate space for the workload.

## 10. Evaluating throughput and GC CPU cost

Pause time reflects only part of GC cost. Concurrent collectors can use CPU while the application runs. A collector with short pauses that consumes substantial concurrent CPU can still reduce throughput.

You can estimate the STW ratio:

    STW ratio = total pause time / total wall-clock window

A simple estimate of time the application is not in an STW pause is:

    Approximate non-pause time = 1 - STW ratio

This is not exact application throughput. It does not subtract concurrent GC CPU, other safepoint work, scheduler delays, or I/O wait. To assess throughput, measure requests/jobs completed per second and process/container CPU usage.

Also monitor:

- GC CPU time or GC thread activity if provided by the runtime.
- Application CPU time and process CPU usage.
- Request throughput.
- Allocation rate.
- Pause distribution.
- CPU throttling in containers.

If the STW ratio is low while container CPU is high and throughput falls, concurrent GC or allocation cost may be competing with the application for CPU. Combine JFR, OS/container metrics, and profilers to confirm.

## 11. Combining GC logs with JVM/container memory budgets

Xmx limits only the Java heap. A container must also accommodate other components:

    Container memory budget
      = Java heap
      + Metaspace
      + Code cache
      + Thread stacks
      + Direct/native buffers
      + Native libraries
      + Memory-mapped regions
      + Runtime and OS overhead

The formula is a budget allocation model, not an exact sum matching accounting across every OS/cgroup. Some regions can be shared or accounted for differently in RSS and cgroups.

When reading GC logs, cross-reference:

- Heap used/committed/max.
- Metaspace and class loading.
- Thread count and stack footprint.
- Direct buffer usage.
- Process RSS.
- Container memory usage and limit.
- CPU quota and throttling.

If heap used is low while container memory approaches the limit, GC logs are not the only place to inspect. Investigate direct memory, thread stacks, native libraries, mapped files, and other native areas.

If heap after GC is high and near Xmx, evaluate live set, allocation headroom, and allocation failure risk. Increasing Xmx is only appropriate when container budget remains and a legitimate live set needs more room; if objects are retained by a leak, raising the heap merely delays the incident.

## 12. Example of reading a sequence of GC events

Suppose an application has the following illustrative log lines:

    [12.0s][info][gc] GC(10) Pause Young (Normal) (G1 Evacuation Pause) 640M->180M(1024M) 24.0ms
    [14.1s][info][gc] GC(11) Pause Young (Normal) (G1 Evacuation Pause) 690M->210M(1024M) 28.0ms
    [16.0s][info][gc] GC(12) Pause Young (Normal) (G1 Evacuation Pause) 730M->260M(1024M) 31.0ms
    [18.2s][info][gc] GC(13) Pause Full (G1 Compaction Pause) 980M->620M(1024M) 420.0ms

Initial observations can be drawn:

1. Young GC occurs roughly every 2 seconds in the sample.
2. Heap used after Young GC rose from 180 MB to 260 MB.
3. A Full GC occurred afterward with a 420 ms pause.
4. Post-Full-GC heap still remained at 620 MB in the example.

These observations suggest live set or promotion pressure may be growing, though they are not yet enough to conclude a leak. Examine request load, allocation rate, Old regions, Full GC cause, and subsequent cycles. If heap after GC continues climbing under equivalent load, capture a heap dump to find object retention.

If p99 latency spiked sharply at the same time, the Full GC pause likely contributed directly. If CPU usage remained elevated both before and after the pause, examine allocation and concurrent GC work as well.

## 13. GC log analysis workflow

Use the following workflow for a latency or memory pressure incident:

1. **Select the time window:** identify when latency, CPU, or memory spiked and pull corresponding GC logs.
2. **Confirm collector and JVM version:** read actual flags to understand format and phase names.
3. **Group events:** use timestamp, uptime, and GC(n) to stitch lines belonging to the same event.
4. **Classify events:** Young, Mixed, Full, concurrent cycle, remark, cleanup, or collector-specific phases.
5. **Compute pauses:** event count, total pause, p95/p99/max, and STW ratio in the window.
6. **Compute frequency:** events per minute and intervals between runs, categorized by GC type.
7. **Read heap before/after:** inspect used reduction, post-GC trend, and committed/max capacities.
8. **Check promotion/old occupancy:** identify long-lived objects or old-region pressure.
9. **Read causes:** look for allocation pressure, explicit GC, metadata thresholds, or specific causes.
10. **Correlate with application metrics:** latency, throughput, request rate, allocation rate, CPU, and container memory.
11. **Form hypotheses:** allocation pressure, retained heap, pause spike, CPU contention, or insufficient memory budget.
12. **Verify:** use JFR, heap dump, thread dump, or profiler matched to the hypothesis.
13. **Compare after changes:** use the same load type and measurement window to verify pauses, frequency, reclaimed amount, and throughput.

## 14. Supporting tools for reading and correlation

### 14.1. JDK Mission Control

JDK Mission Control (JMC) can open JFR recordings to view GC events, allocations, threads, locks, I/O, and CPU. JFR helps link GC with application activity over the same time span.

### 14.2. jcmd

Common diagnostic commands:

    jcmd <pid> GC.heap_info
    jcmd <pid> VM.flags

GC.heap_info provides heap information at command execution time; VM.flags shows applied flags. Output depends on JVM and version. Do not run commands that generate heap dumps or alter configuration in production without assessing impact.

### 14.3. jstat

jstat -gcutil <pid> 1000 can display heap region utilization percentages at sampling intervals on HotSpot builds supporting this tool. This is a periodic snapshot, does not replace full GC logs, and can differ between versions.

### 14.4. GC log analysis tools

Tools like GCViewer or GC log analysis services can summarize pauses, frequency, and heap trends. Regardless of tool, check whether the parser supports your system's exact JDK, collector, and log format. Do not upload GC logs or heap dumps to external services without data-policy approval; heap dumps in particular can contain sensitive data.

## 15. Common interpretation mistakes

1. **Treating heap after GC as memory returned to the OS.** Used, committed, max, and RSS are distinct quantities.
2. **Treating total concurrent cycle time as pause time.** The application can execute during many concurrent phases.
3. **Looking only at average pauses.** p99 and max can contain stalls that heavily impact users.
4. **Treating frequent Young GCs as a bug.** Compare against allocation rate, bytes/request, and pause budget.
5. **Treating a single Full GC as a memory leak.** Read cause, post-GC heap trends, and load conditions before concluding.
6. **Assuming the before/after delta equals all dead objects.** Promotion and region-based accounting can shift numbers.
7. **Comparing logs across collectors as if formats match.** Each collector has its own phase model and reporting style.
8. **Ignoring safepoints.** Some pauses do not originate from GC.
9. **Overlooking log rotation.** Truncated or missing log files can skew frequency statistics.
10. **Looking only at GC while ignoring the container.** Native memory, thread stacks, and direct buffers still consume the memory limit.
11. **Increasing Xmx immediately upon seeing a Full GC.** Confirm the container has budget and the live set is legitimate.
12. **Relying on a single snapshot.** Trends across multiple cycles and load windows are more reliable than one isolated event.

## 16. Operational checklist

When configuring or investigating GC logging, verify:

- JVM version and running collector are identified.
- GC logging is enabled with timestamps/uptime and necessary tags.
- Log files have write permissions, rotation, and size caps.
- Events are grouped accurately by ID and timestamp.
- Pauses are tracked by total, p95, p99, and max.
- Frequency is categorized by Young/Mixed/Full or collector equivalents.
- Heap used before/after is distinguished from committed, max, and RSS.
- Allocation rate and bytes/request are correlated with GC frequency.
- Old occupancy, promotion, and collector-specific regions are inspected.
- GC causes are read before drawing conclusions.
- Concurrent GC CPU is inspected alongside process/container CPU.
- GC pauses are correlated with request latency and throughput.
- Safepoint logs are checked when pauses do not match GC events.
- Heap dumps/JFR are secured and collected only when needed.
- Pre/post-change baselines exist under equivalent load.

Reading GC logs properly helps distinguish long pauses, overly frequent collections, allocation pressure, and growing retained heap. View each event in the context of load, collector, heap capacity, and container budget. When pauses, frequency, and reclamation are monitored alongside application metrics, operations teams can choose the right remediation and avoid raising heap or switching collectors based on a single isolated figure.