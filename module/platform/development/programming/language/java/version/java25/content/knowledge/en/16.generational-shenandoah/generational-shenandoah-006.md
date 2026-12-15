# Measuring Throughput, Memory, and Latency Percentiles with Representative Load

> **Chapter:** Generational Shenandoah  
> **Version:** Java 25 — JEP 521.  
> **Goal:** Design repeatable measurements to compare G1, Shenandoah SATB, and Generational Shenandoah using application throughput, latency percentiles, memory footprint, and GC data.

## 1. Why Measure with the Application's Workload?

One garbage collector may reduce pause times while consuming additional background CPU; another collector may achieve high throughput while producing a heavier latency tail. Looking at only a single number such as average pause time or GC count can lead an operations team to choose the wrong collector for the system.

This lesson focuses on three groups of outcomes:

1. **Throughput:** the number of successful business operations an application completes per unit of time.
2. **Memory footprint:** used/committed heap and the actual memory of the process or container.
3. **Latency:** response time of individual requests, especially the p50, p95, p99, and p99.9 percentiles.

Metrics must be measured under **the same representative load**. A synthetic benchmark that merely allocates arrays can be useful for exploring GC, yet it is insufficient for choosing a collector for a service with real databases, caches, networking, serialization, and concurrency.

After this lesson, you will be able to enable Generational Shenandoah properly with Java 25 flags; verify the JVM actually runs the desired collector/mode; compare three configurations—G1, Shenandoah SATB, and Generational Shenandoah; design open-loop load to measure tail latency; collect request rate, p50/p95/p99, heap, RSS/cgroup memory, and GC pauses; analyze GC logs; and draw conclusions grounded in trade-offs.

## 2. Confirming Generational Shenandoah Status in Java 25

Generational Shenandoah was introduced experimentally via JEP 404 and finalized in Java 25 via **JEP 521**. This is a HotSpot Shenandoah feature in JDK 25, not a Java language preview feature. Neither `--enable-preview` nor `-XX:+UnlockExperimentalVMOptions` is needed for this Java 25 configuration.

Flags to enable the collector and select generational mode:

~~~bash
java \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -version
~~~

The two parts serve distinct functions:

| Flag | Effect |
|---|---|
| `-XX:+UseShenandoahGC` | Selects Shenandoah as the garbage collector |
| `-XX:ShenandoahGCMode=generational` | Selects generational mode instead of single-generation SATB mode |

**Generational is not the default.** In Java 25, `ShenandoahGCMode` defaults to `satb`, i.e., single-generation Shenandoah. Thus, adding only `-XX:+UseShenandoahGC` does not enable generational mode.

### Supported Heuristic

`ShenandoahGCHeuristics` defaults to `adaptive`. When `ShenandoahGCMode=generational` is selected, JDK 25 supports only the `adaptive` heuristic. Do not apply `static` or `compact` tuning guidance from SATB mode to generational mode.

### Verifying Flags and Collector

Before running benchmarks, verify the exact runtime:

~~~bash
java --version
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -Xlog:gc+init=info \
     -version
~~~

You can inspect final JVM flags:

~~~bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -XX:+PrintFlagsFinal \
     -version | grep -E 'UseShenandoahGC|ShenandoahGCMode|ShenandoahGCHeuristics'
~~~

In Windows PowerShell, replace `grep -E` with `Select-String` or `findstr`. If the JDK vendor/build does not provide Shenandoah on the target platform, the command will fail or fail to select the collector; check the JDK distribution and supported platforms before proceeding.

**Do not copy JDK 24 instructions verbatim:** during JEP 404, generational mode was experimental and required the experimental unlock flag. Java 25 uses the `ShenandoahGCMode=generational` syntax documented under JEP 521.

Oracle JDK 26 and JDK 27 `java` documentation still lists `ShenandoahGCMode=generational`, keeps `satb` as the default, and supports only the `adaptive` heuristic for generational mode. This confirms the flags in this lesson remain maintained in newer JDKs; when deploying, still verify the actual build/vendor and platform.

## 3. Three Configurations to Compare

To determine whether benefits come from generational mode, do not compare Generational Shenandoah only against G1. Include Shenandoah SATB to separate the effect of the collector from the effect of generational partitioning.

| Label | Collector | Key Flags | Purpose |
|---|---|---|---|
| G1 | G1 GC | `-XX:+UseG1GC` | Common HotSpot server baseline |
| Shenandoah SATB | Single-generation Shenandoah | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=satb` | Same-collector control |
| Shenandoah Gen | Generational Shenandoah | `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` | Measure impact of two generations |

Use the same JAR and heap configuration, changing only collector flags between runs. Do not change heap size, CPU limit, dependencies, workload, or JVM version at the same time as the collector; if multiple variables change, you will not know which variable caused the difference.

### Sample Launch Commands

The examples below assume the application is `orders.jar`, max heap is 4 GB, and the `logs` directory already exists.

**G1:**

~~~bash
java -Xms4g -Xmx4g \
  -XX:+UseG1GC \
  -Xlog:gc*,safepoint:file=logs/g1-gc.log:time,uptime,level,tags \
  -jar orders.jar
~~~

**Shenandoah SATB:**

~~~bash
java -Xms4g -Xmx4g \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=satb \
  -Xlog:gc*,safepoint:file=logs/shenandoah-satb-gc.log:time,uptime,level,tags \
  -jar orders.jar
~~~

**Shenandoah generational:**

~~~bash
java -Xms4g -Xmx4g \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xlog:gc*,safepoint:file=logs/shenandoah-generational-gc.log:time,uptime,level,tags \
  -jar orders.jar
~~~

The `4g` values are examples only. Choose heap sizing appropriate for the application and container limits, then keep `-Xms`/`-Xmx` identical across configurations. If production uses a dynamically growing heap, benchmarks may retain that policy, provided it is applied identically across all three runs and committed heap is recorded.

## 4. Defining a Representative Workload Before Measuring

GC reacts to **allocation rate, object lifetimes, long-lived object set, and concurrency level**. A workload calling only a health endpoint or allocating a single large array does not reflect these characteristics.

For a Spring Boot service, a representative workload should cover execution paths such as:

| Business Group | Example | Memory Profile |
|---|---|---|
| Data reads | Order search, pagination, customer lookup | DTOs, entities, maps, and temporary objects |
| Data writes | Create/update orders | Validation, mapping, transactions, and events |
| Serialization | Large JSON requests/responses | Strings, byte arrays, and buffers |
| Cache | In-application cache reads/writes | Long-lived objects and reference structures |
| Integration | HTTP/database/message broker calls | Temporary objects, buffers, and waiting states |
| Burst | Rapid short-term request rate surge | Allocation spikes and GC pressure |
| Soak | Steady load over extended duration | Footprint trends and old-generation occupancy |

Before measuring, define the business request mix, input data, response sizes, error rates, concurrency level, and request arrival rate. Keep these ratios fixed across configurations.

### Do Not Use Only CPU-Bound Workloads

An integer-computing loop can generate CPU load without representing an allocation-heavy application. Conversely, a workload mostly waiting on a database can produce high latency without creating enough GC pressure. A good benchmark must reflect allocations, long-lived objects, I/O, and concurrency of the real system.

## 5. Choosing a Load Model: Open-Loop to Measure Tail Latency

There are two common ways to generate load:

- **Closed-loop:** a client sends a new request after the previous request finishes. When the server slows down, the send rate drops automatically.
- **Open-loop:** a client attempts to send requests at a configured rate, without waiting for prior requests to finish before deciding the next send time.

When measuring p95/p99 under load, open-loop avoids coordinated omission: a slow server causes closed-loop clients to send fewer requests, under-reporting the bad tail latency.

One tool you can use is k6 with the `constant-arrival-rate` executor. Run the load generator on a separate machine so the load generator's CPU does not contend for resources with the JVM under test.

### k6 Example

Create `orders-load.js`:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:8080';

export const options = {
  scenarios: {
    orders: {
      executor: 'constant-arrival-rate',
      rate: 250,
      timeUnit: '1s',
      duration: '10m',
      preAllocatedVUs: 80,
      maxVUs: 200
    }
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<250', 'p(99)<500']
  }
};

export default function () {
  const response = http.get(BASE_URL + '/api/orders?limit=20');
  check(response, {
    'HTTP 200': (r) => r.status === 200
  });
}
~~~

Run:

~~~bash
k6 run -e BASE_URL=http://test-host:8080 orders-load.js
~~~

The numbers 250 requests/second, 10 minutes, and latency thresholds are examples only. Adjust according to the service's SLOs and true capacity.

### Check Whether the Load Generator Keeps Up

Inspect k6's `dropped_iterations` metric. If iterations are dropped due to insufficient virtual users, the measurement did not achieve the intended arrival rate. Increase `preAllocatedVUs`/`maxVUs` or reduce the target rate, then rerun. Do not compare two collectors if one run failed to achieve the same offered load.

If the workload spans multiple endpoints, construct a production-like request mix, use well-distributed input data, and avoid keeping caches artificially hot on a single ID.

## 6. Metrics That Must Be Recorded

Do not use a single metric to choose a collector. Collect at least four groups:

| Group | Metrics | Meaning |
|---|---|---|
| Application | Successful operations/s or requests/s | Actual business throughput |
| Latency | p50, p95, p99, p99.9, max | Response time distribution and tail latency |
| Memory | Heap used/committed, RSS, cgroup memory current/peak | Actual process/container footprint |
| GC | Pause count, pause duration, concurrent cycle time, allocation rate, full/degenerated events | Collector cost and behavior |
| Resources | CPU user/system, GC CPU, thread count | CPU cost and resource contention |
| Quality | Error rate, timeouts, dropped iterations | Validates load and result integrity |

### Distinguishing Heap from Footprint

- **Heap used:** space currently occupied by objects according to JVM metrics.
- **Heap committed:** heap area the JVM has committed and can use.
- **RSS:** physical memory pages currently resident for the process.
- **Container memory:** container memory charged against the cgroup limit, which can include heap, metaspace, code cache, thread stacks, native buffers, and other native allocations.

Two JVMs with the same `-Xmx` can still have different RSS values. Therefore, do not infer footprint solely from `-Xmx` or heap used.

### Consistent Throughput Definition

For web services, use **successful requests per second** or **completed business operations per second**, not just client requests sent. If an iteration issues multiple requests, distinguish clearly between iterations/s and requests/s. Record error rates as well to prevent a collector from appearing to have higher throughput by returning early errors.

## 7. Collecting GC Logs and Verifying Phases

Unified logging is the foundational tool for GC analysis in JDK 25. The option:

~~~bash
-Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags
~~~

writes GC and safepoint messages to a file. Logs can show:

- Collection start/end timestamps.
- GC pauses and pause durations.
- Heap before/after collection.
- Concurrent phases and execution durations.
- Allocation failures and degenerated/full GCs if they occur.
- Non-GC safepoints that may affect latency.

Do not compare total GC cycle counts alone. Generational mode may run young collections more frequently; a higher count does not automatically mean higher total cost. Examine pause time, total concurrent time, memory reclaimed, CPU, and request latency in the same window.

### Verify the Selected Collector

At the top of the GC log, locate the message showing which collector the JVM selected. If the log does not show Shenandoah or the application did not start in the desired mode, stop the measurement and fix the configuration before collecting numbers.

### Read Logs Over the Same Time Window

Trim the log interval corresponding to the load test duration. Exclude startup/warm-up phases when targeting steady state. Retain burst and recovery windows when measuring recovery from sudden load surges.

Do not add pause durations together and treat the sum as request latency. GC pauses are only part of the impact; concurrent GC also uses CPU while the application runs, and request latency also depends on the scheduler, locks, network, database, and queues.

## 8. Measuring Heap, RSS, and Container Memory

Measure memory across multiple layers to see the true footprint.

### 8.1. Heap

You can use JMX `MemoryMXBean`, `MemoryPoolMXBean`, JFR, or JVM management tools to collect:

- Heap used and committed over time.
- Heap levels after collections.
- Live set trends after GC cycles.
- Old-generation occupancy if observable via collector metrics/logs.

Do not call `System.gc()` periodically in benchmarks to force post-GC measurement points. Those calls alter application behavior and make results diverge from production.

### 8.2. Process RSS

On Linux, check RSS:

~~~bash
ps -o pid,rss,vsz,comm -p <PID>
~~~

RSS is typically displayed in KB. Sample periodically during the benchmark window and compute peak/median/steady-state. In containers, resolve the PID within the right PID namespace.

### 8.3. Cgroup v2

In Linux containers using cgroup v2, common files include:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.max
~~~

- `memory.current`: current cgroup memory usage.
- `memory.peak`: peak memory recorded over the cgroup's lifetime.
- `memory.max`: cgroup memory limit.

If the platform uses cgroup v1 or different cgroup paths, read the corresponding files under the system's mount. Do not assume these exact paths exist on every container runtime.

### 8.4. Native Memory

Heap does not include all native memory. For deeper analysis, enable Native Memory Tracking in a separate measurement pass:

~~~bash
java -XX:NativeMemoryTracking=summary -Xms4g -Xmx4g \
  -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -jar orders.jar
~~~

Once the JVM is running, run:

~~~bash
jcmd <PID> VM.native_memory summary
~~~

NMT adds overhead and changes runtime cost; when comparing collectors, enable it identically across all configurations and note this clearly. Do not mix numbers from runs with NMT and runs without NMT.

## 9. Reading Latency Percentiles and Relating Them to GC

Percentiles tell you the threshold below which most requests complete:

- **p50:** half of requests are faster than or equal to this value.
- **p95:** 95% of requests are faster than or equal to this value.
- **p99:** 99% of requests are faster than or equal to this value.
- **p99.9:** 99.9% of requests are faster than or equal to this value.
- **max:** slowest request in the measurement window; highly sensitive to outliers and sample count.

Example:

| Collector | p50 | p95 | p99 | p99.9 | Throughput |
|---|---:|---:|---:|---:|---:|
| G1 | 18 ms | 90 ms | 180 ms | 420 ms | 2,400 req/s |
| Shenandoah SATB | 17 ms | 75 ms | 140 ms | 310 ms | 2,350 req/s |
| Shenandoah generational | 16 ms | 62 ms | 105 ms | 240 ms | 2,520 req/s |

The numbers above are **illustrative data only**, not benchmark results or performance guarantees of JEP 521. Real results depend on the application, heap, CPU, workload, and JDK build.

### When p99 Increases While GC Pauses Stay Low

Other causes may be involved:

- Concurrent GC contending for CPU with application threads.
- Allocation spikes increasing allocation pressure.
- Old generation lacking headroom or cycles unable to finish in time.
- Database/network/lock waiting.
- Container CPU throttling or host noisy neighbors.

Therefore, correlate the request timeline with GC logs, CPU, memory, and dependency latency. Do not conclude GC is the culprit merely because p99 increases at the same time a collection runs.

## 10. Repeatable Benchmark Procedure

Use a fixed procedure so results across collectors are comparable.

### Step 1 — Freeze the Environment

Record JDK vendor, full version/build, and architecture; OS/kernel, CPU model, core count, NUMA if applicable; CPU quota, memory limit, and container constraints; JAR hash, dependency versions, application config; `-Xms`, `-Xmx`, GC flags, and all JVM options; database/cache/network services and test dataset; load generator, version, script, and target arrival rate.

### Step 2 — Verify Correctness

Run smoke tests across all three configurations. Confirm the application starts, endpoints work, output data is valid, and logs select the expected collector. If a collector exhibits errors or differing business behavior, do not proceed with performance benchmarking as though the runs were equivalent.

### Step 3 — Warm-Up

Run sufficient load for the JVM to complete most JIT warm-up, stabilize application caches, and let GC enter normal operating state. For example, warm up for 5–15 minutes, though actual duration depends on the application. Exclude this phase from the steady-state window if measuring steady performance.

### Step 4 — Steady-State

Hold arrival rate, request mix, and data constant for 10–30 minutes, or longer if the application needs time to reveal old-generation/footprint trends. Collect request metrics, RSS, cgroup memory, and GC logs over the same time window.

### Step 5 — Burst and Recovery

Increase load for a controlled interval, then return to normal levels. Record p99 during burst, peak memory, GC cycles and pauses during burst, latency recovery time back to baseline, and any timeouts/errors/OOMs.

### Step 6 — Repeat and Alternate Order

Run at least 5 trials per configuration if budget allows. Alternate or interleave configurations (e.g., G1 → Gen → SATB, then SATB → G1 → Gen) to reduce bias from CPU thermals, host caches, and infrastructure variance. Report medians and spread, rather than cherry-picking a single best run.

~~~mermaid
flowchart TD
    A["Freeze JDK, app, heap, CPU, and data"] --> B["Smoke test 3 configs"]
    B --> C["Identical warm-up"]
    C --> D["Steady-state open-loop load"]
    D --> E["Burst and recovery"]
    E --> F["Collect request, memory, and GC metrics"]
    F --> G["Repeat multiple runs, alternate order"]
    G --> H["Summarize median, spread, and trade-offs"]
~~~

## 11. Results Table and Decision Making

Use a results table so the team can inspect every run:

| Metric | G1 | Shenandoah SATB | Shenandoah generational |
|---|---:|---:|---:|
| Successful requests/s | — | — | — |
| Error rate | — | — | — |
| p50 latency | — | — | — |
| p95 latency | — | — | — |
| p99 latency | — | — | — |
| p99.9 latency | — | — | — |
| GC pause p95 / p99 / max | — | — | — |
| GC pause count | — | — | — |
| Concurrent GC CPU/time | — | — | — |
| Heap used / committed | — | — | — |
| Process RSS peak | — | — | — |
| Container memory peak | — | — | — |
| Allocation rate | — | — | — |
| Dropped iterations | — | — | — |

### How to Read the Results

- If throughput rises while p99 degrades, check the tail-latency SLO before selecting the configuration.
- If pauses drop while RSS increases, evaluate memory cost per instance and deployment density.
- If memory peak drops while throughput falls, check CPU consumed by concurrent GC and allocation pressure.
- If GC cycle count rises while pauses and total CPU drop, more cycles can still be a positive outcome.
- If p99 rises alongside dropped iterations, the load generator failed to sustain load; the run is invalid for direct comparison.
- If full/degenerated GCs, allocation failures, OOMs, or large latency spikes occur, investigate logs and headroom before concluding.

Select a collector based on **SLOs and overall cost**: target throughput, required p99, memory per replica, CPU quota, and burst stability. No collector wins across all workloads.

## 12. Mistakes That Skew Measurements

| Mistake | Consequence | Fix |
|---|---|---|
| Comparing different JDK/vendor builds | Cannot separate collector impact from runtime differences | Use the exact same JDK full build |
| Changing heap size between runs | Alters allocation conditions and footprint | Keep identical Xms/Xmx or identical heap policy |
| Measuring only once | Results easily skewed by host noise and JIT | Repeat multiple runs and report median/spread |
| Using closed-loop without checking offered load | Slow server causes client to throttle send rate | Use open-loop and check `dropped_iterations` |
| Looking only at average latency | Hides tail latency | Report p50/p95/p99/p99.9 |
| Looking only at GC pauses | Ignores concurrent CPU and memory pressure | Cross-check request metrics, CPU, RSS, and GC logs |
| Looking only at heap used | Ignores native memory and container footprint | Collect RSS/cgroup memory and heap metrics |
| Running load generator on the same host as JVM | Both compete for CPU/memory | Run load generator separately |
| Enabling NMT/JFR on only one configuration | Uneven measurement overhead | Enable identically on all runs or measure separately |
| Using different data/cache states | Changes workload and allocation ratios | Reset data and keep request mix fixed |
| Enabling arbitrary tuning flags | Cannot tell where improvements come from | Start from minimal config, change one variable at a time |
| Concluding from a short burst | Misses long-term old-gen/footprint behavior | Include steady-state and soak tests |

### Note on Heap Sizing

Do not set `-Xms` equal to `-Xmx` merely to make logs easier to read if production does not run that way. One benchmark pass with fixed heap controls variables; another pass should reflect how the JVM is actually deployed. Document the goal of each pass and do not mix the two result sets.

## 13. Tuning After Baseline

After establishing a baseline, change only one parameter group at a time. In Java 25 Generational Shenandoah:

- Start with `ShenandoahGCHeuristics=adaptive`, which is the supported heuristic for generational mode.
- Do not apply `static` or `compact` to generational mode; Java 25 documentation supports only `adaptive`.
- Keep enough heap headroom for allocation spikes and concurrent collections.
- Check CPU quota; concurrent GC needs CPU to run while application threads continue executing.
- Track long-lived object ratios, old-generation occupancy, and promotion speed on real workloads.
- Adjust heap or CPU resources based on a clear hypothesis, then rerun the exact same benchmark.

Do not start by simultaneously increasing heap, GC thread count, CPU limits, and changing heuristics. If results improve, you will not know which change produced the effect.

## 14. Checklist and Practical Exercise

### Pre-Benchmark Checklist

- [ ] Use a JDK 25 build supporting Shenandoah on the deployment platform.
- [ ] Confirm `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational` starts successfully.
- [ ] Do not use preview flags or old JDK 24 experimental flags.
- [ ] Compare G1, Shenandoah SATB, and Shenandoah generational.
- [ ] Keep application artifact, JDK, heap, CPU/memory limits, and data identical.
- [ ] Workload reflects real request mix, allocation rate, object lifetimes, and concurrency.
- [ ] Use an appropriate load model; with open-loop, verify no unexpected dropped iterations.
- [ ] Collect p50/p95/p99/p99.9, throughput, and error rate.
- [ ] Collect heap used/committed, RSS/cgroup memory, and GC logs.
- [ ] Include warm-up, steady-state, burst/recovery, and multiple repetitions.
- [ ] Report median/spread rather than picking a single isolated run.
- [ ] Cross-check SLOs and footprint before deciding to switch collectors.

### Exercise: Measuring the Order API Service

A Spring Boot service handles order read and order creation requests. The goal is to keep p99 under 250 ms at 1,000 requests/second, error rate below 1%, and container memory below the deployment limit.

1. Run the same JAR on JDK 25 with G1.
2. Rerun with Shenandoah SATB.
3. Rerun with Shenandoah generational using Java 25 flags.
4. Use open-loop k6 with a production-like read/write request mix.
5. Perform warm-up, 15-minute steady-state, and 2-minute burst.
6. Collect throughput, error rate, p50/p95/p99/p99.9, heap, RSS/cgroup memory, and GC pauses.
7. Repeat at least 5 times, alternating collector order.
8. Identify which configuration simultaneously satisfies latency, throughput, and memory SLOs; explain the trade-offs.

**Self-Check Questions:**

1. Why must you compare Shenandoah SATB with generational in addition to G1?
2. Why is `-XX:+UseShenandoahGC` insufficient to enable generational mode?
3. Why is `adaptive` the heuristic to use with generational mode in Java 25?
4. Why can p99 be poor even when GC pauses remain short?
5. Why must you measure both heap and RSS/cgroup memory?
6. How does coordinated omission distort latency measurements?
7. When is a benchmark run with dropped iterations no longer valid?
8. Why must you execute multiple runs and alternate collector order?

## 15. Official Documentation

- [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): introduces generational mode into Shenandoah in JDK 25.
- [JEP 404 — Generational Shenandoah (Experimental)](https://openjdk.org/jeps/404): experimental phase prior to Java 25; reference for historical context only, not as current flag guidance.
- [Oracle JDK 25 — The java Command, Advanced Garbage Collection Options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `UseShenandoahGC`, `ShenandoahGCMode`, and `ShenandoahGCHeuristics` flags.
- [Oracle JDK 27 — The java Command, Advanced Garbage Collection Options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): confirms Generational Shenandoah options remain documented in newer JDKs.
- [Oracle JDK 25 — Garbage Collector Implementation](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-collector-implementation.html): throughput, latency, footprint, and GC measurement methodology.
- [Oracle JDK 25 — Introduction to Garbage Collection Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/introduction-garbage-collection-tuning.html): choosing collectors based on requirements and workload characteristics.
- [k6 — Constant Arrival Rate Executor](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): open-loop model for issuing iterations at a fixed rate.
- [OpenJDK JMH](https://github.com/openjdk/jmh): JVM benchmark harness for microbenchmarks; does not replace end-to-end service load tests.

> **Remember:** Use the exact same application and representative load to compare G1, Shenandoah SATB, and Generational Shenandoah. Measure throughput, p50/p95/p99/p99.9, heap, RSS/cgroup memory, and GC logs simultaneously. In Java 25, enable generational with `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational`; Shenandoah's default remains `satb`, and generational mode supports only the `adaptive` heuristic.
