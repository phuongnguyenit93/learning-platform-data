# Tail Latency vs GC Pause Time in Java 15+

## 1. Understanding the Two Types of Latency Correctly

A Java service may record a **maximum GC pause of only 7 ms** while simultaneously experiencing a **request p99.9 of 150 ms**. These two figures do not contradict each other, because they **do not measure the same event**:

- **Tail latency**: the slowest values in the **distribution of request/operation completion times**. Common metrics are `p95`, `p99`, `p99.9`, and `max`.
- **GC pause time**: the duration of **a single pause or pause phase of application threads** caused by garbage collection; recorded via GC logging or Java Flight Recorder (JFR).
- **GC cycle duration**: the time of an entire collection cycle; with concurrent collectors, most work can run **while the application keeps executing**, so the entire cycle duration cannot be lumped together as an STW pause.

`ms` is a shared unit, yet the **sample units** differ: each request is one latency sample, and each GC pause is one pause sample. `Request p99` is not `GC p99`, and `GC max pause` is not a hard ceiling on how long an API takes to respond.

This lesson applies to Java 15 and **current JDKs**. Java 15 was the milestone where ZGC and Shenandoah became production-supported collectors under JEP 377/JEP 379, though newer JDKs changed certain modes/flags; the guidance below recommends only practices applicable today.

## 2. Request Measurement Boundaries Matter More Than Metric Names

A request might travel through:

~~~text
Client → Proxy/LB → queue → Java worker → DB/RPC → serialize → network → Client
                    ↑              ↑           ↑
                  queue          CPU/lock      downstream
~~~

Under a simple sequential model:

~~~text
request elapsed ≈ queue wait + app work + downstream wait + network/response
~~~

This is a **conceptual diagram**, not an additive formula for all spans in concurrent systems: when RPCs execute in parallel, spans overlap. Measure **wall elapsed time from the start mark to the end mark of a defined boundary**, then use span breakdowns to find where time was spent.

| Boundary | Includes | May Exclude |
| --- | --- | --- |
| Client round-trip | From client send to response received | Per-JVM / downstream details |
| Edge/LB request | Time received/served at proxy | Part of client network and pre-edge steps |
| Service ingress → response | From service entry to completion | Queue/transport before entering the service |
| Handler/worker execution | Running handler code | **Pre-handler queue**, post-handler I/O |
| DB/RPC span | Specific downstream call duration | Remainder of the request |
| GC STW pause | JVM stop-the-world time during a GC phase | Queue, DB, network, locks, JIT, full request |

**Do not treat a `handler_duration_ms` metric as client experience** if requests can sit in a queue before reaching the handler. For async APIs, do not stop recording duration as soon as the callback is enqueued if the response is not yet complete.

### Causes of Tail Latency Even When GC Pauses Are Short

1. Saturated thread pool or event loop: requests wait in queues.
2. Slow database/query plan or connection pool: waiting on downstream.
3. Retries/timeouts/fan-out: one request waits on multiple dependencies.
4. Thread lock contention, blocking I/O, mild deadlocks, or heavy contention.
5. Container CPU throttling, OS scheduler, noisy neighbors, page faults.
6. Warm-up: JIT compilation, class loading, cache misses, TLS handshakes.
7. Concurrent GC competing for CPU, allocation stalls, or insufficient heap headroom **without a long GC STW pause**.
8. Actual GC pauses, safepoint synchronization, and other JVM pause intervals.

GC is **one possible cause among many**, not the definition of tail latency.

## 3. A Percentile Is a Position in a Distribution, Not a Guarantee

Suppose **1,000 requests** are sorted in ascending order of latency. Using the **nearest-rank** rule in this example, the position of percentile `p` is `ceil(N × p)` with 1-based indexing.

| Sample Group | Request Count | Latency per Request |
| --- | ---: | ---: |
| Normal | 900 | 12 ms |
| Moderately slow | 90 | 20 ms |
| Slow due to downstream | 9 | 150 ms |
| Slow due to queue | 1 | 600 ms |
| Total | **1,000** | |

Since positions 1–900 are 12, 901–990 are 20, 991–999 are 150, and position 1,000 is 600:

| Metric | Result by Nearest-Rank |
| --- | ---: |
| `mean` | **14.55 ms** |
| `p50` | **12 ms** |
| `p90` | **12 ms** |
| `p95` | **20 ms** |
| `p99` | **20 ms** |
| `p99.9` | **150 ms** |
| `max` | **600 ms** |

`p99=20 ms` **does not mean** every request is ≤20 ms; there are **10 requests >100 ms** in this exact dataset. `p99.9=150 ms` still hides the single 600 ms outlier at the very end.

**Sampling caution:** with only 100 requests, "p99.9" has very poor resolution. When reading percentiles, check the **sample count, time window, request type, and percentile method** (nearest-rank, interpolation, or histogram approximation). Different telemetry tools may return slightly different p99 values on the same dataset.

Also avoid averaging per-pod or per-minute `p99` values and calling that the cluster-wide `p99`. Percentiles **cannot be aggregated by averaging percentiles**; to measure across a cluster, use histograms/distributions with compatible bucket definitions, units, and windows.

## 4. GC Pauses Are a Distribution of **GC Events**, Not Requests

Suppose within an observation window, the JVM records **four STW GC events** with durations:

~~~text
2 ms, 3 ms, 5 ms, 7 ms
GC event count = 4
GC total pause duration = 17 ms
GC max pause duration = 7 ms
~~~

Now place this next to the 1,000 requests from Section 3:

~~~text
request p99       =  20 ms  (sample: 1,000 requests)
request p99.9     = 150 ms  (sample: 1,000 requests)
request max       = 600 ms  (sample: 1,000 requests)
GC max STW pause  =   7 ms  (sample: 4 pause events)
~~~

Correct: **the numbers measure different things**.

Wrong: "GC max is 7 ms, so GC cannot cause 150 ms latency" or "request p99 is 20 ms, so the JVM paused for GC for 20 ms". Pause metrics **do not directly state** how much time a request spent in a queue, at a safepoint, in the DB, or waiting for CPU.

### When Short Pauses Can Still Lengthen the Tail

In a system **near saturation**, a 7 ms processing pause can let new requests pile up, grow the queue, and require extra time to drain the backlog after the JVM resumes. Requests arriving **after the pause** may still suffer long queue waits. This is a **plausible amplification mechanism**; there is no universal formula like "7 ms pause = 150 ms response".

Conversely, many 150 ms slow requests can come from the DB during intervals with zero GC pauses. Finding the cause requires **timeline + span/queue + resource data**, not just two isolated numbers like max and p99.

## 5. GC Affects Applications Through Multiple Mechanisms

### 5.1. Stop-the-World

During STW phases, application threads pause. In-flight requests can be prolonged, yet **not every request in the window is necessarily affected equally**. Request start time, GC phase, queuing, and execution paths determine the impact.

### 5.2. Concurrent GC Competing for CPU

Low-pause collectors run significant work concurrently with the application. Small STW pauses are an advantage, yet GC threads still consume CPU and memory bandwidth. In a CPU-limited container, application throughput can drop and queues can grow. An improvement on a **GC pause chart** may not produce a matching improvement in **request p99**.

### 5.3. Allocation Stalls and Lack of Headroom

If the allocation rate is high, the heap is nearly full, or the collector cannot reclaim fast enough, allocating threads may have to wait. Some stalls do not appear as a corresponding "GC Pause X ms" line. Measure GC/allocation telemetry, CPU, heap occupancy, and memory limits; do not attribute every stall to STW.

### 5.4. Non-GC Safepoints

The JVM can require safepoints for many reasons; time-to-safepoint waiting intervals also matter. **Not every safepoint is a GC**, and not every request time gap is caused by a safepoint. `-Xlog:safepoint` provides additional data when investigating non-GC interruptions.

### 5.5. A Concurrent Cycle Is Not a Long STW

A 300 ms GC cycle can consist mostly of concurrent phases. Do not read "Concurrent Mark 300 ms" and conclude every application thread froze for 300 ms. Read the actual **pause events** and concurrent phases of the collector in use.

## 6. Low-Latency GC in Java 15 and Newer JDKs

### 6.1. G1

G1 is HotSpot's common default collector, aiming to meet pause targets with high probability while balancing throughput. Illustrative configuration example:

~~~bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=100 -jar app.jar
~~~

`-XX:MaxGCPauseMillis=100` is a **pause-time goal/hint**, **not a hard SLA** for every GC event, and certainly not `request p99 ≤100 ms`. Adjusting pause goals trades off against GC overhead, heap, and throughput; benchmark before and after.

Oracle generally recommends **starting with default G1 and reasonable heap sizing**, then tuning with evidence if SLOs are missed. Do not pin the young generation in a way that disables G1's pause-tuning heuristics just because you copied an old optimization recipe.

### 6.2. Current ZGC

ZGC focuses on very short pauses via concurrent work. Example of selecting the collector:

~~~bash
java -XX:+UseZGC -Xms2g -Xmx2g -jar app.jar
~~~

**2 GiB is an illustrative value**, not a configuration suitable for every workload. The heap must have **headroom** for the live set, allocation spikes, concurrent work, and container memory limits. If memory is too tight, the application can still suffer allocation stalls or lower throughput.

**Avoid obsolete flags:**

- JDK 21 introduced **Generational ZGC** (JEP 439).
- JDK 23 made generational mode the default for ZGC (JEP 474).
- Starting in **JDK 24**, **non-generational ZGC mode was removed** and the `ZGenerational` flag is no longer used as in JDK 21 guides (JEP 490).

In JDK 24+, `-XX:+UseZGC` alone selects generational ZGC. Do not copy `-XX:+ZGenerational` or `-XX:-ZGenerational` from articles written for older versions.

### 6.3. Shenandoah

Shenandoah is a low-pause collector; JEP 379 promoted it to a production option in Java 15. **Packaging availability and specific flags/modes depend on the JDK distribution**. Use it only if your provider/runtime supports and verifies it. Do not assume every JVM ships the same collectors.

### 6.4. Selecting a Collector by **Application SLO**

| Criterion | What to Measure When Comparing Collectors |
| --- | --- |
| Request latency | `p50/p95/p99/p99.9`, max by endpoint and workload |
| GC | STW pause distribution, frequency, cause, allocation stalls |
| Throughput | Completed RPS, offered RPS, work per CPU |
| Reliability | Timeouts, errors, cancellations, dropped requests |
| Resources | CPU utilization/throttling, RSS, heap, memory limit |
| Operations | JDK support, logging/diagnostics, compatibility |

**Do not optimize only a single GC pause chart.** A collector with shorter pauses that consumes more CPU/memory can worsen the overall service tail.

## 7. Measuring Request Latency Properly with `System.nanoTime()`

When measuring elapsed time **within a single JVM**, `System.nanoTime()` is preferable to subtracting two calls to `System.currentTimeMillis()` because it is a monotonic clock for measuring intervals, unaffected directly by wall-clock adjustments.

~~~java
long startNs = System.nanoTime();
try {
    // Synchronous task processing...
    performRequest();
} finally {
    long elapsedNs = System.nanoTime() - startNs;
    // Record elapsedNs into a timer/histogram with explicit units.
}
~~~

**This is illustrative code, not standalone**, because `performRequest()`/timer belong to application code.

For async `CompletionStage`/reactive HTTP, a `finally` block in the enqueue method usually finishes too early. Store the arrival timestamp when the request arrives and record at **the moment the response finishes at the SLO boundary**, including errors/timeouts. If requests queue before the handler runs, starting the timer inside the handler **omits queue wait**.

Do not directly compare raw `nanoTime()` values between **two different JVMs**; it is not a global timestamp. When analyzing cross-JVM events, record trace IDs, process/pod IDs, synchronized wall timestamps, and clock skew bounds.

**Metrics to keep separate:**

~~~text
edge_request_ms
service_request_ms
worker_queue_wait_ms
application_cpu_or_work_ms
downstream_db_ms
downstream_rpc_ms
gc_pause_stw_ms
allocation_stall_ms
~~~

Each metric needs a defined boundary and unit. Do not use a generic `latency` label and combine unrelated measurements meaninglessly.

## 8. Extracting GC Pauses from JVM Unified Logging

For modern JDKs, use `-Xlog` instead of legacy GC logging flags:

~~~bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

`app.jar` is an **illustrative** filename, not provided in the Java example below. `gc*` captures GC-tagged log groups; `safepoint` adds safepoint events; `time,uptime,level,tags` provide metadata for correlation.

Steps for reading logs:

1. Identify **collector**, JVM version, process ID/container, timestamp, and timezone.
2. Find **`Pause ... ms`** lines; distinguish young pauses, mixed/full pauses, and other collector-specific types.
3. Identify **`Concurrent ...`** lines: these do not mean the app froze for the entire duration.
4. Look for signs of allocation failure, high heap occupancy, full GCs, or CPU/safepoint anomalies.
5. Align with the request timeline of **that exact instance**; do not compare pod A's GC log against cluster-wide p99 to draw conclusions.
6. Bound retention/volume; `gc*` can generate substantial logs. Choose appropriate log levels and rotation for production.

**Do not use `-Xloggc` or `-XX:+PrintGCDetails` as recommended settings in current JDKs**, because modern logging uses `-Xlog`.

### `-XX:MaxGCPauseMillis` Is a Goal, Not Telemetry

~~~text
-XX:MaxGCPauseMillis=50
~~~

This only states that the JVM is asked to aim for a pause target. It is not an observation that `p99 pause=50`, does not prove `GC max=50`, and is not `request p99=50`. Only logs/JFR provide actual event durations; only application histograms provide request percentiles.

## 9. Using JFR to Inspect GC Events

Java Flight Recorder (JFR) records many diagnostic events; you can create a recording as follows:

~~~bash
java -XX:StartFlightRecording=filename=app.jfr,settings=profile,dumponexit=true -jar app.jar
~~~

Once the file exists, print GC pause events:

~~~bash
jfr print --events jdk.GCPhasePause app.jfr
~~~

`jdk.GCPhasePause` contains start timestamp, duration, and GC/phase identification when the event is recorded. This is current API/tooling documented by Oracle for troubleshooting performance issues.

**Avoid misunderstandings:**

- Seeing no events in a short recording may mean no pause occurred, the event was not enabled, or the recording missed the incident.
- The duration of `jdk.GCPhasePause` is not the elapsed time of an HTTP request.
- JFR/profile carries observation cost; do not run heavy recordings/heap-root analysis indefinitely on all instances.
- Application request tracing is still needed; JFR **does not automatically understand business logic and downstream timings**.
- With concurrent collectors, also inspect allocation stalls/CPU if you suspect non-STW impacts.

### GC MXBeans Do Not Provide Request Tail

`GarbageCollectorMXBean.getCollectionCount()` and `getCollectionTime()` are useful for aggregate metrics, but **do not emit individual timestamped pause events**. Do not divide total time by count and call it "p99 GC pause": that is an average, and `collectionTime` accounting varies by collector. Use GC logs/JFR to investigate specific pause durations.

## 10. Timeline Correlation: Correlation Still Does Not Prove Causation

Illustrative timeline example:

~~~text
10:00:01.100  request X enters JVM
10:00:01.105  GC STW pause starts
10:00:01.112  GC STW pause ends (7 ms)
10:00:01.250  request X completes (150 ms)
~~~

GC overlapped with the request, yet **you cannot conclude it explains the full 150 ms**. Inspect how long request X waited in queues, whether downstream spans were slow, and what CPU scheduling and lock waits looked like.

Conversely, a request starting **after GC finishes** can still hit backlog from an earlier interruption. Time-series analysis should group requests before/during/after pauses and inspect queue depth, offered RPS, and throughput.

**Investigation workflow:**

1. Align **instance/pod/PID**, timestamps, and request latency boundaries.
2. Inspect request traces in the tail, not just averages.
3. Overlay GC pause and safepoint events onto the same timeline.
4. Check queue wait, CPU throttling, downstream wait, allocation stalls, and thread contention.
5. Also inspect periods without GC pauses under the same load level.
6. Apply controlled changes once a hypothesis is formed: reduce allocations, tune heap, change collector, or fix other bottlenecks.
7. Re-evaluate request SLOs, errors, and resource usage after the change.

**Temporal correlation does not automatically equal causation**; do not ignore GC, yet do not blame GC solely on account of a high p99 number.

## 11. Complete Java Program: Computing Percentiles and Comparing Against Sample Pauses

The example below generates **synthetic data with deterministic results**. It does not force the JVM to run GC, because `System.gc()` behavior depends on collector/flags and would make any benchmark unrealistic.

Each `Request` sums queue, work, downstream, and network **sequentially**:

- 900 requests: `2+5+3+2 = 12 ms`.
- 90 requests: `4+6+8+2 = 20 ms`.
- 9 requests: `7+8+130+5 = 150 ms`.
- 1 request: `560+10+20+10 = 600 ms`.

The four simulated GC pauses `2, 3, 5, 7 ms` are an **independent event set with no timestamps linked to the requests**. They merely show that the two measurements are distinct; **this demo cannot be used to prove whether GC caused or did not cause 150 ms**.

Save as **`TailLatencyVsGCPauseDemo.java`**, UTF-8 encoding:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

public class TailLatencyVsGCPauseDemo {
    static final class Request {
        final int queueMs, workMs, downstreamMs, networkMs;
        final String bottleneck;

        Request(int queueMs, int workMs, int downstreamMs,
                int networkMs, String bottleneck) {
            this.queueMs = queueMs;
            this.workMs = workMs;
            this.downstreamMs = downstreamMs;
            this.networkMs = networkMs;
            this.bottleneck = bottleneck;
        }

        int endToEndMs() {
            return queueMs + workMs + downstreamMs + networkMs;
        }
    }

    static int nearestRank(List<Integer> sorted, int perMille) {
        if (sorted.isEmpty() || perMille < 1 || perMille > 1000) {
            throw new IllegalArgumentException("Bad percentile");
        }
        int rank = (sorted.size() * perMille + 999) / 1000;
        return sorted.get(rank - 1);
    }

    public static void main(String[] args) {
        List<Request> requests = new ArrayList<>();
        for (int i = 0; i < 900; i++) {
            requests.add(new Request(2, 5, 3, 2, "normal"));
        }
        for (int i = 0; i < 90; i++) {
            requests.add(new Request(4, 6, 8, 2, "moderate"));
        }
        for (int i = 0; i < 9; i++) {
            requests.add(new Request(7, 8, 130, 5, "downstream"));
        }
        requests.add(new Request(560, 10, 20, 10, "queue"));

        List<Integer> durations = new ArrayList<>();
        long totalLatencyMs = 0;
        int over100Ms = 0;
        int slowDownstream = 0;
        int slowQueue = 0;
        int worstQueueMs = 0;
        for (Request req : requests) {
            int latency = req.endToEndMs();
            durations.add(latency);
            totalLatencyMs += latency;
            if (latency > 100) over100Ms++;
            if ("downstream".equals(req.bottleneck)) slowDownstream++;
            if ("queue".equals(req.bottleneck)) slowQueue++;
            worstQueueMs = Math.max(worstQueueMs, req.queueMs);
        }
        Collections.sort(durations);

        // Independent synthetic GC events, not aligned to request times.
        int[] gcStopTheWorldPausesMs = {2, 3, 5, 7};
        int totalPauseMs = 0;
        int maxPauseMs = 0;
        for (int pause : gcStopTheWorldPausesMs) {
            totalPauseMs += pause;
            maxPauseMs = Math.max(maxPauseMs, pause);
        }

        int p50 = nearestRank(durations, 500);
        int p90 = nearestRank(durations, 900);
        int p95 = nearestRank(durations, 950);
        int p99 = nearestRank(durations, 990);
        int p999 = nearestRank(durations, 999);
        int max = durations.get(durations.size() - 1);
        String mean = String.format(Locale.ROOT, "%.2f",
                (double) totalLatencyMs / requests.size());

        System.out.println("requests=" + requests.size());
        System.out.println("meanLatencyMs=" + mean);
        System.out.println("p50LatencyMs=" + p50);
        System.out.println("p90LatencyMs=" + p90);
        System.out.println("p95LatencyMs=" + p95);
        System.out.println("p99LatencyMs=" + p99);
        System.out.println("p999LatencyMs=" + p999);
        System.out.println("maxLatencyMs=" + max);
        System.out.println("requestsOver100Ms=" + over100Ms);
        System.out.println("slowDownstreamRequests=" + slowDownstream);
        System.out.println("slowQueueRequests=" + slowQueue);
        System.out.println("worstQueueMs=" + worstQueueMs);
        System.out.println("gcEvents=" + gcStopTheWorldPausesMs.length);
        System.out.println("gcTotalPauseMs=" + totalPauseMs);
        System.out.println("gcMaxPauseMs=" + maxPauseMs);
        System.out.println("p999GreaterThanGcMax=" + (p999 > maxPauseMs));
        System.out.println("checks=" + (
                requests.size() == 1000
                && "14.55".equals(mean)
                && p50 == 12 && p90 == 12 && p95 == 20 && p99 == 20
                && p999 == 150 && max == 600
                && over100Ms == 10 && slowDownstream == 9
                && slowQueue == 1 && worstQueueMs == 560
                && totalPauseMs == 17 && maxPauseMs == 7));
    }
}
~~~

### Compiling and Running

~~~bash
javac --release 17 -encoding UTF-8 TailLatencyVsGCPauseDemo.java
java TailLatencyVsGCPauseDemo
~~~

The code uses only APIs available since Java 15. It **compiled successfully with `javac --release 15` and `javac --release 17`**, and executed on JDK 24. **Exact output:**

~~~text
requests=1000
meanLatencyMs=14.55
p50LatencyMs=12
p90LatencyMs=12
p95LatencyMs=20
p99LatencyMs=20
p999LatencyMs=150
maxLatencyMs=600
requestsOver100Ms=10
slowDownstreamRequests=9
slowQueueRequests=1
worstQueueMs=560
gcEvents=4
gcTotalPauseMs=17
gcMaxPauseMs=7
p999GreaterThanGcMax=true
checks=true
~~~

**Explanation:**

- `meanLatencyMs=14.55` is very low compared to max 600; the average masks the tail.
- `p99LatencyMs=20`, yet 10 requests exceed 100 ms: a percentile is not the max.
- `p999LatencyMs=150` and `maxLatencyMs=600`: p99.9 does not necessarily capture the single worst outlier.
- `slowDownstreamRequests=9` and `slowQueueRequests=1` describe the causes of outliers **in the synthetic dataset**, not findings from real GC.
- `gcMaxPauseMs=7` is the **max of 4 separate GC events**. `p999GreaterThanGcMax=true` is purely arithmetic; it neither proves nor disproves GC causation.
- `checks=true` confirms 1,000 samples, nearest-rank calculation, and sample GC stats match expectations.

To measure for real, instrument request boundaries and inspect logs/JFR under appropriate load. **Do not modify the program to call `System.gc()` per request** and treat that as a representative experiment: explicit GC may be handled differently by the JVM, creating an artificial workload that does not reflect natural events.

## 12. Proper Benchmarking: Avoiding "Coordinated Omission"

A load generator that sends the next request only **after the previous request completes** slows down automatically when the system slows down. Thus, requests that should have **arrived while the server was stalled** are never sent, making the latency histogram look artificially better than reality. This phenomenon is called *coordinated omission*.

When evaluating the tail of an API under continuous load:

1. Explicitly specify an **open-loop** model (arrival rate independent of completion) or **closed-loop** model (wait for response before sending next).
2. Record both **offered RPS** and **completed RPS**, queue depth, rejected requests, and timeouts.
3. Include warm-up so startup/JIT is not confused with steady-state; however, still measure cold-start separately if it is part of the SLO.
4. Use payloads, tenants, routes, DB/cache hit ratios, and retry mixes similar to production.
5. Keep CPU quota/container memory/JDK/heap equivalent across benchmark runs.
6. Run long enough for tail percentiles to have reliable sample counts, and capture errors/timed-out requests too.
7. If using histograms that correct for coordinated omission, understand their assumptions, units, and synthesized samples; do not duplicate data arbitrarily without basis.

**Warning:** p99 of **successful requests only** can suddenly drop when many requests time out or get rejected. That **does not** prove the service got faster. Always inspect error rates, timeouts, and total requests alongside latency.

## 13. Investigation Playbook When p99 Is High and GC Pauses Are Low

Suppose a dashboard shows `p99=250 ms`, while the GC log of **one instance** reports a max pause of 6 ms. A better process than immediately switching collectors:

| Step | Question to Answer |
| --- | --- |
| 1. Scope | Which endpoint/pod/tenant/time window is the p99 from? Same JVM as the GC log? |
| 2. Denominator | How many requests? Are there errors, timeouts, drops, or small sample counts? |
| 3. Breakdown | Is the tail in queuing, app CPU, locks, DB/RPC, or serialization? |
| 4. Correlation | Do GC events, safepoints, allocation stalls, and request tail align in time? |
| 5. Capacity | What are CPU quota, runnable threads, queue depth, offered RPS, and GC concurrent CPU? |
| 6. Heap | Are live set, allocation rate, headroom, and GC cycles/pauses showing anomalies? |
| 7. Experiment | Change one factor in a controlled way; re-measure full request SLOs and resources |
| 8. Rollout | Deploy only when tail, errors, throughput, and resource cost improve appropriately |

**Remediation by root cause:**

- If GC pauses are genuinely long: check heap sizing, allocation pressure, G1 tuning, or evaluate a low-pause collector if appropriate.
- If GC pauses are short yet allocation stalls are frequent: add reasonable headroom or reduce allocations/live set; check concurrent GC CPU.
- If queues are large: cap concurrency, apply backpressure, adjust worker pools/capacity, or speed up processing.
- If DB is slow: check query plans, indexing, connection pools, retry policies, and timeout budgets.
- If CPU throttling occurs: check cgroups/quotas and hosts; switching collectors may not solve it.
- If tail occurs only initially: warm-up, JIT, class loading, and caches.
- If edge p99 is high while handler p99 is low: inspect queues/proxies/network outside the handler.

**Do not equate optimizing GC with optimizing the SLO.** The goal is real user-experienced latency on a representative workload, not making every pause log read zero.

## 14. Mistakes to Avoid

| Mistake | Accurate Understanding |
| --- | --- |
| "If GC max is 5 ms, request max ≤5 ms" | Requests span multiple phases and other waits |
| "Request p99 is GC pause p99" | Two different distributions and sample sets |
| "A 300 ms GC cycle is 300 ms STW" | Most of it may be concurrent |
| "ZGC has tiny pauses so p99 is guaranteed great" | Queues/CPU/DB/network can still drive tail latency high |
| "`MaxGCPauseMillis=50` guarantees p99≤50" | A GC soft goal, not a request SLO |
| "GC did not overlap the request, so GC is innocent" | It can still affect requests indirectly via backlog/CPU |
| "p99=20 means every request is under 20" | The slowest 1% can be very large |
| "Whenever GC runs, every outlier is caused by GC" | Evidence of critical path, timestamps, and capacity is needed |
| "Averaging per-pod p99 gives cluster p99" | Percentiles cannot be aggregated by averaging |
| "An empty GC log proves GC never ran" | May be due to log duration, log level, or no pauses in the window |
| "MXBean collectionTime/count is p99 pause" | No; that is a quotient of sums, not a percentile |
| "Legacy ZGenerational flags work as-is on JDK 24+" | The legacy mode/flag was removed |
| "Only successful request latency matters" | Timeouts/drops/errors are part of bad user experience |
| "Call System.gc to benchmark real tail latency" | Distorts workload and lacks uniform behavior guarantees |

## 15. Monitoring Checklist for Low-Latency Services

- [ ] Define p95/p99/p99.9 SLOs at the **right boundary** (client, edge, or service).
- [ ] Maintain latency histograms with clear sample counts, windows, and units.
- [ ] Collect error/timeout/rejection counts and offered/completed throughput.
- [ ] Collect queue wait, downstream spans, CPU, locks, GC pauses, and allocation stalls.
- [ ] Tag metrics/traces with pod/process/instance; synchronize timestamps when correlating JFR/GC logs.
- [ ] Distinguish STW pauses from concurrent GC cycles and non-GC safepoints.
- [ ] Do not rely solely on `MaxGCPauseMillis` or max GC pause to claim SLO compliance.
- [ ] Test G1/ZGC with identical workloads and heap/cgroup/quota settings, comparing request tail and cost.
- [ ] Avoid recommending legacy ZGC flags removed in JDK 24.
- [ ] Check for coordinated omission, errors, and sample size before trusting a tail dashboard.

## 16. Self-Check Questions

**Question 1.** Why can max GC pause be 7 ms while request p99.9 is still 150 ms?  
Because they measure **different event sets**. Requests can wait in queues, DB, or network, or suffer indirect GC effects.

**Question 2.** Does a 20 ms request p99 rule out a 600 ms request?  
**No.** P99 is a quantile, not the maximum.

**Question 3.** Why shouldn't you treat the duration of an entire GC cycle as an "STW pause"?  
Because concurrent phases can run while the application keeps working; filter specifically for **GC pause events**.

**Question 4.** Does `-XX:MaxGCPauseMillis=50` guarantee request p99 below 50 ms?  
**No.** That is only a GC goal, not an SLO.

**Question 5.** How do you select ZGC on JDK 24+, and which flags should be avoided?  
Use `-XX:+UseZGC`; do not reuse `-XX:+ZGenerational`/`-XX:-ZGenerational` from older configurations.

**Question 6.** When p99 spikes, which metrics help separate GC from queuing?  
GC pauses/JFR, allocation stalls, queue wait/depth, CPU, and end-to-end traces with matching timestamps/instances.

**Question 7.** Why can a closed-loop load generator report artificially low tail latency?  
It sends fewer requests while the server is slow, **omitting** arrivals that would have queued during congestion.

**Question 8.** Can you average p99 across 5 pods to obtain cluster-wide p99?  
**No.** You must aggregate compatible distributions/histograms properly, never average percentiles.

## Official and Current Documentation

- Oracle Java SE 25, **Garbage-First (G1) Garbage Collector** (pause goal and concurrent work): https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html
- Oracle Java SE 25, **G1 GC Tuning** (pause/throughput/heap trade-offs): https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html
- Oracle Java SE 25, **Ergonomics** (`-XX:MaxGCPauseMillis` as a goal): https://docs.oracle.com/en/java/javase/25/gctuning/ergonomics.html
- Oracle Java SE 25, **The java Command** (`-Xlog` and `StartFlightRecording`): https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- Oracle Java SE 24, **Troubleshoot Performance Issues Using Flight Recorder** (`jdk.GCPhasePause` event): https://docs.oracle.com/en/java/javase/24/troubleshoot/troubleshoot-performance-issues-using-jfr.html
- Oracle Java SE 24, **JDK 24 Migration — ZGC mode removal**: https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html
- OpenJDK JEP 377 / JEP 379 — ZGC and Shenandoah Production in Java 15: https://openjdk.org/jeps/377 ; https://openjdk.org/jeps/379
- OpenJDK JEP 439 / JEP 474 / JEP 490 — Generational ZGC and removal of non-generational mode: https://openjdk.org/jeps/439 ; https://openjdk.org/jeps/474 ; https://openjdk.org/jeps/490