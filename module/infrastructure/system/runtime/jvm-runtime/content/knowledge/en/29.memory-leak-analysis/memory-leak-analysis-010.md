# Verifying the Fix Under Repeated Load with Identical Measurement

## 1. Purpose of Verification

A memory leak fix is only trustworthy when memory behavior stays stable across multiple equivalent workload cycles. A single short run is not enough: heap may drop after GC while direct buffers keep growing; RSS may retain a high-water mark even after the allocator frees blocks; caches may grow during warm-up and then plateau; or a leak may only appear after the second run when resource lifecycles repeat.

Verification must answer:

1. Does the fix eliminate the cause retaining unnecessary objects/resources?
2. When repeating the same workload, does the amount of memory retained after each cycle keep increasing?
3. Are heap, Metaspace, direct buffers, threads, native memory, and process/container memory stable?
4. Are throughput, latency, error rate, and correctness preserved or improved?
5. Are the results reproducible on the same environment and with the same measurement method?
6. If the result fails, is there sufficient evidence to roll back and continue investigating?

This lesson falls within the scope of JVM memory leak analysis: from Java heap and GC to Metaspace, code cache, threads, direct/off-heap memory, native allocations, OS, and containers. The goal is to verify a fix using a repeatable experiment rather than relying on a single snapshot or a single restart.

## 2. Distinguishing Leaks, Allocation Churn, and High-Water Marks

### 2.1. Memory Leaks in the Java Heap

Heap leaks typically occur when objects are no longer needed yet remain reachable from GC roots. Common sources include:
- Caches without bounds or eviction.
- Collections, queues, or maps retaining data after processing.
- Static registries, listeners, or callbacks not detached.
- `ThreadLocal` tied to long-lived workers.
- Session/request contexts retained after completion.
- Old class loaders still retained after redeploy.

A key indicator is that the live set or retained objects grow across equivalent workload cycles.

### 2.2. Allocation Churn

Allocation churn is a high object-creation rate where most objects are reclaimed once no longer reachable. The allocation rate can be high while post-GC heap remains stable.

A fix might reduce churn without changing the live set; conversely, a leak fix might stabilize the live set even though the allocation rate stays high. Therefore, measure both allocation rate and retained/after-GC memory.

### 2.3. Native/Off-Heap Growth

A stable heap does not rule out off-heap leaks. Check:
- Direct/mapped buffers.
- Metaspace and class loaders.
- Code cache.
- Platform thread stacks.
- JNI/native library allocations.
- Allocator arenas or pools.
- Memory-mapped files and shared mappings.
- Cgroup file/kernel memory.

JMX, NMT, RSS/PSS, and cgroups measure different scopes. Do not add them into a single sum without understanding their scopes and overlaps.

### 2.4. High-Water Mark Does Not Automatically Prove a Leak

An allocator can retain allocated regions for reuse rather than returning them immediately to the OS. RSS may therefore fail to drop after the workload ends, even though allocations have been freed.

Caches or buffer pools can also grow during warm-up and then reach a steady bound. Check the trend across multiple cycles and check whether the pool is bounded.

A more reliable sign of a leak is when usage after each equivalent cycle keeps rising without plateauing, while unneeded objects/resources are found still retained or allocation/free evidence shows resources are not being released.

## 3. Writing Hypotheses and Acceptance Criteria Before Running

### 3.1. Hypotheses Must Be Testable

A hypothesis should state clearly:
- **Symptom:** which metric is increasing and under what conditions?
- **Cause:** which object/resource is being retained or not freed?
- **Fix:** what lifecycle or ownership change is made?
- **Prediction:** which metrics must change after each cycle?
- **Falsification condition:** what outcome would show the fix did not address the cause?

Example:

~~~text
Symptom:
  Heap after-GC grows after each identical import batch.

Suspected cause:
  A per-request cache retains entries whose lifecycle has ended.

Fix:
  Tie cache lifecycle to the batch and bound the entry count.

Prediction:
  After draining each batch, heap after-GC reaches a plateau.
  Cache entry count does not grow across batches.
  RSS stabilizes after warm-up.
  Throughput and error rate do not degrade.

Falsifies hypothesis:
  Cache size stabilizes yet heap retained size keeps growing;
  must find another owner using heap dump/dominator tree.
~~~

### 3.2. Set Thresholds Before Viewing Results

Do not set criteria after seeing the candidate. Specify:
- Maximum acceptable memory growth per cycle.
- Maximum slope per minute or per request count.
- Observation duration after drain.
- Number of repeated cycles.
- Thresholds for p95/p99 latency, throughput, and error rate.
- Minimum RSS/cgroup headroom.
- Stop conditions if OOM, restart, or resource exhaustion occurs.

Exact thresholds depend on workload and SLOs. Illustrative example: after warm-up, the after-GC live set grows by no more than 1% of heap max over 5 identical cycles with no continuous upward trend. Do not treat this figure as a universal standard for every application.

### 3.3. Distinguish Target Metrics from Guardrails

If the goal is eliminating a heap leak, retained/after-GC heap is the primary metric. Guardrails include:
- Throughput and latency.
- Error/timeout rate.
- Allocation rate and GC CPU.
- RSS/PSS and cgroup memory.
- Direct buffers, thread count, Metaspace.
- Queue depth and in-flight requests.

A fix that lowers heap while making direct memory grow is not a passing result.

## 4. Standardizing Baseline and Candidate Environments

### 4.1. Record the Exact Runtime

Save:
- JDK vendor, version, build, and JVM implementation.
- Collector and all JVM flags.
- `Xms`/`Xmx`, Metaspace/code cache/stack flags.
- NMT/JFR/GC logging settings.
- OS/kernel, CPU model, and architecture.
- Container image, memory limit, CPU quota, and cgroup version.
- Application build/commit/image digest.
- Dependency and native library versions.

Do not compare two runs if JDK, collector, or container limits differ without recording it.

### 4.2. Run Baseline and Candidate in Separate Processes

Baseline is the pre-fix version; candidate is the version with the fix applied. Each version should run in a fresh process so state, class loaders, caches, or allocator state from a prior run do not affect the next.

Keep identical:
- JVM flags and resource limits.
- Input data and dataset reset.
- Request mix, payload size, and concurrency.
- Ramp-up, warm-up, and measurement duration.
- Dependency behavior and network conditions.
- Monitoring interval and recording settings.

If a flag must change for the candidate to start, record it as an independent variable and do not attribute the entire difference to the code fix.

### 4.3. Reduce Environmental Noise

Avoid running baseline and candidate simultaneously on the same host if they contend for CPU/memory. If they must run in parallel, allocate isolated resources and document the noise level.

Check for CPU throttling/noisy neighbors, host memory pressure and swap, disk I/O when GC logs or dumps are written, database/cache warm-up, traffic bursts or background jobs, autoscaling, and pod rescheduling.

If the environment changes between two runs, rerun or mark the result as inconclusive.

## 5. Designing a Repeatable Load Cycle

A cycle should have identical phases marked with timestamps:

1. **Start:** launch the process with the recorded configuration.
2. **Warmup:** load classes, establish connections, and warm up JIT and caches.
3. **Baseline window:** record memory and performance before applying verification load.
4. **Load:** run the exact defined workload, data, concurrency, and duration.
5. **Drain:** stop generating new requests/tasks and wait for in-flight requests and queues to finish.
6. **Quiescence:** wait for the system to settle for a fixed period.
7. **Measurement:** record metrics at the same lifecycle point.
8. **Repeat:** rerun the same workload without restarting the process between cycles, unless the test scenario requires a restart.

Repeat enough cycles to observe a trend. Three cycles can catch some repeatable bugs; five to ten cycles usually provide more points for a trend. For slow leaks, longer duration or higher request volume is needed.

### 5.1. Why Drain and Quiescence Are Required

If memory is captured while requests are still in flight, valid objects are still actively in use. Comparing two captures at different queue states can produce false conclusions.

Drain brings the workload to an equivalent state. Quiescence is a fixed wait period giving background cleanup, async completion, and natural GC a chance to progress.

Do not force `System.gc()` in one run and not in the other. Explicit GC can alter timing and cause pauses; use it only when it is a predefined part of the protocol executed identically for both baseline and candidate.

### 5.2. Do Not Reset State Between Cycles When Testing Cumulative Leaks

Restarting the process or clearing caches between cycles can mask leaks that only appear when lifecycles repeat. When testing accumulation within a single process, keep the process alive across cycles.

You can add a separate cold-start test, but do not mix its results with cumulative measurements.

## 6. Keeping Workload and Measurement Identical

### 6.1. Define Workload with Concrete Parameters

Record the number of requests or records per cycle, request mix and payload distribution, concurrency/virtual users, ramp-up and think time, target request rate, dataset and initial state, load/drain duration, cycle count, and inter-cycle pause.

Do not simply write "medium load" or "stress test." The workload must be specific enough to rerun.

### 6.2. Fix the Measurement Interval

Use the same sampling interval, e.g., 5 seconds or 10 seconds, for both baseline and candidate. Synchronize timestamps across load generator, APM, GC logs, JFR, and cgroup metrics.

If the sampling interval changes, slopes and peaks may no longer be directly comparable.

### 6.3. Fix Data Sources and Calculation Methods

Example:
- Heap used/committed/max: `MemoryMXBean` or the same version of the metric exporter.
- Heap after-GC: taken from GC logs or JFR at equivalent collections.
- Direct buffers: `BufferPoolMXBean`.
- Metaspace/code cache: `MemoryPoolMXBean` and NMT.
- Native categories: NMT baseline/diff.
- Process memory: RSS/PSS/Private Bytes from the OS.
- Container memory: cgroup counters.
- Performance: the same APM/load generator.

Do not use a heap histogram on baseline and RSS on candidate and conclude the fix reduced memory.

## 7. Metric Set to Record Each Cycle

| Group | Metric | Purpose |
|---|---|---|
| Java heap | used, committed, max | Track capacity and headroom |
| Live set | after-GC occupancy, retained size | Detect growing live data |
| Allocation | bytes/s, allocation per request | Distinguish churn from retention |
| GC | count, pause, concurrent duration, GC CPU | Check collector impact |
| Metaspace | used/committed, class loader count | Detect metadata/class loader growth |
| Code cache | used/free, compilation activity | Detect code cache pressure |
| Direct/mapped | count, totalCapacity, memoryUsed | Track off-heap buffers |
| Threads | live/peak/platform thread count | Detect thread/resource leaks |
| Native memory | NMT category reserved/committed/diff | Identify growing JVM categories |
| OS process | RSS/PSS/Private Bytes, VSZ | Measure process footprint |
| Container | memory.current/max/events, CPU throttling | Determine cgroup limits |
| Application | throughput, p95/p99, errors, queue depth | Ensure behavior does not regress |

Save raw data, not just dashboard screenshots or final values. State units explicitly: bytes, MiB, count, milliseconds, requests/s.

## 8. Collecting Consistent Heap and GC Evidence

### 8.1. GC Logs

On JDK 9 and later, unified logging can be enabled in the test configuration:

~~~bash
-Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

Use the same logging level and rotation for baseline/candidate. Cross-reference pre/post heap and post-collection occupancy, collection cause and GC type, pause duration and total pause, promotion/old occupancy, concurrent cycle duration, and allocation stalls or evacuation failures if any.

Do not compare GC counts alone. The candidate might run faster and process more requests, so normalize by request count or bytes of data.

### 8.2. Heap Info and Histograms

You can capture a heap snapshot:

~~~bash
jcmd <pid> GC.heap_info
~~~

Histogram:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Syntax and semantics depend on the JDK. Histograms can consume CPU and cause pauses; check the runtime's `help` and capture at the same lifecycle point in both versions.

### 8.3. Heap Dumps and Retained Graphs

If the hypothesis involves object retention, take a heap dump at the same phase, e.g., after the fifth cycle and after drain/quiescence:

~~~bash
jcmd <pid> GC.heap_dump /secure/path/candidate-cycle-05.hprof
~~~

Use a tool like Eclipse MAT to compare class histograms and instance counts, retained size and dominator trees, paths to GC roots, cache/map/queue sizes, `ThreadLocal`/static field/listener references, and object graphs of resources whose lifecycle has ended.

Heap dumps can cause pauses, produce large files, and contain sensitive data. Evaluate disk, latency impact, and access permissions before running. Do not capture baseline/candidate dumps with different options.

### 8.4. Do Not Confuse Allocation Samples with Total Allocations

JFR allocation samples are useful for finding prominent allocation call paths, but it is sampling. Use the same JDK, settings, duration, and event configuration for both versions.

If exact total bytes are needed, use an appropriate counter/profiler or dedicated allocation measurement. Do not extrapolate total allocation from sample counts.

## 9. Measuring Metaspace, Direct Buffers, Threads, and Native Memory

### 9.1. JMX Memory Pools

`MemoryMXBean` and `MemoryPoolMXBean` report heap/non-heap pool usage. Record Metaspace, Compressed Class Space, and Code Cache if provided by the runtime.

`BufferPoolMXBean` for direct/mapped pools:

~~~java
for (java.lang.management.BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf("%s,%d,%d,%d%n",
        pool.getName(), pool.getCount(),
        pool.getTotalCapacity(), pool.getMemoryUsed());
}
~~~

Use the same JDK and metric exporter in both runs. Pool names depend on the runtime.

### 9.2. Native Memory Tracking

If NMT was enabled at startup:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory summary.diff
~~~

You can compare Class, Thread, Code, GC, Compiler, and Internal groups. NMT does not cover every third-party native library allocation; state that limitation explicitly in the report.

NMT has overhead. Enable the same mode on baseline/candidate and evaluate impact; do not enable it only on the candidate and compare against a baseline without NMT.

### 9.3. Thread Count and Native Stacks

Use `ThreadMXBean` or a metric exporter to record live/peak thread counts. On Linux, cross-check:

~~~bash
ps -p <pid> -o pid,nlwp,rss,vsz,%cpu
cat /proc/<pid>/status
~~~

Thread dumps help identify which threads remain alive after each cycle. If thread count grows after each batch, check executor lifecycle, schedulers, listeners, and native thread creation.

### 9.4. OS and Cgroup Memory

Linux:

~~~bash
cat /proc/<pid>/smaps_rollup
cat /proc/<pid>/cgroup
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

If the process belongs to a sub-cgroup, use the exact path. Cgroups can account for file cache, kernel memory, and other processes; do not equate `memory.current` with JVM RSS.

On Windows, record the same Working Set, Private Bytes, and Virtual Size counters via Performance Monitor or process APIs. Do not compare Working Set directly with heap used.

## 10. Java Sampler for Periodic Snapshots

The example below records basic JVM metrics at a fixed interval. Run the exact same sampler and interval on baseline/candidate. This is a snapshot sampler and does not replace GC logs, JFR, or OS metrics.

~~~java
import java.lang.management.*;
import java.time.Instant;
import java.util.concurrent.TimeUnit;

public final class MemoryCycleSampler {
    private static long poolUsed(String token) {
        long total = 0;
        boolean found = false;
        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {
            if (pool.getName().toLowerCase().contains(token)) {
                MemoryUsage usage = pool.getUsage();
                if (usage != null && usage.getUsed() >= 0) {
                    total += usage.getUsed();
                    found = true;
                }
            }
        }
        return found ? total : -1;
    }

    private static long bufferUsed(String name) {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
            if (pool.getName().equalsIgnoreCase(name)) {
                return pool.getMemoryUsed();
            }
        }
        return -1;
    }

    private static long gcTotal(boolean time) {
        long total = 0;
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            long value = time ? gc.getCollectionTime() : gc.getCollectionCount();
            if (value >= 0) {
                total += value;
            }
        }
        return total;
    }

    public static void main(String[] args) throws Exception {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        ThreadMXBean threads = ManagementFactory.getThreadMXBean();

        System.out.println(
            "timestamp,heapUsed,heapCommitted,nonHeapUsed,metaspaceUsed," +
            "codeCacheUsed,directUsed,mappedUsed,threads,peakThreads,gcCount,gcTimeMs"
        );

        for (int i = 0; i < 720; i++) {
            MemoryUsage heap = memory.getHeapMemoryUsage();
            MemoryUsage nonHeap = memory.getNonHeapMemoryUsage();

            System.out.printf(
                "%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d%n",
                Instant.now(),
                heap.getUsed(),
                heap.getCommitted(),
                nonHeap.getUsed(),
                poolUsed("metaspace"),
                poolUsed("code"),
                bufferUsed("direct"),
                bufferUsed("mapped"),
                threads.getThreadCount(),
                threads.getPeakThreadCount(),
                gcTotal(false),
                gcTotal(true)
            );

            TimeUnit.SECONDS.sleep(5);
        }
    }
}
~~~

This example samples for one hour at a 5-second interval. Adjust duration to fit the experiment, keeping it identical across both versions. If a pool does not exist, the sampler logs `-1`; do not interpret `-1` as zero usage.

GC count/time are cumulative since JVM startup, and collection time is not necessarily total GC CPU time. When analyzing, compute deltas between snapshots and combine with GC logs/JFR.

## 11. Calculating Growth Trends Across Cycles

### 11.1. Slope Over Time

For a metric such as post-drain heap after-GC or direct memory:

~~~text
growth slope = (value_end - value_start) / elapsed_time
~~~

Units can be MiB/minute. Use multiple measurement points to fit the trend instead of taking only the first and last snapshots. A single outlier can skew the slope.

### 11.2. Normalizing by Workload

If completed request counts differ across runs, also compute:

~~~text
growth per request =
  (retained_bytes_after - retained_bytes_before) / completed_requests
~~~

Or per batch:

~~~text
net retained growth per cycle =
  post-drain value of cycle N - post-drain value of cycle N-1
~~~

Compare baseline and candidate using the same units. If the candidate processes more requests, absolute byte growth might be higher while growth/request is lower.

### 11.3. Identifying Plateaus

A pool may grow during warm-up and then stabilize. Distinguish:
- **Warmup growth:** initial rise from JIT, caches, connection pools, and class loading.
- **Bounded retention:** grows up to a limit and then plateaus.
- **Leak trend:** continues growing across equivalent cycles with no limit or plateau.
- **Transient in-flight memory:** drops after drain/quiescence.
- **Allocator high-water mark:** RSS stays high while allocation/ownership evidence shows memory is reusable.

The candidate passes when the slope of the leak-related metric drops within the predefined threshold and shows no upward trend across observed cycles.

### 11.4. Using Medians and Variability

Execute multiple independent runs. Report the median, min/max or appropriate percentiles, and variability. If the difference between baseline and candidate is smaller than environmental noise, there is insufficient basis to claim the fix works.

Do not cherry-pick the best-looking run. Keep raw samples and calculation methods so others can reproduce them.

## 12. Comparing Baseline and Candidate

The results table must use the same lifecycle window and identical units:

| Metric after warmup/drain | Baseline | Candidate | Conclusion |
|---|---:|---:|---|
| Heap after-GC | Measured value | Measured value | Does the live set plateau? |
| Retained size of suspected object group | Measured value | Measured value | Does the reference chain still exist? |
| Direct buffer memory | Measured value | Measured value | Does it grow across cycles? |
| Metaspace | Measured value | Measured value | Are class loaders/metadata stable? |
| Code cache | Measured value | Measured value | Is there pressure or abnormal growth? |
| Platform thread count | Measured value | Measured value | Are threads accumulating? |
| NMT Thread/GC/Class/Code | Measured value | Measured value | Which native categories changed? |
| RSS/PSS | Measured value | Measured value | Does process footprint plateau? |
| Cgroup memory | Measured value | Measured value | Is headroom intact with no OOM events? |
| Growth bytes/request | Measured value | Measured value | Did the slope drop to an acceptable threshold? |
| p99/throughput/errors | Measured value | Measured value | Does application behavior meet SLOs? |

Do not fill predicted numbers into the results columns. Attach links or artifact names for each value.

### 12.1. Confirmed Fix

Results support the fix when:
- Metrics linked to the leak cause no longer grow across cycles.
- Objects/resources are no longer retained beyond their expected lifecycle.
- Post-warmup/drain slope stays within acceptable thresholds.
- Growth did not shift into direct memory, Metaspace, threads, or another native category.
- Throughput, latency, correctness, and error rate meet guardrails.
- Results are reproducible across multiple runs or canaries.

### 12.2. Unconfirmed Fix

Do not mark as pass if:
- Only heap used drops while RSS/direct memory keeps rising.
- Only one cycle looks good and subsequent cycles rise again.
- The process restarts mid-measurement, wiping accumulated state.
- The candidate ran fewer requests than the baseline.
- Sampling intervals or metric sources differed.
- There is no evidence regarding owners or resource lifecycles.
- Differences fall within noise and cannot separate the two versions.

## 13. Example: Verifying a Fix for Unbounded Object Caching

Suppose a batch data-import service had an old version storing each batch's results in a static map without removing entries. The fix bounds the cache and removes data per batch lifecycle.

Design:

1. Use the exact same dataset of 100,000 records per batch.
2. Keep concurrency and import rate identical.
3. Warm up once, then run 8 consecutive batches in the same process.
4. After each batch, drain queues and wait 30 seconds for quiescence.
5. Record natural heap after-GC, cache entry count, retained size when taking snapshots, RSS, direct buffers, and thread count.
6. Repeat the entire protocol on baseline and candidate in separate processes.
7. Compare post-drain memory from batch 2 through batch 8, excluding initial warm-up per the defined protocol.

Expected results:
- Baseline: cache entry count and retained size grow with each batch.
- Candidate: cache entry count is bounded or returns to baseline after each batch.
- Candidate: heap after-GC plateaus; RSS may retain a high-water mark but does not grow cycle over cycle.
- Throughput and p99 do not regress outside thresholds.
- Heap dumps show the reference chain retaining cache entries disappeared or shrank as predicted.

If heap after-GC stabilizes while RSS still grows, continue investigating direct buffers, NMT, threads, and allocators. Do not attribute every RSS change to the cache.

## 14. Stop Conditions, Rollback, and Handling Inconclusive Results

### 14.1. Stop the Test When

- OOM, container OOM-kill, or restart occurs.
- RSS/cgroup memory hits a safety threshold.
- Error rate, timeouts, or p99 exceed guardrails.
- Queue depth grows uncontrollably.
- Throughput drops sharply or dependencies are overloaded.
- Disk approaches full while writing GC logs/JFR/heap dumps.
- Instrumentation overhead distorts the workload.

Record the stop timestamp, final metrics, and existing artifacts. Do not delete data or restart before saving needed evidence if incident procedures permit.

### 14.2. Rollback

If the candidate causes a regression:
1. Stop the rollout or load test.
2. Save candidate logs, metrics, and revision.
3. Restore the saved baseline code/config.
4. Restart per deployment policy if changes require startup.
5. Verify the process is running the exact revision and flags.
6. Run smoke tests and check health/error rate.
7. Document the rollback reason and next hypothesis.

### 14.3. Inconclusive Results

Record INCONCLUSIVE if workloads were not equivalent, duration was too short, the environment was noisy, cycle count was insufficient, or metrics did not measure the suspected region.

Do not turn INCONCLUSIVE into PASS merely because no OOM occurred. Extend duration, add metrics, or build a smaller reproduction and rerun.

## 15. Verification Protocol and Report Template

~~~text
Experiment ID:
Incident / issue:
Application baseline revision:
Application candidate revision:
JDK vendor/version/build:
Collector and JVM flags:
OS / container / CPU quota / memory limit:

Leak hypothesis:
Suspected owner/resource:
Code fix:
Primary acceptance metric:
Guardrail thresholds:

Workload:
Dataset and reset procedure:
Concurrency / rate:
Warmup duration:
Load duration per cycle:
Drain procedure:
Quiescence duration:
Number of repeated cycles:
Sampling interval:

Measurement sources:
  Heap / GC:
  JMX / BufferPool:
  Metaspace / Code Cache:
  Thread count / dump:
  NMT:
  RSS / PSS / Private Bytes:
  Cgroup:
  JFR / heap dump:

Baseline artifacts:
Candidate artifacts:
Raw data location and checksums:

Post-drain growth slope:
Growth per request/cycle:
Retained object/resource evidence:
Performance comparison:
Environment variance:

Decision: PASS / FAIL / INCONCLUSIVE
Rollback performed:
Post-rollback verification:
Remaining risks:
Next experiment:
~~~

Reports must retain raw data, command lines, timestamps, and checksums. Specify how many cycles ran and which cycles were excluded from analysis, along with reasons.

## 16. Common Mistakes

| Mistake | Why It Skews Conclusions | Better Practice |
|---|---|---|
| Running only one batch | Cumulative leaks may not surface yet | Repeat many cycles in the same process |
| Restarting between cycles | Wipes accumulated state | Keep the process alive in the main test |
| Comparing different workloads | Memory differs due to amount of work | Fix inputs, rates, and concurrency |
| Capturing memory while queues have backlog | In-flight objects get mistaken for leaks | Drain and wait identically for quiescence |
| Looking only at heap used | Misses native/off-heap growth | Measure heap, direct, NMT, RSS, and cgroup |
| Looking only at RSS | Allocator/high-water marks get mistaken for leaks | Verify ownership, allocation/free, and plateau |
| Calling `System.gc()` inconsistently | Changes timing and pauses | Use natural GC or identical explicit protocol |
| Enabling JFR/NMT only on candidate | Different overhead and coverage | Configure identically in both runs |
| Using allocation samples as total bytes | Sampling does not record every allocation | Use appropriate counters/profilers |
| Comparing absolute numbers when throughput differs | Not normalized by work | Compute bytes/request or bytes/batch |
| Keeping only dashboard screenshots | Cannot re-analyze | Save raw samples and artifacts |
| Declaring pass because no OOM occurred | Leak may be slow and not yet hit limit | Evaluate slope across multiple cycles |
| No rollback criteria defined | Candidate may keep causing harm | Define stop/rollback before testing |

## 17. Checklist for Completing Fix Verification

- [ ] Document hypothesis, suspected cause, and acceptance metrics before running.
- [ ] Record baseline revision, candidate revision, JDK, flags, and container limits.
- [ ] Standardize dataset, workload, concurrency, warm-up, and duration.
- [ ] Run baseline/candidate in separate processes.
- [ ] Keep the process alive across multiple cycles of the same test.
- [ ] Drain and quiesce at the same checkpoint before measuring.
- [ ] Use the same sampling interval and JMX/NMT/JFR/GC logging settings.
- [ ] Record heap after-GC, allocation, direct buffers, Metaspace, code cache, and thread count.
- [ ] Record RSS/PSS/Private Bytes and cgroup memory/CPU events.
- [ ] Compute growth slope and bytes/request or bytes/cycle.
- [ ] Compare retained object/resource evidence when needed.
- [ ] Check throughput, latency, error rate, and correctness.
- [ ] Repeat enough cycles and runs to distinguish trends from noise.
- [ ] Save raw artifacts, timestamps, commands, and checksums.
- [ ] Mark PASS/FAIL/INCONCLUSIVE against predefined criteria.
- [ ] Keep rollback and post-rollback verification ready if the candidate fails.

## 18. Key Takeaways

Verifying a memory leak fix requires the same workload, same environment, same measurement method, and multiple repeated cycles. Warm up, run load, drain, wait for quiescence, and record metrics at the same lifecycle checkpoint. Keep the process alive across cycles when testing for cumulative memory growth.

Measure heap after-GC/live set, allocation rate, retained objects, Metaspace, code cache, direct buffers, thread count, NMT, RSS/PSS, and cgroups simultaneously. Compute slope over time and bytes per request/batch; distinguish warm-up growth, bounded retention, allocator high-water marks, and continuing leaks.

A fix is confirmed only when the cause-related upward trend disappears, memory pressure has not shifted to another region, and performance/correctness still meet guardrails. Save raw evidence, repeat experiments, and keep a rollback path. If data is insufficient or environments are not equivalent, conclude inconclusive and continue verifying.
