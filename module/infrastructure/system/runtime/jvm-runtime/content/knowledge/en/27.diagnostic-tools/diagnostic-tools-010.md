# Collecting a Minimum Evidence Bundle Before Changing Config or Restarting

## 1. Purpose of Evidence Collection

When a JVM experiences rising latency, abnormal GC, hung threads, growing memory, or process instability, changing flags, increasing heap, or restarting may make symptoms vanish temporarily while also erasing critical state needed to find the root cause.

Before modifying configuration or restarting, collect a small enough evidence bundle to answer:

1. Which process is having the issue, and which application and JDK version is it running?
2. When did the incident start, and which components and SLOs are affected?
3. What states are heap, non-heap, native memory, CPU, threads, and container currently in?
4. Which GC, thread, or runtime events coincide with the symptom timestamps?
5. Which artifacts should be preserved for deeper analysis?
6. What evidence was collected, by which commands, and at what times?

A minimum evidence bundle does not mean collecting every dump imaginable. It is a low-impact, timestamped dataset with enough context for others to reconstruct events. Only capture heap dumps, core dumps, or native profilers when the investigative question demands them and the environment can tolerate the impact.

## 2. Principles Before Running Diagnostic Commands

### 2.1. Record State Before Intervening

Do not change heap size, GC flags, thread pools, environment variables, deployment manifests, or resource limits before recording the current configuration. Do not restart just to "clear" state without saving valuable logs and snapshots first.

If the system poses severe user-facing risk, prioritize incident response and service restoration procedures. Whenever possible, grab a quick evidence bundle prior to recovery actions and explicitly document what could not be collected in time.

### 2.2. Start with Low-Impact Commands

Recommended order:

1. Record timestamp, incident ID, host/container, build, and PID.
2. Capture OS, process, and cgroup snapshots.
3. Capture JVM version, command line, flags, and heap info.
4. Back up existing GC logs and dashboard metrics.
5. Capture a few spaced thread dumps.
6. Record a short JFR if supported by the runtime and resources allow.
7. Only then consider histograms, heap dumps, NMT detail, or native profilers.

Even some attach/JMX commands have cost and require access permissions. Do not run multiple heavy tools simultaneously on an already overloaded process.

### 2.3. Synchronize Timestamps

Record timestamps in ISO 8601 with timezone:

~~~text
2026-12-05T14:32:10Z
2026-12-05T21:32:10+07:00
~~~

Synchronize clocks across hosts, container logs, application logs, and monitoring systems. If clocks drift, accurately correlating GC pauses against request latency or CPU throttling becomes difficult.

Record start/end timestamps and execution duration for each command. For brief incidents, a few seconds of skew can break vital correlations.

### 2.4. Protect Data and Access Rights

Thread dumps, heap dumps, JFR, and application logs can contain:
- Tokens, cookies, session IDs, or authentication headers.
- SQL, URLs, query parameters, and business payloads.
- Emails, phone numbers, or personal data.
- File paths, hostnames, and internal endpoints.
- Sensitive data retained in heap objects.

Store artifacts in restricted-access locations, follow retention policies, and do not attach them publicly. When sharing is needed, use approved internal channels and handle sensitive data per regulations.

## 3. Describing the Incident Before Collection

### 3.1. Record Measurable Symptoms

Avoid writing "JVM slow" or "memory leak" without numbers. Record affected requests/jobs, start time, frequency, p50/p95/p99 latency, throughput, error/timeout rate, queue depth, in-flight requests, CPU, throttling, memory pressure, GC pauses, and process RSS if available.

### 3.2. Build a Timeline

| Time | Event | Source |
|---|---|---|
| T0 | p99 begins rising | APM/dashboard |
| T1 | Deployment or traffic burst | Release/traffic log |
| T2 | GC pause or concurrent cycle | GC log/JFR |
| T3 | Thread count/queue depth rises | JVM/OS metrics |
| T4 | Restart or config change | Deployment/audit log |

Do not assume events occurring close together have a causal relationship. The timeline serves to identify what needs verification.

### 3.3. Record Recent Changes

Record deployments/rollbacks/feature flags, JDK updates, JVM flags, heap size, collector changes, traffic mix, batch schedules, cache warmups, dependency/database/network changes, container CPU/memory limits, node migrations, autoscaling, restart counts, and OOM events.

This information helps explain why the current baseline differs from normal runs.

## 4. Identifying the Exact Process and Runtime

### 4.1. Finding PID and JVM Process

A host may run multiple Java processes. Identify the PID via process listings and cross-check command line, container/pod, and service name. Do not reuse an old PID after a restart because the OS can reassign PIDs.

HotSpot provides:

~~~bash
jcmd -l
~~~

This command lists JVM processes to which the tool can attach. In containers, run `jcmd` in the right PID namespace or container. If attach does not see the process, check user permissions, namespaces, JDK tool availability, and whether attach is disabled.

### 4.2. Recording JDK and JVM Version

With the PID identified:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.flags -all
~~~

Record JDK vendor/build, JVM implementation, actual command line, heap/collector flags, container/NMT/JFR/logging flags, and options set via environment or launchers if not fully visible in the command line.

Do not rely solely on intended configuration files. The running process may use a different command line due to wrappers, deployment templates, or environment overrides.

### 4.3. Saving Application Metadata

Record application build/version, commit or image digest, config revision, and deployment ID from the deployment system. This is application metadata and cannot always be inferred from the JVM.

If the application exposes health/info endpoints, query only authorized endpoints and avoid exposing secrets. Save version/build with timestamps.

## 5. Operating System Snapshot on Linux

### 5.1. Recording Host and Time

~~~bash
date -Is
hostname
uname -a
uptime
free -h
vmstat 1 5
~~~

These commands record time, host/kernel, uptime, overall memory, and a short CPU/memory/swap observation sequence. `vmstat` should be read by column and sampling interval; the first line may be an average since boot depending on version.

### 5.2. Process Snapshot

~~~bash
ps -p <pid> -o pid,ppid,lstart,etime,%cpu,%mem,rss,vsz,nlwp,args
cat /proc/<pid>/status
cat /proc/<pid>/limits
~~~

RSS is resident memory, not heap used. VSZ is virtual address space, which may include reserved regions. NLWP/Threads is the OS thread count. `/proc/<pid>/limits` shows resource limits such as open files and process limits.

Do not multiply thread count by `Xss` and treat the product as exact RSS; stacks can reserve and commit differently.

### 5.3. Memory Mapping

~~~bash
cat /proc/<pid>/smaps_rollup
pmap -x <pid>
~~~

`smaps_rollup` summarizes RSS/PSS and private/shared pages. `pmap -x` inspects individual mappings. Some systems may lack `pmap` or restrict read permissions.

If RSS climbs while heap is steady, mappings and private dirty pages can suggest the source of growth. Combine with NMT, direct buffers, and native profilers to pinpoint ownership.

### 5.4. CPU and Threads at the OS Level

~~~bash
top -H -p <pid>
ps -L -p <pid> -o pid,tid,psr,stat,pcpu,comm
~~~

Used to find OS threads consuming CPU or in unusual states. Linux TIDs can be matched against native thread IDs in thread dumps after converting radix to match JVM formatting. Do not conclude from a single snapshot; sample a few times to see whether threads stay busy.

## 6. Operating System Snapshot on Windows

PowerShell can capture a process snapshot:

~~~powershell
Get-Date -Format o
Get-Process -Id <pid> | Select-Object Id, ProcessName, CPU, WorkingSet64, PrivateMemorySize64, VirtualMemorySize64, HandleCount, Threads
~~~

Get command line and executable path via CIM:

~~~powershell
Get-CimInstance Win32_Process -Filter "ProcessId = <pid>" |
    Select-Object ProcessId, ParentProcessId, ExecutablePath, CommandLine, CreationDate
~~~

Working Set is resident process pages; `PrivateMemorySize` is private committed memory per the process API; `VirtualMemorySize` is virtual address space. Thread and handle counts reflect OS resources held by the process.

Use Performance Monitor to record counters over time, such as process private bytes, working set, thread count, CPU, and system commit. Counter names may vary by locale and Windows version.

## 7. Collecting Low-Impact Heap and GC Metrics

### 7.1. Heap Snapshot via `jcmd`

~~~bash
jcmd <pid> GC.heap_info
~~~

This command provides heap information per collector/JDK. Record both timestamp and raw output.

JMX `MemoryMXBean`/`MemoryPoolMXBean` can provide used/committed/max and pool usage. Take multiple snapshots over intervals to see trends; a single number does not distinguish allocation churn from retained live set.

### 7.2. Existing GC Logs

Locate the running process's GC logs and copy the segment covering the incident window. Preserve timestamps, tags, rotation segments, and filenames. Do not extract only a single pause line when you need to understand full concurrent cycles or full GCs.

Cross-check collection cause and collector event type, heap before/after/capacity, pause duration, concurrent cycle start/end, promotion, old occupancy, evacuation failure if logged, safepoint wait, and time spent at safepoint.

If logging was not enabled, you cannot reconstruct full GC history by restarting after the incident. Document the data gap; plan to enable logging on the next run after current evidence is preserved.

### 7.3. Enabling Logging for Subsequent Runs

For JDK 9 and later:

~~~bash
-Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

For JDK 8:

~~~bash
-XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log
~~~

Syntax and tags depend on the JDK. Check log volume, rotation, disk space, and retention policy before applying.

## 8. Collecting Thread Dumps

### 8.1. Capturing a Thread Dump with `jcmd`

~~~bash
jcmd <pid> Thread.print -l
~~~

Output typically includes thread names and states, Java stack traces, held or awaited monitors, lock information when supported, native thread IDs, and runtime metadata.

A thread dump is a snapshot. It does not by itself prove deadlock or the root cause of latency.

### 8.2. Capturing Multiple Spaced Snapshots

A single dump might catch a thread during a normal transient wait. When suspecting deadlock, lock contention, or stuck threads, capture around three snapshots spaced roughly 5–10 seconds apart, if the process and load allow.

Compare threads staying on identical stacks across dumps, threads repeatedly waiting on the same monitor/ownable synchronizer, whether lock owners progress, counts of `RUNNABLE`/`BLOCKED`/`WAITING`/`TIMED_WAITING`, and whether pool workers are exhausted or queues are growing.

Do not take dumps every second on an overloaded process. Keep the count just high enough to compare and avoid adding extra I/O.

### 8.3. Spotting Deadlocks and Thread Starvation

Signs to investigate:
- Deadlock report in the dump.
- Many threads `BLOCKED` on the same lock.
- Thread pool workers all waiting on one dependency.
- `RUNNABLE` threads consuming high CPU on the same stack.
- Producers continuing to enqueue tasks while consumers make no progress.
- Thread count rising steadily after requests/deployments.

Distinguish thread deadlocks, lock contention, dependency stalls, and thread pool starvation. They look similar yet require different remedies.

### 8.4. Thread Dumps Do Not Replace JFR

Thread dumps give stack snapshots; JFR can give timelines of thread parks, monitor contention, CPU samples, allocations, and GC events depending on the recording. Use both when connecting thread state to timing and load.

## 9. Collecting Java Flight Recorder

### 9.1. When to Use JFR?

JFR is useful when you need a timeline at relatively low overhead compared to some other profilers, depending on JDK and recording configuration. It can record GC/GC phases, heap summaries/allocation samples, CPU execution samples, thread parks/monitor contention/thread lifecycles, class loading/compilation/exceptions, and socket/file I/O events if supported by configuration.

JFR does not automatically record every event at every level of detail. Check JDK version, recording settings, and event metadata.

### 9.2. Time-Bounded Recording

Example on a JDK supporting JFR via `jcmd`:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=60s filename=incident.jfr
~~~

Once finished:

~~~bash
jfr summary incident.jfr
jfr print --categories "GC,Java Application" incident.jfr
~~~

`jfr print` syntax and category filters vary by JDK. If a recording was created in memory or without a filename, use `JFR.dump` with the recording name and runtime syntax.

### 9.3. Do Not Default to Overly Heavy Profile Recordings

`profile` settings enable more events than `default` settings. Long durations, deep stack traces, or low event thresholds can increase overhead and file size.

Start with a short recording and a clear question. If detailed analysis is needed, tune settings purposefully and measure overhead in staging first.

### 9.4. Saving Recording Metadata

Record JDK vendor/version, recording name/settings/duration, start/end timestamps, PID and host/container, enabled/disabled events if custom, file size, and checksum.

Do not treat allocation samples as exact total allocations. JFR sampling suits finding prominent call paths; use dedicated counters or profilers when exact byte totals are required.

## 10. Heap Histograms and Heap Dumps: Heavier Evidence

### 10.1. Histograms Before Heap Dumps

Histograms show instance counts and shallow bytes by class. On HotSpot:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Options and semantics vary by JDK; some modes may trigger GC processing or include unreachable objects. Read runtime help before running.

Histograms can consume CPU and cause noticeable pauses on large heaps. Take them only when you need to identify which classes occupy the heap or when a full heap dump is not yet necessary.

### 10.2. Heap Dumps

Example:

~~~bash
jcmd <pid> GC.heap_dump /secure/path/incident.hprof
~~~

Heap dumps are useful for analyzing the object graph, retained size, dominator tree, and paths to GC roots. However, they can cause pauses or trigger GC work depending on command/options/JDK, create huge files, demand extra disk/I/O, and contain credentials, tokens, sessions, or user data.

Before running, check disk space, write permissions, secure storage location, latency impact, and pause tolerance. Check `GC.heap_dump` help on the target JDK to confirm options.

### 10.3. Do Not Restart Before Dumping If Heap State Is Evidence

A heap dump after a restart only describes a new process or a state after old data is gone. If heap retention/leaks are suspected, collect histograms/dumps while the process is still in the failing state, if safe and permitted.

If a dump cannot be taken, document why and preserve GC logs, heap metrics, JFR, and remaining snapshots.

## 11. Native Memory and Container Evidence

### 11.1. NMT Only Exists If Enabled at Launch

Check status and retrieve summary:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

If NMT is enabled, you can create a baseline and diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT cannot be enabled retroactively for past allocations and does not cover all third-party native library allocations. If NMT was not enabled, record the gap and consider enabling it on the next run.

### 11.2. Direct Buffers and Class Loaders

If memory growth is outside the heap:
- Collect `BufferPoolMXBean` count, `memoryUsed`, and `totalCapacity`.
- Collect Metaspace/Code Cache pool usage.
- Run `jcmd VM.classloader_stats` if class loader growth is suspected.
- Inspect thread counts and native stacks.
- Cross-check RSS/PSS/private pages and memory mappings.

Do not sum JVM pools into RSS because they measure different scopes.

### 11.3. Cgroup v2

After identifying the process's cgroup path, collect:

~~~bash
cat /proc/<pid>/cgroup
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

If the process is in a subdirectory, replace `/sys/fs/cgroup` with the actual mount path and cgroup path. Memory/CPU files reflect cgroup charges and quotas; they may include other processes, file cache, and kernel memory.

Record OOM/`oom_kill` events, CPU throttling, and `memory.current` with timestamps. If a container is OOM-killed, the JVM may not have time to log `OutOfMemoryError`.

## 12. Selecting Evidence by Symptom

| Symptom | First Evidence Set | Deeper Evidence If Needed |
|---|---|---|
| p99 rising, throughput dropping | APM, GC logs, CPU/CPU throttling, short JFR | Thread dumps, profiler |
| High process CPU | OS per-thread CPU, JFR execution samples, thread dumps | Native profiler/perf |
| Hung threads or stalled requests | 3 spaced thread dumps, lock/queue metrics | JFR monitor/park events |
| Post-GC heap growing | Heap metrics, GC logs, histogram | Heap dump, dominator tree |
| RSS growing while heap is stable | RSS/PSS, NMT, `BufferPoolMXBean`, thread count, cgroup stats | Native allocation profiler, mapping analysis |
| Full GC/OOM | GC logs, heap info, flags, cgroup memory events | Heap dump, JFR, NMT |
| Container restart/OOM-kill | Pod/container events, cgroup memory, process exit status | Kernel/runtime logs, core dump if permitted |
| Slow startup | Startup logs, JDK flags, class loading/JFR | Class load trace, filesystem/network diagnostics |

This table helps choose the right tools. Do not take a heap dump for every CPU incident, and do not treat thread dumps as sole proof of a memory leak.

## 13. Minimum Evidence Bundle in Execution Order

An initial capture bundle typically consists of:

1. Incident ID, timestamp, host/pod/container, PID, application build.
2. JDK version, JVM command line, and flags.
3. OS/process snapshot: CPU, RSS/VSZ, thread count, limits.
4. Cgroup memory/CPU counters if running in a container.
5. JVM heap info and dashboard metrics at the same timestamp.
6. Existing GC logs covering the incident window.
7. About three thread dumps if thread/lock/CPU issues are suspected.
8. Short JFR if supported and overhead is acceptable.
9. NMT summary if enabled.
10. Histogram/heap dump/native profiler only when required by the hypothesis.

Not every incident needs all ten items. Pick the minimum subset matching the symptoms and explicitly document any uncollected items.

## 14. Storing Artifacts, Checksums, and Manifests

### 14.1. File Naming Conventions

Include incident ID, host/pod, PID, and timestamp in filenames. Example:

~~~text
INC-4821-api-7d9f-pid-1842-20261205T143210Z-jvm-flags.txt
INC-4821-api-7d9f-pid-1842-20261205T143215Z-thread-01.txt
INC-4821-api-7d9f-pid-1842-20261205T143225Z-thread-02.txt
INC-4821-api-7d9f-pid-1842-20261205T143235Z-thread-03.txt
INC-4821-api-7d9f-pid-1842-20261205T143300Z-incident.jfr
~~~

Do not use generic names like `dump.txt` or `latest.log` when multiple instances exist.

### 14.2. Generating Checksums

Linux:

~~~bash
sha256sum *.txt *.log *.jfr *.hprof
~~~

Windows PowerShell:

~~~powershell
Get-FileHash -Algorithm SHA256 -Path .\*
~~~

Checksums detect whether artifacts were altered during copying. They do not prove content is accurate or complete; preserve the source, timestamps, and commands used to generate each file.

### 14.3. Evidence Manifest

Each artifact should record filename and SHA-256, PID/host/pod/container, JDK version and application build, start/end timestamps, command or dashboard query used, operator/tool performing collection, expected impact level, and notes on errors/omissions/redacted data.

## 15. Quick Capture Command Templates

### 15.1. Linux and HotSpot

The example below is an operational template; substitute PID, incident ID, and storage directory for your environment:

~~~bash
date -Is
hostname
uname -a
uptime
free -h
ps -p <pid> -o pid,ppid,lstart,etime,%cpu,%mem,rss,vsz,nlwp,args
cat /proc/<pid>/status
cat /proc/<pid>/limits
cat /proc/<pid>/cgroup
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print -l
jcmd <pid> VM.native_memory summary
~~~

The NMT command may report unavailable if not enabled at startup. Do not treat that error as proof of stable memory.

### 15.2. Windows and HotSpot

PowerShell:

~~~powershell
Get-Date -Format o
Get-ComputerInfo | Select-Object CsName, WindowsProductName, OsVersion
Get-Process -Id <pid> | Select-Object Id, ProcessName, CPU, WorkingSet64, PrivateMemorySize64, VirtualMemorySize64, HandleCount, Threads
Get-CimInstance Win32_Process -Filter "ProcessId = <pid>" |
    Select-Object ProcessId, ParentProcessId, ExecutablePath, CommandLine, CreationDate
~~~

If `jcmd` is in `PATH`:

~~~powershell
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print -l
~~~

Redirect output to timestamped files and secure the artifact directory.

## 16. Common Mistakes

| Mistake | Consequence | Better Approach |
|---|---|---|
| Restarting immediately upon slowness | Loses thread/heap/process state | Capture quick snapshots first if safe |
| Changing multiple flags before saving baseline | Loses old config and root cause | Save command line, flags, and config revision |
| Taking only one thread dump | Unknown whether threads progress | Take several spaced snapshots |
| Watching only heap used | Misses native/off-heap/container memory | Cross-check JVM with OS/cgroup |
| Taking heap dumps on every incident | Pauses, disk pressure, sensitive data leak | Dump only when hypothesis requires object graph |
| Treating NMT as total native memory | Misses third-party native libraries | Combine BufferPool, RSS, and native profilers |
| Enabling GC logging after restart and treating it as history | No pre-restart data | Keep existing logs and document gaps |
| Collecting artifacts without timestamps | Hard to align logs and metrics | Synchronize clocks and name files with incident ID |
| Sharing dumps publicly | Exposes tokens/sessions/payloads | Store and share per access policy |
| Running too many tools at once | Increases overhead and muddies the incident | Escalate from low impact to heavier tools |
| Not recording executed commands | Cannot reproduce or verify | Save manifest, outputs, and checksums |

## 17. Checklist Before Changing Configuration or Restarting

- [ ] Incident ID, timestamp, host/pod, PID, and application build recorded.
- [ ] JDK version, JVM command line, and current flags saved.
- [ ] OS/process snapshot and resource limits captured.
- [ ] Cgroup memory/CPU metrics captured if applicable.
- [ ] Heap info, GC metrics, and existing GC logs saved.
- [ ] Thread dumps captured if symptoms involve threads/locks/CPU.
- [ ] Short JFR captured if appropriate and supported by the runtime.
- [ ] Heap dump/NMT detail/native profile taken only when needed and impact assessed.
- [ ] Uncollected artifacts and reasons documented clearly.
- [ ] Manifest/checksums created and stored securely.
- [ ] Old configuration recorded prior to changes.
- [ ] After change/restart, new timestamp, revision, and health check results saved for comparison.

If all items cannot be completed within the available time, prioritize identity/configuration, OS/JVM snapshots, GC logs, and symptom-matched thread dumps. Document data gaps so analysts do not over-interpret.

## 18. Key Takeaways

Good evidence requires context, timestamps, source, and impact awareness. Before changing configurations or restarting, identify the exact process/JDK, record command lines/flags, capture OS/JVM/container metrics, preserve existing GC logs, and capture thread dumps or JFR matching the symptoms.

Heap dumps, detailed histograms, NMT detail, and native profilers provide deeper evidence yet carry pause, CPU, disk, and security costs. Use them only when the investigative question requires them and the process can tolerate the impact.

Never conclude from a single metric. Stitch together timelines across APM, GC logs, thread dumps, JFR, process metrics, and cgroup events. Save commands, timestamps, artifacts, and checksums; explicitly record gaps. Only after evidence is preserved should you apply changes or restart per incident procedure and compare post-intervention state against the baseline.
