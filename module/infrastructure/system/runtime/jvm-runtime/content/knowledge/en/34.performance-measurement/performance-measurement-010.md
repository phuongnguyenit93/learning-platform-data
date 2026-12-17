# Comparing JDK Versions, JVM Flags, and Machine Configurations Properly

When benchmarking Java, results can only be attributed to a change when remaining conditions are sufficiently equivalent. Two runs of identical source code with different JDK builds, garbage collectors, heap ergonomics, CPU quotas, or NUMA configurations can yield very different throughput and latency. Conversely, two seemingly identical launch commands can still resolve to different JVM defaults due to JDK, vendor, container detection, or hardware.

This lesson shows how to profile the environment, verify which configuration the JVM is actually running with, and design reproducible JDK/flag/machine comparisons. The focus is controlling the independent variable, recording defaults and ergonomics, separating runtime effects from hardware effects, and reporting results with inference limits. Scope covers HotSpot and common Java runtimes; exact flags must always be verified on the specific vendor/build in use.

## 1. Defining the comparison question

Before running benchmarks, state clearly which question you want to answer:

- Does the new JDK improve throughput/latency compared to the JDK running in production?
- Does a patch update fix a regression or alter GC/JIT behavior?
- Does G1, Parallel GC, ZGC, or Shenandoah suit this workload better?
- Does a JVM flag have an effect on its own, or only when combined with other flags?
- Does a new CPU/memory configuration improve the service, or do differences stem from quota/NUMA/frequency?
- Does the application utilize allocated CPU/memory when running inside a container?

Write a hypothesis with specific metrics and workloads. Example:

> With identical artifact, request mix, and container limits, JDK build B reduces p99 latency by at least 5% compared to build A without increasing error rate, RSS, or CPU cost per request.

A hypothesis must specify:

1. **Independent variable:** which JDK build, collector, flag, or machine configuration changes.
2. **Primary metric:** throughput, p99, CPU/request, allocation/request, startup, or memory.
3. **Guardrails:** error rate, timeouts, RSS, GC pauses, CPU throttling, and resource cost.
4. **Workload:** input mix, offered rate, concurrency, warm-up, and duration.
5. **Comparison conditions:** which variables stay fixed and which may vary.

Never change JDK, GC, heap size, CPU quota, and dependencies simultaneously and conclude a single factor caused the difference. If evaluating a bundled configuration upgrade, measure the bundle first, then run separate experiments to isolate individual causes.

## 2. Configuration layers affecting performance

A Java measurement is shaped by multiple layers:

```mermaid
flowchart TD
    A[Application artifact + dependencies] --> B[JDK distribution]
    B --> C[JVM implementation and defaults]
    C --> D[Runtime flags and ergonomics]
    D --> E[GC / JIT / heap / threads]
    E --> F[Observed application performance]
    G[OS / kernel / libraries] --> F
    H[CPU / memory / NUMA / firmware] --> F
    I[VM / container / cgroup limits] --> F
    J[Workload / data / dependencies] --> F
    K[Load generator / measurement method] --> F
```

| Layer | Information to record | Example impact |
|---|---|---|
| Application | Commit, artifact hash, dependencies, config | Bytecode, allocation, request mix, and library behavior. |
| JDK | Vendor, version, build, patch, architecture | Compiler, GC implementation, libraries, bug fixes, and defaults. |
| JVM flags | Heap, collector, JIT, GC, threads, logging | Ergonomics, pauses, throughput, memory footprint. |
| OS | Distribution, kernel, libc, limits, scheduler | Thread scheduling, memory mapping, I/O, and system calls. |
| Hardware | CPU model, microcode, cores, caches, NUMA, RAM | Instruction throughput, memory latency/bandwidth, frequency. |
| Virtualization | Hypervisor, instance type, vCPU, steal time | CPU scheduling and memory overhead. |
| Container | Image, runtime, cgroup quota, cpuset, memory limit | CPU throttling, heap sizing, OOM risk. |
| Workload | Input mix, rate, concurrency, state | Allocation, contention, cache hits, downstream load. |
| Measurement | Generator, sampling, histograms, profilers | Coordinated omission, overhead, and statistical bias. |

## 3. Verifying the exact JDK in use

### 3.1 Version string alone is not enough

`java -version` is a starting point:

```bash
java -version
javac -version
```

Record the full output, including vendor/build string and architecture if displayed. Never record just "Java 21" or "Java 17." The same major version can have many patch updates, vendor builds, backports, and build options.

Details to capture:

- Vendor/distribution, e.g., an OpenJDK build or vendor-supported distribution.
- Feature release, e.g., 17, 21, or 25.
- Update/patch/build number and build date if available.
- Runtime architecture: x86-64, AArch64, or another platform.
- Runtime image/module set and related native libraries.
- JVM implementation: HotSpot or another runtime.

### 3.2 Inspecting the JVM of a running process

`java -version` might point to a different executable than the production process. Use `jcmd` against the exact PID:

```bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
```

Record PID, process start time, command line, and effective flags. If a host has multiple JDKs installed, inspect the process executable path and service wrapper/container entrypoint.

On Linux:

```bash
readlink -f /proc/<pid>/exe
tr '\0' '\n' < /proc/<pid>/cmdline
```

Inside containers, paths on the host can reflect different namespaces/mounts than paths visible inside the container. Collect details inside the right container or via controlled runtime inspection.

### 3.3 Recording build and runtime images

Two images with identical `java -version` can still differ due to:

- JDK modules trimmed by `jlink`.
- Different native libraries and security providers.
- Different CA certificates, timezone database, and locale data.
- Different libc/OS packages.
- Different container base images or startup scripts.

Archive image digests or package/build manifests alongside benchmark results. Mutable tags like `latest` or `21` are insufficient for reproducibility if images can be updated.

### 3.4 JDK and JRE in pipelines

Distinguish the compiler JDK used to build the artifact from the runtime JDK used to run the benchmark. Different `javac` versions can emit different bytecode/class metadata or trigger different compiler behavior; different runtime JDKs can handle the same bytecode with different compilers/GC/libraries.

For a pure runtime comparison, build one single artifact and run that exact artifact on each runtime. If the goal is comparing the entire build toolchain as well, design a separate experiment and record compiler versions, flags, dependency resolution, and artifact hashes.

## 4. Differences across vendors, feature releases, and patch updates

### 4.1 Feature releases

Feature releases can change:

- JIT compilers and compiler heuristics.
- GC implementations, collector availability, and behavior.
- Runtime libraries, networking, crypto, and class loading.
- Container awareness and default ergonomics.
- Default flags, removed/deprecated options, and module behavior.
- JFR events, diagnostics, and observability.

An application can speed up on a newer JDK thanks to compiler/runtime changes with no code changes. Yet it can also slow down if the workload triggers different behavior, dependency compatibility issues, or regressions. Never infer performance solely from release notes; measure on a representative workload.

### 4.2 Patch updates and vendor builds

Patch updates typically include bug fixes, security fixes, and backports. Some changes can directly impact GC, JIT, class loading, TLS, or native runtimes. Vendors may backport fixes on independent schedules, so two builds of the same major/feature release are not necessarily equivalent.

When reporting results, use the exact version/build string. If a vendor build carries custom patches, record vendor advisories or build identifiers; do not abbreviate to major versions.

### 4.3 Never assume vendor A is faster than vendor B

Vendor builds can differ in build-time compiler flags, native libraries, backports, security providers, and support policies. Performance depends on workload, CPU architecture, flags, and specific builds. Fair comparison requires:

- Identical feature release when the goal is vendor comparison.
- Identical application artifact and dependencies.
- Equivalent heap/collector/flags if options are valid and supported equivalently.
- Explicit documentation of differing defaults if they cannot be forced equal.
- Repeating multiple process runs and inspecting GC/JIT/OS metrics.

If a flag does not exist or has different semantics between vendors, do not pretend configurations are equivalent. Document the limitation and compare vendor-supported configurations.

### 4.4 Compatibility and supported configurations

Not all internal flags are stable APIs. Some options can change, be removed, or behave differently across JDKs/vendors. Consult documentation for the exact runtime, inspect `java -XX:+PrintFlagsFinal -version` or supported diagnostic commands, and run smoke tests before long benchmarks.

Do not copy flag lists from an old blog post without verification. Unrecognized flags can prevent the JVM from starting; recognized flags that became no-ops can silently run the benchmark under unexpected settings.

## 5. JVM flags: declared vs. effective values

### 5.1 The command line does not tell the whole default story

If the command line only states:

```bash
java -jar service.jar
```

the JVM still chooses many settings via ergonomics: heap size, collector, compiler mode, thread counts, and limits tied to the runtime/host/container. Defaults can vary by JDK, vendor, memory budget, and CPU count perceived by the JVM.

Therefore, save all of:

- Startup command line.
- Effective JVM flags.
- JVM version/build.
- Heap/collector state after process startup.
- Container/OS resource limits.

### 5.2 Printing flag values

HotSpot supports:

```bash
java -XX:+PrintFlagsFinal -version
```

For a running process, use:

```bash
jcmd <pid> VM.flags
```

Some builds support:

```bash
jcmd <pid> VM.flags -all
```

Check `jcmd <pid> help VM.flags` on your specific runtime. `PrintFlagsFinal` prints post-ergonomics values and flag origin/types in HotSpot format; read the origin column carefully where available to distinguish default, ergonomic, and command-line flags. Never treat output captured on a different machine as the configuration of the benchmarked process.

### 5.3 Heap flags

Common flags:

```bash
-Xms2g
-Xmx2g
-XX:InitialRAMPercentage=25
-XX:MaxRAMPercentage=70
```

`-Xms` sets initial heap; `-Xmx` sets max heap. Percentage flags can affect ergonomics when heap sizing derives from JVM-perceived RAM. Verify interactions among absolute sizes, percentage flags, and container limits on the exact JDK.

When comparing collectors/JDKs, fix `-Xms/-Xmx` if the question requires identical heap budgets. If the question is default container behavior, let ergonomics operate while recording effective heap size and container limits. Both approaches answer different questions.

### 5.4 GC flags

Examples:

```bash
-XX:+UseG1GC
-XX:+UseParallelGC
-XX:+UseZGC
```

Collector availability and option support depend on JDK/vendor/platform. Some collectors change behavior, generational modes, or defaults across feature releases. Never compare flag names without verifying actual implementation and runtime logs.

Record:

- Actual selected collector.
- Heap size and region/space settings where relevant.
- GC worker/concurrent thread settings.
- Pause goals and tuning flags.
- GC logs, pause distribution, throughput, and CPU cost.

When changing only the collector, keep heap budget, workload, and CPU/memory limits equivalent. Then run a separate tuning pass if optimizing individual collectors.

### 5.5 JIT/compiler flags

Compilation flags such as tiered compilation, compiler threads, code cache, or diagnostic logging can alter startup, warm-up, and steady state. Example:

```bash
-XX:+TieredCompilation
-XX:CICompilerCount=4
```

These are merely HotSpot examples; appropriate values depend on CPU and runtime. Altering compiler thread counts can speed up compilation while competing with the application for CPU. Disabling tiered compilation or forcing compilation modes can produce behavior unlike production.

When benchmarking steady state, verify hot methods compiled to the desired state. When benchmarking startup, do not omit JIT cost if it falls inside the target.

### 5.6 Diagnostic flags and instrumentation

GC logging, JFR, JMX, profilers, and NMT carry varying overhead. Enabling a profiler on only one variant breaks symmetry. Two approaches exist:

- Enable identical instrumentation on all variants and document its settings.
- Run one low-instrumentation performance measurement pass and a separate diagnostic pass to inspect root causes.

Never assume zero overhead. Measure overhead by running the same workload with and without instrumentation.

## 6. Inspecting OS and hardware configuration

### 6.1 CPU identity and topology

On Linux:

```bash
lscpu
cat /proc/cpuinfo
uname -a
```

Record CPU vendor/model, stepping, microcode if available, sockets, physical cores, logical CPUs, SMT state, cache sizes, and NUMA nodes. Two machines with equal vCPU counts can use different CPU generations or frequency policies.

When running in the cloud, record instance family/type, CPU model if disclosed by the provider, CPU credit/burst model, and hypervisor class. Never write merely "4 vCPU."

### 6.2 CPU frequency and power

CPU frequency can vary with turbo, power policies, and temperature. Keep power mode/source, cooling, and workload duration equivalent. Record frequency/temperature metrics on sustained or CPU-bound benchmarks.

Do not compare a run on a cool, freshly started machine against a run after the machine has thermally throttled without accounting for it. If frequency cannot be locked, randomize run order and collect telemetry to evaluate variance.

### 6.3 NUMA and memory topology

On NUMA hosts:

```bash
numactl --hardware
numastat
```

Record node count, memory per node, CPU affinity, and memory policy. JVM heap pages may be first-touched by different threads; GC/application thread placement can shift memory locality. If benchmarks are sensitive to memory bandwidth, keep placement policies identical or deliberately measure NUMA effects separately.

### 6.4 OS/kernel and libc

Record distribution, kernel version, libc, and container base image. Kernel schedulers, memory reclaim, networking, cgroup implementations, and syscall behavior can impact the runtime. Some JDK/native libraries also depend on OS packages.

Comparing a JDK across two different OSes is a multi-variable experiment. If the goal is JDK comparison, keep OS image/kernel fixed. If the goal is platform comparison, use a full matrix and avoid attributing differences solely to the JDK.

### 6.5 Firmware and microcode

BIOS/UEFI settings, CPU microcode, power limits, SMT configuration, and memory speed can affect performance. Record available details from fleet/host inventory. Do not alter firmware between benchmark branches unless firmware is the variable under study.

### 6.6 Storage and filesystem

Startup/class loading can depend on filesystem, page cache, storage class, and image layers. Keep storage class, mount options, and cache state equivalent. When benchmarking startup, separate cold filesystem caches from warm caches; never drop page caches on shared or production hosts.

## 7. VMs and containers: JVM settings must match real resources

### 7.1 vCPU does not mean fixed CPU capacity

VMs can experience hypervisor scheduling delays or steal time. Containers can see many logical CPUs while capped by quotas. Record cpuset and quota, not just CPU count.

On cgroup v2:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
```

Paths may lie in a child cgroup; cgroup v1 uses different filenames. `cpu.max` describes quota/period; `cpu.stat` exposes throttling counters. Snapshot before/after benchmarks to see whether throttling occurred inside the measurement window.

### 7.2 Container memory limits

On cgroup v2:

```bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
```

Record memory limit, current usage, events, and headroom. The JVM can use container-aware ergonomics to select heap; exact behavior depends on JDK and configuration. Verify `-Xmx`, effective heap, and actual memory budget.

### 7.3 Total memory is not just heap

The container memory budget must cover:

- Committed/resident Java heap.
- Metaspace and compressed class space.
- Code cache.
- Thread stacks.
- Direct buffers and native libraries.
- GC/compiler/runtime native structures.
- Memory-mapped files and other processes/sidecars in the same cgroup.

Different JDK builds can have different native footprints even with identical `-Xmx`. Collect RSS/PSS, NMT if enabled, direct buffer metrics, and cgroup memory together.

### 7.4 Kubernetes resources and sidecars

Record requests/limits for the JVM container and sidecars; node type, pod placement, CPU manager policy, QoS class, and network/storage policies if relevant. Sidecar proxies/agents can compete for CPU and memory. Two pods with matching JVM configs on different nodes or under different sidecar loads are not a clean comparison.

### 7.5 Container detection across JDKs

Container support and how the JVM detects cgroups can change across JDK releases/vendors and cgroup versions. Use `jcmd VM.flags`, startup logs, and diagnostic outputs to verify how much CPU/RAM the JVM sees and what heap/GC thread counts it picked. Never assume every JDK reads the same resource limits.

## 8. Building a fair comparison matrix

### 8.1 Baseline manifest

Before every run, create a manifest archived alongside raw results:

```text
run_id:
timestamp_utc:
git_commit:
artifact_sha256:
dependency_lock_hash:

JDK_vendor:
JDK_version_build:
JVM_implementation:
runtime_architecture:
java_executable:
JVM_command_line:
effective_flags:
GC_collector:
heap_initial_max:

OS_distribution_kernel:
libc:
CPU_model_stepping_microcode:
physical_logical_cores:
SMT_NUMA_topology:
memory_size_speed:
VM_instance_hypervisor:
container_image_digest:
cgroup_version_cpu_quota_cpuset:
container_memory_limit:

workload_config_hash:
load_generator_version:
offered_rate_concurrency_duration:
warmup_criteria:
measurement_window:
```

Never leave critical fields blank without explicitly noting "unknown" or "not available." Generate manifests automatically wherever possible to prevent copy/paste errors.

### 8.2 Single-variable matrix

To measure JDK alone:

| Factor | Run A | Run B |
|---|---|---|
| Artifact | Same hash | Same hash |
| Dependencies/config | Identical | Identical |
| JDK | Build A | Build B |
| Heap/collector flags | Fixed equivalently | Fixed equivalently |
| OS/kernel/CPU | Same host or equivalent host | Same host or equivalent host |
| Container quota | Identical | Identical |
| Workload/load generator | Identical | Identical |
| Warm-up/measurement | Same protocol | Same protocol |

To measure a flag, hold the JDK build fixed and change only the target flag. To measure machines, hold artifact/JDK/flags/workload fixed and change machine class; if machines differ in topology, document that as part of the treatment.

### 8.3 Factorial matrix when interactions exist

A flag can interact with a JDK or collector. For instance, flag X might only take effect on JDK B. When separating main effects and interactions, use a factorial design:

| Run | JDK | Flag X |
|---|---|---|
| 1 | A | Off |
| 2 | A | On |
| 3 | B | Off |
| 4 | B | On |

Compare:

- JDK effect when flag is off.
- JDK effect when flag is on.
- Flag effect within each JDK.
- Interaction: does the flag's effect change by JDK?

Adding collectors, heap sizes, and machine types expands the matrix. Pick factors with clear hypotheses and sufficient budget; do not sweep dozens of combinations and report only the prettiest cell.

### 8.4 When you cannot keep the exact same host

If you must use two different hosts:

- Choose machines with matching model/CPU generation/firmware where possible.
- Keep kernel, image, memory, NUMA policy, and quotas equivalent.
- Alternate A/B across both hosts if feasible.
- Include host identity as a factor in analysis.
- Repeat multiple times to estimate host-to-host variation.
- Never call it a pure JDK comparison if hardware/hosts differ materially.

## 9. Changing multiple flags: avoid uncontrolled trial-and-error tuning

### 9.1 Change one flag at a time

One-factor-at-a-time (OFAT) is easy to explain when testing a specific change. However, OFAT can miss interactions among flags. Use it for initial screening or single-flag hypotheses; use factorial/response-surface designs when interactions matter.

### 9.2 Flag dependencies and conflicts

A flag may:

- Be valid only for a specific collector.
- Be deprecated/removed in a newer JDK.
- Be overridden by another flag.
- Have defaults that vary by CPU/memory/container.
- Be a diagnostic/experimental option with limited support.

Check startup output and effective flags. If the JVM fails to start, archive stderr and version; never quietly drop a flag and pretend the run had the same config.

### 9.3 Do not force internal flags just to make two JDKs "match"

Some differing defaults are intentional improvements in newer runtimes. If the goal is comparing user experience under default ergonomics, keep defaults and record them. If the goal is isolating a specific component, fix controllable variables without creating unsupported configs or altering semantics.

### 9.4 Check both performance and cost

A flag can improve p99 while raising RSS, CPU, warm-up time, or startup. Set guardrails:

- Throughput and latency percentiles.
- CPU time/request and CPU utilization.
- Allocation/request and GC CPU/pauses.
- Heap live set, RSS/PSS, and native memory.
- Startup/readiness time.
- Error/timeout/OOM rates.
- Cost per request or SLA-aligned resource cost.

Never select flags based on a single optimized metric.

## 10. Collecting JVM evidence for each configuration

### 10.1 Version, flags, and heap

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
```

Save outputs with the run ID. If the runtime supports `VM.flags -all`, use it to capture additional flags/defaults and confirm options were accepted.

### 10.2 GC logs

On JDKs supporting Unified Logging:

```bash
-Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
```

Compare identical event types and windows: GC count, pause distribution, heap before/after, concurrent work, Full GC, and safepoints. Older JDKs use different logging syntax; do not reuse one command line blindly across major versions.

### 10.3 JFR

```bash
jcmd <pid> JFR.start name=compare settings=profile disk=true
jcmd <pid> JFR.dump name=compare filename=compare.jfr
```

Collect appropriate compilation, allocation, GC, thread CPU, and lock/contention events. Keep JFR settings identical across variants and note overhead. Some events/settings vary across JDKs; verify event availability via recording metadata.

### 10.4 OS/container evidence

Capture the following at the start and end of runs:

```bash
lscpu
uname -a
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
```

Actual cgroup paths may reside in child cgroups. Also collect RSS/PSS, process CPU time, run queues, frequency, temperature, swap/page faults, and network/storage metrics when relevant.

## 11. Reproducible A/B benchmark workflow

### Step 1: lock the artifact

Build one single artifact; record commit, hash, and dependency lock. Do not rebuild separately per JDK if the goal is solely runtime comparison.

### Step 2: verify the runtime matrix

Record JDK vendor/version/build, architecture, JVM implementation, and effective flags. Verify the exact executable and process PID.

### Step 3: standardize host/container

Keep OS/kernel, CPU class, memory, NUMA, cgroup quotas, container images, and sidecars equivalent. If machine differences are the independent variable, encode them in the design.

### Step 4: verify defaults and flags

Capture `VM.flags`, heap info, collector, and startup logs. Verify flag support/versions. Save outputs before driving load.

### Step 5: warm up appropriately for the goal

Use identical request mixes and warm-up criteria. If measuring cold start, use fresh processes without pre-warming. If measuring steady state, wait until JIT/caches/connection pools satisfy data-backed gates.

### Step 6: randomize/alternate run order

Never always run A before B. Alternate or block-randomize to reduce bias from temperature, page caches, host load, and time.

### Step 7: run multiple forks/instances

Repeat independent processes enough times to estimate variance. Keep generator capacity, offered load, concurrency, and measurement duration identical.

### Step 8: collect synchronized metrics

Archive latency histograms, throughput, errors, CPU, RSS, GC logs, JFR, cgroup throttling, and dependency metrics. Synchronize timestamps and tag with run IDs.

### Step 9: analyze results and confounders

Compare mean/median/p95/p99, confidence intervals, and resource cost. Check GC/JIT state, CPU throttling, thermals, noisy neighbors, request mixes, and generator saturation before attributing causes.

### Step 10: repeat and verify

Re-run with the same protocol or on another equivalent host. If results are unstable, quantify the noise floor and increase run count or tighten environmental controls.

## 12. Example: comparing two JDK builds

Suppose the exact same service artifact runs on two JDK builds with identical host/container quotas and workloads. Numbers below merely illustrate how to read results:

| Metric | JDK A | JDK B |
|---|---:|---:|
| Throughput | 42,000 req/s | 44,100 req/s |
| p50 latency | 18 ms | 17 ms |
| p95 latency | 55 ms | 54 ms |
| p99 latency | 140 ms | 190 ms |
| CPU/request | 0.82 ms | 0.79 ms |
| Allocation/request | 4.8 KB | 4.7 KB |
| GC pause p99 | 18 ms | 31 ms |
| RSS | 2.4 GiB | 2.6 GiB |

JDK B has higher throughput and lower CPU/request, yet worse p99 and GC pause p99; RSS also rose. You cannot declare B "faster" without specifying priority metrics. If SLOs are tail-sensitive, the p99 regression may be unacceptable despite higher throughput.

Investigation path:

1. Verify whether JDK B used identical collector/heap flags and effective heap.
2. Compare GC logs: live set, pause distribution, concurrent work, and collection frequency.
3. Compare JFR: allocation sites, compilation, deoptimization, lock contention, and thread CPU.
4. Check cgroup CPU throttling and RSS/native memory.
5. Segment by endpoint/payload to see which operations drive the tail.
6. Repeat multiple forks and inspect confidence intervals before concluding.

The table only shows observed differences in an illustrative sample; it does not establish root cause.

## 13. Example: comparing a JVM flag

Suppose you want to test `-XX:MaxRAMPercentage` in a container. Design two groups:

| Factor | Control | Candidate |
|---|---|---|
| JDK build | Same build | Same build |
| Artifact | Same hash | Same hash |
| Container memory limit | 3 GiB | 3 GiB |
| CPU quota/cpuset | Identical | Identical |
| Heap sizing | Current default | New percentage |
| Workload | Same request mix/rate | Same request mix/rate |
| Observability | Same GC/JFR settings | Same GC/JFR settings |

Measure effective `-Xmx`, heap committed, RSS, cgroup memory, GC pauses, throughput, and p99. The candidate may expand heap and reduce GC frequency while shrinking native memory headroom. If sidecars share the cgroup or native buffers are large, the process can approach the memory limit.

Conclusions must rest on the entire memory budget and SLOs, not heap occupancy alone. Flag tests must verify effective values on the exact JDK rather than trusting option names in manifests.

## 14. Interpreting when configurations cannot be identical

It is not always possible to keep every factor equal. For example, JDK B removed a deprecated flag or a collector does not exist on JDK A. In such cases:

- Explicitly document non-equivalent factors.
- State why they could not be held constant.
- Define the treatment as "JDK + supported defaults" rather than "pure JDK."
- Separate production-like configuration measurements from component-level measurements.
- Never force a runtime onto unsupported flags just to create an illusion of parity.
- Bound conclusions and state remaining confounders.

If machine classes differ, use a cross-over design: run A and B on both hosts, randomize order, and analyze JDK effect and host effect separately. If each JDK runs on only one host, JDK and host are confounded; results cannot reliably separate the two causes.

## 15. Version and configuration management in CI/CD

### 15.1 Pin versions explicitly

In CI/CD and container images:

- Pin exact image digests or package builds.
- Record JDK vendor/version/build in artifact metadata.
- Never use mutable tags like `latest` for benchmark reproducibility.
- Store JVM flags in config/version control.
- Record container resources and machine class in deployment manifests.
- Keep benchmark scripts/load profiles versioned.

### 15.2 Regression benchmarking after JDK updates

When upgrading JDK:

1. Run compatibility/smoke tests.
2. Run baseline benchmarks on the old JDK and candidate benchmarks on the new JDK.
3. Compare throughput, latency distributions, CPU, memory, GC, and startup.
4. Check for warnings/deprecated/removed flags.
5. Archive JFR/GC logs if regressions appear.
6. Run canary/staging with production-like telemetry.
7. Set clear rollback criteria.

Never upgrade a JDK based solely on a single method microbenchmark. You need both microbenchmarks for hot spots and service-level load tests for overall behavior.

### 15.3 Keep runtime configuration observable

Expose or log useful metadata at startup:

- JDK version/build and vendor.
- Effective heap size and collector.
- Key flags.
- Container CPU/memory limits if safely readable by runtime/app.
- Application commit/version and config hash.

Never log secrets or entire environment variables. Maintain a way to retrieve configuration snapshots per instance to investigate drift.

## 16. Template for JDK/flag/machine comparison reports

```text
Experiment ID:
Question / hypothesis:
Primary metric / guardrails:
Run date/time (UTC):

Application:
- Git commit:
- Artifact SHA-256:
- Dependency lock hash:
- Application config hash:

JDK / JVM:
- Vendor / distribution:
- Feature release / update / build:
- JVM implementation / architecture:
- Java executable path:
- Command line:
- Effective flags:
- Collector / heap initial / heap max:

Host / OS:
- OS distribution / kernel / libc:
- CPU model / stepping / microcode:
- Physical cores / logical CPUs / SMT:
- NUMA topology / memory:
- Firmware / power policy:
- VM / hypervisor / instance type:

Container:
- Image digest:
- cgroup version:
- CPU quota / period / cpuset:
- CPU throttling counters:
- Memory limit / current / events:
- Sidecars / resource limits:

Workload / measurement:
- Workload config hash:
- Offered / achieved rate:
- Concurrency / duration:
- Warmup criteria:
- Forks / runs / order:
- Load generator version / host:
- Instrumentation settings:

Results:
- Throughput:
- Mean / p50 / p95 / p99:
- Error / timeout / dropped rate:
- CPU time per request:
- Allocation per request:
- GC count / pause / CPU:
- Heap live set / RSS / PSS:
- Startup/readiness time:
- Confidence interval / run variation:

Confounders / non-equivalent settings:
Interpretation:
Limitations:
Reproduction commands / artifact locations:
Rollback criteria:
```

## 17. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Recording just "Java 21" is enough. | Vendor, update/build, architecture, and runtime image are needed. |
| Identical command lines mean identical JVM configurations. | Defaults/ergonomics can differ by JDK, CPU, RAM, and container. |
| `java -version` verifies the production process. | Verify executable/PID and `jcmd` on the live process. |
| Two vendors on the same major version are equivalent. | Backports, build options, libraries, and defaults can differ. |
| Patch updates do not affect performance. | Fixes/backports can alter GC, JIT, networking, or runtime behavior. |
| Identical `-Xmx` means identical memory budgets. | Native memory, stacks, direct buffers, code cache, and RSS still differ. |
| Container sees 8 CPUs, so it has 8 cores of capacity. | CPU quota/cpuset can restrict actual CPU time. |
| Raising `MaxRAMPercentage` is always safe. | Larger heap can shrink native memory headroom and trigger container OOM. |
| Flags with the same name have identical semantics. | Support/defaults/behavior can vary by JDK/vendor/platform. |
| Profilers are only for debugging and do not affect benchmarks. | Instrumentation adds overhead and must be balanced across variants. |
| Running A on machine 1 and B on machine 2 is a JDK comparison. | JDK and host are confounded without cross-over/controls. |
| Higher throughput alone justifies picking a config. | Check p99, errors, CPU, memory, GC, and cost guardrails. |
| One run is enough to conclude. | Multiple forks/runs, randomized order, and uncertainty are needed. |
| You can force every JDK onto identical flags even if deprecated. | Use supported configurations and document non-equivalence. |

## 18. Checklist before publishing results

### JDK and JVM

- [ ] Are vendor, distribution, feature release, and update/build recorded in full?
- [ ] Were the exact executable/PID verified?
- [ ] Are runtime architecture and JVM implementation recorded?
- [ ] Were effective flags/defaults and actual collector verified?
- [ ] Were unsupported/deprecated/removed flags detected?

### Machine and container

- [ ] Are OS/kernel/libc and container image digests identical or recorded?
- [ ] Were CPU model/topology/SMT/NUMA/power policy checked?
- [ ] Are VM/hypervisor/instance class recorded?
- [ ] Were cgroup CPU quota/cpuset/throttling collected?
- [ ] Were memory limits, RSS/native memory, and sidecar budgets checked?

### Benchmark design

- [ ] Are artifact/dependency/workload hashes identical?
- [ ] Was only the target variable changed, or was a factorial design used for interactions?
- [ ] Does warm-up/cold-start protocol match the objective?
- [ ] Was A/B order randomized or alternated?
- [ ] Are there multiple independent process forks/runs?
- [ ] Are load generators and instrumentation equivalent?

### Conclusions

- [ ] Are throughput, latency distributions, and error rates reported?
- [ ] Are CPU, allocation, GC, heap, and RSS compared?
- [ ] Are confidence intervals/noise estimates included?
- [ ] Are confounders and non-equivalent settings stated?
- [ ] Are reproduction manifests and rollback criteria included?

## 19. Key takeaways

- Proper comparisons start with a clear question and a well-defined independent variable.
- Record JDK vendor, feature release, update/build, architecture, and runtime image; never record major version alone.
- `java -version` does not verify the real process; inspect executable paths, PIDs, and `jcmd`.
- JVM defaults/ergonomics vary with JDK, vendor, CPU, RAM, and container limits; verify effective flags.
- `-Xms/-Xmx`, collector, JIT, and diagnostic flags must be documented alongside observed behavior.
- Total memory comprises heap and multiple native areas; `-Xmx` is not the process/container memory limit.
- OS/kernel, CPU topology, frequency, thermals, NUMA, VMs, and cgroup quotas can alter results.
- Container-aware ergonomics vary across JDKs/builds; verify what CPU/RAM the JVM sees.
- To isolate JDK/flag/machine effects, hold other factors equivalent; when interactions exist, use factorial designs.
- Never force runtimes onto unsupported flags just to make configs look identical; document differences and inference limits.
- Use identical artifacts, workloads, load generators, warm-up, and instrumentation; randomize run order and repeat multiple forks.
- Read throughput alongside p95/p99, error rates, CPU, allocation, GC, heap, RSS, and startup.
- Archive manifests, raw data, GC logs, JFR, and command lines so others can reproduce.

A comparison is only trustworthy when you know the exact binary, JDK, flags, machine, container, and workload that produced it. Verify effective settings rather than reading config files blindly, control one variable at a time or use factorial designs when interactions arise, and repeat measurements in equivalent environments. When environments cannot be made identical, document the differences and conclusion limits; that is far more valuable than an unreproducible benchmark score.

## 20. References

- [Java Launcher and JVM Options](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html) — launcher options, JVM flags, and Unified Logging.
- [jcmd documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html) — inspecting version, flags, and diagnostics of running processes.
- [HotSpot VM Ergonomics](https://docs.oracle.com/en/java/javase/21/gctuning/ergonomics.html) — how the JVM selects settings based on the environment.
- [JEP 343: Packaging Tool](https://openjdk.org/jeps/343) — context on runtime and image packaging in the JDK.
- [OpenJDK JMH](https://github.com/openjdk/jmh) — Java benchmark harness with warm-up and forking.
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf) — collecting runtime events to compare JDK/JVM behavior.
