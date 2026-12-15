# Cross-Checking Multiple Sources of Evidence Before Concluding Root Cause — Java 11+ Testing and Optimization

## 1. Symptoms, Hypotheses, and Verified Causes

When optimizing a Java 11 application, a slow request might involve **GC pauses**, CPU starvation, executor queues, database connection pools, lock contention, network retries, SQL queries, or a recent deployment. Relying on **a single latency chart**, a single log line, or a single thread dump easily leads to the wrong fix.

For example, HTTP p99 latency rises at the same time heap usage rises. That **is not enough** to conclude GC is slowing down the app: a traffic spike can lengthen queues, and the backlog keeps more live objects in memory, driving both heap usage **and** latency up together. Two symptoms can share a **third root cause** rather than one causing the other.

**Principle:** cross-check **multiple sources of evidence** (triangulation) across **the same time window, same instance, and same workload** before concluding root cause; move from observations to hypotheses, and from hypotheses to falsifiable experiments.

| Level | Statement | Nature |
| --- | --- | --- |
| **Symptom** | "p95 latency rose from 20 to 90 ms" | Observed measurement |
| **Correlation** | "queue wait also rose in the same window" | Suggests where to investigate, not causation |
| **Hypothesis** | "Executor queueing is contributing to tail latency" | May be right or wrong; needs testing |
| **Cause confirmed within test scope** | "At identical load, after fixing the bottleneck and re-measuring, queue wait/latency dropped repeatably without hurting errors/CPU/DB" | Intervention evidence with explicit scope and limits |
| **Unknowns** | "No CPU throttling data available yet for node B" | Must be stated explicitly, never assumed measured |

**Correlation ≠ causation.** Corroborating signals are not always independent: two dashboards may read from **the very same counter**. A strong hypothesis defines upfront **what evidence would weaken or falsify it**, rather than cherry-picking supportive data.

## 2. Key Sources of Evidence

| Source | Questions It Answers Well | Limitations to Remember |
| --- | --- | --- |
| **Service metrics** | When it slowed down, which endpoint, p95/p99 latency, throughput, error rate, queue depth | Aggregation can hide rare requests; does not name the slow method |
| **Distributed traces** | Which steps a request took, span durations, whether on the critical path | Subject to sampling; spans can be missing or overlapping |
| **Structured logs** | Specific errors, retries, timeouts, deployment IDs, request/trace IDs | Missing context, dropped logs, or logging overhead |
| **Java Flight Recorder (JFR)** | GC, monitor contention, thread parks, socket/file I/O, allocations, method profiling | Disabled/thresholded/sampled events; not every event is captured |
| **GC and safepoint logs** | When the JVM paused app threads, pause durations, heap behavior | Concurrent GC timing does not automatically prove causation |
| **Thread dumps / `ThreadMXBean`** | What threads are waiting on/running, monitor owners, deadlock candidates | A single snapshot is not a timeline |
| **OS/container metrics** | CPU throttling, RSS, I/O wait, page faults, network retransmissions, CPU quotas | Does not pinpoint which business method is responsible |
| **DB/HTTP downstream telemetry** | Query execution, connection acquire wait, remote responses, retries/429/5xx | DB client spans may include time outside the DB engine |
| **Deployment/config history** | Version, feature flags, JDK patches, pool sizes, traffic shifts | Timing near an incident does not prove causation |

Use **RED** (*Rate, Errors, Duration*) to quantify user-facing impact and **USE** (*Utilization, Saturation, Errors*) to spot resource bottlenecks. Example: request p95 climbs; thread pool has 8/8 workers busy; queue depth=42; database query p95 is flat. That is **a reason to inspect the queue**, not proof yet—the workers could be stalled on another dependency.

**No single source "tells the whole truth".** Metrics have scrape resolution; tracing samples; logs may lack request IDs; JFR uses event thresholds; thread dumps are point-in-time; OS telemetry operates at container/host scope outside the JVM. Triangulation is valuable precisely because sources cover each other's blind spots.

## 3. Define the Exact Question Before Collecting Data

Before attaching a profiler or tweaking JVM flags, write a measurable question:

> For 15 minutes after deployment, p95 latency on an API rose from 45 to 220 ms across three pods at roughly constant request rate. Is the extra time spent in queueing, database, GC, or network, and is it tied to the new release?

A solid incident statement captures:

- **Impact/SLO:** endpoint, job type, share of affected requests, p95/p99, error/timeout rate, throughput, user impact.
- **Scope:** application version, region/AZ, pod/host, JDK vendor/build, container image digest, CPU/memory quotas, GC and heap flags.
- **Timing:** start, duration, end, UTC timezone, deploy/scale/restart/feature-flag timestamps.
- **Baseline:** data for the same endpoint and **equivalent workload** prior to change; distinguish traffic mix, payload sizes, and cache warm-up.
- **Control group:** healthy requests/pods under matching conditions to compare against affected ones.
- **Data quality:** sample counts, scrape intervals, sampling rates, dropped spans/logs, and whether timed-out requests were excluded from histograms.

Never compare yesterday's p99 at 100 req/s against today's p99 at 10,000 req/s and blame the whole delta on a JDK upgrade. Equally, never exclude timed-out requests to make p95 look nicer: **error rates and latency must be read together**.

## 4. Aligning Evidence by Time and IDs

Data must align on **the same deployment, pod, time window, and request** when tracing an individual call.

```text
Window              normal           slow          recovered
-----------------------------------------------------------------
HTTP p95            22ms              92ms            24ms
Executor queue p95   4ms              75ms             5ms
DB query p95        13ms              13ms            12ms
GC pause p99         4ms               4ms             4ms
Active workers      3/8               8/8             4/8
Queue depth          0                42               2
Slow trace: request -> enqueue -> [wait] -> worker -> DB -> response
```

**This is an illustrative table, not production data.** It points toward the executor queue. Yet queues can also back up **because** workers are stuck on DB/network calls, so you must verify what workers are actually doing.

### Timestamp vs. Duration

- **UTC wall-clock timestamps** align metrics/logs/traces/JFR across systems; watch for clock skew/NTP drift.
- **`System.nanoTime()`** takes the **difference of two instants** inside one JVM to time short durations. Never use `System.currentTimeMillis()` as a timer since wall clocks can jump.
- Exporter **ingest** timestamps differ from event occurrence timestamps. Scrape intervals and buffering can shift charts by seconds.
- Never infer causal ordering across two services from wall clocks when host clocks skew; rely on trace parent/child links, protocol events, request IDs, and skew checks.
- Correlation IDs/trace context must **propagate across async boundaries and downstream calls**. `ThreadLocal`/MDC on the ingress thread does not automatically follow tasks into a thread pool.

Example measuring enqueue-to-start and worker execution time in Java 11 (**illustrative code** requiring `executor`, `task`, and metrics recorder):

```java
long submittedAt = System.nanoTime();
executor.execute(() -> {
    long startedAt = System.nanoTime();
    long enqueueToStartNs = startedAt - submittedAt;
    long workStart = System.nanoTime();
    try {
        task.run();
    } finally {
        long workNs = System.nanoTime() - workStart;
        // metrics.recordEnqueueToStart(enqueueToStartNs);
        // metrics.recordWorkDuration(workNs);
    }
});
```

`enqueueToStartNs` captures both **queue delay and scheduling delay**, not strictly "time sitting in the queue" unless enqueue/dequeue are instrumented separately. Metric names should reflect what was measured. When propagating context across executors, use **currently supported** libraries/instrumentation or controlled task wrappers; never leak sensitive context data into logs.

## 5. Using Metrics Properly: Percentiles, Histograms, Counters, and Saturation

### Metrics Must Answer Distribution Questions

Track **request duration histograms**, error/timeout counts, request rates, and p95/p99 latency; additionally instrument **enqueue-to-start**, work duration, DB connection acquisition, query execution, remote HTTP time, and retry counts.

**Do not sum percentiles across spans to estimate total percentiles.** For instance, `p95(total)=100ms`, `p95(DB)=40ms`, and `p95(queue)=60ms` does not mean the 95th-percentile request waited 60 ms and then ran DB for 40 ms. Samples sit at different ranks and correlate differently. With async/parallel calls, spans also **overlap**, making simple sums double-count durations.

**Do not average p95 across pods to get system-wide p95.** Percentiles do not aggregate linearly; merge histogram buckets/raw observations properly using tools built for accurate quantile aggregation. Document the percentile definition (nearest-rank, interpolation, etc.) and sample counts. A p99.9 from a few dozen requests is unreliable.

### Counters and Gauges Differ

- `request_total`, retry/rejection counts are typically **monotonic counters** that **reset on process restarts**. Rate calculations must handle resets and scrape gaps.
- `executor.queueDepth` or active pool connections are **gauges**, changing instantaneously; one sample does not represent the entire window.
- Container CPU percentage must sit beside **CPU quotas, throttled time**, and workload; "host CPU has headroom" does not mean the pod has spare CPU quota.
- Label cardinality: never put raw `userId`, `requestId`, SQL statements, or tokens into metric labels; storage explosions and privacy leaks can trigger secondary outages.

### RED + USE in the Same Window

Rising latency paired with rising queue depth and active workers signals saturation. Yet **saturation is a symptom**, not necessarily the root cause. Check whether workers are CPU-bound, lock-blocked, I/O-waiting, pool-starved, or GC-paused.

## 6. Traces: Decomposing Requests into the Right Stages

Suppose a request takes 100 ms:

```text
HTTP server span (100 ms)
  ├── admission/queue             70 ms
  └── worker business task        30 ms
      ├── DB connection acquire    8 ms
      ├── DB query execution       9 ms
      └── encoding/response       13 ms
```

This diagram shows an **illustrative sequential case**. In real programs, spans nest or run in parallel; **end-to-end latency** follows the **critical path**, not the sum of all span durations.

Distinguish **DB client span** from **DB server execution**: a 200 ms DB span can hide 188 ms **waiting for a connection** and only 12 ms executing SQL. Tuning SQL indexes in that case will yield minimal impact.

Traces are subject to sampling, context-propagation gaps, and incomplete library coverage. Not seeing a span **does not prove the operation never happened**. OpenTelemetry Java provides an active ecosystem for traces/metrics/logs; context propagation and exemplars help link telemetry, though runtime setup must be verified. Use `traceId`/`requestId` to connect slow requests with error logs, retries, and related events.

## 7. Logs: Finding Errors, Retries, and Changes — Not Building Histograms

Structured logs are most useful when they include:

```text
timestamp=UTC  service=orders  instance=pod-a
requestId=<opaque-id>  traceId=<trace-context>
operation=place-order  attempt=2  outcome=timeout
durationMs=185  deployVersion=<version>
```

This is an **illustrative log format**, not real request data. Never write raw access tokens, passwords, session cookies, payment details, or PII into logs/traces. Enforce retention, redaction, and access control. Logging frameworks can also cause lock contention or I/O pressure; enabling debug logging on every production request can **distort the very measurements you are taking**.

Never tie a failed request to a log entry merely by matching millisecond timestamps without IDs: under high concurrency, many requests share the same timestamp. Furthermore, async logging exporters can drop or delay events, so "no exception in logs" does not prove no errors occurred.

## 8. JFR on Java 11: Inspecting the JVM Instead of Guessing

**Java Flight Recorder (JFR)** became an official OpenJDK API in Java 11. JFR captures timestamped evidence from multiple subsystems:

| Event / Data Group | Questions It Helps Answer |
| --- | --- |
| `jdk.GarbageCollection` and `jdk.GCHeapSummary` | GC cycles, heap state, and pause impact |
| `jdk.JavaMonitorEnter` | Waiting on `synchronized` monitors / lock contention |
| `jdk.ThreadPark` | Threads waiting in `LockSupport.park` (idle or contention) |
| `jdk.SocketRead` / `jdk.SocketWrite` | Socket I/O durations/endpoints and slow downstream candidates |
| `jdk.FileRead` / `jdk.FileWrite` | Slow or heavy file I/O |
| `jdk.ExecutionSample` | Method execution stack samples, relative hot paths |
| `jdk.ObjectAllocationInNewTLAB` / `jdk.ObjectAllocationOutsideTLAB` | Allocation-related evidence in Java 11 |
| `jdk.CPULoad` | CPU usage context |

**Do not assume every event is always recorded.** `default` and `profile` differ, several events use thresholds, and sampling events must be enabled; stack traces may also be missing. Not seeing `jdk.SocketRead` does not prove sockets are fast if reads fell below threshold or the event was off.

On a JVM allowing diagnostic attach, for example:

```bash
jcmd <PID> JFR.start name=Incident settings=profile duration=120s filename=incident.jfr
jcmd <PID> JFR.check
```

Replace `<PID>` with the actual PID and write output to a path with proper permissions and privacy. Once the recording ends:

```bash
jfr summary incident.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.ThreadPark,jdk.SocketRead incident.jfr
```

These commands **illustrate diagnostic usage**; output depends on JVM/JFR settings. **JDK Mission Control (JMC)** visualizes threads, lock instances, socket/file I/O, GC pauses, and method profiling. Oracle Java SE 11 recommends watching **profiling overhead**, especially when enabling heap statistics, root paths, or very low thresholds.

### GC Logs and Safepoints

Java 11 supports **Unified Logging**:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags:filecount=5,filesize=10m \
     -jar service.jar
```

This syntax fits Unix shells, with `service.jar` as a placeholder app. On Windows PowerShell, adapt line continuation accordingly. A `safepoint` is **not always caused by GC**. To establish whether GC slowed requests, align **pause intervals** against slow traces, inspecting pause magnitudes and sample coverage.

Frequent GC with flat p99 pause durations **weakens the hypothesis that GC pauses directly cause all tail latency**; still examine indirect effects such as concurrent GC CPU usage, allocation stalls, or insufficient heap headroom.

## 9. Thread Dumps and Thread-Pool Metrics: Read States Without Mislabeling

HotSpot examples:

```bash
jcmd <PID> Thread.print
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
```

A thread dump is a **snapshot**. A `WAITING` thread may be **legitimately idle** in a pool; `RUNNABLE` may be blocked in native I/O rather than burning CPU; `BLOCKED` typically reflects monitor entry, yet a single snapshot reveals no timeline. To diagnose deadlocks or lock contention, inspect monitor owners, capture multiple spaced dumps, check task progress, inspect JFR lock events, and use `ThreadMXBean.findDeadlockedThreads()` if supported.

For `ThreadPoolExecutor`, monitor `getActiveCount()`, `getQueue().size()`, `getCompletedTaskCount()`, rejections, enqueue-to-start duration, and worker execution duration. Those methods return **instantaneous estimates**, not transactionally consistent snapshots.

If `active=8/8` and `queue=42`, do not blindly raise pool size. Workers may be waiting on DB connections (capacity 8), downstream HTTP calls, or a lock; bumping threads from 8 to 64 can shift pressure onto the DB, increase memory usage, and worsen latency. **First understand what workers are doing.**

## 10. Runnable Java 11 Example: Correlating Multiple Signals on Synthetic Data

The first demo builds an **in-memory synthetic fixture** of 100 requests per baseline and peak window, computing p95 via **nearest-rank**. It intentionally holds DB timing steady, increases queue delay on 20% of peak requests, and prints a few **illustrative hardcoded** CPU/GC/pool values rather than real production measurements.

**Save file `MultiEvidenceDiagnosisDemo.java`:**

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class MultiEvidenceDiagnosisDemo {
    static final class RequestSample {
        final int totalMs;
        final int queueMs;
        final int databaseMs;

        RequestSample(int queueMs, int databaseMs, int workMs) {
            this.queueMs = queueMs;
            this.databaseMs = databaseMs;
            this.totalMs = queueMs + databaseMs + workMs;
        }
    }

    static List<RequestSample> simulate(boolean peak) {
        List<RequestSample> samples = new ArrayList<>();
        for (int i = 0; i < 100; i++) {
            int queue = peak && i >= 80
                    ? 60 + (i % 5) * 5
                    : 2 + (i % 3);
            int database = 10 + (i % 4);
            samples.add(new RequestSample(queue, database, 5));
        }
        return samples;
    }

    static int percentile95(List<RequestSample> samples, String field) {
        List<Integer> values = new ArrayList<>();
        for (RequestSample sample : samples) {
            if ("total".equals(field)) {
                values.add(sample.totalMs);
            } else if ("queue".equals(field)) {
                values.add(sample.queueMs);
            } else {
                values.add(sample.databaseMs);
            }
        }
        Collections.sort(values);
        return values.get((int) Math.ceil(values.size() * 0.95) - 1);
    }

    public static void main(String[] args) {
        List<RequestSample> base = simulate(false);
        List<RequestSample> peak = simulate(true);
        long slowQueueRequests = peak.stream()
                .filter(s -> s.queueMs > 50).count();

        System.out.println("samples.perWindow=" + base.size());
        System.out.println("baseline.total.p95.ms=" +
                percentile95(base, "total"));
        System.out.println("peak.total.p95.ms=" +
                percentile95(peak, "total"));
        System.out.println("baseline.queue.p95.ms=" +
                percentile95(base, "queue"));
        System.out.println("peak.queue.p95.ms=" +
                percentile95(peak, "queue"));
        System.out.println("baseline.database.p95.ms=" +
                percentile95(base, "database"));
        System.out.println("peak.database.p95.ms=" +
                percentile95(peak, "database"));
        System.out.println("peak.queueOver50ms=" + slowQueueRequests);
        System.out.println("executor.active.peak=8/8");
        System.out.println("executor.queueDepth.peak=42");
        System.out.println("gc.pause.p99.ms.baseline=4");
        System.out.println("gc.pause.p99.ms.peak=4");
        System.out.println("candidate=executor queueing");
        System.out.println("conclusion=hypothesis, not proof");
    }
}
```

Compile and run:

```bash
javac --release 11 MultiEvidenceDiagnosisDemo.java
java MultiEvidenceDiagnosisDemo
```

**Verified exact stdout on OpenJDK 24:**

```text
samples.perWindow=100
baseline.total.p95.ms=22
peak.total.p95.ms=92
baseline.queue.p95.ms=4
peak.queue.p95.ms=75
baseline.database.p95.ms=13
peak.database.p95.ms=13
peak.queueOver50ms=20
executor.active.peak=8/8
executor.queueDepth.peak=42
gc.pause.p99.ms.baseline=4
gc.pause.p99.ms.peak=4
candidate=executor queueing
conclusion=hypothesis, not proof
```

Compiled with `javac --release 11` and run on **OpenJDK 24**, matching all **14 stdout lines**. The data is completely **synthetic**: the program collects no real GC logs, has no real DB, and has no 8-worker executor. The `gc.pause.*` and `executor.*` lines are **fixture prints**, not measurements.

### Reading the Results Step by Step

1. **Symptom:** `total.p95` jumped from 22 to 92 ms.
2. **Suspect component:** `queue.p95` jumped from 4 to 75 ms; 20/100 peak requests waited over 50 ms.
3. **DB execution:** `database.p95` stayed at 13 ms in the fixture, weakening the hypothesis that DB **query execution** slowed down. Yet this does not rule out DB **connection acquire wait** if that was not inside the measured field.
4. **GC:** simulated `gc.pause.p99` did not increase; no evidence yet that GC pauses are the primary cause here.
5. **Saturation:** simulated `executor.active.peak=8/8` and queue depth 42 align with investigating a queue bottleneck.
6. **Keep the conclusion as a hypothesis:** investigate why workers are held, inspect individual requests, and test an intervention on the real system.

Never infer from `92-75=17` that work p95 is 17 ms: total percentiles and per-stage percentiles can come from **different sample positions**. 100 samples suffices to demonstrate p95 calculation, never to claim production p99.9.

## 11. Runnable Java 11 Example: Observing a Real Queue with Latches

The second example uses a **real `ThreadPoolExecutor`**. Two workers are held by a `CountDownLatch`, then 4 tasks are enqueued. While the two workers await release, queue depth is 4. This is a controlled **queue-state test**, not a request-latency benchmark.

**Save file `ExecutorQueueEvidenceDemo.java`:**

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.atomic.AtomicInteger;

public class ExecutorQueueEvidenceDemo {
    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor pool = new ThreadPoolExecutor(
                2, 2, 0, TimeUnit.MILLISECONDS,
                new LinkedBlockingQueue<Runnable>());
        CountDownLatch started = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);
        AtomicInteger done = new AtomicInteger();
        List<Runnable> queued = new ArrayList<>();

        try {
            for (int i = 0; i < 2; i++) {
                pool.execute(() -> {
                    started.countDown();
                    try {
                        if (!release.await(10, TimeUnit.SECONDS)) {
                            throw new IllegalStateException("Timed out");
                        }
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    } finally {
                        done.incrementAndGet();
                    }
                });
            }

            if (!started.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Workers did not start");
            }

            for (int i = 0; i < 4; i++) {
                queued.add(done::incrementAndGet);
            }
            for (Runnable task : queued) {
                pool.execute(task);
            }

            System.out.println("activeWorkers=" + pool.getActiveCount());
            System.out.println("queuedTasks=" + pool.getQueue().size());
        } finally {
            release.countDown();
            pool.shutdown();
            if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                pool.shutdownNow();
                throw new IllegalStateException("Pool did not terminate");
            }
        }

        System.out.println("completedTasks=" + done.get());
        System.out.println("remainingQueue=" + pool.getQueue().size());
    }
}
```

Compile and run:

```bash
javac --release 11 ExecutorQueueEvidenceDemo.java
java ExecutorQueueEvidenceDemo
```

**Actual stdout on OpenJDK 24:**

```text
activeWorkers=2
queuedTasks=4
completedTasks=6
remainingQueue=0
```

Two workers wait on `release` while four tasks queue up; `finally` calls `release.countDown()`, `shutdown`, and `awaitTermination`, ensuring the demo never leaves threads hanging under normal execution.

**Limitations:** `getActiveCount`/`queue.size` are snapshots/estimates in a concurrent runtime. The demo uses latches for deterministic state. In production, inspect trends across multiple samples; an unbounded `LinkedBlockingQueue` as used here is not a recommended default—choose bounded capacity, backpressure, and rejection policies deliberately.

**The two demos are not the same experiment:** Demo 1 uses synthetic latency/GC/DB metrics; Demo 2 tests a real queue without timing request latency. To confirm root cause in production, **instrument actual queue wait on the same requests** and correlate traces, logs, JFR, OS, and downstream telemetry.

## 12. Competing Hypotheses Matrix

| Hypothesis | Supporting Signals | Counter-Evidence or Gaps to Check | Next Test |
| --- | --- | --- | --- |
| **Executor queueing** | Enqueue-to-start p95 up, pool active at max, queue depth up | Queue wait normal, workers idle | Per-task timing, worker stacks, capacity-aligned canary/backpressure |
| **Slow DB query** | Query execution time up, DB locks/slow-query stats up | Query time flat at equal workload | DB query plans, lock waits, trace down to specific query |
| **DB connection pool exhaustion** | Connection acquire wait high, pool max active, waiting threads | Acquire time steady | Separate acquire vs. execute; inspect idle/active/leaks |
| **Direct GC pauses** | Slow requests overlap long GC pauses and safepoints | Small pauses, no overlap with tail | JFR + GC logs on the same pod and time window |
| **CPU starvation/throttling** | cgroup throttled time, runnable backlog, CPU quota exhausted | CPU headroom remains and tasks blocked on I/O | OS/container CPU samples, profiles |
| **Lock contention** | `jdk.JavaMonitorEnter`/thread dumps on same monitor, high lock wait | Threads progressing and wait not rising | Shrink critical section in a canary |
| **Remote/network** | Long `SocketRead`, 429/5xx, retries, RTT up | Remote latency/requests steady | Trace downstream, inspect network errors |
| **Deployment/config** | Only new version slow post-deploy | Old and new equally slow under same load | Canary/control comparison, rollback, diff flags/config |

**Always ask what the metric actually measures.** "DB p95 did not rise" does not rule out **connection pool** waiting if DB p95 measures only SQL execution. "CPU=95%" does not prove application work is CPU-bound if most CPU is GC threads or the container is throttled.

## 13. 8-Step Multi-Source Investigation Workflow

### Step 1. Define the Symptom and Scope

Record endpoint, affected pods, time window, SLO, request volume, p95/p99, errors/timeouts, and version/JDK/OS. Compare both successful and failed requests; never drop timeouts.

### Step 2. Establish a Valid Baseline

Compare **the same route, traffic mix, concurrency, and payload size**, pre- vs. post-canary, with warm caches and comparable DB load. If traffic shifted sharply, segment cohorts to avoid confounding.

### Step 3. Inspect RED/USE and Changes

Inspect throughput, error rates, latency histograms; queue/pool depth, CPU quota/RSS, GC, DB waits, downstream retries. Overlay deploy, scale, restart, JDK patch, feature flag, and remote incident timestamps.

### Step 4. Trace Specific Slow Requests and Fast Controls

Use `traceId`/`requestId` to join logs, spans, and counters; check critical path, enqueue-to-start, connection acquire, query execution, retries, and timeouts. Check sampling and missing spans; never generalize from a single outlier.

### Step 5. Collect Relevant JVM/OS Evidence

Suspect GC → JFR GC + GC/safepoint logs + heap/allocation + CPU. Suspect locks → spaced thread dumps + monitor JFR events. Suspect CPU → execution sampling + per-thread/container CPU. Suspect network → socket JFR + remote traces + RTT/errors. Collect within acceptable overhead budgets.

### Step 6. Formulate at Least Two **Falsifiable** Hypotheses

Example:

```text
H1 - Queueing causes most of the tail:
  + queue p95, active/max, and enqueue->start traces all rose
  ? what are workers busy doing: CPU, DB pool, lock, or remote?
  Test: split worker execution, DB acquire, and network timings

H2 - DB engine slowed down:
  + slow query logs appeared nearby
  - query execution p95 for the same endpoint/tenant stayed flat
  ? do those slow queries match the affected trace IDs?
  Test: join DB logs with traces and compare execution/locks

H3 - GC pauses caused the slowdown:
  - GC pause p99 is steady and does not overlap slow requests
  ? are JFR samples/clock skew aligned properly?
  Test: align pod timestamps, GC logs, and JFR
```

This is **an analytical template**, not real evidence. Note missing signals and confidence levels; never state a hypothesis as fact.

### Step 7. Run a Controlled Intervention Experiment

In canary or staging, vary **one primary variable** while keeping workload, JDK, heap, and CPU quota equivalent. When suspecting the executor, adjust bounded queue/backpressure/worker concurrency **only after understanding downstream capacity**. Compare queue wait p95, throughput, 5xx, DB load, and CPU—not latency alone. If the bottleneck merely shifts into the DB, that is not a fix.

### Step 8. Re-Verify and Write a Bounded RCA

An RCA should state: symptom, evidence across the relevant layers, competing hypotheses, control/intervention, before/after results, risks/trade-offs, rollback plan, and remaining unknowns. **Without an intervention test, write "likely / suspected"** rather than "confirmed root cause".

## 14. Classic Misconceptions

### A. Heap Rises Alongside Latency

Queue backlogs hold request objects in memory while requests wait longer. **Heap and latency are both consequences**, without GC necessarily being the cause. Check root owners, queue age, GC pauses, traces, and CPU/heap limits before bumping `-Xmx`.

### B. Slow DB Client Span

`DB span=200ms` can consist of 188 ms waiting for a connection and 12 ms executing SQL. Inspect pool acquire wait, active/idle connections, DB server query time, and lock waits; **do not blindly tune SQL** or expand the pool past DB capacity.

### C. Many `WAITING` Threads in a Thread Dump

Workers waiting on `BlockingQueue.take()` can be **normal idle pool behavior**. Suspect deadlocks/lock contention only after checking monitor owners, consecutive dumps, JFR lock events, and forward progress. `RUNNABLE` can also mean native I/O rather than CPU-bound execution.

### D. High CPU and High Latency

A container with a 1 vCPU quota can be throttled even while the host has idle CPU. Concurrent GC also consumes CPU. Separate CPU quota/throttling, per-thread CPU, GC activity, and blocked time before optimizing whichever method appeared in a sample.

### E. Correlation with a Deploy

Timing right after a deploy is a strong lead, yet can coincide with a traffic surge or downstream outage. Use control pods or controlled rollbacks under matched workloads; changing JDK, pool size, and feature flags simultaneously makes it impossible to isolate which variable drove the change.

## 15. Common Pitfalls

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Seeing GC and HTTP p99 rise together and blaming GC | Both can be driven by a traffic spike | Align GC pause intervals against slow traces/queues/CPU |
| Averaging p95 across pods | Percentiles cannot be added/averaged linearly | Aggregate histograms or raw observations properly |
| Measuring only successful request latency | Drops timeouts, creating artificially rosy metrics | Track errors, timeouts, rejections, and volume together |
| Long DB client span = slow SQL query | Includes connection acquisition, retries, network | Break down each sub-phase |
| One thread dump showing `WAITING` = deadlock | Idle pool waiting is normal | Multiple snapshots, lock owners, forward progress |
| No JFR event seen = never happened | Sampling, thresholds, disabled events | Inspect JFR settings and time windows |
| 100% CPU = method X is burning CPU | Could be cgroup throttling, GC, or native | Combine OS CPU, profiles, and JFR |
| Queue grows so multiply workers by 10× | Can push saturation straight onto the DB | Analyze worker tasks, capacity, and backpressure |
| Using `System.currentTimeMillis` for short latencies | Wall clock can jump | Use `System.nanoTime` for elapsed durations |
| Joining logs solely by timestamp | Clock skew/concurrency causes mismatches | Use `traceId`/`requestId` + host/time context |
| Reporting p99.9 from 20 requests | Insufficient sample size, unreliable | Increase sample count and document method |
| Enabling every heavy JFR event/profiler | Instrumentation perturbs the workload | Collect targeted events and measure overhead |
| Putting raw user IDs in metric labels | Cardinality explosion and PII risk | Bounded labels; keep IDs in controlled traces/logs |
| Canary changes multiple flags at once | Cannot isolate variables | Change one variable / run controlled experiments |
| Calling synthetic data production evidence | Loses verifiability | Label fixtures and data sources clearly |
| Optimizing p95 while ignoring errors/throughput | "Faster" by rejecting requests | Compare error rate, goodput, and CPU/RSS |

## 16. Pre-Conclusion Checklist

```text
[ ] Symptom, impacted users, route, and SLO have measurable definitions
[ ] Baseline matched on workload, version/region/pod cohorts
[ ] Sample counts, success/error/timeout counts, and traffic volume captured
[ ] Metrics/traces/logs aligned via UTC + exact traceId/requestId
[ ] Histogram aggregation, sampling, and dropped telemetry accounted for
[ ] Request critical path compared with queue, DB acquire, and query durations
[ ] JFR/GC/thread dumps come from the right pod, window, and event settings
[ ] OS/container CPU quotas, throttling, RSS/network checked where relevant
[ ] At least two hypotheses formed, with falsifying signals defined
[ ] Controlled intervention run, or reasons why not documented
[ ] Re-measured p95/p99, errors, throughput, CPU, memory, downstream load
[ ] Neither synthetic data nor a single snapshot used as sole proof
[ ] Report distinguishes CONFIRMED / LIKELY / UNKNOWN
[ ] Access controls, redaction, retention, and rollback plan in place
```

**"Done"** means an evidence-backed conclusion repeatable under equivalent conditions, causing no new regressions and stating remaining unknowns. **No single chart, single log line, or single thread dump can prove root cause on its own.**

## 17. Self-Check Questions

**Question 1:** HTTP p99 rose alongside heap used. Does that prove GC caused the slowdown?

**Answer:** No. You need GC pause overlap, traces, queue depth, CPU/OS metrics, and workload context. Both could be effects of a backlog.

**Question 2:** Why not add queue p95 + DB p95 to estimate total request p95?

**Answer:** Percentiles come from different sample ranks and spans can overlap. Inspect per-request durations or proper histogram aggregation.

**Question 3:** If DB query duration stayed flat while the DB client span grew, what else should be measured?

**Answer:** DB pool acquisition wait, retries, connection/transaction wait, network, and remote service behavior.

**Question 4:** Does the absence of `jdk.JavaMonitorEnter` in JFR prove there is no monitor contention?

**Answer:** No. The event may be disabled, below threshold, outside the recording window, or missed by sampling.

**Question 5:** Why is `pool.getActiveCount()==maxPoolSize` insufficient to conclude a pool bottleneck?

**Answer:** It is a snapshot; if queue wait is low and throughput meets demand, a busy pool can be healthy. Inspect trends, queue wait, worker stacks, and downstream capacity.

**Question 6:** Why not use `System.currentTimeMillis` to time operations inside the JVM?

**Answer:** Wall-clock time can be adjusted; `System.nanoTime` is suited for relative elapsed durations within the same JVM.

**Question 7:** Why is a p99.9 from 30 requests unconvincing?

**Answer:** Too few samples to characterize extreme tails. Gather adequate request volume and state percentile/aggregation methods.

**Question 8:** Canaries changed JDK, executor size, and cache TTL simultaneously and latency dropped. Do we know which change fixed it?

**Answer:** No; too many variables changed at once. Run controlled experiments or isolate variables to measure individual effects.

**Question 9:** If p95 dropped while 5xx rose, was the optimization a success?

**Answer:** Not automatically. The system may simply be failing slow requests early; inspect errors/timeouts/successful throughput and overall SLOs.

**Question 10:** When no falsification test has been run yet, how should the RCA be phrased?

**Answer:** Record it as a **hypothesis**, stating confidence level, evidence sources, unknowns, and next tests—never as a confirmed root cause.

**Remember:** In **Java 11+ testing and optimization**, follow the chain **symptoms → multiple sources of evidence → competing hypotheses → falsifiable experiments → verified conclusion**. Metrics show trends and distributions; traces show request paths; logs show errors and context; JFR, GC logs, and thread dumps illuminate the JVM; OS/container, DB, and network telemetry reveal external conditions. Align time windows, workloads, instances, and IDs; distinguish **correlation** from **causation**, especially before tuning GC, increasing thread counts, or changing databases.

**Official, currently applicable references:** [Oracle Java SE 11 — Troubleshoot Performance Issues Using JFR](https://docs.oracle.com/en/java/javase/11/troubleshoot/troubleshoot-performance-issues-using-jfr.html); [Oracle Java SE 11 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/11/troubleshoot/diagnostic-tools.html); [Oracle Java SE 11 — Unified Logging / java](https://docs.oracle.com/en/java/javase/11/tools/java.html); [Oracle Java SE 11 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html); [Oracle Java SE 11 — ThreadMXBean](https://docs.oracle.com/en/java/javase/11/docs/api/java.management/java/lang/management/ThreadMXBean.html); [Oracle Java SE 11 — System.nanoTime](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/System.html#nanoTime()); [OpenTelemetry Java — Instrumentation and Context Propagation](https://opentelemetry.io/docs/languages/java/instrumentation/); [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/); [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/).