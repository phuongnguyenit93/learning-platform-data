# Collecting Heap Dumps, Logs, and Evidence During an OOM Incident

When a JVM encounters an OutOfMemoryError (OOME) or a process is terminated by the OS/container due to memory exhaustion, the first priority is preserving enough evidence to answer three questions: which type of memory was exhausted, what drove usage up, and by what mechanism the process failed. A heap dump is useful for objects on the Java heap, but it does not fully explain every kind of OOM. GC logs show collection history; JFR helps identify allocations and runtime activity; thread dumps, Native Memory Tracking (NMT), OS metrics, and cgroup metrics fill in memory outside the Java heap.

This lesson guides preparing the JVM before an incident, collecting data while the JVM is still alive, handling abrupt process termination, and assembling sources into an investigation timeline. The focus is on preserving original data, recording timestamps/PID/JDK/flags clearly, and avoiding evidence loss from uncreated heap dumps or rotated logs.

## 1. Distinguishing JVM OOME from OS OOM Kill

### 1.1 OutOfMemoryError Does Not Have Only One Cause

`OutOfMemoryError` is a Java error thrown by the JVM when it cannot satisfy an allocation request or a related runtime limit. The message usually narrows down the region, though it must be confirmed with metrics and dumps.

| Common message | First region to investigate | Useful evidence |
|---|---|---|
| `Java heap space` | Java heap lacks room for allocation; could be large live set, leak, undersized heap, or allocation burst. | Heap dump, class histogram, GC log, JFR allocations. |
| `GC overhead limit exceeded` | JVM spends most of its time in GC while reclaiming very little heap. | GC log, heap dump, allocation/live-set trends. |
| `Metaspace` | Class metadata/native memory for class metadata grew or metaspace limit was hit. | Class loading/unloading logs, classloader stats, NMT. |
| `Compressed class space` | Space storing compressed class pointers is exhausted or hit its limit. | Classloader stats, class unloading, JVM flags. |
| `Direct buffer memory` | Direct `ByteBuffer` or native buffers were not freed in time, or direct memory limit was hit. | JFR allocations, NMT, direct-buffer metrics, heap dump for wrapper/references. |
| `unable to create native thread` | Cannot create more OS threads due to PID/thread limit, native memory, stack reservation/commit, or OS limits. | Thread dump, thread count, NMT, cgroup `pids`, OS limits. |
| `Requested array size exceeds VM limit` | Requested array exceeds the size limit supported by the JVM. | Stack trace, input size, allocation call path. |

The message does not always state the full root cause. For instance, `Java heap space` can stem from an undersized heap for a valid workload or unintentionally retained objects. Distinguish the two using retained object graphs and business requirements.

### 1.2 OOM Kill Does Not Necessarily Produce a Java Exception

The operating system or container runtime can kill a process when it exceeds memory limits. On Linux, the OOM killer typically terminates the process with `SIGKILL`; the JVM has no chance to throw `OutOfMemoryError`, run shutdown hooks, or automatically generate a heap dump.

Common signs:

- Container status reports `OOMKilled` or an equivalent termination reason.
- Process exit code is typically 137 in container environments, though actual signal/status must be verified; do not rely on this code as sole proof.
- Application logs stop abruptly without an OOME stack trace or shutdown log.
- Cgroup memory events increment, especially `oom`/`oom_kill` counters on cgroup v2.
- Kernel logs or node metrics record an OOM kill.

Heap dump on OOME does not help if the process receives SIGKILL before the JVM handles an exception. Therefore, collect memory metrics and recordings before an incident rather than relying solely on post-mortem dumps.

### 1.3 Java Heap, Native Memory, and RSS Are Different Quantities

The Java heap holds objects managed by GC. Process memory also includes:

- Metaspace and compressed class space.
- Code cache holding JIT machine code.
- Thread stacks and native thread structures.
- Direct buffers, JNI/native allocations, and native libraries.
- GC structures, compiler/runtime data, memory mappings, and shared libraries.
- File-backed/shared memory, page cache, and other components depending on OS.

`-Xmx` only caps the maximum Java heap. It is not a cap on total process RSS. A process can be OOM-killed even when heap used is below `-Xmx`, because total native/committed memory plus other processes exceeds container/host limits.

## 2. Preparing Before an Incident

### 2.1 Enable Automatic Heap Dumps on OOME

HotSpot JVMs commonly support:

```bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/log/myapp/heapdumps
```

Example command to run the application:

```bash
java \
  -Xms512m -Xmx2g \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/log/myapp/heapdumps \
  -jar app.jar
```

`HeapDumpPath` can be a specific file path or directory depending on JVM/version; verify behavior on the runtime in use. If using a directory, ensure it exists, is writable, and has sufficient space. Place dumps on a volume with proper quota/retention so heap dumps do not fill the root filesystem.

A heap dump can be close to or significantly larger than the used heap, depending on object graph and format. Capturing a dump takes time, I/O, and can cause a significant pause. Test in staging with a heap size close to production.

### 2.2 Fatal Error Log

HotSpot can write a fatal error log when the JVM encounters critical errors such as a native crash or certain fatal VM errors:

```bash
-XX:ErrorFile=/var/log/myapp/hs_err_pid%p.log
```

The file is usually named `hs_err_pid...log` and contains details on the JVM, OS, current thread, native frames, loaded libraries, and certain memory regions. This is not logged for every `OutOfMemoryError`; an ordinary Java heap OOME does not necessarily produce a fatal error log.

If the JVM crashes or native code fails, preserve both the `hs_err` file and core dump/minidump if the environment is configured to generate them. Core dumps can be very large and contain sensitive data.

### 2.3 GC Logging with Unified Logging

For modern JDKs supporting Unified Logging:

```bash
-Xlog:gc*,safepoint:file=/var/log/myapp/gc.log:time,uptime,level,tags:filecount=10,filesize=20M
```

Full illustrative command:

```bash
java \
  -Xms512m -Xmx2g \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/log/myapp/heapdumps \
  -XX:ErrorFile=/var/log/myapp/hs_err_pid%p.log \
  -Xlog:gc*,safepoint:file=/var/log/myapp/gc.log:time,uptime,level,tags:filecount=10,filesize=20M \
  -jar app.jar
```

GC logs require timestamps to align with application logs, JFR, and OS metrics. `uptime` helps inspect the in-process timeline; `time` helps correlate with system logs. Rotation prevents unbounded log growth, though enough files and duration must be retained to cover the pre-incident period.

JDK 8 uses different logging flags; do not copy `-Xlog` syntax to older runtimes without verifying. Always record the JVM version and full command line.

### 2.4 Enable Native Memory Tracking When Investigating Native Memory

NMT must be enabled at JVM startup:

```bash
-XX:NativeMemoryTracking=summary
```

Or `detail` for deeper breakdowns at higher overhead. NMT incurs memory/CPU overhead and does not record every allocation from third-party native libraries; it is one source of evidence, not a complete ledger of total RSS.

Once enabled, capture a baseline and diff with `jcmd`:

```bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary
```

At a later time:

```bash
jcmd <pid> VM.native_memory summary.diff
```

If NMT was not enabled at startup, you cannot enable it retroactively on a running process to recover historical data. Explicitly note in the incident report that NMT was unavailable.

### 2.5 Enable an Appropriate JFR Recording

JFR helps preserve runtime events before an OOM happens. Recordings can start from the command line:

```bash
-XX:StartFlightRecording=name=oom-diagnostics,settings=profile,disk=true,dumponexit=true,maxage=2h,maxsize=512m,filename=/var/log/myapp/oom-diagnostics.jfr
```

Or attach to a running JVM:

```bash
jcmd <pid> JFR.start name=oom-diagnostics settings=profile disk=true
```

Then dump the recording when anomalies appear:

```bash
jcmd <pid> JFR.dump name=oom-diagnostics filename=/var/log/myapp/oom-before-oom.jfr
```

The `profile` settings balance detail and overhead for many scenarios, though they still require evaluation on actual workloads. Recordings can contain class/method names, paths, hostnames, queries, or application data depending on events; protect files like sensitive production data.

To have recordings available before an abrupt kill, use disk/continuous recordings as supported by your JDK and verify how your runtime version flushes/rotates data. `dumponexit` only helps when the JVM has a chance to exit normally; it does not guarantee the final file is written if the process receives SIGKILL.

### 2.6 Check Disk Space, Permissions, and Retention

Before enabling automatic dumps:

- Verify the directory exists and the JVM user has write permissions.
- Reserve space for at least one heap dump plus concurrent logs/recordings.
- Confirm the volume persists after container replacement.
- Set quotas/retention so old dumps do not fill the volume.
- Protect files with least-privilege access and encryption at rest/in transit if required by policy.
- Test a controlled OOME in staging to verify the dump is actually created and opens cleanly.

If the dump path resides in a container's ephemeral writable layer, files can vanish when the container is deleted. Use persistent volumes or a tested secure upload mechanism.

## 3. Collecting While the JVM Is Alive and Showing OOM Signs

### 3.1 Identify the Exact Process

```bash
jcmd -l
ps -p <pid> -o pid,ppid,nlwp,%cpu,%mem,rss,vsz,etime,args
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> VM.version
```

Record PID, start time, command line, JDK build, collector, `-Xms/-Xmx`, container limit, and sampling timestamp. In environments with multiple JVMs, do not rely solely on process names.

### 3.2 Capture Lightweight Heap Snapshots First

```bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
```

`GC.heap_info` reports heap status per implementation. `GC.class_histogram` shows which classes have high instance counts/bytes. Histograms can have significant impact depending on JVM/options and heap state; do not run them frequently on short intervals in production.

If possible, capture two histograms spaced apart while noting workload to identify growing classes. Histograms do not show reference paths retaining objects; use a heap dump when retained graphs are needed.

### 3.3 Capture an Intentional Heap Dump

```bash
jcmd <pid> GC.heap_dump /var/log/myapp/heap-before-restart.hprof
```

An intentional heap dump can pause the JVM while writing, consume heavy I/O, and require substantial disk space. Weigh system load and the risk of worsening the incident. If the heap is already nearly exhausted, dump creation can still fail due to lack of native memory or disk space.

A heap dump contains the object graph, field values, and potentially sensitive data such as tokens, sessions, PII, or payloads. Only authorized personnel should have access.

### 3.4 Capture Thread Dumps

```bash
jcmd <pid> Thread.print -l > /var/log/myapp/threads-1.txt
```

Capture two additional snapshots 5–10 seconds apart if the JVM remains stable enough:

```bash
jcmd <pid> Thread.print -l > /var/log/myapp/threads-2.txt
jcmd <pid> Thread.print -l > /var/log/myapp/threads-3.txt
```

Compare thread states, stack traces, thread counts, lock owners, and threads waiting on allocation/GC/locks. Thread dumps do not measure heap object retention; they help understand concurrency, thread explosions, deadlocks, or blocked threads.

On Linux/Unix, `kill -3 <pid>` typically asks HotSpot to print a thread dump to stdout/stderr without terminating the process. Behavior and output destination depend on JVM/platform; verify log destination before using. Do not use `kill -9` to "take a dump": SIGKILL immediately terminates the process.

### 3.5 Capture JFR Before the Process Becomes Unresponsive

```bash
jcmd <pid> JFR.dump name=oom-diagnostics filename=/var/log/myapp/oom-snapshot.jfr
```

If no recording is running yet, one can be started early:

```bash
jcmd <pid> JFR.start name=oom-diagnostics settings=profile disk=true
```

If the process is already severely starved of memory or cannot handle attach requests, commands may hang or fail. This is why enabling recordings before incidents occur is important.

## 4. Collecting Data Outside the JVM

### 4.1 Linux Process Memory

While the process still exists:

```bash
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
pmap -x <pid>
ps -p <pid> -o pid,rss,vsz,nlwp,%mem,%cpu,etime,args
```

Useful fields in `/proc/<pid>/status` include `VmRSS`, `VmSize`, `VmPeak`, `Threads`, and related details. `smaps_rollup` helps break down RSS/PSS by mapping type on supported Linux kernels. PSS allocates shared mappings proportionally; RSS sums all resident pages including shared pages.

Note: `/proc/<pid>` disappears once the process dies. Collect periodically or use a monitoring agent to preserve history.

### 4.2 Cgroup v2

In Linux containers using cgroup v2, read files belonging to the process/container cgroup:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
```

Actual paths may sit under a child cgroup rather than root `/sys/fs/cgroup`. `memory.current` is current usage; `memory.max` is the limit; `memory.events` contains counters such as `high`, `max`, `oom`, and `oom_kill` depending on kernel/cgroup version. Save before/after values to see which counters incremented during the incident window.

On cgroup v1, file names and hierarchy differ. Use the exact cgroup path of the container/pod instead of assuming a fixed path.

### 4.3 OS Memory and Node Pressure

```bash
free -m
vmstat 1 10
cat /proc/meminfo
dmesg -T | grep -i -E 'oom|killed process|out of memory'
```

Kernel logs may be access-restricted or forwarded to journald/cloud logging. On systemd systems, check `journalctl -k` across the incident window. Also record node-level memory pressure; a process can be killed due to contention with other workloads even if its own heap barely grew.

### 4.4 Thread/PID Limits

When encountering `unable to create native thread`, collect:

- JVM thread count from `jcmd Thread.print -l` or `Threads` in `/proc/<pid>/status`.
- `pids.current`/`pids.max` in cgroup.
- `ulimit -u`, systemd `TasksMax`, and user process/thread limits.
- NMT thread category and stack reservation if NMT is enabled.
- OS memory headroom and JVM stack size (`-Xss`).

Large thread counts can exhaust PID quotas or native memory. Increasing `-Xmx` does not fix this issue and increases overall memory pressure.

### 4.5 Windows

On Windows, collect process Working Set/Private Bytes, commit charge, handle count, thread count, and memory pressure using Performance Monitor, Resource Monitor, or organization-approved administrative tools. Save process dumps if permitted by operational procedures and record tool/version/options. Do not interpret Windows Working Set as Java heap; it represents resident memory of the process.

## 5. Diagnosing by OOM Type

### 5.1 Java Heap Space

Collect:

1. Heap dump and class histogram.
2. GC logs prior to OOME.
3. JFR allocation samples.
4. `VM.flags`, `GC.heap_info`, and throughput/latency.

In MAT or equivalent tools:

- Inspect Histogram to find classes dominating instances/bytes.
- Inspect Dominator Tree and Retained Heap to find owners holding object graphs.
- Use Path to GC Roots to identify static fields, threads, caches, queues, or registries retaining objects.
- Distinguish valid live set from data retained past its lifecycle.

If the valid live set exceeds the heap budget, adjust sizing/partitioning or reduce the working set. If objects are retained improperly, fix lifecycle/references; raising `-Xmx` only delays the incident.

### 5.2 GC Overhead Limit Exceeded

This usually indicates the JVM is running GC continuously while freeing very little heap. Read the GC log sequence:

- Heap before/after each collection.
- GC frequency and pause durations.
- Old occupancy, humongous regions, and live set.
- Repeated Full GCs.
- Whether allocation rate exceeds reclamation capacity.

Heap dumps help find retained objects. JFR helps locate allocation hot spots. Do not merely disable `UseGCOverheadLimit` to hide the symptom; without headroom, the application can still OOM or be killed.

### 5.3 Metaspace and Class Loaders

Metaspace holds class metadata outside the Java heap. When class loaders live too long or new loaders are continuously created without unloading, metadata can accumulate.

Collect:

```bash
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.class_histogram
```

Combine with class loading/unloading logs and JFR class load/unload events if available. Use heap dumps to find `Class<?>`, instances, thread context class loaders, static registries, or caches holding defining class loaders.

Increasing `MaxMetaspaceSize` can provide extra headroom, though it does not fix a class loader leak. Inspect plugin lifecycles, listener deregistration, ThreadLocals, threads, and framework caches.

### 5.4 Direct Buffer Memory

Direct buffers use native memory outside the Java heap. Heap dumps may show only `DirectByteBuffer` wrappers and references to cleaners/attachments; they do not necessarily reflect all committed native bytes.

Collect:

- Direct/mapped buffer pool metrics via `BufferPoolMXBean` if exposed by the application.
- JFR allocation/GC events and heap dumps to inspect wrappers/references.
- NMT if relevant categories are present.
- RSS/PSS and cgroup memory.
- `-XX:MaxDirectMemorySize` if configured.

Check buffer lifecycles, slice/duplicate attachments, caches, pooling, and reference-retaining code. Do not call `System.gc()` periodically as a default fix; cleanup timing and behavior depend on implementation/runtime.

### 5.5 Unable to Create Native Thread

This may be a PID/thread limit, lack of native memory for stacks/structures, or OS limits. Capture thread dumps if the JVM still responds, collect `pids.current`, `pids.max`, `Threads`, `ulimit`, and the NMT thread category. Look for unbounded thread pools, thread-per-request patterns, un-shutdown executors, or schedulers creating threads endlessly.

Reducing thread counts or using bounded pools is usually more appropriate than enlarging heap. Virtual threads can reduce costs for many blocking tasks in certain workloads, though concurrency, file descriptors, downstream capacity, and native resources still must be bounded.

### 5.6 Process OOMKilled / SIGKILL

If there is no Java stack trace:

1. Check container termination reason and exit status.
2. Collect cgroup `memory.events`, `memory.current`, and `memory.max` from saved node/collector telemetry.
3. Inspect kernel OOM logs or platform events.
4. Recover GC logs, JFR disk recordings, and process memory metrics from persistent volumes/monitoring.
5. Compare max heap plus native memory against the container limit.
6. Compare kill timestamps against traffic, deployments, sidecars, and other workloads.

Do not conclude `Java heap space` without OOME evidence. A process can be killed while the heap still has room because RSS/cgroup usage exceeded the limit.

## 6. Using jcmd in Priority Order

`jcmd` is generally a useful attach tool for HotSpot. Run only commands supported by the runtime; check:

```bash
jcmd <pid> help
```

A practical collection sequence:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
jcmd <pid> Thread.print -l
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.native_memory summary
```

Not all commands exist in every JVM/vendor. `VM.native_memory` requires NMT to be enabled. Some commands can trigger safepoints/pauses or consume resources; when a JVM is severely degraded, gather cheap, high-value information first.

When a dump is needed:

```bash
jcmd <pid> GC.heap_dump /var/log/myapp/heap.hprof
jcmd <pid> JFR.dump name=oom-diagnostics filename=/var/log/myapp/incident.jfr
```

Record commands, timestamps, exit statuses, and outputs. If a command fails, preserve the exact error message; avoid hammering an unstable JVM repeatedly.

## 7. Assembling Evidence into a Timeline

### 7.1 Normalize Timestamps

Explicitly note timezones for application logs, GC logs, container events, and OS logs. Use both wall-clock timestamps and JVM uptime if available. Host/container clocks may drift or be adjusted; never merge two logs solely by line order.

### 7.2 Sample Timeline

| Time | Source | Observation | Initial interpretation |
|---|---|---|---|
| T-30 min | JFR | Allocation rate rose with request count. | Could be traffic or higher allocation/request. |
| T-20 min | GC log | Young GCs more frequent; post-GC live set began rising. | Survival/retention needs investigation. |
| T-10 min | Metrics | RSS and cgroup memory rose; heap used rose less than RSS. | Possible off-heap native memory growth. |
| T-3 min | GC log | Old occupancy high, Full GC reclaims little. | Large live set or retention. |
| T-1 min | App log | Latency, timeouts, and retries increased. | Memory pressure may be slowing the system further. |
| T0 | Container event | `OOMKilled`, process exit 137. | Likely kernel/cgroup kill rather than Java OOME. |

This table is illustrative. Real incidents require original measurements; never invent timestamps or extrapolate when logs are missing.

### 7.3 Questions When Cross-Checking

- Did allocation rate rise before or after the traffic spike?
- Did post-GC live set increase, or only pre-GC heap used?
- Did RSS rise alongside heap or diverge from heap?
- Did Metaspace, direct buffers, thread count, or code cache trend upward?
- Did cgroup memory events record `oom_kill`?
- Were there Full GCs, evacuation failures, or long GC pauses before the process died?
- Did deployments, config changes, plugin reloads, or traffic mix change?

## 8. Incident Response Workflow

### 8.1 Before an Incident

1. Configure GC log rotation and timestamps.
2. Enable `HeapDumpOnOutOfMemoryError` with a dump path having adequate space/permissions.
3. Configure a fatal error log path.
4. Run JFR recordings with controlled retention and storage.
5. Enable NMT if native memory investigation is needed and overhead is acceptable.
6. Collect heap, RSS/PSS, direct buffers, thread count, cgroup memory/PID, and GC metrics.
7. Test creating, storing, transferring, and opening heap dumps in staging.
8. Define who has access to dumps and retention periods.

### 8.2 When Memory Pressure Alerts Fire While the JVM Is Alive

1. Record timestamp, PID, container/pod ID, and deployment version.
2. Collect JVM version, flags, heap info, and process/cgroup metrics.
3. Capture JFR snapshots and current GC logs.
4. Capture class histograms and thread dumps if cost allows.
5. Capture a heap dump when disk/memory headroom suffices and object graph analysis is needed.
6. Do not restart before deciding which data to preserve, unless emergency service restoration is required.

### 8.3 When the JVM Has Already Been Killed or Crashed

1. Preserve container/pod termination details, exit code, and platform events.
2. Collect logs from persistent volumes/central logging, including GC/JFR/application logs.
3. Locate automatic heap dumps and `hs_err_pid`/core dumps if present.
4. Save cgroup/kernel/node memory metrics covering the incident window.
5. Classify whether the process died from Java OOME, fatal VM/native crash, or OS OOM kill.
6. Create read-only copies of evidence, compute checksums, and document source/timestamp.

### 8.4 After Service Restoration

1. Analyze heap dumps on a machine with sufficient RAM, never on a production JVM.
2. Use JFR to inspect allocation call paths and GC events.
3. Use NMT/OS metrics to investigate off-heap memory.
4. Identify root cause and reproduction conditions.
5. Fix retention/allocation/threads/native resources or sizing as appropriate.
6. Load-test in staging with production-like limits.
7. Verify alerts and the evidence pipeline for future incidents.

## 9. Safe and Systematic Heap Dump Analysis

### 9.1 What Does a Heap Dump Show?

A heap dump typically contains object instances, class metadata required to interpret the object graph, field references, and reachability relationships at dump time. Tools such as Eclipse MAT can display:

- Class histograms.
- Shallow heap and retained heap.
- Dominator trees.
- Paths to GC Roots.
- Leak suspects and queries over collections/maps.

A heap dump is not a snapshot of all native memory. It does not replace NMT, OS metrics, or cgroup metrics.

### 9.2 Question-Driven Analysis

1. Which classes account for the most bytes/instances?
2. Which objects have the largest retained heap?
3. Which GC roots retain those object graphs?
4. Do those owners match expected lifecycles?
5. Are the objects valid caches/queues/sessions?
6. Are class loaders or threads retaining objects?
7. Was the snapshot captured after a Full GC or while the heap held many temporary objects?

Do not look only at the largest single object. Many small objects retained inside a map/collection can produce a massive retained heap.

### 9.3 Comparing Multiple Dumps

If `heap-before.hprof` and `heap-after.hprof` exist, compare instance counts, retained heap, and dominator changes. Use the same tool/version and account for differences in workload, GC phase, and timing. A single dump does not prove an upward trend over time.

## 10. Native Memory Tracking and Its Limitations

### 10.1 What Does NMT Track?

NMT categorizes several native memory regions managed by HotSpot, such as Java heap reservation/commit, class, thread, code, GC, and internal categories. It is useful for seeing which categories grow over time.

Example:

```bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory detail
jcmd <pid> VM.native_memory summary.diff
```

Detail depends on whether `-XX:NativeMemoryTracking=summary` or `detail` was enabled at startup. You can capture a baseline before workload and diff afterward.

### 10.2 NMT Does Not Equal RSS

NMT does not track every allocation by every native library and does not necessarily match RSS. RSS is also affected by page residency, shared mappings, allocator behavior, and OS reclamation. If NMT stays flat while RSS climbs, continue inspecting native libraries, direct memory, mapped files, shared memory, and OS-level evidence.

### 10.3 Overhead and Usage

NMT incurs overhead, especially in `detail` mode. Use summary first if the goal is merely categorizing trends; enable detail only when more data is needed and cost has been evaluated. Do not expect to turn on NMT after a process is already running and obtain historical baselines.

## 11. Preserving, Naming, and Securing Evidence

### 11.1 Naming Conventions

Filenames should identify service, environment, instance, incident, and timestamp:

```text
service-env-pod-or-host-incidentId-utcTimestamp-artifact.ext
```

Example:

```text
orders-prod-pod7-INC4821-20261205T091500Z-gc.log
orders-prod-pod7-INC4821-20261205T091500Z-heap.hprof
orders-prod-pod7-INC4821-20261205T091500Z-recording.jfr
orders-prod-pod7-INC4821-20261205T091500Z-threads.txt
```

Do not put tokens, customer IDs, or personal data in filenames.

### 11.2 Evidence Manifest

Include a plain-text manifest for each incident:

```text
incident_id: INC4821
service: orders
environment: production
host_or_pod: pod7
pid: 1842
jdk: vendor/version/build
collector: G1
heap_max: 2g
container_memory_limit: 3Gi
artifact: orders-prod-pod7-INC4821-20261205T091500Z-heap.hprof
captured_at_utc: 2026-12-05T09:15:00Z
captured_by: oncall-role
sha256: <computed checksum>
```

This is a template; fill in actual values and never guess missing fields. Also record exact commands run, exit statuses, stderr, and tool versions.

### 11.3 Checksum Verification

On Linux:

```bash
sha256sum heap.hprof gc.log recording.jfr threads.txt
```

In PowerShell:

```powershell
Get-FileHash .\heap.hprof -Algorithm SHA256
```

Checksums verify files were not altered during copying/transfer; they do not prove a file is free of sensitive data.

### 11.4 Sensitive Data in Dumps

Heap dumps/JFR/thread dumps can contain:

- Access tokens, API keys, passwords, or secrets in object fields.
- Sessions, cookies, request payloads, and PII.
- SQL/queries, URLs, hostnames, file paths, and tenant names.
- Stack traces, class names, and internal architecture details.

Restrict access permissions, encrypt at rest/in transit, use approved file-transfer channels, and enforce retention/deletion policies. Never upload production dumps to public services or send them over unapproved chat/email channels.

## 12. When a Heap Dump Is Not Generated

### 12.1 Common Causes

- Dump path does not exist or the JVM lacks write permissions.
- Disk/quota full or inodes exhausted.
- Process received SIGKILL before the JVM handled OOME.
- JVM lacked sufficient native memory/OS resources to complete the dump.
- Container was deleted and its ephemeral writable layer was lost.
- Dump was too large or writing was interrupted.
- Flag was not applied to the running process or syntax was invalid for the JDK/vendor.

### 12.2 Alternative Evidence

Without a heap dump, you can still investigate using:

- Continuously saved GC logs.
- JFR disk recordings dumped/flushed before the incident.
- Class histograms captured before OOM.
- NMT baselines/diffs if enabled from startup.
- Thread dumps and process/cgroup metrics.
- Kernel OOM logs, container events, and platform metrics.
- Application metrics: request rate, queue depth, cache size, active sessions, buffer pools.

Missing heap dumps must be explicitly noted in the report. Never reconstruct an object graph from a handful of RSS or GC pause numbers.

## 13. Configuration Example and Pre-Release Verification

### 13.1 Illustrative HotSpot Flag Set

```bash
java \
  -Xms1g -Xmx2g \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/log/myapp/heapdumps \
  -XX:ErrorFile=/var/log/myapp/hs_err_pid%p.log \
  -XX:NativeMemoryTracking=summary \
  -XX:StartFlightRecording=name=oom-diagnostics,settings=profile,disk=true,dumponexit=true,maxage=2h,maxsize=512m,filename=/var/log/myapp/oom-diagnostics.jfr \
  -Xlog:gc*,safepoint:file=/var/log/myapp/gc.log:time,uptime,level,tags:filecount=10,filesize=20M \
  -jar app.jar
```

This is an illustrative configuration, not an optimal default for every service. Adjust heap to the container budget; verify paths, permissions, disk capacity, JDK support, and JFR retention. Do not set `-Xmx` right against the memory limit without accounting for native overhead.

### 13.2 Verify Effective Flags

```bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
```

Confirm the flags were actually received by the process. Configuration in a Helm chart or systemd unit does not prove the JVM actually started with those options; an entrypoint or wrapper might have overridden them.

### 13.3 Controlled OOME Testing

In staging, create a test program that retains arrays solely to fill a small heap. Verify the JVM writes the heap dump to the expected path, the file has a reasonable size, and it opens in MAT. Never run this test in production or on shared nodes without resource limits.

After testing, verify log rotation, JFR recordings, and retention. Verify container/pod replacements still preserve artifacts as designed.

## 14. Concise On-Call Runbook

### If the JVM Is Still Alive

1. Record UTC time, PID, pod/host, release version, and symptom.
2. Check `GC.heap_info`, `VM.flags`, RSS, and cgroup memory.
3. Dump current JFR and GC logs.
4. Capture class histogram and thread dump if the JVM still responds.
5. Capture a heap dump when sufficient disk/headroom exists and value outweighs impact.
6. Keep the process alive if possible for follow-up snapshots; if restarting to restore service, preserve artifacts first.

### If the Container Was OOMKilled

1. Save termination reason, exit code, pod events, and container logs before the pod is garbage-collected.
2. Pull cgroup/node memory events and kernel logs from the platform.
3. Locate GC logs, JFR, heap dumps, and NMT snapshots on persistent storage.
4. Distinguish OOM kill from Java OOME/fatal crash.
5. Document clearly which artifacts are missing and why.

### If Java Heap OOME Occurred

1. Verify stack trace and OOME type.
2. Locate the automatic heap dump; verify the file is complete.
3. Read GC logs for live set and collection history.
4. Use MAT to locate dominators/GC roots.
5. Use JFR to identify allocation sources and correlate with workload.

### If Native/Thread/Direct Memory OOM Occurred

1. Do not analyze only a heap dump.
2. Inspect NMT, RSS/PSS, cgroup memory, direct buffers, thread counts, and PID limits.
3. Check for `unable to create native thread`, direct buffer metrics, metaspace, and loaded class count.
4. Look for abnormally growing native libraries, thread pools, buffer pools, or class loaders.

## 15. Incident Report Template

```text
Incident ID:
Service / environment:
Host / pod / container:
PID / process start time:
JDK vendor / version / build:
Collector:
JVM flags (-Xms, -Xmx, NMT, JFR, heap dump):
Container memory / PID limits:

Failure classification:
- Java OOME / Native allocation failure / OS OOM kill / JVM fatal crash / Unknown
- Exact message / exit status / termination reason:

Timeline (UTC):
- First memory pressure signal:
- GC/JFR changes:
- RSS/cgroup changes:
- OOME or kill time:

Evidence captured:
- GC log:
- JFR:
- Heap dump:
- Thread dump:
- Histogram:
- NMT:
- OS/cgroup/kernel metrics:
- hs_err/core dump:

Evidence missing and reason:

Initial findings:
- Heap live set / retained objects:
- Allocation hot spots:
- Metaspace / direct memory / thread findings:
- GC behavior:
- RSS vs heap difference:

Root cause confidence:
Mitigation:
Permanent fix:
Verification plan:
Evidence location / access owner / retention:
```

Clearly distinguish observations, hypotheses, and verified conclusions. If heap dump or NMT is missing, state the limitation rather than asserting a specific leak type.

## 16. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Every OOM produces `OutOfMemoryError`. | OS/container can SIGKILL the process before the JVM throws an exception. |
| A heap dump explains every type of OOM. | Heap dumps primarily show the Java heap object graph; native memory needs NMT/OS/cgroup evidence. |
| `-Xmx` is the total memory limit of the process. | `-Xmx` only caps the Java heap; RSS includes native/runtime/stack/mappings. |
| `HeapDumpOnOutOfMemoryError` always produces a dump. | Disk, permissions, native memory, process kills, and container lifecycles can prevent dump creation. |
| `hs_err_pid` appears on every OOME. | Fatal error logs are primarily for fatal VM/native crashes, not every Java OOME. |
| `dumponexit` saves JFR even on SIGKILL. | The JVM needs a chance to exit/flush; SIGKILL can prevent finishing the recording. |
| Heap used below Xmx means the process cannot OOM. | Metaspace, direct buffers, thread stacks, native libraries, and cgroup limits can still get the process killed. |
| Histograms show who holds objects. | Histograms only count classes/bytes; heap dumps and Path to GC Roots are needed to find owners. |
| NMT equals RSS. | NMT only categorizes part of HotSpot-managed native memory; RSS is measured by the OS with a different scope. |
| Disabling GC overhead limit is a fix. | It hides a warning signal; the heap can still exhaust or the process can still be OOM-killed. |
| Raising heap always solves OOM. | Helps only if the live set is valid and the container/host has adequate memory headroom. |
| Restarting means the incident is investigated. | Restarting can wipe PID/cgroup/process evidence; preserve logs and artifacts before they disappear. |

## 17. Evidence Preservation Checklist

### Before Incident

- [ ] GC logs have timestamps and rotation.
- [ ] `HeapDumpOnOutOfMemoryError` and dump path have been staging-tested.
- [ ] Fatal error log path is configured.
- [ ] Appropriate JFR recording/retention has been tested.
- [ ] NMT is enabled if native memory tracking is needed.
- [ ] Metrics exist for heap, RSS/PSS, direct buffers, thread/PID, and cgroup memory.
- [ ] Dump volume has capacity, write permissions, and persists across container restarts.

### During Incident

- [ ] Record PID, JDK, flags, pod/host, and UTC timestamp.
- [ ] Save GC logs, JFR, heap info, and histograms.
- [ ] Capture thread dumps when needed.
- [ ] Capture a heap dump if headroom suffices and the process responds.
- [ ] Collect NMT, RSS/PSS, cgroup events, and OS/kernel logs.
- [ ] Record commands, exit statuses, and errors for each collection attempt.

### After Incident

- [ ] Classify as Java OOME, native OOM, OS OOM kill, or fatal crash.
- [ ] Verify integrity and checksums of artifacts.
- [ ] Analyze heap dump via dominator/GC roots.
- [ ] Correlate JFR allocations with GC timeline and workload.
- [ ] Analyze native memory/threads/direct buffers when heap does not explain RSS.
- [ ] Document missing evidence, confidence level, and verification plan.
- [ ] Protect sensitive data and apply retention policy.

## 18. Key Points to Remember

- Java OOME and OS/container OOM kill are two distinct failure modes; OOM kill may leave no Java stack trace or heap dump.
- Heap dumps help trace object graphs and GC roots on the Java heap, but do not fully explain metaspace, direct memory, thread stacks, or native library allocations.
- GC logs show collection history/live-set trends; JFR helps find allocation/runtime events; heap dumps identify which objects are retained.
- `-XX:+HeapDumpOnOutOfMemoryError` and `HeapDumpPath` must be tested for write permissions, capacity, and persistence.
- `-XX:ErrorFile` produces fatal error logs in fatal VM error cases; it is not a general-purpose OOME log.
- JFR disk recordings must be configured before incidents; `dumponexit` does not guarantee flushing on SIGKILL.
- NMT must be enabled at startup and reflects only HotSpot-tracked categories; it is not equivalent to RSS.
- Cgroup memory/PID events, kernel logs, process RSS/PSS, and thread counts are critical evidence when investigating container OOMs.
- Record PID, JDK/build, flags, UTC timestamps, commands, exit statuses, and checksums to build timelines and preserve artifacts.
- Heap dumps/JFR/thread dumps can contain secrets, tokens, and PII; enforce access controls, encryption, and retention.
- Without a heap dump, GC logs, JFR, histograms, NMT, and OS metrics can still narrow down causes, though evidence limitations must be clearly noted.

A reliable OOM investigation begins by classifying the failure mode, then aligning heap, GC, JFR, and OS/container metrics on a shared timeline. Configure your evidence pipeline before production incidents occur, test dump writing, and store artifacts on durable storage. During analysis, draw conclusions only within what the data actually proves: heap dumps show who retains heap objects; NMT and OS metrics help explain native/process memory; cgroup and kernel events confirm OOM kills. This approach pinpoints root causes without confusing heap exhaustion with total process memory exhaustion.

## 19. References

- [Java Launcher — `-XX` options and troubleshooting](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html) — JVM options such as heap dump, error file, and recording.
- [jcmd documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html) — diagnostic commands for running JVMs.
- [Java Flight Recorder runtime guide](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf) — recordings and event data.
- [Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html) — enabling and reading NMT.
- [Eclipse Memory Analyzer](https://eclipse.dev/mat/) — analyzing heap dumps, dominator trees, and GC roots.