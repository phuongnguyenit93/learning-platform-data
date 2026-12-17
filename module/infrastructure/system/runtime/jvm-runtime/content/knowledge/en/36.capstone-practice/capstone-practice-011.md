# Choosing Runtime Configuration from Service Goals and Verification Results

No single set of JVM flags fits every Java service. An API requiring low p99 latency, a batch worker maximizing throughput, an application inside a tight container needing memory headroom, and a scale-to-zero process needing fast startup all have different goals. Good configuration must flow from service goals, workloads, environment constraints, and measured evidence.

Selecting a runtime configuration is not about enabling as many optimization flags as possible. It is an explainable, verifiable engineering decision: determine what matters most, identify the governing constraint, make a justified change, measure both benefits and costs, and retain the configuration only when results satisfy goals while preserving correctness, reliability, and security.

A large heap can ease GC pressure yet make a container prone to OOM kills. A low-pause collector can spend extra CPU or native memory. Adding threads can raise concurrency in one stage while creating queueing and context switching elsewhere. Disabling diagnostics may save tiny overhead while making incidents impossible to investigate. These trade-offs must be weighed in the context of the specific service.

This lesson belongs to the **Capstone Practice** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management; it also practices reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain errors and optimize the runtime.

After this lesson, you can:

- Translate product goals into measurable SLOs and runtime criteria.
- Classify workloads by latency, throughput, startup, memory, and concurrency.
- Budget heap, native memory, and container headroom.
- Select JDK, collector, heap sizing, thread model, and JIT strategy from evidence.
- Distinguish reasonable starting configurations from verified tuning.
- Design baselines, benchmarks, and representative load tests.
- Use GC logs, JFR, thread dumps, heap dumps, NMT, and OS metrics for verification.
- Spot trade-offs and shifting bottlenecks after each change.
- Build configuration profiles for different service archetypes.
- Run canary rollouts, define rollback guardrails, and record reproducible configuration decisions.

## 1. Runtime Configuration Is a Goal-Driven Decision

The JVM exposes many knobs to control heap, garbage collectors, the JIT compiler, threads, diagnostics, and native memory. Yet any flag is meaningful only when tied to a specific goal and operating condition.

Examples:

- Lowering p99 latency may require reducing pause times, queue waits, or lock contention.
- Raising throughput may require cutting CPU per request, allocation rates, or synchronization cost.
- Shrinking memory footprint may require lowering live set, direct buffers, thread counts, or native allocations.
- Shortening startup may require trimming class loading, initialization, JIT warm-up, or dependency startup.
- Improving incident debuggability may require GC logging, JFR, heap dump policies, and NMT.

These goals can conflict. You cannot optimize all of them simultaneously without explicit priority boundaries.

### A Configuration Is Good Only Within a Defined Workload

A configuration that looks great on a small request set with warm caches and low concurrency can fail under peak traffic. Likewise, a microbenchmark may show a faster method while service throughput stays flat because the bottleneck sits in the database.

Therefore, every recommendation must document the workload, environment, metrics, and observation window under which the result holds.

### Do Not Measure Configuration Quality by Flag Count

A sprawling list of flags is hard to maintain and easily accumulates obsolete options. Start from supported JDK defaults and ergonomics, adding flags only with clear rationale, understood semantics, and measured impact.

## 2. Translating Service Requirements into SLOs and Guardrails

Before choosing a collector or heap size, define what makes the service successful.

### Common SLOs

| Goal | Example Metrics | Runtime Questions |
|---|---|---|
| Latency | p50, p95, p99 | Are requests waiting on GC, CPU, locks, or dependencies? |
| Throughput | requests/s, jobs/min | How much work can the JVM complete per unit time? |
| Availability | successful request rate | Are there OOMEs, crashes, timeouts, or restart loops? |
| Startup | time-to-ready | Do class loading, initialization, or warm-up dominate time? |
| Memory | peak RSS, cgroup usage, heap live set | Is there enough headroom outside the heap? |
| Cost | CPU-seconds/request, memory per replica | How much resource does each unit of work consume? |
| Recovery | time to recover | Can instances restart, warm up, and drain safely? |

### Percentiles and Tail Latency

Average latency hides a tail of very slow requests. For interactive services, inspect p95/p99 alongside throughput and error rates. A rare long GC pause can hurt p99 while barely touching the average.

### Error Budgets and Guardrails

Set thresholds that a candidate configuration must never violate:

- Error rate and timeouts.
- p95/p99 latency.
- CPU throttling.
- Peak cgroup memory and OOM events.
- GC pause distribution and GC CPU.
- Queue depth and consumer lag.
- Startup/readiness deadlines.
- Correctness and data integrity.

Guardrails need concrete thresholds tied to service SLOs. No single set of numbers fits every system.

## 3. Classifying Workloads Before Choosing a Runtime

A service can exhibit multiple traits, yet you must identify which trait dominates.

| Workload Type | Characteristics | Prominent Runtime Risks |
|---|---|---|
| Interactive API | Short requests, tail latency critical | Pauses, queueing, locks, dependencies |
| CPU-bound service | Heavy computation, CPU saturation | Hot methods, JIT, GC CPU, throttling |
| Batch/stream processing | Continuous large-volume processing | Throughput, allocation, heap pressure |
| Memory-heavy service | Large datasets/caches, high live set | Heap sizing, RSS, container limits |
| Connection-heavy service | Many concurrent connections | Thread model, direct buffers, file descriptors |
| Startup-sensitive service | Short-lived or scale-to-zero instances | Class loading, initialization, warm-up |
| Background worker | Queue-driven, drainable | Backlogs, retries, checkpoints, concurrency |
| Small utility process | Low load, minimal resources | Fixed startup and footprint overhead |

### Defining the Request Mix

Record operation proportions, payload sizes, cache hit/miss ratios, concurrency, arrival rates, bursts, processing times, and dependency latencies. A single concurrency number never captures a workload completely.

### Open-Loop vs. Closed-Loop

A closed-loop client sends the next request only after the previous finishes. When the service slows down, request emission slows too. An open-loop generator keeps arrival rate independent of response time, exposing queueing when the service falls behind load.

During load tests, document the request generation model and account for coordinated omission. Otherwise, tail latency can be severely underestimated.

## 4. Mapping the Environment and Deployment Constraints

Runtimes do not operate in a vacuum. Configurations must match actual deployment constraints.

Collect:

- JDK vendor, version, build, and architecture.
- OS/kernel and container runtime.
- CPU model, allocated cores, cpuset, and quota.
- Memory limit, swap policy, and cgroup version.
- PID/thread limits.
- Disk, file descriptor, and network constraints.
- Replica counts, autoscaling policies, and termination grace periods.
- Dependency capacities such as database connection limits.
- Observability agents, profilers, and security agents.

### CPU Quota Differs from Physical CPUs

A container may be granted only fractional CPU via quota or cpuset. The JVM detects available CPUs according to JDK and cgroup support, which must be verified inside the exact image/runtime. CPU throttling can degrade p99 even when host CPUs sit idle.

### Memory Limit Differs from Heap Limit

Container memory limits govern total cgroup memory accounting. Java heap is only one piece; metaspace, code cache, thread stacks, direct buffers, JNI, allocators, and file cache all need headroom.

### Checking Dependency Limits

Increasing threads or connection pools can push bottlenecks onto databases, brokers, or downstream APIs. Runtime configurations must stay inside system-wide capacity budgets.

## 5. Inventorying the Current Configuration

Before changing anything, record the active configuration and behavior. Never trust a single deployment file alone, since environment variables, entrypoints, operators, or platforms may inject flags.

### JVM Details

~~~bash
java -version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

jcmd requires appropriate process access permissions and varies slightly by JDK. Capture outputs alongside baseline metrics.

### Items to Record

- Xms, Xmx, and heap sizing flags.
- Collector and collector-specific options.
- MaxDirectMemorySize, Xss, and metaspace limits if set.
- JIT/tiered compilation options.
- ActiveProcessorCount or container support settings.
- GC logging and JFR recording policies.
- OOME heap dump and fatal error log paths.
- Native Memory Tracking mode.
- Agents, profilers, and startup arguments.
- Environment variables and container resource limits.

### Auditing Legacy Flags

Flags can become deprecated, change defaults, or be removed across JDKs. Never copy tuning flags verbatim from an older runtime onto a newer one without verification.

## 6. Choosing the JDK and Runtime Baseline

The JDK underpins every other choice. Pick a version supported by your organization, receiving security updates, compatible with frameworks/dependencies, and suited to the deployment platform.

### Selection Criteria

- Support lifecycle and update cadence.
- Compatibility with frameworks, drivers, agents, and native libraries.
- Class-file/API compatibility.
- TLS/security provider behavior.
- Needed GC/JIT features.
- Container awareness and architecture support.
- Diagnostics, JFR, and tooling capabilities.
- Startup, throughput, and memory on real workloads.

### Avoid Upgrading Multiple Variables at Once

Changing JDK, collector, framework, heap size, and thread model in one shot makes cause-and-effect nearly impossible to isolate. Break changes into verifiable steps unless hard dependencies force simultaneous upgrades.

### Recording Runtime Identity

Store JDK vendor/version/build, image digest, and JVM command line in deployment records. This ensures any two benchmark runs can be compared under matching conditions.

## 7. Choosing Heap Size from Live Set and Headroom

Heap size must accommodate the live set, allocation bursts, and working room for the collector. Bigger heaps do not automatically make applications faster.

### Distinguishing the Quantities

- Heap used: space currently occupied by objects per JVM metrics.
- Live set: objects remaining reachable after an appropriate collection.
- Heap committed: heap space committed by the JVM for use.
- Heap max: maximum heap limit.
- Process RSS: resident pages of the whole process.
- Container memory: cgroup/container memory accounting.

### Sizing Procedure

1. Measure post-GC live set under a representative workload.
2. Measure allocation rate and peak allocation bursts.
3. Observe promotion and old-generation occupancy.
4. Measure GC pauses, GC CPU, and throughput.
5. Reconcile native memory and RSS.
6. Set heap max inside container limits, leaving headroom for native memory.
7. Load test at peak concurrency and failure scenarios.

### Never Set Xmx Equal to Container Limit

The budget must hold heap, metaspace, code cache, thread stacks, direct buffers, JNI/native allocations, shared/file mappings, and operational headroom.

### Xms and Xmx

High Xms can avoid post-startup heap expansion at the cost of a larger initial footprint. Low Xms saves memory while idle, though the runtime may expand under load. Measure startup, footprint, and peak behavior.

### MaxRAMPercentage

Depending on the JDK, the JVM can compute heap ergonomics from a percentage of available memory. Verify which memory limit the JVM actually detects and what effective heap max results; do not assume percentages apply blindly to whatever limit you see in the orchestration layer.

## 8. Budgeting Off-Heap Memory

Once heap is sized, account for off-heap components.

| Component | Metrics or Evidence |
|---|---|
| Metaspace/class metadata | MemoryPoolMXBean, NMT Class |
| Code cache | Code cache metrics, NMT Code |
| Thread stacks | Thread count, Xss, NMT Thread, OS maps |
| Direct buffers | BufferPoolMXBean, MaxDirectMemorySize |
| JNI/native libraries | NMT if tracked, OS mappings |
| GC/JIT structures | NMT and JFR |
| Memory-mapped files | smaps/pmap, application lifecycles |
| File cache/cgroup | cgroup memory.stat |
| Shared mappings | RSS/PSS and smaps |

### Direct Memory Is Not All Native Memory

MaxDirectMemorySize can cap direct buffer allocations per JDK behavior, yet it does not cap total JNI/native allocations, thread stacks, or arbitrary mappings.

### NMT

Enable Native Memory Tracking at startup when HotSpot native categories need tracking:

~~~bash
-XX:NativeMemoryTracking=summary
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT adds overhead and misses allocations outside HotSpot. Reconcile with RSS, PSS, smaps, and cgroup metrics.

### Base Headroom on Peaks

Never size from average memory. Peaks arise from class loading, warm-up, direct buffer bursts, thread creation, heap expansion, or page cache. Measure during realistic peaks and rollouts.

## 9. Choosing a Garbage Collector from Goals

The collector is one piece of the runtime profile. Select based on latency, throughput, heap size, CPU budget, memory footprint, and JDK support.

| Collector | Common Orientation | What to Verify |
|---|---|---|
| Serial | Simplicity, small heaps/loads | Pauses when heap or workload grows |
| Parallel | Throughput | Pauses and CPU spent on GC |
| G1 | Latency/throughput balance for many server workloads | Pause targets, mixed collections, live set |
| ZGC | Low tail latency with short pauses in suitable workloads | CPU overhead, memory headroom, JDK support |
| Shenandoah | Concurrent compaction and short pauses on supporting builds | Support matrix, CPU and memory costs |

No collector is best for all workloads. Collector names and feature availability depend on JDK vendor, version, and platform.

### Selection Guidelines

- If pauses are a proven cause of p99 violations, test a latency-oriented collector.
- If CPU is constrained and pauses are tolerable, measure a throughput-oriented collector.
- If heaps are small and processes short-lived, weigh collector overhead and complexity.
- If the live set is large, measure native headroom and collector memory overhead.
- If container CPU quota is tight, concurrent GC may contend with application threads for CPU.

### A Pause Target Is Not an SLA

A target flag never guarantees every pause stays below that threshold. Measure pause distributions, GC CPU, allocation rates, throughput, and tail latency under real load.

## 10. Reading GC Evidence Before Switching Collectors

GC logs explain why collections triggered and what the collector did.

On JDKs supporting unified logging, enable logs with matching syntax:

~~~bash
-Xlog:gc*,safepoint:file=/var/log/java/gc.log:time,uptime,level,tags
~~~

Verify syntax and tags on your exact JDK. Ensure log rotation, disk capacity, and permissions.

### What to Observe

- Collection causes and frequency.
- Pause duration distribution.
- Pre- and post-collection heap occupancy.
- Allocation rate.
- Promotion and old-generation occupancy.
- Concurrent cycle duration.
- Humongous allocations or large-object behavior where applicable.
- Safepoint times.
- GC CPU and application throughput.

### Look Beyond Pauses Alone

A concurrent collector can slash stop-the-world pauses while spending extra CPU and memory. Better p99 accompanied by lower throughput or CPU throttling may still miss service goals.

### Combining with JFR

JFR adds allocation, CPU, lock, thread, compilation, and GC events. Recording settings determine detail and overhead. Keep workloads and durations equivalent when comparing baseline against candidate.

## 11. Choosing Thread Models and Concurrency

Thread count governs concurrent execution, not "bigger is always better".

### Platform Threads

Platform threads typically map to OS threads and consume native stacks plus OS resources. Thread pools should reflect work type, CPU capacity, blocking behavior, and dependency limits.

### Virtual Threads

Virtual threads suit many workloads with blocking I/O and high task concurrency. They cut thread creation/management cost compared to platform threads in many scenarios, yet they do not remove CPU, heap, connection pool, or downstream capacity limits.

### Sizing Concurrency from Workload

- CPU-bound: effective concurrency tracks available CPUs and true parallelism.
- I/O-bound: higher concurrency may help, provided queues, connections, and downstream load are bounded.
- Batch: choose worker count from throughput targets and resource budgets.
- Message consumers: align concurrency with partitions, ordering, and broker capacity.

### Measuring Threads and Queues

Use ThreadMXBean, thread dumps, JFR lock/thread events, and executor metrics. Track active threads, queue depth, wait times, rejections, context switching, and connection pool saturation.

### ThreadLocals and Xss

ThreadLocals can retain objects for the lifetime of worker pools. Large Xss inflates potential native stack budgets per platform thread. Never raise Xss or thread counts without stack evidence.

## 12. Choosing JIT and Startup Strategies

HotSpot commonly pairs an interpreter with tiered compilation to balance startup against steady-state performance. The JIT needs runtime profiles to optimize hot code.

### Two Distinct Goals

- **Cold start:** time from process launch to readiness or first useful request.
- **Steady state:** latency/throughput after class loading, warm-up, JIT compilation, and cache population.

A profile delivering high steady-state throughput with a long warm-up may poorly serve short-lived processes.

### Avoid Disabling Tiered Compilation by Intuition

JIT flags change compilation and profiling behavior. Modify them only with evidence from compilation logs, JFR, startup benchmarks, or CPU profiles.

### Class Loading and Initialization

Startup is often dominated by classpath scanning, reflection, dependency injection, static initializers, TLS setup, or dependency connections. Raising heap or switching collectors rarely fixes those costs directly.

### Native Image and Deployment Models

When startup or memory footprint dominates, evaluate AOT/native image as an architectural option. Weigh build time, compatibility, reflection/resource metadata, peak RSS, warm-up, throughput, diagnostics, and operational constraints. This changes the execution model, not merely a JVM flag.

## 13. CPU Quotas, Processor Count, and Container Awareness

HotSpot uses available CPU info for ergonomics such as GC worker counts, compiler threads, and common pool sizing. If the JVM misreads container CPU capacity, automatic sizing can be suboptimal.

### Checking Effective CPU

Reconcile cgroup CPU quota/period, cpuset, JVM-reported processor count, CPU throttling time, and host/container CPU utilization.

### ActiveProcessorCount

ActiveProcessorCount forces the JVM to use a specific processor count for internal sizing decisions. Use it only to fix a verified mismatch or apply deliberate control. It does not create extra CPU or bypass container quotas.

### UseContainerSupport

Container support and cgroup parsing vary by JDK, vendor, and version. Verify what CPU/memory limits the JVM actually detects via VM.info, system properties, runtime metrics, and logs. Never infer it purely from Kubernetes manifests.

### Signs of CPU Throttling

High CPU throttling raises latency even when the host has spare CPU. Adding GC workers or threads can worsen quota contention. Compare CPU per request, throttled time, GC CPU, and application throughput before making changes.

## 14. Selecting Configurations by Service Profile

These profiles are starting points for asking the right questions, not copy-paste flag presets. Every profile must be measured on the target JDK and workload.

| Profile | Priority | Runtime Checks | Trade-Offs to Watch |
|---|---|---|---|
| API latency-sensitive | p99 and error rate | Collector aligned with pause goals, queue bounds, lock profiling | GC CPU, native headroom, throughput |
| CPU-bound service | Throughput / CPU per request | JIT hot paths, allocation, concurrency vs. CPU quota | Compilation, GC CPU, throttling |
| Batch worker | Throughput and completion time | Parallelism, heap live set, allocation/GC balance | Pauses, peak memory, downstream load |
| Memory-constrained container | Peak cgroup memory | Heap/native budget, direct buffers, thread count | OOM kill, GC frequency, RSS |
| Startup-sensitive process | Time-to-ready | Class initialization, dependency startup, warm-up | Steady-state throughput, footprint |
| Connection-heavy service | Concurrent connections | Thread model, direct buffers, bounded pools | Native memory, file descriptors, queueing |
| Small utility process | Footprint and startup | Defaults, simple collector/runtime profile | Peak latency under load spikes |

### API Latency-Sensitive

Measure p95/p99, pause distribution, queue wait, lock contention, and dependency latency. The collector is only one piece. If p99 comes from databases or locks, switching collectors will not fix the bottleneck.

### CPU-Bound Service

Use JFR/profilers to inspect hot methods, compilation behavior, and allocations. Measure CPU per request and throughput across concurrency levels. Do not push thread count past CPU capacity when workloads do not block.

### Batch Worker

Optimize completion time and cost per record. Monitor heap live set, allocation, GC CPU, downstream throughput, and checkpoints. Longer pauses may be acceptable if the batch finishes faster and meets deadlines.

### Memory-Constrained Container

Measure RSS, cgroup memory.current, native categories, direct buffers, and thread counts. Leave headroom for file cache and native allocations. Do not blindly slash Xmx while ignoring direct buffer leaks or thread explosions.

### Startup-Sensitive Process

Measure from process launch to readiness and first useful response. Profile class loading, initialization, dependency connects, JIT warm-up, and cache population. Consider AOT/native images when startup/footprint gains outweigh build, compatibility, and diagnostic trade-offs.

## 15. Designing Baselines and Configuration Experiments

Never tweak flags on gut feeling. Establish a repeatable baseline first.

### Recording Conditions

- Artifact/commit and image digest.
- JDK vendor/version/build.
- JVM flags and environment.
- CPU/memory/PID limits.
- Collector and heap configuration.
- Dataset, request mix, and concurrency.
- Cache state and warm-up duration.
- Dependency versions and response characteristics.
- Measurement duration and timestamps.
- Enabled instrumentation/agents.

### Measuring Across Metric Groups

| Group | Key Metrics |
|---|---|
| User-facing | p50/p95/p99, error rate, timeouts |
| Capacity | Throughput, queue depth, backlog |
| CPU | CPU/request, utilization, throttling |
| Heap | Used, committed, live set, allocation rate |
| GC | Frequency, pauses, GC CPU, reclaimed bytes |
| Native | RSS/PSS, NMT categories, direct buffers |
| Threads | Active/platform/virtual threads, queue and lock waits |
| Lifecycle | Startup, warm-up, shutdown, and recovery |

### Controlling the Experiment

1. Run the baseline in a stable environment.
2. Repeat enough times to understand noise.
3. Change one primary factor per experiment.
4. Keep workload and cache conditions identical.
5. Measure both steady state and cold start if both matter.
6. Log every change and command line.
7. Run correctness tests before comparing performance.
8. Save raw results, JFR, GC logs, and config snapshots.

### When Is an Improvement Meaningful?

A change must exceed noise and pass pre-set thresholds. A 2% average improvement paired with a 30% p99 spike can be a regression. Higher throughput that breaches error-rate or CPU-throttling guardrails is likewise not a win.

## 16. Using Runtime Tools to Verify Hypotheses

Each tool answers a distinct set of questions.

| Tool | Used For |
|---|---|
| JFR | CPU, allocation, GC, locks, threads, compilation, and runtime events |
| GC logs | Collection causes, pauses, heap occupancy, GC CPU |
| Thread dumps | Thread states, deadlocks, stacks, lock waits |
| Heap dumps | Object graphs, retained heap, dominators, GC roots |
| NMT | Subset of HotSpot native memory categories |
| JMX | Heap/non-heap pools, buffer pools, threads, and runtime metrics |
| OS tools | RSS/PSS, mappings, CPU throttling, process limits |
| Application metrics/traces | Request latency, dependency timing, business outcomes |

### JFR Recording

~~~bash
jcmd <pid> JFR.start name=runtime-check settings=profile duration=60s filename=/var/log/java/runtime-check.jfr
jfr summary /var/log/java/runtime-check.jfr
~~~

Recording settings and command options depend on the JDK. Profile recordings incur overhead; review event selection, duration, and storage policies.

### Thread Dump

~~~bash
jcmd <pid> Thread.print
~~~

Capture multiple snapshots spaced appropriately when determining whether threads are progressing or stuck. A single snapshot misses timeline context.

### Heap Dump

~~~bash
jcmd <pid> GC.heap_dump /var/log/java/heap.hprof
~~~

Heap dumps can be large, cause pauses, or fill disks; check storage, privacy, and access controls before capturing.

### GC and Native Memory

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> GC.heap_info
jcmd <pid> VM.flags
~~~

NMT must be enabled at startup. Not every native allocation is tracked by NMT.

### Match Artifacts to Questions

Do not capture every dump type in every incident. Pick artifacts driven by hypotheses to limit overhead and avoid exposing sensitive data unnecessarily.

## 17. Security, Reliability, and Operability as Runtime Guardrails

A faster configuration that weakens safety or resilience is not a good configuration.

### Security

- Keep the JDK updated with security patches.
- Never enable weak protocols/ciphers to work around TLS failures.
- Protect heap dumps, JFR files, and logs as they may hold sensitive data.
- Never put secrets on command lines or inside diagnostic artifacts.
- Verify Java agents and native libraries come from trusted sources.
- Restrict access to JMX/diagnostic tools to least privilege.

### Reliability

- Set OOME policies aligned with process recovery behavior.
- Budget disk space for heap dump paths and ErrorFile locations.
- Keep readiness/liveness probes aligned with their distinct purposes.
- Implement graceful shutdown with deadlines and draining.
- Use restart backoff to prevent crash loops.
- Persist critical checkpoints and state off-heap.

### Operability

- Record command lines, image digests, and JDK identities.
- Maintain GC/JFR policies aligned with privacy and storage budgets.
- Monitor memory/CPU/threads/queues alongside business metrics.
- Document owner, rationale, and rollback criteria for every tuning change.
- Audit for config drift between staging and production.

## 18. Comprehensive Example: Choosing a Runtime for a Containerized API

Suppose an API service has the following requirements. The numbers below are exercise assumptions to illustrate decision-making, not default recommendations:

- Container memory limit: 6 GiB.
- CPU quota: 2 vCPUs.
- SLO p99: under 250 ms.
- Peak traffic: 1,200 requests/second.
- Error rate: under 0.1%.
- Startup-to-ready: under 30 seconds.
- Workload includes JSON parsing, database calls, and cache lookups.
- Baseline JFR shows high allocation in parsing; GC pauses show minor spikes, yet most p99 comes from queue waits and database latency.

### Step 1: Identify the Bottleneck

Profiling indicates GC is not the primary p99 driver. Queue waits and database responses dominate the tail. Switching collectors immediately will not solve the main goal.

### Step 2: Build a Memory Budget

Illustrative initial test budget:

| Component | Test Budget |
|---|---:|
| Java heap max | 3.5 GiB |
| Metaspace/code cache | 0.35 GiB |
| Thread stacks and JVM native | 0.55 GiB |
| Direct buffers/native clients | 0.65 GiB |
| OS/file cache/headroom | 0.95 GiB |
| Total | 6.0 GiB |

This breakdown is hypothetical for illustration; real numbers must be measured. Never treat categories as an exact additive decomposition of RSS or cgroup accounting.

### Step 3: Select the Direction of Change

- Keep the current collector in the first experiment because evidence has not shown GC is the primary bottleneck.
- Reduce allocations in JSON parsing via a controlled code change.
- Measure CPU/request, allocated bytes/request, and p99.
- Review connection pools and queue waits with the database team.
- Keep concurrency within database capacity.
- Enable GC logging and bounded continuous JFR.
- Monitor RSS/cgroup memory and direct buffer pools.

### Step 4: Compare Candidate

Run identical traffic mix, database dataset, and CPU/memory quotas. Measure throughput, p99, error rate, CPU throttling, allocation, GC, and cgroup peaks.

### Step 5: Decide

If allocations drop while p99 stays unchanged because the database still dominates, keep the code change only if CPU/cost savings justify it. If p99 climbs from queueing, tune concurrency/pool sizing and re-test. Switch collectors only if GC evidence demonstrates the collector contributes materially to the tail.

### Example Conclusion

Runtime configuration cannot replace dependency capacity planning. Optimization must target the current bottleneck and re-measure the entire request path.

## 19. Comprehensive Example: Batch Worker and Memory-Constrained Service

A batch worker processing large files exhibits low throughput, high heap pressure, and container memory near its limit.

### Required Baseline

- Records/second and completion time.
- Allocated bytes/record.
- Post-GC live set.
- Old-generation occupancy.
- GC CPU and pauses.
- Direct buffer usage.
- Peak RSS/cgroup memory.
- Worker concurrency and downstream throughput.

### Hypotheses to Test

1. Batch size too small adds high per-record overhead.
2. Batch size too large retains too many objects and expands live set.
3. High worker concurrency increases queues and buffer retention.
4. Parsing creates unnecessary intermediate objects.
5. Direct buffers are not reused/cleaned up on proper lifecycles.

### Step-by-Step Experimentation

- Measure baseline on a fixed workload.
- Vary batch size across a narrow range.
- Measure throughput and peak memory.
- Hold concurrency fixed when comparing batch sizes.
- Then vary concurrency separately and re-measure.
- Use JFR allocations and GC logs to quantify object costs.
- Use BufferPoolMXBean/NMT/OS maps if RSS diverges from heap.

### Decision

Do not pick the maximum batch size solely for peak single-run throughput. Pick the point hitting deadline and throughput goals within the memory budget, preserving headroom for peaks and recovery.

## 20. Evidence-Driven Runtime Configuration Workflow

Follow this workflow for any new runtime change. Each step must produce a reviewable artifact.

### Step 1: Define Goals

State goals with metrics and deadlines—for example, p99 under threshold at peak traffic, batch completion time, startup-to-ready, or peak cgroup memory.

### Step 2: Describe Workload and Environment

Record request mix, payloads, concurrency, arrival rates, cache states, dependency latencies, JDK, CPU quotas, memory limits, and container runtime.

### Step 3: Measure Baseline

Collect latency percentiles, throughput, error rates, CPU/request, throttling, heap/live set, allocation, GC, RSS/PSS, direct buffers, thread counts, and queue depths.

### Step 4: Locate the Bottleneck

Use traces/JFR/GC logs/thread dumps/heap dumps/NMT/OS metrics to identify the dominant cost. Distinguish CPU, GC, locks, I/O, memory pressure, and dependency bottlenecks.

### Step 5: Write Hypothesis and Guardrails

Document the expected improvement mechanism, target metrics, potential costs, and what data would refute the hypothesis. Lock guardrails before running experiments.

### Step 6: Change One Primary Factor

Modify one isolated variable such as heap sizing, collector, concurrency, batch size, or a single code path. When multiple changes are coupled, explicitly document their dependency.

### Step 7: Re-Measure and Decide

Run identical workloads repeatedly, comparing effect sizes and tails. Keep the change only when gains clear noise, correctness holds, and no guardrail is breached.

### Step 8: Roll Out and Monitor

Deploy via canary, track technical/business/security signals, ramp traffic gradually, and roll back if thresholds breach.

## 21. Writing a Runtime Configuration Decision Record

Every configuration choice should have a brief record so operators understand the rationale and can reproduce it.

~~~text
Runtime Configuration Decision Record

Service:
Owner:
Date:
Artifact / image digest:
JDK vendor / version / build:

Service goals:
- SLO:
- Peak workload:
- Startup / recovery requirement:
- Resource budget:

Baseline:
- Latency percentiles:
- Throughput / error rate:
- CPU / throttling:
- Heap / allocation / GC:
- RSS / native / cgroup:
- Threads / queues:

Observed bottleneck:
Evidence:
Hypothesis:
Configuration or code change:
Expected benefit:
Expected cost / risk:

Experiment:
- Workload:
- Environment:
- Warm-up / duration / repetitions:
- Metrics:
- Correctness checks:

Result:
- Benefit:
- Cost:
- Guardrail status:
- Reproducibility:

Decision: KEEP / REVISE / REJECT / INCONCLUSIVE
Rollout plan:
Rollback trigger:
Rollback procedure:
Follow-up owner:
~~~

### Example Rationale

Do not write: "Increased heap because the service felt slow."

Write: "GC logs and JFR show allocation bursts during import workloads drive frequent young collections; live set is stable and the container has native headroom. Testing higher max heap within the existing budget to cut collection frequency; keep if throughput and p99 improve while peak cgroup memory, old-generation occupancy, and error rates stay within guardrails."

Decision records should also preserve negative results. A refuted hypothesis remains valuable institutional knowledge for future tuning.

## 22. Rollout, Canary, and Configuration Rollback

Runtime settings affect the entire process. Changes to Xmx, collectors, thread models, or JIT options require controlled rollout.

### Pre-Rollout

- Save artifacts, image digests, JDK identities, and command lines.
- Verify the configuration was tested on the exact JDK/OS/architecture.
- Verify container memory/CPU limits and dependency capacities.
- Prepare dashboards and alerts for guardrails.
- Define how to revert to the previous configuration.
- Check whether the change requires a process restart.

### Canary

Start with a small slice of instances or traffic. Wait for readiness, observe representative traffic, and compare against control. Do not ramp traffic if sample size is tiny or critical peak paths have not been exercised.

### Rollback Triggers

Examples:

- p95/p99 breaches SLO over a defined window.
- Error rates or timeouts climb.
- OOM kills, OOMEs, or crash loops occur.
- CPU throttling or GC CPU exceeds budget.
- Queue depth/backlog keeps growing.
- Peak RSS/cgroup memory nears limit.
- Correctness/business invariants fail.
- Startup/readiness misses deadlines.

### Executing Rollback

1. Halt rollout and stop ramping traffic.
2. Disable feature flags if the change is safely flag-reversible.
3. Drain instances per lifecycle policy.
4. Restore saved JVM flags/config/image.
5. Restart instances per rolling policy.
6. Wait for readiness and run smoke/business checks.
7. Confirm metrics return to baseline.
8. Preserve candidate evidence for post-mortem analysis.

### Watch Out for Non-Config-Reversible Changes

Some settings alter data formats, messages, or side effects. Rolling back flags does not undo persisted state. When migrations or behavioral shifts occur, establish separate forward/backward compatibility and data recovery plans.

## 23. Anti-Patterns When Selecting a Runtime

| Anti-Pattern | Consequence | Proper Approach |
|---|---|---|
| Using the same flag set for every service | Goals and workloads differ | Choose profiles from SLOs and evidence |
| Increasing Xmx when RSS is high | Container OOM even as heap pressure drops | Reconcile native memory and cgroups |
| Switching collectors after one pause | May raise CPU/memory without fixing p99 | Inspect pause distributions and request traces |
| Adding threads to raise throughput | Queueing, context switches, downstream overload | Measure scaling across concurrency |
| Disabling JIT/tiered compilation on intuition | Steady-state performance can collapse | Measure startup and compilation evidence |
| Measuring only average latency | Misses tail regressions | Track p95/p99 and error rates |
| Relying on a single benchmark run | Noise gets mistaken for improvement | Multiple runs under identical workloads |
| Running all diagnostics at verbose level nonstop | Overhead, disk, and privacy risks | Pick budgeted recording/logging policies |
| Treating NMT as all native memory | Misses third-party/native mappings | Reconcile OS/cgroup metrics |
| Looking only at heap used | Misses direct, stack, metaspace, and RSS | Track the full memory budget |
| Optimizing a microbenchmark and stopping | Fails to improve service-level metrics | Load test and verify in production |
| Failing to save config snapshots | Results cannot be reproduced | Record command lines and image digests |
| Rolling out fleet-wide immediately | Large blast radius | Canary and rollback guardrails |
| Keeping stale tuning with no remaining reason | Config drift and complexity | Review periodically against evidence |

## 24. Capstone Checklist: From Goals to Runtime Profile

### Defining Goals

- [ ] Latency/throughput/availability SLOs documented.
- [ ] Startup, recovery, and cost objectives defined.
- [ ] Correctness, security, and memory guardrails established.
- [ ] Peak, burst, and failure workloads described.

### Understanding Runtime and Environment

- [ ] JDK vendor/version/build recorded.
- [ ] Current collector, heap flags, and diagnostics inventoried.
- [ ] CPU quotas, cpusets, and memory/PID limits verified.
- [ ] Dependency capacities and connection budgets known.
- [ ] Agents, native libraries, and security configurations audited.

### Measuring Baseline and Finding Bottlenecks

- [ ] Representative request mix, dataset, concurrency, and arrival model used.
- [ ] p50/p95/p99, throughput, and error rates measured.
- [ ] CPU/request, throttling, and queue depths recorded.
- [ ] Heap live set, allocation, and GC evidence captured.
- [ ] RSS/PSS, NMT, direct buffers, and cgroup memory reconciled.
- [ ] JFR/thread/heap dumps captured only as justified by hypotheses.

### Selecting and Verifying Configuration

- [ ] Every change has a hypothesis and falsification criteria.
- [ ] Heap and native memory leave headroom for peaks.
- [ ] Collector aligns with goals and JDK support.
- [ ] Threads/concurrency stay within dependency capacities.
- [ ] JIT/startup strategy fits process lifecycles.
- [ ] Correctness and security tests pass.
- [ ] Candidate measured under identical workload and environment.
- [ ] Gains clear noise without breaching guardrails.

### Deployment and Operations

- [ ] Decision record saved.
- [ ] Canary and stop criteria defined.
- [ ] Rollback config/image prepared and tested.
- [ ] Dashboards/alerts cover technical and business metrics.
- [ ] Deployment record stores image digest, JDK, and command line.
- [ ] Owner and periodic tuning review schedule assigned.

## 25. Capstone Exercises

### Exercise 1: High API p99 Yet Low GC Pauses

An API breaches its p99 SLO. GC pauses are low, while JFR shows heavy time spent waiting on monitors and the database.

**Question:** Would you switch collectors? Formulate a hypothesis and choose the next metrics to capture.

**Hint:** Inspect lock contention, queue wait, pool sizing, and downstream latency.

### Exercise 2: Growing Heap While Container Has No Headroom

Heap live set climbs steadily, RSS approaches the memory limit, and cgroup reports memory pressure.

**Question:** How do you separate heap retention from direct/native growth? Order JMX, NMT, heap dumps, and OS metrics logically.

**Hint:** Heap dumps/GC logs uncover object retention; BufferPoolMXBean/NMT/smaps uncover off-heap regions.

### Exercise 3: Tight CPU Quota and Concurrent GC

A service uses a concurrent collector, yet CPU throttling spikes during peak traffic.

**Question:** Which trade-offs must be measured? When might lowering GC workers or picking a different collector help?

**Hint:** Measure GC CPU, application CPU, pauses, throughput, and throttled time under the same workload.

### Exercise 4: High Batch Throughput Yet OOM Kill

A candidate increases batch size and throughput, yet cgroup peak breaches its limit.

**Question:** How do you choose batch size? Which off-heap memory components must be accounted for?

**Hint:** Evaluate peak memory, live set, direct buffers, thread stacks, native clients, and headroom.

### Exercise 5: Scale-to-Zero and JIT Warm-Up

A service achieves good startup-to-ready time, yet first requests are slow while steady state is fast.

**Question:** How would you measure cold start, first-request latency, and steady state separately? Should JIT be disabled?

**Hint:** Separate startup, warm-up, class initialization, and steady state; evaluate AOT/native image if benefits clearly outweigh costs.

### Exercise 6: Tuning Raises Throughput Yet Hurts p99

Increasing concurrency boosts throughput by 10%, yet p99 doubles and database pool timeouts appear.

**Question:** Did the configuration meet its goal? Propose concurrency bounds, queue limits, and rollback triggers.

**Hint:** Throughput must be evaluated alongside latency, error rates, and dependency capacities.

### Exercise 7: Drafting a Decision Record

Pick a service you know and write a decision record for a hypothetical runtime change.

**Question:** Include goals, baseline, evidence, hypothesis, configuration change, expected cost, guardrails, results, and rollback plan.

**Hint:** Every decision needs metrics and falsifiable criteria.

## 26. Takeaways When Selecting Runtime Configurations

A grounded runtime profile connects five elements:

1. **Service goals:** latency, throughput, availability, startup, recovery, and cost SLOs.
2. **Real workload:** request mix, concurrency, allocation, live set, dependencies, and peak behavior.
3. **Environment constraints:** JDK, CPU quota, memory/PID limits, native budgets, and dependency capacities.
4. **Evidence:** baselines, GC logs, JFR, thread/heap dumps, NMT, OS metrics, and business outcomes.
5. **Reversible decisions:** hypotheses, guardrails, canaries, rollbacks, and decision records.

Start with a simple JDK-supported configuration, measure on a representative workload, and add tuning only with supporting evidence. Evaluate every change across the entire request path and total memory budget; one improved metric is insufficient if correctness, tail latency, CPU, native memory, or resilience degrades. A good runtime configuration meets service goals within verified limits and remains explainable, reproducible, and safe to operate.
