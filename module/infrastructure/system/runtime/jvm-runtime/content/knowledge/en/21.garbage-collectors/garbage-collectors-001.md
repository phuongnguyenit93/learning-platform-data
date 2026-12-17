# Choosing a Collector by Latency, Throughput, Memory, and CPU

There is no single best garbage collector for every Java application. Each collector balances application pause time, throughput, auxiliary memory overhead, and CPU spent on GC work differently. A collector that optimizes tail latency may consume more CPU or heap headroom; a collector that optimizes throughput may produce longer pauses; a collector with a small footprint may fit lightweight applications but fail to scale well as heap size and live set grow.

Collector selection should start from service objectives and the actual workload. Measure p95/p99 latency, throughput, GC pauses, allocation rate, post-GC live set, heap headroom, CPU, and container limits. Then compare collectors on the same JDK, hardware, heap configuration, and workload. Do not choose based solely on an average pause number or a synthetic benchmark.

This lesson compares Serial GC, Parallel GC, G1, ZGC, and Shenandoah; explains the trade-offs among latency, throughput, memory, and CPU; and provides a verifiable workflow for testing, reading GC logs, and making decisions.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish latency, throughput, memory footprint, and CPU cost in GC selection.
2. Explain why a collector with low pauses can still reduce throughput or increase resource usage.
3. Compare the main characteristics of Serial GC, Parallel GC, G1, ZGC, and Shenandoah.
4. Choose an initial collector based on SLA, heap size, live set, allocation rate, and CPU quota.
5. Read the GC metrics needed to evaluate a collector.
6. Distinguish pause time from time-to-safepoint and other causes of latency.
7. Design a fair benchmark across multiple collectors.
8. Tune heap and GC flags based on evidence rather than arbitrary tuning.
9. Recognize when the problem lies in allocation churn, object retention, CPU starvation, or native memory.
10. Make a collector decision based on measurement results and operational requirements.

## 1. Four Dimensions to Consider When Choosing a Collector

### 1.1. Latency

Latency is the time it takes for a request or task to complete. For interactive applications, tail latency is often more important than the average. A long GC pause can slow down many in-flight requests at once, pushing up p99 even when the JVM behaves normally most of the time.

Metrics to track:

- p50: median latency.
- p95 and p99: latency in the tail of the distribution.
- Maximum or operationally significant outliers.
- GC pause p50/p95/p99/max.
- Pause count and total pause time within the observation window.

A low average pause does not guarantee good tail latency. A rare but very long pause can still violate the SLA.

### 1.2. Throughput

Throughput is the amount of work completed per unit of time, such as requests/second, messages/second, or batch records/second.

GC consumes CPU and execution time. In a stop-the-world collector, the application makes no Java code progress during a pause. In a concurrent collector, the application keeps running but must share CPU and memory bandwidth with GC workers.

Therefore, a collector with short pauses does not necessarily achieve high throughput. If concurrent GC consumes substantial CPU under heavy load, the application may process fewer requests even when pauses are short.

### 1.3. Memory (Footprint and Headroom)

Distinguish among:

- Heap max: maximum Java heap limit.
- Heap committed: amount of heap memory the JVM has committed for use.
- Live set: amount of data remaining reachable after an appropriate collection.
- GC overhead: remembered sets, marking metadata, evacuation reserve, forwarding/relocation metadata, or collector-specific structures.
- Native memory: thread stacks, metaspace, code cache, direct buffers, and native libraries.
- Container/process limit: overall memory budget that the process must stay within.

Concurrent collectors typically need extra headroom to simultaneously retain live objects, allocate new objects, and run concurrent collection. If the heap is tight against the limit, the collector may encounter allocation stalls, evacuation failures, or fall back to a phase with longer pauses.

Do not evaluate memory cost by heap used alone. Track process RSS/working set, container memory, and native memory whenever possible.

### 1.4. CPU

GC uses CPU to scan roots, mark objects, copy/move objects, process references, and maintain metadata.

- Parallel collectors can use multiple cores during a pause to shorten collection time.
- Concurrent collectors use CPU while application threads are still running.
- Serial collectors reduce worker coordination overhead, but only one worker performs the main GC work.
- Low CPU quotas can starve concurrent collectors of CPU and prolong collection cycles.
- CPU saturation caused by the application can leave GC without enough resources to finish its work in time.

Measure CPU per process/container and around GC events. Low average CPU over a long window does not rule out throttling right when a pause occurs.

## 2. Execution Models of Collector Groups

### 2.1. Stop-the-World

Stop-the-world (STW) is a phase in which relevant application threads are paused so the JVM can perform work that requires a stable heap/thread state.

Serial and Parallel perform their main collections using an STW model. G1 also has STW phases, notably young/mixed evacuation pauses, even though it performs marking and some other work concurrently.

STW does not automatically mean a collector is poor. Short, infrequent pauses can be a good choice if the application prioritizes throughput.

### 2.2. Parallel Collection

Parallel GC splits collection work across multiple GC workers. During STW collection phases, multiple cores can work together to finish faster.

Parallel GC targets throughput. In return, the application still stops during collection; pauses can be long if the heap/live set is large or CPU is insufficient.

### 2.3. Concurrent Collection

Concurrent collectors perform part of the GC work while application threads continue running. This can reduce pause times, but GC and the application compete for CPU, cache, and memory bandwidth.

Concurrent does not mean zero pauses. The collector still needs short synchronization phases, root processing, or completion of object relocation work. The goal is to control pauses and tail latency according to the collector's characteristics.

### 2.4. A Collector Cannot Be Compared by a Single Metric

A collector may exhibit:

- Lower pauses but higher CPU usage.
- Higher throughput but larger p99 pauses.
- Higher required heap headroom.
- Larger memory overhead.
- Different behavior when the live set approaches heap max.
- Different results depending on allocation rate and object sizes.

You must evaluate the service's full set of goals rather than optimizing one metric while breaking another.

## 3. Comparing Common Collectors

### 3.1. Serial GC

Serial GC performs the main collection work with a single GC worker. Collection phases are STW.

**Strengths**

- Simple model with minimal multi-worker coordination overhead.
- Low footprint and low worker count.
- Can suit small heaps, lightweight applications, or environments allocated little CPU.
- Easy to use as a baseline for certain small workloads.

**Limitations**

- Does not split GC work across multiple cores.
- Pauses can grow as heap, live set, or reference count increases.
- Not a typical choice for server services requiring stable latency under heavy load.

**When to Consider**

Small applications, small heaps, moderate allocation rates, limited CPU, and measurements showing that pauses meet the SLA.

### 3.2. Parallel GC

Parallel GC (typically selected in HotSpot via `-XX:+UseParallelGC`) uses multiple GC workers for main collection phases. Its primary goal is throughput.

**Strengths**

- Leverages multiple cores to process STW collections.
- Can achieve high throughput when GC work is substantial and CPU is available.
- Often suits batch jobs, compute jobs, or services prioritizing total work completed.

**Limitations**

- Application threads still stop during collection phases.
- Pauses can exceed the target of latency-sensitive services.
- GC workers can contend for CPU with the application, especially in containers with low quotas.

**When to Consider**

Throughput is more important than tail latency, the machine has multiple CPUs actually allocated, and measured pauses remain within acceptable bounds.

### 3.3. G1 GC

G1 (Garbage-First) divides the heap into regions. It collects young regions and selects old regions with good reclamation payoff to form a collection set. G1 performs concurrent marking and STW evacuation phases.

**Strengths**

- Balances throughput and pauses across many server workloads.
- Can prioritize regions with high garbage density for efficient reclamation.
- Uses pause prediction and adjusts the collection set toward a pause-time target.
- Fits many applications with medium to large heaps.

**Limitations**

- Still has STW pauses; the pause target is not a hard guarantee.
- Remembered sets, region metadata, and evacuation reserves add overhead.
- When the live set is high or to-space is insufficient, evacuation can struggle.
- Needs CPU and headroom to perform concurrent marking/cleanup.

**When to Consider**

When a balanced choice is needed, targeted pause management is desired, and server workloads have varied allocation/heap patterns. G1 is a reasonable baseline on many modern HotSpot configurations, though benchmarking is still required.

### 3.4. ZGC

ZGC is a collector focused on low latency, performing much of its critical work concurrently with short pause phases. Implementation details and generational mode behavior vary across JDK versions.

**Strengths**

- Designed to keep pauses short even with large heaps.
- Can suit services with strict tail latency requirements.
- Relocates objects and performs substantial GC work concurrently while the application runs.

**Limitations**

- Needs CPU to run concurrent GC work.
- Needs sufficient heap headroom so the application can keep allocating while GC works.
- Memory/metadata overhead and throughput trade-offs depend on workload, JDK, and configuration.
- Under CPU throttling or when allocation rate outpaces reclamation, the application can still slow down or hit allocation stalls.

**When to Consider**

The SLA requires very low pauses, the heap/live set is large or other collectors' pauses fail to meet the target, and the environment has sufficient CPU and memory headroom. Verify JDK version and platform support.

### 3.5. Shenandoah

Shenandoah is a latency-oriented collector that performs marking and compaction largely concurrently, with short pause phases for state coordination.

**Strengths**

- Aims for low pauses and reduces pause dependence on heap size.
- Can suit tail-latency-sensitive services.
- Concurrent compaction reclaims and compacts memory while the application continues running.

**Limitations**

- Concurrent work uses CPU and memory bandwidth.
- Has its own overhead and needs headroom for collection progress.
- Availability, platform support, and build characteristics depend on JDK/vendor.
- Results depend heavily on workload, allocation rate, and CPU quota.

**When to Consider**

Low latency is needed, Shenandoah is supported in the JDK being used, and benchmarks in a realistic environment demonstrate benefits over G1/ZGC.

### 3.6. Directional Comparison Table

| Collector | Common Goal | Pauses | CPU | Memory/Headroom | Typical Workloads Considered |
|---|---|---|---|---|---|
| Serial | Simplicity, small footprint | STW; can grow with large heap/live set | One primary GC worker | Typically low worker overhead | Small apps, low CPU |
| Parallel | Throughput | STW; depends on collection volume | Uses multiple workers during pause | Needs suitable heap, worker stacks/metadata | Batch, throughput-oriented |
| G1 | Balance and pause control | STW pauses alongside concurrent phases | Needs CPU for both app and concurrent GC | Region/remembered-set overhead, evacuation reserve | Diverse server workloads |
| ZGC | Low latency | Designed for very short pauses; pauses still exist | Significant concurrent CPU | Needs headroom and metadata | Strict tail latency, large heaps |
| Shenandoah | Low latency | Designed for short pauses; pauses still exist | Significant concurrent CPU | Needs headroom and metadata | Latency-sensitive services |

This table is directional only. There is no fixed ranking across all versions, CPUs, heaps, and workloads.

## 4. Selection Matrix by Priority

### 4.1. Prioritizing Throughput

If the primary goal is completing the most work in a given period:

1. Start benchmarking with Parallel GC.
2. Compare against G1 if better pause control is needed.
3. Measure GC CPU, application CPU, and total throughput.
4. Verify that pauses do not cause batch windows or timeouts to be exceeded.
5. Check whether the CPU quota is sufficient for the chosen number of GC workers.

Parallel GC can be a good choice for batch jobs, but if pauses are long enough to trigger downstream timeouts or queue backlogs, the overall throughput advantage can disappear.

### 4.2. Balancing Latency and Throughput

If the service needs both good throughput and controlled tail latency:

1. Start with G1 on an appropriate HotSpot JDK.
2. Measure p95/p99 request latency and GC pause distribution.
3. Check live set, allocation rate, and CPU.
4. If pauses still violate the SLA after ruling out other causes, benchmark ZGC or Shenandoah if supported.
5. Choose the configuration that meets both latency and throughput goals.

Do not switch to a concurrent collector because of a single isolated pause. First determine whether that pause was caused by GC work, TTSP, CPU starvation, or another source.

### 4.3. Prioritizing Very Low Latency

If request timeouts are tight or a single long pause causes severe impact:

- Evaluate ZGC and Shenandoah.
- Measure tail latency under peak load, not just when idle.
- Provision enough CPU and heap headroom for concurrent work.
- Monitor allocation stalls, GC cycles, and memory overhead.
- Confirm actual pauses in a production-like environment.

Latency-oriented collectors reduce pause times by design, but cannot eliminate every source of latency such as lock contention, scheduling, I/O, safepoint coordination, or CPU saturation.

### 4.4. Prioritizing Footprint and Low-CPU Environments

If the application is small or the container is allocated a limited amount of CPU:

- Evaluate Serial GC.
- Avoid enabling too many GC workers when CPU quota is low.
- Monitor pauses as heap and live set grow.
- Compare with G1/Parallel if the workload scales up.

A collector with fewer workers can save overhead, but you should not assume Serial will remain better as the heap grows.

### 4.5. Decide by Workload, Not Application Label

"Web service", "batch", or "microservice" is not enough to choose a collector. Two web services can have very different allocation rates, live sets, CPU quotas, and SLAs.

Describe the workload quantitatively:

- Request/message rate.
- Concurrency.
- Allocation bytes/second.
- Post-GC live set.
- Heap max and memory limit.
- CPU quota and saturation level.
- Target p95/p99 latency.
- Batch window duration or target throughput.

## 5. Metrics to Measure Before Choosing

### 5.1. Application Latency

Collect p50, p95, p99, and outliers per endpoint or task type. Record GC pause timestamps to correlate with latency.

If p99 rises without coinciding with GC pauses, investigate locks, thread scheduling, network, storage, queueing, and safepoints.

### 5.2. GC Pauses

Track:

- Pause count.
- Pause total.
- Pause average.
- p95/p99/max pause.
- Collection type and phase.
- Pause timestamps.
- Percentage of time paused in the observation window.

Do not rely only on the average. A collector with a low average but occasional long full GCs may still miss the SLA.

### 5.3. Allocation Rate

Allocation rate is the rate of object creation, typically measured in bytes/second. It affects how quickly the heap fills and how frequently GC runs.

A high allocation rate can reflect legitimate workload or allocation churn. If many short-lived objects are created continuously, reducing object churn can improve throughput regardless of which collector is used.

### 5.4. Live Set and Retention

Live set is the volume of objects remaining reachable after an appropriate collection. It determines the non-reclaimable portion of the heap and affects future allocation capacity.

If the post-GC baseline rises over time, investigate caches, queues, sessions, static references, and object retention. Changing the collector does not fix a memory leak.

### 5.5. Promotion and Old-Generation Pressure

For generational collectors, track promotion rate and old generation occupancy. High promotion can cause old collections to run more frequently.

Collectors do not expose generations in the exact same way. ZGC/Shenandoah and their generational modes have collector- and JDK-specific structures/metrics. Use the metrics the actual collector provides rather than rigidly applying G1/Serial pool names.

### 5.6. CPU and Throttling

Measure:

- Process CPU and container CPU.
- CPU throttled time/throttled periods.
- GC worker activity where available.
- Run queue or scheduling delay.
- CPU saturation during GC phases.

Concurrent collectors need CPU while the application is running. If quota is insufficient, concurrent cycles can stretch out, shrinking heap headroom and increasing the risk of allocation stalls.

### 5.7. Memory Headroom

Track heap used/committed/max, live set, RSS, and container memory limit. Concurrent collectors need space to continue allocating while GC is working.

If heap max is close to the container memory limit without leaving room for native memory, the process can be OOMKilled even when the Java heap is not full.

## 6. Reading GC Logs to Understand Collector Behavior

### 6.1. Enabling Unified Logging

On JDK 9 and later, enable GC and safepoint logs:

~~~bash
-Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

You can enable additional heap information during investigation:

~~~bash
-Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

Debug level can produce large logs and I/O overhead. Enable it only for an appropriate duration and configure rotation/retention.

### 6.2. Reading Collection Types and Pauses

Logs help answer:

- Which collector is running?
- Did the collection occur due to allocation pressure, humongous allocation, or another reason?
- Was it a young, mixed, or full collection?
- How long did the pause last?
- How did the heap change before/after collection?
- Were there evacuation failures, allocation stalls, or full GCs?
- When did a concurrent cycle start and finish?

Phase names and display formats depend on the collector/JDK. Do not apply G1 log reading rules to ZGC or Shenandoah without understanding their corresponding events.

### 6.3. Separating Time-to-Safepoint from GC Pause Time

When safepoint logs provide a breakdown, separate:

- Time-to-safepoint: time to bring required threads to a safe state.
- Time-at-safepoint: time the VM operation performs work while threads are stopped.

If TTSP accounts for most of the time, changing the collector may not fix the root cause. Investigate scheduling, CPU throttling, threads not reaching polls, or special execution paths.

If time-at-safepoint dominates and the operation is GC, analyze collector phases, live set, and heap. If the operation is not GC, investigate the corresponding subsystem.

### 6.4. Illustrative Example

Suppose two configurations show the following numbers under the same workload:

| Metric | Configuration A | Configuration B |
|---|---:|---:|
| p99 request latency | 180 ms | 95 ms |
| Total GC pause / minute | 1.8 s | 0.35 s |
| Throughput | 8,000 req/s | 7,400 req/s |
| Process CPU | 68% | 82% |
| Peak RSS | 3.1 GiB | 3.8 GiB |

Interpretation:

- B significantly reduces tail latency and total pause time.
- B also uses higher CPU and memory.
- If the latency SLA is the top priority and the container has headroom, B may be a good choice.
- If CPU and memory limits are tight or throughput is the priority, evaluate the trade-off.
- You cannot conclude from this table alone unless run count, warm-up, and load conditions were equivalent.

These are synthetic numbers to illustrate the comparison method, not benchmark results of a specific collector.

## 7. Fair Collector Benchmarking Process

### Step 1 — Define Objectives and Limits

Specify:

- p95/p99 SLA.
- Minimum throughput.
- CPU limit.
- Container memory limit.
- Expected heap max.
- Batch completion window, if applicable.
- Maximum acceptable pause limit.

### Step 2 — Record the Baseline

Before changing the collector, collect:

- JDK vendor/version and OS/architecture.
- Actual JVM flags.
- Heap max/committed/used.
- GC logs and JFR.
- CPU, throttling, RSS/container memory.
- Application latency and throughput.
- Allocation rate and post-GC live set.

### Step 3 — Select Suitable Candidates

There is no need to benchmark every collector. Select based on constraints:

- Serial when footprint and CPU are very constrained and the workload is small.
- Parallel when throughput is the priority and CPU is available.
- G1 when balance is needed.
- ZGC/Shenandoah when very low tail latency is a key requirement and the platform supports them.

### Step 4 — Keep Test Conditions Identical

Keep fixed:

- Same JDK build when comparing collectors within one runtime.
- Same machine or container resource limits.
- Same heap max and reasonable heap policy.
- Same dataset, request mix, and concurrency.
- Same warm-up duration.
- Same run duration.
- Same metric collection method.

Changing heap size or CPU quota at the same time as the collector makes it difficult to attribute improvements.

### Step 5 — Warm Up and Run Multiple Iterations

JIT compilation, class loading, caches, and background activity affect results. Run warm-up before taking measurements; repeat runs under equivalent conditions.

Do not rely on a single favorable run. Compare medians and distributions across runs, and record outliers.

### Step 6 — Run Representative and Peak Loads

The benchmark must include:

- Normal load.
- Peak load.
- Allocation bursts.
- Live set near realistic levels.
- Run duration long enough to observe multiple GC cycles.
- Batch or maintenance tasks if they affect the same JVM.

A collector may perform well at low load yet lose headroom or throughput at peak.

### Step 7 — Compare Across Multiple Dimensions

| Group | Metrics to Compare |
|---|---|
| Latency | Request and GC pause p50/p95/p99/max |
| Throughput | requests/second or records/second |
| CPU | Process CPU, GC CPU, throttling |
| Memory | Heap used/committed/max, RSS, container memory |
| GC behavior | Cycle frequency, total pause, concurrent duration, allocation stalls |
| Stability | Full GC, OOM, evacuation failure, timeouts, error rate |

### Step 8 — Choose a Configuration That Meets Constraints

Eliminate configurations that violate hard limits first, such as OOM, container kills, or p99 exceeding SLA. Among the remaining configurations, choose the one that best balances the service's objectives.

Document the rationale and benchmark data so the decision can be re-evaluated when upgrading the JDK or when the workload changes.

## 8. Scenario-Based Selection Examples

### 8.1. Small Command-Line Application

Characteristics:

- Small heap.
- Few concurrent requests.
- Limited CPU.
- No complex tail latency SLA.

Evaluation approach:

1. Start with the JDK default collector.
2. Benchmark Serial GC if footprint and CPU are priorities.
3. Monitor pauses and startup time.
4. Keep the configuration simple if results meet requirements.

### 8.2. Batch Processing

Characteristics:

- Processes large volumes of data.
- Throughput matters.
- Pauses are acceptable as long as total completion time meets the target.
- Machine has multiple allocated cores.

Evaluation approach:

1. Benchmark Parallel GC.
2. Compare G1 if pauses affect the batch window or downstream systems.
3. Measure GC CPU and application CPU.
4. Check live set and heap headroom.
5. Evaluate total records/second rather than pauses alone.

### 8.3. Balanced Web Service

Characteristics:

- Continuous requests.
- p99 matters.
- Throughput must still meet targets.
- Workload has varying allocation and live set.

Evaluation approach:

1. Use G1 as a reasonable baseline on modern HotSpot.
2. Measure p99 request latency and pause distribution.
3. If GC pauses are the main cause and still violate the SLA, benchmark ZGC/Shenandoah.
4. Compare CPU and RSS alongside latency.
5. Do not switch collectors if latency spikes are mainly due to locks, network, or TTSP.

### 8.4. Very Low-Latency Service with Large Heap

Characteristics:

- A single long pause directly impacts the SLA.
- Large heap/live set.
- CPU and memory headroom available.

Evaluation approach:

1. Benchmark ZGC and/or Shenandoah if supported by the JDK.
2. Use peak load and near-production live set.
3. Monitor concurrent GC CPU and allocation stalls.
4. Ensure container memory covers heap plus native/GC overhead.
5. Verify actual tail latency across multiple cycles.

### 8.5. Container with Limited CPU

Characteristics:

- Small CPU quota.
- Concurrent GC can compete for CPU with the application.
- Parallel GC workers can suffer throttling.

Evaluation approach:

1. Measure throttling before changing the collector.
2. Benchmark Serial, G1, or Parallel with an appropriate worker count.
3. Evaluate a concurrent collector only if CPU headroom remains.
4. Monitor application throughput while GC is running.
5. Do not size GC workers to host core count if the container is only granted a fraction of CPU.

## 9. Adjusting Heap and GC Flags After Choosing a Collector

### 9.1. Start with Heap Sizing

Set `-Xms` and `-Xmx` based on workload, live set, allocation rate, and memory budget. Do not set heap max equal to total container memory because the process also needs native memory and headroom.

Illustrative configuration:

~~~bash
java -Xms1g -Xmx3g -jar app.jar
~~~

These values are not general recommendations. Measure peak RSS and container memory before deciding.

### 9.2. Select the Collector Explicitly in Benchmarks

Examples:

~~~bash
# Serial
java -XX:+UseSerialGC -Xms512m -Xmx2g -jar app.jar

# Parallel
java -XX:+UseParallelGC -Xms1g -Xmx4g -jar app.jar

# G1
java -XX:+UseG1GC -Xms1g -Xmx4g -jar app.jar

# ZGC (only when supported by JDK/platform)
java -XX:+UseZGC -Xms2g -Xmx4g -jar app.jar

# Shenandoah (only when supported by JDK/vendor/platform)
java -XX:+UseShenandoahGC -Xms2g -Xmx4g -jar app.jar
~~~

These are syntax examples. A comparison is not fair if candidates use different heap sizings without a clear reason.

### 9.3. Confirm Which Collector Is Actually Used

Read GC initialization logs and JVM flags:

~~~bash
java -Xlog:gc+init=info -XX:+UseG1GC -version
jcmd PID VM.flags
~~~

Flag names, support, and output depend on the JDK/vendor. Some builds do not support every collector. Verify on the actual deployment runtime, not just on a development machine.

### 9.4. G1 Pause Target

`-XX:MaxGCPauseMillis` is a soft target that G1 considers when planning collections. It is not a hard limit guaranteeing every pause stays shorter than that value.

Setting the target too low can cause G1 to collect more frequently or choose smaller collection sets, hurting throughput. Set the target based on measurements and SLA rather than picking the smallest number possible.

### 9.5. Parallel Worker Count

Worker count affects collection speed and CPU remaining for the application. Increasing workers can shorten pauses but increase CPU contention/throttling.

Start with ergonomics, measure CPU and pauses, and adjust only when evidence warrants it. In containers, confirm the JVM detects the right CPU quota.

### 9.6. Concurrent GC Threads

Concurrent collectors need workers running alongside application threads. Increasing concurrent workers can help collection keep up with allocation, but also takes more CPU from the application.

Reducing workers too much can lengthen concurrent cycles and exhaust heap headroom. Benchmark against actual allocation rate and CPU quota.

### 9.7. Do Not Tune Too Many Flags at Once

Changing collector, heap size, pause target, worker count, and container quota simultaneously destroys your ability to attribute causes. Each test round should change a small group of settings with a clear hypothesis, keep logs, and compare against the baseline.

## 10. When Changing the Collector Will Not Solve the Problem

### 10.1. Memory Leak or Overly Large Live Set

If objects remain reachable due to unbounded caches, queue backlogs, static references, or listeners, no collector can reclaim them.

Inspect the post-GC baseline and heap dumps. Fix retention or data sizing before changing the collector.

### 10.2. Allocation Churn

If the application creates short-lived objects at a very high rate, every collector has to handle that allocation pressure. Use JFR allocation profiling to find classes/methods creating many objects; reduce boxing, temporary collections, or unnecessary copies when backed by evidence.

### 10.3. High TTSP

If most of the safepoint time is spent in time-to-safepoint, the cause may be thread scheduling, CPU throttling, or execution paths slow to reach polls. Changing the collector does not necessarily fix this.

Separate TTSP from time-at-safepoint before concluding that pauses are caused by the collector.

### 10.4. CPU Saturation

If the application already consumes nearly its entire CPU quota, concurrent GC can reduce throughput. Review the CPU budget, concurrency, allocation, and collector choice.

Adding workers in a CPU-starved environment can worsen throttling.

### 10.5. Native Memory or Container Limits

If the heap remains low while RSS/container memory is high, the issue may lie in direct buffers, thread stacks, metaspace, code cache, or native libraries. Changing the collector does not free those resources.

## 11. Symptoms to Investigate by Collector Behavior

| Symptom | Direction for Investigation |
|---|---|
| Frequent Young GC | Allocation rate, Eden sizing, object churn, workload bursts |
| Repeated Full GC | Live set, promotion, heap headroom, explicit GC, retention |
| G1 evacuation failure | To-space reserve, live set, heap pressure, allocation bursts |
| Prolonged concurrent cycle | CPU quota, concurrent workers, allocation rate, headroom |
| Allocation stall | Collector not reclaiming fast enough, heap nearly full, insufficient CPU |
| Long pause but short GC work | TTSP, scheduling, and safepoint coordination |
| Short pauses but lower throughput | Concurrent GC CPU, memory bandwidth, worker contention |
| Stable heap but growing RSS | Native memory, direct buffers, thread stacks, mappings |
| High p99 not coinciding with GC | Locks, I/O, network, scheduling, queueing |

Event names and failure representations depend on collector/JDK. Use logs from the actual running runtime to confirm.

## 12. Observability and Correlation Tools

### 12.1. GC Logs

Use unified logging to record collections, phases, heap usage, and pauses. Keep time, uptime, level, and tags to correlate with application logs.

### 12.2. JFR

JFR can provide events on GC, allocation, CPU, thread scheduling, and runtime behavior. A recording helps answer:

- Which classes/methods see rising allocations?
- Which GC phases consume time?
- How does CPU load change?
- Which threads are blocked or waiting?
- Do GC events coincide with request latency spikes?

Event availability and detail depend on JDK/recording settings.

### 12.3. jcmd and Heap Dumps

Use `jcmd PID GC.heap_info` to view heap state. When the live set grows, take a heap dump under appropriate conditions and analyze dominators/paths to GC roots.

Heap dumps help identify object retention; they do not replace GC logs for measuring pause timelines.

### 12.4. OS and Container Metrics

Collect RSS/working set, CPU usage, CPU throttling, cgroup memory current/limit, and process thread count. This data is essential for understanding memory/CPU costs outside the Java heap.

### 12.5. Request Metrics

Plot p95/p99 latency and throughput with timestamps alongside GC/JFR. Without application metrics, it is difficult to tell whether a pause actually impacts the SLA.

## 13. Collector Decision Checklist

Before choosing or changing a collector, confirm:

- [ ] p95/p99 SLA and target throughput are clear.
- [ ] JDK vendor/version and platform support for the collector are verified.
- [ ] Allocation rate and post-GC live set have been measured.
- [ ] Heap max, committed, and memory headroom have been calculated.
- [ ] CPU quota, throttling, and host contention have been measured.
- [ ] GC pause distribution and concurrent phases have been logged.
- [ ] TTSP has been separated from time-at-safepoint where needed.
- [ ] Native memory, RSS, and container limits are monitored.
- [ ] Benchmarks use the same workload, heap policy, and environment.
- [ ] Warm-up and multiple runs are included.
- [ ] Latency, throughput, CPU, and memory are compared together.
- [ ] Unresolved leaks or allocation churn are not mistaken for a collector issue.
- [ ] Flag changes are documented with a rollback plan to the baseline.

## 14. Common Misconceptions to Avoid

1. **Assuming there is one best collector for every application.** Each collector has different trade-offs.
2. **Choosing solely by average pause.** Tail latency, max pause, and throughput also matter.
3. **Assuming a low-pause collector always has high throughput.** Concurrent GC can consume CPU while the application runs.
4. **Assuming Parallel GC has no STW because it uses multiple workers.** Parallel describes multiple workers; main collections can still stop application threads.
5. **Assuming G1 is completely concurrent.** G1 still has STW evacuation pauses.
6. **Assuming ZGC/Shenandoah have zero pauses.** They aim for low pauses, not eliminating every pause phase.
7. **Assuming concurrent work is free.** It competes with the application for CPU, cache, and memory bandwidth.
8. **Assuming a larger heap always helps every collector.** A larger heap can increase headroom, but also increases footprint, live set, and operational cost.
9. **Assuming `-Xmx` can equal the container memory limit.** The process still needs native memory and headroom.
10. **Assuming adding host CPUs automatically helps a container.** The JVM is constrained by the actual CPU quota allocated.
11. **Assuming adding GC workers always shortens total time.** It can starve application CPU and increase throttling.
12. **Assuming the G1 pause target is a hard deadline.** It is a soft goal, not a guarantee.
13. **Assuming switching collectors fixes a memory leak.** Reachable objects must still be retained.
14. **Assuming switching collectors reduces allocation churn.** Object creation rate is determined by workload and code.
15. **Assuming every latency spike is caused by GC.** Locks, I/O, network, queueing, and scheduling can also be responsible.
16. **Assuming high TTSP means high GC pause work.** Time-to-safepoint must be separated from operation time.
17. **Assuming all collectors share the same generation/pool metrics.** Structures and events depend on collector/JDK.
18. **Assuming one benchmark run is enough.** Warm-up, host noise, and load can skew results.
19. **Assuming a flag from one JDK exists across all JDKs/vendors.** Check documentation and the deployed runtime.
20. **Assuming reducing pauses is the only goal.** A configuration must satisfy SLA, throughput, CPU, and memory budgets together.

## Conclusion

Choosing a collector is a balancing problem across four dimensions: latency, throughput, memory, and CPU. Serial GC can fit small workloads and low footprints; Parallel GC targets throughput; G1 balances throughput and goal-driven pause management; ZGC and Shenandoah focus on low latency via substantial concurrent work at the cost of CPU and heap headroom.

Start from your SLA and workload metrics: p95/p99 latency, throughput, allocation rate, live set, GC pauses, CPU quota, and memory limits. Benchmark suitable candidates under equivalent conditions, run long enough and across multiple iterations, and compare all metrics together. Do not switch collectors to mask memory leaks, allocation churn, high TTSP, or native memory growth.

A sound decision requires evidence, documented configuration, and the ability to re-measure when the JDK, hardware, or workload changes. The right collector is the one that meets the service's real-world constraints at an operable CPU and memory cost.
