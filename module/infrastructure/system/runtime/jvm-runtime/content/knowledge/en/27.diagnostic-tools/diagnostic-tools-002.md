# jcmd and How to Look Up Commands Actually Supported by the JVM

`jcmd` is a diagnostic tool included with the JDK that lets you send diagnostic commands to a running Java process. Instead of assuming every JVM supports the same set of commands, operators can query the target process directly with `jcmd <pid> help`, inspect each command's syntax with `jcmd <pid> help <command>`, and then run only the commands advertised by that runtime.

The key point of this topic is discovering commands against the actual runtime. The command set depends on JDK version, vendor, platform, JVM type, startup configuration, and the ability to attach to the process. A command available on a developer machine might not exist in production; a command may be listed yet still fail because a prerequisite has not been enabled or due to access permissions. Some commands only read information, whereas others can cause pauses, trigger GC, write heap dumps, or create large recordings.

This lesson guides you on how to identify the exact process, discover the command set, read per-command help, assess impact before execution, and use `jcmd` safely to investigate the JVM. Examples cover runtime info, JVM flags, heap, threads, class loaders, Native Memory Tracking, and Java Flight Recorder; each example emphasizes checking supported commands on the target JVM before use.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what `jcmd` is used for and how the attach mechanism works operationally.
2. Distinguish `jcmd -l` from listing all Java processes across the entire machine.
3. Discover the diagnostic command list of the exact target JVM.
4. Use general help and per-command help to look up syntax.
5. Understand why command sets differ across JDKs, vendors, platforms, and configurations.
6. Identify low-, medium-, or high-impact commands according to runtime help.
7. Choose appropriate commands to inspect JVM flags, heap, threads, class loaders, NMT, and JFR.
8. Identify prerequisites such as NMT or JFR recording support.
9. Diagnose attach failures, wrong PIDs, missing permissions, and unsupported commands.
10. Build a controlled workflow for using `jcmd` in production.

## 1. jcmd in the JVM Tooling Ecosystem

### 1.1. Role of jcmd

`jcmd` is a command-line tool in the JDK used to send diagnostic commands to a running JVM. The JVM receives the command and executes the corresponding action, then returns the result to the terminal.

Common task groups:

- Inspect version, uptime, command line, and JVM flags.
- Inspect heap information and class statistics.
- Print thread dumps.
- Inspect class loader statistics.
- Inspect Native Memory Tracking if enabled.
- Start, check, stop, or dump JFR recordings.
- Perform other administrative/diagnostic operations provided by the runtime.

`jcmd` is not a fixed set of commands independent of the JVM. It is an interface for sending requests; the target JVM itself advertises which commands it supports and executes them.

### 1.2. Why Query the Target JVM First?

Two Java processes on the same machine can differ in:

- JDK major version.
- JDK vendor and build.
- HotSpot or another JVM implementation.
- Platform and architecture.
- Startup options.
- Bundled modules or runtime features.
- Diagnostic configurations such as Native Memory Tracking.
- JFR availability and recording options.

Therefore, a command list from documentation for one version is not proof that another process has the same command set. The reliable approach is to query help directly from the PID under investigation.

### 1.3. How Does jcmd Differ from jps, jstack, jmap, and jstat?

| Tool | Typical Role |
|---|---|
| `jcmd` | Sends multiple diagnostic commands to a JVM; command set is advertised by the runtime |
| `jps` | Lists JVM processes visible via the corresponding mechanism |
| `jstack` | Captures thread stack dumps; capabilities and usage vary by JDK |
| `jmap` | Performs heap/map-related operations; behavior varies by version |
| `jstat` | Samples GC/performance counter statistics |
| `jfr` | Analyzes collected JFR recordings |

In many situations, `jcmd` is a convenient starting point because it consolidates many diagnostic actions under one interface. However, do not assume it replaces every other tool or has every capability on every runtime.

### 1.4. jcmd Requires JDK Tools

`jcmd` is typically distributed in the JDK's `bin` directory. Production images with only a minimal JRE installed may not contain this tool.

You can check the executable being used:

~~~bash
which jcmd
jcmd -h
~~~

On Windows:

~~~powershell
where.exe jcmd
jcmd -h
~~~

If multiple JDKs are present, check the full path to avoid invoking a `jcmd` from a different JDK than the target JVM.

## 2. Identifying the Right JVM Process

### 2.1. Listing Visible JVM Processes

Use:

~~~bash
jcmd -l
~~~

This command lists JVM processes that the tool can discover in the current environment scope. Output typically includes the PID and main class/shortened command line information.

Do not treat this as an exhaustive list of every Java process on the host. Visibility can be restricted by user, container, namespace, access permissions, and how the JVM was launched.

### 2.2. Using PIDs from Process Management Systems

In production, the PID can be obtained from:

- A process supervisor or service manager.
- A container runtime or orchestrator.
- Operating system process listings.
- Monitoring/agents attached to the process.
- PID files or logs recorded by the service at startup.

After identifying the PID, cross-check the command line, user, start time, and service identity. Avoid sending diagnostic commands to a PID merely because it happens to be an observable PID number.

### 2.3. PIDs in Containers

The PID displayed from the host may differ from the PID inside the container's PID namespace. A command run inside the container may see PID 1, whereas the host sees a different PID.

Run `jcmd` inside the appropriate environment/namespace or use the PID recognized by that environment's attach mechanism. Do not take a host PID and assume it works from a shell inside the container.

### 2.4. Verifying the Process Before Execution

A brief workflow:

1. List processes with `jcmd -l` or OS tools.
2. Confirm the PID belongs to the right application.
3. Check the user owning the process.
4. Confirm the compatible JDK/toolchain.
5. Send lightweight read-only commands such as `VM.version` or `VM.command_line` if supported.
6. Only then run potentially resource-intensive diagnostics.

## 3. Discovering the Command Set of the Target JVM

### 3.1. Help for the jcmd Executable

Start with:

~~~bash
jcmd -h
~~~

This help describes the executable's syntax, how to specify a PID, and common invocation forms. It does not necessarily list all diagnostic commands of a specific process.

### 3.2. Querying the Target JVM for Its Command List

Syntax:

~~~bash
jcmd <pid> help
~~~

Example:

~~~bash
jcmd 24680 help
~~~

The JVM returns the commands advertised by that process. The list may include groups such as:

- `VM.version`
- `VM.command_line`
- `VM.flags`
- `VM.uptime`
- `GC.heap_info`
- `GC.class_histogram`
- `Thread.print`
- `VM.classloader_stats`
- `JFR.*`
- `VM.native_memory`

These are only common examples on certain HotSpot/JDK builds. Do not use this illustrative list in place of the actual output from the target PID.

### 3.3. Looking Up Syntax for a Command

Once a command appears in the list, query its specific help:

~~~bash
jcmd <pid> help <command>
~~~

Example:

~~~bash
jcmd 24680 help GC.heap_info
jcmd 24680 help Thread.print
jcmd 24680 help JFR.start
~~~

Command-specific help is where you confirm:

- Whether the command is supported by the process.
- Syntax and parameter order.
- Required/optional options.
- Default values.
- Output file or path parameters.
- Prerequisites.
- Impact or operational warnings if provided by the runtime.

Do not guess options based on a command with the same name in a different JDK.

### 3.4. Commands Without Help or Not Listed

If a command does not appear in `jcmd <pid> help`:

1. Do not keep trying a series of variations.
2. Confirm the PID and target runtime.
3. Check whether the `jcmd` being used is from the matching JDK/vendor.
4. Check whether the command is provided by that runtime.
5. Use another tool/API supported by the runtime if needed.

An unlisted command might not exist in that build, might have been removed, renamed, or be unavailable in the current environment.

### 3.5. Command Discovery Diagram

~~~mermaid
flowchart TD
    A["Identify JVM PID"] --> B["jcmd -l / verify process"]
    B --> C["jcmd PID help"]
    C --> D{"Is target command listed?"}
    D -->|No| E["Verify JDK, PID, vendor, and environment"]
    E --> F["Choose a supported tool/command"]
    D -->|Yes| G["jcmd PID help command"]
    G --> H{"Are syntax and conditions clear?"}
    H -->|No| I["Read help, impact, and prerequisites"]
    I --> G
    H -->|Yes| J["Assess impact and run under control"]
    J --> K["Save output, timestamp, and correlate metrics"]
~~~

## 4. Reading Help and Assessing Impact

### 4.1. Help Is the Runtime Contract at Execution Time

The output of `help` on the target process is more valuable than a command copied from an old runbook. It reflects the command set and syntax advertised by the runtime at query time.

A runbook should record:

- JDK vendor/version.
- PID or service instance.
- Verified command.
- Relevant help output.
- Prerequisites.
- Impact level and execution time.
- Output storage location.

### 4.2. Low Impact Does Not Mean Free

A read-only command still requires attaching, processing the request, and generating output. Overly large output can cause I/O, increase log volume, or affect the terminal/automation.

For commands that traverse the heap, print histograms, or dump data, the cost can be significantly higher. Check the impact reported by the JVM and evaluate it on the specific environment.

### 4.3. Medium/High Impact

Some diagnostic actions can:

- Cause a stop-the-world pause or trigger GC.
- Traverse a large number of objects/classes/threads.
- Create large dump files.
- Write JFR recordings with significant event volume.
- Increase I/O or CPU during execution.

If the help output has an impact field, read its exact value and record it. If there is no impact label, do not infer that the command is safe; examine the command's description, prerequisites, and effect.

### 4.4. Prioritize Observation Commands First

During incident investigation, start with low-impact commands that answer a specific question. For example, inspect version/flags before requesting a heap dump. If you only need thread states, you do not need to dump the entire heap yet.

Do not run batches of heavy commands "just to have enough data." Every command should have a hypothesis, purpose, operator, timestamp, and output storage location.

## 5. Common Runtime Information Commands

The examples in this section are samples only. Before using them on a real process, confirm the command is listed and read its individual help.

### 5.1. VM.version

~~~bash
jcmd <pid> VM.version
~~~

Used to view VM version information. Useful when you need to confirm which JDK/vendor the process is actually running instead of relying on the shell's JDK.

### 5.2. VM.command_line

~~~bash
jcmd <pid> VM.command_line
~~~

Shows the command line received by the JVM at launch. Can be used to check:

- JAR/main class/module.
- JVM options.
- System properties passed via `-D`.
- Declared heap/GC flags.

Output may contain sensitive information if the command line has tokens or credentials. Handle and store output according to the system's security policy.

### 5.3. VM.flags

~~~bash
jcmd <pid> VM.flags
~~~

Used to view effective JVM flags or values reported by the runtime. This is how to verify actual configuration rather than only reading expected configuration files.

Presentation and level of detail depend on the JDK. Cross-check with the command line and startup logs when distinguishing explicitly set flags from flags chosen by ergonomics.

### 5.4. VM.uptime

~~~bash
jcmd <pid> VM.uptime
~~~

Shows how long the JVM has been running. Useful when correlating GC events, JFR recordings, incident timelines, and time since service startup.

### 5.5. VM.system_properties

~~~bash
jcmd <pid> VM.system_properties
~~~

Can print the process's system properties. Output may contain internal paths, environment information, or sensitive data set by the application. Do not post raw output to public tickets/chats without filtering.

### 5.6. Checking a Command Before Invoking

Example workflow:

~~~bash
jcmd <pid> help VM.flags
jcmd <pid> VM.flags
~~~

If command help returns nothing or the command is not listed, stop and verify instead of guessing syntax.

## 6. Heap and GC-Related Commands

### 6.1. GC.heap_info

~~~bash
jcmd <pid> help GC.heap_info
jcmd <pid> GC.heap_info
~~~

This command typically provides heap information at the sampling moment. The format depends on the collector/JDK and may show capacity, used, or generation/region details.

Use it to answer questions about the current heap state; it does not show which objects are retaining memory and does not replace a heap dump.

### 6.2. GC.class_histogram

~~~bash
jcmd <pid> help GC.class_histogram
~~~

If supported and help confirms the syntax, it can be used to obtain a per-class histogram. Output typically helps identify classes with many instances or large total shallow size.

Assess impact before running. A histogram may require traversing many objects and cause significant impact; depending on options/runtime, GC-related behavior may differ. Read the target process's help, especially options affecting whether unreachable objects are included or how execution proceeds.

A histogram does not provide retained size and does not fully explain which objects retain others. Use a heap dump and dominator/path to GC roots when retention analysis is needed.

### 6.3. GC.heap_dump

~~~bash
jcmd <pid> help GC.heap_dump
~~~

A heap dump can produce a large file and significantly impact the process. Some runtimes/options may request a full GC before dumping; options and defaults must be confirmed from the target JVM's help.

Before running, check:

- Free disk space.
- Output path and write permissions.
- Sensitivity of data in the heap.
- Pause duration/impact on requests.
- Safe dump storage and deletion procedures.
- Whether a heap dump is truly needed to answer the question.

Do not casually run a heap dump during an incident just to "take a look." This operation requires justification, appropriate timing, and sufficient capacity.

### 6.4. GC.run

Some HotSpot/JDK builds include `GC.run` to request garbage collection. It may be equivalent to an explicit GC request, though actual behavior depends on the JVM and configuration.

Do not use this command as a default step to "clean the heap" before reading metrics. Explicit GC can cause pauses, alter the state under investigation, and will not reclaim reachable objects.

### 6.5. Correlating with GC Logs

`jcmd` provides snapshots or diagnostic actions; GC logs provide a timeline. When investigating heap pressure, correlate:

- Heap used/capacity before and after collection.
- Collection type and cause.
- Pause duration.
- Collection frequency.
- Post-GC baseline.
- Allocation rate and promotion if available.

## 7. Thread-Related Commands

### 7.1. Thread.print

~~~bash
jcmd <pid> help Thread.print
jcmd <pid> Thread.print
~~~

This command typically prints a thread dump containing thread names, states, stack traces, and related synchronization information provided by the JVM.

Use thread dumps to investigate:

- BLOCKED or WAITING threads.
- Deadlocks.
- Lock contention.
- Thread pool saturation.
- Multiple threads waiting on the same resource.
- Threads in native methods or I/O paths.

### 7.2. One Dump Is a Snapshot

A single thread dump shows the state at one instant. To distinguish a true deadlock, slow threads, or normal waiting states, you may need multiple dumps spaced at an appropriate interval and correlated with metrics.

If many threads share the same stack, verify whether they are actually stuck or simply waiting by design.

### 7.3. Impact and Data Protection

Thread dumps are usually smaller than heap dumps, yet an application can have thousands of threads or very deep stacks. Output can contain thread names, URLs, queries, or sensitive data in stack/local diagnostic contexts.

Assess size, access permissions, and storage practices before sharing.

## 8. Class Loaders and Class Metadata

### 8.1. VM.classloader_stats

If the target JVM advertises this command:

~~~bash
jcmd <pid> help VM.classloader_stats
jcmd <pid> VM.classloader_stats
~~~

Output may provide statistics on class loaders, class counts, or related metadata areas depending on the implementation.

Useful when investigating:

- Continuously growing class loader count.
- Redeploy/plugin lifecycles failing to release class loaders.
- Metaspace growth.
- Abnormally high number of loaded classes.

### 8.2. Histograms and Class Loader Stats Answer Different Questions

Histograms focus on instance counts/sizes by class. Class loader stats focus on loaders and class metadata. The two sources complement each other but do not replace a heap dump or class unloading analysis.

### 8.3. Do Not Assume Every JVM Has the Same Command

Command names and outputs depend on the runtime. Always query help first. If the command is absent, use JMX, JFR, logging, or other tools supported by the runtime.

## 9. Native Memory Tracking

### 9.1. Prerequisites

Native Memory Tracking (NMT) needs to be enabled at JVM startup with an appropriate flag, for example:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Or another detail level if supported by the runtime and the workload tolerates the overhead.

NMT cannot be enabled retroactively to capture allocations that occurred earlier.

### 9.2. Looking Up the Command

~~~bash
jcmd <pid> help VM.native_memory
~~~

If supported and NMT is enabled, the command can provide summary or detail according to the syntax shown by help.

Common example:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Subcommands such as baseline/diff or detail may exist depending on the version. Do not use options not confirmed by the process's help.

### 9.3. What Does NMT Help Analyze?

NMT can categorize certain native memory regions managed by the JVM, such as:

- Java Heap.
- Class/Metaspace.
- Thread.
- Code.
- GC.
- Compiler.
- Internal and other categories depending on implementation.

NMT is useful when RSS grows while heap usage does not grow correspondingly. However, it does not fully track all allocations by third-party native libraries or all OS memory mappings.

### 9.4. Comparing Baseline and Diff

If the NMT command set supports baseline/diff, you can capture a baseline after the application stabilizes and compare after a workload interval. Read the output carefully to distinguish reserved from committed memory, and avoid summing overlapping categories.

## 10. Java Flight Recorder via jcmd

### 10.1. Checking the JFR Command Set

Start with:

~~~bash
jcmd <pid> help
jcmd <pid> help JFR.start
~~~

JFR command availability, options, and defaults depend on the JDK/vendor. Use the target process's help to confirm syntax.

### 10.2. Starting a Recording

A common command form on HotSpot JDKs with JFR:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=60s filename=/var/tmp/incident.jfr
~~~

This is an example, not guaranteed syntax across all versions. Before running, check actual options and file storage policy. The `profile` recording setting can produce significant event volume and overhead; choose an appropriate duration and setting.

### 10.3. Checking Recordings

If supported:

~~~bash
jcmd <pid> JFR.check
~~~

This command can list active recordings or related information. Read help first to confirm options.

### 10.4. Stopping or Dumping Recordings

Some runtimes support commands like `JFR.stop` or `JFR.dump`. Syntax and filename requirements must be verified:

~~~bash
jcmd <pid> help JFR.stop
jcmd <pid> help JFR.dump
~~~

Do not assume a recording will stop when the application exits or that files are written to the current directory. Verify that the output file exists, its size, and access permissions.

### 10.5. Analyzing JFR Files

Once you have a recording, you can use the `jfr` tool from a matching JDK:

~~~bash
jfr summary /var/tmp/incident.jfr
jfr print --events jdk.GarbageCollection /var/tmp/incident.jfr
~~~

`jfr` event names and options also depend on the version. JFR is a data source for correlating GC, allocation, CPU, and thread activity; it does not automatically conclude root cause.

## 11. Sample Diagnostic Workflows

### 11.1. Scenario: Latency Spike and Suspected GC

The goal is to determine whether abnormal GC pauses occurred while avoiding unnecessary additional load.

1. Confirm PID and service instance.
2. Run `jcmd <pid> help` to discover the command set.
3. Look up help for `VM.version`, `VM.command_line`, `VM.flags`, `GC.heap_info`, and `Thread.print` if listed.
4. Collect runtime/flags info and a heap snapshot.
5. Correlate GC logs with p95/p99 latency.
6. If thread states are needed, run `Thread.print` and record the timestamp.
7. If an allocation/GC timeline is needed, check the JFR command set and recording policy.
8. Only take a heap dump when the question involves object retention and impact/disk/privacy have been assessed.

### 11.2. Scenario: RSS Growing While Heap Is Stable

1. Look up `VM.native_memory` in help.
2. Confirm NMT was enabled at startup.
3. Collect NMT summary/diff according to supported commands.
4. Correlate process RSS, thread count, and container memory.
5. Check direct buffers, JNI/native libraries, metaspace, and code cache.
6. If NMT does not cover the suspected area, use OS metrics or an appropriate native profiler.

### 11.3. Scenario: Suspected Deadlock

1. Confirm the exact PID.
2. Look up `Thread.print`.
3. Capture dumps and timestamps.
4. Inspect thread states, stacks, and monitor/lock information.
5. Repeat snapshots if needed to see whether states progress.
6. Check the deadlock report if printed by the JVM.
7. Correlate with request/thread pool metrics.

### 11.4. Scenario: Metaspace Growing After Redeploy

1. Check `VM.classloader_stats` if available.
2. Cross-check with a heap histogram or heap dump when needed.
3. Inspect JFR/class loading events if a recording contains data.
4. Find class loaders still reachable via threads, ThreadLocal, static references, or registries.
5. Do not conclude a leak solely from rising class loader count in a single snapshot; trend and lifecycle evidence are required.

## 12. Attach Mechanism and Operational Limits

### 12.1. Attach Is Communication with a Running JVM Process

`jcmd` needs to communicate with the target JVM through the runtime/platform attach mechanism. This is why a command can fail even though the PID exists.

Commonly involved conditions:

- The target process is running and the attach listener can serve requests.
- The executing user has appropriate permissions for the process.
- The tool and process are in an environment/namespace that can communicate.
- The JVM does not have dynamic attach disabled via configuration.
- The platform/runtime supports that mechanism.

Details vary between OSes and JDKs; use actual error messages and runtime documentation to diagnose.

### 12.2. User Permissions

On many systems, diagnostic attach is restricted by user or OS permissions. Running `jcmd` as a different user may fail to attach.

Prefer using the proper service account or approved operational procedure. Do not automatically escalate broad privileges just because an attach attempt failed once.

### 12.3. Disabled Attach or Hardened Environments

Some JVMs may be launched with a flag disabling the attach mechanism or packaged in a hardened environment. In that case, `jcmd` cannot connect even though the process is active.

If attach is disabled, rely on pre-configured telemetry such as JMX, GC logs, JFR startup recordings, or service-level diagnostics per policy.

### 12.4. PID Namespaces and Containers

Running from the host vs. inside a container can see different PIDs. The tool must operate in the appropriate namespace. Also verify that the filesystem/socket used for attach is accessible and user mapping matches.

### 12.5. JDK Mismatch

A newer or older JDK tool may interact differently with the target JVM. Whenever possible, use a toolchain matching the target JDK/vendor and verify output via help/version. Do not treat a command running without error as a guarantee that all semantics are identical.

## 13. Storing and Interpreting Output

### 13.1. Record Timestamps and Context

Every diagnostic run should record:

- Timestamp and timezone.
- Host/container/service instance.
- PID and user.
- JDK vendor/version.
- Full command.
- Exit code and stderr.
- Output path.
- System load at execution time.
- Notes on observed impact or pauses if any.

Do not save isolated outputs without context, because a thread dump or heap snapshot without a timestamp is very hard to correlate with an incident.

### 13.2. Protecting Sensitive Data

Outputs from `VM.command_line`, `VM.system_properties`, thread dumps, heap dumps, and JFR can contain:

- Tokens or credentials inadvertently passed in the command line/properties.
- Internal URLs, SQL, or request contents.
- Class/package names and system structure.
- User data in the heap.
- Infrastructure details and internal paths.

Store according to access control, retention, and data handling policies. Do not send raw dumps to unauthorized destinations.

### 13.3. Do Not Turn Outputs into Immediate Conclusions

Diagnostic commands provide evidence at a single point in time or from one perspective. Conclusions require cross-checking multiple sources:

- Heap snapshots with GC logs.
- Thread dumps with CPU/latency.
- NMT with RSS/container metrics.
- JFR with allocation and request timelines.
- Class loader stats with redeploy lifecycles.

A high number alone does not prove a leak; a WAITING thread alone does not prove a deadlock.

## 14. Common Errors and How to Handle Them

### 14.1. jcmd Not Found

Possible causes are that only a JRE/minimal runtime is installed, PATH points to the wrong JDK, or the tool is not in the image.

How to handle: locate an authorized JDK tool installation, check the executable, and avoid downloading/copying binaries from unknown sources into production.

### 14.2. Process Not Found

`jcmd -l` does not list the expected process. Check:

- Is the process actually a JVM?
- Are user and namespace the same?
- Is the PID correct?
- Does the JVM belong to a different environment/container?
- Are there attach/process discovery restrictions?

### 14.3. Attach Failed or Operation Not Permitted

Check user permissions, attach settings, platform, namespace, and process state. If the environment intentionally disables attach, use diagnostics prepared from startup rather than trying to bypass policy.

### 14.4. Unknown Diagnostic Command

The command might not be supported on the target JVM. Run general help again on the exact PID, confirm version/vendor, and select a command present in the list.

### 14.5. Illegal Argument or Wrong Syntax

Use `jcmd <pid> help <command>` to get the target's syntax. Check option order, values, spaces, and shell path quoting.

### 14.6. Command Runs Slowly or Causes Pauses

Check impact in help, output size, heap size, and process activity. For commands that can dump/histogram/GC, stop repeating them and evaluate impact before continuing.

### 14.7. Cannot Write Output File

Check the absolute path, write permissions of the JVM/tool user, filesystem free space, read-only mounts, and container policies. Do not pick arbitrary output directories that may expose sensitive data or be cleaned up automatically.

### 14.8. JFR or NMT Commands Do Not Work

- For JFR: verify the command is listed, help options, write permissions, and JDK support.
- For NMT: verify the command is supported and NMT was enabled from startup.
- If prerequisites are not met, document the limitation and use other telemetry sources.

## 15. Sample Runbook for jcmd

The runbook below is a sequence, not a script to run blindly. Execute each step only after inspecting the previous step's output.

~~~bash
# 1. Identify visible JVM processes
jcmd -l

# 2. Query the target process's command set
jcmd <pid> help

# 3. Look up specific commands before running
jcmd <pid> help VM.version
jcmd <pid> help VM.command_line
jcmd <pid> help VM.flags
jcmd <pid> help GC.heap_info
jcmd <pid> help Thread.print

# 4. Run necessary observation commands if supported
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print
~~~

Do not run all examples if a command is absent from help or its impact is inappropriate. For `GC.class_histogram`, `GC.heap_dump`, `GC.run`, NMT, and JFR, check command-specific help and operational conditions before executing.

### 15.1. Result Recording Template

| Field | Content to Record |
|---|---|
| Service/instance | Service and instance name |
| PID/namespace | Accurate PID in the running environment |
| JDK | Vendor, version, build |
| Command | Full executed command |
| Help verified | Yes/no, verification time |
| Impact | Per help or operational assessment |
| Timestamp | Start/end time |
| Output | File path or storage location |
| Exit/error | Exit code, stderr, attach error |
| Correlation | GC log, JFR, latency, CPU, memory |

## 16. Checklist Before Running a Diagnostic Command

- [ ] Exact PID and service instance identified.
- [ ] User and PID namespace confirmed.
- [ ] Target's JDK/vendor/version checked.
- [ ] `jcmd <pid> help` executed.
- [ ] Needed command is present in the list advertised by the target.
- [ ] `jcmd <pid> help <command>` executed.
- [ ] Syntax, options, prerequisites, and impact read.
- [ ] Diagnostic question the command must answer defined.
- [ ] Appropriate CPU, latency, heap, and disk headroom verified.
- [ ] Output path and write permissions confirmed.
- [ ] Sensitive data in output reviewed.
- [ ] Timestamp, command, exit code, and context recorded.
- [ ] Plan in place to correlate with GC log/JFR/JMX/OS metrics.
- [ ] Heavy commands not repeated merely because the first run did not show the expected result.

## 17. Pitfalls to Avoid

1. **Assuming every JVM has the same command set.** Commands depend on JDK, vendor, platform, and configuration.
2. **Assuming the `jcmd` executable's help is the process's command list.** You must query `jcmd <pid> help`.
3. **Assuming documentation from another JDK confirms a command exists.** The target runtime is the final source of confirmation.
4. **Assuming a listed command is guaranteed to succeed.** It may still require prerequisites, permissions, or resources.
5. **Assuming `jcmd -l` sees every Java process on the host.** User, namespace, container, and attach discovery can restrict results.
6. **Assuming host and container PIDs are always identical.** PID namespaces can map them differently.
7. **Assuming every command is read-only and has no impact.** Some commands can trigger GC, pauses, dumps, or heavy I/O.
8. **Assuming `GC.class_histogram` and `GC.heap_dump` cost the same as `GC.heap_info`.** They can consume significantly more resources and affect the process.
9. **Assuming `jcmd` can enable NMT retroactively.** NMT must be enabled at JVM startup.
10. **Assuming JFR commands/options are identical across all JDKs.** You must check the target's help.
11. **Assuming a single `Thread.print` proves a deadlock.** You must read lock information and potentially compare multiple snapshots.
12. **Assuming a histogram shows retained size.** A histogram is primarily per-class statistics; a heap dump is required for object graphs/retention.
13. **Assuming a heap dump never causes a pause.** GC behavior and impact depend on command/options/runtime.
14. **Assuming command line/system properties output is non-sensitive.** It may contain credentials or internal configuration.
15. **Assuming an attach failure is always a permissions error.** It can be due to disabled attach, wrong namespace, wrong PID, or runtime/platform.
16. **Assuming `jcmd` can be run from any JDK.** You should verify a tool compatible with the target JVM.
17. **Assuming diagnostic output is a conclusion in itself.** It must be correlated with timelines and other metrics.
18. **Assuming you should run as many commands as possible during an incident.** Every command requires a purpose and impact assessment.
19. **Assuming an unsupported command can be fixed by guessing a similar name.** Use the real command set or a verified alternative tool.
20. **Assuming `jcmd` replaces GC logs, JFR, and OS monitoring.** It is one tool in the diagnostic toolkit, not the sole data source.

## Conclusion

`jcmd` is a flexible diagnostic interface for a running JVM, but the command set is not fixed across all runtimes. The right workflow is to identify the exact PID, query `jcmd <pid> help`, look up `jcmd <pid> help <command>`, read syntax/prerequisites/impact, and only then execute.

Use informational commands to confirm version, command line, and flags; use heap/thread/class-loader commands according to the diagnostic question; use histograms, heap dumps, NMT, or JFR only after confirming support and operational conditions. When attach fails, check user, PID namespace, JDK mismatch, and attach policy rather than automatically escalating privileges or repeating commands.

Record PID, JDK, command, timestamp, exit status, and output location; protect sensitive data; correlate results with GC logs, JFR, JMX, and OS/container metrics. The habit of inspecting commands directly on the target JVM keeps runbooks accurate to the running runtime and reduces risk during production investigations.
