# Using jcmd to Inspect JVM State and Collect Diagnostics

## 1. Role of jcmd in Resource Exhaustion Investigation

`jcmd` is a JDK command-line tool used to send diagnostic commands to a running Java Virtual Machine on the same machine. It can read configuration/runtime information and capture heap summaries, thread dumps, class histograms, Native Memory Tracking (NMT), and control Java Flight Recorder (JFR) when supported by the JVM.

When a service experiences high CPU, growing heap, rising thread counts, prolonged GC, or suspected native memory pressure, `jcmd` helps gather evidence from inside the JVM. This data answers how the JVM is managing heap, classes, threads, and runtime state.

`jcmd` does not replace operating system tools. It is not a general-purpose tool for counting all file descriptors, inspecting TCP states, measuring cgroup memory charges, or determining which process the kernel OOM killer selected. A complete investigation pairs JVM data with `/proc`, cgroups, `ss`, container runtime data, and application metrics.

A practical rule: start with low-impact commands to identify the JVM and its configuration; only then capture thread dumps, NMT, or JFR; and generate class histograms/heap dumps only when a hypothesis requires deeper data and storage space has been prepared.

## 2. How Does jcmd Interact with the JVM?

`jcmd` uses HotSpot's Attach API to send diagnostic commands to the target process. Commands execute in the context of the running JVM and return output to the terminal or a redirected file.

Common prerequisites include:

- The target JVM runs on the same host/kernel context that the tool can attach to.
- The user executing `jcmd` has appropriate permissions for the target process; on Linux this typically requires the same effective user, matching namespaces, and attach access permissions.
- The target JVM's attach mechanism is enabled.
- The runtime image includes `jcmd`, or the operator runs a compatible JDK tool from an environment that can access the target process.
- JDK vendor/version and command set are compatible with the target JVM.

If the JVM was launched with `-XX:+DisableAttachMechanism`, attach commands will not work. Some hardened/container environments also restrict attach via namespaces, filesystems, ptrace policies, or process permissions. Native images and some non-HotSpot JVMs may not support the same command set.

Do not treat `jcmd` as a remote management protocol. It is primarily meant for attaching to local processes. If remote observation is needed, use JMX/JFR streaming or telemetry configured with authentication and access controls.

## 3. Finding the Right JVM Process

Run `jcmd -l` to list JVM processes visible to the tool:

```bash
jcmd -l
```

Output typically includes the PID and main class/JAR or process launch info. Then verify the PID using the OS:

```bash
ps -fp 12345
cat /proc/12345/status
```

Do not assume a container PID equals the host PID. With PID namespaces, the same process can have different PIDs on the host and inside the container. The `NSpid` field in `/proc/<host-pid>/status` can help map namespace PIDs.

In Kubernetes, if the JVM is PID 1 inside a container, you can run `jcmd -l` and `jcmd 1 ...` inside that container as the proper user. If running from the host, determine the host PID and matching attach permissions. Running `jcmd` in another container does not automatically see the JVM just because they share a Pod; containers may have separate PID namespaces or mount namespaces.

If multiple JVMs exist, do not arbitrarily use PID 0 in production. PID 0 can apply a command to all JVMs discovered by the tool, causing unintended blast radius. Select the exact PID and verify its command line before taking dumps.

## 4. Checking Version and Supported Commands

Before using a specific command, query the target JVM directly:

```bash
jcmd 12345 help
jcmd 12345 help VM.version
jcmd 12345 help GC.heap_dump
```

`help` with no arguments lists supported target commands. `help <command>` shows the syntax and options for that command in the current JVM.

Command sets vary by JDK version, vendor, collector, and build. Some commands are HotSpot-specific or require features enabled at startup. Therefore, documentation from a different JDK is insufficient to guarantee the target supports a given command/option.

Verify the tool and target:

```bash
jcmd -h
jcmd 12345 VM.version
jcmd 12345 VM.info
```

Use `jcmd` from a JDK of the same major version or a distribution compatible with the target. Do not substitute an arbitrary binary from PATH during a production incident.

## 5. Checking JVM Info and Startup Configuration

Commonly useful commands:

```bash
jcmd 12345 VM.version
jcmd 12345 VM.uptime
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 VM.flags -all
jcmd 12345 VM.system_properties
jcmd 12345 VM.info
```

Meaning:

| Command | Information |
|---|---|
| `VM.version` | JVM/runtime version |
| `VM.uptime` | How long the JVM has been running |
| `VM.command_line` | Main class/JAR and startup arguments recorded by the JVM |
| `VM.flags` | Effective VM flags currently active |
| `VM.flags -all` | Broader flag values, including state/defaults and related info depending on build |
| `VM.system_properties` | Process system properties |
| `VM.info` | General runtime/VM information |

These commands verify `-Xms`, `-Xmx`, collector, direct memory limit, NMT, GC logging, and flags that operators believe were configured. Always inspect live process values instead of relying solely on manifests/Deployment YAML.

`VM.command_line` and `VM.system_properties` may contain tokens, passwords, URLs with credentials, or sensitive data. Do not paste raw output into public tickets/chats; filter/redact before saving or sharing.

## 6. Inspecting Current Heap with GC.heap_info

`GC.heap_info` provides a JVM heap summary:

```bash
jcmd 12345 GC.heap_info
```

Output depends on the garbage collector and JDK version. It may show heap capacity/used, region, or generation details. Read output according to the active collector; do not directly compare G1 region names with generations of another collector.

A heap snapshot helps answer:

- Is heap used near `-Xmx`, or is there still ample headroom?
- Is heap committed increasing over time?
- Are old generation/old regions growing after each traffic wave?
- Are there signs of allocation pressure or a high live set?

One snapshot does not prove a leak. Collect values over time, cross-check GC logs/JFR, and compare after workload drops. Heap used before GC can be high due to temporary objects; post-GC live set is more useful for evaluating retained objects.

`GC.heap_info` does not measure total process memory. Direct buffers, metaspace, thread stacks, JNI/native allocators, and file mappings require separate tools/metrics.

## 7. Capturing a Class Histogram

`GC.class_histogram` reports object counts and total bytes per class:

```bash
jcmd 12345 GC.class_histogram
```

On supporting HotSpot builds, the `-all` option requests including objects that are no longer reachable, which the default histogram may exclude:

```bash
jcmd 12345 GC.class_histogram -all
```

Always check `jcmd <pid> help GC.class_histogram` because options and semantics vary across versions. On HotSpot, the default histogram may trigger a Full GC before counting; `-all` changes object scope and may avoid that Full GC step depending on command semantics. Both modes can require a safepoint/heap traversal and cause significant pauses or overhead, especially on large heaps. Do not run it repeatedly on short intervals in production without evaluating impact.

Reading a histogram:

- Many `byte[]`/`char[]` entries may reflect payloads, caches, or on-heap buffers.
- Many `String`/collection instances may represent metadata, cache keys, or queue backlogs.
- Many instances of a DTO may come from in-flight requests or large batches.
- Many classloader/proxy classes may suggest dynamic class generation or classloader retention.

A histogram only shows object types and counts, not who holds references. To find retention causes, you need a heap dump and dominator/reference-path analysis with an appropriate tool.

## 8. Taking a Controlled Heap Dump

`GC.heap_dump` creates a heap dump for object graph analysis:

```bash
jcmd 12345 GC.heap_dump /var/diagnostics/heap-incident.hprof
```

Some HotSpot versions support options like `-all` or `-gz`; inspect the target's `help GC.heap_dump` before use. Under common HotSpot semantics, the default heap dump may require a Full GC; `-all` dumps unreachable objects as well and alters that GC behavior. Example on a build supporting gzip:

```bash
jcmd 12345 GC.heap_dump -gz=1 /var/diagnostics/heap-incident.hprof.gz
```

A heap dump can be very large, close to the size of dumped heap objects, and can cause substantial pauses/CPU/disk I/O. The path is written by the target JVM within the filesystem/mount namespace visible to that process; a path existing on the host may not exist or be writable inside a container. Before running:

1. Confirm a heap dump is truly needed and has operational approval per internal procedures.
2. Check free disk space, volume quota, inodes, and JVM user write permissions.
3. Choose a diagnostic volume with sufficient capacity, not a small default writable layer.
4. Protect the file because dumps can contain user data, tokens, request contents, and sensitive information.
5. Define how to copy the dump to a secure analysis environment and retention/deletion afterward.
6. Do not generate multiple concurrent dumps or repeat frequently while the process is under memory pressure.

A heap dump is a Java heap snapshot; it does not replace NMT/RSS/cgroup evidence. If the process receives a kernel `SIGKILL`, the JVM has no chance to execute `GC.heap_dump` afterward. To obtain pre-incident evidence, configure heap dump on Java OOME or controlled periodic collection.

## 9. Thread Dumps with Thread.print

`Thread.print` prints the list of Java threads, their states, and stack traces:

```bash
jcmd 12345 Thread.print
```

Use `-l` to request additional information on ownable synchronizers/locks:

```bash
jcmd 12345 Thread.print -l
```

Check target help to confirm options. Thread dumps help find:

- Abnormal thread growth or unbounded pools.
- Many threads `BLOCKED` waiting on the same monitor.
- `WAITING`/`TIMED_WAITING` threads caused by queues, futures, locks, or sleeps.
- Many threads waiting on socket/JDBC/HTTP I/O.
- Deadlocks or lock contention.
- Workers holding connections/buffers for extended periods.

A single thread dump is a snapshot. To distinguish progressing threads from stuck ones, take multiple dumps spaced by an appropriate interval and compare stacks/states. If the same thread ID repeats the same stack over a long period, it may be blocking or a hot loop; cross-check OS thread CPU time and application traces.

Thread dumps can contain thread names, URLs, SQL, paths, or data in stack/local contexts depending on how the application logs or formats context. Protect output and redact before sharing.

## 10. Analyzing High CPU with Thread Dumps and JFR

When process CPU is high:

1. Use OS tools such as `top -H -p <pid>` or `pidstat -t` to locate native threads consuming CPU.
2. Take `Thread.print` to inspect Java thread stacks.
3. Map the OS TID to `nid` in the thread dump by converting decimal TID to hexadecimal if the JVM displays native IDs in hex.
4. Look for repeated stacks, hot loops, serialization, regex, GC workers, or lock contention.
5. If time-based analysis is needed, capture a JFR profile recording over a short window.

Example converting decimal TID to hex in a Linux shell:

```bash
printf '%x\n' 12345
```

Compare the hex output against `nid=0x...` in the thread dump. Mapping depends on runtime/OS; do not confuse Java thread ID with native TID.

A thread dump is not a CPU profile. A stack appearing in a dump does not tell how much CPU that thread consumed over the preceding interval. Use JFR or a profiler when CPU/allocation sampling is needed.

## 11. Native Memory Tracking

HotSpot Native Memory Tracking (NMT) categorizes part of the native memory managed by the JVM. NMT must be enabled at JVM startup, for example:

```bash
-XX:NativeMemoryTracking=summary
```

Or `detail` if deeper breakdown is needed and the overhead is acceptable. Once enabled, inspect:

```bash
jcmd 12345 VM.native_memory summary scale=MB
```

To create a baseline and later view changes:

```bash
jcmd 12345 VM.native_memory baseline
# After a workload interval or investigation phase
jcmd 12345 VM.native_memory summary.diff scale=MB
```

`baseline`, `summary`, `detail`, and `*.diff` must follow the exact syntax reported by the target in `help VM.native_memory`. If NMT was not enabled at startup, the command may report that tracking is not enabled; `jcmd` cannot recover prior allocation history.

NMT can show categories like `Thread`, `Class`, `Code`, `GC`, `Internal`, `Arena Chunk`, and other JVM regions depending on version. It does not cover all JNI/native library allocations, kernel memory, page cache, or total RSS. Compare NMT against `/proc/<pid>/smaps_rollup`, RSS, and cgroup memory to account for discrepancies.

NMT `detail` has higher overhead than `summary`; enable only the detail level needed and test under near-production load.

## 12. Using JFR to Collect Diagnostics Over Time

Java Flight Recorder captures runtime events such as CPU sampling, allocations, GC, thread parking/monitor contention, class loading, and socket/file I/O events depending on settings/JDK. JFR is useful when a single snapshot is insufficient to understand progression.

Check existing recordings:

```bash
jcmd 12345 JFR.check
```

Start a bounded profile recording:

```bash
jcmd 12345 JFR.start name=resource-incident settings=profile duration=5m filename=/var/diagnostics/resource-incident.jfr
```

If you need to dump a running recording:

```bash
jcmd 12345 JFR.dump name=resource-incident filename=/var/diagnostics/resource-incident-partial.jfr
```

Stop the recording once enough data is collected:

```bash
jcmd 12345 JFR.stop name=resource-incident
```

JFR commands/options/settings depend on JDK version. Confirm with `help JFR.start`, `help JFR.dump`, and `help JFR.stop`. `profile` generally captures more events than default continuous/low-overhead configurations; bound duration, max size/age, and store files on a suitable volume.

Recordings may contain sensitive information such as class/method names, file paths, socket endpoints, SQL, or event payloads depending on configuration. Restrict read permissions, filter data, and delete per retention policy.

## 13. Impact Levels of Diagnostic Commands

Impact depends on heap size, collector, JDK build, process load, and command type. The table below is a qualitative classification for ordering collection, not a latency guarantee:

| Group | Examples | How to Use |
|---|---|---|
| Usually lightweight | `VM.version`, `VM.uptime`, `VM.flags`, `VM.info` | Start investigation and confirm runtime/config |
| Snapshots with large output | `Thread.print`, `GC.heap_info`, `VM.native_memory summary` | Collect as needed; protect output and avoid tight repetition |
| May require safepoint/heavy traversal | `GC.class_histogram`, `GC.heap_dump` | Run only with a hypothesis; account for pauses and Full GC |
| Time-based recording | `JFR.start`, `JFR.dump`, `JFR.stop` | Bound duration/size/age and monitor recording overhead |

Even normally lightweight commands can be slow when the JVM is CPU-starved, safepoints are delayed, or the attach listener is unresponsive. Avoid running multiple heavy diagnostic commands simultaneously.

## 14. jcmd and Other JDK Tools

`jcmd` is a unified entry point for many diagnostic commands. Other tools still have roles:

| Tool | When to Use |
|---|---|
| `jcmd` | Send commands to a running JVM; collect heap/thread/NMT/JFR data |
| `jstack` | Traditional thread dump capture; some environments prefer `jcmd Thread.print` |
| `jmap` | Certain heap/histogram operations; commands and support depend on JVM version |
| `jstat` | Periodically monitor GC/class loading counters if supported by the JVM |
| `jfr` | Print/inspect/assemble JFR recording files out-of-process |
| JMX | Export runtime metrics and MBean state via secured endpoints |
| `jconsole`/Mission Control | Interactive analysis via JMX/JFR depending on environment |

Do not run multiple tools simultaneously to perform the same heavy operation, such as two concurrent heap dumps or histograms. That can increase safepoint, CPU, and disk pressure.

## 15. Diagnosis by Symptom

| Symptom | Initial jcmd Command | Evidence to Correlate |
|---|---|---|
| Steadily rising heap used | `GC.heap_info`, `GC.class_histogram` | GC logs, heap dump, allocation/retention analysis |
| Suspected heap leak | `GC.class_histogram`, then heap dump if needed | Dominator tree, reference paths, cache/queue metrics |
| High CPU | `Thread.print`, JFR profile | `top -H`, `pidstat`, CPU throttling/container metrics |
| Rising threads or cannot create threads | `Thread.print -l`, `VM.native_memory summary` | `/proc/<pid>/status`, `pids.current/max`, executor metrics |
| Rising native memory | `VM.native_memory summary.diff` if NMT enabled | RSS/PSS, `smaps_rollup`, direct buffer metrics, cgroup |
| Long GC pauses | `GC.heap_info`, JFR | GC logs, allocation rate, live set, CPU/CPU throttling |
| Rising class/metaspace | `VM.classloader_stats` if target supports it, `GC.class_histogram` | Class loading/unloading, classloader lifecycle |
| Process OOMKilled | Collect pre-incident; cannot attach post-kill | cgroup events, kernel log, container termination state |
| Rising FDs/sockets | jcmd is insufficient to classify FDs | `/proc/<pid>/fd`, `lsof`, `ss`, JMX FD gauge |

`VM.classloader_stats` is a HotSpot command available in some versions; check `help` before using. Do not treat this table as a list of commands guaranteed to exist on every JVM.

## 16. Collecting Evidence Before Process Death

When OOM or native memory exhaustion is suspected, the process may die before an operator can attach. Prepare ahead of time:

- GC logging with timestamps and rotation/retention.
- Heap dump on Java OOME if disk capacity and data sensitivity allow.
- NMT `summary` or `detail` from startup if native memory breakdown is needed.
- Continuous/low-overhead JFR recording with sensible max age/size.
- Safely recorded JVM flags/version/command line.
- Thread/heap/direct buffer/FD/pool metrics exported outside the process.
- Container memory/PID cgroup events and restart/termination reasons.

Do not rely on shutdown hooks to write diagnostics when a process may be killed with `SIGKILL`. A kernel kill gives the JVM no opportunity to run hooks. Heap dump on OOME only applies to Java OOMEs while the JVM can still execute; it does not automatically produce a dump when the kernel kills the process.

## 17. Collecting Output Safely

Command output can be long. Redirect to files named with incident/time, choosing a directory with appropriate quota and permissions:

```bash
mkdir -p /var/diagnostics
jcmd 12345 VM.info > /var/diagnostics/vm-info.txt
jcmd 12345 Thread.print -l > /var/diagnostics/threads.txt
jcmd 12345 GC.heap_info > /var/diagnostics/heap-info.txt
```

Do not write all output into a small container writable layer if that volume has a low quota. Check disk space before heap dumps/JFR recordings; large outputs can fill the disk, cause log/temp write failures, and trigger a second incident.

Restrict file permissions per least privilege. Thread dumps, system properties, heap dumps, and JFR recordings can contain sensitive data. Do not send directly to external tickets/chats without redaction and policy compliance.

## 18. Common Errors When Running jcmd

| Error/Situation | Possible Cause | How to Handle |
|---|---|---|
| PID missing from `jcmd -l` | Wrong namespace, non-JVM/HotSpot process, permissions, or attach unsupported | Verify PID/namespace, check runtime, and run in the right container/user |
| `AttachNotSupportedException` | Attach listener unavailable, target unresponsive, attach disabled, or permissions blocked | Check startup flags, user, namespace, target health, and JDK compatibility |
| `Operation not permitted` | User/capability/security policy blocks attach | Use the right user/host context and authorized operator procedure |
| `No such process` | Wrong PID or process restarted/exited | Verify new PID, container restart count, and timestamp |
| `Unknown diagnostic command` | Target JDK does not support the command | Run `jcmd <pid> help` and use commands matching the version |
| `Native memory tracking is not enabled` | NMT was not enabled at startup | Enable for the next restart; do not assume past history exists |
| Cannot write dump/recording | Missing path, permissions, read-only volume, or disk/quota full | Choose a writable path with enough space and check quotas |
| Command responds slowly | Target in safepoint/GC/CPU starvation or heavy command | Evaluate impact, wait with a limit, or abort per runbook |

If the process is severely hung, an attach command may time out or fail to complete. Do not repeatedly issue heavy commands; gather OS metrics and container evidence in parallel.

## 19. Practical Investigation Workflow

A pragmatic sequence when a service slows down or exhausts resources:

1. **Identify the target:** PID, container, namespace, user, JDK version, and incident timestamp.
2. **Verify attach:** `jcmd -l`, `VM.version`, `VM.uptime`; if it fails, record why instead of guessing randomly.
3. **Save configuration:** `VM.command_line`, `VM.flags`, `VM.info` after redacting secrets.
4. **Take low-impact snapshots:** `GC.heap_info`, `Thread.print`, and existing metrics.
5. **Select a hypothesis:** heap retention, thread leak, CPU hot loop, native memory, classloader, or I/O blocking.
6. **Collect appropriate deeper data:** NMT diff, JFR profile, class histogram, or heap dump.
7. **Cross-check OS/container:** RSS/PSS, cgroup memory, PID count, FDs/sockets, CPU throttling, and restart reasons.
8. **Anchor timestamps:** record timestamp, uptime, deploy version, traffic, and command duration for comparison.
9. **Protect artifacts:** enforce permissions, location, checksums if needed, retention, and secure transfer.
10. **Conclude from evidence:** separate JVM, process, and kernel symptoms; do not infer a leak from a single snapshot.

## 20. Example: Heap Growing Slowly While Process RSS Grows Faster

Suppose `GC.heap_info` shows heap used steady around 1.2 GiB, while RSS climbs from 1.8 GiB to 3.0 GiB under the same workload.

Investigation steps:

1. Inspect `VM.flags` to verify `-Xmx`, NMT, and direct memory configuration.
2. If NMT is enabled, capture `VM.native_memory summary` and compare with baseline/diff.
3. Check `BufferPoolMXBean` for direct/mapped buffers.
4. Check thread count and the NMT `Thread` category to spot thread stack growth.
5. Cross-check `/proc/<pid>/smaps_rollup`, RSS/PSS, and cgroup `memory.current`.
6. Check JNI/native libraries, allocators, memory mappings, and page cache.

If NMT does not increase while RSS rises, do not assume the numbers are wrong. NMT does not cover every native allocation or kernel/page cache. Use OS-level evidence or appropriate profiler/allocator instrumentation.

## 21. Example: Rising Thread Count and Low CPU

If thread count rises while CPU is low, many threads may be waiting on I/O, connection pools, monitors, or queues. Capture:

```bash
jcmd 12345 Thread.print -l > /var/diagnostics/threads-1.txt
jcmd 12345 VM.native_memory summary scale=MB
```

After an appropriate observation interval, take a second thread dump and compare thread IDs, states, and stacks. Cross-check executor active/queue, JDBC pending, HTTP pending, socket states, and `pids.current`.

If many threads wait inside `DataSource.getConnection()`, the cause may be pool saturation or long-held connection leases. If threads grow with requests and do not shrink after traffic subsides, inspect thread-per-request designs, executor lifecycles, and thread leaks.

## 22. Example: High CPU with Stable Heap

A stable heap does not rule out a CPU bottleneck. Use a short-window JFR profile and thread dumps to inspect:

- Hot methods and stack sampling.
- Allocation rate even when live heap is stable.
- GC worker CPU and pauses.
- Monitor contention or thread parking.
- Serialization/compression/regex or large data processing loops.
- CPU throttling caused by container quotas.

Correlate JFR with `top -H`, `pidstat`, container CPU throttling, and request latency. If the process is cgroup CPU throttled, threads can progress slowly even when the code has no lock contention.

## 23. Common Mistakes

- **Treating jcmd as a remote tool:** it attaches to local processes; remote inspection requires secured JMX/JFR/telemetry.
- **Running PID 0 in production:** can send commands to multiple JVMs. Specify an exact PID.
- **Using the wrong PID in a container:** host and container PID namespaces differ. Verify namespace and user.
- **Using an arbitrary JDK:** commands/options may be incompatible. Query `help` on the target.
- **Assuming every JVM supports NMT/JFR:** check vendor/version and startup flags.
- **Running heap dumps/histograms continuously:** can cause pauses, CPU, and disk pressure. Start with lightweight snapshots.
- **Assuming a heap dump explains all RSS:** dumps only reflect Java heap; native/OS needs separate data.
- **Assuming NMT equals RSS:** NMT does not cover all native/JNI/kernel allocations.
- **Treating a thread dump as a CPU profile:** stack snapshots do not measure CPU time; use JFR/OS profiling.
- **Saving output without controls:** command lines/properties/dumps can contain secrets or personal data.
- **Waiting for OOM kill before running jcmd:** once dead, the process cannot be attached to. Prepare telemetry ahead of time.
- **Skipping disk quota checks:** heap dumps/JFR can fill volumes and trigger secondary outages.
- **Inferring a leak from a single snapshot:** compare trends, workloads, and resource owners.

## 24. Operational Checklist

- Have the exact PID, container, namespace, user, and JDK version been verified?
- Does the target support the Attach API and is the attach mechanism enabled?
- Has `jcmd <pid> help` been run to verify commands/options?
- Have VM version, command line, and actual flags been safely saved?
- Are heap summaries compared over time and against GC logs?
- Are thread dumps correlated with OS threads/CPU and pool metrics?
- Was NMT enabled at startup if native memory diagnosis is needed?
- Do JFR recordings have bounded duration/max size and retention?
- Do heap dumps have sufficient disk, permissions, privacy controls, and retention?
- Is output redacted for secrets and sensitive data before sharing?
- Is there OS/container evidence for RSS, cgroup, PIDs, FDs, sockets, and CPU throttling?
- Were concurrent or overly frequent heavy commands avoided?
- Does out-of-process telemetry preserve evidence if the JVM is killed with `SIGKILL`?
- Does the conclusion distinguish Java heap, JVM native, process RSS, and cgroup accounting?

## 25. Conclusion

`jcmd` is a direct diagnostic tool for a running JVM. Commands such as `VM.version`, `VM.flags`, `GC.heap_info`, `GC.class_histogram`, `Thread.print`, `VM.native_memory`, and `JFR.*` help inspect configuration, heap, objects, threads, native memory, and runtime behavior. Use the target's `help` to confirm commands and options for the exact JDK version.

In production, start with low-impact commands, select the exact PID/user/namespace, and bound duration and data volume. Heap dumps, histograms, and NMT detail can cause pauses or overhead; dumps/recordings require disk quotas, access controls, and clear retention. `jcmd` does not measure the entire OS: combine results with RSS/PSS, cgroup events, FDs/sockets, PID limits, CPU throttling, and application pool metrics. When a process is at risk of OOM kill, prepare GC logs, NMT, JFR, and telemetry ahead of time because after `SIGKILL` there is no JVM left to attach to and collect from.
