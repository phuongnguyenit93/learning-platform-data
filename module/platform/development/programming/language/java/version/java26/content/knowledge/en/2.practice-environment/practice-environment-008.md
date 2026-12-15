# Recording Environment, Hardware, and Evaluation Criteria

## Objectives

After this lesson, you will be able to:

- Build a Java execution environment profile detailed enough for others to reproduce a measurement run.
- Distinguish physical machine resources from the resources actually allocated to a JVM inside a container or virtual machine.
- Collect JDK, JVM, OS, hardware, application, and workload information using appropriate tools.
- Design separate measurements for startup, warmup, throughput, latency, GC, and resource utilization.
- Accurately record whether a Java 26 feature is final, preview, or incubator along with required compile and run flags.

## 1. Why Must the Environment Be Recorded?

A benchmark result is meaningful only when you know the conditions under which it was produced. The exact same JAR can yield significantly different numbers when you change the JDK build, JDK vendor, CPU, container limits, operating system, GC, heap, input dataset, or concurrency level.

For example, if a Java 26 run is faster than Java 25, you cannot immediately conclude the new JDK caused it. The machine running Java 26 might have been given more CPU, used a differently patched JDK build, had data warm in the filesystem cache, or received a lighter workload. When multiple factors change simultaneously, results can no longer isolate which change produced the difference.

A benchmark profile should answer five questions:

1. **What is running?** Which source code, commit, artifact, libraries, and application settings?
2. **Where is it running?** Which JDK, JVM, OS, CPU, RAM, disk, and virtualization layer?
3. **How many resources are allocated?** What CPU count and memory limits is the process actually allowed to use?
4. **How is it run?** What are the JVM flags, workload, dataset, concurrency, and cache state?
5. **How is it evaluated?** What are the metrics, sampling method, iteration counts, and pass criteria?

Store the profile alongside measurement results, benchmark source code, and logs. When re-running after a JDK update or configuration change, you can compare two profiles to pinpoint the cause.

## 2. Recording Hardware and Operating System

### CPU

Record at minimum:

- CPU name and model, architecture (x86-64, AArch64, etc.), and generation or microarchitecture if identifiable.
- Physical core count and logical CPU count; explicitly note whether SMT/Hyper-Threading is enabled.
- Base frequency and boost capability; power management mode and thermal throttling risk.
- NUMA topology if the machine has multiple nodes.
- CPU instruction sets relevant to the workload, especially SIMD extensions if evaluating the Vector API.
- CPU limits enforced by a VM, container, or scheduler.

Do not mistake logical CPU count for physical core count. Nor assume the JVM can use all CPUs on the host. A container can run on a 64-CPU host yet receive a quota equivalent to only 2 CPUs.

### RAM

Record physical RAM capacity, available RAM at test start, memory speed or layout if needed for performance analysis, swap/pagefile settings, and container memory limits.

Distinguish three quantities:

- **Host RAM:** physical memory installed on the host.
- **Process/container limit:** memory ceiling permitted by the environment.
- **JVM memory:** maximum heap, used heap, and off-heap native memory.

Heap does not account for the process's entire RSS. Metaspace, code cache, thread stacks, direct buffers, native libraries, and other native allocations also consume RAM. Recording `-Xmx` alone is therefore insufficient to assess out-of-memory risk.

### Storage

Record disk model or type (NVMe, SATA SSD, HDD), filesystem, notable mount options, free space, and paths of the JDK, artifacts, logs, and test data.

Startup can be affected by the time spent reading JARs, classes, native libraries, and AOT caches. Distinguish cold runs (data not yet in the OS filesystem page cache) from warm runs (data already retained in OS cache). Do not drop page caches on shared or production machines just to manufacture a cold measurement; use an isolated test environment and document how cache state was prepared.

### Operating System and Virtualization

Record OS name, version, build, and architecture; Linux kernel version; VM or hypervisor type if applicable; container runtime version; and timezone or clock settings if the workload is time-dependent.

For network or HTTP benchmarks, also record deployment region, network path, DNS, proxies, latency to server, and TLS state. For CPU-bound benchmarks, keep the machine in the same power mode and avoid background tasks competing for CPU.

## 3. Collecting Information on Each Operating System

Run commands inside the exact host or container where the application actually runs. The commands below are read-only; some may require system read permissions.

### Windows PowerShell

~~~powershell
Get-ComputerInfo |
  Select-Object WindowsProductName, WindowsVersion, OsBuildNumber, OsArchitecture, CsSystemType

Get-CimInstance Win32_Processor |
  Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, MaxClockSpeed

Get-CimInstance Win32_OperatingSystem |
  Select-Object TotalVisibleMemorySize, FreePhysicalMemory

Get-CimInstance Win32_PhysicalMemory |
  Measure-Object -Property Capacity -Sum

Get-CimInstance Win32_DiskDrive |
  Select-Object Model, MediaType, InterfaceType, Size

Get-Volume |
  Select-Object DriveLetter, FileSystem, Size, SizeRemaining

Get-Process java |
  Select-Object Id, CPU, WorkingSet64, StartTime
~~~

The command summing RAM modules returns the total in the `Sum` property (in bytes). `WorkingSet64` is the process's current working set, not the total memory committed by the JVM.

### Linux

~~~bash
uname -a
lscpu
free -h
lsblk -o NAME,MODEL,SIZE,ROTA,TRAN
df -hT
nproc
~~~

If using cgroup v2, also inspect these limits (paths may vary depending on container configuration):

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
~~~

In `cpu.max`, the two values are quota and period in microseconds; for instance, `200000 100000` corresponds to an average limit of 2 CPUs. The value `max` indicates no quota is set at that level. `memory.max` may show `max` if there is no limit on the cgroup being read. Cgroup v1 uses different paths and limit files.

### macOS

~~~bash
sw_vers
uname -a
sysctl -n hw.model
sysctl -n hw.physicalcpu
sysctl -n hw.logicalcpu
sysctl -n hw.memsize
system_profiler SPHardwareDataType SPStorageDataType
df -h
~~~

Some CPU properties differ between Intel Macs and Apple Silicon Macs. If a `sysctl` key does not exist, use output from `system_profiler` to record the corresponding model and hardware configuration.

## 4. Recording JDK, JVM, and Runtime Configuration

Do not merely write "Java 26". Record vendor, full version, build number, architecture, JDK path, and JVM type. Two JDK distributions sharing the same version number but from different vendors or patch builds can still differ in bug fixes, optimizations, and defaults.

### Basic Collection Commands

~~~bash
java -version
javac -version
java -XshowSettings:properties -version
java -XshowSettings:system -version
java --list-modules
~~~

These commands verify runtime/compiler versions, properties such as `java.vendor`, `java.version`, and `os.arch`, system configuration detected by the JVM, and available modules. Do not publish raw output publicly if it contains internal paths or environment details; filter and redact sensitive information before sharing.

Check executable paths to avoid cases where the terminal uses a different JDK than the IDE or service:

~~~powershell
Get-Command java | Select-Object Source
$env:JAVA_HOME
~~~

~~~bash
command -v java
echo "$JAVA_HOME"
~~~

Record actual JVM options: min/max heap, selected GC, preview flags, added modules, AOT cache, agents, application-affecting system properties, encoding, timezone, and experimental flags. You can capture default and enabled flags with:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

For a running JVM, use `jcmd` from the same JDK with an account that has attach permissions:

~~~bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
~~~

Replace `<pid>` with the actual PID. `VM.command_line` and system properties can expose paths, tokens, or sensitive details; do not paste raw output into public issues or reports. Do not run attach diagnostics where attaching is prohibited or where the operation could affect SLAs.

### Java 26 Feature Status

JDK 26 is a feature release. Do not assume it carries an LTS support lifecycle; update and support timelines depend on the JDK vendor. Profiles should clearly record the vendor, build, release channel, and update policy of the environment in use.

When testing new features, record the feature's status directly in the profile:

| Status | How to Identify and Run | What to Record |
|---|---|---|
| Standardized (final) | Part of Java SE; no preview flag needed solely for that feature. | Minimum JDK, API, and relevant settings. |
| Preview | May require `--enable-preview` when compiling and running; valid only on the exact release supporting that preview. | JDK release/build, compile/run commands, warnings, and preview constraints. |
| Incubator | API resides in an incubator module; requires adding the module, e.g., `--add-modules jdk.incubator.vector`. | Module name, API version, module flags, and incubator warnings. |

For example, when measuring the Vector API, record the `jdk.incubator.vector` module, `--add-modules` flag, CPU, and actual SIMD capabilities. When measuring a preview feature such as Structured Concurrency on the test release, record `--enable-preview` in both compilation and execution steps if required by that release. Do not treat results from a preview build as proof that the API is stable or compatible with later releases.

## 5. Recording Application and Workload

Hardware and JDK details remain incomplete without knowing the program being measured. The profile should record:

- Repository, commit hash, branch, and working tree status.
- Artifact (JAR or image), SHA-256 checksum, build timestamp, and build tool version.
- Library, plugin, and native library versions, plus application configuration.
- Input dataset or data generation method, data size, and random seed.
- Request count, task count, concurrency, request size distribution, and error rate.
- JVM configuration, relevant environment variables, and resource limits.
- Endpoints, upstream/downstream hosts, databases, caches, brokers, and external services invoked during measurement.

Never put passwords, access tokens, private keys, cookies, personal data, or secret values into the profile. Record variable names and configuration sources; replace secret values with placeholders or references to a secret manager.

Keep workloads identical across comparisons. A run processing 10,000 small requests cannot be directly compared against a run processing 10,000 large requests. If a workload is randomly generated, record the seed and generation algorithm so it can be reproduced.

## 6. Performance Evaluation Criteria

Select metrics based on the application's goals. Never use a single throughput number to represent every aspect of performance.

| Metric | Meaning | When to Track |
|---|---|---|
| Startup to ready | Time from process start until the application is genuinely ready to serve work. | Service startup, autoscaling, serverless, and AOT. |
| Warmup time | Time until performance reaches steady state after starting to receive workload. | JIT, profiling, and long-running workloads. |
| Throughput | Tasks or requests completed per unit of time. | Batch processing, servers, and concurrent workloads. |
| Latency p50/p95/p99 | Response time percentiles; p99 reflects the slow tail of the distribution. | APIs, interactive systems, and SLA requirements. |
| CPU utilization | CPU used during execution; should be evaluated alongside throughput. | Cost analysis and scalability. |
| Heap, RSS, allocation rate | Heap usage, process resident memory, and allocation rate. | Allocation-heavy workloads and RAM-constrained containers. |
| GC pause and GC CPU | Pause duration, frequency, and CPU spent on GC. | Evaluating collectors, latency, and throughput. |
| Error rate | Rate of failures, timeouts, retries, and canceled requests. | Verifying correctness and stability under high load. |

For startup measurements, define the readiness milestone using a health check or application readiness signal. Time until `main` returns does not accurately reflect when a service can accept requests.

For latency, compute percentiles using the same sampling method and measurement window. Do not average per-batch p99 values to infer an overall p99; compute percentiles over the combined sample set or use a measurement tool capable of accurately merging histograms.

## 7. Designing Reproducible Comparisons

A basic comparison workflow:

1. **State the question and hypothesis.** Example: "JDK 26 reduces time from process start to readiness under the same workload and CPU/RAM limits."
2. **Choose the baseline.** Record exact JDK, artifact, configuration, and current metrics.
3. **Change only one group of factors.** If you change JDK, GC, heap, and libraries at the same time, you cannot attribute which factor caused the outcome.
4. **Keep workload and data equivalent.** Fix seed, request count, concurrency, run duration, and dependency conditions.
5. **Separate cold start and warm start.** Document how filesystem cache, AOT cache, and application state are prepared.
6. **Run warmup and measurement separately.** Do not fold JIT warmup iterations into steady-state numbers when measuring sustained performance.
7. **Repeat across independent processes/forks.** Alternate baseline and candidate order to reduce effects of temperature, background load, or resource drift.
8. **Analyze variability.** Report run count, median or appropriate mean, dispersion, and confidence intervals if available.
9. **Verify correctness.** Compare output results, errors, timeouts, and business data to confirm the faster version performs the exact same work.
10. **Save profile and logs.** Store the JDK build, JVM flags, workload, raw results, and commit alongside the report.

For Java microbenchmarks, prefer JMH instead of hand-written loops using `System.nanoTime()`. JMH handles issues such as warmup, forking, dead-code elimination, and measurement aggregation. Example command for a built JMH benchmark:

~~~bash
java -jar target/benchmarks.jar -wi 5 -i 10 -f 3
~~~

The warmup, measurement, and fork counts in this example are starting points only. Adjust them for run duration, stability, and benchmark characteristics. Microbenchmarks answer narrow questions about code snippets; they do not replace end-to-end measurements under realistic workloads.

### Distinguishing Execution States

- **Cold process:** fresh JVM process with no JIT profiles built in that process yet.
- **Warm JVM:** process that has executed the workload long enough for the JIT to optimize hot execution paths.
- **Cold filesystem cache:** data to be read is not yet in the OS page cache.
- **Warm filesystem cache:** data is already cached by the OS; subsequent reads may be faster.
- **AOT cache available:** an AOT file exists and the JVM can load it; check logs to confirm the cache was actually used.

These states are independent. A fresh JVM process can still read JARs from a warm filesystem cache. A run with an AOT cache is not automatically cold or warm at the filesystem level. Reports must specify which states are being compared.

## 8. Criteria Specific to Java 26 Improvement Areas

### HTTP and HTTP Client

When evaluating HTTP, record the actual negotiated protocol (HTTP/1.1, HTTP/2, or HTTP/3 if supported by environment and client/server), TLS version, ALPN, DNS, proxy, connection reuse, keep-alive, compression, payload size, and concurrent connection count.

Keep the same endpoint, server build, network location, and payload. Separate connection/TLS setup time from request time over reused connections. If testing HTTP/3, verify the protocol actually used at both ends and log any fallback if it occurs; merely setting a client option does not prove requests ran over HTTP/3.

### Pattern Matching

Use the same dataset and input type distribution when comparing implementations. Record branch selection ratios, null cases, dataset size, and preview status of the tested feature. For rare branches, use a workload large enough for results to reflect the realistic distribution.

### Structured Concurrency

Record task count, task duration, completion time skew, failure rate, timeouts, cancellation, and concurrency level. Compare equivalent semantics: return timing, cancellation rules, error handling, and subtask wait times must match. If the API is in preview status, record the JDK build and preview flags; do not draw conclusions about API stability from benchmarks.

### Vector API

Record CPU model, architecture, supported SIMD instruction sets, incubator module, chosen vector species, and dataset size. Test both vector and scalar paths, verify identical outputs, and ensure data sizes are large enough for vectorization benefits to outweigh setup overhead. A machine with a different CPU may select a different vector shape and yield different results.

### Security

Record security provider, algorithm, key size, keystore/truststore type, TLS version, cipher suite, and authentication settings. Measure fresh handshakes separately from reused connections; record encryption/decryption, authentication, and certificate validation costs when those are the target. Never record private keys, passwords, or private certificate contents in reports.

### JVM and GC

Record the chosen GC, `-Xms`, `-Xmx`, thread counts, JIT/AOT flags, options affecting object layout, container limits, and logs. When comparing G1, ZGC, or other collectors, keep workload and resources equivalent. Measure throughput, tail latency, GC CPU, pauses, and RSS together; a collector that lowers pauses while consuming more CPU or RAM may not fit deployment goals.

## 9. Runtime Monitoring with JFR and Logs

Java Flight Recorder (JFR) can record runtime events such as CPU, allocations, GC, threads, and I/O with overhead usually suitable for performance analysis. For example, start a short recording on a running process:

~~~bash
jcmd <pid> JFR.start name=benchmark settings=profile filename=benchmark.jfr
# Run the representative workload, then stop the recording.
jcmd <pid> JFR.stop name=benchmark
jfr summary benchmark.jfr
~~~

Use recording settings aligned with your objective and measure recording overhead. Avoid enabling every event at high detail during precision measurements unless you have assessed profiler overhead.

To observe GC and safepoints, enable unified logging:

~~~bash
java -Xlog:gc*,safepoint -jar app.jar
~~~

Keep logging settings identical between baseline and candidate during comparisons. Logging can increase I/O and alter results; perform a primary measurement run with minimal instrumentation and separate diagnostic runs to investigate root causes.

## 10. Benchmark Profile Template

Use the template below for each run. It can be stored as Markdown or YAML alongside result artifacts.

~~~yaml
benchmark:
  name: "java26-http-startup"
  objective: "Measure time from process start to readiness"
  date_utc: "YYYY-MM-DDTHH:MM:SSZ"
  operator: "team-or-owner"

source:
  repository: "repository-url-or-name"
  commit: "git-commit"
  working_tree: "clean"
  artifact: "app.jar"
  sha256: "artifact-checksum"
  build_tool: "tool-and-version"

runtime:
  java_vendor: "vendor"
  java_version: "26"
  java_runtime_build: "full-build-string"
  java_home: "jdk-path"
  os_arch: "architecture"
  jvm: "HotSpot-or-other"
  gc: "selected-collector"
  jvm_args: ["-Xms...", "-Xmx..."]
  preview_flags: []
  incubator_modules: []
  aot_cache: "disabled-or-cache-identifier"

host:
  os: "name-version-build"
  kernel: "kernel-version-if-applicable"
  cpu_model: "processor-model"
  physical_cores: 0
  logical_cpus: 0
  memory_gib: 0
  storage: "device-and-filesystem"
  virtualization: "bare-metal-vm-container"

resource_limits:
  cpu_quota: "value-or-unlimited"
  cpu_set: "effective-cpu-set"
  memory_limit: "value-or-unlimited"
  swap_limit: "value-or-unlimited"

workload:
  scenario: "scenario-name"
  input_dataset: "dataset-version"
  seed: "fixed-seed-if-applicable"
  concurrency: 0
  duration_seconds: 0
  warmup_seconds: 0
  cache_state: "cold-or-warm-and-how-prepared"

results:
  startup_to_ready_ms: null
  warmup_to_target_seconds: null
  throughput_per_second: null
  latency_p50_ms: null
  latency_p95_ms: null
  latency_p99_ms: null
  cpu_percent: null
  rss_mib: null
  heap_max_mib: null
  allocation_rate: "value-and-unit"
  gc_pause_ms: null
  error_rate_percent: null

method:
  forks: 0
  repetitions: 0
  summary_statistic: "median-or-mean"
  variability: "standard-deviation-or-confidence-interval"
  logs: ["log-path"]
  notes: "known deviations and observations"
~~~

Replace template values with real data. If a field does not apply, enter `not-applicable`; if not yet collected, enter `unknown`. Do not leave `0` where readers might misinterpret it as a measured result of zero.

## 11. Interpreting Results and Making Decisions

A candidate should be considered an improvement only when it:

- Performs the exact same work and passes correctness checks.
- Produces repeatable results under the same conditions.
- Shows an improvement larger than measurement noise.
- Meets the system's key objectives, such as p99, startup, or throughput.
- Introduces no unacceptable trade-offs in CPU, RAM, errors, security, or operability.

For instance, if startup drops while warmup lengthens, evaluate whether deployment prioritizes initial readiness time or time to steady-state performance. If throughput rises while p99 degrades, the configuration may not suit services with strict latency SLAs. If a benchmark runs faster on a developer machine but slower in a low-quota container, evaluate against the actual deployment environment.

When results are unstable, inspect background load, CPU throttling, GC, thermal state, page cache, network jitter, DNS, dependent connections, input data, and differences across runs. Never arbitrarily discard slow runs; determine the cause and define exclusion rules before collecting data.

## Conclusion

A reproducible Java 26 benchmark requires a complete profile covering JDK build, JVM flags, application, OS, CPU, RAM, storage, container limits, and workload. Evaluation metrics must match the objective: startup to readiness, warmup, throughput, latency, memory, GC, or security overhead. For preview and incubator features, record the exact release, compile/run flags, and modules; performance results do not prove API stability. By keeping comparison conditions equivalent, repeating measurements, and preserving raw data, teams can explain performance changes and make reliable upgrade decisions.

## References

- [JDK 26 Documentation](https://docs.oracle.com/en/java/javase/26/)
- [The java Command – JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [The jcmd Command – JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [The jfr Command – JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jfr.html)
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/26/jfapi/)
- [OpenJDK JMH](https://github.com/openjdk/jmh)
- [JEP 517: HTTP/3 for the HTTP Client API](https://openjdk.org/jeps/517)
- [JEP 525: Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525)
- [JEP 529: Vector API (Eleventh Incubator)](https://openjdk.org/jeps/529)
