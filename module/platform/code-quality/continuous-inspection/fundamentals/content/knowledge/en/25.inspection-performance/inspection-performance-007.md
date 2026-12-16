# Configuring Memory, CPU, and Concurrency Based on Load

The performance of a continuous code quality inspection system depends on multiple components: CI runners, build tools, compilers, test processes, scanners, artifact repositories, and analysis servers. Allocating too little CPU or RAM slows builds and scanners, increases garbage collection, causes test timeouts, or triggers OOM process kills. Allocating too many concurrent workers and jobs causes tasks to contend for CPU, memory, disk I/O, and network, making total completion time even longer.

Therefore, configuration should not be chosen solely from host core counts or RAM. You must measure actual load, understand container/runner limits, isolate per-process resources, choose appropriate parallelism levels, and tune toward throughput, latency, cost, and stability goals.

In the **Continuous Inspection Fundamentals** module, the goal is for builds, tests, scanners, and quality gates to complete reliably within reasonable time. Memory, CPU, and concurrency settings must reflect repository size, module count, test heaviness, concurrent pipeline volume, and analysis server capacity.

## 1. Viewing the Inspection System as a Resource Chain

A quality inspection run passes through multiple components. Each component consumes resources differently:

| Component | Resources Typically Consumed | Symptoms of Resource Starvation |
|---|---|---|
| Checkout and dependency download | Network, disk, decompression CPU | Slow downloads, high wait time |
| Compile/build | CPU, RAM, disk I/O | Slow compiles, increased GC or swapping |
| Unit/integration tests | CPU, heap/native memory, auxiliary processes and services | Slow tests, timeouts, OOM, or flakiness |
| Coverage instrumentation/reporting | CPU, RAM, disk I/O | Slower tests, prolonged report generation |
| Static analysis scanner | CPU, heap/native memory, disk | Slow scanner, heavy GC, OOM, or incomplete reports |
| Artifact upload/download | Network, disk | Jobs stalled transferring files, artifact timeouts |
| Analysis server/compute engine | CPU, RAM, database, queue | Tasks waiting long, growing backlog |
| CI orchestration | Runner slots, processes, scheduler | Pipelines queuing before starting |

Adding RAM to a scanner will not fix pipelines waiting for a runner. Adding Gradle workers will not help if the analysis server has a long queue. Identify the bottleneck before changing configuration.

### 1.1. Distinguishing Latency, Throughput, and Queue Time

- **Latency:** time for one pipeline or one analysis to finish.
- **Throughput:** number of pipelines/jobs/analyses completed per unit of time.
- **Queue time:** wait time before a runner or server begins processing.
- **Execution time:** active job runtime once resources are allocated.

For example, a PR check takes 18 minutes from push to result: 7 minutes waiting for a runner, 6 minutes building/testing, 3 minutes running the scanner, and 2 minutes waiting on the server. Increasing runner CPU can shorten build time yet will not remove the 7-minute runner queue or 2-minute server wait. Without separating these intervals, teams easily optimize the wrong component.

## 2. Defining Goals Before Allocating Resources

Before tuning CPU/RAM, agree on operational targets:

- Target PR feedback time (e.g., p50/p95 from push to result).
- Peak-hour throughput target.
- Maximum concurrent pipelines to support.
- Acceptable job failure rate from OOM, timeouts, or runner instability.
- Acceptable runner/server resource utilization and cost.
- Backlog processing time on the analysis server.

Do not rely solely on average duration. A few very slow pipelines can keep developers waiting long even when the average looks good. Track median (p50), p90/p95, and timeout rates to observe tail latency.

### 2.1. Classifying Load

Workloads can be grouped into tiers:

| Load Tier | Example | Characteristics to Watch |
|---|---|---|
| Light | Small PR, few modules, fast unit tests | Startup overhead and queue time may exceed execution time |
| Medium | Several modules, standard test suite | Balance CPU, RAM, and worker count |
| Heavy | Monorepo, many modules, integration tests | Peak RAM, disk I/O, auxiliary services, and runtime |
| Burst | Many PRs or merge queue spikes simultaneously | Runner capacity, concurrency limits, and server queue |
| Scheduled/full scan | Whole-project analysis or nightly build | Can use separate workers/runners and schedules distinct from PR checks |

A configuration tuned for small PRs may not suit full scans. You can use different runner classes or resource profiles per workload type.

## 3. CPU: Visible Cores vs. Actually Allocated CPU

A runner may sit on a 32-core host while the container receives a quota equivalent to only 2 CPUs. Build tools and JVMs must be configured for the actual resources the process is allowed to consume, not host hardware specs.

### 3.1. CPU Quota and CPU Limit

In containers, CPU may be bounded by cgroup quotas or orchestration platform CPU limits. A process may see more logical processors than the CPU quota allows over a given period. In that case, raising worker counts can cause threads to contend for CPU and suffer throttling.

Check:

- Number of processors visible to the JVM.
- Actual container CPU quota/limit.
- CPU throttling time or throttled periods if exposed by the platform.
- Per-process/per-job CPU utilization.
- Run queue and CPU wait time.

Do not assume `Runtime.availableProcessors()` accurately reflects quotas in every legacy runtime/container. Verify on your deployed JDK version and environment.

### 3.2. CPU-Bound vs. I/O-Bound

Compilation, static analysis, and certain tests can consume high CPU. Dependency downloads, artifact transfers, and tests waiting on databases/networks can be I/O-bound. Adding workers helps differently depending on load type:

- CPU-bound: more workers than effective CPUs typically increases context switching and contention.
- I/O-bound: running more concurrent tasks than CPUs can help while tasks wait on I/O.
- Memory-bound: adding workers can grow RAM faster than throughput.
- Disk-bound: multiple compilers/tests writing concurrently can saturate filesystem and storage throughput.

Measure per stage to determine whether tasks are CPU-, I/O-, or memory-bound.

## 4. RAM: Heap Is Only Part of Process Memory

A JVM uses multiple memory regions:

- **Java heap:** objects managed by the garbage collector.
- **Metaspace:** class and classloader metadata.
- **Code cache:** native code generated by the JIT compiler.
- **Direct/off-heap buffers:** off-heap buffers commonly used for I/O and libraries.
- **Thread stacks:** each thread has its own stack.
- **Native memory:** JVM internals, JNI, compression, crypto, mmap, and native libraries.

Beyond the JVM scanner or Gradle daemon, a CI job can run other processes: forked test JVMs, compiler daemons, auxiliary databases/containers, and shells. Total container memory usage exceeds the `-Xmx` of any single JVM.

### 4.1. Never Set Heap Equal to the Full Memory Limit

If a container has an 8 GiB memory limit, do not set `-Xmx8g` on one JVM and assume the process will fit. The JVM also needs metaspace, code cache, thread stacks, direct buffers, and native memory; the container may also run other processes. When total memory exceeds the limit, the kernel/container runtime may kill the process even before the heap hits its cap.

Reserve headroom for:

- Native memory and thread stacks.
- The Gradle daemon and forked test JVMs.
- The scanner process if running separately.
- OS/container runtime and monitoring agents.
- Workload variance and peak allocations.

No fixed heap ratio fits every application. Use peak RSS/container memory, heap occupancy, GC logs, and concurrent process counts to select limits.

### 4.2. Both Too-Small and Too-Large Heaps Can Cause Slowdowns

Too small a heap triggers frequent GC, longer pauses, or `OutOfMemoryError`. Too large a heap forces GC to manage huge regions, lengthening some collection cycles and hoarding memory needed by other jobs. Aim for enough heap for the workload with stable GC and native headroom.

### 4.3. JVM OOM vs. Container OOM Differ

- `java.lang.OutOfMemoryError: Java heap space`: heap insufficient for allocations.
- `OutOfMemoryError: Metaspace`: class metadata exhausted or classloaders retaining too many classes.
- `unable to create native thread`: unable to spawn threads due to process/native memory limits or OS resource limits.
- Container/pod OOMKilled: total container memory exceeded the limit, potentially without any Java stack trace.

Investigation requires inspecting JVM logs, process exit codes, container events, and peak memory. Increasing `-Xmx` only helps when heap is genuinely the bottleneck and container headroom exists.

## 5. Configuring the JVM for Scanners and Build Tools

JVM options should target the right process. The scanner, Gradle daemon, and test JVMs may be separate processes with distinct heap limits.

### 5.1. Heap for the Scanner

Some JVM scanners allow setting heap via environment variables or JVM options per version-specific documentation. Example syntax:

```text
-Xms512m -Xmx2g
```

This is a syntax illustration, not a default recommendation. Appropriate values depend on source size, module count, rule count, analyzer version, scanner implementation, and runner memory limits.

If the scanner runs inside the Gradle process or is spawned uniquely by a plugin, verify which JVM receives the options. Setting `JAVA_TOOL_OPTIONS` can affect every child JVM and accidentally apply the same heap limit to each process, pushing total memory past the container limit.

### 5.2. Gradle Daemon

The Gradle daemon runs in its own JVM. It can be configured via `org.gradle.jvmargs` in `gradle.properties`, for example:

```properties
org.gradle.jvmargs=-Xmx2g -XX:MaxMetaspaceSize=768m -Dfile.encoding=UTF-8
```

These values are illustrative only. Tune them based on module count, plugins, project setup, and runner memory. Changing Gradle's heap does not automatically alter the heap of forked test JVMs or standalone scanner processes.

### 5.3. Forked Test JVMs

Gradle test tasks can execute tests in one or more forked JVMs. Each fork has its own heap and native memory. Example:

```groovy
tasks.withType(Test).configureEach {
    maxHeapSize = '1g'
    maxParallelForks = 2
}
```

If 4 test tasks run concurrently, each spawning 2 forks with a 1 GiB max heap, potential test-process heap limits alone can reach 8 GiB, excluding the Gradle daemon, scanner, and native memory. This is why concurrency must be calculated runner-wide, not just per task.

### 5.4. Inspect Actual Processes

Never assume all JVMs share the same flags. Capture the process tree, command lines (with secrets stripped), heap flags, RSS, and thread counts. When needed, use appropriate JVM diagnostics such as GC logs, Native Memory Tracking, or `jcmd` in authorized environments.

## 6. Tuning Concurrent Gradle Tasks

Gradle can run multiple tasks in parallel or execute multiple worker actions. Concurrency affects throughput as well as CPU/RAM consumption.

### 6.1. `org.gradle.workers.max`

`org.gradle.workers.max` caps the number of worker processes/actions Gradle uses for Worker API–enabled tasks. It is not a global cap across every thread or every process in CI.

Example:

```properties
org.gradle.workers.max=2
```

This illustrates a config for a small runner. On runners with more CPU/RAM, scale up gradually after measuring. Never set this higher than actual capacity without checking memory and CPU throttling.

### 6.2. `--parallel`

Gradle can execute tasks across independent projects concurrently when `--parallel` or equivalent configuration is enabled. This helps multi-project builds yet can activate many compiler/test/report tasks simultaneously.

```bash
./gradlew build --parallel --max-workers=4
```

This illustrative command caps maximum workers and enables parallel project execution. Verify plugins/tasks are concurrency-safe and do not share mutable outputs outside Gradle declarations.

### 6.3. Do Not Increase Workers Just Because CPU Looks Low

Low CPU utilization may result from waiting on network, locks, databases, filesystems, or a sequential task. Adding workers when I/O-bound may help, yet if RAM is near its limit, extra workers increase OOM risk. Before scaling up, examine the task timeline, CPU, memory, and disk/network wait.

### 6.4. Parallel Test Forks

`maxParallelForks` can shorten test suites, yet each fork is a distinct JVM process. Tests can contend for databases, ports, filesystems, or shared data, causing flaky tests. Increase forks only when test isolation and backing resources support it.

## 7. Concurrency at the CI Runner Level

Even if a single pipeline is well-tuned, multiple pipelines sharing a runner can exceed total capacity.

### 7.1. Aggregate Concurrency Matters More Than Individual Concurrency

Suppose a runner has 8 CPUs and 16 GiB RAM. If each job can consume 4 CPUs and 6 GiB RAM, running 4 jobs concurrently could demand 16 CPUs and 24 GiB RAM. The runner will CPU-throttle, swap, or OOM depending on configuration.

A rough estimate for safe concurrent job limits:

\[
N_{safe} \leq \min\left(\frac{CPU_{available}}{CPU_{job}},\frac{RAM_{available}}{RAM_{job}}\right)
\]

Here, values must reflect actual/reserved usage rather than just max heap or CPU requests. The formula is a starting point; factor in system overhead, peak variance, I/O, and non-job processes.

For example, if 6 CPUs and 12 GiB are reserved for job workloads and a job peaks at 2 CPUs and 4 GiB, an initial estimate is 3 concurrent jobs. If jobs exhibit wide peak memory variance, start lower and inspect p95/peak before raising the cap.

### 7.2. Runner Slots and Queuing

Runner concurrency limits control how many jobs run simultaneously. Too low a limit increases queue time; too high slows every job via contention and increases failure rates. Pick a balance based on end-to-end completion time and cost.

### 7.3. Segregate Runners by Load Type

You can maintain separate pools:

- Small runners for linting or very light PRs.
- Standard runners for everyday builds/tests.
- Memory-optimized runners for monorepos or heavy scanners.
- Runners dedicated to integration tests with auxiliary services.
- Dedicated runners for nightly/full analysis.

Pool segregation keeps heavy workloads from starving slots for small PR checks. However, avoid creating too many runner classes that increase operational overhead and config complexity.

## 8. Concurrency on the Analysis Server Side

Local scanning is only part of the flow. Many platforms accept analysis reports and enqueue them in a compute engine/server queue. If pipelines submit analyses faster than server capacity, queues grow even when runners finish rapidly.

Monitor:

- Time from submit to task start.
- Compute engine processing time per task.
- Queue depth and age of the oldest waiting task.
- Server worker CPU/RAM.
- Database latency, connection pool, and disk I/O.
- Task failure/retry rate.

### 8.1. Distinguish Scanner Time from Server Processing Time

A job might spend 4 minutes scanning and uploading, then wait 6 minutes on the server to compute measures and gates. Measuring only total job time leaves the team unsure whether to scale runners or server capacity.

Log milestone timestamps: scanner start, upload accepted, server task start, task complete, and gate published.

### 8.2. Cap Concurrent Analysis Submissions

If server capacity is limited, throttle scanner jobs or serialize/queue per project to absorb bursts. Do not cut concurrency so low that every PR waits sequentially if server capacity remains; tune based on observed queue latency and throughput.

### 8.3. Do Not Fix Server Backlogs by Raising Runner Heap

If the scanner uploads quickly yet server tasks wait long, raising runner RAM will do virtually nothing for gate latency. Examine compute engine workers, database, server capacity, or scheduling policies instead.

## 9. Runner Sizing Example for a Java Workload

Suppose a runner is capped at 8 vCPUs and 16 GiB RAM. A typical Java job measures:

| Process/Group | Approx. Peak CPU | Approx. Peak Memory |
|---|---:|---:|
| Gradle daemon/compile | 2 CPU | 2.5 GiB |
| Two test JVMs | 2 CPU | 3 GiB total |
| Scanner process | 1 CPU | 2 GiB |
| Runner agent, OS, and tools | 0.5 CPU | 1.5 GiB |
| Observed combined peak | 5.5 CPU | 9 GiB |

These numbers are illustrative, not universal baselines for all Java builds. Measure actual concurrent peaks because processes may not peak simultaneously. If the runner allows 2 concurrent jobs, stacked peaks could require roughly 11 CPUs and 18 GiB, exceeding 8 vCPU/16 GiB capacity. You can drop runner concurrency to 1, trim test forks/Gradle workers, or route scanners/full scans to another pool.

### 9.1. Data-Driven Tuning

After running a representative workload:

1. Record per-process and per-container CPU/memory.
2. Check whether peaks overlap across compile, test, and scanner phases.
3. Measure task durations and queue times.
4. Change one variable at a time, e.g., workers from 2 to 3 or concurrency from 1 to 2.
5. Compare p50/p95, peak memory, throttling, OOMs, and flaky rates.
6. Keep the new setting if throughput or latency improves while stability holds.

## 10. Container and Kubernetes Configuration

If CI runners or analysis services run in containers/Kubernetes, distinguish requests from limits.

- **CPU request:** CPU used by the scheduler for pod placement and reserved capacity accounting.
- **CPU limit:** maximum CPU the container may consume per runtime enforcement.
- **Memory request:** memory used by the scheduler for pod placement.
- **Memory limit:** memory ceiling; exceeding it can trigger container OOMKilled.

Illustrative manifest example:

```yaml
resources:
  requests:
    cpu: "2"
    memory: "6Gi"
  limits:
    cpu: "4"
    memory: "8Gi"
```

This is a Kubernetes configuration example, not a universal recommendation. Setting JVM heap near 8 GiB inside an 8 GiB container limit allows native memory and process overhead to push the pod into OOMKilled. Set heap below the limit and verify with container metrics.

### 10.1. CPU Throttling

Containers with low CPU limits can be throttled even when the host node has idle CPU, depending on quotas and the scheduler. Track throttled time/periods to see whether jobs are slowed by CPU limits or node-wide capacity shortages.

### 10.2. Memory Limits and OOMKilled

When a container exceeds its memory limit, the kernel may kill processes immediately. The JVM may not have time to write a heap dump or stack trace. Collect pod events, container exit reasons, peak working set, and memory metrics. Enable heap dumps only when sufficient disk exists and sensitive data is protected.

### 10.3. Requests/Limits Affect Scheduling

Too low a request lets the scheduler pack too many pods onto one node; too high a request hinders pod placement and lengthens queues. Too low a limit causes throttling/OOM; too high a limit lets one workload starve shared resources. Size based on peaks and your cluster's acceptable overcommit ratio.

## 11. Monitoring and Measuring Before Optimizing

An inspection performance dashboard should combine timing, resource utilization, and result quality.

| Metric | Question to Answer |
|---|---|
| Queue time p50/p95 | How long do jobs wait for runners or the analysis server? |
| Build/test/scanner duration | Which stage takes the largest share of time? |
| CPU utilization/throttling | Are jobs starved of CPU or hitting limits? |
| RSS/container memory peak | What is the actual total memory footprint? |
| JVM heap occupancy | Is heap near saturation or fluctuating sharply? |
| GC count/pause/time | Does GC consume a large fraction of runtime? |
| Thread/process count | Are too many workers/forks being spawned? |
| Disk I/O and free space | Are compiles/reports/caches bottlenecked by disk? |
| Network throughput/retries | Are dependency/artifact/server transfers slow? |
| OOM/timeout/flaky rate | Is configuration hurting stability? |
| Analysis server queue depth | Is the server keeping up with submitted reports? |
| Cost per successful analysis | How many resources does each valid analysis result cost? |

### 11.1. Track Percentiles

Averages can mask a group of very slow jobs. Track p50, p90/p95, and max for duration, queue, and memory. Group by project/module, pipeline type, and change size for fair comparisons.

### 11.2. Correlate by Run ID

Tag every metric with pipeline/run ID, commit SHA, runner type, and task ID. This lets you align scanner logs, Gradle task timelines, container metrics, and server processing records.

### 11.3. Collect Diagnostics Without Exposing Sensitive Data

Command lines and environment logs can contain tokens or credentials. When enabling debug logging, heap dumps, or process inspection, scrub secrets and protect diagnostic artifacts under retention policies.

## 12. Process for Tuning CPU, RAM, and Concurrency

Execute tuning in controlled iterations:

1. **Establish a baseline:** measure a representative workload and record p50/p95, CPU, memory, queue, GC, and failure rates.
2. **Identify the bottleneck:** CPU-bound, memory-bound, I/O-bound, runner queue, or server queue.
3. **Pick one variable:** heap size, Gradle workers, test forks, runner concurrency, or server capacity.
4. **Run a controlled test:** execute on the same workload group and comparable conditions.
5. **Compare results:** latency, throughput, peak memory, throttling, OOMs, and cost.
6. **Set safety bounds:** retain headroom and concurrency caps to prevent bursts from exceeding capacity.
7. **Roll out gradually:** apply to one runner pool/project first, monitor, then expand.
8. **Document config and rationale:** record version, owner, change date, and rollback criteria.

Never change heap, worker count, runner concurrency, and server workers all at once. If outcomes shift, it becomes hard to tell which variable caused the gain or regression.

## 13. Symptom-Based Tuning Patterns

| Symptom | Likely Investigation Area | Tuning Direction |
|---|---|---|
| CPU near 100%, spare memory, CPU-bound build | CPU shortage or parallelizable tasks | Step up CPU quota/runner size or workers incrementally |
| Low CPU, job waiting on network | Slow dependency/artifact server or egress | Inspect mirrors, caches, and network latency |
| Low CPU, high disk wait | Storage throughput or workspace contention | Use faster disks, cut concurrent writes, review caching |
| Heap near full and frequent GC | Insufficient heap or object retention | Analyze GC logs, increase heap if container headroom exists, check for leaks |
| Container OOMKilled yet heap not full | Native memory, forked JVMs, or other processes | Lower total concurrency/forks, inspect RSS and native memory |
| `unable to create native thread` | Too many threads/processes or OS limits | Reduce workers/forks, check process/thread limits and memory |
| Fast pipeline yet long queue | Runner slot shortage or traffic bursts | Increase capacity safely or adjust scheduling |
| Fast scanner upload yet slow gate | Analysis server queue/compute engine | Inspect server queue, database, and worker capacity |
| Adding workers reduces total throughput | Contention, memory pressure, or I/O bottleneck | Lower concurrency and re-measure |
| Integration tests flaky when increasing forks | Shared state, ports, databases, or resource contention | Improve isolation, cap forks, and scale auxiliary services |

## 14. Common Mistakes

| Mistake | Consequence | Proper Approach |
|---|---|---|
| Setting `-Xmx` equal to memory limit | Container OOM due to native/process overhead | Leave headroom and measure RSS/heap separately |
| Maximizing worker counts | CPU/RAM contention, GC, and total duration increase | Scale up gradually based on bottleneck and capacity |
| Checking only host core counts | Container receives lower effective CPU quota | Measure CPU quota/throttling and processor visibility |
| Optimizing only the scanner | Build/test or queue remains the bottleneck | Measure the full pipeline and server tasks |
| Applying identical heap to all child JVMs | Total memory exceeds container limit | Configure Gradle, scanner, and test JVMs separately |
| Spawning too many test forks | OOM, database contention, and flaky tests | Balance forks against CPU/RAM and isolation |
| Treating `org.gradle.workers.max` as global cap | Ignores scanner/test/container processes | Track process tree and runner concurrency |
| Raising runner concurrency without peak math | Multiple jobs OOM or crawl simultaneously | Sum CPU/RAM peaks and reserve headroom |
| Relying solely on average duration | Hides tail latency and queue bursts | Track p50/p95 and segment workloads |
| Ignoring server-side queues | Adding runners does not improve gate latency | Measure scanner submit and server processing separately |
| Changing multiple parameters together | Cannot isolate cause of gains or regressions | Test one variable at a time and record outcomes |

## 15. Inspection Performance Configuration Checklist

- [ ] Latency, throughput, and concurrent pipeline targets are defined.
- [ ] Queue time, build/test time, scanner time, and server processing time are separated.
- [ ] Effective CPU quotas/limits received by runners are verified.
- [ ] CPU utilization, throttling, and I/O wait are measured.
- [ ] Peak RSS/container memory and heap occupancy are measured.
- [ ] Heap leaves headroom for metaspace, native memory, stacks, and other processes.
- [ ] Gradle daemon, scanner JVM, and forked test JVMs are configured per process.
- [ ] `org.gradle.workers.max`, project parallelism, and test forks are tuned to load.
- [ ] Total runner concurrency stays within reserved capacity.
- [ ] Runner pools match PR, integration test, and full scan needs.
- [ ] Analysis server queues and compute capacity are monitored independently.
- [ ] Container requests/limits align with peaks and scheduling policies.
- [ ] Alerts exist for OOM, timeouts, GC pressure, queue backlogs, and throttling.
- [ ] Changes are tested on representative workloads with rollback criteria.
- [ ] Logs/heap dumps/manifests do not expose secrets or sensitive data.

## 16. Key Terms to Remember

| Term | Meaning |
|---|---|
| Latency | Time to complete a single check or pipeline run |
| Throughput | Number of jobs completed per unit of time |
| Queue time | Wait time before work begins executing |
| CPU quota/throttling | Cap and state where a process is restricted on CPU time |
| Heap | JVM memory area used for objects |
| Metaspace | Native memory area storing class metadata |
| Native memory | Process memory outside the Java heap |
| RSS | Resident memory footprint of a process in RAM |
| GC pause | Stoppage caused by garbage collection |
| Worker | Execution unit running tasks/actions in parallel |
| Forked test JVM | Separate JVM spawned to run a test task |
| Concurrency | Number of tasks executing simultaneously |
| Backpressure | Mechanism throttling intake when downstream systems fall behind |
| OOMKilled | Process/container killed by OS for exceeding memory limit |
| p95 | Value below which 95% of observations fall |

CPU, RAM, and concurrency configurations must be grounded in measured workloads. Separate the resources of Gradle, test JVMs, scanners, runners, and analysis servers; set heap below container limits to leave room for native memory and process overhead; tune workers/forks to CPU, RAM, and workload class; and cap total concurrent pipelines. Track p50/p95, queue time, GC, throttling, peak memory, and error rates to verify whether changes truly improve throughput and latency or merely shift the bottleneck elsewhere. A sound configuration completes analyses reliably, delivers timely feedback, and consumes resources predictably.
