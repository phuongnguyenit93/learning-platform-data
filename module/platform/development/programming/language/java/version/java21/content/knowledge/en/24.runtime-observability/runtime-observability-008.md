# Reading GC Logs, Heap Usage, and Allocation Information

To understand how garbage collection (GC) affects a Java application, you need to combine three groups of data: **GC logs** show what the collector did and how long it took, **heap usage** shows how heap memory is being utilized, and **allocation information** shows at what rate and in which locations the application creates objects.

Do not conclude an application lacks heap simply because heap usage increases, or switch garbage collectors just because you observe a single long pause. Correlate GC timing with latency, throughput, CPU, allocation rate, and post-GC memory state. In Java 21, the primary tools for doing this are unified logging via `-Xlog`, `jcmd`, Java Flight Recorder (JFR), JDK Mission Control (JMC), and MXBeans in the Java Management API.

## 1. Three data groups to observe

| Data group | Question answered | Common tools |
|---|---|---|
| GC logs and GC events | When did GC run, why, how long were pauses, how much was reclaimed? | Unified logging, JFR |
| Heap usage | How much heap is used, committed, and what is the maximum limit? | `jcmd GC.heap_info`, MemoryMXBean, MemoryPoolMXBean |
| Allocation information | Where are many objects created, which types, at what allocation rate? | JFR allocation events, JMC |

The three data groups complement each other:

- GC logs show when heap pressure or collection activity increases.
- Heap usage shows memory consumption before and after collections.
- Allocation profiles help locate code creating large volumes of objects or many long-lived objects.

Observe the same time window and the same workload. An allocation profile captured during startup does not necessarily represent the steady-state production workload.

## 2. Enabling GC logs with unified logging

Java 21 uses unified logging to configure JVM logs. You can enable GC logs and heap information with the `-Xlog` option:

```bash
java \
  -Xms2g -Xmx2g \
  -Xlog:gc*=info,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar application.jar
```

Meaning of the main parts:

- `gc*=info`: writes logs with tags starting with `gc` at the info level.
- `gc+heap=debug`: writes more detail about heap state for logs tagged `gc` and `heap`.
- `safepoint=info`: writes safepoint information related to when the JVM pauses application threads.
- `file=gc.log`: writes to a file instead of printing only to the console.
- `time,uptime,level,tags`: adds wall-clock time, JVM uptime, log level, and tags.
- `filecount` and `filesize`: limits the number of files and size of each file during log rotation.

You can use the same log configuration when testing G1 or Generational ZGC. Tag names and detailed content depend on the collector, so read logs according to the active collector.

Example enabling G1:

```bash
java -XX:+UseG1GC \
  -Xms2g -Xmx2g \
  -Xlog:gc*=info,gc+heap=debug,safepoint=info:file=g1.log:time,uptime,level,tags \
  -jar application.jar
```

Example enabling Generational ZGC on Java 21:

```bash
java -XX:+UseZGC -XX:+ZGenerational \
  -Xms2g -Xmx2g \
  -Xlog:gc*=info,gc+heap=debug,safepoint=info:file=zgc.log:time,uptime,level,tags \
  -jar application.jar
```

On Java 21, Generational ZGC must be enabled explicitly with `-XX:+UseZGC -XX:+ZGenerational`. When running on newer JDKs, check the defaults of that exact runtime version; generational mode became the default for ZGC in JDK 23.

Do not leave the most verbose logging level enabled for long periods without evaluating log volume and overhead. Start at the info level, and increase verbosity during a short diagnostic session when investigating root causes.

## 3. Reading the structure of a GC log line

With G1, a pause line typically looks like:

```text
[12.345s][info][gc] GC(18) Pause Young (Normal) (G1 Evacuation Pause) 512M->128M(2048M) 8.7ms
```

The components can be read as follows:

- `12.345s`: time elapsed since JVM startup.
- `GC(18)`: identifier of the GC cycle or event in the log.
- `Pause Young`: collection type, here a young collection.
- `512M->128M`: reported heap level before and after the collection in that log line.
- `(2048M)`: committed/displayed heap capacity in that log context.
- `8.7ms`: pause duration recorded for the event.

Exact formats vary by collector and JDK version. Do not mechanically apply the `before -> after (capacity)` reading of a G1 line to every ZGC line. Inspect tags, phase names, and the corresponding collector's documentation.

Common event names when reading G1 logs:

- **Pause Young:** collects young regions.
- **Pause Mixed:** collects young regions along with some regions from the old generation.
- **Concurrent Mark Cycle:** concurrent marking cycle used to identify live objects in the old generation.
- **Pause Full:** full garbage collection; if it occurs frequently, investigate the cause and related memory pressure.

A single pause line does not tell whether GC caused slow requests. Compare pause timestamps against application latency and active request counts.

## 4. Reading Generational ZGC logs

Generational ZGC also logs GC events and heap information, but presents phases differently from G1. Logs may describe collection cycles, short pause phases, concurrent phases, and heap capacity in ZGC's own format.

When reading ZGC logs, focus on:

- Start and end timestamps of each GC cycle.
- Whether the collection belongs to the young generation or old generation, if the log provides that information.
- Duration of pause phases and total cycle duration.
- Heap capacity, memory usage, and reclaimed amount.
- Allocation stalls or signs that the application had to wait for GC to provide more allocation space.
- Signs of continuously growing memory or insufficient headroom.

ZGC performs most collection work concurrently with the application, which does not mean there are zero pauses. Nor should you compare the total duration of a concurrent ZGC cycle with the stop-the-world pause duration of G1 as if they were the same metric. Compare pause time to pause time, while also evaluating CPU, throughput, and end-to-end latency.

## 5. Distinguishing heap used, committed, and max

Heap usage is usually represented by three values:

| Value | Meaning |
|---|---|
| `used` | Amount of heap currently in use |
| `committed` | Amount of heap the JVM has committed and made ready for use |
| `max` | Maximum heap limit the JVM can use; may be undefined |

For example, if the heap has:

- used = 900 MB
- committed = 1.5 GB
- max = 2 GB

then the JVM is using about 900 MB out of 1.5 GB of committed heap, and can expand the committed region up to the 2 GB limit if runtime conditions permit.

Do not equate committed heap with the process's RSS (resident set size). RSS also includes off-heap regions such as metaspace, code cache, thread stacks, direct buffers, and native allocations. Conversely, committed heap does not necessarily mean the entire region resides in physical RAM at the same time.

The `max` value can be `-1` if the runtime cannot determine a limit. When analyzing, check both heap usage and the container or host memory limit.

## 6. Inspecting heap usage directly with jcmd

The `jcmd` command can ask a running JVM for heap information:

```bash
jcmd <pid> GC.heap_info
```

Where `<pid>` is the JVM's process ID. Output typically shows heap type, used/committed sizes, and collector-specific details. With G1, output may include region size and region counts by state; with ZGC, output shows heap info according to ZGC's mechanics.

You can list diagnostic commands supported by the JVM:

```bash
jcmd <pid> help
```

When taking a snapshot, record the sampling time and current load. Heap usage can change immediately after the command returns because the application keeps allocating and GC keeps running.

Do not take a single `GC.heap_info` output as a conclusion about trends. Take multiple samples periodically or use JFR/MXBeans to observe over time.

## 7. Tracking heap with MemoryMXBean

The Java Management API provides `MemoryMXBean` to read memory information from inside the application. You can use `getHeapMemoryUsage()` to get used, committed, init, and max:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

class HeapMetrics {
    static void printHeapUsage() {
        MemoryUsage usage =
                ManagementFactory.getMemoryMXBean()
                        .getHeapMemoryUsage();

        System.out.printf(
                "Heap used=%d MB, committed=%d MB, max=%d MB%n",
                toMb(usage.getUsed()),
                toMb(usage.getCommitted()),
                toMb(usage.getMax())
        );
    }

    private static long toMb(long bytes) {
        return bytes < 0 ? -1 : bytes / (1024 * 1024);
    }
}
```

`MemoryUsage` also has `getInit()`. Values can be `-1` if the runtime does not define a specific level. Do not assume all fields are always positive.

If you need to track individual memory pools, use `MemoryPoolMXBean`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;

class PoolMetrics {
    static void printPools() {
        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {

            var usage = pool.getUsage();

            if (usage == null) {
                continue;
            }

            System.out.printf(
                    "%s: used=%d MB, committed=%d MB, max=%d MB%n",
                    pool.getName(),
                    toMb(usage.getUsed()),
                    toMb(usage.getCommitted()),
                    toMb(usage.getMax())
            );
        }
    }

    private static long toMb(long bytes) {
        return bytes < 0 ? -1 : bytes / (1024 * 1024);
    }
}
```

Memory pool names and counts depend on the collector and JDK. Do not hard-code G1 pool names and assume they exist when switching to ZGC. Read the pool list at runtime and use pool names, types, and the active collector for interpretation.

## 8. Post-GC heap usage and live set

Pre-GC heap used typically includes both live objects and objects that are no longer referenced but have not yet been collected. Therefore, high pre-GC used does not automatically mean the application has a memory leak.

The used level after an appropriate collection can help estimate the live set, i.e., the amount of objects that still need to be retained. However, this is only an indicator:

- Young collections only process their corresponding generation scope and do not represent the full live set.
- With concurrent collectors, heap usage can change while GC is running.
- Objects can continue to be allocated while GC is processing.
- Results depend on collection type, collector, and measurement timing.

If post-collection used continuously rises across full collection cycles under the same workload, investigate object retention, unbounded caches, listeners, or collections holding unexpected references. Use heap dumps or object graph analysis to confirm the cause; do not conclude a memory leak from a heap graph alone.

## 9. Viewing class histograms and heap dumps

When you need to know which object types occupy the most heap, you can use a class histogram:

```bash
jcmd <pid> GC.class_histogram
```

The histogram provides instance counts and estimated total size per class. It helps find classes with high counts or large memory footprints, such as byte arrays, Strings, DTOs, or collection nodes.

This operation can significantly impact the application and may trigger a GC/safepoint depending on options and runtime. Do not run it repeatedly on production without assessing its impact.

When deep object graph analysis is needed, you can generate a heap dump:

```bash
jcmd <pid> GC.heap_dump /path/to/application.hprof
```

Heap dumps can be very large, consume significant I/O, and cause pauses or trigger collections depending on options. Ensure adequate storage, file permissions, and data protection policies before running. A heap dump can contain sensitive data residing in application memory.

Histograms show which classes occupy space; heap dumps allow analyzing reference paths and why objects remain alive. The two tools serve different levels of investigation.

## 10. Reading allocation information with JFR

JFR can record object allocation samples along with stack traces. On Java 21, you can start a short recording using `jcmd`:

```bash
jcmd <pid> JFR.start name=AllocationProfile settings=profile duration=60s filename=allocation.jfr
```

After the recording completes, view the summary:

```bash
jfr summary allocation.jfr
```

Print allocation samples:

```bash
jfr print --events jdk.ObjectAllocationSample allocation.jfr
```

The `jdk.ObjectAllocationSample` event provides information about the allocated class, thread, stack trace, and sample weight (`weight`). Weight helps estimate the allocated memory corresponding to the sample; this is sampled data, not an exact list of every object created.

In JMC, you can view allocations by class, thread, or call stack to find notable allocation sites. Look for repeated stack traces and large total weights, then verify through profiling or controlled benchmarks.

## 11. Distinguishing allocation sampling from detailed allocation events

JFR has several allocation-related events:

| Event | Meaning |
|---|---|
| `jdk.ObjectAllocationSample` | Samples allocations to estimate allocation activity with overhead suitable for profiling |
| `jdk.ObjectAllocationInNewTLAB` | Records allocation events associated with allocating a new TLAB |
| `jdk.ObjectAllocationOutsideTLAB` | Records object allocations occurring outside a TLAB |

A TLAB (Thread-Local Allocation Buffer) is a thread-private allocation area that allows many small object allocations to proceed quickly without contending on a shared allocation point.

TLAB events should not be interpreted as a record of every object allocated inside a TLAB. `ObjectAllocationInNewTLAB` is tied to allocating a new TLAB; `ObjectAllocationOutsideTLAB` records allocations outside a TLAB. Enabling detailed events can increase overhead and recorded data volume, so use them when deep investigation is needed over a short period.

To start allocation analysis in production, usually use the JFR `profile` configuration and `ObjectAllocationSample`. Switch to more detailed events only when sampling is insufficient to identify the cause.

## 12. Estimating allocation rate

Allocation rate expresses how much memory an application allocates per unit of time, usually in MB/s or GB/s. It can be estimated from the sum of allocation sample weights over an interval divided by the interval length:

`Allocation rate ≈ estimated allocated bytes / elapsed seconds`

This is a sampling-based estimate, not an exact byte-by-byte count. Use the same recording configuration and workload when comparing before and after changes.

For example, if JFR estimates the application allocated about 3 GB in 60 seconds, the average allocation rate is roughly 51.2 MB/s in binary units. Some tools display MB in decimal units; check units before comparing.

A high allocation rate is not automatically a problem. If most objects die young and the collector handles them well, the application can still run stably. Conversely, a moderate allocation rate where many objects are retained long-term can grow the live set and put pressure on the heap.

## 13. Combining GC logs, heap usage, and allocation profiles

Data sources must be aligned on the same timeline:

1. GC logs show collection timestamps, collection types, pauses, and reported heap levels.
2. Heap metrics show used/committed/max over intervals.
3. Allocation profiles show classes and call stacks creating many objects.
4. Application metrics show latency, throughput, and in-flight requests.

Example interpretations:

| Observation | Hypothesis to test |
|---|---|
| Heap used rises rapidly between GCs, drops sharply after GC | High allocation rate, many short-lived objects |
| Post-collection heap used rises steadily across cycles | Increasing object retention; caches or data structures holding references |
| G1 pauses increase alongside p99 spikes | GC pauses may be contributing to tail latency |
| ZGC pauses low but CPU increases | Concurrent GC may be consuming additional CPU |
| Allocation samples concentrated in a method creating many byte arrays | Buffers or data conversions may be creating allocation pressure |
| Heap stable but RSS growing | Check native memory, direct buffers, thread stacks, and off-heap regions |
| High allocation rate but stable live set | Many short-lived objects; optimize allocation only when benefits are measurable |

These are hypotheses, not automatic conclusions. Cross-check stack traces, timestamps, and workloads before modifying code or collector settings.

## 14. Heap and native memory are two different scopes

The heap holds Java objects managed by the garbage collector. Process memory also includes off-heap regions:

- Metaspace stores class metadata.
- Code cache stores machine code generated by the JIT compiler.
- Thread stacks are used by threads.
- Direct buffers and native allocations may reside outside the heap.
- Native libraries and the runtime may allocate their own memory.

If heap used is stable while process RSS continues to grow, do not assume it is a Java heap leak. You may need to inspect native memory.

Native Memory Tracking (NMT) can be enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -jar application.jar
```

Then view the summary:

```bash
jcmd <pid> VM.native_memory summary
```

You can capture a baseline and diff changes:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

NMT tracks many native memory categories managed by the JVM, but it is not a tool that measures every byte of RSS or every allocation made by external native libraries. NMT also has overhead and must be enabled at JVM startup; it cannot be enabled retroactively on an already running process without prior configuration.

## 15. Practical runtime observation workflow

A basic workflow can be carried out as follows:

1. Enable unified GC logging at info level with appropriate file rotation.
2. Record JFR during a time window representative of the workload.
3. Collect heap usage periodically via `jcmd GC.heap_info` or MemoryMXBean.
4. Use JFR `ObjectAllocationSample` to find classes and stack traces with high allocations.
5. Correlate GC pauses, heap trends, allocation rate, and p95/p99 latency.
6. If object retention is suspected, capture a class histogram or heap dump within a controlled investigation window.
7. If RSS grows while heap does not grow correspondingly, inspect NMT and native areas.
8. After making changes, rerun the same workload and compare the same set of metrics.

Do not change heap size or collector before establishing a baseline. Changing multiple variables at once makes it hard to determine which factor caused the difference.

## 16. Common mistakes when reading GC and memory data

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Treating high heap used as a memory leak | Used may include uncollected dead objects | Compare post-collection levels and inspect object retention |
| Treating committed as RSS | The two numbers measure different memory scopes | Track heap, process RSS, and native memory separately |
| Comparing G1 pauses with ZGC concurrent cycle total time | Not the same type of duration | Compare pause to pause; evaluate CPU and throughput separately |
| Assuming JFR allocation samples count every object exactly | It is weighted sampling data | Use it to find trends and notable stacks, not absolute counts |
| Taking heap dumps frequently in production | Can cause pauses, heavy I/O, and contain sensitive data | Only execute with a plan and controlled impact |
| Hard-coding memory pool names of one collector | Pool names and counts depend on the runtime | Enumerate pools via MemoryPoolMXBean |
| Leaving verbose logs/events enabled continuously | Increases overhead and data volume | Start with moderate settings; increase detail for short periods |
| Changing collector because of one long pause | Latency might come from I/O, locks, or CPU | Correlate GC with application metrics and profiles |

## 17. Principles for applying in Java 21

When observing a Java 21 runtime, use unified logging to record GC and safepoints, JFR to collect GC/allocation events, `jcmd` to query heap state, and MXBeans when exporting metrics from inside the application.

Always distinguish three concepts:

- **Heap usage** shows how much heap is currently used, committed, and limited.
- **Allocation rate** shows the rate of object creation, usually estimated from JFR sampling.
- **Live set/retained objects** shows the amount of objects actually retained and requires object graph analysis to confirm.

Combining these data sources with application latency and throughput lets you determine whether GC is a primary cause, a secondary factor, or completely unrelated to the performance issue. This provides the basis for deciding whether to optimize allocations, adjust heap sizing, change data structures, or benchmark another collector.

## References

- [Oracle Java SE 21 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/21/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [Oracle Java SE 21 — The jcmd Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Oracle Java SE 21 — Unified Logging](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework)
- [Oracle Java SE 21 API — MemoryMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [Oracle Java SE 21 API — MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html)
- [Oracle Java SE 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html)
