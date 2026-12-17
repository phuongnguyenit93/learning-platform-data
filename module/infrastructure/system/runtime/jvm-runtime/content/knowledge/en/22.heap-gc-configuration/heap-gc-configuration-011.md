# Avoiding Mechanical Reuse of GC Flag Sets from Other JDKs or Workloads

## Lesson Objectives

Garbage collector (GC) flag sets frequently circulate in tuning articles, Docker images, startup scripts, or configs copied from another service. Copying such a flag set verbatim into your own application can cause JVM startup failures, unintentionally switch collectors, increase CPU/memory usage, or worsen latency. A configuration that worked on JDK 8 may no longer be valid on JDK 17 or 25; a configuration tuned for batch throughput can harm an API requiring low p99 latency.

GC flags only make sense within a specific context: JDK vendor and version, active collector, CPU architecture, container limits, heap size, allocation rate, live set, object lifetimes, and operational goals. The JVM also has ergonomics that automatically select many values for the environment. Changing one flag can disable or alter the JVM's automatic decisions.

This lesson helps you read and evaluate GC flag sets systematically. You will verify the actual runtime, classify flags by scope and support status, link flags to workload types, design repeatable tests, and know when to stick with defaults.

After this lesson, you will be able to:

- Explain why GC flag sets cannot be mechanically copied across JDKs or workloads.
- Distinguish collector selection, sizing, heuristic, diagnostic, and experimental flags.
- Verify JDK vendor/version, collector, JVM arguments, and effective flag values.
- Spot deprecated, removed, ignored, experimental, or build-specific flags.
- Evaluate the impact of heap size, CPU quota, container memory, and GC worker counts.
- Select metrics aligned with latency, throughput, and footprint objectives.
- Design single-factor benchmarks with baselines, warm-up, soak testing, and rollback.
- Explain risks of legacy configurations, over-tuning, and no-op flags.
- Write minimal, verifiable GC configurations suited to real workloads.

## 1. Why Should You Not Copy GC Flag Sets Verbatim?

A GC flag set reflects assumptions about an environment and goals. If those assumptions do not match the current application, the same configuration can produce different outcomes.

For example, a configuration might have been built for:

- JDK 8 running on a 32-core machine with a 32 GiB heap.
- A batch job running for hours, prioritizing throughput.
- A web service with a 2 GiB heap and a 2-core CPU limit.
- An application with a small live set yet a very high allocation rate.
- A system with a large live set needing steady latency.
- A container running on a node where multiple workloads contend for CPU.

You cannot assume these environments need the same collector, same heap sizing, or same GC worker counts.

### 1.1. Four Questions Before Using Any Flag

Before adding any flag, answer:

1. **Which problem does the flag address?** Long pauses, allocation pressure, insufficient heap, CPU contention, slow startup, or high footprint?
2. **Is the flag supported by the current runtime?** Present in the exact JDK vendor/build and platform?
3. **What does the flag affect?** Collector selection, heap sizing, worker count, heuristics, logging, or diagnostics?
4. **Is there data proving a change is needed?** Does the baseline demonstrate the corresponding issue?

If you cannot answer these questions, you have no basis to add the flag.

### 1.2. Flags Are Not Optimization Recipes

A flag name may sound like a direct outcome, yet its semantics are usually more nuanced:

- Some flags set soft bounds or targets, not guarantees.
- Some flags apply only to a single collector.
- Some flags provide starting values for adaptive heuristics.
- Some flags may be ignored by the JVM or no longer exist.
- Some flags are strictly for diagnostics or experimentation.
- Some values are computed by the JVM; hard-coding them can forfeit ergonomic benefits.

For instance, `-XX:MaxGCPauseMillis` in G1 is a soft pause goal for heuristics to balance work. It does not guarantee every pause stays shorter than that number.

## 2. Factors Governing GC Configuration

### 2.1. JDK Vendor and Version

Even within the same Java feature release number, vendor builds can differ in:

- Collectors compiled into the binary.
- Flags enabled, disabled, or marked experimental.
- Backported features and bug fixes.
- Default values and ergonomics.
- OS/CPU architecture support.
- Native access policies, container detection, and runtime packaging.

Record the full version string, vendor, and VM name. Writing just "Java 17" or "Java 21" is insufficient to reproduce a configuration.

### 2.2. Active Collector

G1, Parallel GC, Serial GC, ZGC, and Shenandoah each have distinct architectures, goals, and flag sets. A flag may:

- Make sense only for one collector.
- Be accepted without affecting the active collector.
- Not exist in the build.
- Be superseded by a new mechanism in another JDK.

Do not take a group of G1 flags and apply them to ZGC or Shenandoah. First confirm which collector is actually running.

### 2.3. Workload and Object Lifetimes

Key characteristics:

- **Allocation rate:** speed of object creation, typically measured in bytes/second.
- **Live set:** volume of objects remaining reachable after GC stabilizes.
- **Object lifetime:** whether objects are very short-lived, medium-lived, or long-lived.
- **Promotion rate:** rate at which objects are retained across generations/regions.
- **Humongous/large object allocation:** large objects can create specific pressure in G1.
- **Reference mutation:** rate of object graph mutations.
- **Concurrency:** number of concurrent requests/tasks and CPU contention level.
- **Burstiness:** whether allocations arrive steadily or in sharp surges.

Two applications with identical `Xmx` yet different allocation rates and live sets can require different GC strategies.

### 2.4. Operational Objectives

| Objective | What to Optimize | Acceptable Cost |
|---|---|---|
| Throughput | Useful work per second | Longer pauses if SLAs remain unaffected |
| Tail latency | Steady p95/p99/p999 | Higher CPU and memory overhead |
| Footprint | Low RSS/committed memory | Lower throughput or longer pauses |
| Startup | Startup time | Fewer runtime optimizations initially |
| Predictability | Low variance, steady behavior | Additional headroom may be used |
| Batch completion | Total time to finish | Pauses matter little without interactive SLAs |

Do not optimize one metric in isolation if it degrades a more critical objective.

## 3. JVM Ergonomics and Default Values

HotSpot includes ergonomics to choose collector, heap size, worker counts, and various parameters based on the environment. These decisions can depend on:

- CPUs detected by the JVM.
- Available memory or container limits.
- Heap size.
- VM type and platform.
- Selected collector.
- JDK version and vendor build.

Defaults are not necessarily perfect for every workload. However, they serve as a sensible baseline to measure before intervening.

### 3.1. Do Not Assume Defaults Match Across JDKs

Notable historical shifts:

- G1 became the default collector for many server-class HotSpot configurations starting in JDK 9; JDK 8 often picked different defaults via ergonomics.
- Unified logging was introduced in JDK 9; `-Xlog` syntax does not work verbatim on JDK 8.
- CMS was deprecated in JDK 9 and removed in JDK 14. Legacy configs containing `-XX:+UseConcMarkSweepGC` cannot be carried verbatim onto JDK 14+.
- ZGC and Shenandoah were integrated, transitioned support status, and added modes across multiple JDK releases; availability also depends on the build.
- Experimental flags can become product flags, change defaults, or be removed.

These milestones highlight why you must read version-specific documentation. Do not treat a blog post written for JDK 8 as valid guidance for a modern JDK.

### 3.2. Container Awareness

In containers, the JVM needs to know the CPU and memory the process is genuinely permitted to use. Container support and cgroup reading vary by JDK, vendor, OS, and cgroup version.

Check how many processors and how much memory the JVM sees. If the JVM detects host capacity instead of container quota, GC worker counts or heap ergonomics may be off. Flags like `-XX:ActiveProcessorCount` can adjust the processor count used in certain decisions, though it should be set only when misdetection is confirmed or an explicit cap is intended.

Do not set `-Xmx` equal to total container memory. The process also needs Metaspace, Code Cache, thread stacks, direct buffers, JNI/native libraries, and headroom for OS accounting.

### 3.3. Heap Sizing Is Not Comprehensive GC Tuning

- `-Xms` sets initial/minimum heap size per JVM behavior.
- `-Xmx` sets the maximum heap limit.
- `-XX:MaxRAMPercentage` and related percentage flags participate in ergonomics when no explicit heap bounds override them.
- `-XX:InitialRAMPercentage` affects initial heap sizing as supported by the JVM.

Setting `Xms` equal to `Xmx` can reduce resize fluctuations in some systems, but commits heap earlier and raises initial memory footprint. It is not a mandatory rule for every container.

## 4. Classify GC Flags Before Changing Them

### 4.1. Collector Selection Flags

Common examples on HotSpot:

| Flag | Meaning |
|---|---|
| `-XX:+UseSerialGC` | Selects Serial GC if supported by build |
| `-XX:+UseParallelGC` | Selects Parallel GC |
| `-XX:+UseG1GC` | Selects G1 |
| `-XX:+UseZGC` | Selects ZGC if supported by build/version |
| `-XX:+UseShenandoahGC` | Selects Shenandoah if supported by build/version |

Do not enable multiple collector selection flags at once assuming the JVM will combine them. The JVM has selection rules and may report conflicts or reject startup depending on combination/version.

### 4.2. Heap Sizing Flags

Examples:

- `-Xms`, `-Xmx`.
- `-XX:MaxRAMPercentage`.
- `-XX:InitialRAMPercentage`.
- `-XX:MinRAMPercentage`.
- `-XX:MaxMetaspaceSize`.

These flags govern the memory budget. Setting Metaspace limit too low can trigger class metadata pressure; setting `Xmx` too high can cause container OOM by leaving native memory without headroom.

### 4.3. Heuristic and Collector-Specific Flags

Examples you may encounter:

- G1: `-XX:MaxGCPauseMillis`, `-XX:G1ReservePercent`, `-XX:InitiatingHeapOccupancyPercent`, `-XX:G1HeapRegionSize`.
- Parallel GC: `-XX:ParallelGCThreads` and adaptive sizing flags.
- ZGC: flags governing heap headroom, concurrency, and uncommit, depending on JDK.
- Shenandoah: `-XX:ShenandoahGCMode`, `-XX:ShenandoahGCHeuristics`, and worker/pacing flags depending on build.

A flag name does not guarantee presence in every JDK. Always verify against the exact running binary.

### 4.4. Diagnostic and Experimental Flags

Some flags require explicit unlocking:

- `-XX:+UnlockDiagnosticVMOptions` for certain diagnostic flags.
- `-XX:+UnlockExperimentalVMOptions` for certain experimental flags.

Do not include unlock flags as a default boilerplate line in every config. Requiring an unlock indicates you must carefully assess stability, support, and intended purpose.

### 4.5. Logging and Diagnostic Flags

Logging flags provide observability, not direct collector optimization. Examples:

- JDK 9+: `-Xlog:gc*`.
- JDK 8: `-XX:+PrintGCDetails` and `-Xloggc:<file>` in legacy syntax.
- `-XX:+PrintFlagsFinal` to inspect flag values.
- `-XX:+PrintCommandLineFlags` to see flags chosen/displayed by the JVM at startup.

Do not leave overly verbose logging running indefinitely in production without accounting for overhead, disk I/O, or retention. Use time-bounded profiles or JFR.

## 5. Verifying the Actual JDK and Flags

### 5.1. Record Runtime Identity

~~~bash
java -version
java -XshowSettings:properties -version
~~~

Record:

- Vendor and full version string.
- VM name/version.
- OS name/version.
- OS architecture.
- Java home and runtime image.
- Container metadata exposed by the runtime.

If the application runs in a container image or custom runtime, check the exact executable used by the process. `java` in a terminal may differ from `java` in the service.

### 5.2. Inspect Command Line and Flags

~~~bash
java -XX:+PrintCommandLineFlags -version
java -XX:+PrintFlagsFinal -version
~~~

`PrintFlagsFinal` shows many final VM flag values, including ergonomic or overridden values. Output may list flag types and status markers; read the format for that exact JDK.

For a running process:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> VM.version
jcmd <pid> VM.info
~~~

Exact commands can vary by version and attach permissions. Run `jcmd <pid> help` to inspect supported commands.

### 5.3. Searching Specific Flags

On Linux/macOS:

~~~bash
java -XX:+PrintFlagsFinal -version 2>&1 | grep -E 'UseG1GC|UseZGC|UseShenandoahGC|MaxGCPauseMillis|MaxHeapSize'
~~~

On PowerShell:

~~~powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String 'UseG1GC|UseZGC|UseShenandoahGC|MaxGCPauseMillis|MaxHeapSize'
~~~

This is a quick lookup. To verify accurately, inspect the full output and note name, type, value, status, and value origin.

### 5.4. Verify Whether a Flag Actually Takes Effect

A flag accepted by the parser does not prove it affects the active collector. After startup:

1. Check the actual command line.
2. Check final flag values.
3. Confirm the collector via GC logs or MXBeans.
4. Check logs of ergonomic decisions.
5. Measure the metric the flag is expected to change.

If a flag does not appear, is ignored, or is unused by the active collector, do not keep it in configuration merely because the JVM exited without error.

## 6. Distinguishing Flags by Version and Support Level

### 6.1. Product, Diagnostic, and Experimental

Flags can belong to different support tiers. Product flags are normally the published runtime configuration interface; diagnostic flags serve investigations; experimental flags can change or vanish between releases.

Exact classifications appear in flag output and JDK documentation. Do not infer support status solely from a `-XX` prefix.

### 6.2. Deprecated and Removed

Deprecated flags may still work while emitting warnings or having replacements. Removed flags can prevent the JVM from starting.

A critical historical example is CMS: the CMS selection flag was removed in JDK 14. If a startup script still carries the CMS flag, upgrading the JDK can prevent the application from launching.

When upgrading the JDK, audit:

- Does the flag still exist?
- Did the flag's default change?
- Did the flag's semantics change?
- Is the collector still supported?
- Is an unlock flag still required?
- Did logging syntax change?
- Does the vendor build include custom backports or patches?

### 6.3. Do Not Rely on an Old Tuning Page

JDK tuning documentation can change between releases. Blogs or benchmarks often omit vendor, patch level, CPU quota, heap, workload, and other flags.

When conflicts arise, prioritize official documentation for the exact JDK vendor/version and verify against the runtime binary. Record source and date when committing a configuration to a repository.

## 7. Do Not Mix Flags Across Collectors

### 7.1. G1

G1 divides the heap into regions and balances pause targets against collection work. Flags like `MaxGCPauseMillis` are heuristic goals, not hard real-time guarantees.

Certain G1 flags should only be adjusted when logs reveal a corresponding issue. For example, reserve and marking thresholds govern free-region availability and concurrent marking start timing. Setting them too low or too high introduces different trade-offs.

Do not copy a set of G1 flags onto ZGC or Shenandoah because those collectors operate differently.

### 7.2. Parallel GC

Parallel GC usually prioritizes throughput using multiple workers during GC phases. Increasing worker counts can shorten GC work when CPU has headroom, yet compete with application threads for CPU in small containers.

If CPU quota is only a couple of cores, setting GC worker counts to host core counts can cause oversubscription. Verify how many CPUs the JVM detects and measure application CPU throttling.

### 7.3. ZGC

ZGC targets short pauses with most GC work running concurrently. Concurrent work cost and memory headroom still matter. Flags and modes have evolved across JDK releases.

Do not apply G1-specific flags to ZGC. Start from the minimal configuration recommended by current JDK documentation, confirm ZGC is actually running, and only then test evidence-backed tuning options.

### 7.4. Shenandoah

Shenandoah also performs concurrent marking and relocation to reduce pauses. Availability and modes depend on JDK vendor/build. Some flags may exist only in specific releases.

Do not assume every OpenJDK binary includes Shenandoah. Verify the flag and collector in the exact runtime, then measure concurrent CPU, pacing, evacuation reserve, and recovery behavior.

### 7.5. Serial GC

Serial GC can fit small applications, few threads, or severely constrained environments. Do not choose a collector based solely on labels like "lightweight" or "simple"; measure startup, throughput, pauses, and footprint on the real application.

## 8. Same Collector, Different Workloads Still Need Different Configs

| Workload | Characteristics | Tuning Questions |
|---|---|---|
| Latency-sensitive API | p99 matters, request bursts | Which pauses affect requests? Does concurrent GC have enough CPU? |
| Batch throughput | Long-running work, low interactivity | How do total throughput and completion time change? |
| Allocation-heavy | Creates many short-lived objects | What are allocation rate, young collections, and GC CPU? |
| Large live set | Many long-lived objects | Are heap headroom and marking/compaction sufficient? |
| Small container | Low CPU/memory quota | Does the JVM detect quota accurately? How much native headroom remains? |
| Mixed workload | Multiple task types, uneven bursts | Can one profile handle both peak and off-peak hours? |
| Startup-sensitive | Frequent scale-out | How do heap pre-touch, initial heap, and warm-up affect startup? |

### 8.1. Example: Batch vs. API

A batch job may tolerate a pause of a few hundred milliseconds if total processing time drops. An API with a 100 ms p99 SLA may not tolerate that same pause.

Copying the batch config onto the API may preserve throughput while breaching the tail latency SLA. Conversely, a collector and tuning optimized for low pauses may consume extra CPU and reduce batch throughput.

### 8.2. Example: Identical Heap Size, Different Live Sets

Two applications both have an 8 GiB `Xmx`:

- Application A has a 1 GiB live set, high allocation rate, and short-lived objects.
- Application B has a 7 GiB live set, long-lived objects, and little free headroom.

Identical `Xmx` does not mean identical GC behavior. Application B has much less room to collect/relocate, whereas Application A may need to manage allocation churn.

### 8.3. Example: Same Application, Different Containers

Running on a 32-core host while the container is capped at 2 CPUs. If the JVM or GC worker sizing assumes 32 cores, concurrent work can contend heavily for CPU. Inspect container detection and actual quota before adjusting worker flags.

## 9. Common Mistakes When Tuning Mechanically

### 9.1. Copying Every Flag from a Benchmark

A benchmark usually reflects only one workload and one environment. Without raw data, JDK version, CPU/memory limits, and full command lines, you cannot know which flag produced the result.

### 9.2. Setting Too Many Flags at Once

If you change collector, `Xmx`, `Xms`, worker counts, pause target, and thresholds all at once, you cannot tell which factor helped or hurt results.

Test one hypothesis at a time, or use a well-structured experimental matrix when investigating interactions.

### 9.3. Tuning for Average Instead of Tail Latency

Average pause can look low while a few outlier pauses drive p99/p999 request latency. Measure pause distributions and request latency on the same timeline.

### 9.4. Enlarging the Heap to Mask Allocation or Retention

Raising `Xmx` can delay GC while also raising memory footprint and risking container OOM. If live set grows due to a leak, a larger heap only postpones failure.

### 9.5. Shrinking the Heap to Force More Frequent GC

A smaller heap can make GC run more often, raising CPU overhead and lowering throughput. Do so only for a specific reason, such as footprint limits and measurements showing the current heap exceeds budget.

### 9.6. Scaling GC Threads to Host Core Count

Container CPU quota may be smaller than host core count. Too many GC workers can throttle the application. Check CPU quota, `ActiveProcessorCount`, GC worker counts, and CPU utilization.

### 9.7. Disabling Explicit GC Without Checking Callers

`-XX:+DisableExplicitGC` can be helpful in some apps, yet a library or framework may rely on explicit GC for specific behavior. Measure and inspect call sites before enabling.

### 9.8. Forcing Xms Equal to Xmx in Every Environment

This can stabilize heap size while raising early memory commitment. With many containers scaling out, startup memory can rise noticeably. Evaluate startup, RSS, and node density.

### 9.9. Assuming an Accepted Flag Has an Effect

A flag may be parsed without influencing the active collector, or have no effect because another heuristic dominates. Verify final values, logs, and metrics.

## 10. Verifiable Tuning Workflow

### Step 1: Freeze the Baseline

Record:

- Full JDK vendor/version and VM version.
- OS, architecture, container runtime, and cgroup mode.
- CPU quota/cpuset, memory limit, and PID limit.
- Heap `Xms`/`Xmx` and all JVM arguments.
- Environment variables that can inject JVM options.
- Actual collector.
- Application, framework, and native library versions.
- Workload, concurrency, payloads, and test duration.

### Step 2: Capture Metrics Before Changing Anything

Measure at minimum:

- Request p50/p95/p99/p999 or batch completion time.
- Throughput and error rate.
- GC pause count/duration/distribution.
- Concurrent GC duration and CPU cost.
- Allocation rate and post-GC live set.
- Heap used/committed/max.
- RSS, container memory, and CPU throttling.
- Full GC, degenerated GC, allocation stalls/pacing if exposed by the collector.
- Thread counts and GC worker counts.

### Step 3: Pinpoint a Specific Problem

Examples:

- p99 rises alongside GC pause outliers.
- Throughput drops due to high GC CPU.
- Container OOM even though heap used never touched `Xmx`.
- Allocation stalls appear during bursts.
- GC lacks headroom for the live set.
- JVM chooses worker counts ill-suited to CPU quota.

Only change flags that bear a plausible causal relationship to the observed problem.

### Step 4: Verify Flags and Documentation

- Find the flag in `PrintFlagsFinal`.
- Check product/diagnostic/experimental status.
- Confirm the flag belongs to the active collector.
- Read docs for the exact JDK vendor/version.
- Verify current value and override source.
- Confirm the flag is not deprecated/removed.

### Step 5: State One Hypothesis

Example: "In this API workload, GC workers are competing with application threads within a 2-core CPU quota. Lowering worker counts may improve request p99 while potentially stretching concurrent cycles."

The hypothesis must state both expected outcomes and trade-offs to watch.

### Step 6: Change One Factor

Change one flag or one directly coupled parameter group. Record:

- Old value.
- New value.
- Rationale.
- Applicable JDK/platform.
- Metrics expected to change.
- Rollback criteria.

Do not add an opaque bundle of flags just for "overall optimization".

### Step 7: Run Repeated Benchmarks

- Use the same dataset/request mix.
- Warm up before measuring.
- Hold concurrency and duration steady.
- Run long enough to cover multiple GC cycles.
- Repeat across multiple runs.
- Compare medians and tail percentiles.
- Monitor CPU, RSS, and container throttling.

### Step 8: Test Peaks and Failure Modes

Beyond average cases, test:

- Allocation bursts.
- Largest live set.
- Traffic spikes.
- Native memory growth.
- Full/degenerated GCs.
- OOMs and container kills.
- Startup/restart and rolling deployments.

### Step 9: Accept or Roll Back

Keep the flag only if it improves the defined objective without causing regressions beyond tolerance. Document evidence and applicability limits. If results are unclear or non-reproducible, revert to baseline.

## 11. Logging and Observation Before Tuning

### 11.1. JDK 9 and Later: Unified Logging

~~~bash
java -Xlog:gc*,gc+ergo=debug:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Run `java -Xlog:help` to inspect tags, levels, and output options supported by the runtime.

Key information to inspect:

- Collector and phases.
- Pause duration.
- Pre-/post-collection heap occupancy.
- Concurrent phase duration.
- Ergonomic decisions.
- Humongous allocations or region behavior with G1.
- Pacing/recovery events if exposed by the collector.

### 11.2. JDK 8: Legacy GC Logging

~~~bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log -jar app.jar
~~~

Legacy syntax and options differ from unified logging. Do not copy `-Xlog` verbatim from JDK 17 onto JDK 8.

### 11.3. jcmd

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
jcmd <pid> VM.info
~~~

`jcmd` requires attach permissions and compatibility with the process. Do not attach using a different-version JDK tool without confirming support.

### 11.4. GarbageCollectorMXBean

Java APIs can expose collector names and collection counts/times:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

for (GarbageCollectorMXBean gc :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.printf(
            "%s count=%d timeMs=%d%n",
            gc.getName(),
            gc.getCollectionCount(),
            gc.getCollectionTime());
}
~~~

Count/time values are cumulative and may return `-1` if unsupported. They do not replace GC logs or JFR when phase-level detail is needed.

### 11.5. JFR

JFR can link GC events with allocations, thread scheduling, CPU, and application behavior. Use an appropriate recording profile, bound duration, and compare on identical workloads. Event availability varies by JDK.

## 12. Minimal Scenario-Based Configuration Examples

The examples below illustrate starting points only. They are not default optimal profiles for every application. Verify collectors and flags on the exact binary.

### 12.1. Baseline with G1

~~~bash
java -XX:+UseG1GC -Xms1g -Xmx4g -Xlog:gc* -jar app.jar
~~~

Use when G1 is in the build and you want a baseline with clear heap bounds. Do not add extra G1 tuning flags until logs reveal an issue.

### 12.2. G1 with Pause Target

~~~bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=200 -Xmx4g -Xlog:gc*,gc+ergo=debug -jar app.jar
~~~

Pause target is a heuristic goal, not a hard SLA. If set too low, G1 may spend more resources trying to hit the target and lower throughput. Pick a target from SLAs and measure results.

### 12.3. Parallel GC for Throughput

~~~bash
java -XX:+UseParallelGC -Xmx4g -Xlog:gc* -jar batch.jar
~~~

Use as a comparison run for batch workloads. Measure throughput and total completion time alongside pause distributions. Do not assume Parallel GC is always faster than G1.

### 12.4. ZGC or Shenandoah

~~~bash
java -XX:+UseZGC -Xmx8g -Xlog:gc* -jar app.jar
~~~

Or on builds including Shenandoah:

~~~bash
java -XX:+UseShenandoahGC -Xmx8g -Xlog:gc* -jar app.jar
~~~

These collectors require matching JDK version, vendor, and platform support. Do not add G1-specific flags to these configurations. Measure concurrent CPU, heap headroom, allocation pacing, and p99.

### 12.5. Container-Aware Heap Sizing

~~~bash
java -XX:MaxRAMPercentage=65 -Xlog:gc* -jar app.jar
~~~

This merely illustrates percentage-based sizing when you want the JVM to calculate heap from its perceived memory basis. Verify actual cgroup limits, native memory consumers, and headroom before picking a percentage. If configuring `Xmx` explicitly, know which flag takes precedence.

## 13. Reading Configuration When JVM Options Come from Multiple Sources

A service can receive JVM options from many places:

- Entrypoint command line.
- Environment variables such as `JAVA_TOOL_OPTIONS` or `JDK_JAVA_OPTIONS`.
- Startup scripts or service managers.
- Container image defaults.
- Buildpack/platform launchers.
- Framework runtime configurations.

Inspecting deployment files without inspecting the live process command line can miss flags injected from the environment.

### 13.1. Verify the Actual Command Line

Run `jcmd <pid> VM.command_line` and `VM.flags -all` on the running process. Cross-check against deployment environments/configurations.

### 13.2. Record Provenance

| Attribute | Example to Record |
|---|---|
| Flag | Name and value |
| Source | Container args, environment, service file |
| JDK | Vendor and full version |
| Collector | Actual collector |
| Purpose | Metric/issue targeted |
| Evidence | Benchmark, log, or incident |
| Owner | Responsible team/component |
| Review date | When to re-evaluate |

This makes it easier to retire obsolete flags when upgrading JDKs or when workloads change.

## 14. Tuning in Container Environments

### 14.1. Memory Budget

~~~text
container limit
  >= Java heap committed/used
   + Metaspace
   + Code Cache
   + thread stacks
   + direct/native buffers
   + GC/JVM native structures
   + native libraries/allocator
   + OS/accounting headroom
~~~

This is a budgeting model, not an exact sum of arbitrary metrics. Some values can overlap or follow different accounting rules.

### 14.2. CPU Quota

Concurrent GC workers share CPU with application threads. If a container has a low quota, GC can take longer to finish and the application can face throttling.

Monitor CPU usage, throttled time, GC worker counts, and request latency simultaneously. Do not base container worker counts on host core counts.

### 14.3. Restarts and Scale-Out

A flag reducing pauses after warm-up may slow startup or increase initial memory. When workloads scale out frequently, startup time and launch memory can matter as much as steady-state runtime latency.

Benchmark cold start, warm-up, steady state, and shutdown together.

## 15. JDK Upgrades: Auditing GC Flags

Before upgrading the JDK:

1. Capture command line and final flags from the old runtime.
2. Save GC logs/JFR and baseline benchmarks.
3. Read release notes and the GC tuning guide for the target JDK.
4. Check whether each flag still exists and keeps identical semantics.
5. Check collector availability and any new default collector.
6. Remove deprecated/removed flags or replace them per official guidance.
7. Run smoke tests to catch startup failures.
8. Run benchmarks and soak tests on the target JDK.
9. Compare p99, throughput, CPU, RSS, and GC behavior.
10. Prepare rollback to a known binary/configuration.

Do not upgrade the JDK and overhaul all GC flags at once if your goal is isolating regression causes. Separate changes so effects can be attributed.

## 16. Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Copying flags from blogs without noting JDK | Invalid flags or changed defaults | Verify against vendor/version |
| Using G1 flags with ZGC | No effect or rejected | Use only flags belonging to the active collector |
| Enabling experimental flags casually in production | Behavior/support can change | Verify status and vendor policy |
| Setting Xmx close to container limit | OOM from native memory | Build a memory budget and preserve headroom |
| Scaling GC threads to host CPU | CPU throttling/contention | Base on quota and measure worker counts |
| Setting pause target too low | Lower throughput, higher GC work | Choose target per SLA and benchmark |
| Tuning multiple flags together | Unknown which change had effect | Test one hypothesis at a time |
| Keeping old flags after JDK upgrade | Startup failure or no-op flags | Audit every flag before upgrading |
| Measuring only average pauses | Misses p99/p999 outliers | Measure distributions and request latency |
| Using `System.gc` to force test outcomes | Masks lifecycle issues, distorts workloads | Measure cleanup via APIs and GC logs |
| Watching only heap usage | Misses native/container memory | Cross-check RSS, NMT, and cgroup |
| Not recording provenance | Hard to remove flags later | Save purpose, source, and evidence |

## 17. Practice Exercises

### Exercise 1: Comparing Flags Across Two JDKs

1. Run the same application on two different JDK feature releases.
2. Record `java -version`, vendor, and VM name.
3. Collect `PrintFlagsFinal` from each runtime.
4. Compare collector selection, heap sizing, and related flags.
5. Find flags that no longer exist or changed status.
6. Document differences and explain why flag sets cannot be copied verbatim.

Do not mix two different vendors if your goal is isolating version impact; if unavoidable, note both variables.

### Exercise 2: Isolating One Flag's Effect

1. Pick an observed issue, such as high p99 pauses.
2. Capture a baseline under identical workload.
3. Pick one flag directly tied to the active heuristic.
4. Verify flag support and final value.
5. Change one value.
6. Run multiple trials and compare pause distribution, throughput, CPU, and RSS.
7. Keep or roll back per acceptance criteria.

### Exercise 3: Throughput vs. Latency Workloads

Create two test profiles:

- Batch: prioritizes throughput and completion time.
- API: prioritizes p99 latency.

Run the same collector with the same heap to observe workload differences. Then test another collector if supported by the runtime. Record GC CPU, pauses, allocation rate, live set, and request latency.

### Exercise 4: Container Quotas

1. Run the application on a host with uncapped CPU.
2. Re-run inside a container with a lower CPU quota.
3. Record processors detected by the JVM, GC worker count, and CPU throttling.
4. Compare GC cycle duration and request latency.
5. Test `ActiveProcessorCount` or worker tuning only if detection/worker sizing is confirmed as the cause.
6. Re-measure and document trade-offs.

### Exercise 5: Auditing Legacy Flags

Take a sample startup script containing legacy flags from an earlier JDK. Test it on a newer runtime in a test environment, capture startup errors or warnings, determine whether each flag was deprecated/removed or changed semantics, and update configuration per official documentation.

## 18. Checklist Before Merging a GC Configuration

- Have JDK vendor and full version been recorded?
- Have OS, architecture, container memory, and CPU quota been identified?
- Has the actual collector been verified?
- Does the flag exist in the exact binary?
- Is the flag product, diagnostic, or experimental?
- Is the flag deprecated or removed?
- Does the flag belong to the active collector?
- Does the final value match the intended setting?
- Are a baseline and specific hypothesis documented?
- Is the benchmark workload representative of production?
- Were p95/p99, throughput, CPU, RSS, and GC behavior measured?
- Were peak allocations, bursts, and shutdown tested?
- Are acceptance criteria and a rollback plan defined?
- Are provenance and owner recorded for every flag?
- Is there a review plan for JDK upgrades?

## Key Takeaways

There is no single optimal GC flag set for every JDK, collector, and workload. Flags depend on vendor/version, support status, CPU/memory quotas, heap, allocation rate, live set, and latency/throughput/footprint goals. Use current defaults as your baseline, verify the runtime via version, command line, final flags, and GC logs, and change flags only with supporting hypotheses and data. An accepted flag does not guarantee an effect; a pause target is not a guarantee; `Xmx` is not total process memory; and legacy configs can be deprecated or removed in newer JDKs. Change one factor at a time, benchmark repeatedly on representative workloads, measure tail latency alongside throughput, CPU, and memory, and document provenance and rollback. Without evidence requiring tuning, keep configurations minimal and let JVM ergonomics do its job.
