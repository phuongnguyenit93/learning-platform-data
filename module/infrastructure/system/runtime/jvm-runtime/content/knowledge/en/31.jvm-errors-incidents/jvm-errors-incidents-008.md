# Distinguishing JVM-Reported OOM from Process Termination by the OOM Killer or Platform

When a Java service disappears or restarts due to memory exhaustion, you need to determine who detected the error and who terminated the process. Three very different scenarios exist:

1. **The JVM detects it cannot allocate:** The JVM throws OutOfMemoryError (OOME), such as Java heap space, Metaspace, or direct buffer memory. The application may log a stack trace, run shutdown logic if still responsive, and sometimes write a heap dump.
2. **The operating system or cgroup terminates the process:** The kernel may select the Java process as a victim of the OOM killer. The process typically receives SIGKILL, with no chance to throw a Java exception, run shutdown hooks, or write a heap dump itself.
3. **The platform or operator stops the process:** The container runtime, orchestrator, liveness probe, rollout, node shutdown, or administrative action may send SIGTERM followed by SIGKILL after a grace period. This is not necessarily a memory exhaustion incident.

Exit code 137, truncated Java logs, or container restarts are insufficient to conclude the OOM killer acted. Correlate application logs, container/pod state, cgroup memory events, kernel logs, termination reasons, and deployment timelines.

This lesson explains how to distinguish these three incident types, locate evidence sources across Linux/containers/Kubernetes and Windows, prepare the JVM to capture diagnostics, and build an investigation workflow when a Java process stops abruptly.

## 1. Three Failure Classes to Distinguish

| Scenario | Who detects or terminates? | Common signs |
|---|---|---|
| JVM OutOfMemoryError | JVM cannot complete an allocation within a limit or runtime condition | Java exception, OOME message, stack trace, possibly a heap dump |
| OS/cgroup OOM kill | Kernel or memory controller terminates the process | SIGKILL, exit code often 137, cgroup oom_kill increments, kernel log |
| Platform-initiated stop | Container runtime, orchestrator, supervisor, probe, or operator | SIGTERM/SIGKILL, termination reason/event, rollout/probe/stop timeline |

An incident can involve multiple layers at once. For instance, a nearly full heap drives up RSS, the cgroup hits memory.max, and the kernel kills the Java process before the JVM can throw OOME. Conversely, the JVM can throw OOME due to MaxDirectMemorySize even while the container still has ample RAM.

### 1.1. JVM OOM Does Not Mean the OS Is Out of RAM

The JVM enforces multiple internal limits:
- -Xmx caps the Java heap.
- -XX:MaxDirectMemorySize caps the NIO direct-buffer pool on HotSpot.
- -XX:MaxMetaspaceSize caps Metaspace if set.
- Compressed class space has its own region and limit.
- Native threads, native libraries, JNI, and other allocators have separate allocation conditions.

The JVM can report OOME when hitting an internal limit while the OS still has RAM. Conversely, the OS can kill the process when total memory accounting exceeds its limit even though the Java heap remains below -Xmx.

### 1.2. OS Kill Is Not a Java Exception

When the kernel sends SIGKILL, the JVM cannot catch that signal to:
- Throw OutOfMemoryError in Java.
- Run shutdown hooks.
- Flush logs or JFR recordings through shutdown procedures.
- Create a heap dump via HeapDumpOnOutOfMemoryError.
- Log a final Java message.

Therefore, the absence of OOME in application logs does not rule out memory pressure. Check kernel, cgroup, and orchestration platform evidence.

## 2. Identifying JVM OutOfMemoryError Types

OOME is a Java Error. The message typically identifies the allocator or limit that failed, though configuration and runtime state still must be checked.

### 2.1. Java Heap Space

Example:

~~~text
java.lang.OutOfMemoryError: Java heap space
~~~

The JVM cannot allocate objects/arrays in the Java heap. Common hypotheses:
- Max heap is too small for the valid working set.
- Objects stay alive via caches, sessions, queues, or static references.
- Allocation burst or oversized single object.
- Leak causing live set to grow over time.
- Application holds too many concurrent requests/buffers.

Evidence to collect:
- Heap used/max and post-GC occupancy.
- GC logs and allocation rate.
- Heap dump, dominator tree, and Path to GC Roots.
- Request rate, concurrency, queue depth, and cache size.

### 2.2. GC Overhead Limit Exceeded

Example:

~~~text
java.lang.OutOfMemoryError: GC overhead limit exceeded
~~~

The JVM spends most of its time in GC while reclaiming very little heap. This usually signals a live set too large for the heap or abnormal allocation/retention.

Do not merely disable GC overhead limit to mask symptoms. First examine post-GC occupancy and a heap dump. If the live set is valid, evaluate heap sizing and container headroom.

### 2.3. Metaspace and Compressed Class Space

Examples:

~~~text
java.lang.OutOfMemoryError: Metaspace
java.lang.OutOfMemoryError: Compressed class space
~~~

These are class metadata/class space issues, typically related to:
- Loading too many classes.
- Unbounded dynamic class generation.
- Class loader leaks.
- Frameworks continuously generating proxies/adapters.
- Too low MaxMetaspaceSize or CompressedClassSpaceSize limits.

Use ClassLoadingMXBean, jcmd VM.classloader_stats, NMT, and heap dumps to find live class loaders and reference paths retaining them.

### 2.4. Direct Buffer Memory

Example:

~~~text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
~~~

This message typically appears when the direct-buffer pool hits MaxDirectMemorySize or allocation cannot complete under JDK accounting.

Check:
- BufferPoolMXBean direct pool: count, totalCapacity, and memoryUsed.
- Effective MaxDirectMemorySize.
- ByteBuffer, slice/duplicate, and pool lifecycles.
- Process RSS and container memory.

Direct-buffer OOME can happen while the heap has plenty of room. MaxDirectMemorySize does not bound all native allocations.

### 2.5. Native Memory Allocation Failure

Some failures appear as:

~~~text
Native memory allocation (malloc) failed to allocate ...
~~~

Or the JVM may write a fatal error log detailing a native allocation failure. Possible causes:
- OS cannot supply native memory.
- Address space or commit limits restricted.
- Container memory pressure.
- Growing native library/JNI allocations.
- Heavy consumption by thread stacks or JVM native structures.
- Process memory limits or kernel resource limits.

This is a failure along a native allocation path. Do not assume a heap dump will explain the full issue. Combine NMT, RSS, cgroup metrics, native library diagnostics, and hs_err_pid logs if present.

### 2.6. Unable to Create Native Thread

Example:

~~~text
java.lang.OutOfMemoryError: unable to create native thread: possibly out of memory or process/resource limits reached
~~~

This message appears when the JVM cannot create another platform thread. Causes are not limited to RAM:
- Too many threads.
- Excessive native stack memory.
- Process/thread limits such as ulimit -u.
- cgroup pids.max threshold reached.
- Kernel unable to allocate task structures or memory.
- Thread leak or unbounded pool.

Check thread count, stack size (-Xss), pids controller, process limits, and thread dumps. Do not merely increase heap or MaxDirectMemorySize.

### 2.7. Not Every Memory Warning Is an OOME

A full code cache, GC pressure, allocation stalls, or high memory usage can degrade performance without producing OOME. Distinguish:
- Actual Java exceptions.
- JVM warnings.
- Native allocation failures/fatal errors.
- OS/container kills.
- Platform restarts/evictions.

Record the verbatim message, timestamp, and process identity before classifying.

## 3. How Do the OOM Killer and Cgroup Kills Work?

On Linux, the kernel manages process memory and can select a process to kill when the system or a memory cgroup cannot satisfy allocation demand within limits.

In containers, limits are typically enforced via cgroups. A Java process can be killed when the cgroup exceeds its memory limit or the kernel cannot reclaim sufficient memory within allowed boundaries.

### 3.1. Container Memory Is Not Only Java Heap

Container memory accounting can include:
- Resident Java heap pages.
- Metaspace and compressed class space.
- Code cache.
- Direct buffers.
- Platform thread stacks.
- GC/JIT/JVM native structures.
- JNI and native libraries.
- Memory-mapped pages and file cache per cgroup accounting.
- Other processes in the same cgroup.

Therefore, setting -Xmx equal to the container memory limit is risky. The JVM needs headroom for native memory, stacks, mappings, runtime overhead, and bursts.

### 3.2. Kernel OOM Killer Can Select the Java Process

When memory pressure exceeds handling capacity, the kernel can log an OOM condition and the process chosen as victim. The process is typically terminated via SIGKILL.

Indicators:
- Kernel logs recording Out of memory or Killed process.
- Cgroup memory events incrementing, especially oom_kill.
- Container runtime reporting OOMKilled.
- Java application logs ending abruptly with no shutdown message.
- Exit code typically 137 when the process receives SIGKILL.

Exit code 137 only shows the process terminated via signal 9 under shell/container conventions. It does not by itself prove the kernel OOM killer sent the signal. An operator, supervisor, or runtime can also send SIGKILL.

## 4. Distinguishing OOM Kill from Platform-Initiated Stops

Platforms can stop a process for many reasons:
- Rolling deployment or scale-down.
- Operator deleting a pod/container.
- Liveness probe failure.
- Startup probe failing to complete.
- Graceful shutdown timeout.
- Node shutdown or node maintenance.
- Pod eviction due to node pressure.
- Job completion or supervisor restart.
- Process manager restart policy.

### 4.1. SIGTERM and SIGKILL

On Linux:
- SIGTERM signals a request for the process to exit. The JVM can typically run shutdown hooks if the application has time and is not force-killed.
- SIGKILL terminates the process immediately; the JVM cannot catch or handle this signal.

Common exit codes:
- 143: shell/container convention typically representing SIGTERM (128 + 15).
- 137: typically representing SIGKILL (128 + 9).
- 0: normal exit, possibly after shutdown hooks.
- Other codes may be defined by the application, runtime, or supervisor.

These are common conventions, not absolute proof of root cause. Inspect termination reasons, event timelines, and orchestrator logs.

### 4.2. Grace Period and Force Kill

When a platform stops a container, the sequence is typically:
1. Send SIGTERM.
2. Run preStop hook if supported and configured by the platform.
3. Wait for the termination grace period.
4. Send SIGKILL if the process has not exited.

If Java logs show shutdown hooks starting without finishing, the process was likely force-killed after the grace period. That is a shutdown/lifecycle incident, not necessarily an OOM.

### 4.3. Eviction Is Not Equivalent to Container OOMKilled

Kubernetes can evict pods due to node memory pressure. Pod eviction is a kubelet decision regarding scheduling/resource pressure; it differs from a container being directly killed by the cgroup OOM killer.

Read pod status, reason, and events. Do not label every restart or exit code 137 as container OOMKilled.

## 5. Exit Codes and Termination Reasons: Reading Their Limits

| Indicator | What it may suggest | Insufficient to conclude |
|---|---|---|
| Java log contains OutOfMemoryError | JVM threw OOME | Does not prove the process was not later OS-killed |
| Exit code 137 | SIGKILL | Does not prove the OOM killer sent the signal |
| Exit code 143 | SIGTERM by common convention | Does not prove who requested the stop or why |
| Kubernetes reason OOMKilled | Runtime reported container OOM kill | Needs cgroup/node evidence to determine scope and cause |
| Pod reason Evicted | Kubelet evicted pod | Not equivalent to container OOMKilled |
| No OOME in logs | Logs may be truncated or JVM lacked time to write | Does not rule out memory pressure |
| Shutdown hooks ran | JVM had time to process shutdown | Does not itself identify who sent SIGTERM |
| hs_err_pid file | JVM hit a fatal error caught by HotSpot | Not every OOM kill creates this file |

Use multiple independent pieces of evidence aligned on the same timeline. Never deduce from a single exit code or single log line.

## 6. Investigating on Linux and Cgroup v2

On systems using cgroup v2, common files reside under /sys/fs/cgroup or the container's corresponding cgroup directory.

### 6.1. Viewing Current Memory and Limits

~~~shell
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.peak
~~~

Meaning:
- memory.current: memory currently charged to the cgroup.
- memory.max: cgroup limit; value max means no hard limit is set at that level.
- memory.peak: recorded peak usage on kernels supporting this file.

Actual paths can differ when processes run in nested cgroups or runtimes use private mount namespaces. Identify the process's cgroup before reading files.

### 6.2. Viewing Memory Events

~~~shell
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.events.local
~~~

Important counters in cgroup v2 can include:
- low: times memory dropped below the low threshold.
- high: times memory exceeded high and faced throttling/reclaim.
- max: times memory.max was hit.
- oom: times the cgroup entered an OOM state.
- oom_kill: processes terminated by the OOM killer in the cgroup.
- oom_group_kill: group OOM kills if supported by the kernel.

memory.events typically has hierarchical semantics, including descendants. memory.events.local reflects only the current cgroup. Compare pre/post incident values or use a saved baseline; counters may retain counts from prior pressure episodes.

### 6.3. Viewing Kernel Logs

Depending on permissions and distribution:

~~~shell
dmesg -T
journalctl -k --since "2026-12-05 10:00:00"
~~~

Look for OOM messages, cgroup paths, PIDs, process names, and memory statistics. In unprivileged containers, dmesg or the kernel journal may be inaccessible; in that case, obtain node-level logs from operations or platform teams.

Kernel logs are typically strong evidence for confirming the OOM killer. If you have only exit 137 without cgroup events or kernel evidence, classify the conclusion as undetermined.

## 7. Investigating on Cgroup v1

Some older systems use cgroup v1. File names and layout differ from cgroup v2.

Files commonly found in the memory controller:
- memory.usage_in_bytes
- memory.limit_in_bytes
- memory.max_usage_in_bytes
- memory.failcnt
- memory.oom_control

Example:

~~~shell
cat /sys/fs/cgroup/memory/memory.usage_in_bytes
cat /sys/fs/cgroup/memory/memory.limit_in_bytes
cat /sys/fs/cgroup/memory/memory.failcnt
cat /sys/fs/cgroup/memory/memory.oom_control
~~~

Paths depend on mount layout and container runtime. memory.failcnt rising indicates charges hitting limits, though it is not sole proof the process was killed. Read kernel logs and runtime state to confirm.

Do not apply cgroup v2 file names to v1 or vice versa. Before writing monitoring scripts, verify cgroup version and process paths.

## 8. Investigating Containers with Docker

If using Docker, inspect container state:

~~~shell
docker inspect <container>
~~~

In the output, look at:
- State.OOMKilled.
- State.ExitCode.
- State.Error.
- State.FinishedAt.
- State.StartedAt.
- RestartCount.

Retrieve logs:

~~~shell
docker logs --timestamps <container>
~~~

If the container has restarted, inspect logs from the previous run if still available under logging driver retention. The runtime may preserve State.OOMKilled even when application logs contain no OOME.

State.OOMKilled is evidence the runtime classified the container as OOM-killed. You still need memory limits, cgroup metrics, and node/kernel logs to identify what drove memory upward.

## 9. Investigating Kubernetes

Kubernetes exposes container status, pod events, and logs from the previous run.

### 9.1. Viewing Pod and Container State

~~~shell
kubectl get pod <pod> -n <namespace> -o wide
kubectl describe pod <pod> -n <namespace>
~~~

Under container status, check:
- Last State.
- Reason.
- Exit Code.
- Started/Finished time.
- Restart Count.

Reason OOMKilled indicates the container was reported as OOM-killed. Reason Error or Completed requires inspecting exit code and application behavior. Pod phase Failed does not explain cause by itself.

### 9.2. Retrieving Previous Run Logs

~~~shell
kubectl logs <pod> -n <namespace> -c <container> --previous
~~~

Use --previous when the container restarted and the runtime still retains logs from the previous instance. Logs may be incomplete if the process received SIGKILL or the logging pipeline had not flushed.

### 9.3. Viewing Events

~~~shell
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

Look for events:
- Killing.
- OOMKilled or memory-related events.
- Unhealthy and liveness probe failures.
- Evicted / node memory pressure.
- Scaling, rollouts, or deletions.

Exact event names and text can vary by Kubernetes version and runtime. Combine describe pod, node conditions, and container status.

### 9.4. Distinguishing Probe Failures from OOM

If a liveness probe fails, kubelet can restart the container. Signs:
- Unhealthy or liveness probe failed events.
- Container restart count increases.
- Termination reason may be Error or a process/runtime code.
- Cgroup oom_kill does not increment correspondingly.

Probes can fail due to JVM stop-the-world pauses, CPU starvation, or downstream timeouts. Overly strict probes can also create restart loops with no OOM at all.

### 9.5. Checking Resource Requests and Limits

Inspect the applied manifest/deployment to verify:
- memory request.
- memory limit.
- CPU request/limit.
- JVM heap sizing flags.
- Liveness/readiness/startup probes.
- terminationGracePeriodSeconds.

Memory requests affect scheduling and QoS; memory limits usually govern the cgroup limit. Do not infer actual limits solely from request values.

## 10. Investigating on Windows

Windows does not use the Linux OOM killer or cgroup v2. You must distinguish Java OOME from processes terminated by Windows or platform supervisors.

Observation sources:
- Event Viewer, especially System and Application logs.
- Resource exhaustion or commit-limit events.
- Windows Error Reporting (WER) if a crash occurred.
- Task Manager/Resource Monitor.
- Performance Monitor.
- Container runtime/orchestrator events if Java runs inside a Windows container.

Useful metrics:
- Process Private Bytes.
- Working Set.
- Virtual Bytes.
- System committed bytes and commit limit.
- Available memory.
- Thread count and handle count.

Working Set does not equal Java heap used. Private Bytes and commit accounting are not the same concept as Linux RSS either. Apply exact Windows counter semantics when cross-checking.

If a process vanishes without a Java OOME, inspect Windows event logs, service manager, job object/container limits, and supervisor logs.

## 11. Preparing the JVM to Capture Pre-Incident Evidence

Diagnosing OOM requires advance preparation. Once a process receives SIGKILL, you cannot retroactively ask the JVM for a dump.

### 11.1. Heap Dump When JVM Throws OOME

Can be configured as:

~~~shell
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/diagnostics/heap
~~~

The JVM can generate a heap dump when an OOME supported by HotSpot's mechanism occurs. Ensure:
- The path exists and is writable.
- The volume has sufficient disk space.
- Dump files are protected since they may contain sensitive data.
- A retention/cleanup policy exists.
- Operational caps prevent dumps from filling the filesystem.

Heap dumps are typically large and can worsen incidents if disks are already nearly full. HeapDumpOnOutOfMemoryError does not help when the kernel kills the process with SIGKILL before the JVM throws OOME.

### 11.2. Fatal Error Log

A path can be specified:

~~~shell
-XX:ErrorFile=/diagnostics/hs_err_pid%p.log
~~~

HotSpot can write an hs_err_pid log on fatal VM errors/native crashes. The OOM killer is not a JVM-handled fatal error, so do not expect this file to always appear after SIGKILL.

### 11.3. GC Logging

On JDK 9+:

~~~shell
-Xlog:gc*=info,safepoint=info:file=/diagnostics/gc.log:time,uptime,level,tags
~~~

GC logs help inspect heap occupancy, collection frequency, pauses, causes, and when pressure increased. For native/container incidents, this log is only part of the evidence.

### 11.4. Native Memory Tracking

Enable at JVM startup:

~~~shell
-XX:NativeMemoryTracking=summary
~~~

Then query:

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
~~~

NMT helps categorize certain HotSpot-managed native memory. It does not track all JNI or third-party native library allocations and does not equal total cgroup memory.

### 11.5. JFR Recordings

Timed recordings or continuous recordings can be enabled per operational policy. JFR helps link GC, allocations, threads, CPU, and application events along a timeline.

Do not assume a recording will always be saved intact when a process receives SIGKILL. Configure suitable dumps/retention and use external monitoring to retain evidence independent of the JVM lifecycle.

## 12. Reading a Container JVM Memory Budget

The container limit must accommodate multiple memory groups simultaneously:

~~~text
Container memory limit
    |
    +-- Java heap
    +-- Metaspace / compressed class space
    +-- Code cache
    +-- Direct buffers
    +-- Platform thread stacks
    +-- GC / JIT / JVM native structures
    +-- JNI / native libraries / FFM allocations
    +-- Mapped pages and file cache per cgroup accounting
    +-- Agents, sidecars, or other processes in the same cgroup
    +-- Headroom for bursts
~~~

Do not mechanically add all metrics because they can overlap or measure different aspects. However, ensure actual combined demand stays within the container's memory accounting limit.

### 12.1. JVM Container Awareness

Modern JDKs on Linux support container awareness to detect CPU/memory limits. Still, verify the exact runtime, vendor, build, and flags.

Check via:

~~~shell
jcmd <pid> VM.flags -all
jcmd <pid> VM.system_properties
~~~

HotSpot startup logging can report container detection details on supported builds:

~~~shell
-Xlog:os+container=info
~~~

Do not assume the JVM always sees exact limits if running an older JDK, unusual container runtime, or flags overriding ergonomics.

### 12.2. Xmx Must Leave Native Headroom

Illustrative example: an 8 GiB container limit does not mean you should set Xmx=8g. The JVM still needs Metaspace, direct buffers, code cache, thread stacks, GC/JIT structures, JNI/native libraries, and headroom.

Budget using peak measurements:
1. Heap committed/used and live set.
2. Direct/mapped buffer pools.
3. NMT categories.
4. Thread count and stack usage.
5. Peak RSS/cgroup memory.
6. Native library allocations untracked by NMT.
7. Sidecars/other processes in the same cgroup.
8. Bursts and deploy overlaps.

Choose Xmx after measuring the remaining groups. MaxRAMPercentage must also be understood in the context of container limits and native headroom; it is not an automatic guarantee that the process stays under the limit.

### 12.3. Native Threads and PID Limits

If the OOME is unable to create native thread, check both memory and process limits:
- pids.current and pids.max on cgroup v2.
- Thread count in the JVM.
- ulimit -u or systemd TasksMax.
- -Xss.
- Executor/pool sizing.
- Thread leaks.

A process can hit pids.max even while memory.current remains well below memory.max.

## 13. Building an Evidence Timeline

When a process dies, place all data sources onto a single time axis.

| Source | Question |
|---|---|
| Application log | Is there a Java OOME, shutdown hook, or final log? |
| GC log | Was the heap near max? Were there Full GCs, allocation failures, or high post-GC live set? |
| JFR | How did allocation, CPU, GC, thread, and application events change? |
| Heap dump | Which objects hold the heap? Can a retained graph be identified? |
| NMT | Which native memory category grew? |
| cgroup memory | Did memory.current/peak hit memory.max? |
| cgroup events | Did oom, oom_kill, or max counters increment? |
| Kernel log | Are there OOM killer lines with PID/process name? |
| Container runtime | OOMKilled, exit code, finish time, and restart count? |
| Orchestrator events | Probe failures, eviction, rollout, or deletion? |
| Host metrics | Available memory, swap, commit pressure, and node pressure? |

Use a unified timestamp or convert timezones explicitly. JVM logs may use uptime while platform events use wall clock. Link the exact PID/container ID and start time of the specific instance; PIDs can be reused after restarts.

## 14. Incident Triage Workflow

When a Java process stops unexpectedly:

1. **Identify the instance:** PID, container ID, pod UID, start/finish times, and restart count.
2. **Check termination state:** exit code, signal, reason, and runtime error.
3. **Look for Java OOME:** inspect application logs, exception stack traces, and heap dumps.
4. **If no OOME exists:** do not jump to conclusions; check whether logs were truncated or the process was killed before flushing.
5. **Check cgroup:** memory.current/peak/max and memory.events before/after the incident.
6. **Check kernel/node:** look for OOM killer messages, node pressure, and killed PID.
7. **Check platform:** liveness/startup probes, rollouts, scale-downs, evictions, deletions, and grace-period timeouts.
8. **Cross-check JVM memory:** heap, Metaspace, direct buffers, stacks, NMT, and native allocations.
9. **Cross-check CPU/PID:** throttling, scheduler pressure, thread count, and pids limit.
10. **Build timeline:** connect JVM, cgroup, kernel, runtime, and orchestrator.
11. **Classify with confidence level:** JVM OOME, cgroup/OS OOM kill, platform stop, or insufficient evidence.
12. **Fix root cause:** heap/live set, native memory, concurrency, resource limits, probes, or shutdown behavior.
13. **Reproduce and verify:** same workload, same limits, and same JDK; monitor peak memory and restart reasons.
14. **Archive artifacts:** logs, event snapshots, heap dumps/JFR/NMT, and applied configs per retention policy.

## 15. Quick Decision Tree

~~~mermaid
flowchart TD
    A["Java process stopped or restarted"] --> B{"Java OutOfMemoryError in logs?"}
    B -->|Yes| C["Classify OOME message"]
    C --> D["Heap / Metaspace / Direct / Native thread / Native allocation"]
    D --> E["Use heap dump, GC log, NMT, JFR, and relevant metrics"]
    B -->|No| F{"Container/runtime reports OOMKilled?"}
    F -->|Yes| G["Check cgroup events and kernel OOM logs"]
    F -->|No| H{"Termination/probe/eviction/rollout event?"}
    H -->|Yes| I["Investigate platform stop and grace period"]
    H -->|No| J["Check SIGKILL, host logs, supervisor, and log truncation"]
    G --> K["Build timeline and compute memory budget"]
    I --> K
    J --> K
    E --> K
~~~

The decision tree helps choose an investigation path, but final conclusions must still rest on timestamped evidence from the exact process instance.

## 16. Incident Examples

### 16.1. JVM Throws Java Heap Space and Writes a Heap Dump

Signs:
- Application log contains OutOfMemoryError: Java heap space.
- Process may continue running or exit depending on how the exception is handled.
- Heap dump is written to the configured path.
- GC logs show high post-GC heap occupancy.

Initial conclusion: the JVM detected a heap allocation failure. Next, analyze the heap dump for retained objects, caches, or a valid large working set. No kernel OOM killer is needed to produce this failure.

### 16.2. Container Exits 137 and Cgroup oom_kill Increments

Signs:
- Container exit code 137.
- Runtime reports OOMKilled.
- cgroup memory.events shows oom_kill incremented.
- Kernel log records the Java process being killed.
- Application log ends abruptly with no OOME or shutdown hooks.

Conclusion: evidence matches a cgroup/OS OOM kill. Analyze memory.current/peak, heap sizing, direct buffers, NMT, native libraries, and co-located processes in the cgroup to find what exceeded the limit.

### 16.3. Exit 137 with No OOM Evidence

Signs:
- Exit code 137.
- No Java OOME.
- cgroup oom_kill did not increment.
- Operator event or supervisor log records sending SIGKILL.

Conclusion: the process received SIGKILL with no evidence of the OOM killer. Investigate platform stops, grace periods, or administrative actions. Do not label it OOM solely from code 137.

### 16.4. Kubernetes Restart After Liveness Probe Failure

Signs:
- Pod events record liveness probe failed.
- Container restart count increments.
- No OOMKilled reason or new cgroup oom_kill.
- Long GC pauses or CPU starvation may coincide with the timestamp.

Conclusion: kubelet restarted the container due to the probe. GC pauses/CPU pressure may have caused the probe timeout, while the termination trigger is the health-check policy. Adjust probes after measuring startup time, pauses, and request behavior.

### 16.5. JVM Reports Unable to Create Native Thread

Signs:
- Application log contains OutOfMemoryError: unable to create native thread.
- Heap remains low.
- High thread count or pids.current near pids.max.
- Multiple unbounded thread pools may be visible.

Conclusion: this is a platform thread creation failure. Investigate thread lifecycles, pool sizing, stack size, and process/PID limits; do not treat it by default as a Java heap leak.

### 16.6. Low Java Heap Yet Cgroup Memory Hits Limit

Signs:
- Heap used is well below Xmx.
- Direct buffer pool or NMT native categories grow.
- cgroup memory.current nears memory.max.
- Container is OOMKilled.

Conclusion: total process/container memory was the actual boundary. Investigate direct buffers, Metaspace, thread stacks, JNI/native libraries, mapped pages, and sidecars; recalculate Xmx to reserve native headroom.

## 17. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Exit code 137 proves OOM killer | It usually represents SIGKILL; check cgroup/kernel/runtime evidence |
| No OOME means no memory pressure | SIGKILL can terminate the JVM before Java writes an exception |
| Heap dumps are always created on memory exhaustion | HeapDumpOnOutOfMemoryError works only when the JVM handles OOME; it does not run after SIGKILL |
| -Xmx is the total process memory limit | Heap is only one part; native memory and container accounting cover more groups |
| Container memory counts only Java heap | Cgroups can charge native memory, mapped pages, file cache, and other processes |
| OOMKilled and Evicted are the same | OOMKilled is a container OOM kill; Evicted is a kubelet eviction decision |
| Exit 143 always means a deploy | It usually represents SIGTERM; check event timelines for caller and reason |
| Shutdown hooks not running proves an OOM kill | SIGKILL, crashes, host failures, or force stops all bypass hooks |
| NMT equals total RSS | NMT tracks only certain JVM categories; native libraries and OS accounting can differ |
| Thread OOME always means insufficient heap | Can stem from pids limits, process limits, stacks, or native resources |
| Raising Xmx avoids container OOM | Raising Xmx can push total memory past the cgroup limit |
| DisableExplicitGC solves OOM killer | Explicit GC and cgroup OOM are two distinct issues |
| JFR always flushes when the JVM is killed | SIGKILL can prevent recordings from closing/dumping completely |
| Rising restart count means the application crashed | Restarts can result from probes, rollouts, evictions, or operator actions |

## 18. Key Takeaways

- Distinguish JVM OOME, OS/cgroup OOM kills, and platform-initiated stops before choosing a fix.
- OOME carries specific messages such as Java heap space, Metaspace, direct buffer memory, or unable to create native thread.
- Kernel OOM kills typically send SIGKILL; the JVM cannot catch the signal, run shutdown hooks, or create heap dumps afterward.
- Exit 137 typically represents SIGKILL but does not by itself prove the OOM killer sent it.
- Exit 143 typically represents SIGTERM; check grace periods and platform events.
- Container memory includes heap plus multiple native/OS-accounted memory groups; -Xmx must leave headroom.
- Cgroup v2: check memory.current, memory.max, memory.peak, and memory.events/oom_kill.
- Cgroup v1 uses different memory controller files; verify version before reading metrics.
- Kernel logs, Docker State.OOMKilled, and Kubernetes termination reasons are critical evidence sources.
- Kubernetes Evicted, probe failures, rollouts, and OOMKilled are distinct situations.
- HeapDumpOnOutOfMemoryError helps with JVM OOME but does not execute after SIGKILL.
- NMT, GC logs, JFR, BufferPoolMXBean, RSS, and cgroup metrics measure different scopes; cross-check them instead of adding mechanically.
- OOME unable to create native thread can stem from pids/process limits rather than just RAM.
- Build a timeline from the exact process/container instance, timestamps, and termination reason before concluding.
- Remediate based on evidence: retained heap, native memory, concurrency, container limits, probes, or shutdown lifecycles.

When a Java process disappears, look for the termination reason and evidence at both the JVM and platform levels. A Java exception shows the JVM detected an allocation failure; cgroup/kernel logs show the OS killed the process; orchestrator events show the platform requested a stop or eviction. Only by connecting these sources onto a shared timeline can you accurately distinguish JVM OOM from the OOM killer or a platform stop.

## References

- Java Virtual Machine options and troubleshooting: https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html
- HotSpot Garbage Collection Tuning Guide: https://docs.oracle.com/en/java/javase/24/gctuning/
- Native Memory Tracking: https://docs.oracle.com/en/java/javase/24/vm/native-memory-tracking.html
- Linux cgroup v2 memory controller: https://docs.kernel.org/admin-guide/cgroup-v2.html
- Linux Out Of Memory handling: https://docs.kernel.org/mm/oom.html
- Docker container inspect reference: https://docs.docker.com/reference/cli/docker/inspect/
- Kubernetes Pod lifecycle: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/
- Kubernetes resource management: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/