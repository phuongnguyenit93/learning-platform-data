# Comparing JVM Flags, Collectors, and Defaults Across Versions

## 1. Why Compare JVM Defaults When Changing JDKs?

An application can run with the exact same set of JVM flags on two JDKs and exhibit different behavior. A newer JDK may change default values, how the JVM automatically tunes settings based on CPU/heap, the default collector, worker thread counts, heap sizing, or how a flag is interpreted. Some flags become deprecated, renamed, obsolete, or removed.

Therefore, when upgrading a JDK, compare the **effective configuration the JVM actually uses**, not just the list of flags in startup scripts. Objectives include:

- Identifying which flags are explicitly set by the application versus chosen by JVM ergonomics.
- Detecting default changes across JDK releases, vendors, or builds.
- Verifying the active collector and related GC parameters.
- Checking heap, native memory, CPU count, and thread pools under the exact container limits.
- Classifying legacy flags to keep, replace, remove, or test further.
- Measuring startup, GC pauses, throughput, CPU, and memory to confirm impact.

Within the scope of RUNTIME_JVM_RUNTIME, this is part of explaining runtime behavior: the same bytecode can have different startup, GC, and JIT behavior when the JVM environment changes.

## 2. Three Types of Values to Distinguish

Not every number printed in JVM output is a "default" in the same sense.

### 2.1. Flag Default Value

This is the baseline value defined by the implementation/build when the operator passes no override. Values can differ by JDK release, vendor, OS, architecture, or build configuration.

### 2.2. Ergonomically Selected Value

HotSpot can compute values based on resources and runtime goals:

- CPU count visible to the JVM.
- Physical memory or container memory limit.
- Maximum heap size.
- Machine class / server-class configuration.
- Selected collector.
- Number of compiler/GC worker threads.

For example, `ParallelGCThreads` may be calculated by the JVM from available CPUs. This value is not necessarily a constant across every machine.

### 2.3. Operator-Overridden Value

Command line, environment variables, or launchers can override defaults:

- `-Xms`, `-Xmx`.
- `-XX:+UseG1GC`.
- `-XX:MaxRAMPercentage=...`.
- `-XX:ActiveProcessorCount=...`.
- `-Dproperty=value`.

When comparing two environments, you must know whether a flag came from the command line, environment, launcher, container platform, or ergonomics. Otherwise, it is easy to misattribute a configuration change to the JDK.

## 3. Classification of JVM Options

| Group | Examples | Purpose |
|---|---|---|
| Standard launcher options | `-cp`, `-jar`, `-m`, `-version` | Select launch mode and class/module path |
| `-X` options | `-Xms`, `-Xmx`, `-Xss`, `-Xint` | Common launcher/VM options |
| `-XX` options | `-XX:+UseG1GC`, `-XX:MaxRAMPercentage=70` | Control VM implementation behavior |
| System properties | `-Dfile.encoding=UTF-8` | Provide properties to the Java application |
| Environment variables | `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` | Supply options from the environment/launcher |
| Diagnostic options | `-XX:+UnlockDiagnosticVMOptions` and diagnostic flags | Support observation and troubleshooting |
| Experimental options | Experimental VM flags | Features requiring opt-in per JDK policy |

These categories do not share the same compatibility guarantees. Standard options have a clearer public contract; many `-XX` flags are implementation-specific and can change across releases or vendors.

### 3.1. Boolean and Numeric Syntax

Boolean flags generally take the form:

~~~bash
-XX:+UseG1GC
-XX:-UseG1GC
~~~

`+` enables and `-` disables. Numeric or string flags generally take the form:

~~~bash
-XX:MaxRAMPercentage=70
-XX:MaxGCPauseMillis=200
-XX:HeapDumpPath=/var/dumps
~~~

Exact names and units must be verified against the documentation of the target JDK. A flag may expect bytes, milliseconds, a percentage, or an enum value.

### 3.2. Product, Diagnostic, and Experimental

HotSpot classifies flags by support level. Some flags are available in standard configurations; some diagnostic or experimental flags require unlocking access first.

Example:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintFlagsFinal -version
~~~

Do not add `UnlockDiagnosticVMOptions` or `UnlockExperimentalVMOptions` just to make all old flags accepted. First determine whether the flag is necessary and supported in the target JDK.

## 4. Reading Effective Flag Values

HotSpot provides several ways to inspect the JVM configuration.

### 4.1. `-XX:+PrintFlagsFinal`

Command:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Prints the list of flags and their final values after the JVM processes settings. Output can indicate flag type, value, and source/tags depending on the JDK.

Filtering key flags on Linux:

~~~bash
java -XX:+PrintFlagsFinal -version 2>&1 \
  | grep -E 'Use.*GC|MaxHeapSize|InitialHeapSize|MaxRAMPercentage|ParallelGCThreads|ConcGCThreads|ActiveProcessorCount'
~~~

On PowerShell:

~~~powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
  Select-String 'Use.*GC|MaxHeapSize|InitialHeapSize|MaxRAMPercentage|ParallelGCThreads|ConcGCThreads|ActiveProcessorCount'
~~~

Run the same command on each JDK binary. Save the raw output alongside `java -version`, OS, architecture, and container limits.

### 4.2. `jcmd` on a Running Process

To inspect a JVM serving traffic, use the process PID:

~~~bash
jcmd 18420 VM.version
jcmd 18420 VM.command_line
jcmd 18420 VM.flags -all
jcmd 18420 VM.info
~~~

These commands help identify:

- The process's JDK/runtime version.
- The command line and arguments received.
- Current flag values.
- VM, heap, collector, and environment info reported by the VM.

Replace `18420` with the actual PID. Attach permissions, user identity, PID namespaces, and container boundaries can affect the ability to run `jcmd`.

### 4.3. `-XX:+PrintCommandLineFlags`

~~~bash
java -XX:+PrintCommandLineFlags -version
~~~

This option prints command-line flags and ergonomic selections reported by the JVM during startup. It is useful for seeing which parameters the JVM selected automatically, though it does not replace the full listing from `PrintFlagsFinal` or `jcmd VM.flags -all`.

### 4.4. Identifying the Flag Source

When comparing, record where each flag originated:

| Source | Meaning |
|---|---|
| Default/build | Baseline value of the JDK build |
| Ergonomic | Computed by the JVM from resources and policy |
| Command line | Passed directly at launch |
| Environment/launcher | Injected by scripts or environment variables |
| Management/diagnostic change | Modified at runtime if the flag supports it |

Do not conclude that the JDK changed a default if the new value actually came from `JAVA_TOOL_OPTIONS` or a deployment manifest.

## 5. Comparing JDKs Under Equivalent Conditions

A meaningful comparison table requires holding environmental variables constant:

- Same JDK vendor if the goal is to measure release-to-release changes.
- Exact feature version, update, build number, and runtime image recorded.
- Same OS distribution, kernel, and CPU architecture.
- Same container CPU/memory requests and limits.
- Same application artifact, dependencies, and classpath/module path.
- Same environment variables and JVM arguments.
- Same workload, warm-up, traffic mix, and dataset.

If you change JDK vendor, OS image, CPU architecture, and collector simultaneously, it becomes hard to isolate which factor caused a difference.

### 5.1. Baseline Matrix

| Attribute | Current JDK | Target JDK |
|---|---|---|
| Vendor/build | Record exact value | Record exact value |
| Java version | Record `java -version` output | Record `java -version` output |
| OS/architecture | Fixed | Fixed |
| Container CPU/memory | Fixed | Fixed |
| Active collector | Measured via flags/logs | Measured via flags/logs |
| Heap initial/max | Measure final values | Measure final values |
| GC worker threads | Measure final values | Measure final values |
| JVM flags origin | Default/ergonomic/override | Default/ergonomic/override |
| Startup/GC/throughput | Baseline | Comparison result |

Save both raw outputs and normalized diffs. Do not copy just a handful of flags and treat them as the entire configuration.

## 6. Default Collectors and Changes Across JDKs

The collector determines how the JVM reclaims the heap, coordinates application threads and GC threads, and balances throughput, pause time, and memory overhead.

### 6.1. Default Collector Is Not an Immutable Rule

In HotSpot, default collector selection depends on the release and ergonomics. A key historical milestone: for server-class configurations, Parallel GC was a common default in older JDKs; starting in JDK 9, G1 became the default collector for server-class configurations in HotSpot.

This does not mean every JVM across every vendor, OS, and machine type always chooses G1. Small machines, special configurations, user flags, or vendor builds can alter the selection.

Verify using actual flags and GC startup logs rather than relying on generic "Java default" assumptions untied to a specific version and build.

### 6.2. Common Collectors

| Collector | Common HotSpot Flag | Key Characteristics |
|---|---|---|
| Serial | `-XX:+UseSerialGC` | Single-threaded GC; suits small apps or low-CPU environments |
| Parallel | `-XX:+UseParallelGC` | Prioritizes throughput; pauses can be longer |
| G1 | `-XX:+UseG1GC` | Region-based heap, balances throughput and target pauses |
| ZGC | `-XX:+UseZGC` | Concurrent collector targeting low pauses; consider CPU/memory overhead |
| Shenandoah | `-XX:+UseShenandoahGC` | Concurrent compaction/evacuation with low pauses; availability depends on vendor/build |
| Epsilon | `-XX:+UseEpsilonGC` | No-op collector for special workloads/tests; does not reclaim dead objects |

Not every collector is present in every JDK build. Check `java -XX:+PrintFlagsFinal -version`, `java -XX:+PrintCommandLineFlags -version`, and vendor documentation. Epsilon is unsuitable for regular services because the heap will grow until exhausted.

### 6.3. Choosing a Collector by Workload

- Compute-heavy batch jobs may prioritize throughput and tolerate longer pauses.
- APIs requiring low tail latency may evaluate G1, ZGC, or Shenandoah.
- Small applications with few CPUs may fit Serial.
- Workloads with high allocation rates need measurement of concurrent GC CPU and memory headroom.

Do not pick a collector solely by name or a synthetic benchmark. Measure pause distributions, p95/p99 latency, throughput, CPU, and peak memory on real workloads.

## 7. G1, ZGC, and Collector Parameters

### 7.1. G1

G1 divides the heap into regions and prioritizes collecting regions yielding the most reclaimed space. It aims for a pause-time goal but does not guarantee every pause stays below the requested target.

Commonly examined flags:

- `-XX:MaxGCPauseMillis`: pause target used by the collector's heuristics.
- `-XX:InitiatingHeapOccupancyPercent`: threshold related to starting concurrent cycles in corresponding configurations.
- `-XX:G1ReservePercent`: reserve space to support evacuation.
- `-XX:ParallelGCThreads`: worker count for certain parallel GC phases.
- `-XX:ConcGCThreads`: worker count for concurrent phases per configuration.

Detailed meanings, defaults, and auto-tuning capabilities depend on the JDK. Do not set `MaxGCPauseMillis` equal to an SLO and assume the JVM will always achieve it; it is a control goal, not a hard deadline.

### 7.2. ZGC

ZGC performs most heavy work concurrently with the application to reduce pauses. In return, it requires CPU for concurrent work and may need heap headroom to handle allocations during GC cycles.

Across JDKs, ZGC has changed implementation modes, generational support, flags, and defaults. For example, generational ZGC evolved across releases and became the default direction in newer JDKs; do not copy generational flags from an older JDK without checking whether they are still supported or already the default.

Check flags and documentation for the exact release before using generation-related options.

### 7.3. Shenandoah and Vendor Availability

Shenandoah is included in some JDK distributions, though not every vendor/build provides it. Check the vendor's support matrix, backports, and support policy.

When switching vendors, a collector flag valid in the previous build may not exist in the new build.

### 7.4. Reading Collector Startup Logs

Unified logging in JDK 9+:

~~~bash
java -Xlog:gc=info,gc+init=info -version
~~~

For applications:

~~~bash
java -Xlog:gc*,gc+heap=info,safepoint=info:file=gc.log:time,uptime,level,tags \
     -jar app.jar
~~~

Startup logs show the initialized collector and GC configuration. Runtime logs show pauses, concurrent phases, heap occupancy, and safepoints.

On JDK 8, use legacy logging options such as `-Xloggc`, `-XX:+PrintGCDetails`, and `-XX:+PrintGCDateStamps`. Do not mix JDK 9+ unified logging syntax into a JDK 8 command line.

## 8. Heap Sizing and Container Ergonomics

### 8.1. `-Xms` and `-Xmx`

- `-Xms` sets initial heap size.
- `-Xmx` sets maximum heap size.

If unspecified, the JVM can compute heap sizing from available memory and runtime policies. Final values also depend on container awareness and percentage flags.

Do not compare `MaxHeapSize` between two JDKs if container memory limits differ.

### 8.2. RAM Percentage Flags

HotSpot provides flags such as:

- `-XX:InitialRAMPercentage`.
- `-XX:MinRAMPercentage`.
- `-XX:MaxRAMPercentage`.
- `-XX:MaxRAM`.

These influence how the JVM derives heap size from available memory. Exact semantics and defaults must be checked against the JDK build; do not treat a blog's default figure as universal across vendors.

### 8.3. Container Awareness

On Linux, modern HotSpot JDKs can detect container/cgroup limits. Support and defaults were backported differently across updates and vendors, especially in older JDK lines.

If the JVM sees host RAM instead of the container memory limit, it may size the heap too large and get OOM-killed by the container runtime. An incorrect CPU count can also cause the JVM to spawn too many GC/compiler workers.

Verify with:

~~~bash
java -XshowSettings:system -version
java -XX:+PrintFlagsFinal -version
~~~

For running processes:

~~~bash
jcmd 18420 VM.info
jcmd 18420 VM.flags -all
~~~

`-XshowSettings:system` is available on supporting JDKs; if absent, use `jcmd VM.info` and cgroup details from the container host.

### 8.4. CPU Count and Worker Threads

`Runtime.availableProcessors()` and JVM ergonomic decisions can depend on CPU quotas/cpusets. `-XX:ActiveProcessorCount=N` allows overriding the processor count the JVM uses for certain runtime decisions on supporting JDKs.

Do not set this flag arbitrarily. Setting it too high can cause GC/JIT CPU contention; setting it too low can reduce parallelism and throughput. Compare CPU throttling alongside GC worker counts.

## 9. Other Defaults to Inspect

| Group | Example Flags | Impact |
|---|---|---|
| Heap | `InitialHeapSize`, `MaxHeapSize`, `MaxRAMPercentage` | Heap capacity and memory pressure |
| GC threads | `ParallelGCThreads`, `ConcGCThreads` | CPU consumed by GC |
| Thread stack | `ThreadStackSize`, `-Xss` | Native memory and maximum thread count |
| Metaspace | `MetaspaceSize`, `MaxMetaspaceSize` | Class metadata capacity |
| Direct memory | `MaxDirectMemorySize` | Native memory used by direct buffers |
| Code cache | `ReservedCodeCacheSize` | Memory for compiled code |
| Compressed references | `UseCompressedOops`, `UseCompressedClassPointers` | Object layout and memory footprint |
| JIT | `TieredCompilation`, `CICompilerCount` | Warm-up, compilation CPU, and steady-state |
| Container | `UseContainerSupport`, `ActiveProcessorCount` | Recognition of CPU/memory limits |
| Encoding/locale | System properties and runtime data | File/protocol compatibility and formatting |

You do not need to pin every flag. The goal is to identify defaults that directly impact SLOs or correctness, then pin only the values that need control.

### 9.1. Thread Stack

`-Xss` sets the Java thread stack size using the launcher's syntax and units. Overly large stacks multiply native memory per thread; overly small stacks can trigger `StackOverflowError` on deep call chains.

Virtual threads have a different stack model than platform threads; do not extrapolate virtual thread memory cost from `-Xss` in the same way. When upgrading JDKs, verify which thread types the application actually uses.

### 9.2. Metaspace and Class Loading

Metaspace holds class metadata. Workloads using many class loaders, proxies, or dynamic class generation can grow Metaspace. `MaxMetaspaceSize` caps this area, though setting it too low can cause `OutOfMemoryError: Metaspace`.

Default sizing and GC interactions can change across JDKs. Monitor Metaspace used/committed and class unloading rather than watching only the heap.

### 9.3. Direct Memory and Native Memory

Direct buffers, JNI libraries, thread stacks, code cache, and GC structures consume native memory. `-Xmx` is not a cap on total process memory.

When changing JDKs or collectors, native memory overhead can shift. Measure RSS/PSS, Native Memory Tracking when appropriate, direct buffer pools, and container memory pressure.

## 10. Deprecated, Obsolete, and Removed Flags

A flag can go through a lifecycle:

1. Normally supported.
2. Deprecated with a warning.
3. Obsolete/ignored or no longer effective in certain configurations.
4. Removed from the JDK.

A prominent example: CMS GC was deprecated in JDK 9 and removed from HotSpot in JDK 14. Consequently, `-XX:+UseConcMarkSweepGC` is not a valid option on modern HotSpot JDKs where CMS has been removed.

When you see the error:

~~~text
Unrecognized VM option '...'
~~~

or a deprecated/obsolete flag warning:

- Identify which JDK emitted the message.
- Check the flag in the vendor's release notes and VM options documentation.
- Determine the original intent of the flag.
- Choose a replacement flag only if a supported equivalent exists.
- If the new default already meets requirements, drop the old flag.
- Run benchmarks and functional tests after the change.

Do not use `-XX:+IgnoreUnrecognizedVMOptions` to hide configuration errors in production. It can cause the JVM to start with part of its tuning silently unapplied, creating hard-to-detect discrepancies.

### 10.1. Distinguishing Deprecated and Removed

Deprecated means the provider warns against continuing to rely on the option/API; it may still work in the current release. Removed means the option/API no longer exists. Do not infer removal timing solely from a warning; check release notes for the exact JDK.

### 10.2. Flags Unsupported Across Vendors

Vendors may add different collectors, flags, or backports. A flag present in one distribution does not necessarily exist in another distribution of the same major version.

Record the vendor/build in the baseline and test the command line against the exact production binary. Do not treat a flag list from a developer machine as a universal contract across environments.

## 11. Workflow for Diffing Flags Between Two JDKs

### Step 1: Collect Metadata

~~~bash
java -version
java -XX:+PrintCommandLineFlags -version
java -XX:+PrintFlagsFinal -version > flags-final.txt 2>&1
~~~

Run separately on the old JDK and the new JDK. Record OS, architecture, container CPU/memory limits, and environment variables.

### Step 2: Collect from Live Processes

~~~bash
jcmd 18420 VM.command_line
jcmd 18420 VM.flags -all
jcmd 18420 VM.info
~~~

Run against each process after application startup. This uncovers flags injected by launchers, environment variables, or orchestration.

### Step 3: Normalize and Diff

Create a table with columns:

| Flag | Old JDK | New JDK | Source | Change | Decision |
|---|---|---|---|---|---|
| `UseG1GC` | Measured value | Measured value | Ergonomic/default | Yes/no | Keep/measure further |
| `MaxHeapSize` | Bytes | Bytes | Ergonomic/override | Delta | Verify |
| `ParallelGCThreads` | Measured value | Measured value | Ergonomic | Delta | Verify |
| `MaxRAMPercentage` | Measured value | Measured value | Default/override | Delta | Keep/drop |
| `ThreadStackSize` | Measured value | Measured value | Default/override | Delta | Evaluate memory |

Do not diff raw text and treat every difference as a problem. Internal or diagnostic flags exist that do not affect the application. Prioritize flags related to collectors, heap, CPU/threads, JIT, class loading, native memory, and security.

### Step 4: Classify Each Change

- **Keep:** flag remains supported and the explicitly set value is needed.
- **Drop:** old flag matches the new default or is no longer relevant.
- **Replace:** flag is deprecated/removed and has an official replacement.
- **Investigate:** changed default could affect SLOs or behavior.
- **Do not use:** experimental/diagnostic flag with no operational need.

### Step 5: Run the Same Workload

Compare startup, readiness, GC pause distribution, allocation rate, CPU, memory, throughput, and p95/p99. Use the same dataset, traffic profile, container limits, and warm-up duration.

## 12. Example: Comparing JDK 8 and JDK 17/21

Suppose a service previously ran HotSpot JDK 8 with flags:

~~~bash
java -Xms2g -Xmx2g \
     -XX:+UseParallelGC \
     -XX:ParallelGCThreads=8 \
     -XX:+PrintGCDetails \
     -XX:+PrintGCDateStamps \
     -Xloggc:/var/log/app/gc.log \
     -jar app.jar
~~~

When moving to JDK 17 or 21, do not copy the command line verbatim. Instead:

1. Check whether the flags still exist and whether their semantics changed.
2. Confirm the target collector: keep Parallel if throughput is the goal and benchmarks confirm suitability, or evaluate G1/ZGC against SLOs.
3. Replace legacy GC logging with unified logging on JDK 9+:

~~~bash
java -Xms2g -Xmx2g \
     -XX:+UseParallelGC \
     -Xlog:gc*,safepoint=info:file=/var/log/app/gc.log:time,uptime,level,tags \
     -jar app.jar
~~~

4. Verify that a 2 GiB heap fits container memory limits and native memory headroom.
5. Measure effective GC worker counts; drop `ParallelGCThreads=8` if ergonomics selects an appropriate value and pinning is unnecessary.
6. Compare pauses, CPU, throughput, and tail latency.

JDK 8 and JDK 17/21 can differ in default collector and logging mechanism. This example illustrates migration methodology rather than claiming the same flags are optimal for every service.

## 13. GC Logging and JFR to Validate Changes

### 13.1. Unified GC Logging

On JDK 9+:

~~~bash
java -Xlog:gc*,gc+heap=info,gc+ergo=debug,safepoint=info:file=gc.log:time,uptime,level,tags \
     -jar app.jar
~~~

Tags and levels can vary by JDK. Start at `info` level; raise to `debug` only when investigating a specific question, as verbose logging can increase overhead and disk usage.

On JDK 8, configure GC logging with legacy syntax and keep separate log files for comparison. Do not share the exact same logging command line between JDK 8 and JDK 17/21.

### 13.2. JFR

JFR helps examine impacts beyond GC:

- CPU execution samples.
- JIT compilation and compiler activity.
- Allocation and object lifetime.
- Thread scheduling, parking, and monitor contention.
- Class loading.
- File and network I/O.

Example starting a recording on supporting JDKs:

~~~bash
java -XX:StartFlightRecording=name=jdk-compare,settings=profile,duration=180s,filename=run.jfr \
     -jar app.jar
~~~

Generate a summary:

~~~bash
jfr summary run.jfr
~~~

Use the same recording settings when comparing. JFR event sets and semantics can change across JDKs; record the JDK build and settings.

## 14. Impact on Threads and JIT

Collector and ergonomic defaults affect background thread counts:

- GC worker threads.
- Concurrent GC threads.
- JIT compiler threads.
- Service/VM threads.
- Application platform threads.

Changing container CPU quotas can alter the thread counts the JVM automatically selects. If CPU throttling increases, pauses or compilation times can degrade even when application code is unchanged.

JIT flags such as `TieredCompilation`, `TieredStopAtLevel`, and `CICompilerCount` can also change by JDK or ergonomics. Do not pin compiler thread counts without measuring compiler queues, warm-up, and CPU contention.

With virtual threads, the number of virtual threads can be large while being multiplexed onto carrier platform threads. Distinguish logical thread counts from OS threads and GC/JIT workers. Do not use `-Xss` to estimate the total memory footprint of virtual threads.

## 15. Pre-JDK-Upgrade Checklist

### Metadata and Configuration

- [ ] Record vendor, feature version, update/build, OS, and architecture.
- [ ] Record container CPU/memory limits.
- [ ] Collect `PrintFlagsFinal`, `PrintCommandLineFlags`, and `jcmd VM.flags -all`.
- [ ] Collect command lines and environment variables.
- [ ] Identify which collector is actually running.

### Flags and Runtime

- [ ] Compare initial/max heap and RAM percentage flags.
- [ ] Compare GC worker/concurrent thread counts.
- [ ] Inspect thread stack, Metaspace, direct memory, and code cache.
- [ ] Check JIT/tiered compilation and CPU count.
- [ ] Audit deprecated, obsolete, removed, or vendor-specific flags.
- [ ] Verify container awareness and cgroup detection.

### Measurement and Rollout

- [ ] Capture GC logs and JFR with comparable settings.
- [ ] Run the same workload, dataset, and warm-up.
- [ ] Compare startup, pauses, throughput, p95/p99, CPU, and memory.
- [ ] Canary under production-like limits.
- [ ] Have rollback thresholds and verified command lines ready.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| One default applies to every JDK/vendor | Defaults depend on release, build, OS, architecture, and ergonomics |
| `PrintFlagsFinal` always shows original defaults | It reflects final values; check the source and overrides |
| The default collector never changes | HotSpot has changed defaults across releases and machine ergonomics |
| G1 guarantees every pause stays below `MaxGCPauseMillis` | It is a pause-time goal, not a hard guarantee |
| `-Xmx` caps total process memory | Native memory, thread stacks, Metaspace, and direct buffers sit outside the heap |
| Container CPU/memory do not affect JVM defaults | Container awareness can change heap sizing and worker counts |
| If the JVM accepts an old flag, it still works | Some flags are deprecated, ignored, or obsolete |
| `IgnoreUnrecognizedVMOptions` makes JDK upgrades safe | It can silently hide unapplied tuning |
| The same major JDK from two vendors has identical flags | Vendors can differ in collectors, flags, and backports |
| Diffing flags alone predicts performance | You must run workloads and measure GC/JIT/CPU/memory/latency |

## 17. Knowledge Check

1. Distinguish default, ergonomic value, and command-line override.
2. How do `PrintFlagsFinal`, `PrintCommandLineFlags`, and `jcmd VM.flags -all` differ in purpose?
3. Why must CPU/memory limits be fixed when comparing two JDKs?
4. At which JDK milestone did HotSpot change the default collector for server-class configurations?
5. What are the trade-offs between Serial, Parallel, G1, ZGC, and Shenandoah?
6. Why is `MaxGCPauseMillis` not a guarantee of maximum pause time?
7. How does container awareness affect heap and GC thread counts?
8. Which flag groups affect native memory outside the heap?
9. Distinguish deprecated, obsolete, and removed flags.
10. Why should `IgnoreUnrecognizedVMOptions` not be used to mask migration errors?
11. How do you design a flag-diff workflow and classify keep/drop/replace/investigate?
12. How do you use GC logs and JFR to prove a collector change is beneficial?

## 18. Key Takeaways

Effective JVM values result from JDK defaults, ergonomics, and command-line/environment overrides. When changing JDKs, record vendor/build, OS/architecture, and container CPU/memory limits; collect `PrintFlagsFinal`, `PrintCommandLineFlags`, `jcmd VM.flags -all`, and GC startup logs. Compare collectors, heap sizing, GC/compiler threads, stacks, Metaspace, direct memory, and JIT. Audit deprecated/obsolete/removed flags instead of ignoring warnings. Compare under identical workloads using GC logs, JFR, startup, pause distributions, throughput, p95/p99, CPU, and memory. Only retain or adjust tuning when backed by measurable evidence and a rollback path.
