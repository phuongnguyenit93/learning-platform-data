# jps, jinfo, jstat, jstack, jmap and Usage Scope by JDK

When a Java service shows signs of slowness, hangs, heap growth, or abnormal CPU consumption, the first step is usually to identify the exact JVM process and then collect runtime evidence. The toolkit shipped with the JDK includes `jps`, `jinfo`, `jstat`, `jstack`, and `jmap`; each tool answers a different set of questions:

- `jps`: finds discoverable JVM processes and identifies their PIDs.
- `jinfo`: views system properties and JVM flags; some flags can be modified when allowed by the runtime.
- `jstat`: samples class loading, compiler, and GC statistics.
- `jstack`: captures thread dumps to analyze thread states, locks, and deadlocks.
- `jmap`: views heap summaries/histograms and creates heap dumps.

These tools have a long development history, so their capabilities and support levels vary by JDK, vendor, operating system, and how the JVM was launched. On modern JDKs, `jcmd` is often the more flexible entry point for discovering commands and performing many diagnostic operations. Even so, understanding the traditional toolset remains useful when reading older runbooks, operating multiple JDK versions, or working in environments where only certain utilities are available.

This lesson focuses on usage scope and how to coordinate these tools. The illustrated commands primarily follow HotSpot/OpenJDK; check `-help` and the exact version's documentation before using them in production.

## 1. Start from the Diagnostic Question

Do not run every tool at once. Identify the symptom and select the appropriate evidence:

| Symptom/Question | Starting Tool | Evidence to Collect |
|---|---|---|
| Unknown PID of Java service | `jps`, OS process tools | PID, main class/JAR, command line |
| Which flags is the JVM using? | `jinfo`, `jcmd` | JVM flags, command line |
| Which properties are in effect? | `jinfo`, `jcmd` | System properties |
| Is GC happening frequently? | `jstat`, GC log, JFR | Heap pools, collection count/time, pauses |
| Is class loading growing abnormally? | `jstat -class`, JFR | Loaded/unloaded classes, class load activity |
| Which thread has high CPU? | `jstack`, JFR, OS profiler | Thread state, stack trace, CPU samples |
| App hung or deadlocked? | `jstack`, `jcmd Thread.print` | Thread dump and lock ownership |
| Which class has many heap instances? | `jmap -histo`, `jcmd GC.class_histogram` | Class histogram |
| Which objects retain the heap? | `jmap` heap dump, MAT | Dominator tree, Path to GC Roots |

No single tool answers every question. A thread dump does not tell you which objects dominate the heap; a histogram does not show which request created the objects; GC statistics do not reveal the business cause of allocation.

## 2. Conditions for Attaching to a JVM

Tools such as `jps`, `jinfo`, `jstat`, `jstack`, `jmap`, and `jcmd` typically communicate with a running JVM through the HotSpot attach mechanism or the runtime's equivalent mechanism. The ability to attach is affected by:

- Whether the tool is on the same host/container and sees the right process namespace.
- Whether the user running the tool has sufficient permissions on the target process.
- Whether the JVM has the attach mechanism enabled/disabled.
- Whether the JDK/JVM vendor and version are compatible.
- Whether the target process is responsive and allows diagnostic operations.
- OS, container policy, filesystem, and security restrictions.

Normally, run the tool as the same user as the JVM process. On Linux, attach can fail if the tool runs in a different container, a different PID namespace, or if `/tmp`/the attach socket is not visible. Running as root does not always overcome namespace or container isolation.

### 2.1. JDK Tools and JRE/Runtime Images

Diagnostic utilities are typically distributed with the JDK. A minimal runtime image or a container with only a JRE/custom runtime image might not include `jps`, `jstack`, `jmap`, or `jcmd`.

Before diagnosing, check:

~~~bash
java -version
jcmd -h
jps -h
~~~

If a tool is not in `PATH`, check the `bin` directory of the exact JDK:

~~~bash
$JAVA_HOME/bin/jcmd
$JAVA_HOME/bin/jps
~~~

On Windows, use:

~~~powershell
$env:JAVA_HOME\bin\jcmd.exe -h
$env:JAVA_HOME\bin\jps.exe -h
~~~

Do not take a utility from an arbitrary JDK and attach to a different-version JVM without verifying compatibility. Tools from the same JDK/vendor as the target process are usually the safest choice.

### 2.2. Containers and PID Namespaces

Inside a container, a Java process's PID may be `1` within the container while having a different PID on the host. `jps` run on the host may not see processes in another namespace; conversely, tools run inside the container see the internal PID.

Practical rules:

1. Identify the process in the exact namespace.
2. Run tools inside the same container or an environment with corresponding permissions/namespace.
3. Verify the PID via command line and process identity before dumping.
4. Check whether the container has JDK tools or only a runtime image.

Do not guess a PID from the host and run a high-impact command against a different process.

## 3. jps — Finding JVM Processes

`jps` (Java Virtual Machine Process Status Tool) lists JVM processes discoverable in the current environment. It is useful when you know a service is running but do not yet know its PID.

Basic command:

~~~bash
jps
~~~

Commonly used options:

| Command | Meaning |
|---|---|
| `jps -q` | Print only PIDs |
| `jps -l` | Print the main class name or JAR |
| `jps -m` | Print arguments passed to the main method |
| `jps -v` | Print JVM arguments |
| `jps -lv` | Combine main class/JAR name and JVM arguments |

Example:

~~~text
18420 org.example.Server -Dapp.profile=prod
18502 jdk.jcmd/sun.tools.jps.Jps
~~~

The output above is illustrative only. Depending on the JDK and how it was launched, `jps` may display a class name, JAR, module, or shortened string.

### 3.1. Choosing the Exact PID

If the machine runs multiple JVMs, do not just pick the first PID. Cross-check:

- Main class/JAR name.
- JVM arguments.
- User owning the process.
- Working directory and command line from the OS.
- Port or service identity via operational tools.

On Linux:

~~~bash
ps -eo pid,user,args | grep '[j]ava'
~~~

On Windows PowerShell:

~~~powershell
Get-CimInstance Win32_Process -Filter "Name = 'java.exe'" |
  Select-Object ProcessId, ExecutablePath, CommandLine
~~~

OS process tools are a complementary way to confirm the PID and command line. `jps` is not an exhaustive list of every process whose executable is named `java`.

### 3.2. Limitations of jps

`jps` only lists JVMs that its discovery mechanism can recognize. A process may not appear because:

- Different user or insufficient permissions.
- Attach/discovery is restricted.
- The process runs in a different namespace/container.
- The JVM does not use a compatible implementation.
- The runtime image or environment lacks required tools/metadata.

If `jps` does not see the process, use OS process listings to confirm the process exists, then check namespace, user, and attach configuration.

## 4. jinfo — Inspecting JVM Flags and System Properties

`jinfo` displays configuration information of a running JVM. It is typically used to inspect JVM flags and system properties after the process has started.

Common command forms:

~~~bash
jinfo <pid>
jinfo -flags <pid>
jinfo -sysprops <pid>
jinfo -flag <flag-name> <pid>
~~~

Example:

~~~bash
jinfo -flags 18420
jinfo -sysprops 18420
jinfo -flag UseG1GC 18420
~~~

These commands help answer:

- Which heap size or collector flags is the JVM using?
- What values do system properties currently have?
- Is a specific flag enabled or disabled?

### 4.1. Reading Flags

`jinfo -flags` output can include flags set at launch and flags with current values. To tell whether a flag is a default, ergonomic, or operator-specified value, cross-check with:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

Not every flag that appears was set by an operator. The JVM can select values automatically based on CPU, memory, container limits, and runtime version.

### 4.2. Reading System Properties

`jinfo -sysprops` lists the JVM's system properties:

~~~bash
jinfo -sysprops 18420
~~~

Output may contain paths, usernames, endpoints, or secrets if the application stores them in properties. Before attaching to a ticket or sharing, filter out sensitive data.

### 4.3. Changing Flags When Permitted at Runtime

Some usages of `jinfo -flag` can toggle or set flag values:

~~~bash
jinfo -flag +PrintGCDetails <pid>
jinfo -flag -PrintGCDetails <pid>
jinfo -flag MaxHeapFreeRatio=70 <pid>
~~~

These are syntax examples on JDK/HotSpot builds that support the corresponding flags. Not every flag is writable/manageable; many flags only take effect at startup or cannot be changed after the JVM starts.

Before changing a flag:

1. Verify the flag exists on the exact JDK.
2. Verify the flag can be changed at runtime.
3. Understand the impact and reversibility.
4. Record the value before the change.
5. Perform during a change window if production is affected.
6. Verify the value after the change and monitor the application.

Do not use `jinfo` to test unfamiliar flags in production. A runtime change can alter GC, logging, or VM behavior unexpectedly.

### 4.4. Scope and Status of jinfo

`jinfo` is a HotSpot diagnostic tool with history dating back to older JDKs; in much documentation it is marked experimental or unsupported compared to stable management interfaces. On modern JDKs, prefer `jcmd` to inspect `VM.flags`, `VM.command_line`, and `VM.system_properties`.

If a runbook uses `jinfo`, check `jinfo -h` for the exact JDK. Do not assume options and flag modification capabilities are identical across all vendors/versions.

## 5. jstat — GC, Class Loading, and Compiler Statistics

`jstat` (JVM Statistics Monitoring Tool) samples statistics of a running JVM. It is useful for observing trends over a short window without creating a heap dump.

Common statistic groups:

| Option | Content |
|---|---|
| `-class` | Class loading/unloading and metadata statistics |
| `-compiler` | JIT compilation statistics |
| `-gc` | Heap/GC statistics by pool |
| `-gccapacity` | Capacities of heap regions |
| `-gcutil` | Utilization of heap regions and GC counters |
| `-gccause` | GC statistics along with last/current cause per tool |
| `-printcompilation` | Recent compilation information |

Option lists and column names depend on the JDK/collector. Use:

~~~bash
jstat -options
~~~

### 5.1. Monitoring GC Utilization

Example sampling every second, 10 times:

~~~bash
jstat -gcutil <pid> 1000 10
~~~

Typically, output includes columns such as:

- `S0`, `S1`: survivor space utilization.
- `E`: Eden utilization.
- `O`: Old generation utilization.
- `M`: Metaspace utilization.
- `CCS`: Compressed Class Space utilization if present.
- `YGC`, `YGCT`: count and total time of young GCs.
- `FGC`, `FGCT`: count and total time of full GCs.
- `GCT`: total GC time according to statistics.

Column names and formatting may differ. Do not use a fixed parser across all JDKs/collectors without inspecting the output first.

Hypothetical example output:

~~~text
 S0     S1      E      O      M     CCS    YGC   YGCT   FGC  FGCT   GCT
 0.00  45.20  72.10  61.30  88.00  80.00   120   3.20    2  0.80  4.00
 0.00  48.10  12.40  62.00  88.10  80.10   121   3.23    2  0.80  4.03
~~~

These numbers are illustrative. You can see Eden drop after a young GC and YGC increase from 120 to 121. Old utilization increases slightly, yet two samples are not enough to conclude a memory leak.

### 5.2. Continuous Sampling

~~~bash
jstat -gcutil <pid> 1000
~~~

Omitting the count causes the tool to keep printing samples until stopped. Use Ctrl+C to terminate. In automated scripts, set an explicit count or timeout to avoid monitoring processes running indefinitely.

### 5.3. Monitoring Class Loading

~~~bash
jstat -class <pid> 1000 10
~~~

Class loading info can help detect:

- Rapidly increasing loaded class count.
- Little or no class unloading during the observation window.
- Increasing metadata usage.
- Frameworks generating excessive proxies/dynamic classes.

However, rising class count alone does not prove a classloader leak. You need to inspect classloader retention and the heap/classloader graph when investigating deeply.

### 5.4. Monitoring JIT Compilation

~~~bash
jstat -compiler <pid> 1000 10
jstat -printcompilation <pid> 1000 10
~~~

Compiler statistics help recognize compilation activity, compiled method counts, or failures as supported by the tool. They do not replace JIT compilation logs or JFR when you need specific methods, tiers, inlining, and deoptimization.

### 5.5. Limitations of jstat

`jstat` is a statistical sampling tool, not a detailed profiler. Sampling can miss brief events occurring between two reads. Utilization columns do not show which objects occupy the heap; cumulative GC time counters do not equal individual request pauses.

With region-based or concurrent collectors, certain columns have different meanings or do not reflect the full state. Always read according to the exact JDK and collector.

## 6. jstack — Capturing Thread Dumps

`jstack` prints stack traces of Java threads in a JVM. A thread dump is a point-in-time snapshot, very useful when an application hangs, requests do not complete, thread pools are exhausted, or a deadlock is suspected.

Basic command:

~~~bash
jstack <pid>
~~~

Common options:

| Option | Meaning |
|---|---|
| `-l` | Print additional lock/ownable synchronizer information |
| `-e` | Extended thread information on supported JDKs |
| `-m` | Print mixed stack, including Java and native frames on supported HotSpot |
| `-F` | Force a dump when normal attach is unresponsive on certain JDKs/OSes |

Not every option exists or has the same semantics on every JDK. `-F` in particular depends on platform and version; check help before using.

### 6.1. Saving Thread Dumps

~~~bash
jstack -l <pid> > thread-dump.txt
~~~

Or use:

~~~bash
jcmd <pid> Thread.print
~~~

On Windows PowerShell:

~~~powershell
jstack.exe -l 18420 | Out-File -Encoding utf8 thread-dump.txt
~~~

If you need to analyze deadlock or contention, take multiple dumps spaced a few seconds apart:

~~~bash
jstack -l <pid> > dump-1.txt
# Capture additional dumps after a short interval using an external coordinator
jstack -l <pid> > dump-2.txt
jstack -l <pid> > dump-3.txt
~~~

Comparing multiple snapshots helps distinguish temporarily waiting threads from long-term stuck threads.

### 6.2. Reading Thread States

Common states:

| State | General Meaning | Next Investigation |
|---|---|---|
| `RUNNABLE` | Thread may be running or ready to run; could also be in native I/O | Check CPU profile and stack |
| `BLOCKED` | Waiting for a monitor lock | Find the thread holding the lock |
| `WAITING` | Waiting indefinitely for a condition/notification | Check wait target and protocol |
| `TIMED_WAITING` | Waiting with a timeout, e.g. sleep/park | Check timeout and call site |
| `TERMINATED` | Thread has finished | Check lifecycle and exception logs |

`RUNNABLE` does not guarantee the thread is consuming CPU. A thread may be waiting on native I/O yet still appear `RUNNABLE` depending on the runtime path.

### 6.3. Finding Deadlocks

At the end of a thread dump, HotSpot may print a deadlock detection section if it finds a monitor/ownable synchronizer cycle recognized by the JVM.

Example scenario:

- Thread A holds Lock 1 and waits for Lock 2.
- Thread B holds Lock 2 and waits for Lock 1.

~~~mermaid
flowchart LR
    A["Thread A"] -->|"holds Lock 1"| L1["Lock 1"]
    A -->|"waits for"| L2["Lock 2"]
    B["Thread B"] -->|"holds Lock 2"| L2
    B -->|"waits for"| L1
~~~

When you see a deadlock, identify the waiting threads, required locks, lock owners, and call stacks where locks were acquired. Check whether lock ordering is consistent across code paths.

The JVM only detects deadlock types supported by its analysis mechanism. Not seeing a deadlock section in a dump does not prove the application is free of logical deadlocks or starvation.

### 6.4. High CPU and Thread Dumps

A thread dump does not measure CPU time. If CPU is high:

1. Use OS tools to find the native thread ID consuming CPU.
2. Convert the TID to the representation shown in the thread dump if needed.
3. Capture multiple thread dumps to see whether stacks repeat.
4. Use JFR or a CPU profiler to identify hot methods.

A `RUNNABLE` thread appearing at the same stack across multiple dumps can indicate a loop or compute path, but profiling is needed to confirm.

## 7. jmap — Heap Summary, Histogram, and Heap Dump

`jmap` provides heap information and supports creating heap dumps on HotSpot. This tool can have high impact because certain operations require coordinating with GC or creating large files.

Common command forms:

~~~bash
jmap -heap <pid>
jmap -histo <pid>
jmap -histo:live <pid>
jmap -dump:format=b,file=heap.hprof <pid>
jmap -dump:live,format=b,file=heap-live.hprof <pid>
~~~

Exact options may differ by JDK/platform. Use:

~~~bash
jmap -h
~~~

### 7.1. Heap Summary

`jmap -heap` on supported HotSpot/JDK versions can print heap configuration, collector, and memory region information:

~~~bash
jmap -heap <pid>
~~~

Output may include heap configuration, generation/region summary, and usage. This is an overview snapshot and does not replace GC logs over time.

On newer JDKs, heap information can be viewed using:

~~~bash
jcmd <pid> GC.heap_info
~~~

### 7.2. Class Histogram

~~~bash
jmap -histo <pid>
~~~

A histogram summarizes instance counts and shallow bytes by class. It can be used to spot `byte[]`/`char[]`, collection nodes, entries, String/object wrappers, or application classes appearing more frequently than expected.

`-histo:live` requests counting live objects according to tool semantics; this operation may trigger GC and cause a pause. Assess impact before running in production.

A histogram only shows counts and shallow size per class. It does not indicate which objects retain other objects or the call paths creating them. Use a heap dump, dominator tree, and Path to GC Roots when hunting retention.

### 7.3. Creating a Heap Dump

~~~bash
jmap -dump:format=b,file=heap.hprof <pid>
~~~

To request dumping live objects on supported versions:

~~~bash
jmap -dump:live,format=b,file=heap-live.hprof <pid>
~~~

A heap dump can be very large, requiring disk capacity and write time. Depending on options/implementation, the operation may require GC or pause the application for a considerable duration.

On modern JDKs, the command typically used is:

~~~bash
jcmd <pid> GC.heap_dump /path/to/heap.hprof
~~~

Check `jcmd <pid> help GC.heap_dump` on the exact JDK to inspect options such as `-all` and specific impacts. By default it may dump live objects and request a Full GC; options to dump all objects can change semantics/impact.

### 7.4. Heap Dumps Are Sensitive

Heap dumps can contain passwords, tokens, session data, request/response payloads, PII, cache contents, and internal endpoints. Store dumps in a location with restricted access, encrypt at rest/in transit, set retention, and delete per policy. Do not attach heap dumps to public tickets or send them outside the organization without authorization.

### 7.5. Analyzing Heap Dumps

Tools such as Eclipse Memory Analyzer (MAT) can assist with:

- Histogram: which classes have many instances.
- Dominator Tree: which objects retain the majority of retained heap.
- Path to GC Roots: why objects remain reachable.
- Leak Suspects: suggestions for object groups with large retained size.

Distinguish:

- **Shallow heap:** the size of the object itself.
- **Retained heap:** the amount of heap that could be reclaimed if that object/dominator no longer held its dependent objects.

An object with a small shallow size can still dominate a massive object graph.

## 8. jcmd — The Modern Diagnostic Interface to Know

Although this topic focuses on the five traditional tools, `jcmd` is an important choice in modern JDKs. It consolidates many VM-specific commands and is often preferred over older utilities.

List JVM processes:

~~~bash
jcmd -l
~~~

View commands supported by a process:

~~~bash
jcmd <pid> help
~~~

Commonly used commands:

| Command | Purpose |
|---|---|
| `VM.version` | VM version |
| `VM.command_line` | Launch command line |
| `VM.flags` | Effective JVM flags |
| `VM.system_properties` | System properties |
| `Thread.print` | Thread dump |
| `GC.heap_info` | Heap summary |
| `GC.class_histogram` | Class histogram |
| `GC.heap_dump` | Heap dump |
| `JFR.start` / `JFR.dump` / `JFR.stop` | Control Java Flight Recorder |

Example:

~~~bash
jcmd 18420 VM.flags
jcmd 18420 VM.command_line
jcmd 18420 Thread.print
jcmd 18420 GC.heap_info
~~~

The `jcmd` command list depends on the JDK and target process. Some commands have high impact; read the command description before running.

### 8.1. Why Is jcmd Usually Preferred?

- Commands can be discovered via `help`.
- Covers many operations that previously required separate tools.
- Provides a unified interface for many VM operations.
- Can control JFR and retrieve other runtime data.

That does not mean every command is safe or pause-free. `GC.heap_dump`, `GC.class_histogram`, and some VM operations can consume CPU, I/O, or pause the application.

## 9. Tool Scope by JDK

Traditional utilities span multiple JDK generations. Distinguish:

1. Whether the tool exists: runtime images may exclude tools; vendors may package differently.
2. Whether an option exists: syntax and flags can change.
3. Whether an operation is still supported: some utilities are kept for compatibility but may be marked experimental, unsupported, or superseded by recommendations to use other tools.

### 9.1. JDK 8 and Older JDKs

In HotSpot JDK 8 environments:

- `jps`, `jinfo`, `jstat`, `jstack`, and `jmap` are normally distributed in JDK `bin`.
- Many legacy runbooks use `jinfo` for flags/properties, `jstack` for thread dumps, and `jmap` for heap dumps.
- GC logging typically uses legacy flags like `-XX:+PrintGCDetails`.
- Certain options for forced dumps or mixed mode may only be available on certain OSes/architectures.

If operating JDK 8, consult the specific vendor's documentation and help; do not apply modern JDK unified logging syntax to all JDK 8 builds.

### 9.2. JDK 9 and Above

JDK 9 introduced unified logging to HotSpot, while `jcmd` increasingly became the primary diagnostic interface. Traditional tools may still be present, though not all are the recommended choice for every task.

Modern GC logging example:

~~~bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Compared to legacy GC logging flags, unified logging lets you select tags, levels, output files, and decorators in a consistent structure.

### 9.3. Modern JDKs and Vendor Variations

On modern JDKs:

- Prefer `jcmd` for flags, properties, thread dumps, heap info/histograms/dumps, and JFR when commands are available.
- `jinfo` may remain for compatibility, though many use cases have corresponding commands in `jcmd`.
- `jstat` remains useful for statistical sampling, but does not replace GC logs/JFR.
- `jstack` and `jmap` may still be present, but check vendor help and recommendations.
- A custom runtime image may contain no tools at all if packaging stripped them out.

Do not claim a tool "was removed from all JDKs" simply because it is missing from one image. Check the binary, vendor documentation, and the actual runtime's command help.

### 9.4. Practical Selection Matrix

| Task | Legacy JDK / Traditional Runbook | Modern JDK |
|---|---|---|
| Find PID | `jps` | `jps`, `jcmd -l`, OS process tools |
| View flags | `jinfo -flags` | `jcmd VM.flags`; `jinfo` if suitable |
| View properties | `jinfo -sysprops` | `jcmd VM.system_properties` |
| GC statistics | `jstat -gcutil` | `jstat`, GC unified log, JFR |
| Thread dump | `jstack -l` | `jcmd Thread.print`, `jstack` |
| Heap histogram | `jmap -histo` | `jcmd GC.class_histogram`, `jmap` |
| Heap dump | `jmap -dump` | `jcmd GC.heap_dump`, `jmap` |
| JFR | Per JDK/vendor capability | `jcmd JFR.*`, JDK Mission Control |

This is a selection guide, not an absolute compatibility matrix. Check supported commands on the target process.

## 10. Impact Levels and Operational Risks

Not every diagnostic command is "read-only" in the sense of having zero performance impact. Some operations require a VM operation, safepoint, GC, or writing large amounts of data to disk.

| Operation | Typical Impact Level | Things to Watch |
|---|---|---|
| `jps` | Low | Discovery can be restricted by namespace/permissions |
| `jinfo -flags/-sysprops` | Low to moderate | Attach; output may contain secrets |
| `jstat` | Low | Sampling has small overhead; data is not a full trace |
| `jstack` | Low to moderate | May require safepoint/VM operation; dump is only a snapshot |
| `jmap -histo` | Moderate to high depending on options | May scan the heap; live histogram may trigger GC |
| `jmap -dump` | High | Pause, I/O, large file, latency impact |
| `jcmd GC.heap_dump` | High | May request Full GC and write large heap |
| `jcmd GC.class_histogram` | Moderate to high | May scan the heap or trigger GC depending on options/JDK |

Actual impact depends on heap size, collector, thread count, filesystem, JDK, and process state. Do not run a heap dump during peak hours without assessing impact and disk space.

### 10.1. Disk Space and I/O

A heap dump can be close to or larger than the used heap size depending on contents and format. Before dumping:

- Check disk space.
- Choose a filesystem that is fast enough and has enough room.
- Place the file on a volume with restricted access permissions.
- Ensure the process has write permissions.
- Determine retention and safe file transfer methods.

If the filesystem fills up, the dump operation can fail and disrupt the system.

### 10.2. Permission and Attach Restrictions

Attach can be blocked by a user differing from the process owner, JVM options disabling the attach mechanism, OS policies, container security profiles, different PID/mount namespaces, or an unresponsive JVM.

Do not arbitrarily enable attach in production without understanding the security boundary. Attach allows tools to send administrative commands to the JVM and can read sensitive data.

## 11. Symptom-Based Diagnostic Workflows

### 11.1. Unresponsive Service

1. Use `jps -lv` or OS process tools to find the exact PID.
2. Capture three thread dumps spaced a few seconds apart using `jstack -l` or `jcmd Thread.print`.
3. Look for BLOCKED, WAITING, deadlocks, and repeated stacks.
4. Correlate with request logs, thread pools, and downstream latency.
5. If CPU is high, use JFR/profilers to identify hot threads/methods.

### 11.2. Growing Heap or Suspected Memory Leak

1. Use `jstat -gcutil` to sample trends.
2. Inspect GC logs for after-GC heap and collection frequency.
3. Use `jmap -histo` or `jcmd GC.class_histogram` to find classes with high counts.
4. If needed, create a heap dump during a change window.
5. Use MAT to inspect the dominator tree and Path to GC Roots.
6. Distinguish allocation churn from retention leaks.

### 11.3. Frequent GC

1. Confirm collector and flags with `jinfo` or `jcmd VM.flags`.
2. Collect `jstat -gcutil` over time.
3. Read GC unified logs or legacy GC logs depending on the JDK.
4. Inspect allocation rate, live set, and promotion.
5. Use JFR allocation events to find where objects are created.

### 11.4. Growing Class Metadata

1. Monitor `jstat -class`.
2. Inspect class loading/unloading events in JFR if available.
3. View classloader statistics using a command supported by the JDK, such as `jcmd VM.classloader_stats`.
4. Check dynamic proxies, plugin reloads, script engines, or classloader lifecycles.
5. If needed, use a heap dump to find which objects still retain the classloader.

## 12. Sample Runbook

Suppose a Java service has an unknown PID and is showing rising latency:

~~~bash
# 1. Find the process
jps -lv

# 2. Verify JVM configuration
jcmd <pid> VM.command_line
jcmd <pid> VM.flags

# 3. Take a thread dump
jcmd <pid> Thread.print > threads-1.txt

# 4. Monitor GC statistics for 10 seconds
jstat -gcutil <pid> 1000 10

# 5. View heap summary
jcmd <pid> GC.heap_info
~~~

Only when histogram or GC evidence indicates you need to examine the object graph should you consider:

~~~bash
# Operation that can cause GC/pauses and produce large output
jcmd <pid> GC.class_histogram

# High-impact heap dump; choose a path with sufficient space
jcmd <pid> GC.heap_dump /secure-diagnostics/heap.hprof
~~~

This is a suggested sequence, not a script to run blindly as one block. Stop after each step to inspect the result and evaluate whether the next step is necessary.

## 13. Storing and Comparing Evidence

A dump file is only useful if you know which process it came from and under what conditions. Record metadata alongside it:

- Timestamp and timezone.
- Host/container/pod identity.
- PID in the corresponding namespace.
- JDK vendor/version.
- Application build/version.
- JVM command line and flags (with secrets redacted).
- Collector and heap size.
- Workload/traffic at capture time.
- Command executed and tool version.

When comparing thread dumps, GC logs, or histograms across two points in time, ensure equivalent process identity and load conditions.

## 14. Common Errors When Using Tools

| Symptom | Possible Cause | Remediation |
|---|---|---|
| `jps` does not see the process | Different user/namespace, attach blocked, different runtime | Verify with OS tools inside the right container |
| `jinfo` attach fails | Permissions, attach socket, JDK/vendor mismatch | Use matching user/JDK, check attach settings |
| `jstat` reports invalid option | Option absent in that JDK/collector | Run `jstat -options` and read help |
| `jstack` is unresponsive | Busy JVM, attach not working, or OS restriction | Try `jcmd Thread.print`, check permissions; consider force mode only when supported |
| Thread dump has many RUNNABLE | May be CPU-bound or native I/O | Use CPU profiling and multiple snapshots |
| `jmap -histo:live` increases pauses | Live histogram may trigger GC/heap scan | Assess impact; consider non-live histogram or JFR |
| Heap dump fails | Low disk, permissions, attach, or VM state | Check disk/permissions and error logs |
| Heap dump is huge | Large heap/object graph | Provision storage, restrict access and retention |
| Output differs from runbook | Different JDK/vendor/version | Use help and documentation for the exact runtime |
| Tool missing in container | Runtime-only image packaged | Use compatible JDK tools in the same namespace per operational policy |

## 15. Checklist Before Running Commands in Production

- [ ] Exact PID and service identity verified.
- [ ] Process JDK vendor/version identified.
- [ ] Tool runs in the right host/container/PID namespace.
- [ ] User running the tool has appropriate permissions.
- [ ] Help for the exact tool/version read.
- [ ] Operation classified as sampling, snapshot, or heap-wide operation.
- [ ] Potential for safepoints, GC pauses, and I/O assessed.
- [ ] Disk space checked before dumping.
- [ ] Storage location with restricted access selected.
- [ ] Secrets redacted in command line/properties/logs.
- [ ] Timestamp, flags, and workload context saved.
- [ ] Plan in place for stopping, retention, and deleting diagnostic artifacts.

## 16. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| `jps` lists every Java process on the machine | It only lists JVMs discoverable under the current environment/permissions |
| The host PID is always identical to the container PID | PID namespaces can map them differently |
| `jinfo` is the only way to view JVM flags | `jcmd VM.flags` is the modern, generally preferred option |
| `jinfo -flag` can change any flag | Only certain flags can be changed at runtime |
| `jstat` is a full profiler | It samples statistics; it does not provide call stacks or object retention |
| `jstat` showing no GC means no GC occurred | Sampling intervals can miss short events; use GC logs/JFR |
| A RUNNABLE thread is definitely using CPU | It may be in native I/O or ready to run |
| A single thread dump proves there is no deadlock | A dump is a snapshot; logical deadlocks/starvation may not be detected |
| `jmap -histo:live` has zero impact | It can trigger GC/heap scan and cause pauses |
| A heap histogram shows which objects retain the heap | It only summarizes classes/instances; a heap dump and dominator analysis are needed |
| Heap dumps are always safe to share | They may contain secrets and user data |
| JDK 8 tool syntax works unchanged on modern JDKs | Options and outputs depend on JDK/vendor |
| `jcmd` causes no pauses because it is a newer tool | Some `jcmd` commands have high impact and require VM operations |

## Key Takeaways

`jps` helps find JVM processes; `jinfo` inspects flags and properties; `jstat` samples GC/class/compiler statistics; `jstack` captures thread dumps; `jmap` inspects the heap and creates heap dumps. Each tool has its own scope, and capabilities vary by JDK, vendor, OS, user permissions, and container namespace.

On modern JDKs, explore `jcmd <pid> help` and prefer the corresponding commands such as `VM.flags`, `VM.system_properties`, `Thread.print`, `GC.heap_info`, `GC.class_histogram`, and `GC.heap_dump` when appropriate. Sampling and snapshots are not the same as continuous profiling; histograms do not replace the heap graph; thread dumps do not measure CPU. Assess impact before heap-scanning or dump operations, protect sensitive data, and always verify the exact process/JDK before running commands in production.
