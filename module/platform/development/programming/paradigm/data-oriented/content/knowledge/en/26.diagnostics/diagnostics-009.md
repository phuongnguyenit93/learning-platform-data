# Recording JVM, Hardware, and Configuration Environments to Explain Measurements

## 1. Performance Measurements Always Belong to a Specific Environment

In **Data Oriented Programming (DOP)**, we reorganize data to improve memory locality, cut allocations, and leverage batching, ECS, or SIMD. Yet a claim like "SoA ran 18% faster than AoS" is meaningful only when paired with **which JVM, which machine, which configuration, and which workload** produced it.

The exact same Java algorithm can yield different numbers when:

- Switching from one JDK update to another, altering how the JIT optimizes a loop.
- Enabling a different garbage collector or changing heap sizing.
- Running on hardware with different core counts, caches, RAM bandwidth, or NUMA topology.
- Placing the process inside a container with a CPU quota smaller than host cores.
- Changing worker counts, shifting CPU frequency, contention, and false sharing.
- Running after thermal throttling, OS updates, or background load.
- Changing benchmark data seeds, array lengths, branch ratios, or working-set sizes.

Thus, **measuring performance** is more than recording runtime; it is an experiment requiring documented conditions and evidence explaining differences.

~~~text
             PERFORMANCE QUESTION
              Example: SoA vs AoS
                       |
                 Lock workload
          (size, seed, calculation)
                       |
          +------------+------------+
          |                         |
        Code A                    Code B
          |                         |
          +------------+------------+
                       |
           Collect results + metadata
                       |
              +--------+--------+
              |                 |
           JVM/JIT/GC       OS/CPU/RAM
              |                 |
              +--------+--------+
                       |
           Compare diffs, form hypotheses
                       |
          Re-measure to test hypotheses
~~~

### Learning objectives

After this lesson, you can:

1. Separate **source code and workload**, **JVM**, **hardware**, and **OS/container** when interpreting measurements.
2. Build a reproducible **experiment manifest** that never mixes hypotheses with evidence.
3. Record exact JDK vendor, version/build, GC, heap, startup options, and JMH configuration.
4. Interpret logical cores, SMT, caches, frequency, memory bandwidth, and NUMA within the limits of collected data.
5. Recognize how CPU quotas, cpusets, memory limits, and affinity differ from host resources.
6. Use Java/JDK observability, JFR, GC logs, OS counters, and profilers **purposefully**.
7. Separate correlation from causation, understanding diagnostic tool overhead.
8. Protect sensitive data when logging command lines, environment variables, and file paths.
9. Write A/B comparison reports whose conclusions are bounded by measured conditions.

Commands checking system configurations in this lesson are **illustrative exercises for authorized systems**; they do not represent measurements from any specific machine.

## 2. Four Essential Information Layers

| Layer | What to record | Diagnostic question |
|---|---|---|
| **Workload & code** | Commit, input data, seed, distribution, measurement rules, threads, outputs | Did both runs execute the exact same work? |
| **JVM** | JDK vendor/build, flags, GC, heap, JIT, warm-up | Did the runtime compile/manage code differently? |
| **Hardware** | CPU model, topology, SMT, caches, RAM, NUMA, thermal limits | What resources served threads and memory? |
| **OS / deployment** | Kernel/Windows build, scheduler, affinity, container quota, background load | How much CPU/RAM did the process actually receive, and when? |

An "environment note" saying only `Java 17, 8 cores` is incomplete: Java 17 spans multiple vendors and updates, "8 cores" may be eight logical CPUs visible inside a container, and heap/GC settings may differ drastically.

### 2.1. Static vs. dynamic data

| Relatively static within a run | Can change during measurement |
|---|---|
| Code commit, CPU name, topology, JDK build | CPU clock/turbo, temperature, power limits |
| OS/kernel version | CPU utilization, run queue, thread migrations |
| Initial JVM startup flags | GC events, JIT compilations, heap occupancy |
| Container memory/CPU limits at launch | Quota throttling, memory pressure, contention |
| Fixture hash, seed, and input size | Allocations, cache misses, I/O latency |

Recording a metadata snapshot before benchmarking is necessary yet insufficient when causes arise **mid-run**. Often you must record start/end timestamps and time-series metrics to correlate with results.

### 2.2. The goal is explainability, not dumping everything

Dumping every environment variable, JVM system property, full process command line, and thread stack risks leaking secrets or PII. Moreover, unfocused data dumps make debugging harder.

Maintain an **allowlist of hypothesis-relevant fields**, collecting deeper detail only when numbers require it. Label every piece of information as:

- **Observed:** read from a tool/counter at a specific time.
- **Configured:** declared at deployment, not yet confirmed active.
- **Derived:** computed from metrics, such as percentage of throttled time.
- **Hypothesis:** a claim needing follow-up testing, not an established fact.

## 3. Experiment Record: Benchmark Manifest

A manifest is a **structured record** accompanying every result set. It lets others spot whether two measurements differed due to code, data, JVM, or hardware.

~~~yaml
experiment:
  id: "dop-locality-2026-12-13-a"
  goal: "Compare identical AoS and SoA kernels"
  codeRevision: "RECORD_ACTUAL_COMMIT"
  timestampUtc: "RECORD_ACTUAL_TIMESTAMP"

workload:
  generatorVersion: "particles-v2"
  seed: 20261213
  particleCount: 1000000
  activeRatio: 0.65
  passes: 20
  operation: "update x and y for all enabled particles"
  fixtureHash: "RECORD_VERIFIED_CHECKSUM"
  reset: "working state <- baseline before each invocation"

jvm:
  vendor: "RECORD_VENDOR"
  version: "RECORD_FULL_VERSION_AND_BUILD"
  vmName: "RECORD_VM_NAME"
  arch: "RECORD_ARCH"
  gc: "RECORD_EFFECTIVE_COLLECTOR"
  heapInitial: "RECORD_XMS_OR_EFFECTIVE"
  heapMaximum: "RECORD_XMX_OR_EFFECTIVE"
  flags: "REVIEWED_ALLOWLIST_FLAGS"

machine:
  cpuModel: "RECORD_MODEL"
  cpuLogicalVisible: "RECORD_JVM_VISIBLE_PROCESSORS"
  cpuPhysicalCores: "RECORD_FROM_OS_IF_AVAILABLE"
  smt: "RECORD_ON_OFF_IF_KNOWN"
  caches: "RECORD_CACHE_LEVELS_IF_AVAILABLE"
  numa: "RECORD_TOPOLOGY_IF_AVAILABLE"

environment:
  osNameVersion: "RECORD_OS_BUILD"
  containerized: "RECORD_YES_NO_IF_KNOWN"
  cpuQuota: "RECORD_QUOTA"
  cpuset: "RECORD_ALLOWED_CPUS"
  memoryLimit: "RECORD_LIMIT"
  cpuAffinity: "RECORD_AFFINITY"

measurement:
  harness: "RECORD_JMH_VERSION_OR_TOOL"
  unitOfWork: "RECORD_DEFINITION_OF_1_OP"
  forks: "RECORD_FORK_COUNT"
  warmup: "RECORD_CONFIG"
  iterations: "RECORD_CONFIG"
  threads: "RECORD_THREAD_COUNT"
  metric: "RECORD_NS_PER_OP_OR_OPS_PER_S"
  correctness: "PASS_OR_FAIL"
  resultsLocation: "RECORD_DATA_STORAGE_LOCATION"
~~~

`RECORD_...` placeholders must be filled from the **actual host**, never guessed. If a field cannot be retrieved, record `unknown` with the reason; avoid inventing physical core counts by halving logical CPUs.

### 3.1. Manifests must bind tightly to results

A benchmark suite can execute many configurations. Assign distinguishing keys such as `runId`, `forkId`, `parameterSet`, `timestampUtc`, and `fixtureVersion`. If Run A used seed X while its manifest records seed Y, the metadata is worthless regardless of detail.

A *conceptual* output directory layout:

~~~text
experiment/
  manifest-per-run
  raw-measurements-per-fork
  summary-statistics
  optional-gc-jfr-perf-traces
  correctness-report
  environment-diff
~~~

In this lesson, this is strictly an organizational pattern — **do not assume those files exist**. Naming, retention, and access controls must follow project policy.

### 3.2. Timestamps and environment drift

Record timestamps in UTC with explicit offsets, e.g., ISO 8601. Wall-clock timestamps align with GC logs, scheduler logs, and monitoring systems; **elapsed durations** should use monotonic clocks provided by the runtime or harness.

Never subtract two wall-clock timestamps and assume exact elapsed work: NTP adjustments and clock jumps can distort wall time.

## 4. JVM: Vendor, Version, and Exact Build Matter

Two runs both labeled "Java 21" can still differ in patch level, JIT/GC behavior, and default flags.

Minimum metadata:

- `java.version` or `Runtime.version()`, including build number if present.
- `java.vendor` and `java.vendor.version` if provided.
- `java.vm.name`, `java.vm.vendor`, and `java.vm.version`.
- `java.runtime.name`, `java.runtime.version`.
- `os.arch` or the running JVM's architecture (do not assume it equals host arch).
- `java.home` only when truly required and **redacted of sensitive user paths**.

Common inspection commands:

~~~bash
java -version
java -XshowSettings:vm -version
~~~

`java -version` usually prints build/vendor info; however, on hosts with multiple JDKs installed, shell `java` may point to a **different JDK** than the server JVM process. Always record the **runtime of the exact benchmarked process**, not merely the terminal's `JAVA_HOME`.

### 4.1. JDK, JRE, HotSpot, and bytecode

Distinguish:

- **JDK:** development toolkit and runtime.
- **JVM implementation:** HotSpot or another implementation.
- **Bytecode target:** compilation compatibility level (`--release`), which does not dictate the JIT executing it.
- **Runtime build:** the exact build running the benchmark.

Code compiled with `javac --release 17` can still execute on a newer JVM if compatible. Benchmarks aiming for reproducibility must record **both relevant compile tools/flags and the actual runtime**.

### 4.2. Easily overlooked differences

Even within the same major JDK:

- Default collectors can vary across builds/configs.
- Vector API, Panama/FFM, or specialized library APIs differ in support level.
- JIT heuristics, intrinsics, and loop optimizations evolve across patches.
- `UseCompressedOops`, reference sizes, and object alignment shift with heap/VM config.
- Container runtime updates can alter how the JVM detects resource limits.

Never write "same JDK" just because both start with `21` or `17`. Record the **full build** and effective parameters.

## 5. JVM Configuration: Requested Flags vs. Effective State

JVM flags originate from scripts, container entrypoints, environment variables, launchers, defaults, or ergonomic rules. Several flags are derived automatically from CPU/heap limits and can diverge across environments.

### 5.1. Flag groups worth tracking in DOP benchmarks

| Group | Example | What it can affect |
|---|---|---|
| Heap size | `-Xms`, `-Xmx`, `-XX:MaxRAMPercentage` | GC frequency, footprint, page touches |
| GC | `-XX:+UseG1GC`, `-XX:+UseZGC`, collector flags | Pauses, throughput, allocation |
| CPU heuristics | `-XX:ActiveProcessorCount` | GC threads, JIT threads, framework pools |
| Object layout | `-XX:+UseCompressedOops`, object alignment | Reference size, cache footprint |
| Compilation | Tiered compilation, code cache, compiler threads | JIT warm-up and steady state |
| Native memory | Direct buffers, thread stacks, native allocs | RSS, off-heap OOM |
| Diagnostic logging | `-Xlog:gc*`, JFR, profiling | Observability and overhead |

Flag examples are **illustrative**; no single flag set fits every Java version or collector. Never copy flags from a guide into production without understanding their effect on the target runtime.

### 5.2. Three data sources to separate

1. **Startup intent:** flags passed to the launcher in run configs or deployment manifests.
2. **Effective runtime flags:** actual values adopted by the JVM after defaults/ergonomics.
3. **Runtime observations:** heap occupancy, GC cycles, active compiler threads, and CPU usage during measurement.

For instance, a deployment specifies `-XX:MaxRAMPercentage=75`, yet effective max heap depends on what container limit the JVM sees. Never infer final `-Xmx` solely from a percentage without verifying it.

On JDKs with `jcmd` and attach access:

~~~text
jcmd <PID> VM.version
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
~~~

`jcmd` works only when supported by the tool, JVM implementation, process permissions, and attach policy. Flags and output formats vary across versions. When unavailable, note the limitation; never assume shell `java -version` matches the target PID.

### 5.3. Interpreting `PrintFlagsFinal` carefully

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

This prints extensive flags for the **newly launched command's JVM**, not necessarily matching the benchmarked server process. `PrintFlagsFinal` clarifies flag defaults and origins, yet still must be cross-checked against the actual target PID.

Output can reveal paths or sensitive config not meant for public sharing. Extract only **relevant lines** after review, keeping raw dumps in access-controlled storage if permitted.

### 5.4. Do not log raw command lines "just to be thorough"

Arguments like `-Dtoken=...`, `-Dpassword=...`, URLs with credentials, home-directory paths, keystore locations, or injected secrets can appear in runtime args. `RuntimeMXBean.getInputArguments()` **does not filter secrets automatically**.

Capture a reviewed **allowlist** of flags or a secret-stripped config fingerprint. Logs shipped to shared dashboards require redaction before leaving the host.

## 6. JIT, Warm-Up, and Profiles: Different Builds Are Not the Only Cause

The JVM executes code across tiers: class loading, interpretation, compilation, recompilation, and deoptimization. For DOP loops, JIT differences affect:

- Inlining and eliminating small-method call overhead.
- Array bounds-check elimination.
- Escape analysis and scalar replacement for short-lived objects.
- Loop unrolling and vectorization when conditions hold.
- Intrinsics for arrays, strings, and math.
- Compilation scheduling and code-cache pressure.

### 6.1. Same source, two warm-up states

~~~text
Trial A:
  method still cold -> interpreted / unoptimized -> high duration

Trial B:
  method warmed -> optimized compiled code -> low duration
~~~

Never blame cache locality if one variant warmed up for 30 seconds while the other was timed from invocation one. Record warm-up iterations/time, forks, and harness config.

### 6.2. Benchmarks must keep input state consistent through warm-up

If a kernel increments `counters[]` and warm-up repeats **without resetting**, measurement starts with mutated state. Not only is the JIT profile different — **the workload/data values changed**.

For "process the same batch from identical initial state," reset per invocation even during warm-up. When intentionally modeling stateful tick sequences, document accumulation explicitly in the manifest.

### 6.3. Interpreting compiler signals

When suspecting JIT differences:

1. Verify source code and inputs are genuinely identical.
2. Compare warm-up curves across multiple forks with identical JDK builds/flags.
3. Run a profiler or compatible JFR compilation events.
4. Only then inspect compilation/inlining/assembly if permitted and supported.

A differing compilation log **suggests** a cause, without proving it accounts for all latency. GC, CPU clocks, and contention may also have shifted. Detailed compiler logging also carries overhead; measure instrumentation impact separately.

## 7. GC and Memory: Record Heap, Allocations, and Off-Heap Pressure Properly

Many DOP optimizations target lower object allocations, boxing, pointer chasing, and GC pressure. Yet **GC pauses** are not the sole allocation cost: even with zero pauses during a timed window, allocation, object zeroing, write barriers, and concurrent GC CPU still cost resources.

### 7.1. Fields to record

| Observation | Question |
|---|---|
| Effective collector | Did both runs use the same GC algorithm? |
| Initial/max heap | Did both run in the same heap bounds? |
| Heap used/committed/max | How did actual occupancy differ? |
| Allocated bytes/op | How much heap did each operation allocate? |
| GC collections and pauses | Did collections overlap measurement windows? |
| Young/old gen metrics, if any | How long did objects live and promote? |
| Direct buffers / native memory | Did RSS rise from off-heap memory? |
| Thread count and stacks | Did numerous workers add stack footprint? |

**Heap maximum** differs from **process RSS**. RSS covers committed heap, class metadata, code cache, thread stacks, native libraries, direct buffers, and more. Saying "heap only uses 1 GB so a 1.2 GB container is plenty" is unsafe.

### 7.2. How GC affects different experiments

**Pure kernel microbenchmarks:** if hot paths allocate little, GC pauses may be absent during measurement; verify rather than guessing from code.

**Object-heavy AoS pipelines:** per-row objects/references enlarge heap footprint and GC work; SoA gains can combine locality and reduced allocations.

**Large batches:** allocating one large reusable buffer cuts churn, yet holding it long-term raises retained heap or direct memory and peak RSS.

**Multi-threaded services:** concurrent GC competes with app threads for CPU; GC ergonomics also shift when containers report different processor counts.

### 7.3. Distinguish allocation rate from object lifetime

Two implementations both allocating 1 MB/op behave very differently when:

- A allocates many short-lived small objects while B allocates a few long-lived large buffers.
- B retains references to dead data, inflating retained heap.
- A allocates on-heap while B uses direct/off-heap memory and pays native-boundary costs.
- The compiler eliminates some temporaries at runtime via escape analysis.

Report **allocated bytes/op, live set, heap/GC behavior, and peak memory** where relevant. Never deduce them by counting `new` keywords in source.

### 7.4. GC logs and JFR are evidence, not free configuration

On JVMs supporting unified logging, e.g.:

~~~text
-Xlog:gc*:file=gc.log:time,uptime,level,tags
~~~

This syntax is illustrative only: verify flags, log rotation, write permissions, and overhead on the target JVM. Detailed logging alters latency, disk I/O, and resource usage. Never enable heavy debug logging in production and assume timings match an unlogged state.

## 8. CPU: Model, Topology, SMT, and Frequency Are Not One Number

"An 8-CPU machine" can mean:

- Eight **physical cores** without SMT.
- Four physical cores with two **hardware threads** each.
- Eight **logical processors** exposed to the JVM by container/affinity settings.
- A 64-logical-CPU host where the process receives a quota equivalent to 8 CPUs.

Each case behaves differently in throughput, cache sharing, and contention.

### 8.1. Characteristics to record

| Field | Meaning |
|---|---|
| CPU vendor/model/microarchitecture | Physical processor, ISA, and microarchitecture traits |
| Physical cores / sockets | Physical compute units |
| Logical processors / SMT | Hardware threads sharing physical cores |
| CPU affinity / cpuset | Logical CPUs the process is allowed to run on |
| Quota / CPU shares / weight | CPU capacity granted by the scheduler in shared hosts |
| Base/max/current frequency if measurable | Clock varies with load and power |
| Governor / power plan | Energy scaling policy |
| Thermal throttling and power limits | Why throughput drops during sustained runs |
| ISA extensions | AVX, AVX2, AVX-512, NEON, SVE if genuinely supported |
| Cache topology | L1/L2/L3 sizes and shared LLC across cores |

**Never infer SIMD instruction usage solely from CPU brand or x86/ARM**; inspect OS/hardware ISA flags and verify whether the JVM/compiler uses them. A CPU supporting AVX-512 does not guarantee a Java kernel vectorizes with AVX-512.

### 8.2. What does `availableProcessors()` tell you?

`Runtime.getRuntime().availableProcessors()` returns processors **available to the JVM per the runtime's environment view** — not guaranteed physical cores, active CPUs, or cluster quota.

This value can differ from:

- Host logical CPUs reported by `lscpu`/Windows.
- CPUs inside an affinity mask.
- Fractional cores computed from cgroup quota/period.
- Useful worker count for a memory-bandwidth-limited workload.

In reports, use distinct names like `jvmVisibleProcessors`, `hostLogicalProcessors`, `affinityAllowedProcessors`, and `cpuQuotaCores`. Never merge them into one vague `cpuCount` field.

### 8.3. Clock rate fluctuates; it is not a fixed constant

CPU frequency shifts due to:

- Turbo boost when few cores are active.
- Power limits when many cores run simultaneously.
- Temperature, cooling, and thermal throttling.
- Power governors, power plans, battery state, and virtualization.
- Background host workloads.

If A runs first on a cool CPU and B runs later on a hot CPU, differences may have nothing to do with data layout. Pair A/B runs, alternate order, and record timestamps and CPU telemetry where supported.

Never divide `ns/op` by **nominal base frequency** and call it actual CPU cycles. To inspect cycles, use hardware performance counters or specialized tools, noting multiplexing/virtualization caveats.

### 8.4. What does an IPC figure mean?

In CPU profiling:

\[
\mathrm{IPC} = \frac{\text{instructions retired}}
                    {\text{counted CPU cycles}}.
\]

Low IPC **may** accompany memory waits, branch misses, data dependencies, or contention; it **does not directly prove** poor cache locality. Nor does high IPC guarantee efficiency, since total instructions executed may have grown.

Always examine IPC alongside `instructions/op`, cache misses, branch misses, wall throughput, and bandwidth/CPU limits rather than one isolated ratio.

## 9. Caches, Memory Hierarchy, and NUMA: Direct Ties to DOP

Switching AoS to SoA usually aims to cut bytes and trips needed to scan hot fields. Diagnostics must therefore check:

1. How many bytes are actually read/written per element?
2. Does the working set fit in L1/L2/LLC, or spill past caches?
3. Are accesses sequential or pointer/index-chasing?
4. Do multiple threads write to the same cache line?
5. Are memory accesses crossing NUMA nodes?

### 9.1. Estimating working set before measuring

Suppose `N = 1,000,000` elements, each having four `float32` fields:

\[
S_{\text{SoA}} = N\times4\times4
               = 16{,}000{,}000\ \text{bytes}.
\]

If a kernel needs only two fields, logically touched data is roughly:

\[
S_{\text{hot columns}} = N\times2\times4
                       = 8{,}000{,}000\ \text{bytes}.
\]

This is **not** measured DRAM traffic: cache-line granularity, write-allocate, prefetching, alignment, stores, and reuse alter hardware transfers. The model simply anchors grounded hypotheses.

For AoS object graphs, footprint also includes object headers, padding, and references depending on JVM object layout and structure. Never grab a constant object-header size from an arbitrary blog post and apply it universally across all JVMs.

### 9.2. L1, L2, LLC, and cache lines

L1/L2 sit closer to individual cores, while LLC is typically shared across multiple cores; exact topology and capacities depend on CPU. Once `workingSet` exceeds useful cache capacity, random accesses incur steep latency.

A cache line holds multiple adjacent elements, yet **exact line size must be verified on the CPU** rather than assuming all hardware shares one configuration. Contiguous layout can exploit spatial locality, though actual gains depend on the algorithm and compiler.

### 9.3. False sharing across workers

Two threads writing **two distinct variables residing on the same cache line** trigger cache-line ownership bouncing and hurt throughput even without logical data races.

~~~text
Cache line X:
  [counterA][counterB][...]
      ^          ^
   Worker A   Worker B

No data race on the same variable,
yet cache-coherence contention can occur.
~~~

Test partitioning, padding, or layout adjustments while watching added memory footprint. In benchmarks, never change algorithm, worker count, and data distribution simultaneously and credit gains solely to fixing false sharing.

### 9.4. NUMA and first-touch

On multi-NUMA hosts, pages are often allocated on the node where they are first touched depending on OS policy. Consequently:

- Workers reading local-node memory run faster.
- Workers pinned to a different node pay remote memory latency.
- Which thread initializes/resets buffers can skew benchmark results.

Record CPU affinity and NUMA policies whenever possible. If A runs locally while B runs remotely, an A/B run fails to isolate algorithmic impact.

## 10. Operating System, Scheduler, and Background Load

The JVM does not own the CPU exclusively. Schedulers, interrupts, page faults, I/O, sibling processes, and power policies all influence wall-clock time.

### 10.1. OS details worth saving

- OS name, build/kernel version, and process architecture.
- Physical vs. VM status and hypervisor if known.
- CPU affinity, thread priority, process priority, and scheduler policy if relevant.
- CPU utilization, system load, and run queue during measurement.
- Context switches, CPU migrations, and page faults when investigating.
- Frequency/power plan or governor and thermal/power telemetry when permitted.
- Memory pressure, swap/pagefile activity, I/O throughput, and disk saturation.

A "CPU-bound" benchmark can stretch simply because the process **was descheduled** during measurement. High wall-clock elapsed time does not prove more CPU instructions ran.

### 10.2. CPU time differs from elapsed time

Example:

~~~text
A request takes 40 ms wall-clock:
  12 ms executing on CPU
  18 ms waiting on locks/I/O
  10 ms unscheduled or other waits
~~~

These numbers are illustrative. Pinpointing where time went requires proper traces/counters; never subtract `elapsed - processCpuTime` blindly and blame locks for the entire remainder.

With concurrent GC threads, whole-process CPU samples can mix GC/JIT time with business kernel time.

### 10.3. Pinning CPUs is not always a safe default

CPU affinity reduces thread-migration noise and helps isolate locality, yet bad pinning can force contention with OS/kernel interrupts or block multi-core scaling. Document exact affinity, CPU topology, and baseline when comparing runs.

On shared production hosts, altering process priority, governors, or disabling SMT is not a "harmless" diagnostic tweak. Adjust only in authorized environments with a rollback plan; otherwise document the experimental limitation.

## 11. Containers and VMs: Visible Resources Do Not Equal Usable Resources

This is a classic reason Java benchmarks shift between laptops, CI/CD, and Kubernetes.

~~~text
Physical host:   many logical CPUs, abundant RAM
       |
       v
VM / hypervisor (may cap vCPUs)
       |
       v
Container / cgroups
  - cpu quota + period
  - allowed cpuset
  - cpu weight/shares
  - memory limit
       |
       v
JVM ergonomic view + process
       |
       v
GC/JIT threads, application pools,
heap sizing, and measured throughput
~~~

### 11.1. CPU quota, cpuset, and CPU weight are three distinct mechanisms

| Mechanism | General meaning |
|---|---|
| **cpuset** | Exact CPUs the task is allowed to execute on |
| **CPU quota** | Total CPU time granted per period; subject to throttling |
| **CPU weight/shares** | Relative priority weighting when groups contend for CPU |

Linux cgroup v2 example:

~~~text
cpu.max = "200000 100000"
~~~

This typically grants **200,000 microseconds of CPU time per 100,000-microsecond period**, averaging roughly **2 CPU cores**, without guaranteeing exclusive execution on two physical cores. `max` indicates no fixed quota under this controller, though cpuset, VM, or scheduler limits may still apply.

In cgroup v1, file names and layouts differ (e.g., `cpu.cfs_quota_us` / `cpu.cfs_period_us`); do not hardcode v2 paths across every container runtime.

### 11.2. How to interpret CPU throttling

Once a task exhausts its quota for the period, the kernel throttles it for the rest of the window even if host cores sit idle. Symptoms include:

- Lower throughput than expected from host CPU specs.
- Elevated or periodic p95/p99 latency spikes.
- Oversized thread pools raising CPU contention without adding quota.

Read appropriate throttle counters — e.g., `cpu.stat` in cgroup v2 provides `nr_throttled` and `throttled_usec`. Sample **at start and end of the window** and take deltas; never attribute lifetime container totals to a single benchmark.

Rising throttle counts point to quota pressure, yet do not prove quota caused all slowness. Inspect concurrency, CPU usage, GC, and wall time together.

### 11.3. Memory limits, heap, and OOM

A cgroup memory limit can include off-heap process memory, page cache, and kernel accounting depending on kernel/configuration. Record:

- Effective memory limit.
- JVM heap maximum and committed/used.
- RSS/working set and native/off-heap memory when investigating.
- Memory pressure, swap, and OOM-kill events if any.

JVM container-limit detection depends on version and flags. Never assume `-Xmx8g` is safe on a 64 GB host if the container cap is lower.

### 11.4. VMs and virtual CPUs

In virtual machines, a `vCPU` does not equal a dedicated physical core. Hypervisors can oversubscribe CPUs; an 8-vCPU VM may compete with noisy neighbors. Hardware PMU counters and NUMA topology may also be hidden or virtualized.

When running benchmarks across cloud instance types, record instance/CPU models and allocation specs where permitted. **Never assume identical hardware solely from matching vCPU and RAM counts.**

## 12. Workload and Harness Are Also Part of the "Environment"

Measurement discrepancies often come purely from the harness rather than JVM or hardware. Record:

| Field | Example |
|---|---|
| Benchmark version/commit | `counter-kernel-v4` |
| Unit of work | One invocation processes 200,000 events |
| Input generator and seed | `generator-v2, seed=42` |
| Distribution ratios | 75% hot keys, 65% active |
| Data sizes | Rows, bytes, working set |
| Reset policy | Copy baseline before each invocation |
| Warm-up | Iteration/time settings and input pattern |
| Measurement mode | Average time, throughput, sample time |
| Forks and threads | JVM process count, threads per run |
| Profiler/instrumentation | JFR, GC logging, `perf` enabled or disabled |
| Correctness | PASS against independent oracle |

### 12.1. An often-skipped question: what is one "op"?

A benchmark method processing 100,000 rows differs from one processing 1 row, even though both report `ns/op`. Clarify when reporting:

~~~text
1 operation = process 100,000 rows x 1 pass;
all rows were prevalidated;
working data reset outside timed body;
no serialization/network I/O included.
~~~

To compute rows/s:

\[
\mathrm{rows/s}
= \frac{\mathrm{rows/op}\times\mathrm{ops}}
        {\mathrm{elapsed\ seconds}}.
\]

This formula is valid only when `rows/op` is genuinely equivalent without silently skipped rows. For filtered batches, report **rows visited**, **rows accepted**, and work done when variants share identical semantics.

### 12.2. Seeds and reset policies are mandatory

Random fixtures can yield different cache-miss counts across seeds. If A uses seed 1 and B uses seed 2, the runs are no longer matched A/B trials. If an algorithm mutates input/working state without resetting, subsequent invocations run a different workload.

Specify:

- Is input immutable or mutable, and who owns buffers?
- Does reset happen per invocation, per iteration, per trial, or is it an unreset stateful sequence?
- Does reset sit inside or outside timed regions?
- Is any dataset shared between A and B?
- Are outputs verified after both warm-up and measurement?

**Recording exhaustive JVM flags cannot rescue a benchmark with mismatched workloads.**

## 13. Java 17: Allowlist-Based Safe JVM Metadata Snapshot

`EnvironmentSnapshot.java` prints a focused set of useful properties without dumping all JVM system properties or environment variables. It uses standard Java 17 APIs with no external dependencies.

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.lang.management.RuntimeMXBean;
import java.time.Instant;
import java.util.List;
import java.util.stream.Collectors;

public final class EnvironmentSnapshot {
    private EnvironmentSnapshot() {}

    private static void print(String key, Object value) {
        // Prevent newlines from breaking key=value formatting.
        String text = String.valueOf(value)
            .replace('\n', ' ')
            .replace('\r', ' ');
        System.out.println(key + "=" + text);
    }

    private static void property(String key) {
        print(key, System.getProperty(key, "unknown"));
    }

    // Keep only clearly relevant, syntax-checked flags.
    // Never log arbitrary -Dsecret or -Xlog:path flags verbatim.
    private static boolean isAllowedArgument(String arg) {
        return arg.matches("-Xms[0-9]+[kKmMgG]?") ||
               arg.matches("-Xmx[0-9]+[kKmMgG]?") ||
               arg.matches("-XX:(\\+|-)(UseG1GC|UseZGC|UseParallelGC|UseSerialGC|UseCompressedOops)") ||
               arg.matches("-XX:ActiveProcessorCount=[0-9]+") ||
               arg.matches("-XX:MaxRAMPercentage=[0-9]+(\\.[0-9]+)?");
    }

    public static void main(String[] args) {
        RuntimeMXBean runtime =
            ManagementFactory.getRuntimeMXBean();
        MemoryUsage heap =
            ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

        print("snapshotUtc", Instant.now());
        property("java.version");
        property("java.vendor");
        property("java.vm.name");
        property("java.vm.vendor");
        property("java.vm.version");
        property("java.runtime.name");
        property("java.runtime.version");
        property("os.name");
        property("os.version");
        property("os.arch");

        print("runtimeVersion", Runtime.version());
        print("jvmUptimeMs", runtime.getUptime());
        print("jvmVisibleProcessors",
              Runtime.getRuntime().availableProcessors());
        print("heapUsedBytes", heap.getUsed());
        print("heapCommittedBytes", heap.getCommitted());
        print("heapMaxBytes", heap.getMax());

        List<String> selected = runtime.getInputArguments()
            .stream()
            .filter(EnvironmentSnapshot::isAllowedArgument)
            .sorted()
            .collect(Collectors.toList());
        print("reviewedVmArguments", selected);

        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            String prefix = "gc." + gc.getName() + ".";
            print(prefix + "collections", gc.getCollectionCount());
            print(prefix + "collectionTimeMs",
                  gc.getCollectionTime());
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 EnvironmentSnapshot.java
java EnvironmentSnapshot
~~~

Output format:

~~~text
snapshotUtc=<actual UTC>
java.version=<JDK version>
java.vendor=<vendor>
java.vm.name=<VM name>
...
jvmVisibleProcessors=<JVM count>
heapUsedBytes=<bytes>
heapCommittedBytes=<bytes>
heapMaxBytes=<bytes or -1 if undefined>
reviewedVmArguments=[...]
gc.<collector>.collections=<count or -1 if unavailable>
~~~

**This captures metadata of the JVM running `EnvironmentSnapshot` itself**, which may differ from the benchmarked or service JVM. To capture the target environment accurately, embed snapshot logic inside the **benchmark process itself** at defined times or query the target PID via authorized tools/JMX.

### 13.1. What the example intentionally avoids

- Never dumps all `System.getenv()`: may expose secrets.
- Never prints full `ManagementFactory.getRuntimeMXBean().getInputArguments()`: `-D...` flags may carry credentials.
- Never guesses host physical cores or NUMA from `availableProcessors()`.
- Never claims `getHeapMemoryUsage().getMax()` is the container memory limit.
- Never assumes all GC beans report count/time; `-1` can mean unavailable.
- Never infers effective collector solely from startup flag names; verify via GC MXBeans, logs, or runtime VM flags.
- Never captures stack traces, classpaths, `user.home`, or full process command lines unnecessarily.

Real JMH runs must also record **configuration for every fork**. Running a helper outside the benchmark reports only the helper's environment, not proof that benchmark forks matched.

### 13.2. Reading heap metrics properly

`heapUsedBytes`, `heapCommittedBytes`, and `heapMaxBytes` are three distinct quantities:

- **Used:** heap currently occupied per the MXBean at read time.
- **Committed:** memory currently committed by the JVM for the heap.
- **Max:** upper heap bound reported by the bean, potentially undefined.

These fluctuate over time; start/end snapshots can miss spikes in between. Investigating memory spikes requires sampling, GC logs/JFR, or profilers alongside process/container memory metrics.

### 13.3. Caveat on flag parsing

The example allowlist recognizes only a tiny subset of simple flag syntaxes. A flag absent from the list **does not mean** it is inactive; it may come from defaults/ergonomics, another mechanism, or lie outside the allowlist. Confirm effective configuration using `VM.flags` or JVM logs from the target process.

## 14. Gathering OS Information by Platform

Java exposes only part of the hardware picture. CPU topology, affinity, quotas, and NUMA require OS tools **when authorized**.

### 14.1. Linux: common read-only commands

~~~bash
# Kernel version and architecture, without printing full hostnames.
uname -srm

# CPU model, topology, caches/NUMA if provided.
lscpu

# Logical CPU, socket/core/node mapping if supported.
lscpu --extended=CPU,SOCKET,CORE,NODE,ONLINE

# Host/procfs memory pressure view.
free -h

# NUMA topology if numactl is installed.
numactl --hardware
~~~

Minimal container images may lack these tools, or they may describe the **host** rather than process resource limits. Never use `lscpu` alone to infer cgroup CPU quotas.

For a target process with known PID:

~~~bash
# Replace <PID> with the authorized benchmark JVM's PID.
taskset -pc <PID>
grep '^Cpus_allowed_list' /proc/<PID>/status
~~~

`/proc/<PID>/status` and `taskset` describe affinity/allowed CPUs from related views; namespaces and permissions can restrict visibility. Do not accidentally read `/proc/self/status` of your shell and mistake it for the benchmark JVM's affinity.

On systems using **cgroup v2** with accessible files:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

Note that a process's cgroup path may lie in a **sub-branch** or be remapped by mount namespaces; files under `/sys/fs/cgroup` reflect the target process only when matching its actual hierarchy. On cgroup v1, inspect the corresponding controller names and paths; never assume a missing file means "unlimited."

### 14.2. Windows PowerShell: useful fields

~~~powershell
# Capture only fields useful for diagnostics.
Get-CimInstance Win32_OperatingSystem |
  Select-Object Version, BuildNumber, OSArchitecture

Get-CimInstance Win32_Processor |
  Select-Object Name, NumberOfCores,
                NumberOfLogicalProcessors, MaxClockSpeed

# Replace with the target JVM process PID.
$targetPid = 12345
Get-Process -Id $targetPid |
  Select-Object ProcessName, Id,
                ProcessorAffinity, WorkingSet64, CPU
~~~

Here `CPU` on `Get-Process` typically reports **total cumulative CPU seconds**, not current CPU%; `WorkingSet64` is point-in-time working set, not a memory limit. `MaxClockSpeed` from WMI/CIM is also not instantaneous clock under turbo or throttling.

Windows Job Objects, VMs, or orchestration caps require dedicated tooling to inspect limits. Never assume host `NumberOfLogicalProcessors` equals available vCPUs/quota for the JVM.

### 14.3. Do not mutate the environment while collecting

The read-only inspection commands above have minimal impact, whereas commands changing governors, affinity, power plans, NUMA policies, BIOS settings, or disabling SMT **alter experimental conditions**. Never run them merely to "clean up" numbers without authorization and a plan.

When an experiment intentionally pins CPU affinity, record **before/after** config and keep A/B runs identical.

## 15. JMH: Recording Full JVM Benchmark Conditions

JMH measures JVM microbenchmarks with explicit warm-up, forks, measurement iterations, and parameters. Still, JMH cannot detect when two implementations receive different inputs or when one skips business logic.

### 15.1. Example JMH harness

~~~java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Fork(3)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Threads(1)
public class SumColumnsBench {
    @State(Scope.Thread)
    public static class Data {
        @Param({"1024", "131072", "1048576"})
        public int n;

        @Param({"11", "29"})
        public long seed;

        int[] values;

        @Setup(Level.Trial)
        public void setup() {
            java.util.SplittableRandom random =
                new java.util.SplittableRandom(seed);
            values = new int[n];
            for (int i = 0; i < n; i++) {
                values[i] = random.nextInt(0, 100);
            }
        }
    }

    @Benchmark
    public long sum(Data d) {
        long total = 0;
        for (int v : d.values) total += v;
        return total;
    }
}
~~~

This snippet **requires JMH dependencies and build configuration**; it will not compile standalone with plain `javac` without libraries. Returning `total` ensures the harness consumes the output. `Data.values` is read-only so no per-invocation reset is needed; benchmarks that mutate arrays must maintain working copies/resets.

### 15.2. Which harness parameters to record?

- JMH version and build/execution mode.
- JDK/VM version of the **forked JVMs**.
- `@BenchmarkMode` and time/throughput units.
- Fork count, warm-up iterations/duration, measurement iterations/duration.
- Thread count, `@State` scope, and all `@Param` values.
- Fork JVM flags and pass-through JMH options if any.
- Active profilers (`-prof gc`, JFR, `perf`).
- Output verification against an oracle prior to reading performance scores.

**Illustrative** CLI invocation (adjust JAR and class names per project):

~~~bash
java -jar benchmarks.jar SumColumnsBench -f 3 -wi 5 -i 5 -t 1
~~~

**Warning:** not all CLI options appear in annotations; log exact CLI commands, JMH config, and fork JVM settings. Changing `-jvmArgs`, heap, or GC across runs invalidates comparisons.

### 15.3. Reading JMH units accurately

If JMH reports `us/op`:

~~~text
sum, n=1024       : X us/op
sum, n=1048576    : Y us/op
~~~

`X` and `Y` are placeholders; comparing per-element throughput requires knowing `n` per invocation. Never read `Y > X` as code getting "worse" at larger input: each operation processes vastly more elements.

To compare per-row efficiency, derive `ns/element` or `elements/s`, while still accounting for cache working sets and fixed overhead (normalizing per element can mask batch effects).

## 16. Capturing JVM Traces During Measurement Windows: JFR, `jcmd`, and GC Logs

A flag snapshot describes **configuration**, while JFR and GC logs show **what actually happened**. On JDKs supporting Java Flight Recorder, record enabled events over a matching window.

### 16.1. Which questions does JFR answer?

Examples:

- Did GC pauses or safepoints occur during slow iterations?
- Did hot-path allocations increase?
- Was there significant lock contention or thread parking?
- Which CPU methods/hotspots stood out?
- Did JIT compilation happen inside the measurement window?
- Were I/O blocking or OS scheduling delays involved?

JFR is a **sampling/event-tracing tool**; event settings and stack depth determine captured data, and not all events are enabled by default. CPU stack samples do not trace every executed instruction.

### 16.2. Example `jcmd` usage against a verified PID

~~~text
jcmd <PID> VM.version
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info

# When authorized, JFR-supported, and path/permissions reviewed:
jcmd <PID> JFR.start name=diagnostics settings=profile
jcmd <PID> JFR.dump name=diagnostics filename=/safe/path/diag.jfr
jcmd <PID> JFR.stop name=diagnostics
~~~

Commands are illustrative for `jcmd`/JFR-capable JVMs. Check exact event/command names, permitted paths, and retention policies on the active runtime. Do not run `settings=profile` on sensitive production systems without assessing overhead, file size, and privacy.

### 16.3. Instrumentation effects: the observer can alter measurements

Profilers capturing stacks, allocations, locks, or hardware counters can:

- Consume CPU, buffers, and I/O.
- Shift cache footprints and scheduling.
- Alter GC and memory allocation behavior.
- Heat different code paths or change compiler profiles.

Run at least two variants when investigating bottlenecks:

1. **Uninstrumented baseline** for reference timings.
2. **Diagnostic run with JFR/profiler** under equivalent workload.

Compare the gap to gauge overhead; if profiling shifts timings sharply, treat traces qualitatively rather than quoting diagnostic timings as baseline performance.

### 16.4. Record timestamps cleanly enough to correlate

Save UTC start/end of benchmarks alongside timestamps of JFR files, GC logs, CPU/cgroup metrics, and `forkId`. Across parallel forks, bind each trace to its exact process/run. Mixing fork A's GC log with fork B's throughput ruins diagnosis even when both logs are valid individually.

## 17. Linux `perf` and Hardware Counters: Conditional Interpretation

On Linux systems configured to permit performance events, `perf` collects counters such as cycles, instructions, cache misses, and branch misses.

Illustrative example requiring a valid PID and permissions:

~~~bash
# Collect stats over a 30-second window for the target process.
perf stat -e cycles,instructions,cache-misses,branch-misses \
  -p <PID> -- sleep 30
~~~

Not every CPU, kernel, or container exposes these counters. In virtualized environments or restricted `perf` settings, the tool may report unsupported or permission denied. Never weaken host security policies merely to benchmark unless explicitly authorized.

### 17.1. Three issues when reading counters

**(1) Multiplexing:** requesting more events than hardware counter registers forces time-sharing/scaling. Record `running/enabled` percentages and profiler warnings.

**(2) Attribution:** process/thread, whole-host, and cgroup counters differ in scope. Whole-JVM CPU cycles include GC/JIT threads, not just application kernels.

**(3) Cache-miss semantics:** generic `cache-misses` does not count identical miss types or cache levels across microarchitectures. Never compare raw numbers across differing CPUs without checking exact event definitions.

### 17.2. Bounded analysis example

Suppose a valid experiment measures:

| Metric | AoS | SoA |
|---|---:|---:|
| Time/op | 14 ms | 10 ms |
| Instructions/op | 90 M | 65 M |
| Cache misses/op | 6 M | 3 M |

**These are hypothetical numbers**, not real test results. They are **consistent with** SoA cutting indirection and cache misses, yet still do not prove cache misses were the sole cause because instruction counts also dropped. Strengthen evidence via working-set sweeps, profiles, and output equivalence checks.

### 17.3. Memory bandwidth also requires proper scope

When kernels scan gigabytes rapidly, they may approach memory-bandwidth limits. Still, `logical bytes read` does not equal `DRAM bytes transferred` because of cache hits, prefetching, write-allocate, and sibling host workers.

With memory-controller counters, verify whether scope is **whole-socket or per-process**. Host-level counters cannot assign all DRAM traffic solely to one JVM when other processes run concurrently.

## 18. Collecting Metadata at Three Points to Catch Runtime Changes

Start-of-run metadata alone cannot explain mid-run anomalies. Separate three checkpoints:

~~~text
T0: BEFORE
  - commit and fixture checksum
  - effective JVM flags
  - affinity, quota, memory limits
  - OS/JDK/CPU fingerprint
              |
              v
T1: DURING
  - benchmark operations/s, latency
  - GC/JIT/JFR or profiler as needed
  - cpu.stat, memory pressure, clock/thermal if available
  - timestamps/forkId to align data
              |
              v
T2: AFTER
  - correctness and output checksum
  - delta counters (GC, cgroup throttling)
  - dynamic env/flag changes if any
  - resource state and trace summary
~~~

### 18.1. Why cumulative counters must be read as deltas

GC and `cpu.stat` counters accumulate since process/container start. If you read:

~~~text
before: nr_throttled = 2,000
after:  nr_throttled = 2,050
~~~

then the benchmark window saw **50 throttled periods** within that counter's scope, **not 2,050**. Example numbers are illustrative. Ensure both readings come from the same cgroup/process; if a process restarted or counters reset/overflowed, simple subtraction fails.

Standard formula:

\[
\Delta C = C_{\mathrm{after}} - C_{\mathrm{before}}.
\]

For percentages or rates, also record **measurement duration**, operation counts, and counter definitions. Never divide `throttled_usec / elapsed_usec` and call it "percentage of time the process was throttled" across all multi-core setups: counter semantics depend on cgroup controllers and workloads.

### 18.2. Bind timestamps to exact processes/forks

When JMH runs three forks, each fork is an independent JVM process. Never use fork 1's GC log to explain fork 3's sample.

Record:

- `runId`, `forkId`, PID (if permitted), and UTC start/end intervals.
- Fixture ID and parameter set.
- Trace/log paths bound to each run.
- Instrumentation active state and sampling timestamps.

Asynchronous logging systems may lag actual events when flushing to disk. Use event timestamps recorded by the tool rather than file upload times.

### 18.3. Sampling plans must serve hypotheses

| Question | Suggested metrics | Frequency/scope |
|---|---|---|
| Is CPU throttling hitting slow bursts? | `cpu.stat` before/after and time series if available | Benchmark window/period |
| Do GC pauses overlap latency spikes? | GC logs / JFR GC events | Per-event timestamps |
| Did CPU clock drop as hardware warmed? | Clock/thermal/power telemetry | Series across warm-up and measurement |
| Did working set outgrow LLC? | Cache-miss counters, size/memory traffic | Per size/parameter |
| Is JIT still unstable? | Warm-up curves, compilation events | Per iteration/fork |
| Do A/B share flags and quotas? | Startup/effective manifests | Before each fork |

Over-sampling adds overhead; under-sampling misses short spikes. Pick resolution matching the target event's timescale.

## 19. Systematic A/B Environment Diffing

When benchmark numbers shift, do not diff raw outputs from memory. Build a **difference table**:

| Category | Run A | Run B | What to investigate |
|---|---|---|---|
| Commit | `abc123` | `abc123` | Identical source code |
| Fixture hash | `F1` | `F1` | Identical input data |
| JDK | Vendor X 17.x build A | Vendor X 17.x build B | Did JIT/GC change? |
| GC | G1 | G1 | Do effective flags differ? |
| Heap max | 4 GiB | 4 GiB | Same live set / GC behavior? |
| JVM-visible CPUs | 8 | 2 | Container/quota/affinity change? |
| CPU quota | Unlimited | 2 CPU average | Throttling present? |
| CPU model | Model A | Model A | Same host class, clock may still differ |
| Threads | 8 | 8 | Oversubscribed at quota 2? |
| Result | 10 ms/op | 22 ms/op | Where is the 12 ms gap? |

**This table is hypothetical**, not real measurements. It prioritizes investigating quota/threads before editing code. Even then, do not conclude quota **definitely** accounts for all 12 ms without measuring throttling, saturation, and other variables.

### 19.1. Categorize differences by impact likelihood

1. **Workload mismatch:** size, seed, active ratio, actual iterations, or outputs. Invalidates direct comparison; fix first.
2. **JVM/configuration mismatch:** vendor/build, GC, heap, `ActiveProcessorCount`, JIT flags.
3. **Resource mismatch:** CPU quota/affinity, vCPU class, memory limits, NUMA.
4. **Runtime state mismatch:** GC/JIT events, thermals, OS load, page faults, throttling.
5. **Instrumentation mismatch:** JFR/`perf` enabled on one run only.
6. **Statistical variance:** overlapping spread/noise requiring more data before concluding.

Finding one differing manifest field does not automatically prove a single root cause. **Environment diffs generate hypotheses**; controlled experiments verify them.

### 19.2. Prioritize discrepancies that invalidate comparisons

If output checksums differ or one variant skips 30% of rows, the A/B run is **invalid** regardless of JDK or CPU. If one run carries heavy profiler overhead while the other does not, never compare them as equal baselines.

Quick triage checklist:

~~~text
Correctness FAIL? -> halt timing comparisons, fix semantics.
Fixture/op mismatch? -> regenerate matched workloads.
JVM flags/build differ? -> run controlled matches, check effective values.
Quota/affinity differ? -> compare effective resources and throttling.
GC/JIT/thermal differ? -> collect time-series traces/counters.
Noisy numbers? -> add samples/forks, inspect background load.
~~~

### 19.3. Never fit hypotheses to a favored optimization

If an author favors SoA, every difference easily gets blamed on "AoS cache misses." Yet if the SoA run also got a larger `-Xmx` and higher CPU quota, layout impact was never isolated.

**Prioritize falsification tests:** revert one factor while holding all others fixed to see if the gain disappears. Compare layouts under matching environments and workloads; if testing across different machines, treat machine as an explicit study axis rather than a matched pair.

## 20. Five Illustrative Diagnostic Cases

### 20.1. Case A — High p99 latency yet nearly identical mean throughput

Hypothetical:

~~~text
Run A: p50=4ms, p99=20ms, throughput=10k req/s
Run B: p50=4ms, p99=75ms, throughput=9.8k req/s
~~~

Figures are completely **hypothetical**. Hypotheses to test:

- B has GC pauses/safepoints overlapping p99.
- B hits periodic container CPU throttling.
- B suffers lock contention with more threads than CPU capacity.
- B hits I/O stalls, page faults, or scheduler outliers.

**Workflow:** hold workload and concurrency equal; check effective GC/heap/quotas; align latency timestamps with GC/cgroup counters. Even if GC pauses overlap spikes, check **how much** of the spike they explain and whether GC stems from allocations/heap or external overload.

**Avoid:** blindly raising heap size just from seeing high `p99`. Bigger heaps can shift GC behavior or trigger container OOM kills.

### 20.2. Case B — Adding workers fails to raise throughput

Hypothetical:

~~~text
Host shows 32 logical CPUs.
JVM visible processors = 4.
Container cpu.max equals 2 cores.
Benchmark increases threads from 2 to 8.
Throughput stays nearly flat; cpu.stat throttling jumps.
~~~

Primary hypothesis is **CPU quota saturation**, likely compounded by scheduling overhead. Yet that alone does not prove the algorithm is optimal or the CPU model weak.

Check:

1. `cpu.max`, `cpu.stat` deltas, and process affinity/cpuset.
2. CPU utilization and thread states.
3. Whether allocation/GC threads compete with app threads for quota.
4. Throughput on identical code under a raised quota **in an authorized test environment**.

If raising quota increases throughput and cuts throttling, evidence supports the hypothesis. Otherwise, inspect memory bandwidth, lock contention, or other limits.

### 20.3. Case C — SoA clearly wins at large `N` yet not at small `N`

Hypothetical:

~~~text
N=1,000:      AoS ≈ SoA
N=100,000:    SoA appears faster
N=5,000,000:  SoA significantly faster
~~~

This could reflect **working set exceeding cache**, fewer pointer traversals, or smaller object footprint. Alternatively:

- AoS allocation/setup sat inside the timer while SoA's did not.
- The two variants touched different field sets.
- One variant failed to consume outputs, letting the compiler skip work.
- CPU clocks/throttling shifted with measurement order.

Experimental controls:

- Identical logical particles and x/y equations.
- Identical timer boundaries and math operations.
- Output checked against reference oracle.
- Also measure bytes/op, GC, and hardware counters if available.
- Compare **kernel-only** and **conversion + kernel** using realistic reuse counts.

Never plot "% faster" without reporting cache sizes, data sizes, CPU model, and JVM flags.

### 20.4. Case D — Benchmark slows after a JDK upgrade

Given identical commit and fixture, moving from JDK build A to build B slows a kernel by 8%. Possibilities:

- JIT compilation/inlining/vectorization changed.
- Default GC/heap/CPU ergonomics changed for the environment.
- Warm-up duration is now too short for the new runtime.
- CPU clocks, background load, or OS/container image also changed.
- JMH/harness or bytecode target differed.

**How to check:** run matched trials on the same host/affinity/quota per JDK with identical flags/harness/fixtures; use multiple forks and check correctness and effective flags. Then profile compilation/JIT, GC, and cache behavior. Before claiming "the JDK upgrade caused a regression," rule out all co-varying changes.

### 20.5. Case E — Zero-allocation variant still has high RSS

Suppose a kernel uses direct buffers or pools to slash heap allocations, yet process RSS increases. There is no contradiction:

- Direct/off-heap buffers consume off-heap memory.
- Pools retain buffers long-term.
- The JVM still holds committed heap, code cache, and thread stacks.
- The OS may include resident pages/page cache in RSS definitions.

Measure heap, direct/native memory, peak RSS, and buffer lifetimes on the same workload; never point to fewer GC pauses as proof that total RAM usage improved.

## 21. Falsification Experiments and Controlling Variables

Sound diagnostics follows a chain:

\[
\text{Hypothesis}
\rightarrow \text{Testable prediction}
\rightarrow \text{Experiment}
\rightarrow \text{Evidence}
\rightarrow \text{Bounded conclusion}.
\]

Example hypothesis: "B is slow due to a 2-core cgroup CPU quota while running 8 threads."

**Testable prediction:** running identical code, input, and JVM under a higher quota in an authorized environment lowers throttling and raises throughput. If throughput stays flat or memory bandwidth saturates, the quota hypothesis alone is insufficient.

### 21.1. Avoid changing multiple variables at once

Never simultaneously:

- Upgrade the JDK,
- Switch G1 to ZGC,
- Increase heap,
- Change CPU instance type, and
- Rewrite AoS into SoA,

and attribute the entire result to layout. Factorial designs work when studying interactions deliberately, provided you plan the experimental matrix and corresponding statistical analysis.

### 21.2. Matched A/B under identical conditions

A workable control protocol:

1. Use the same benchmark harness commit, differing only in kernel A vs. B.
2. Keep seed, fixture hash, input size, and constraints fixed.
3. Keep JVM build/flags/heap/GC and CPU affinity/quota fixed.
4. Keep warm-up, measurement mode, forks, and thread counts fixed.
5. Alternate A/B run order across blocks or forks where feasible.
6. Verify outputs before comparing speeds; add diagnostics when investigating.

When benchmarks involve both heap/GC and kernel work, run **two separate experiments**: one timing the kernel on pre-built data, and one timing end-to-end with allocation/resets. Never shrink work scope after seeing a variant underperform expectations.

### 21.3. Hardware changes are a variable, not a bug

A DOP design may shine on large-cache CPUs yet lose on bandwidth-starved machines. Intentionally running a hardware matrix can reveal this:

| Machine | A | B | Question |
|---|---|---|---|
| Small CPU cache | Measure A | Measure B | Does layout hit memory limits earlier? |
| Large CPU cache | Measure A | Measure B | How long does working set stay cache-resident? |
| Multi-socket NUMA | Measure A | Measure B | How do first-touch and affinity affect runs? |
| Low container CPU quota | Measure A | Measure B | Do gains hold under quota caps? |

Group results by environment; never collapse measurements across disparate hardware/configurations into a single universal speedup.

## 22. Statistics and Evidence Quality

One fast run and one slow run rarely suffice for small differences. Record:

- Independent forks / processes count.
- Iterations and samples per configuration.
- Mean/median matching the chosen benchmark mode.
- Spread metrics: min/max, standard deviation, percentiles, or confidence intervals where appropriate.
- Any drift over time or outliers coinciding with GC/throttling.
- Effect size relative to noise.

### 22.1. Illustrative report example, not real measurements

| Run | Median time/op | Range across forks | Correctness | Diagnosis |
|---|---:|---:|---|---|
| A | 12.0 ms | 11.6–12.5 ms | PASS | Baseline |
| B | 11.8 ms | 11.2–12.6 ms | PASS | Small diff, overlapping distributions |
| C | 8.0 ms | 7.8–8.3 ms | PASS | Clear gap needing condition verification |

There is insufficient evidence to claim B beats A significantly when variance dwarfs the gap. C shows an interesting improvement, yet A/C must still be verified for matching environment, workload, and instrumentation before crediting code.

### 22.2. Express ratios and units unambiguously

For the same operation, units, and timings:

\[
\mathrm{speedup}_{B/A}
= \frac{T_A}{T_B}.
\]

If `T_A = 12 ms` and `T_B = 8 ms`, the ratio is **1.5×** (B finishes in two-thirds of A's time). Avoid vague phrasing like "50% faster in time": duration dropped by **33.3%**, while ideal throughput on identical work rose **50%**.

For throughput, bigger is better; for latency/time, smaller is better. Never invert formulas when combining both metric types.

### 22.3. Confidence intervals cannot rescue biased designs

An estimate with tiny statistical error can still suffer **systematic bias**:

- A always runs after a full GC; B always runs with warm caches.
- A performs more work than B.
- One variant runs under a smaller CPU quota.
- Fixtures differ across runs.

Fix design flaws **before** computing intervals or collecting large sample counts.

## 23. Security and Privacy When Collecting Environment Metadata

Technical metadata is not always benign. Details easily leaked by accident include:

- `-Dpassword=...`, `-DapiKey=...`, and tokenized CLI arguments.
- Environment variables carrying secrets, database URLs, or tenant details.
- `java.class.path`, `java.home`, working directories, and paths containing usernames.
- Hostnames, internal IPs, container IDs, cluster names, and production topologies.
- Thread dumps containing request/tenant names; strings/objects inside heap dumps.
- JFR stack traces or event metadata naming internal classes/methods.
- GC/JFR/perf files saved in world-readable directories or retained indefinitely.

### 23.1. Minimal, purposeful collection principle

A benchmark manifest usually needs only:

~~~text
java.version/build + vendor + VM name/version
GC collector + effective heap bounds
CPU model + logical/physical resources if known
CPU quota/cpuset + memory limit if applicable
OS/kernel build
benchmark config + seed + code revision
performance samples + relevant counters
~~~

You rarely need every network interface, full process command line, every environment variable, or a heap dump just to explain why one `for` loop ran slower.

### 23.2. Allowlists and redaction at the source

Best practice is **never collecting** sensitive values rather than shipping them to storage and scrubbing later. When capturing long outputs for diagnostics is unavoidable:

1. Identify the owner and access scope.
2. Audit command lines, arguments, system properties, and paths.
3. Redact before files leave the secure host/boundary.
4. Protect temporary files and enforce retention limits.
5. Document redacted fields so missing data is never mistaken for zero.

Keyword-based redaction looking only for "password" misses many secrets. **Allowlisting** shrinks exposure far more reliably.

### 23.3. Pseudonymous metadata and fingerprints

To compare two environments without leaking hostnames, generate a fingerprint from **normalized safe fields** such as JDK build + CPU model + GC + quota tier. Keep in mind:

- Fingerprints do not replace readable fields needed to **explain** differences.
- Hashing a predictable hostname or secret ID does not safely anonymize it.
- When a fingerprint changes between runs, you still need to see which field changed.

Store both a reviewed human-readable manifest and, if helpful, a configuration fingerprint for grouping equivalent runs.

## 24. Common Diagnostic Mistakes Table

| Mistake | Why conclusions can fail | Fix |
|---|---|---|
| Recording only "Java 17" | Misses vendor/update/build | Record full runtime fingerprint |
| Checking shell `java -version` for server JVM | May point to a different JDK | Inspect target PID/process/fork |
| Recording only `-Xmx` in scripts | Misses effective heap/ergonomics | Verify runtime flags and heap |
| Treating `availableProcessors()` as physical cores | Can be logical or quota-adjusted | Log host/affinity/quota separately |
| Treating host `lscpu` as container CPU | Ignores cgroups | Check `cpu.max`/`cpuset`/`cpu.stat` |
| Assuming 8 vCPUs = 8 dedicated cores | VM may be oversubscribed | Record topology/instance and contention |
| Using host RAM as container memory limit | Container caps may be lower | Check `memory.max` and actual RSS |
| Treating `heapUsed` as full RSS | Ignores native/direct memory | Measure both heap and process memory |
| Using CPU base clock as real clock | Turbo/throttling/power scaling | Capture telemetry if needed; never hardcode |
| Seeing low IPC and blaming cache misses | Stalls have many causes | Inspect instruction counts/counters/workload |
| Skipping instruction semantics checks | Variants may do unequal work | Verify oracle and identical operations |
| Changing seed/size between A and B | Unmatched trials | Lock fixture/version |
| Not resetting warm-up state | Measurements process altered data | Reset per operation contract |
| Relying on one fork's result | Skewed by JIT/GC/noise | Multiple samples/forks |
| Always running A before B | Cache/thermal drift | Alternate order and record timestamps |
| Enabling JFR/`perf` only on variant A | Asymmetric measurement overhead | Compare uninstrumented baselines |
| Reading `cpu.stat` once and quoting total | Counter accumulates from boot | Take start/end deltas on same cgroup |
| Treating GC pauses as total GC cost | Concurrent GC and allocations cost CPU | Inspect CPU/allocations/pauses |
| Calling `System.gc()` to "cool CPU caches" | Unrelated to hardware CPU caches | Design controlled locality tests |
| Treating `cache-misses` identically across CPUs | Event semantics differ | Document CPU and event definition |
| Ignoring thread affinity and NUMA | Memory locality shifts | Record topology/first-touch policy |
| Merging all samples into one median across forks | Hides fork-to-fork variance | Keep per-fork raw stats and summaries |
| Pairing fork 1's JFR log with fork 3's samples | Evidence mismatched to run | Track `runId`/PID/timestamps |
| Reporting speedups from hypothetical examples | No real execution | Label examples clearly or measure |
| Logging full VM args/env | Risks secret leakage | Allowlist, redact, restrict access |
| Skipping benchmark condition logs | Unreproducible results | Save manifest + source/fixture fingerprint |

### 24.1. Different configs do not automatically cause different numbers

Two JVMs having one differing flag **does not prove** that flag explains performance. It may not affect the measured code path, or the runtime may never trigger that feature. Once a difference is spotted, state a **testable prediction** and verify in an isolated experiment.

### 24.2. Identical configs do not guarantee identical numbers

Two runs sharing the exact same manifest can still diverge due to:

- Scheduler/background-load noise.
- Heap page placement / NUMA first-touch.
- JIT compilation timing and GC events.
- Clock/power/thermal variation.
- Unrecorded dataset changes without checksum/version tracking.
- System memory pressure or I/O contention.

Hence a manifest is a **necessary condition**, not an absolute guarantee that all physical variables were controlled.

## 25. Workflow for Diagnosing an Anomalous Measurement

### Step 1 — Define the symptom and unit

Write a concrete question: "`updatePosition` rose from 6 to 9 ms for a 1-million-particle batch after changing runtime image," instead of "Java got slower."

`6 ms/op` and `9 ms/op` are illustrative phrasing examples; real numbers must come from saved runs. Confirm **each op** covers the exact same batch and update count.

### Step 2 — Verify output correctness

Compare canonical results, processed record counts, invariants, and side effects. If non-equivalent, **stop performance comparisons**.

### Step 3 — Lock workload and manifest

Record commit, generator version/seed, fixture hash, input shape, reset policy, JMH config, GC/JVM flags, and CPU/OS/cgroup metadata.

### Step 4 — Separate static and dynamic differences

Static: JDK build, code commit, CPU model, cgroup quota, heap options.

Dynamic: JIT warm-up, GC pauses, CPU clock, thermals, throttle events, background load, thread migrations.

### Step 5 — Collect targeted evidence

If suspecting memory:

- Compare working-set bytes, allocations, and GC.
- Inspect heap/RSS and cache counters if available.
- Sweep data sizes to spot cache-hierarchy steps.

If suspecting CPU quota:

- Check cpuset/`cpu.max`, `cpu.stat` deltas, utilization, and concurrency.

If suspecting JIT:

- Compare JDK builds/effective flags, warm-up curves, multiple forks, and compilation diagnostics.

If suspecting locks/contention:

- Inspect thread states, lock events/profilers, and ownership partitioning.

### Step 6 — Run a falsification experiment

Change only the single suspect factor in an authorized test environment. If adjusting quota shifts results as predicted while all else stays fixed, the hypothesis gains strong support.

### Step 7 — Conclude within measured bounds

Write:

> "Under workload `N`, JVM build X, and CPU quota Y, variant B achieved lower time/op than A across measured forks. Profiling data aligns with fewer cache misses; we have not fully separated instruction-count effects from cache warm-up."

Never write:

> "SoA is always faster because of cache."

### Step 8 — Archive artifacts and lessons

Save the security-reviewed manifest, raw samples, correctness report, authorized profiler traces, environment diff, and testable conclusion. When code or generators change, create a new run/version instead of overwriting prior records.

## 26. Practice Exercises

### Exercise A — Incomplete report

A report states: "On Java 21, 8 CPUs, approach B took 0.8 ms and A took 1.0 ms." List at least **ten missing fields** required to reproduce/interpret the result, categorized across workload, JVM, hardware, and OS/container.

**Pass criteria:** goes beyond vendor/heap; includes unit of work, seed/fixture, GC, CPU quota/affinity, warm-up/forks, and correctness checks.

### Exercise B — Recording effective JVM state, not just startup flags

In an authorized Java 17 project, run `EnvironmentSnapshot`, then inspect the target PID using `jcmd`/OS tools. Compare which fields appear in the helper vs. which require `jcmd` or OS utilities.

**Pass criteria:** distinguishes helper process from benchmark JVM; never logs raw VM args containing secrets; never infers effective collector solely from launch scripts.

### Exercise C — Cgroup CPU quota and throughput

Suppose the host has 16 logical processors, container `cpu.max = "200000 100000"`, JVM reports `availableProcessors = 2`, and the workload spawns 8 threads. Explain all three numbers and design measurements proving CPU throttling had an impact.

**Pass criteria:** quota equals ~2 cores on average, not two exclusive physical cores; uses `cpu.stat` deltas and identical workload under authorized configuration changes.

### Exercise D — Analyzing GC and RSS

An implementation drastically cuts allocated bytes/op yet peak RSS climbs. Give at least four hypotheses and list metrics needed to distinguish them.

**Pass criteria:** considers direct/native buffers, retained heap, pools, thread stacks, and GC; never treats `heapUsed` as total memory.

### Exercise E — JMH metadata and reset

Design a benchmark for a kernel updating `int[] counters` so every invocation starts from the same baseline. Choose `@State`, `@Setup`, and `@Param`; explain why per-iteration setup fails when the benchmark method runs multiple times per iteration.

**Pass criteria:** resets at the right scope, separates timer boundaries from cache side effects, and verifies an output oracle before measuring.

### Exercise F — CPU cache and working-set size

With 1 million elements across four `float32` columns, compute total logical bytes vs. bytes for a kernel reading two columns. Sweep small/large `N` across AoS/SoA while recording cache/CPU metadata.

**Pass criteria:** computes 16 MB for four columns and 8 MB for two columns at 1M elements; does not call it measured DRAM traffic; verifies AoS/SoA compute identically.

### Exercise G — Finding differences across two manifests

Runs A and B share commit/fixture/JDK, yet A runs 8 threads under an 8-CPU quota while B runs 8 threads under a 2-CPU quota. B has higher latency.

**Task:** write the env diff table, hypothesis, testable prediction, and falsification experiment. Name at least one other cause that could coexist.

**Pass criteria:** does not treat quota as already proven; plans `cpu.stat`/CPU utilization checks alongside GC/lock-contention inspection.

### Exercise H — Matching JFR traces to benchmark forks

JMH runs three forks with separate GC/JFR traces. Design `runId`/`forkId` naming and timestamp tracking to pair every log with its exact sample. Explain why fork 1's trace alone cannot explain fork 3's score.

**Pass criteria:** accurate trace attribution, separates baseline vs. diagnostic runs, accounts for instrumentation overhead.

### Exercise I — Designing a falsification comparison

Compare two event-batching implementations on the same dataset. Intentionally change one controlled variable (e.g., `-Xmx`, quota, or working-set size) and re-measure. Build a table of method, metrics, and bounded conclusions.

**Pass criteria:** preserves correctness/seed, changes one controlled variable, uses multiple samples/forks, documents noise, and refuses unsupported speedup claims.

### Exercise J — Collecting metadata without leaking secrets

A JVM dump exposes `-Dpassword`, internal hostnames, and user file paths. Write an **allowlist manifest** keeping only fields needed for GC/JIT/locality diagnostics, and propose protection, retention, and auditing rules for temporary traces.

**Pass criteria:** does not merely search-and-replace "password"; avoids over-collecting upfront and keeps raw logs within authorized boundaries.

### Exercise K — Distinguishing variance from algorithmic change

Three forks of A take 11.6, 12.0, 12.5 ms/op; B takes 11.2, 11.8, 12.6 ms/op. State what **can** and **cannot** be concluded, and propose follow-up measurements.

**Pass criteria:** recognizes overlapping distributions and small sample size; refuses to declare B definitively faster; proposes condition checks, more samples/forks, and paired-difference analysis if paired.

## 27. Self-Assessment Checklist

- [ ] Understand that measurements depend on workload, JVM, hardware, and OS/container.
- [ ] Never call a timing difference an algorithmic difference before checking correctness.
- [ ] Record commit, generator/version, seed, data distribution, and fixture fingerprint.
- [ ] Define the `op` unit per benchmark and rows/bytes per invocation.
- [ ] Record reset policy and timer scope (kernel-only, reset+kernel, end-to-end).
- [ ] Separate observed, configured, derived, and hypothesized metadata.
- [ ] Know major JDK version is insufficient; capture vendor/update/build and JVM version.
- [ ] Never confuse shell JDK with the benchmarked JVM process/fork.
- [ ] Record effective heap/GC/flags rather than startup intent alone.
- [ ] Know `heapUsed`, `heapCommitted`, `heapMax`, and RSS are distinct.
- [ ] Inspect allocations, GC, safepoints, and native memory when relevant.
- [ ] Understand JIT warm-up and tiered compilation/deoptimization can cause variance.
- [ ] Never allow uncontracted state mutation across invocations.
- [ ] Never equate `availableProcessors()` with physical cores.
- [ ] Distinguish physical cores, SMT/logical CPUs, cpuset, and CPU quota.
- [ ] Check CPU affinity, clock/power/thermal state when analyzing large gaps.
- [ ] Connect RAM bandwidth/cache locality to AoS/SoA/ECS/SIMD.
- [ ] Estimate working set in bytes, not element counts alone.
- [ ] Never treat cache misses or IPC alone as complete root-cause proof.
- [ ] Account for NUMA locality/first-touch and false sharing with multiple threads.
- [ ] Recognize host CPU/RAM can differ from container/VM limits.
- [ ] Know how to read quota/period and `cpu.stat` deltas under cgroup v2.
- [ ] Recognize container memory limits can fall below heap + native needs.
- [ ] Record JMH mode, forks, warm-up, iterations, threads, params, and profilers.
- [ ] Never compare `ns/op` across unequal work units directly.
- [ ] Know JFR/`jcmd`/GC logs target exact PIDs and carry overhead/permissions.
- [ ] Keep an uninstrumented baseline when analyzing profiler overhead.
- [ ] Bind traces to exact `runId`/`forkId` and timestamps.
- [ ] Read cumulative counters as before/after deltas appropriately.
- [ ] Verify event semantics and support for hardware counters/`perf`.
- [ ] Keep multiple samples/forks and variance; never cherry-pick the fastest run.
- [ ] Diff environments systematically before forming causal hypotheses.
- [ ] Run falsification experiments with controlled single variables.
- [ ] Know narrow statistical error cannot rescue biased benchmark designs.
- [ ] Never collect full env vars/system properties/VM args containing secrets.
- [ ] Store manifests/logs in access-controlled storage with proper retention.
- [ ] Bound conclusions strictly to measured environments and workloads.

## Conclusion

**Recording JVM, hardware, and configuration environments to explain measurements** is the foundation of reproducible performance diagnostics. Latency and throughput numbers never exist in isolation from **source code, inputs, JDK/JVM builds, GC/JIT, heap, CPU/cache/NUMA, OS scheduling, and container limits**. Purposeful collection uncovers testable differences instead of crediting every shift to your favorite optimization.

In the spirit of DOP, define **standard workload and data contracts**, verify output equivalence, separate kernels from setup/resets, and bind environment manifests accurately to every fork's measurements. When discrepancies appear, inspect effective configurations, examine events inside the measurement window, and run falsification tests. Report speedups with **explicit conditions and uncertainty bounds**, protect sensitive metadata, and optimize layout, batching, SIMD, or GC/JIT only when grounded in representative workload evidence.
