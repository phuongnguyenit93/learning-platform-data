# Verifying p95, p99, Allocation Rate, and RSS Before Changing GC Configuration

When an application experiences latency spikes or high memory usage, do not switch Garbage Collectors (GC), increase the heap, or add JVM flags based on a single chart. First establish a baseline under a representative workload and place the metrics on a shared timeline: p95/p99 latency, allocation rate, GC/safepoint activity, and process resident memory.

These four metric groups answer four distinct questions:

- **p95/p99:** how slow are requests at the tail of the distribution?
- **Allocation rate:** how fast does the application create objects?
- **GC metrics:** how long and how often does the JVM collect, and in which phases do pauses occur?
- **RSS:** how much of the process's memory is resident in RAM as measured by the operating system?

A high allocation rate does not automatically mean a heap leak; high RSS does not automatically mean the heap is too small; high p99 does not automatically mean GC is at fault. Change configuration only after data shows a clear link to GC and after measuring before/after on the same workload.

## 1. Define Questions and SLOs Before Measuring

Before running benchmarks or reading dashboards, clarify:

- Which endpoints the latency SLO applies to and at what load level.
- From what point to what point p95/p99 is measured: from request receipt, after queueing, inside the handler, or full round-trip.
- Target throughput, concurrency, error rate, and timeouts.
- Whether the measurement window is steady-state, peak, burst, or soak testing.
- JDK vendor/build, collector, heap settings, CPU quota, and container memory limits.

Example: a 450 ms p99 on an API might consist of 300 ms waiting in a queue, 80 ms of business processing, and 70 ms of GC/scheduling/networking. If you measure only inside the handler, you miss queue delay. If you look only at GC logs, you might mistake a coincident pause for the true cause.

Define end-to-end latency consistently at the client or gateway, then add server-side metrics to break down the time. Record units and scope on every chart.

## 2. Establishing a Comparable Baseline

A baseline is meaningful only when before and after runs share identical conditions:

1. Same artifact, business configuration, and library versions.
2. Same JDK vendor/build, JVM flags, and initial GC collector.
3. Same machine or instance type, CPU quota, RAM, and container limits.
4. Same payload distribution, client count, concurrency, and request rate.
5. Separate startup/warm-up from steady-state measurement.
6. Measure across multiple runs long enough to observe both GC cycles and tail latency.
7. Record throughput, error rate, timeouts, and queue depth alongside latency.

Separate workload phases are recommended:

| Phase | Purpose |
| --- | --- |
| Startup | Observe initialization cost, class loading, and time to readiness. |
| Warm-up | Allow JIT, caches, and pools to stabilize before capturing the baseline. |
| Steady-state | Measure behavior under normal sustained load. |
| Peak/burst | Observe queueing, allocation spikes, and tail latency when load rises. |
| Soak | Detect growth trends in heap, RSS, or class metadata over time. |

Do not mix startup with steady-state if the goal is optimizing request latency. Conversely, if the SLO includes cold start, measure cold start as its own separate metric.

## 3. Measuring p95 and p99 with Histograms

Averages do not reveal the tail of the distribution. An application with good p50 yet very high p99 can still violate SLOs for a significant share of requests.

- **p50:** median; 50% of samples have latency less than or equal to this value.
- **p95:** 95% of samples have latency less than or equal to this value.
- **p99:** 99% of samples have latency less than or equal to this value.
- **Max:** slowest sample; sensitive to outliers and measurement duration.

Record each request into a histogram rather than merely summing durations and dividing by request count. Histograms preserve distribution details and let you track the tail without storing every raw sample.

Example with the HdrHistogram library:

```java
import org.HdrHistogram.Histogram;
import java.util.concurrent.TimeUnit;

class RequestLatencyRecorder {
    private final Histogram histogram =
        new Histogram(TimeUnit.SECONDS.toNanos(30), 3);

    void measureOneRequest(Runnable request) {
        long start = System.nanoTime();
        request.run();
        long elapsed = System.nanoTime() - start;
        histogram.recordValue(elapsed);
    }

    void printPercentiles() {
        System.out.printf(
            "p50=%.2f ms, p95=%.2f ms, p99=%.2f ms%n",
            histogram.getValueAtPercentile(50.0) / 1_000_000.0,
            histogram.getValueAtPercentile(95.0) / 1_000_000.0,
            histogram.getValueAtPercentile(99.0) / 1_000_000.0
        );
    }

    void resetAfterWarmup() {
        histogram.reset();
    }
}
```

This snippet illustrates a single writer thread; in concurrent applications, use per-worker histograms and merge them, or use the library's concurrency-safe recorder mechanisms to avoid lock contention skewing results. Call `resetAfterWarmup` only after warm-up ends and before the measurement window starts.

`Runnable` in the example cannot return a value or handle exceptions directly; in real applications, wrap operations with proper instrumentation and record failed/timed-out requests per SLO conventions. If measuring client end-to-end, take the start timestamp before sending the request and the end timestamp after receiving the full response. Do not measure only the handler body and call it request latency.

### Closed-Loop and Open-Loop

Closed-loop clients send the next request only after the previous request finishes. This is easy to implement, but the sending rate drops when the system slows down. Open-loop load generators emit at a target rate independent of responses, making them suitable for observing queueing under rising load.

When using open-loop, track both the time requests wait inside the load generator and dropped requests. If the load generator cannot sustain the intended rate, results do not represent the target load. Avoid coordinated omission: when the system pauses, the load generator must not silently skip scheduled request times and report artificially low latency.

## 4. What Is Allocation Rate?

Allocation rate is the volume of object memory allocated over a period of time, typically expressed in MiB/s or bytes/s:

`Allocated bytes in measurement window / elapsed seconds`

For example, if an application allocates 1,200 MiB in 60 seconds, the average allocation rate is 20 MiB/s. This is the rate of object creation, not the volume of objects surviving GC.

Distinguish:

| Metric | Meaning |
| --- | --- |
| Allocation rate | Speed of creating new objects. |
| Live set / post-GC occupancy | Volume of objects remaining alive after collection at measurement time. |
| Heap committed | Heap capacity committed by the JVM. |
| RSS | Resident memory of the entire process per the operating system. |

An application can have a high allocation rate yet a small live set if objects are short-lived and reclaimed quickly. Conversely, a low allocation rate can coexist with a large live set if caches or object graphs retain large amounts of data long-term.

## 5. Measuring Allocations with JFR

Java Flight Recorder (JFR) is well suited for identifying which object types and call paths drive allocations. You can record a bounded window:

```powershell
jcmd <pid> JFR.start name=allocation-check settings=profile duration=120s filename=allocation-check.jfr
```

Open the file in JDK Mission Control (JMC) or a compatible JFR reader. Inspect allocation events, especially `jdk.ObjectAllocationSample`, along with class, thread, and stack trace if configured to record.

`ObjectAllocationSample` is a sampled event; its `weight` field represents the estimated allocation volume associated with the sample. You can use this data to locate allocation hotspots and estimate trends, though you should not treat sampled event counts as exact object counts or exact total bytes.

Different recordings/profiles may enable or disable specific events. Check the recording's event configuration and choose allocation settings suited to your goal. Enabling finer-grained events can raise overhead and file size; measure overhead before using in production.

JFR helps answer:

- Which classes are being allocated most heavily?
- Which stack traces or components create the allocations?
- On which threads or endpoints do allocations rise?
- Do allocation spikes coincide with GC frequency or p99 spikes?

JFR allocation samples do not replace end-to-end latency measurements. Capture them over the same time window as request histograms and GC logs for correlation.

## 6. Per-Thread Allocated Bytes Using HotSpot's ThreadMXBean

HotSpot provides the `com.sun.management.ThreadMXBean` extension to read allocated bytes per platform thread. This is a JDK extension API, not a portable Java SE contract across all JVM vendors.

Example reading the counter before and after a workload on the same thread:

```java
import java.lang.management.ManagementFactory;
import com.sun.management.ThreadMXBean;

class ThreadAllocationCounter {
    static long allocatedBytes(Runnable workload) {
        java.lang.management.ThreadMXBean base =
            ManagementFactory.getThreadMXBean();

        if (!(base instanceof ThreadMXBean bean)
                || !bean.isThreadAllocatedMemorySupported()) {
            throw new UnsupportedOperationException(
                "Thread allocated-memory counter is not supported"
            );
        }

        if (!bean.isThreadAllocatedMemoryEnabled()) {
            bean.setThreadAllocatedMemoryEnabled(true);
        }

        long threadId = Thread.currentThread().getId();
        long before = bean.getThreadAllocatedBytes(threadId);
        workload.run();
        long after = bean.getThreadAllocatedBytes(threadId);

        if (before < 0 || after < before) {
            throw new IllegalStateException("Allocation counter unavailable");
        }
        return after - before;
    }
}
```

This counter measures allocations only on the queried thread during that interval. It misses allocations performed by other worker threads and excludes native allocations such as direct memory or `malloc` via JNI. If a workload uses a thread pool, measure all relevant workers or use process-level JFR/profiling.

Do not call `setThreadAllocatedMemoryEnabled(true)` on every request; configure the counter once in the measurement environment and evaluate its overhead. If a vendor does not support this extension, use JFR or a compatible profiler.

## 7. Reading GC Activity Alongside Allocation Rate

Allocation rate explains object creation pressure; GC logs show how the collector responds. Enable unified GC and safepoint logging when establishing a baseline:

```text
-Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags
```

You can launch the application with that configuration:

```powershell
java -Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags -jar app.jar
```

Inspect these groups of information:

- Timing and type of GC events.
- Pause duration and detailed phases.
- Heap occupancy before/after collection.
- Allocation/young generation pressure if the collector emits corresponding log details.
- Safepoint time-to-reach and VM operations.
- Full GCs, evacuation failures, or signs of unmet allocation demand.

JMX `GarbageCollectorMXBean` provides `getCollectionCount()` and `getCollectionTime()`. These are per-collector cumulative counters; `getCollectionTime()` uses milliseconds and may return `-1` if unsupported. Both are helpful for tracking trends, though they do not replace p95/p99 pause histograms because they do not preserve individual collection distributions.

Combine JFR GC events and unified logs to distinguish:

- Rising allocation rates and more frequent young GCs.
- Post-GC live set climbing across cycles.
- Pauses lengthening due to evacuation/remark/reference processing.
- Safepoints waiting long for threads even though GC phases are short.

Do not infer exact allocation rates solely from GC counts or total collection time.

## 8. What Does RSS Measure?

RSS (Resident Set Size) is the volume of a process's memory pages currently resident in RAM as reported by the operating system. It is not synonymous with heap used, nor is it total virtual address space.

RSS can include resident pages from:

- Java heap.
- Metaspace and Compressed Class Space.
- JIT Code Cache.
- Thread stacks.
- Direct ByteBuffers and native allocations.
- JNI/native libraries, memory mappings, and certain shared pages.

Shared pages can be counted in the RSS of multiple processes; if you need a fairer attribution of shared pages on Linux, inspect PSS as well. In containers, monitor both process RSS and cgroup memory usage because container limits apply at the cgroup level, which may include multiple processes and page cache.

Examples for gathering readings by platform:

```powershell
# Windows PowerShell: process working set
Get-Process -Id <pid> | Select-Object Id, WorkingSet64, PrivateMemorySize64
```

```bash
# Linux: RSS in /proc
grep -E 'VmRSS|VmSize' /proc/<pid>/status

# Linux cgroup v2: current cgroup memory (path varies by container)
cat /sys/fs/cgroup/memory.current
```

`WorkingSet64` on Windows and `VmRSS` on Linux are roughly corresponding process-level measures, though they do not share identical semantics. Document metric sources and units when comparing. On macOS or other container runtimes, use the corresponding process/cgroup tools.

## 9. Why Can RSS Grow While Heap Used Stays Steady?

If post-GC heap used is stable while RSS keeps growing, there may be off-heap causes:

- Metaspace growing from class loading, class loader retention, or proxy generation.
- Direct buffers/native allocations growing.
- Thread count rising, causing thread stacks to consume more memory.
- Code Cache growing as JIT compiles more methods.
- Native libraries or JNI retaining allocations.
- Memory mappings, shared memory, or page residency changing.
- Containers holding page cache or other processes in the same cgroup consuming memory.

When RSS rises, cross-check JMX heap/non-heap, Metaspace, direct buffer pools, thread count, NMT, and cgroup metrics. Do not raise `-Xmx` to address high RSS unless you have proven the heap is the source of pressure.

HotSpot's Native Memory Tracking (NMT) helps categorize reserved/committed native memory. NMT must be enabled at JVM startup and carries overhead; it is not an RSS measurement, so OS metrics are still required:

```text
-XX:NativeMemoryTracking=summary
```

```powershell
jcmd <pid> VM.native_memory summary scale=MB
```

Compare NMT baseline and diff within the same workload. Review categories like Java Heap, Class, Thread, Code, GC, and Internal; avoid adding parent and child categories together, which double-counts memory.

## 10. Placing p95/p99, Allocation, GC, and RSS on the Same Timeline

A useful baseline table shares the same timestamp/window:

| Metric | Example Value | Source |
| --- | ---: | --- |
| Throughput | 2,500 requests/s | Load generator / service metrics |
| p95 latency | 85 ms | Request histogram |
| p99 latency | 240 ms | Request histogram |
| Allocation rate | 180 MiB/s | JFR estimate or allocation counter |
| Heap used after GC | 1.8 GiB | GC logs/JMX |
| GC pause p95 | 18 ms | GC event histogram |
| GC pause max | 74 ms | GC logs/JFR |
| RSS | 3.1 GiB | OS process metrics |
| Cgroup memory | 3.6 GiB | Container metrics |
| Error/timeout rate | 0.05% | Service metrics |

These numbers only illustrate presentation format, not standard thresholds for Java applications. Keep the same measurement window, timezone/uptime reference, and sampling interval. For p99, request counts in the window must be large enough for the percentile to be stable.

A dashboard should display:

- p50/p95/p99 request latency and throughput.
- Request rate, queue depth, concurrency, timeouts, and error rate.
- Allocation rate and post-GC live heap.
- GC count, pause duration by percentile/max, and collector type.
- Safepoint time-to-reach.
- RSS, heap committed/used, Metaspace, direct buffers, and cgroup usage.
- CPU utilization, throttling, and GC worker utilization.

A single RSS snapshot and a single GC log line do not give you enough data to change configuration.

## 11. Reading Common Metric Patterns

| Simultaneous Observation | Possible Interpretation | Next Step |
| --- | --- | --- |
| Allocation rate rises, young GC rises, p99 rises | Allocation pressure may be increasing GC work or CPU contention. | Use JFR to find allocation hot paths; check GC phases and CPU. |
| High allocation, steady post-GC live set, good p99 | Objects are short-lived and the collector handles the workload. | No reason yet to switch collectors; optimize allocations only if CPU/throughput requires it. |
| Post-GC live set climbs across cycles | Object retention/cache growth or workload holding more data. | Check heap histograms, heap dumps, and dominator trees. |
| RSS rises while heap used stays steady | Native memory, thread stacks, metaspace, code cache, or mappings may be growing. | Use NMT, JMX non-heap, and OS metrics to categorize. |
| p99 rises while GC pauses stay flat | Bottleneck may lie in queues, locks, CPU throttling, I/O, or downstream. | Correlate request traces and thread/CPU/queue metrics. |
| Long safepoint time-to-reach, short GC phases | Threads taking long to reach a safe state. | Investigate thread states, long-running native/Java activity, and thread counts. |
| Long GC pauses, steady allocation, high live set | Many live objects or collector phase/heap geometry costs. | Inspect evacuation/remark/Full GCs and live-set profiles. |

These are hypotheses to investigate, not automatic conclusions. Always confirm with traces/logs/profilers and repeat on equivalent workloads.

## 12. Avoiding Measurement Pitfalls

- **Looking only at averages:** averages can hide p99 and outliers.
- **Measuring only the handler:** omitting queues and networks makes latency look artificially low.
- **Using closed-loop everywhere:** when the system slows, clients slow down and fail to reflect sustained incoming load.
- **Ignoring coordinated omission:** the load generator fails to issue requests on schedule during pauses.
- **Treating sampled allocations as exact bytes:** JFR sampling is an estimate; understand weights and event configuration.
- **Equating allocation with live set:** allocated objects can die rapidly.
- **Equating RSS with heap:** RSS includes many native areas and shared pages.
- **Comparing windows with unequal load:** differing request rates or payloads make results incomparable.
- **Changing multiple flags at once:** you cannot tell which change made the difference.
- **Looking only at GC logs:** latency can stem from CPU throttling, locks, queues, or downstream services.

## 13. When Should You Actually Change GC Configuration?

Consider changing the collector or GC-related flags only with repeatable evidence:

1. p95/p99 violates SLOs under a representative workload.
2. GC pauses or GC CPU correlate clearly with latency spikes or throughput loss.
3. Logs/JFR pinpoint a specific phase or pressure, not just a line saying "GC occurred."
4. Queueing, CPU throttling, lock contention, I/O, and downstream latency have been ruled out.
5. Allocation rate, post-GC live set, and memory headroom are understood.
6. There is a clear hypothesis stating which metric the change will improve and which metrics it may affect.

Before switching collectors:

- Inspect allocation hot paths and cut unnecessary allocations if that is the bottleneck.
- Check object retention and cache growth if the live set is climbing.
- Check heap headroom and container memory limits.
- Check whether GC workers suffer CPU quota/throttling or CPU contention.
- Compare suitable collectors on the target JDK using identical load tests and SLOs.

Change one factor at a time, run multiple iterations, and keep the baseline configuration for rollback. Evaluate p95/p99, throughput, allocations, GC CPU, pauses, RSS/cgroup, and error rates simultaneously. A collector with shorter pauses yet higher CPU or larger RSS may not fit production limits.

## 14. Use Modern Logging, Avoid Legacy GC Logging Flags

Modern JDKs use Unified Logging. Use:

```text
-Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags
```

Legacy options such as `-XX:+PrintGCDetails` and `-XX:+PrintGCDateStamps` belong to pre-Unified-Logging configuration. Do not put them in new configurations; use `-Xlog` for consistently managed tags, levels, and output rotation.

JFR, JMX, unified GC/safepoint logs, and process/container metrics are all usable on modern JDKs. Confirm which events and options are supported by the exact JDK vendor/build being deployed.

## 15. Pre-Change Checklist for GC

- [ ] Defined p95/p99 and latency start/end boundaries.
- [ ] Load test is representative in payload, throughput, concurrency, and request pattern.
- [ ] Warm-up is separated from steady-state; multiple runs performed.
- [ ] Recorded p50/p95/p99, throughput, queue depth, timeouts, and error rate.
- [ ] Allocation rate measured and documented as exact counter or JFR estimate.
- [ ] Distinguished allocation rate from post-GC live set.
- [ ] GC logs/JFR share the same timestamp window as request metrics.
- [ ] Distinguished GC pauses from safepoint time-to-reach.
- [ ] RSS/process and cgroup memory tracked separately from heap.
- [ ] Checked Metaspace, direct buffers, thread count, Code Cache, and native memory when RSS rises.
- [ ] Ruled out CPU throttling, queueing, locks, and downstream latency.
- [ ] Have a hypothesis, one change at a time, success criteria, and a rollback plan.

## 16. Key Takeaways

- p95/p99 must come from request histograms with a consistent latency definition.
- Allocation rate measures object creation speed; live set measures surviving objects.
- JFR allocation samples help find allocation sources and estimate volume, not count every exact byte.
- HotSpot's thread allocated-byte counter is a per-thread extension and excludes other workers and native allocations.
- RSS is an OS process-level metric; it is not synonymous with heap used or heap committed.
- Read GC pauses, safepoints, allocations, and request latency on the same timeline.
- High p99 is not automatically GC; high RSS is not automatically heap; high allocation is not automatically a leak.
- Change collectors/flags only after isolating the bottleneck and establishing a repeatable baseline.
- Use Unified Logging `-Xlog` and JFR instead of legacy GC logging flags.

Before changing GC, prove the link between request tail latency, allocation pressure, GC phases, and memory footprint using data from the same measurement window. If p99 is bad while GC pauses do not rise, look for bottlenecks outside GC. If RSS rises while the heap is steady, categorize native memory. A solid baseline enables targeted, verifiable changes.

## References

- [Garbage Collection Tuning Guide – Java SE 16](https://docs.oracle.com/en/java/javase/16/gctuning/)
- [Garbage Collection Tuning Guide – Java SE 26](https://docs.oracle.com/en/java/javase/26/gctuning/)
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/26/jfapi/)
- [ThreadMXBean – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.management/com/sun/management/ThreadMXBean.html)
- [MemoryMXBean – Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryMXBean.html)
- [jcmd – Java SE 26 Tools Reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [Unified Logging – Java SE 26 Tools Reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
