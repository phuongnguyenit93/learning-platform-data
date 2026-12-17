# Ergonomics and How the JVM Chooses Initial Configuration

When running the `java` command without specifying every parameter, the JVM still must decide many values to begin operating: initial and maximum heap sizes, garbage collector (GC), the number of processors visible to the runtime, thread stack size, and several other execution settings. The mechanism for automatically selecting these values is called **JVM ergonomics**.

Ergonomics enables applications to run across many machines and environments without requiring operators to set every parameter manually. However, automatically selected values depend on JDK version, vendor, operating system, architecture, host or container resources, and launch options. Therefore, you need to know which resources the JVM sees, which values are decided by ergonomics, and how to inspect the actual configuration before tuning.

## 1. What Is JVM Ergonomics?

**Ergonomics** is the mechanism a JVM implementation uses to select default settings based on the execution environment and runtime design goals. This mechanism is particularly prominent in HotSpot, where the JVM can automatically compute memory parameters, choose a default collector, and adjust execution settings.

Ergonomics is not a mandatory algorithm defined in the JVM Specification. The specification defines the behavior of the abstract virtual machine; each implementation is free to decide how internal values are chosen so long as relevant contracts are upheld. Therefore, two JVMs can run the same bytecode yet pick different heap, GC, JIT, or threading configurations.

Decisions can be grouped into three categories:

| Category | Example | How Decided |
|---|---|---|
| Initial configuration | Initial heap, max heap, default collector | Estimated from resources and runtime policies at startup. |
| Platform-specific configuration | Default stack, compiler thread count, compressed references | Depends on CPU architecture, OS, JVM build, and address space limits. |
| Runtime adjustment | Heap region sizes, GC scheduling, JIT compilation levels | Runtime observes workload and execution data to adjust within permitted bounds. |

Not every value changes continuously at runtime. Some values are chosen once at startup; some collectors adjust heap usage while the application runs; some parameters remain fixed to operator-specified limits.

## 2. Information the JVM Uses to Select Configuration

Before choosing values, the runtime needs to know its execution environment. Key inputs include:

- **Available memory:** physical RAM recognized by the JVM, container memory limits, or OS-imposed limits.
- **Available CPUs:** logical CPU count, allowed CPU set, CPU quota, and affinity constraints.
- **Architecture and OS:** 32-bit vs. 64-bit, native platform, address space limits, and system characteristics.
- **JVM version and build:** HotSpot, OpenJ9, or another implementation; JDK version and version-specific default changes.
- **Operator options:** `-Xms`, `-Xmx`, `-XX` flags, system properties, and options injected via environment variables or scripts.
- **Execution mode:** server vs. desktop application, container limits, and operator-configured throughput or latency goals.

In container environments, recognizing CPU and RAM limits is especially important. If the JVM sees only the host machine's resources instead of container limits, it may choose a heap or thread count far too large for the resources actually allocated to the container.

## 3. Heap Ergonomics

### 3.1 Initial Heap and Maximum Heap

The two most common parameters are:

- `-Xms`: initial heap size, which also sets the minimum heap size under HotSpot's interpretation.
- `-Xmx`: maximum heap size the JVM is allowed to use.

Example:

```bash
java -Xms256m -Xmx2g -jar service.jar
```

This command requests the heap to start at 256 MB and not grow beyond 2 GB. Actual heap usage may not consume all committed capacity; `-Xmx` is a maximum ceiling, not the amount of memory the application always uses.

If `-Xms` or `-Xmx` is omitted, HotSpot selects values automatically based on the RAM it considers available and the ergonomics rules of the running version. In many modern HotSpot builds, `MaxRAMPercentage` is used to compute the maximum heap limit as a percentage of recognized RAM. Default values and formulas can change by version, architecture, and build.

### 3.2 Memory Percentage Parameters

HotSpot provides several flags to adjust automatic heap calculation:

| Flag | Role |
|---|---|
| `-XX:InitialRAMPercentage` | Percentage of RAM used as the basis for initial heap when `-Xms` is unset. |
| `-XX:MaxRAMPercentage` | Percentage of RAM used as the basis for max heap when `-Xmx` is unset. |
| `-XX:MinRAMPercentage` | Percentage parameter used in max heap calculation for low-RAM environments under HotSpot rules; the flag name often causes the misconception that it is a minimum heap ratio. |
| `-XX:MaxRAM` | Limits the amount of RAM HotSpot uses as the baseline for certain ergonomics calculations. |

Illustrative example:

```bash
java -XX:MaxRAMPercentage=60.0 -jar service.jar
```

This command asks HotSpot to use a 60% ratio when calculating max heap from the RAM it detects. This is not a universal default recommendation for every container. The remaining RAM must be sufficient for Metaspace, code cache, thread stacks, direct buffers, GC structures, native libraries, and process overhead.

When `-Xmx` is set explicitly, the limit specified by `-Xmx` governs instead of automatic calculation via `MaxRAMPercentage`. When `-Xms` is set, the initial heap value is also fixed explicitly. Check all arguments and configuration sources because scripts or environment variables may add options not visible in a short terminal command.

### 3.3 Heap Is Not Total Process Memory

A JVM can consume substantial memory outside the Java heap:

| Component | Contents |
|---|---|
| Java heap | Java objects and arrays. |
| Metaspace | Class metadata in HotSpot. |
| Code cache | JIT-compiled machine code and related data. |
| Thread stacks | Native stacks of Java threads and internal threads. |
| Direct/native memory | Direct buffers, JNI allocations, native libraries, and other off-heap memory. |
| Runtime/GC overhead | Management tables, collector structures, compilers, and internal JVM data. |

Consequently, setting `-Xmx` equal to the entire container memory limit can cause the process to be killed by the OS for exceeding limits, even before the heap reaches `-Xmx`. Leave headroom for native memory and the expected thread count. Appropriate headroom must be measured against the real application and runtime.

## 4. Container Awareness: What Resources Does the JVM See?

### 4.1 cgroup Limits and Host Resources

Containers typically share the host kernel while being constrained by cgroups. For example, a container might run on a 32-CPU, 128 GB RAM host yet be allocated only a quota equivalent to 2 CPUs and a 2 GB memory limit.

If the JVM detects cgroups accurately, ergonomics can rely on container limits rather than full host resources. Modern HotSpot builds on Linux support container awareness via `UseContainerSupport`; exact support depends on JDK version, update level, and cgroup type.

Commonly related parameters:

- `-XX:+UseContainerSupport`: enables container limit detection on supporting HotSpot builds; on many modern Linux builds this is enabled by default.
- `-XX:-UseContainerSupport`: disables container detection, causing the JVM to fall back to other system info.
- `-XX:ActiveProcessorCount=N`: instructs the JVM to use the specified available CPU count for certain ergonomics decisions, regardless of what the OS reports.

Do not assume every Java version detects every cgroup variant identically. When running on Kubernetes, Docker, or other container platforms, verify using tools from the deployed JVM.

### 4.2 CPU Requests and CPU Limits in Containers

In Kubernetes, CPU requests primarily guide scheduling and resource allocation; CPU limits enforce CPU usage caps via the container runtime mechanism. The JVM typically needs to recognize the effective quota/cpuset to calculate the processor count used for ergonomics.

The processor count seen by the JVM can affect:

- `Runtime.getRuntime().availableProcessors()`.
- Size or parallelism of the common `ForkJoinPool` and certain frameworks.
- GC and compiler thread counts.
- Other internal policies based on CPU count.

If a container is CPU-limited yet the JVM detects too many processors, the application may spawn too many workers or internal threads, increasing CPU contention and context switching. If fewer CPUs are detected than actually allocated, parallelism may underutilize available resources.

### 4.3 Inspecting Container Awareness

On supporting HotSpot builds, view system and container details with:

```bash
java -XshowSettings:system -version
```

For more detailed logs on container detection on Linux HotSpot:

```bash
java -Xlog:os+container=trace -version
```

If the JVM does not detect limits accurately, check the JDK version, cgroup version, read permissions on cgroup files, and container runtime configuration. You can use `-XX:ActiveProcessorCount` to cap the CPU count the JVM uses for ergonomics in some scenarios, though you must verify its effect on GC, compilers, and frameworks.

## 5. Garbage Collector Ergonomics

### 5.1 JVM Selects a Default Collector

The default collector depends on JVM implementation, version, platform, and build mode. With HotSpot, G1 has been the default collector on many modern server configurations since JDK 9; older JDKs or different platforms may have different defaults. You cannot deduce the collector merely from knowing an application uses Java.

HotSpot includes several collectors targeting different goals, for example:

| Collector | General Goal |
|---|---|
| Serial GC | Reduces footprint and complexity on small apps or constrained environments; collects primarily with a single thread. |
| Parallel GC | Prioritizes throughput by using multiple threads for several GC phases. |
| G1 GC | Balances throughput and latency, dividing the heap into regions and pacing work toward pause goals. |
| ZGC | Aims for short pauses using concurrent phases; characteristics and capabilities evolve by version. |
| Shenandoah | Concurrent collector focused on reducing application pause times; availability depends on build and platform. |

This table describes general goals, not performance guarantees. Collector names, availability, and defaults must be confirmed on the active JDK build.

### 5.2 Pause Targets Are Not Hard Guarantees

Some collectors such as G1 allow setting a pause-time target with an option like:

```bash
java -XX:MaxGCPauseMillis=200 -jar service.jar
```

This is a goal the collector uses during planning, not a guarantee that every GC pause stays below 200 ms. If the live set is large, the allocation rate is high, or the heap limit is tight, the collector may miss the target.

Similarly, choosing a throughput-oriented or low-latency collector cannot rest solely on the application's name. Measure pause distribution, throughput, allocation rate, CPU usage, and memory consumption under a representative workload.

### 5.3 Specifying a Collector Explicitly

If you need to specify a collector explicitly on HotSpot, use the corresponding flag, for example:

```bash
# Select Parallel GC
java -XX:+UseParallelGC -jar batch-job.jar

# Select G1 GC
java -XX:+UseG1GC -jar service.jar

# Select Serial GC
java -XX:+UseSerialGC -jar small-tool.jar
```

These options belong to HotSpot and are not standard options across all JVMs. Some collectors are absent from certain distributions or architectures. When specifying a collector explicitly, the operator overrides the default choice made by ergonomics.

## 6. Other Ergonomic Choices

### 6.1 Compressed Oops

On 64-bit JVMs, object references can require more bits than on 32-bit JVMs. HotSpot can enable **Compressed Ordinary Object Pointers (Compressed Oops)** to represent certain references in compressed form, reducing reference size and potentially saving heap and cache memory.

Whether this mechanism is enabled depends on heap size, object alignment, architecture, and HotSpot rules. The heap threshold is not an immutable constant across all configurations. You can check the `UseCompressedOops` flag in `PrintFlagsFinal` output.

Do not manually enable or disable this flag merely assuming compressed references are always faster. Measure footprint and performance on the actual workload.

### 6.2 Thread Stack Size

HotSpot selects a default stack size based on platform and build. `-Xss` allows setting the stack size per Java thread, for example:

```bash
java -Xss1m -jar service.jar
```

A stack that is too small can cause `StackOverflowError` under deep call depth or deep recursion. A stack that is too large increases native memory consumption when many threads exist. With hundreds or thousands of threads, total stack memory budget can become substantial.

### 6.3 JIT and Internal Thread Counts

HotSpot can select compilation modes and compiler thread counts based on architecture, CPU count, and VM configuration. Tiered compilation typically combines the interpreter with JIT tiers to balance startup cost and long-term performance.

As the application runs, profiling helps the runtime identify hot methods to compile and optimize. These decisions differ from choosing maximum heap at startup: several are made or adjusted throughout the application lifecycle.

Do not assume every method is compiled immediately at JVM startup. A short-lived application may finish before many methods become hot enough for JIT optimization.

## 7. Ergonomics and Explicit Configuration

Ergonomics provides default values. Operators can override selected choices using launch options. Example:

```bash
java -Xms512m -Xmx1536m -XX:+UseG1GC -Xss1m -jar service.jar
```

In this example, initial heap, maximum heap, collector, and stack size are specified explicitly. The JVM may still automatically pick other unset values, such as internal thread counts, code cache, or platform-dependent parameters.

On conflict, some settings can cause the JVM to fail immediately at startup. For example, `-Xms` larger than `-Xmx` is an invalid configuration. Flags unsupported by the current runtime can also cause the launcher to refuse startup.

Parameters can originate from multiple sources:

- Direct arguments on the `java` command.
- Argument files loaded via `@file`.
- Environment variables such as `JDK_JAVA_OPTIONS` or `JAVA_TOOL_OPTIONS`.
- Service launch scripts, container images, or process managers.

Therefore, a command line seen in a terminal may not reflect the entire configuration of a running service. Inspect configuration in the actual deployment environment alongside effective JVM options.

## 8. Observing Ergonomics Decisions

### 8.1 Inspecting Flags Selected at Startup

HotSpot can print flags selected during startup:

```bash
java -XX:+PrintCommandLineFlags -version
```

To see JVM flag values and the source/category reported by the build:

```bash
java -XX:+PrintFlagsFinal -version
```

In `PrintFlagsFinal` output, certain values may be tagged as `ergonomic`, `command line`, or another category depending on version. This distinguishes JVM-selected values from explicitly set values.

You can filter key flags in PowerShell:

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
  Select-String 'InitialHeapSize|MaxHeapSize|InitialRAMPercentage|MaxRAMPercentage|UseG1GC|UseParallelGC|UseSerialGC|UseCompressedOops|ActiveProcessorCount|ThreadStackSize'
```

Flag names and display format may change across builds. Test with the application's exact Java executable.

### 8.2 Inspecting VM Configuration and Processor Count

```bash
java -XshowSettings:vm -version
```

This command shows VM details such as maximum heap as reported by the runtime. Programmatically, you can view the processor count the JVM is using:

```java
public class ProcessorView {
    public static void main(String[] args) {
        System.out.println(Runtime.getRuntime().availableProcessors());
    }
}
```

This value reflects the JVM's view, which can differ from physical CPUs or host CPUs when running in a container.

### 8.3 Inspecting a Running Process

With HotSpot, `jcmd` helps inspect flags and VM info of an active process:

```bash
jcmd -l
jcmd <pid> VM.flags -all
jcmd <pid> VM.info
```

`VM.flags -all` lets you verify current flags; `VM.info` provides a general summary of the VM and environment. Attach permissions, JDK version, and security settings may restrict diagnostic commands.

## 9. Example: Same Application on a Developer Machine vs. a Container

Suppose an application runs on a developer machine with many CPUs and ample RAM. When placed in a container, actual limits are much smaller. If the JVM detects the container accurately, ergonomics values may differ from running directly on the host.

```text
Host machine
  CPU: many logical CPUs
  RAM: machine physical memory
       |
       +-- Application container
             CPU quota: limit per container configuration
             Memory limit: container RAM limit
                       |
                       +-- JVM reads effective resources
                             |
                             +-- Computes heap and processor count
                             +-- Initializes GC/JIT/runtime
```

A systematic check:

1. Record `java -version` to identify the JDK and VM implementation.
2. Check the CPU/RAM limits set by the container platform for the process.
3. Run `-XshowSettings:system` and `-XshowSettings:vm` if supported by the version.
4. Use `-XX:+PrintCommandLineFlags` and `-XX:+PrintFlagsFinal` to view ergonomics values.
5. Check `Runtime.availableProcessors()` inside the application itself.
6. Monitor heap, native memory, GC pauses, CPU, and thread count under real load.

If you need to cap the CPU count seen by the JVM, you can test `-XX:ActiveProcessorCount=2` on supporting HotSpot builds. If you need to control heap size, you can use `-Xmx` or `MaxRAMPercentage` after accounting for off-heap memory. These are deliberate controls; appropriate values must be confirmed via operational metrics.

## 10. Common Misconceptions

| Misconception | Reality |
|---|---|
| The JVM always uses a fixed percentage of RAM for the heap. | Ratios and calculations depend on JDK, JVM, platform, environment type, and configuration flags. |
| `-Xmx` limits total process memory. | `-Xmx` only limits the Java heap; native memory, stacks, metadata, and code cache still require budget. |
| The JVM always sees all host RAM/CPU. | A container-aware JVM can rely on cgroup limits; support depends on version and platform. |
| The default GC is always G1. | Defaults depend on version, build, and platform; verify on the specific runtime. |
| `MaxGCPauseMillis` guarantees every pause stays below the set number. | It is a planning target, not a hard SLA. |
| Same JDK version means identical ergonomics values. | Vendor build, architecture, OS, environment flags, and resource limits can alter results. |
| The JVM optimizes everything automatically so observation is unnecessary. | Ergonomics is a starting point; applications still require measurement, verification, and workload-based configuration. |

## 11. Workflow for Choosing Initial Application Configuration

When deploying a new Java service, you can follow this sequence:

1. **Identify the runtime:** record vendor, JDK version, JVM implementation, OS, and architecture.
2. **Determine actual limits:** RAM, CPU, cgroup/container limits, expected thread count, and native memory budget.
3. **Observe defaults:** inspect heap, collector, processor count, and ergonomics flags before intervening.
4. **Define operational goals:** throughput, latency, startup time, footprint, and expected load level.
5. **Override only values with a clear rationale:** set `-Xms`, `-Xmx`, `MaxRAMPercentage`, collector, or `ActiveProcessorCount` when backed by evidence.
6. **Measure under representative load:** inspect GC logs, JFR, thread dumps, heap/native memory, and CPU.
7. **Record effective configuration:** save actual flags and runtime version so results can be reproduced across environments.

Do not copy a configuration verbatim from a developer machine into a container or from one JDK to another build. First understand what the JVM selects automatically and what effective resources the process has.

## 12. Key Takeaways

- JVM ergonomics is the runtime's mechanism for choosing settings from resources, platform, version, and launch options; it is an implementation decision, not a mandatory JVMS algorithm.
- HotSpot can automatically select initial/max heap, collector, processor count, stack size, and certain execution parameters.
- `-Xms` and `-Xmx` set initial heap and maximum heap limit; `InitialRAMPercentage` and `MaxRAMPercentage` help compute values when not set directly.
- Heap is only one part of process memory. Budget for Metaspace, code cache, stacks, direct/native memory, and JVM overhead.
- Container awareness affects how the JVM detects CPU and RAM. Check cgroup limits and the processor count the JVM sees.
- Default collectors, heap values, and ergonomics choices change across JDKs, vendors, OSes, and architectures.
- Use `PrintCommandLineFlags`, `PrintFlagsFinal`, `-XshowSettings`, and `jcmd` to observe actual configuration before tuning.
- Ergonomics provides a sensible starting configuration; final decisions should rely on GC, JFR, CPU, heap, and native memory metrics from real workloads.
