# Establishing a Performance Baseline and Comparing CPU, Memory, GC, and Latency

## 1. Goal: reproducible performance measurement

A single faster run is not enough to prove a new JDK is better. Results can shift due to CPU contention, different container quotas, different test data, un-warmed JIT compilation, GC not yet in steady state, or the load generator becoming the bottleneck.

A **performance baseline** is a set of measurements collected under a fixed procedure on a clearly described workload and environment. A baseline tells the team how much CPU and memory the application consumes, how GC behaves, what request latencies look like, and how much normal run-to-run variation exists.

This lesson belongs to the **Build and Deployment** chapter of the **JAVA_VERSION_JAVA25** module, covering **"Establishing a performance baseline and comparing CPU, memory, GC, and latency."** Content uses Java 25 as the study baseline and contrasts changes applicable in JDK 27, the current GA release as of **2026-11-27**.

The objective is to build baselines for both microbenchmarks and live services; measure CPU, heap/native memory, garbage collection, throughput, and latency; and compare runs in an explainable, repeatable way.

### After this lesson, you will be able to

1. Distinguish microbenchmarks, application-level benchmarks, and load testing.
2. Define workload, environment, warm-up, and steady-state criteria.
3. Use JMH for small measurements and load tests for end-to-end latency.
4. Measure CPU, allocation rate, heap, RSS, native memory, and container limits.
5. Read unified GC logs and JFR to diagnose CPU/memory consumption causes.
6. Analyze latency using p50, p95, p99, throughput, and error rate.
7. Compare JDK 25 and JDK 27 without conflating multiple changes into one conclusion.
8. Understand the impact of default G1 and compact object headers in JDK 27.
9. Set acceptance thresholds and make rollout decisions based on SLOs.

## 2. What makes up a baseline?

A good baseline includes three groups of information:

- **Environment description:** JDK vendor/build, OS, CPU, RAM, container limits, JVM flags, GC, dependencies, and application configuration.
- **Workload description:** request mix, payloads, concurrency or arrival rate, dataset, warm-up duration, and measurement duration.
- **Results:** CPU, heap/native memory, GC activity, throughput, latency percentiles, errors, and variance across runs.

There is no workload-independent baseline. A service might be fast on cache-read requests yet slow on database queries; a batch job may optimize throughput while an API needs low p99 latency.

### Minimum metric set

| Group | Metrics to record | Questions answered |
| --- | --- | --- |
| CPU | Process CPU, machine CPU, CPU throttling, GC CPU | Is the app or GC consuming CPU? Is it capped by quota? |
| Memory | Heap used/committed/max, live set, RSS, native memory | How much real RAM does the application need? |
| Allocation | Bytes allocated/s, objects allocated, promotion | How rapidly does the application create objects? |
| GC | Pause count/time, pause percentiles, concurrent time, Full GC | How does GC affect latency and throughput? |
| Latency | p50, p95, p99, max per endpoint | How long do users actually wait? |
| Throughput | Requests/s, operations/s, records/s | How much work does the application complete? |
| Reliability | Error rate, timeouts, retries, rejected requests | Was performance achieved by dropping errors or overflowing queues? |

~~~mermaid
flowchart TD
    A["Lock down question and SLO"] --> B["Freeze artifact, JDK, and environment"]
    B --> C["Define workload and load model"]
    C --> D["Warm-up per predefined criteria"]
    D --> E["Measure CPU, memory, GC, and latency"]
    E --> F["Repeat multiple independent runs"]
    F --> G["Analyze distribution and variance"]
    G --> H{"Meets thresholds with no regression?"}
    H -->|Yes| I["Canary and rollout"]
    H -->|No| J["Investigate root cause, change one factor, re-measure"]
~~~

## 3. Distinguishing three benchmark levels

Do not use one tool for every question.

| Level | Example question | Suitable tool |
| --- | --- | --- |
| Microbenchmark | Is this parse, serialize, or algorithm faster? | JMH |
| Component benchmark | What throughput does a repository, HTTP client, serializer, or pipeline achieve? | JMH with appropriate fixtures or a specialized test harness |
| Macrobenchmark / load test | What p95/p99 does the service achieve on real requests? | Gatling, k6, wrk2, or suitable load generator |
| Production observation | After deploy, how did CPU/heap/GC/latency change? | Metrics, tracing, JFR, GC logs, and infrastructure telemetry |

### Microbenchmarks do not replace load tests

JMH measures a slice of work at the JVM level and controls factors such as warm-up, measurement iterations, and forks. It does not automatically simulate networking, databases, load balancers, queues, container scheduling, or full request paths.

Conversely, load tests reveal end-to-end results yet struggle to isolate a single method. When an endpoint is slow, use JFR or component benchmarks to narrow down the cause.

A hand-written loop around System.nanoTime can be skewed by JIT compilation, dead-code elimination, constant folding, loop unrolling, GC, and execution order. JMH provides a proper harness to mitigate common biases. JMH documentation recommends using a standalone Maven benchmark project so benchmarks initialize properly and run more reliably than ad-hoc runs inside an IDE. [OpenJDK JMH](https://github.com/openjdk/jmh)

## 4. Locking down the question and criteria before running

Formulate the benchmark question as a testable hypothesis.

Example:

> With the same artifact, request mix, and container quota, does upgrading the runtime from JDK 25 to JDK 27 reduce p95 latency by at least 5% without increasing peak RSS by more than 5% and without increasing error rate?

This question has one primary variable (JDK runtime), a fixed workload, primary metric p95 latency, guardrails peak RSS and error rate, and predefined acceptance thresholds.

If the goal is to test a GC change, focus the question on the GC collector or GC configuration; do not change JDK, heap, framework, and database simultaneously.

### Defining SLOs and thresholds

| Metric | Example criterion | Notes |
| --- | --- | --- |
| p95 latency | ≤ 200 ms | Per endpoint or transaction |
| p99 latency | ≤ 500 ms | Needs sufficient observations to estimate the tail |
| Throughput | ≥ 1,000 req/s | Must accompany error rate |
| Error rate | < 0.1% | Includes timeouts and server errors |
| Peak RSS | ≤ 1.5 GiB | Fits container memory limit |
| CPU | ≤ 70% of quota at target load | Leaves headroom for bursts |
| GC pause | Per latency SLO | Do not look only at average pause |
| Full GC | None during steady-state test | If workload causes one, explain why |

The numbers above are examples only. SLOs must be derived from product requirements and actual load levels.

## 5. Freezing the environment before measuring

For meaningful comparisons, record and hold steady these factors:

| Group | Must fix or record |
| --- | --- |
| JDK | Vendor, full version, build, JVM implementation |
| Artifact | Git commit, checksum, compiler release, dependencies |
| Host | CPU model, core count, RAM, kernel/OS |
| Container | Image digest, CPU quota, memory limit, cgroup version |
| JVM | Heap, GC, flags, agents, JFR settings |
| Application | Profiles, environment variables, feature flags |
| Dependencies | Database, cache, broker, HTTP services, network path |
| Data | Dataset, cache state, DB snapshot, payload sizes |
| Load | Arrival rate/concurrency, request mix, ramp-up |
| Observability | Metrics, tracing, JFR, logging level |
| Co-tenancy | Background jobs, noisy neighbors, CPU contention |

### Same artifact or recompile?

When measuring runtime impact alone, prefer using the same artifact if its bytecode runs on both JDKs. If recompiling source with a new JDK at the same time, the compiler may emit different bytecode or metadata; results then reflect both compiler and runtime changes.

Two separate experiments can be run:

1. **Runtime-only comparison:** identical artifact and dependencies, changing only the JDK runtime.
2. **Full upgrade comparison:** rebuilt with the target toolchain and deployed with the planned production configuration.

Do not collapse both results into a single "new JDK is faster" number.

### Verifying the exact running binary

~~~bash
java -version
java -XshowSettings:properties -version
~~~

Record java.version, java.runtime.version, java.vendor, java.vm.name, java.vm.version, os.name, and os.arch. If running inside a container, execute this verification inside the exact deployment image and process context.

## 6. Designing a representative workload

The workload must reflect the distribution of work the application actually receives.

For a REST service, specify request proportions per endpoint, payload sizes and data distributions, cache hit/miss ratios, authentication/authorization paths, database query mixes, connection and transaction counts, concurrency or arrival rates, error rates, retries, and timeouts.

For batch/workers, specify records/s or jobs/s, batch sizes, record size distributions, malformed data rates, worker counts, and time spent reading, processing, and writing.

### Load model: closed-loop vs. open-loop

- **Closed-loop:** the load generator sends the next request after the previous one completes. When the service slows down, the request emission rate drops automatically.
- **Open-loop:** the load generator emits requests at a configured arrival rate, relatively independent of response times. When the service falls behind, queues and latency surface more clearly.

Closed-loop suits some user/concurrency models, but can mask overload because request rate drops as latency rises. Open-loop is useful when testing a fixed arrival rate; monitor queues, dropped requests, and whether the load generator itself keeps up.

Use the same load model for both baseline and candidate. Never compare closed-loop on an old JDK against open-loop on a new JDK.

### Checking the load generator

The load generator must have spare CPU/network headroom. If the load-generating machine saturates, measured request rates no longer represent service capacity. For network benchmarks, run the generator on a separate host and record latency/network metrics on both sides.

## 7. Warm-up and steady-state

The JVM needs time to load classes, profile code, JIT-compile, initialize connection pools, and warm caches. Measuring right after process launch reflects startup rather than steady-state performance.

Separate three phases:

1. **Startup:** process launch to readiness.
2. **Warm-up:** post-readiness until workload and runtime stabilize per defined criteria.
3. **Measurement:** official measurement window.

### Example steady-state criteria

An illustrative convention:

- Throughput reaches at least 95% of target.
- p95 latency stays within SLO.
- CPU/GC metrics show no abnormal upward trend.
- Conditions above hold across three consecutive 30-second windows.

Do not pick steady-state criteria after inspecting results. If the application sees periodic traffic variations, the measurement window must be long enough to cover that cycle.

### JMH warm-up

~~~java
package benchmarks;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
@State(Scope.Thread)
public class FindFieldBenchmark {
    @Param({"order=12345;status=ready;region=apac",
            "order=98765;status=pending;region=emea"})
    public String input;

    @Benchmark
    public int parse() {
        return input.indexOf("status=");
    }
}
~~~

The example above illustrates harness configuration, not a real measurement. Real benchmarks must perform realistic logic, avoid constant inputs that let the compiler over-optimize, and ensure results are consumed.

Run the benchmark using the JMH runner built in the project:

~~~bash
java -jar target/benchmarks.jar FindFieldBenchmark -f 3 -wi 5 -i 8
~~~

Use JMH's gc profiler option to gather additional allocation/GC metrics when needed:

~~~bash
java -jar target/benchmarks.jar FindFieldBenchmark -prof gc
~~~

JMH results must be reviewed alongside forks, warm-up, measurement time, and variance; do not just copy a single score.

## 8. Independent repetition and noise reduction

A single run cannot describe normal variance. Execute multiple independent runs with fresh processes/JVMs for startup benchmarks or service-level tests.

Practical procedure:

1. Run a pilot of 5–10 runs per variant to spot noise and test bugs.
2. Determine the official run count based on variance and minimum detectable difference.
3. Randomize baseline/candidate order or use paired blocks.
4. Run each trial with identical data, load model, and duration.
5. Record failed or timed-out runs; never silently drop them from reports.
6. Report medians, percentiles, and confidence intervals of differences.

Example paired blocks:

~~~text
Block 01: JDK 25 -> JDK 27
Block 02: JDK 27 -> JDK 25
Block 03: JDK 27 -> JDK 25
Block 04: JDK 25 -> JDK 27
~~~

Randomizing order reduces the impact of CPU thermals, background load, and drift over time. If using multiple hosts, stratify by host/instance; do not pool data from differently configured machines without noting it.

### Sample counts and percentiles

p99 is a tail percentile and requires more observations than the median. With only a few hundred requests, p99 can depend on very few samples. Report actual request counts and measurement windows; do not claim p99 is stable when sample sizes are too small.

Request samples inside one process are also not multiple independent startups. For startup benchmarks, one sample is one fresh process launch. For service load tests, many requests within one run describe that run's latency distribution; multiple runs are needed to measure run-to-run stability.

## 9. Measuring CPU: process, host, and container

CPU utilization must be read at the right scope:

- **Process CPU:** CPU time consumed by the JVM process.
- **Host CPU:** overall utilization on the machine.
- **Container CPU:** CPU usage relative to allocated quota/cpuset.
- **GC CPU:** share of CPU spent on GC threads.
- **Application CPU:** CPU spent on application threads/JIT/compiler and other runtime activities.

If process CPU is high while the host has ample spare CPU, the service may be hitting its container quota. If host CPU is high due to other processes, the service may slow down even if the JVM is not exhausting its own CPU quota.

### Observation tools

On Linux you can use:

~~~bash
pidstat -u -r -d -p <pid> 1
~~~

Or view a container summary:

~~~bash
docker stats
~~~

With cgroup v2, you can cross-check cpu.stat, memory.current, memory.max, and memory.events in the container's cgroup directory. On other platforms, use equivalent OS/container runtime monitoring tools.

### CPU ratio

\[
CPU\ cores\ used \approx \frac{\Delta process\ CPU\ time}{\Delta wall\ time}
\]

For example, a process consuming 4 seconds of CPU over 2 elapsed seconds averages 2 CPU cores. This ratio can exceed 100% because multiple threads run in parallel.

Do not compare CPU percentages of two containers if their quotas differ. Record both CPU time/cores used and allocated quota.

### CPU throttling

In containers with a CPU quota, a process can be throttled even when the host still has spare CPU. Track throttling counts/duration from cgroup metrics. When benchmarking, keep quotas and cpusets identical; otherwise CPU time and latency cannot be compared directly.

## 10. Measuring memory: heap is not RSS

Heap is only one part of process memory.

| Component | Contents |
| --- | --- |
| Java heap | Objects, arrays, and GC-managed data |
| Metaspace | Class metadata |
| Code cache | JIT-compiled code |
| Thread stacks | Stacks of platform threads and runtime threads |
| Direct/native buffers | Off-heap buffers, native allocations |
| Native libraries/runtime | JVM structures, JNI, allocator, and native libraries |
| Mapped memory | File mappings and other mapped regions |

### Heap metrics

- **Used:** amount of heap currently occupied.
- **Committed:** amount of heap the JVM has committed from the OS.
- **Max:** maximum heap limit configured/determined by ergonomics.
- **Post-GC live set:** data remaining alive after collection.
- **Allocation rate:** rate of object/byte creation.
- **Promotion rate:** rate at which objects move to old generation.

Do not treat high heap used right before GC as a memory leak. Watch the post-GC live set trend across multiple cycles under the same workload.

### RSS and container memory

RSS (Resident Set Size) approximates the memory pages of a process resident in RAM, encompassing both heap and native portions. RSS does not equal heap used or heap committed.

Inside a container, memory usage is also affected by page cache and cgroup-accounted items. Comparing heap against memory limit while ignoring direct buffers, thread stacks, metaspace, and native libraries can trigger OOMKilled before heap even reaches Xmx.

### Capturing heap/native memory snapshots

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

To analyze native memory, enable Native Memory Tracking (NMT) from JVM startup:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Then:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

NMT carries overhead and must be enabled at startup; use it in a controlled diagnostic run rather than toggling it arbitrarily between benchmark variants. Cross-check OS/container RSS with NMT and heap metrics to pinpoint where native memory grows.

## 11. Allocation rate and object lifetime

Two applications with the same heap size behave very differently under GC if allocation rates or object lifetimes differ.

For example:

- Service A creates many short-lived objects mostly reclaimed in the young generation.
- Service B creates fewer objects, yet many survive long enough to grow the old generation.
- Service C allocates large arrays/objects, which can put humongous-region pressure on G1.

Measure allocation bytes/s, object allocation hot spots, promotion, and live set. JFR allocation sampling helps find classes/methods allocating heavily; you do not need every event enabled at high detail in every production run.

If allocation rate is high, check:
- Creating temporary objects inside loops.
- Repeated boxing/unboxing.
- String concatenation/serialization.
- Buffer copying.
- Collection resizing.
- Large request/response object graphs.
- Unbounded caches or holding references too long.

Do not optimize solely to reduce allocations if doing so complicates code or increases CPU; re-measure latency, CPU, and memory after each change.

## 12. Measuring GC with unified logging

Unified JVM logging is the current mechanism for writing GC logs. Example:

~~~bash
java \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
  -jar app.jar
~~~

If deeper diagnostics are needed for G1:

~~~bash
java \
  -Xlog:gc*=debug:file=gc-debug.log:time,uptime,level,tags \
  -jar app.jar
~~~

Do not use legacy GC logging flags like PrintGCDetails or Xloggc in new configurations; use unified logging and run java -Xlog:help on the target JDK.

### GC metrics to extract

| Metric | Meaning |
| --- | --- |
| Pause count | Number of application pauses caused by GC |
| Pause duration | Duration of each pause |
| Pause p95/p99/max | Tail of the pause distribution |
| Total pause time | Total time the application was paused |
| Concurrent cycle duration | Duration of concurrent phases |
| Allocation rate | Object allocation pressure |
| Promotion/live set | Live data promoted to old generation |
| Full GC | Signal to investigate heap pressure or collector falling behind |
| Evacuation failure / allocation stall | GC could not reclaim/relocate fast enough to meet demand |

Do not inspect only average pause time. A few long pauses can heavily impact p99 latency even when the average pause is low.

### Pause time ratio

\[
GC\ pause\ ratio = \frac{Total\ GC\ pause\ time}{Measurement\ wall\ time}
\]

This ratio helps compare under identical workloads, yet does not explain all GC overhead; concurrent GC can consume significant CPU outside stop-the-world pauses. Always read concurrent time and GC CPU as well.

## 13. G1 in JDK 27 and implications when comparing JDKs

JDK 27 makes an important default change via **JEP 523**: G1 becomes the default garbage collector in all environments, rather than defaulting only on server-class machines. When upgrading from JDK 25 to JDK 27, small machines or environments that previously used Serial GC by ergonomics may switch to G1 if no collector is explicitly configured. [JEP 523 / JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)

Therefore, when benchmarking a JDK upgrade:

1. Record the actual collector selected in both releases.
2. Compare using the same collector if you want to isolate runtime impact.
3. Run an additional measurement under default configuration if you want to know the real post-upgrade production experience.
4. Do not attribute all differences to JIT or compiler if the default collector changed.

### G1 is not a real-time collector

G1 aims to meet its pause-time goal with high probability by predicting collection cost; it does not guarantee every pause stays under the threshold. G1 uses CPU alongside the application for part of its concurrent work, so throughput may be lower than throughput-oriented collectors. [G1 GC Guide](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)

Start with G1 defaults, set Xmx if needed, and tune pause goals only after measuring. Avoid locking the young generation with options like Xmn without clear evidence, as doing so prevents G1 from sizing generations dynamically to hit pause-time targets. [G1 Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html)

### Controlled collector comparison

| Collector | When to test | Metrics to watch |
| --- | --- | --- |
| G1 | JDK 27 default baseline | Throughput, pause distribution, CPU, heap |
| Parallel GC | Throughput prioritized and longer pauses acceptable | Throughput, CPU, Full GC, pauses |
| ZGC | Very strict latency SLOs | p99 latency, CPU, heap headroom, concurrent work |
| Shenandoah | Supported distribution needing low-pause concurrent GC | Pauses, CPU, allocation pressure, pacing, and throughput |

Only compare collectors on the same binary/vendor, same workload, heap budget, CPU quota, and load. A collector with lower pauses that uses more CPU can worsen throughput or end-to-end p99.

## 14. Compact object headers in JDK 27

JDK 27 enables **Compact Object Headers** by default via JEP 534. On 64-bit architectures, object headers shrink from 96 bits to 64 bits; this change can reduce heap footprint, improve deployment density, and improve data locality. [JEP 534 / JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)

When comparing memory footprint between JDK 25 and JDK 27, record the object header layout. If JDK 27 uses compact headers while the JDK 25 baseline does not, part of the heap difference may come from object layout rather than solely from GC or JIT.

Design two measurement passes if needed:

- **Default-to-default:** each JDK runs with its own defaults; measures the real upgrade outcome.
- **Controlled configuration:** try to keep relevant features aligned if both releases support them and the goal is isolating one factor.

Do not disable compact headers in production just to make two metrics look alike if that is not your intended deployment configuration. Document the mode in use and explain its impact when interpreting results.

## 15. JFR to correlate CPU, allocation, and GC

JDK Flight Recorder (JFR) collects events about the JVM, CPU, GC, allocations, threads, locks, and runtime. Use JFR to find the cause behind an observed metric, such as rising CPU or worsening p99 latency.

Start a recording at launch:

~~~bash
java \
  -XX:StartFlightRecording=filename=baseline.jfr,settings=profile,duration=5m \
  -jar app.jar
~~~

Or attach to a running process:

~~~bash
jcmd <pid> JFR.start name=baseline settings=profile duration=5m filename=baseline.jfr
~~~

Inspect a recording summary:

~~~bash
jfr summary baseline.jfr
~~~

Print useful events:

~~~bash
jfr print --events jdk.CPULoad,jdk.GarbageCollection,jdk.GCHeapSummary,jdk.ExecutionSample,jdk.ObjectAllocationSample baseline.jfr
~~~

Available event names and fields may differ across JDK releases/recording settings. Inspect jfr metadata or jfr summary on the exact runtime before writing rigid parsers.

### Using JFR to answer specific questions

| Signal from metrics | Events/aspects to check |
| --- | --- |
| CPU rising | CPU load, execution samples, hot methods |
| Allocation rising | Object allocation samples, allocation by class/method |
| Long GC pauses | GarbageCollection, GCPhasePause, heap summary |
| Threads waiting | ThreadPark, JavaMonitorEnter, socket/file I/O |
| Throughput dropping | CPU saturation, GC concurrent work, blocked threads |
| Heap steadily rising | Live object samples, heap summaries, class histogram in a diagnostic run |

JFR recording incurs overhead depending on settings and workload. Keep recording settings identical between baseline and candidate when comparing metrics with JFR; to measure pure performance, run an additional pass without profiling to assess observation overhead.

### JFR redaction in JDK 27

JDK 27 adds **JEP 536 — JFR In-Process Data Redaction**: command-line arguments and initial values of environment variables/system properties are redacted in the recording before data leaves the process. This reduces secret exposure risk in those fields. However, do not assume every JFR event is automatically sanitized; still protect recording files, restrict access, and inspect data before sharing. [JEP 536](https://openjdk.org/jeps/536)

## 16. Measuring latency properly

Latency is the time an operation takes from its start timestamp to its completion timestamp. For APIs, measure client-observed latency, server-side request duration, dependency latency (database, cache, remote HTTP), and queue/wait time if requests traverse an executor or broker.

### Percentiles matter more than a single average

| Metric | Meaning |
| --- | --- |
| p50 | A typical request at the middle of the distribution |
| p90 | 90% of requests are faster than or equal to this value |
| p95 | Latency of most requests, commonly used for SLOs |
| p99 | Slow tail, sensitive to contention and dependency outliers |
| max | Slowest case in the measurement window; sensitive to outliers |

Do not sum endpoint p95s to fabricate a system-wide p95. If a service-wide latency is needed, compute it from the appropriate observation set or use histograms with matching bucket/aggregation semantics.

### Coordinated omission

With a closed-loop load generator, when the server slows down, the generator sends fewer requests; intervals where requests would have arrived yet were never sent do not appear in latency samples. This is coordinated omission, which can make latency appear better than reality under overload.

Choose a load model reflecting traffic; for fixed arrival rates, use an open-loop generator capable of recording delayed/dropped requests and confirm the generator does not saturate. Report offered load, achieved throughput, queue depth, and dropped requests alongside latency.

### Error rate accompanies latency

A service can show low latency by rejecting most requests. Report success throughput, offered request rate, achieved request rate, timeout/error/retry rate, queue depth, and rejected requests.

Never claim a latency improvement if error rate increases or more requests are dropped.

## 17. Comparing JDK 25 and JDK 27 from two perspectives

When upgrading the JDK, two distinct questions must be answered:

### A. Runtime-only comparison

Keep artifact, workload, heap, collector, and flags identical where feasible. The goal is identifying runtime/JIT/GC differences in a controlled configuration.

### B. Production-default comparison

Use the default configuration planned for deployment on each JDK. The goal is knowing how the application will behave after an actual upgrade, including when default GC or object layout changes.

| Factor | Runtime-only | Production-default |
| --- | --- | --- |
| Artifact | Kept unchanged if compatible | Can be built with the target toolchain |
| GC | Fixed to the same collector if supported | Uses each release's default |
| Compact headers | Recorded and controlled if feasible | Uses each release's default |
| Heap/CPU limits | Identical | Matches production target |
| JVM flags | Identical for relevant flags | Per rollout configuration |
| Conclusion | Runtime impact under controlled conditions | Overall impact of the upgrade |

### JDK 27 changes to record in the report

- G1 becomes the default collector in all environments (JEP 523).
- Compact object headers are enabled by default (JEP 534).
- JFR includes in-process data redaction (JEP 536).

These three changes can affect baseline GC, heap footprint, and profiling workflows. Do not interpret a JDK 25 to JDK 27 upgrade result while ignoring them. [JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)

## 18. Baseline report tables

Use a consistent table per run:

| Run | JDK/build | GC | CPU quota | Heap max | Offered load | Throughput | p95 | p99 | Peak RSS | GC pause ratio | Errors |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 25.x | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |
| 2 | 25.x | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |
| 3 | 27.x | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |
| 4 | 27.x | ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |

A summary table should add:

| Metric | Baseline median | Candidate median | Difference | CI / variance | Meets threshold? |
| --- | ---: | ---: | ---: | --- | --- |
| Throughput | ... | ... | ...% | ... | ... |
| p95 latency | ... | ... | ...% | ... | ... |
| p99 latency | ... | ... | ...% | ... | ... |
| Process CPU cores | ... | ... | ...% | ... | ... |
| Peak RSS | ... | ... | ...% | ... | ... |
| Allocation rate | ... | ... | ...% | ... | ... |
| GC pause ratio | ... | ... | ...% | ... | ... |
| Error rate | ... | ... | ... | ... | ... |

For lower-is-better metrics:

\[
Improvement(\%) = \frac{Baseline - Candidate}{Baseline} \times 100
\]

For higher-is-better throughput:

\[
Gain(\%) = \frac{Candidate - Baseline}{Baseline} \times 100
\]

Report both absolute numbers and percentages. If baseline is near 0, percentages can mislead; prefer absolute differences.

### Statistical interpretation

- Use median and IQR/MAD to describe run-to-run variation.
- Use confidence intervals for differences/ratios when drawing conclusions.
- For paired blocks, analyze differences within each block.
- Do not discard outliers without predefined exclusion criteria and independent evidence.
- If the CI is wide or spans both notable improvements and regressions, conclude there is insufficient evidence.

## 19. Common benchmarking mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Measuring right after startup | JIT/cache/connection pool not warmed up | Separate startup, warm-up, and measurement |
| Running only once | Variance is unknown | Repeat multiple independent runs |
| Hand-written nanoTime loops | Skewed by JIT, dead-code elimination, and setup | Use JMH |
| Comparing different workloads | Changes cannot be isolated | Fix request mix, data, and load model |
| Looking only at host CPU | Unknown which process/container consumes CPU | Record process CPU, quota, and throttling |
| Looking only at heap used | Misses native memory/RSS | Measure heap, RSS, NMT, and cgroup |
| Looking only at average GC pause | Masks pause tails | Report p95/p99/max and concurrent time |
| Looking only at average latency | Masks tail latency | Report p50/p95/p99 |
| Omitting error rate | Artificially low latency from failed/dropped requests | Report offered/achieved load and errors |
| Running generator on the same host | Competes for CPU with the service | Separate hosts or monitor generator |
| Changing multiple flags at once | Cannot identify which factor caused the shift | Vary one parameter group per experiment |
| Enabling profiler only on candidate | Unequal overhead | Use identical settings or measure separately |
| Comparing JDK 25/27 while ignoring default GC | Misattributes difference to JIT | Record actual collector and run both perspectives |
| Equating RSS with heap used | Two different quantities | Analyze native, committed, and cgroup |

## 20. Hands-on lab: creating a baseline for a REST service

### Context

A REST service runs in a container with a 2 CPU quota and a 2 GiB memory limit. The team plans to upgrade from JDK 25 to JDK 27 and determine how the change affects latency, CPU, memory, and GC.

### Tasks

1. Record JDK vendor/build, OS/CPU, image digest, CPU quota, and memory limit.
2. Record artifact checksum, dependencies, JVM flags, and application configuration.
3. Identify the actual GC running on JDK 25 and JDK 27.
4. Design a request mix covering read endpoints, write endpoints, and heavy data-processing endpoints.
5. Choose an appropriate open-loop or closed-loop load model; specify offered load and concurrency.
6. Run a pilot to verify the load generator and warm-up.
7. Execute multiple independent process/service runs in randomized order.
8. Collect process CPU, container CPU/throttling, heap used/committed/max, RSS, and native memory.
9. Enable unified GC logging with identical configuration on both variants.
10. Collect JFR recordings with identical settings to investigate CPU, allocation, and GC.
11. Measure throughput, p50, p95, p99, max, error rate, and dropped requests.
12. Create a runtime-only comparison table if collector/flags can be held equal.
13. Create a production-default comparison table matching the planned deployment configuration.
14. Assess the impact of default G1 and compact object headers on JDK 27.
15. Write a conclusion on SLO pass/fail, key causes, risks, and canary/rollback plan.

### Self-assessment questions

1. Which groups of information must a performance baseline record?
2. When should JMH be used versus macrobenchmarks?
3. Why should a simple nanoTime loop not be used as a microbenchmark?
4. How do startup, warm-up, and measurement differ?
5. How can a closed-loop load model mask overload?
6. Why must both offered load and achieved throughput be reported?
7. Can process CPU exceed 100%? Why?
8. How do heap used and RSS differ?
9. Why must NMT be enabled from JVM startup?
10. Why does pause ratio not reflect total GC CPU cost?
11. How does JDK 27 change G1 defaults?
12. How do compact object headers affect memory comparisons between JDK 25 and 27?
13. Why does p99 require more samples than p50?
14. When are paired runs and confidence intervals needed?
15. Why must error rate be reported alongside latency?

## 21. Baseline acceptance checklist

- [ ] Question, primary metrics, guardrails, and SLOs defined before running.
- [ ] JDK vendor/build, artifact, and dependencies recorded.
- [ ] Host/container CPU and memory limits fixed.
- [ ] Actual GC collector and JVM flags confirmed.
- [ ] Workload, data, request mix, and load model identical.
- [ ] Load generator has sufficient CPU/network headroom.
- [ ] Startup, warm-up, and measurement separated.
- [ ] Multiple independent runs executed in randomized order.
- [ ] Process, host, container CPU, and throttling monitored.
- [ ] Heap, RSS, native memory, and allocation rate recorded.
- [ ] Unified GC logs collected with identical settings.
- [ ] JFR settings identical when comparing recordings.
- [ ] Throughput, p50/p95/p99, max, errors, and dropped requests reported.
- [ ] Variance or confidence intervals included for differences.
- [ ] Impact of default G1 and compact headers recorded when upgrading to JDK 27.
- [ ] Multiple variables not tuned simultaneously.
- [ ] Acceptance criteria, canary metrics, and rollback plan exist.
- [ ] Conclusions rest on representative workloads and reproducible data.

**Completion criteria:** learners can build a reproducible performance baseline for a Java application, compare CPU, memory, allocation, GC, and latency under the same workload, explain differences between JDK 25 and JDK 27, and make upgrade decisions grounded in SLOs and measured evidence.

## 22. Official references and tools

- [OpenJDK JMH](https://github.com/openjdk/jmh): Java Microbenchmark Harness, standalone benchmark project guide and execution instructions.
- [Oracle JDK 27 — Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): default G1 in all environments, compact object headers, and JFR redaction.
- [JEP 523 — Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523): default GC change in JDK 27.
- [JEP 534 — Compact Object Headers](https://openjdk.org/jeps/534): 64-bit object headers on 64-bit architectures and memory impact.
- [JEP 536 — JFR In-Process Data Redaction](https://openjdk.org/jeps/536): redaction of sensitive data in JFR.
- [Oracle JDK 27 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html): G1 mechanisms and goals.
- [Oracle JDK 27 — G1 Tuning](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-garbage-collector-tuning.html): tuning recommendations, GC logs, and Full GC diagnostics.
- [Oracle JDK 27 — Available Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html): choosing collectors by latency, throughput, and environment.
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html): configuring recordings and event settings.
- [The jcmd Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): process diagnostics, JFR, and native memory.
- [The jfr Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html): summary, print, and analyzing recordings.
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): JVM options, heap, GC, and unified logging.

When applying to JDK vendors other than Oracle, verify GC defaults, compact-header support, JFR events, and diagnostic tools for that exact build. Do not assume the same major version always shares identical defaults or packaging.
