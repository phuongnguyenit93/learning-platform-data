# Checking the Active Collector and Actual Default Values

The garbage collector (GC) name mentioned in JDK documentation or deployment configs is not guaranteed to be the collector a specific Java process is actually running. The default collector depends on JVM implementation, JDK version, architecture, machine class, resources visible to the JVM, and launch flags. A service can also inherit flags from scripts, container images, environment variables, or deployment tooling.

Accurate GC diagnosis requires answering three separate questions:

1. **Which JVM is running?** Identify vendor, VM name, version, architecture, and execution environment.
2. **Which collector is active?** Confirm directly from the live process serving the workload using GC initialization logs, runtime flags, or MXBeans.
3. **What are the effective values?** Read the values after the JVM applies user flags and ergonomics, rather than guessing from a generic defaults table.

Separating these three questions prevents common mistakes such as checking a different `java` binary than the service uses, confusing initial defaults with ergonomically adjusted values, or concluding the collector from a single isolated flag.

This lesson belongs to the Garbage Collectors section of the `RUNTIME_JVM_RUNTIME` module. It focuses on checking the active collector and actual defaults on the exact runtime, tracing where JVM flags come from, differences between HotSpot and other JVMs, and a workflow for recording reproducible evidence.

## Objectives

After this lesson, you will be able to:

- Identify the exact Java process and JVM implementation to inspect.
- Distinguish initial defaults, ergonomic values, and effective values after configuration is applied.
- Verify the actual collector via GC initialization logs, runtime flags, and `GarbageCollectorMXBean`.
- Use `java`, `jcmd`, `jstat`, and JMX to gather evidence.
- Understand why the default collector can differ across JDK 8, JDK 17/21, vendors, and platforms.
- Inspect the effects of container memory limits, CPU quotas, and heap ergonomics flags.
- Avoid false conclusions caused by running inspection commands against a different JVM than production.
- Produce a concise report containing version, collector, heap, and effective values.

## 1. Three Concepts to Keep Separate

When people refer to the "default GC," they may mean three distinct things:

| Concept | Meaning | How to Check |
|---|---|---|
| Initial/default value | Initial value declared by the JVM before ergonomics or launch configs apply | `PrintFlagsInitial` on HotSpot |
| Ergonomic/effective value | Value chosen by the JVM after factoring in resources, version, and runtime policy | `PrintFlagsFinal`, `jcmd VM.flags` |
| Active collector | Collector actually used by the running process | GC initialization log, runtime flags, and MXBean |

For instance, a heap flag's initial value can differ from its final value because the JVM calculates sizing from available RAM. A collector may be a HotSpot version's default choice, yet the application passes a flag picking a different one. Or a service may launch with a different JDK than the one an operator invokes in a terminal.

Therefore, reports should state clearly whether a figure is an "initial value," "effective value," or "active collector." Do not use the word "default" for all three.

## 2. Identifying the Exact Running JVM

Before reading GC flags, identify the right process and runtime. Checking the wrong `java` executable on `PATH` yields results unrelated to the service under investigation.

### 2.1. Checking the `java` Executable in the Terminal

Basic commands:

~~~bash
java -version
java -XshowSettings:vm -version
~~~

On Windows, locate the executable resolved by the shell:

~~~powershell
Get-Command java
where.exe java
~~~

On Linux or macOS:

~~~bash
which java
readlink -f "$(which java)"
~~~

These commands only reveal the `java` binary found in your current shell environment. They do not prove the service runs that exact executable.

### 2.2. Identifying the Java Process

On HotSpot, `jcmd` lists Java processes the tool can attach to:

~~~bash
jcmd -l
~~~

Once you have the PID:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.info
~~~

These commands identify the VM version, command line, and runtime info of that specific process. Run `jcmd` from a JDK compatible with the process under an account with appropriate attach permissions.

### 2.3. Why Must You Check the Process Itself?

A single host can simultaneously run:

- A service using JDK 17 from a dedicated installation path.
- An administrative tool using JDK 21 on `PATH`.
- A batch job inside a container with different memory limits.
- A process running a different JVM vendor despite reporting the same Java language version.

Running `java -version` in a terminal reflects only the binary invoked in that terminal. To determine a service's configuration, pull data from the service's PID.

## 3. Identifying JVM Implementation and Version

Java is a platform and API specification; a JVM is an implementation executing bytecode. HotSpot, Eclipse OpenJ9, and other JVMs can select different collectors, name flags differently, and expose different diagnostic tools.

### 3.1. Properties Inside the Application

Runtime info can be printed from inside the service itself:

~~~java
public class RuntimeDetails {
    public static void main(String[] args) {
        System.out.println("java.version = " +
                System.getProperty("java.version"));
        System.out.println("java.runtime.version = " +
                System.getProperty("java.runtime.version"));
        System.out.println("java.vm.name = " +
                System.getProperty("java.vm.name"));
        System.out.println("java.vm.vendor = " +
                System.getProperty("java.vm.vendor"));
        System.out.println("java.vm.version = " +
                System.getProperty("java.vm.version"));
        System.out.println("os.arch = " +
                System.getProperty("os.arch"));
    }
}
~~~

These properties record the runtime the application actually runs on. Never rely solely on `java.version`, because two vendors can ship the same Java language version with different JVM implementations and GC policies.

### 3.2. HotSpot and OpenJ9 Do Not Share the Same Flag Set

On HotSpot, common collector-selection flags include:

- `UseSerialGC`
- `UseParallelGC`
- `UseG1GC`
- `UseZGC`
- `UseShenandoahGC` if supported by the build

OpenJ9 has its own GC policies and flags, such as choosing a policy via `-Xgcpolicy`. Do not apply HotSpot flags like `UseG1GC` mechanically to OpenJ9.

Before running a diagnostic command, confirm the VM implementation. If `jcmd` or a HotSpot flag is absent on another JVM, that reflects tooling differences rather than the process lacking GC.

## 4. Default Collectors Change by JDK and JVM

There is no single default collector across all JVMs. Common HotSpot trends:

| Environment | Common Default Trend | Notes |
|---|---|---|
| HotSpot JDK 8 on server-class machines | Parallel GC is typically default | Ergonomics and machine class affect selection |
| HotSpot JDK 8 on client-class machines | Serial GC may be selected | Depends on build and machine classification |
| HotSpot JDK 9 and later | G1 is the common default on server setups | Vendor, platform, and config can differ |
| HotSpot with ZGC or Shenandoah | Usually requires explicit selection or build/policy support | Verify JDK support and effective flags |
| Eclipse OpenJ9 | `gencon` is a common default policy | Use corresponding OpenJ9 tools and flags |

These are common historical and deployment trends, not a binding contract across all distributions. Vendors can customize builds, platforms can behave differently, and launch configs can override defaults.

### 4.1. JDK 8 and JDK 9+ Are Notable Milestones

On HotSpot JDK 8, Parallel GC was commonly selected by default on server-class machines, while Serial GC could be chosen on client-class configurations. G1 already existed, yet was not the general default.

Starting in HotSpot JDK 9, G1 became the common default for typical server configurations. Consequently, upgrading from JDK 8 to JDK 17 or 21 without explicitly specifying a collector can change the active collector.

Do not deduce the active collector solely from the JDK version. Check GC initialization logs or runtime flags of the process itself.

### 4.2. Available Collectors Depend on the Build

Not every JDK build supports every collector on every platform. For example, ZGC or Shenandoah can have restrictions by version, architecture, or vendor build. Unsupported flags can prevent the JVM from starting or raise invalid option errors.

Before deploying a new flag:

1. Check documentation for the exact vendor and JDK.
2. Test-run using the exact intended binary.
3. Confirm the collector in the GC initialization log.
4. Check workload and pause/throughput behavior once enabled.

## 5. Inspecting Initial and Final Values with `PrintFlags`

HotSpot provides two very useful flags to separate initial values from values after the JVM applies ergonomics.

### 5.1. `PrintFlagsInitial`

~~~bash
java -XX:+PrintFlagsInitial -version
~~~

This prints initial JVM flag values declared by the running implementation. It is useful for checking raw defaults defined by the runtime.

However, initial values are not necessarily the values used in a service after the JVM applies heap ergonomics, container detection, or command-line flags.

### 5.2. `PrintFlagsFinal`

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

This prints final values after the JVM processes ergonomics and options for that launch. HotSpot output normally shows flag name, type, value, and origin or category tags.

Illustrative example:

~~~text
bool UseG1GC = true {product} {ergonomic}
size_t MaxHeapSize = ... {product} {ergonomic}
uintx ParallelGCThreads = ... {product} {ergonomic}
~~~

Formatting and origin labels can differ across JDKs. `ergonomic` indicates a JVM-selected value; `command line` indicates a user-supplied value; `default` indicates the initial default as reported by the runtime.

### 5.3. `PrintCommandLineFlags`

~~~bash
java -XX:+PrintCommandLineFlags -version
~~~

This flag prints relevant command-line options reported by the JVM. It helps spot key ergonomic choices and flags applied during launch.

Do not treat `PrintCommandLineFlags` as a full substitute for `PrintFlagsFinal`. To verify the effective value of a specific flag, check `PrintFlagsFinal` or the running process's runtime flags.

### 5.4. Comparing the Three Options

| Option | Question Answered |
|---|---|
| `PrintFlagsInitial` | What initial values does the JVM declare? |
| `PrintFlagsFinal` | What are the values after applying flags and ergonomics? |
| `PrintCommandLineFlags` | Which flags does the JVM report for this launch? |

These commands start a new JVM. To inspect values of an already-running service, run `jcmd` against the service's PID.

## 6. Reading Effective Flags of a Running Process with `jcmd`

For HotSpot, `jcmd` is one of the best tools to inspect a running process's runtime state.

### 6.1. Viewing Command Line and Flags

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.flags -all
~~~

`VM.command_line` shows the command line received by the JVM. `VM.flags` shows applied flags; depending on version, `-all` requests printing all flags and values.

Pay attention to flags such as:

- `UseSerialGC`
- `UseParallelGC`
- `UseG1GC`
- `UseZGC`
- `UseShenandoahGC`
- `InitialHeapSize`
- `MaxHeapSize`
- `MinHeapSize`
- `MaxGCPauseMillis`
- `GCTimeRatio`
- `ParallelGCThreads`
- `ConcGCThreads`
- `G1HeapRegionSize`
- `MaxRAMPercentage`
- `InitialRAMPercentage`
- `ActiveProcessorCount`
- `UseContainerSupport`

Not every flag exists on every JDK or collector. Some flags apply only to a specific collector.

### 6.2. Viewing VM Information

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.info
jcmd <pid> GC.heap_info
~~~

`VM.info` provides details on the JVM, heap, GC, and environment. `GC.heap_info` reports heap info at query time. Exact contents depend on the HotSpot version.

### 6.3. Listing Commands Supported by the Process

~~~bash
jcmd <pid> help
~~~

Do not assume every `jcmd` version exposes the exact same command set. Use `help` to check before invoking specialized commands.

### 6.4. Attach Limitations

Attach can fail if:

- The process runs under a different user.
- The JVM disabled the attach mechanism.
- The process resides in a container or namespace invisible to the tool.
- The `jcmd` binary is incompatible or outside the matching JDK environment.
- System security policies block attach.

If attach fails, collect GC initialization logs starting at the next launch and inspect service/container configs. Do not guess the collector just because `jcmd` could not connect.

## 7. Confirming the Collector via GC Initialization Logs

Flags show configuration, while GC initialization logs provide more direct evidence of which collector the JVM initialized.

### 7.1. Unified Logging on JDK 9+

When launching HotSpot JDK 9 or later:

~~~bash
java -Xlog:gc+init=info,gc+heap=info -jar application.jar
~~~

Or log to a file:

~~~bash
java -Xlog:gc+init=info,gc+heap=info:file=gc-init.log:time,uptime,level,tags -jar application.jar
~~~

In initialization logs you may see messages such as:

~~~text
[info][gc,init] Using G1
~~~

Or the corresponding collector name. Syntax and detailed output vary by JDK. `gc*=info` captures broader details, though logs grow larger.

### 7.2. Logging on JDK 8

JDK 8 did not support unified logging via `-Xlog`. On HotSpot JDK 8, common options are:

~~~bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log -jar application.jar
~~~

Legacy GC log formatting differs from JDK 9+. Do not pass newer JDK `-Xlog` syntax to JDK 8.

### 7.3. Why Are Initialization Logs Valuable?

Initialization logs usually explicitly record the selected collector, worker counts, heap config, and runtime traits. This is valuable evidence when:

- Flags are injected by scripts or deployment environments.
- The JVM selects a collector via ergonomics.
- Staging and production configurations diverge.
- Evidence must be saved before changing JDKs or container limits.

If logs omit the collector name at the enabled level, combine flags, `VM.info`, and `GarbageCollectorMXBean`.

## 8. Confirming the Collector via JMX

Java exposes `GarbageCollectorMXBean` via `ManagementFactory`. Each bean represents a collector or collector component as exposed by the implementation.

Example:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public class GcBeans {
    public static void main(String[] args) {
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.println("name = " + gc.getName());
            System.out.println("valid = " + gc.isValid());
            System.out.println("collections = " +
                    gc.getCollectionCount());
            System.out.println("collectionTimeMs = " +
                    gc.getCollectionTime());
            System.out.println("pools = " +
                    String.join(", ", gc.getMemoryPoolNames()));
            System.out.println();
        }
    }
}
~~~

Bean names can indicate the active collector. For example, HotSpot may report names like:

- `G1 Young Generation` and `G1 Old Generation`.
- `PS Scavenge` and `PS MarkSweep` for Parallel GC.
- `Copy` and `MarkSweepCompact` in certain Serial GC configurations.

Exact names are implementation details and can change across JDKs. Avoid hardcoding bean names in application logic without an abstraction layer.

### 8.1. Collection Count and Collection Time

`GarbageCollectorMXBean` provides:

- `getCollectionCount()`: number of collections recorded by the bean; may return `-1` if unavailable.
- `getCollectionTime()`: cumulative collection time in milliseconds; may return `-1` if unavailable.
- `getMemoryPoolNames()`: associated memory pools per implementation.

These values are cumulative since JVM startup or when runtime tracking began. To compute rates, take two snapshots and calculate deltas over the elapsed interval.

Collection time from MXBeans does not replace pause distributions. It may aggregate time according to implementation definitions and does not provide per-pause p95/p99.

### 8.2. `MemoryPoolMXBean`

You can inspect memory pools published by the JVM:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;

public class MemoryPools {
    public static void main(String[] args) {
        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {
            System.out.println("pool = " + pool.getName());
            System.out.println("type = " + pool.getType());
            System.out.println("usage = " + pool.getUsage());
            System.out.println("peak = " + pool.getPeakUsage());
        }
    }
}
~~~

Pool names such as `Eden Space`, `Survivor Space`, `Old Gen`, or `G1 Eden Space` depend on collector and JVM. Do not assume every collector exposes identical pools.

## 9. Using `jstat` to Observe GC Activity

On HotSpot, `jstat` displays GC statistics for a process:

~~~bash
jstat -gcutil <pid> 1000 10
~~~

This samples roughly every 1,000 ms, 10 times. Columns can include survivor, Eden, old generation, metadata utilization, and GC counts/total times. Exact columns depend on collector and JDK.

`jstat` is useful for watching trends:

- Eden steadily rising then dropping after young GC.
- Old generation climbing across cycles.
- Young/full collection counts.
- Cumulative GC time.

However, `jstat` is not the primary tool to identify the collector. Use GC initialization logs, flags, and MXBeans to confirm the collector name; use `jstat` as supplementary operational data.

## 10. Actual Heap Values and Ergonomics

The collector is only part of the configuration. Heap sizes and worker counts are also chosen automatically by the JVM based on resources and policies.

### 10.1. `InitialHeapSize` and `MaxHeapSize`

Two key flags to inspect:

- `InitialHeapSize`: initial heap size selected by the JVM.
- `MaxHeapSize`: maximum heap limit enforced by the JVM.

These can be computed from available RAM, container limits, JVM version, and flags such as `Xms`, `Xmx`, or `MaxRAMPercentage`.

Omitting `Xmx` on the command line does not mean max heap is a fixed constant across every host. The JVM may compute it using RAM percentages or ergonomic rules.

### 10.2. `MaxRAMPercentage` and `InitialRAMPercentage`

On modern HotSpot, flags such as:

- `MaxRAMPercentage`
- `InitialRAMPercentage`
- `MinRAMPercentage`

can govern how the JVM computes heap sizes from the RAM visible to the runtime. Exact defaults and semantics depend on the version.

When deployed in a container, the JVM can use the container memory limit rather than host physical RAM when sizing the heap, provided version and settings support container awareness.

### 10.3. CPU Count and GC Worker Count

Values like `ParallelGCThreads` or `ConcGCThreads` can be chosen based on the CPU count detected by the JVM. Inside containers, usable CPU can be capped by CPU quotas or `ActiveProcessorCount`.

If the JVM sees more CPUs than the container is actually granted, worker counts may be poorly matched and trigger CPU throttling. Check all of:

- `Runtime.availableProcessors()`.
- `ActiveProcessorCount`, if configured.
- Container CPU quota/limit.
- GC worker count in initialization logs or flags.

### 10.4. Container Awareness

Modern HotSpot includes container resource detection on supported platforms and versions. `UseContainerSupport` and RAM/CPU settings can influence ergonomics.

Do not assume every JDK 8 build has the same level of container support. This capability was added and backported unevenly across releases. Verify the exact vendor, update level, and effective flags.

## 11. Deployment Configs Can Override Defaults

Even when a JVM has clear defaults, effective settings can be altered across multiple layers:

1. Service startup scripts or systemd/Windows service wrappers.
2. Dockerfiles, container entrypoints, or Kubernetes manifests.
3. Environment variables such as `JAVA_TOOL_OPTIONS` or `JDK_JAVA_OPTIONS`.
4. Flags passed directly on the `java` command line.
5. Runtime configuration or management interfaces that can adjust manageable flags.

These environment variables can inject flags into every child Java process. Audit deployment configs carefully and avoid dumping entire environments if they hold secrets.

### 11.1. Inspecting the Actual Command Line

With HotSpot:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

Compare against scripts or deployment manifests. If the command line omits options injected via environment variables, inspect JVM startup output and service/container configuration.

### 11.2. Separating Collector-Selection Flags from Tuning Flags

Example:

| Group | Examples | Role |
|---|---|---|
| Collector selection | `UseG1GC`, `UseParallelGC`, `UseSerialGC`, `UseZGC` | Selects GC implementation |
| Heap sizing | `Xms`, `Xmx`, `MaxRAMPercentage` | Adjusts heap capacity |
| Pause/throughput goals | `MaxGCPauseMillis`, `GCTimeRatio` | Guides policies of supporting collectors |
| Worker count | `ParallelGCThreads`, `ConcGCThreads` | Adjusts worker counts |
| Logging | `Xlog:gc*` | Observes GC behavior |

A tuning flag does not automatically change the collector. For instance, `MaxGCPauseMillis` does not switch Parallel GC to G1 by itself.

## 12. Workflow for Verifying a Service's Collector

A practical workflow starts at the PID and ends with savable evidence.

### Step 1: Identify the Right PID

~~~bash
jcmd -l
~~~

Confirm the PID belongs to the target service via command line or deployment details.

### Step 2: Identify the JVM

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.info
~~~

Record vendor, VM name, version, architecture, and heap info.

### Step 3: Read Command Line and Flags

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

Record collector-selection flags, heap sizing, worker counts, and key ergonomic values.

### Step 4: Confirm Initialized Collector

Read GC initialization logs. If missing, enable unified logging on the next launch:

~~~bash
-Xlog:gc+init=info,gc+heap=info
~~~

For JDK 8, use the corresponding legacy GC logging flags.

### Step 5: Cross-Check JMX

Inspect `GarbageCollectorMXBean` and `MemoryPoolMXBean` to confirm collector/memory pool names and collect collection counts/times.

### Step 6: Observe Trends

Use `jstat` or GC logs to check whether the collector operates as expected: young/full GC frequency, occupancy, pauses, and cumulative time.

### Step 7: Record Measurement Conditions

Save JDK, JVM, collector, command line, flags, container limits, CPU quota, and capture timestamps. Without these details, results are difficult to reproduce.

## 13. Example Actual Configuration Report

A concise report might look like:

~~~text
Process: service-api, PID <pid>
JVM: OpenJDK HotSpot, version <exact version>
Architecture: <architecture>
Collector: G1
Evidence: GC initialization log + GarbageCollectorMXBean
Selection: ergonomic/default (verified from effective flags)
InitialHeapSize: <value>
MaxHeapSize: <value>
MaxGCPauseMillis: <value>
ParallelGCThreads: <value>
Container memory limit: <value>
Container CPU limit: <value>
Command line: <relevant JVM options>
Timestamp: <time of capture>
~~~

Do not fill in guessed values. Use actual output from the live process.

## 14. Situations That Easily Lead to Wrong Conclusions

### 14.1. Running `java -version` in the Terminal and Concluding for the Service

The terminal may resolve a different JDK than the service uses. Always verify the actual PID and runtime.

### 14.2. Reading Only One `UseG1GC` Flag

A single flag does not prove a collector is active. Other flags, implementation differences, or unsupported flags may intervene. Cross-check GC initialization logs and MXBeans.

### 14.3. Using `PrintFlagsInitial` to Report Production Settings

`PrintFlagsInitial` reports raw initial values. The JVM can change heap and worker counts via ergonomics. Use `PrintFlagsFinal` or `jcmd` against the PID for effective values.

### 14.4. Assuming Defaults Never Change After Upgrading JDK

Upgrading JDKs can change the default collector, heap sizing, or worker counts. After upgrading, re-collect flags and GC initialization logs.

### 14.5. Ignoring Container Limits

The JVM may observe different resources than physical host hardware. Heap and worker counts may be computed from cgroups or override flags. Check memory limit, CPU quota, and container support.

### 14.6. Confusing `MemoryPool` Names with Collector Names

Memory pools like `Eden Space` or `G1 Old Gen` describe memory areas, while `GarbageCollectorMXBean` describes the collector. Pool names can change and are not strong standalone evidence.

## 15. Checklist for Verifying Collector and Defaults

- Identified the exact PID of the service.
- Recorded JVM vendor, VM name, version, and architecture.
- Read the process's command line.
- Inspected effective flags, not only initial defaults.
- Confirmed the collector via GC initialization logs or equivalent runtime evidence.
- Cross-checked `GarbageCollectorMXBean`.
- Recorded `InitialHeapSize`, `MaxHeapSize`, and key sizing flags.
- Checked container memory limits, CPU quota, and container awareness.
- Distinguished default, ergonomic, and command-line flags.
- Recorded capture timestamps and environment.
- Confirmed inspection commands matched the exact JDK/vendor and version.

## 16. Common Misconceptions

1. **"Java has one universal default GC across every environment."** False. Defaults depend on JVM, version, platform, and ergonomics.
2. **"JDK 8 and JDK 21 always use the same collector if no flags are passed."** False. HotSpot changed common default choices across versions.
3. **"`java -version` in the terminal tells you the service's JVM."** Not necessarily. The service may run a different executable or container image.
4. **"`PrintFlagsInitial` shows all values production is using."** False. Those are initial values before full configuration and ergonomics are applied.
5. **"`PrintFlagsFinal` always reflects the running process."** False if executed on a fresh JVM. To inspect an existing process, run `jcmd` on its PID.
6. **"One `UseG1GC` flag is enough to confirm G1 is running."** Do not conclude from one isolated flag; cross-check initialization logs and MXBeans.
7. **"Every JVM supports `jcmd` and HotSpot flags."** False. Tools and flags depend on the implementation.
8. **"Default `Xmx` is a fixed constant."** False. Heap ergonomics can rely on RAM and container limits.
9. **"GC worker count always equals host CPU core count."** False. The JVM may observe container-allocated CPU or apply `ActiveProcessorCount` and internal policies.
10. **"`MemoryPoolMXBean` names are collector names."** False. Memory pools and GC beans are distinct pieces of information.
11. **"The default collector is optimal for every workload."** False. Defaults are general-purpose runtime choices, not substitutes for benchmarking and service SLAs.

## Conclusion

To know which collector is running and what the actual defaults are, identify the right JVM and PID first. Then separate initial defaults from effective values after ergonomics and launch configs apply. On HotSpot, `PrintFlagsInitial`, `PrintFlagsFinal`, `jcmd VM.flags`, GC initialization logs, and `GarbageCollectorMXBean` provide complementary views. `jstat` helps observe trends, while GC logs show the collector actually initialized and running collections.

Default collectors vary across JDKs, vendors, architectures, and container resources. Never conclude from the Java version or a single isolated flag. Save command line, runtime flags, heap sizing, CPU/memory limits, and collector evidence in one report so GC configurations can be explained and reproduced accurately in your operating environment.
