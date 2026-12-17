# Bias from GC, JIT, OS Noise, and Shared Load

A JVM benchmark can yield different results even when code and inputs remain unchanged. Causes can stem from garbage collector (GC) state, JIT optimization level, OS scheduling, CPU frequency, container limits, or other workloads sharing the machine. Without observing and controlling these factors, you can mistakenly conclude a code change is faster when the run merely happened under more favorable machine conditions.

This lesson explains common sources of bias when measuring Java performance, how to spot their footprints, and a process for designing repeatable measurements. The focus is isolating the variable under comparison from runtime and environmental state, gathering enough evidence to explain results, and reporting variability rather than just a single best number.

## 1. What is the benchmark measuring?

Before running, define the quantity to estimate (the estimand). Examples:

- Throughput: requests or operations completed per unit of time.
- Latency: time from sending a request to completion.
- CPU cost: CPU time or CPU cycles per operation.
- Allocation: bytes allocated per operation or per request.
- GC cost: time/count/pauses of GC during a workload interval.
- Startup: time from process creation until the service is ready.
- Memory footprint: heap live set, committed heap, RSS/PSS, or peak memory.

These quantities are related, yet not interchangeable. Higher throughput does not guarantee lower p99 latency; lower heap used does not guarantee lower RSS; lower CPU time does not necessarily cut wall-clock latency if the bottleneck is I/O or scheduling.

A meaningful measurement must specify:

1. **Unit of observation:** a method, a request, a process, or an entire service.
2. **Measurement interval:** cold start, warm-up, steady state, or a short burst.
3. **Load:** concurrency, arrival rate, input mix, and duration.
4. **Environment:** JDK, collector, flags, CPU, OS, container limits, and other processes.
5. **Comparison:** baseline vs. candidate, or before/after a specific change.

## 2. Model of bias sources

Measurement results can be influenced by multiple layers simultaneously:

```mermaid
flowchart TD
    A[Code + input + workload] --> B[JVM runtime state]
    B --> C[GC: allocation, pauses, concurrent work]
    B --> D[JIT: profiling, compilation, deoptimization]
    A --> E[Application state: cache, pools, queues]
    C --> F[Observed latency / throughput / CPU / memory]
    D --> F
    E --> F
    G[OS and hardware state] --> F
    H[Shared load / noisy neighbors] --> G
    H --> B
    I[Load generator and measurement tool] --> F
```

A slow run may stem from slow code, or from a GC pause hitting at the wrong moment, JIT not yet compiling a hot method, CPU throttling, or a load generator failing to emit requests at the target pace. Look for evidence at the right layer rather than staring at total duration alone.

## 3. Garbage collector bias

### 3.1 Heap state prior to measurement

GC behavior depends on allocation history, object lifetimes, live set, and heap region states. Two runs of identical code can start with different heap states:

- A freshly warmed process holds many live cached objects.
- One run starts right after a Full GC, while another starts with Old generation nearly full.
- One measurement lands right before a Young GC, another right after a Young GC.
- Humongous regions or survivor occupancy differ.
- Concurrent marking/mixed collections run in the background during one run.

Therefore, recording `heap used` only at the start is insufficient. Observe trends across multiple GC cycles and establish the post-collection live set.

### 3.2 GC pauses distort latency

Stop-the-world pauses halt application threads from making progress. If a pause lands inside the measurement window, latency for some requests can spike sharply. A short benchmark may accidentally:

- Hit zero pauses and report overly optimistic results.
- Hit one long pause and report overly pessimistic results.
- Measure only a single paused request, rendering percentiles statistically meaningless.

For services, measure long enough to span representative GC cycles and record pause distributions. Do not filter out every request hit by a GC pause if the goal is production latency: GC is part of real runtime behavior. However, when measuring pure kernel/method throughput, intervals with pauses can be analyzed separately to understand their cost.

### 3.3 Concurrent GC work consumes CPU too

Not all GC work is stop-the-world pauses. Concurrent marking, refinement, or relocation-related work (depending on collector) can run alongside application threads and compete for CPU/memory bandwidth. A benchmark can run slower even without long pauses.

Cross-check:

- GC logs and GC CPU time.
- Application CPU utilization and process CPU time.
- GC worker activity.
- Allocation rate and live set.
- OS run queues, CPU throttling, and memory bandwidth where tools support them.

If GC threads consume extra CPU, the application gets less CPU. Do not attribute all throughput differences to application code paths.

### 3.4 Allocation rate and object lifetime

One code version may allocate more temporary objects, filling Eden quickly and triggering frequent Young GCs. Another allocates less yet retains objects longer, growing the live set/Old occupancy. Two versions may show identical throughput over a short window yet diverge over longer runs.

Measure simultaneously:

- Bytes allocated/operation or bytes/request.
- Allocation rate over time.
- Young/Old collection frequency and pauses.
- Heap occupancy before/after collections.
- Live set, promotion, and humongous regions if using G1.

A high GC count is not automatically a bug; correlate it with allocation churn, pauses, GC CPU, and SLOs.

### 3.5 Full GC and rare states

Full GC is typically rarer than Young GC, yet can trigger massive latency spikes. A few-second benchmark can miss it entirely. For long-running workloads, run long enough or design targeted stress tests near heap limits, cache growth, and promotion scenarios.

Never intentionally force a Full GC between every iteration to "reset" a benchmark: that creates an unrepresentative state and alters profile/runtime behavior. If you need to measure a cold process, launch a fresh process; if measuring steady state, let the runtime go through natural cycles and record GC events.

### 3.6 Enabling GC logging

On JDKs supporting Unified Logging:

```bash
java \
  -Xms2g -Xmx2g \
  -XX:+UseG1GC \
  -Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar benchmark-service.jar
```

These flags are merely an example for G1/HotSpot. Select the collector and logging appropriate to the runtime under investigation; do not copy `UseG1GC` into a benchmark meant to test another collector. Record timestamps, heap sizing, and collector in reports.

When analyzing logs, examine event sequences rather than single lines:

- GC frequency and pause durations.
- Heap before/after collection.
- Eden/Survivor/Old or region occupancy.
- Concurrent marking/mixed cycles.
- Full GC, evacuation failures, or humongous allocations if present.
- Safepoint times and non-GC safepoint operations.

## 4. JIT and runtime warm-up bias

### 4.1 Same bytecode, different machine code

HotSpot can start in the interpreter, then compile methods through tiers once hot enough. The compiler uses runtime profiles to optimize for data types, branches, call sites, and loop behavior. Consequently, results depend on whether the benchmark warmed up sufficiently.

Two runs can differ because:

- A method was not yet compiled in one run.
- One run reached C1 while another reached C2 or another compiler tier.
- The compilation queue was busy with other methods.
- Class loading/initialization occurred inside the measurement window.
- Profiles had not stabilized or workload shifts invalidated speculative assumptions.
- Deoptimization or recompilation occurred in one run.

### 4.2 Warm-up is not an arbitrary duration

Running a "10-second warm-up" does not guarantee every workload has reached steady state. A service may need many requests to load classes, populate caches, complete JIT compilation, and stabilize connection pools. A microbenchmark may need varying iteration counts depending on methods and JVM.

Verify warm-up with evidence:

- Throughput/latency across iterations has stabilized within reasonable bounds.
- Compilation activity for hot methods has subsided or reached expected state.
- Allocation/GC behavior no longer fluctuates wildly from initialization.
- Caches/pools have reached the state corresponding to the measurement goal.

Never cut warm-up short by a fixed clock time if data shows the runtime is still unstable.

### 4.3 Deoptimization and profile pollution

JIT can optimize based on speculative assumptions. If the warm-up workload differs from the primary measurement workload, profiles can produce unrepresentative machine code. For instance, warming up with only one implementation of an interface while mixing multiple implementations during measurement can force JIT to deoptimize/recompile or emit less-optimized code.

Warm-up should use the same data type distribution, input sizes, and call patterns as measurement. If production workloads are diverse, benchmarking a single simple input creates an overly narrow profile.

### 4.4 Class loading and class initialization

The first call to a code path can load classes, verify/link classes, run static initializers, or bootstrap framework components. These costs can land in first-request latency and disappear in steady state.

Decide clearly what you want to measure:

- Whole-process cold start.
- First request of a new process.
- First call to a method/class.
- Steady-state execution after warm-up.

Do not blend these objectives into a single number.

### 4.5 Code cache and compilation pressure

The JIT compiler stores generated machine code in the code cache. Workloads with many generated classes, proxies, or hot methods create varying compilation pressure. A full code cache or long compiler queue can alter behavior.

When suspected, collect compiler logs/JFR compilation events and code cache diagnostics for your JDK. Never use a heap histogram to conclude the code cache is full; the code cache is not the Java heap.

### 4.6 Separating cold and warm measurements

| Goal | Suitable measurement method |
|---|---|
| Cold start | Fresh process per run; measured from launch to readiness. |
| First request | Fresh process, send one defined request and measure separately. |
| Warm steady state | Representative warm-up, then measure across multiple iterations/windows. |
| Compilation cost | Collect compilation events/CPU and track compile time. |
| Deoptimization behavior | Use workloads that deliberately shift profiles and observe runtime events. |

## 5. OS and hardware noise

### 5.1 CPU scheduler and run queue

The OS scheduler decides which threads run on CPUs. If other processes compete for CPU, benchmark threads may wait even when code is unchanged. A process showing high CPU utilization is not necessarily running uninterrupted on cores: it can be preempted, throttled, or waiting on locks/I/O.

Observe:

- Process CPU time and wall-clock time.
- Per-thread CPU time when needed.
- Run queue/load average.
- Context switches and involuntary context switches.
- Per-core CPU utilization.
- CPU steal time in VMs/cloud if available.

Common Linux tools include `pidstat`, `mpstat`, `vmstat`, `sar`, and `perf stat`. Exact options/output vary by distro and version; archive commands and tool versions.

### 5.2 CPU frequency, turbo, and power management

CPU frequency can vary with load, temperature, power policy, and active core count. A short run under high turbo boost can be faster than a longer run after temperatures climb. Laptops can also switch power modes on AC vs. battery.

To reduce noise:

- Keep power mode and power source consistent.
- Record CPU model, core count, and frequency policy.
- Avoid comparing a cold-machine run against a run after the CPU has warmed up.
- Measure long enough to catch thermal throttling on sustained workloads.
- Do not force frequencies or disable thermal protections on shared/production environments just to make benchmarks look cleaner.

### 5.3 Thermal throttling

When CPUs/GPUs or systems hit thermal thresholds, firmware/OS can lower frequencies or cap power. The result is usually throughput drifting downward over time, even while heap/GC/JIT behavior looks similar.

If performance degrades over time, correlate temperature, frequency, and power metrics with throughput. Do not mistake thermal throttling for a JIT regression or memory leak.

### 5.4 SMT and core placement

Simultaneous multithreading (SMT/Hyper-Threading) lets multiple logical CPUs share physical core resources. Two benchmarks running on sibling logical CPUs can contend for execution units/caches. CPU affinity can control placement in some measurements, though pinning threads does not guarantee idle cores or fixed frequencies.

State physical core count, logical CPU count, SMT state, and affinity/cpuset if used. Never compare two machines based solely on logical CPU counts.

### 5.5 NUMA and memory locality

On NUMA hosts, memory access latency depends on which node holds the memory and which CPU runs the thread. Threads can be scheduled on a different node from where memory was allocated, increasing remote memory accesses. GC workers, application threads, and load generators can also create varying locality patterns.

If benchmarks are sensitive to memory bandwidth/latency, record NUMA topology, cpuset/memory policies, and placement. Tools such as `numactl`, `numastat`, or OS performance counters can assist analysis. Do not change pinning/NUMA policies between baseline and candidate.

### 5.6 Page faults, swapping, and memory pressure

Page faults arise when a process touches non-resident memory or file-backed mappings are paged in. Major faults can trigger I/O; swap activity drives latency sharply higher. Native Image/JVM startup, class loading, and file mappings are also affected by the page cache.

Collect `vmstat`, `sar`, `/proc/<pid>/stat`, memory pressure metrics, or equivalent tools. Record swap-in/out, major faults, and memory reclaim. A benchmark experiencing swapping cannot be compared directly to a non-swapping run.

### 5.7 Filesystem and page cache

The first run may read classes/JARs/configs from storage; subsequent runs find files already in the page cache. This creates discrepancies in startup or first-request timings. If measuring cold start, define "cold" precisely and control caches in a safe environment; never drop page caches on shared or production hosts.

If measuring steady state, warm files/caches consistently according to protocol. Record cache state and storage type.

### 5.8 Network and storage latency

End-to-end benchmarks can be dominated by DNS, TLS handshakes, network congestion, retransmissions, remote databases, disk queues, or storage burst credits. When latency rises without JVM CPU rising, inspect the I/O path rather than tuning GC/JIT alone.

Measure both application spans/timings and host/network/storage metrics. If the goal is benchmarking JVM computation, isolate external dependencies or use controlled mocks/fixtures; if the goal is the real service, keep dependencies and measure them as part of the workload.

## 6. Container, VM, and shared-load noise

### 6.1 CPU quota and throttling in cgroups

A container can see many logical CPUs yet be capped by a CPU quota. For example, a container sees 8 CPUs while its quota corresponds to 2 cores; once quota within a period is exhausted, tasks can be throttled until the next period.

In cgroup v2, inspect:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
```

Paths may reside in a child cgroup. `cpu.stat` can expose usage and throttling counters like `nr_throttled`/`throttled_usec` depending on kernel. In cgroup v1, file names and layouts differ.

CPU throttling increases wall-clock latency even when process CPU time does not grow proportionally. Record quota, period, cpuset, and throttling deltas for every run.

### 6.2 Memory limits and reclaim

Container memory limits can trigger kernel reclaim, throttling, or OOM kills. The JVM may pick heap ergonomics from container awareness, yet you must verify `-Xmx`, `MaxRAMPercentage`, NMT/native memory, and actual cgroup limits.

Increasing `-Xmx` without changing the container limit can push native memory/sidecars into OOM. Benchmarks must hold memory limits and sidecar/resource reservations equivalent.

### 6.3 Noisy neighbors

On shared hosts or cloud VMs, other workloads can compete for:

- CPU time and cache capacity.
- Memory bandwidth and LLC cache.
- Memory capacity/page cache.
- Disk IOPS/throughput.
- Network bandwidth and packet processing.
- Interrupt handling and kernel resources.

Noisy neighbors can introduce variance even when overall CPU utilization looks modest. For instance, a memory-intensive neighbor can cut throughput of a CPU-bound benchmark by competing for memory bandwidth/caches.

### 6.4 Virtual machine steal time

A VM guest can be denied CPU by the hypervisor even when the guest considers threads runnable. Steal time or hypervisor scheduling delays inflate wall-clock time. When benchmarking on cloud VMs, record instance type, vCPU count, CPU credit/burst model, host contention metrics if provided, and time of measurement.

### 6.5 Sidecars and background agents

In Kubernetes, sidecar proxies, log collectors, security agents, metrics exporters, and daemonsets consume CPU/memory/I/O. When comparing two deployments, keep sidecar counts and configurations identical. If benchmarking on developer machines, antivirus/indexers/backup/sync processes can also introduce noise.

## 7. Load generators can also skew results

### 7.1 Generator as a bottleneck

If the load generator runs out of CPU, network sockets, or threads, it fails to emit the configured request rate. The server may look faster simply because it receives less actual load. Monitor generator CPU, memory, network, achieved request rate, and queue depth.

Ideally place the generator on a separate machine or dedicated CPU allocation. If sharing a host for convenience, verify the generator does not contend for resources with the measured JVM.

### 7.2 Closed-loop vs. open-loop load

A closed-loop generator sends a new request after the previous one completes. When the server slows down, the generator automatically lowers the arrival rate; the system can mask overload by failing to keep driving load at the intended rate.

An open-loop generator dispatches requests on a defined schedule/arrival rate regardless of whether prior responses finished. This suits measuring latency under fixed offered load, though queueing and outstanding request limits must be controlled so the generator does not exhaust resources.

Choose the model based on the question:

| Model | Suitable when | Interpretation risk |
|---|---|---|
| Closed-loop | Measuring throughput/latency at fixed concurrency. | When server slows, offered load drops; can hide saturation. |
| Open-loop | Measuring response latency at fixed arrival rate. | Queues can grow unbounded if offered load exceeds capacity; track dropped/queued requests. |

### 7.3 Coordinated omission

Coordinated omission occurs when a load generator fails to record intervals during which it should have dispatched requests while waiting on an earlier slow response. Latency histograms can omit long delays caused by server stalls, making tail latency appear artificially better than reality.

Use generators capable of independent arrival scheduling and suitable histograms/correction. Report offered load, achieved load, queued/dropped requests, and how percentiles were calculated. Never report latency solely for completed requests if requests were dropped or queues grew without noting it.

### 7.4 Connection reuse, TLS, and DNS

A benchmark using keep-alive connections and warmed connection pools behaves very differently from a workload opening a new TLS connection per request. DNS caching, TLS session resumption, connection pool warm-up, and server-side connection limits all affect latency.

State explicitly whether the test measures:

- Connection reuse or connection-per-request.
- Whether TLS handshakes fall inside the measurement window.
- Whether DNS lookups are cached.
- Whether pools are pre-warmed or initialized during measurement.
- HTTP/1.1, HTTP/2, or another protocol.

## 8. Designing repeatable measurements

### 8.1 Write the hypothesis first

Example: "Change X reduces per-request allocation by at least 15% without increasing p99 latency by more than 3% at concurrency 64."

A solid hypothesis specifies:

- The change under test.
- Primary metric and units.
- Workload/concurrency.
- Minimum meaningful improvement.
- Guardrails such as p99, error rate, CPU, or memory.

This prevents picking favorable metrics after seeing the results.

### 8.2 Keep controlled variables stable

Hold consistent:

- JDK vendor/version/build and JVM flags.
- Collector, heap size, and container limits.
- CPU architecture, core allocation, affinity/cpuset, and power policy.
- Input data, payload distribution, request mix, and concurrency.
- Dependency versions, database state, network path, and storage.
- Logging/metrics/profiling settings.
- Warm-up duration/criteria and measurement duration.

If any variable must change, document it and do not attribute the entire delta to the code change.

### 8.3 Use independent forked processes

For JVM microbenchmarks, multiple iterations in the same process can share JIT profiles, heap state, code caches, and static state. Frameworks like JMH support forking fresh JVMs to reduce cross-contamination across cases.

Independent forks do not erase all environmental variables: OS caches, CPU temperatures, host contention, and shared dependencies can still persist. Thus, multiple forks and controlled run ordering remain necessary.

### 8.4 Warm-up and measurement iterations

Warm-up brings the runtime/application to the target state. Measurement iterations gather post-warm-up data. Sufficient iterations are needed to estimate variance, yet consecutive iterations within one process should not be treated as completely independent samples.

For long-lived services, warm the service to steady state, then execute multiple load windows and repeat entire runs on independent processes/instances.

### 8.5 Randomize or alternate A/B order

Always running baseline first and candidate second lets the candidate benefit from warm CPU/page caches or suffer from thermal throttling. Alternate or block-randomize order, for example:

```text
Block 1: A -> B
Block 2: B -> A
Block 3: A -> B
Block 4: B -> A
```

When using multiple machines/instances, assign A/B randomly over the same time span to reduce host/time bias. Never let one variant always run during quieter traffic hours.

### 8.6 Repeat and report variability

A single run is not enough to conclude. Repeat independent runs and report:

- Number of runs/forks.
- Median and appropriate percentiles.
- Mean/stddev when distribution and objective fit.
- Confidence intervals or bootstrap intervals to estimate uncertainty.
- Min/max as supporting context only; never use min as representative performance.
- Whether outliers were retained or excluded, with pre-defined exclusion rules.

When distributions are skewed or heavy-tailed, median and percentiles can be more informative than mean. However, percentiles from small samples are unstable; collect enough requests and report observation counts.

## 9. Microbenchmarks with JMH

### 9.1 Why not time with `System.nanoTime()` around a simple loop?

A handwritten microbenchmark is easily skewed by:

- Dead-code elimination if results are unused.
- Constant folding if inputs/results are predictable.
- Loop unrolling or vectorization making the measurement unlike the intended operation.
- Uncontrolled JIT warm-up/compilation.
- High timer overhead relative to tiny operations.
- Escape analysis eliminating allocations the author thought were measured.
- Differing process/fork state and GC history.

JMH provides a harness for warm-up, measurement, forks, state, and result consumption. It does not remove OS noise by itself; runs still require controlled machines/CPUs/containers.

### 9.2 JMH example

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class TransformBenchmark {
    private int input = 1234567;

    @Benchmark
    public int transform() {
        int mixed = input * 31 + 17;
        return Integer.rotateLeft(mixed, 7) ^ (mixed >>> 3);
    }
}
```

JMH consumes the return value to reduce dead-code elimination risk. For complex benchmarks, use `@State`, `@Setup`, `@TearDown`, `Blackhole`, and appropriate modes. Avoid structuring state/mutable data in ways that alter the intended workload.

### 9.3 Illustrative run configuration

A JMH CLI command can look like:

```bash
java -jar target/benchmarks.jar TransformBenchmark \
  -wi 5 -i 10 -f 3 -t 1 \
  -rf json -rff results.json
```

Meaning:

- `-wi 5`: five warm-up iterations.
- `-i 10`: ten measurement iterations.
- `-f 3`: three independent JVM forks.
- `-t 1`: one benchmark thread.
- `-rf json`: writes JSON output.

Values are starting points; tune according to benchmark duration, runtime behavior, and resources. For concurrent workloads, select target thread counts and measure scaling separately.

### 9.4 Benchmarking allocation

When measuring allocation, use an appropriate JMH profiler or JFR/`async-profiler` allocation mode. Distinguish allocation bytes/op from allocation rate. Ensure result objects are not optimized away if measuring actual allocation; at the same time, do not accumulate objects into an unbounded collection that turns the benchmark into a memory leak.

## 10. Tools for observing sources of bias

### 10.1 JVM tools

| Tool | Primary question |
|---|---|
| GC Unified Logging | When did GC occur, and how did pauses/heap/regions change? |
| JFR | When did allocations, compilations, deoptimizations, GC, and runtime events happen? |
| `jcmd VM.flags` | Which flags is the JVM actually running with? |
| `jcmd GC.heap_info` | What is the current heap state? |
| `jcmd Compiler.queue` | Is there a compilation queue backlog, if supported by runtime? |
| `jcmd Compiler.codecache` | What is the code cache state, if supported by runtime? |
| Thread dump | What are thread states, lock contention, and thread counts? |
| JMH | Microbenchmark harness with warm-up/fork/measurement. |

Not every `jcmd` command or JFR event exists across all vendors/JDKs. Check with `jcmd <pid> help` and `jfr metadata`.

### 10.2 OS and container tools

On Linux, useful tools typically include:

```bash
pidstat -p <pid> 1
mpstat -P ALL 1
vmstat 1
sar -u -r -q 1
perf stat -p <pid> -- sleep 30
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
```

Cgroup paths may be in child cgroups or follow different hierarchies. On cgroup v1, file names differ. `perf` requires appropriate kernel permissions and carries overhead; `pidstat`/`sar` require the `sysstat` package on some distros.

On Windows, use Performance Monitor/ETW or supported profiling tools to track process CPU, threads, context switches, memory, page faults, disk, and network. Record tool versions and counter names.

### 10.3 Using JFR to correlate runtime events with latency

Start a profile recording:

```bash
jcmd <pid> JFR.start name=benchmark settings=profile disk=true
```

Dump after measurement:

```bash
jcmd <pid> JFR.dump name=benchmark filename=benchmark.jfr
jfr summary benchmark.jfr
```

In JMC or `jfr print`, correlate GC events, allocation samples, compilation events, thread CPU/load, and monitor contention if those events are present in the recording. JFR recordings apply sampling/thresholds depending on settings; absence of an event does not prove the event never occurred.

## 11. Distinguishing CPU time, wall-clock time, and throughput

CPU time is time spent executing on CPU for a thread/process; wall-clock time is elapsed time. If a thread needs 100 ms of CPU yet gets preempted or waits 200 ms on I/O, wall-clock time can be around 300 ms while CPU time is only around 100 ms.

Ratios can offer clues:

- Wall time rises while CPU time stays flat: inspect scheduling, blocking, I/O, throttling, or contention.
- CPU time rises for the same number of operations: code path, GC CPU, compiler, or contention may have increased.
- Throughput drops with low CPU utilization: may be waiting on I/O, locks, network, or capped by quota/throttling.
- Throughput drops with high CPU utilization: check CPU-bound work, GC competition, frequency, and noisy neighbors.

Never use a single metric to assert a root cause. Align thread-level/process-level metrics with the JFR/GC/OS timeline.

## 12. Reading a noisy result set

Suppose benchmarks A and B measure the same operation and inputs. The table below contains **illustrative data**, not real benchmark measurements:

| Run | Variant | Throughput (ops/s) | p99 (ms) | GC pause (ms/run) | CPU throttled time (ms) |
|---:|---|---:|---:|---:|---:|
| 1 | A | 98,500 | 12.4 | 180 | 0 |
| 2 | A | 97,900 | 12.8 | 195 | 0 |
| 3 | A | 82,100 | 19.6 | 210 | 1,850 |
| 4 | B | 103,000 | 11.9 | 170 | 0 |
| 5 | B | 102,400 | 12.1 | 175 | 0 |
| 6 | B | 84,000 | 18.8 | 190 | 1,720 |

Runs 3 and 6 show high throttled time and lower throughput for both A and B. Pooling all runs and comparing means could misjudge B's effect. Verify CPU quotas/host contention and re-run in blocked/randomized order. Never silently drop runs 3/6 merely because they look bad; there must be pre-defined exclusion rules backed by archived environmental evidence.

A solid analysis can report two views:

- Results across runs meeting defined environmental conditions.
- A sensitivity analysis retaining throttled runs.

This reveals whether the conclusion depends on environmental conditions.

## 13. Mistakes in benchmark design

| Mistake | Consequence | How to reduce bias |
|---|---|---|
| Running only once | Cannot estimate variance. | Multiple independent runs/forks. |
| Measuring right after process start and calling it steady state | JIT/class loading/cache warm-up dominate. | Separate cold-start and steady-state. |
| Warming up with inputs different from measurement | Unrepresentative JIT profile. | Use identical input distributions/call patterns. |
| Always running baseline before candidate | Cache/thermal/time bias. | Randomize or block-alternate order. |
| Reporting only the best run | Hides noise and outliers. | Report medians/intervals/distributions and run counts. |
| Dropping slow runs without pre-defined rules | Cherry-picking. | Define exclusion rules beforehand; retain all raw data. |
| Looking only at heap used | Misses GC history/native memory. | Combine GC logs, JFR, RSS/cgroup, and live set. |
| Running load generator on same CPU as server | Competes for CPU. | Separate generator or isolated CPU allocation. |
| Using closed-loop to judge overload at fixed offered load | Generator throttles load when server slows. | Use open-loop or report achieved/offered rates. |
| Histogram suffers from coordinated omission | Tail latency looks artificially low. | Independent arrival schedules and proper correction. |
| Ignoring CPU throttling | Blames slowness on code/GC. | Collect cgroup `cpu.stat` and quotas. |
| Ignoring power/thermal state | Long runs throttle differently from short runs. | Hold power mode steady and record frequency/temperature. |
| Comparing two different JDKs/flags without stating it | Unknown which variable caused the delta. | Record complete runtime/environment matrix. |
| Enabling profiler for only one variant | Asymmetric overhead. | Identical instrumentation or separate overhead measurements. |

## 14. Practical benchmarking workflow

### Step 1: define the question

Write the hypothesis, primary metric, guardrails, and workload. Specify whether measuring cold, warm, microbenchmark, or end-to-end service.

### Step 2: lock down the environment

Record OS/kernel, CPU model, physical/logical cores, memory, JDK build, collector, heap flags, container CPU/memory limits, cpuset, power policy, and dependency versions.

### Step 3: verify a clean machine and generator

Check background processes, CPU run queue, memory pressure, disk/network, container throttling, and generator capacity. Run the generator separately if possible.

### Step 4: enable balanced observability

Enable GC logs/JFR or profilers with matching configurations for both A and B. Document instrumentation overhead; if profiler overhead is significant, run one low-instrumentation latency/throughput pass and a separate diagnostic pass.

### Step 5: warm up per goal

Use representative inputs/call patterns. Watch throughput, JIT compilation, class loading, caches, and GC until the desired state is reached. Document warm-up criteria.

### Step 6: run multiple forks/iterations

Use JMH for microbenchmarks; use an appropriate load test harness for services. Repeat independent processes, alternate/randomize A/B, and keep load constant.

### Step 7: collect both server and generator metrics

Save latency histograms, offered/achieved rates, errors/drops, CPU time, RSS, GC events, JFR, cgroup throttling, and OS metrics. Synchronize timestamps.

### Step 8: analyze anomalous runs

Look for GC pauses, compilation/deoptimization, CPU steal/throttle, thermal drops, page faults, I/O queues, or generator saturation. Exclude runs only by pre-defined rules and preserve reasons.

### Step 9: summarize uncertainty

Report run count, appropriate median/mean, percentiles, intervals, and dispersion. If differences fall below the noise floor, conclude insufficient evidence instead of claiming an improvement.

### Step 10: archive artifacts for reproducibility

Save source commit, binary hash, command lines, JVM flags, workload config, raw results, GC logs, JFR, OS metrics, and timestamps. Others must be able to recreate the main conditions.

## 15. Benchmark report template

```text
Benchmark name:
Question / hypothesis:
Primary metric and unit:
Guardrail metrics:

Code variants:
- Baseline commit/artifact:
- Candidate commit/artifact:

Runtime:
- JDK vendor/version/build:
- GC collector:
- JVM flags:
- Heap sizing:

Host / container:
- OS/kernel:
- CPU model / physical cores / logical CPUs:
- Memory:
- VM/cloud instance type:
- CPU quota / cpuset / throttling:
- Memory limit:
- Power/thermal policy:

Workload:
- Input distribution:
- Arrival model (open/closed loop):
- Offered / achieved rate:
- Concurrency:
- Duration:
- Warmup criteria:
- Measurement iterations / forks:
- Generator placement and utilization:

Instrumentation:
- GC log:
- JFR settings:
- OS metrics:
- Profiler and overhead notes:

Results:
- Run count:
- Median / mean as appropriate:
- p50 / p95 / p99:
- Confidence interval / variability:
- Allocation per operation:
- GC count / pause / CPU:
- RSS / heap / native memory:
- Errors / dropped / queued requests:

Excluded runs and pre-defined reason:
Observed confounders:
Interpretation:
Limitations:
Artifacts and reproduction command:
```

## 16. Checklist before trusting a result

### JVM state

- [ ] Have cold start, first request, or steady state been defined?
- [ ] Did warm-up use a representative workload?
- [ ] Did JIT compilation/deoptimization occur during measurement?
- [ ] Were GC state/live set and pauses observed?
- [ ] Are heap/collector/flags identical across variants?

### OS/hardware

- [ ] Are CPU model, core allocation, SMT, and NUMA recorded?
- [ ] Are power/frequency/thermal states equivalent?
- [ ] Were run queues, context switches, steal time, and throttling checked?
- [ ] Are swap/page faults and memory pressure normal?
- [ ] Do storage/network/cache states fit the measurement goal?

### Shared load/container

- [ ] Are there noisy neighbors, sidecars, or background agents?
- [ ] Are cgroup CPU quota/cpuset and throttling counters archived?
- [ ] Are memory limits and process memory budgets equivalent?
- [ ] Is the load generator free of bottlenecks?
- [ ] Are offered load, achieved load, and dropped/queued requests recorded?

### Methodology and statistics

- [ ] Are the hypothesis and primary metric defined upfront?
- [ ] Are there multiple independent forks/runs?
- [ ] Is A/B order randomized or alternated?
- [ ] Are exclusion rules defined upfront?
- [ ] Are variability/intervals reported rather than only the best run?
- [ ] Is enough data archived to reproduce?

## 17. Key takeaways

- GC state and object lifetimes can alter pauses, CPU, and live sets between two runs.
- JIT warm-up, compilation queues, class loading, and deoptimization separate cold from warm performance.
- Warm-up must use a representative workload and be confirmed by data, not just a fixed duration.
- OS scheduling, CPU frequency, thermal throttling, SMT, NUMA, page faults, and I/O introduce variance outside code.
- Container CPU quotas can throttle processes even when the container sees many logical CPUs; inspect cgroup quotas/counters.
- Noisy neighbors and sidecars can compete for CPU, caches, memory bandwidth, disk, and network.
- Load generators can saturate or self-throttle offered load; report both offered and achieved rates.
- Coordinated omission can hide tail latency when a generator waits for responses before sending the next request.
- JMH handles warm-up, measurement, and forks for microbenchmarks; it does not eliminate OS/hardware noise.
- Multiple runs, controlled A/B ordering, and uncertainty statistics prevent concluding from a lucky run.
- GC logs, JFR, `jcmd`, OS tools, and cgroup metrics must be aligned on a single timeline.
- If differences fall below the noise floor or runs lack equivalent conditions, the right conclusion is insufficient evidence.

A trustworthy benchmark does not merely report fast or slow; it explains the state of the runtime and environment when results were produced. Separate cold start from steady state, monitor GC/JIT, check OS/container throttling, verify the load generator, and repeat A/B runs in controlled order. When variance exceeds the effect you are hunting, improve the measurement design before optimizing code.

## 18. References

- [OpenJDK JMH](https://github.com/openjdk/jmh) — Java microbenchmark harness.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf) — runtime event recording and analysis.
- [jcmd documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html) — JVM diagnostic commands.
- [HotSpot VM Options](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html) — JVM flags and Unified Logging.
- [Linux perf documentation](https://perf.wiki.kernel.org/index.php/Main_Page) — profiling and hardware/software counters.
