# Thread Dump, Heap Dump, GC Log, and JFR by Symptom Type

When a Java application slows down, grows in memory, or exhausts resources, no single diagnostic artifact answers every question. Thread dumps show which threads are running, waiting, blocked, or holding monitors at capture time. Heap dumps show which objects remain reachable and why they are retained. GC logs reveal allocation pressure, collection cycles, pauses, and occupancy changes. JFR records a timeline of events such as CPU samples, allocations, lock contention, GC, safepoints, and I/O.

Choosing artifacts by symptom yields valuable evidence at an appropriate impact level. High CPU should usually start with JFR and thread dumps spaced a few seconds apart; steadily growing heap calls for GC logs combined with a heap dump; rising latency with low CPU needs thread dumps and JFR to find I/O waits, locks, or pool waits; rising native memory needs cgroup, NMT, and allocator metrics because heap dumps do not describe all native memory. Capturing also consumes CPU, disk, and can induce pauses, so duration, size, and access permissions must be bounded.

## 1. What Question Does Each Artifact Answer?

| Artifact | Primary Observation | Best Questions | Cost/Risk |
| --- | --- | --- | --- |
| Thread dump | Stack traces, thread states, monitors/locks, owners | What are threads doing or waiting on; is there deadlock or starvation? | Usually light, but large output with very high thread counts |
| Heap dump | Object graph, GC roots, retained heap | Which objects retain heap, and what reference path prevents GC? | High; can cause pauses and produce very large files |
| GC log | Allocations, GC cycles, pauses, heap occupancy | Why does GC run often, pause long, or live set grow? | Low to moderate when configured properly; generates I/O |
| JFR recording | Timeline of CPU, allocation, locks, GC, I/O, and runtime events | What happened before and during the slowdown? | Usually low when configured sensibly, though non-zero |
| NMT snapshot | JVM-tracked native memory categories | In which category is JVM native memory growing? | Has overhead; does not cover all native allocators |
| OS/cgroup snapshot | RSS, FDs, sockets, memory/CPU pressure | Is the process/container exhausting OS resources? | Usually low, depending on tool and frequency |

Do not start every incident with a heap dump. Heap dumps are very useful for suspected object retention or heap leaks, but they do not well explain CPU saturation, lock contention, or socket waits. Conversely, thread dumps do not show which object graph retains gigabytes of heap.

## 2. Selecting Artifacts by Symptom

The table below suggests an investigation order. Multiple artifacts may be needed if an incident involves multiple resources, but define the question before each capture.

| Symptom | Prioritized Artifacts | Evidence to Look For |
| --- | --- | --- |
| Sustained high CPU | JFR, 2–3 thread dumps | Hot methods, execution samples, repeated RUNNABLE threads |
| Low CPU with high latency | Thread dumps, JFR | Socket/DB wait, monitor contention, parks, executor/pool wait |
| Abnormal thread count growth | Thread dumps, JFR, OS process metrics | Thread creation, thread leaks, blocked workers, native thread limits |
| Deadlock or hung requests | Repeated thread dumps, Thread.print -l | Monitor owners/waiters, lock cycles, non-progressing stacks |
| Heap used grows after each GC | GC log, JFR allocation, heap dump | Post-GC live set, dominators, retained heap, GC roots |
| Heap OOM | GC log, heap dump if time/disk remain | Allocation pressure, retained objects, object graph |
| Long GC pauses | GC log, JFR | Pause phases, evacuation/compaction, safepoints, allocation bursts |
| Growing direct/native memory | JFR if helpful, NMT, BufferPoolMXBean, cgroup | Native categories, direct buffers, RSS, and cgroup charge |
| Growing FDs/sockets | OS FD/socket snapshot, JFR I/O, thread dump | CLOSE_WAIT, socket churn, blocking read/write, handle leaks |
| Executor queue growth/rejections | Thread dump, JFR, executor metrics | Blocked workers, task duration, queue wait, and rejections |
| Slow startup | JFR, GC log, short thread dumps | Class loading, JIT, initialization, DNS/connect, and locks |

## 3. Before Capturing: Identify Process and Context

Before running tools, record:
- Service, Pod/container, node, and exact process ID in the PID namespace.
- Active JDK vendor/version and JVM flags.
- UTC timestamp, uptime, and when symptoms started.
- CPU usage/quota, throttling, heap, RSS, and cgroup memory.
- Thread count, FD count, and socket states.
- Executor queues, connection pool active/pending, and downstream latency.
- Traffic rate, error ratio, request p95/p99, and most recent deploy/config change.

### 3.1. Run Tools in the Right Place with Proper Permissions

Tools like jcmd, jstack, and jmap need visibility into the target JVM process. Inside containers:
- Run inside the target container or PID namespace.
- Use a user with appropriate attach permissions, usually the same effective user as the JVM.
- Use JDK tools compatible with the running JVM.
- Check whether the image includes diagnostic tools or only a minimal JRE/runtime.
- Do not take a host PID and mistakenly apply it inside a container namespace.

List JVMs visible to jcmd:

~~~bash
jcmd -l
~~~

Verify process version/flags:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.flags
~~~

If attach does not work, check user, namespace, mounts, permissions, JVM attach support, and runtime restrictions. Do not automatically restart the process just because jcmd cannot attach; preserve OS/cgroup metrics and pick an appropriate collection method.

### 3.2. Check Disk and Access Permissions

Heap dumps and JFR recordings can contain sensitive data or create large files. Before writing:
- Check filesystem free space and quota.
- Choose a volume with enough space; do not assume /tmp is large enough.
- Set restrictive file permissions.
- Use filenames containing service, timestamp, and incident ID, without PII.
- Define storage location, authorized readers, and deletion deadline.
- Do not upload dumps to external services without security approval.

### 3.3. Record Consistent Timestamps

Record UTC timestamps for all captures and keep clocks synchronized across host, container, collector, and backend. JFR/GC logs may use relative uptime; maintain a mapping between wall clock and JVM uptime to correlate with metrics, logs, and traces.

## 4. Thread Dump: Capturing Thread State

A thread dump is a snapshot of stack traces and thread states at a point in time. It is useful for finding:
- Threads consuming CPU.
- Threads blocked on monitors.
- Threads waiting on locks or conditions.
- Threads waiting on sockets, databases, or executors.
- Deadlocks.
- Pool starvation.
- Multiple threads stuck at the same call site.

### 4.1. Collecting with jcmd

Common command on HotSpot/OpenJDK:

~~~bash
jcmd <pid> Thread.print -l
~~~

Depending on the JDK, output may include stack traces, thread states, monitors/ownable synchronizers, and lock information. Check target help if additional options are needed:

~~~bash
jcmd <pid> help Thread.print
~~~

jstack can also be used:

~~~bash
jstack -l <pid>
~~~

jcmd is usually the convenient choice for diagnosing a running JVM. jstack remains useful where the environment provides that tool.

### 4.2. SIGQUIT on Linux

On HotSpot, sending SIGQUIT (typically via kill -3) requests the JVM to write a thread dump to standard output/error or logs depending on runtime configuration:

~~~bash
kill -3 <pid>
~~~

This is not SIGKILL and is not meant to terminate the process. However, you must know where output goes in the container/logging setup so the dump is not lost. Never use kill -9 to try to obtain a thread dump; SIGKILL terminates the process without letting the JVM handle the request.

### 4.3. Capture Multiple Dumps to See Progress

A single thread dump provides only one snapshot. Capturing 2–3 times spaced roughly 5–10 seconds apart helps distinguish:
- Threads making progress across stack frames.
- Threads repeating the same stack that may be stuck.
- Multiple workers blocked at the same dependency.
- A lock owner holding a monitor for a long duration.
- A CPU hot loop repeating the same call path.

This interval is a guideline, not a rigid rule. For very fast incidents or systems with many threads, adjust timing and output size.

### 4.4. Reading Thread States Properly

| State | General Meaning | What to Check |
| --- | --- | --- |
| RUNNABLE | Thread may be running or ready to run; could be in native code | Repeated stacks, CPU samples, native/socket calls |
| BLOCKED | Waiting on a monitor lock | Lock owner, lock hold duration, synchronized regions |
| WAITING | Waiting indefinitely for a condition | Futures, conditions, join, park, and wakeup signals |
| TIMED_WAITING | Waiting with a timeout | Sleeps, timed waits, socket/client timeouts |
| NEW/TERMINATED | Not yet started or already finished | Lifecycle and thread churn |

RUNNABLE does not guarantee CPU consumption. A thread may be in native I/O or a runtime call. Use JFR CPU samples, OS thread CPU, and stacks to determine the actual CPU consumer.

### 4.5. Finding Deadlocks

In a dump, look for:
- Threads BLOCKED waiting on a monitor.
- Another thread holding that monitor.
- A lock owner/waiter chain forming a cycle.
- A Java-level deadlock notice at the end of the dump if detected by the JVM.

Thread.print -l helps display more detailed lock info in many cases. However, not every business deadlock or wait cycle across external resources is detected by the JVM as a Java monitor deadlock.

### 4.6. Finding Thread Starvation

Signs:
- Many workers waiting on the same pool, lock, or downstream service.
- Executor active workers at max, queue age rising.
- Short tasks have no available worker even when CPU is not high.
- A few threads hold locks while many others are BLOCKED.
- Repeated thread dumps show no progress.

Combine dumps with executor queues, connection pool pending counts, and traces. Thread dumps show where workers are; metrics show waiter counts and wait times.

### 4.7. Virtual Threads

Applications using virtual threads can have a very large logical thread count. Virtual thread display and dump commands vary by JDK. Some JDKs provide dedicated commands to dump virtual threads to a file; check jcmd help for the exact version instead of assuming Thread.print always lists every virtual thread.

When investigating virtual-thread workloads, distinguish:
- Virtual threads runnable/parked.
- Carrier platform threads.
- Operations blocking in native/monitors.
- Pinning or contention preventing carriers from being released as expected.

Combine JFR events, version-appropriate thread dumps, and executor/connection pool metrics.

## 5. Heap Dump: Finding Objects Retaining Memory

A heap dump is a snapshot of the object graph at capture time. It helps answer:
- Which classes occupy the most heap?
- Which objects retain many other objects?
- Why are objects not garbage collected?
- Which caches, ThreadLocals, or listeners hold references?
- Is there a classloader leak?
- Is heap growth caused by retained data or allocation churn?

### 5.1. Collecting with jcmd

Common command:

~~~bash
jcmd <pid> GC.heap_dump /secure-dumps/service-heap-2026-12-05.hprof
~~~

Depending on the JDK, the command may support options such as all, gzip, or overwrite. Check runtime help:

~~~bash
jcmd <pid> help GC.heap_dump
~~~

Heap dumps have high impact. On HotSpot, GC.heap_dump typically forces a Full GC unless -all is used; -all includes unreachable objects and changes collection behavior. A Full GC can cause major pauses, alter heap state, and affect latency. Read help for the exact JDK to confirm options, syntax, and impact before capturing.

Example requesting a dump that includes unreachable objects:

~~~bash
jcmd <pid> GC.heap_dump -all /secure-dumps/service-heap-all.hprof
~~~

Use -all only when the investigation question requires unreachable objects; the dump is larger and analysis differs from a live-object dump.

### 5.2. Heap Dumps Require Substantial Disk Space

Dump files can be very large, often on the order of the used heap or larger depending on contents and format. Ensure the filesystem has enough space and do not place files on nearly full volumes. If container memory/disk is near its limit, dumping can make matters worse.

### 5.3. Heap Dumps Contain Sensitive Data

The object graph can contain:
- Access tokens, sessions, and credentials.
- Request/response bodies.
- Emails, phone numbers, or user info.
- SQL parameters and cache data.
- Private keys or business data.

Restrict read permissions, encrypt at rest/in transit, do not attach to public tickets, and delete per retention policy. A heap dump is not a harmless artifact.

### 5.4. Analyzing Dominator Trees and Retained Heap

Key concepts:
- Shallow size: the size of the object itself.
- Retained heap: the amount of memory that could be freed if that object/dominator became unreachable.
- Dominator: an object lying on every path from GC roots to another object under the dominator relationship.
- GC roots: starting points keeping objects alive, such as static references, live threads, JNI references, and certain runtime roots.

The dominator tree helps locate objects holding large amounts of memory indirectly. An object with a small shallow size can still retain hundreds of MB if it points to a large collection.

### 5.5. Finding Reference Paths to GC Roots

When inspecting a suspicious object:
1. Select classes or instances with large retained heap.
2. View the dominator tree.
3. Open paths to GC roots.
4. Identify the logical owner: cache, static field, ThreadLocal, listener, queue, session, or request context.
5. Check lifecycle and eviction/cleanup.
6. Compare with another heap dump if needed to confirm growth over time.

Do not conclude a leak simply because a collection is large. A cache may be holding valid data; inspect growth, eviction policy, capacity, and business ownership.

### 5.6. Leak or Allocation Churn?

A heap dump is a snapshot, so a single dump cannot always distinguish a leak from allocation churn:
- Leak: objects no longer valuable remain reachable; retained heap grows over time.
- Churn: objects are created rapidly and collected; allocation rate is high while post-GC live set remains stable.
- Valid cache growth: retained set grows up to capacity and then plateaus.
- Request backlog: valid objects are held because queues/downstreams are slow.

Combine heap dumps with GC logs and JFR allocation events to distinguish them.

## 6. GC Log: Reading Allocation and Collection Rhythm

GC logs show what the collector is doing, how long it takes, and how the heap changes. They are a primary source when latency increases alongside GC pauses or heap pressure.

### 6.1. Enabling Unified Logging on JDK 9+

Example logging configuration with rotation:

~~~text
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Syntax and tags may vary by JDK build; verify with documentation/runtime help for the exact version. Use rotation to prevent logs from filling disk.

GC logging must be enabled before the incident to record collection history. If the JVM did not have logging enabled and lacks equivalent telemetry, prior GC cycles cannot be fully reconstructed simply by turning logging on afterward.

### 6.2. JDK 8

Commonly seen flags:

~~~text
-XX:+PrintGCDetails
-XX:+PrintGCDateStamps
-Xloggc:/var/log/app/gc.log
-XX:+UseGCLogFileRotation
-XX:NumberOfGCLogFiles=5
-XX:GCLogFileSize=20M
~~~

JDK 8 vendors/updates have differences; test actual options before deployment.

### 6.3. What Information to Read

- GC type and cause.
- Heap before/after collection.
- Young/old generation occupancy.
- Pause duration.
- Concurrent phase duration.
- Allocation failures.
- Promotion/evacuation behavior.
- Full GC frequency.
- Safepoint time.
- Humongous allocations or evacuation failures if the collector has those concepts.

Phase names and exact semantics depend on the collector. Do not apply G1 reading rules to ZGC, Shenandoah, or Parallel GC without understanding their semantics.

### 6.4. GC Utilization, Saturation, and Errors

| Dimension | Signs |
| --- | --- |
| Utilization | Heap used/committed/max, old-gen occupancy |
| Saturation | High allocation rate, back-to-back GC, rising pauses, prolonged concurrent cycles |
| Errors | OOME, evacuation failure, allocation failure, GC overhead limit |

### 6.5. Post-GC Live Set Matters More Than a Single Heap-Used Point

Heap used can rise during an allocation cycle and fall after GC. If post-GC occupancy climbs steadily across multiple cycles under similar load, investigate retained data or cache growth.

Do not use a single heap-used threshold to declare a leak. Compare under the same workload, same collector, and same warm-up phase.

### 6.6. Long Pauses and Safepoints

GC pauses are not the only source of stop-the-world pauses. Safepoints can occur for many JVM operations. GC/safepoint logs and JFR help distinguish:
- Time to enter a safepoint.
- Time spent inside a safepoint.
- GC work.
- Threads slow to reach a safepoint.

If a pause is long while GC work is short, investigate safepoint entry/coordination and thread behavior.

## 7. JFR: Timeline Connecting CPU, Allocation, Locks, and I/O

Java Flight Recorder (JFR) records timestamped events inside the JVM. It is especially helpful when you need to know what occurred during a window with a latency spike or resource pressure.

### 7.1. Starting a Time-Bounded Recording

Example 60-second profile recording:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=60s filename=/secure-dumps/incident.jfr
~~~

Setting names, event sets, and options depend on the JDK. Profile typically records more events than default and can add overhead; pick a short duration, start with suitable settings, and increase detail if needed.

Stop or dump a recording by name:

~~~bash
jcmd <pid> JFR.stop name=incident
~~~

If a recording is still running and a snapshot is needed:

~~~bash
jcmd <pid> JFR.dump name=incident filename=/secure-dumps/incident-partial.jfr
~~~

Check help on the runtime:

~~~bash
jcmd <pid> help JFR.start
jcmd <pid> help JFR.dump
~~~

### 7.2. Useful Event Groups

Depending on JDK and recording settings, JFR can provide:
- CPU execution samples and thread scheduling.
- Method profiling.
- Object allocation samples and allocations outside TLAB.
- Garbage collection and heap summaries.
- Safepoints and runtime events.
- Java monitor enter/wait and thread park.
- Thread start/end.
- Socket read/write.
- File read/write.
- Exception events.
- Class loading and compilation.

Not every event is enabled in every template. Check event configurations and thresholds before concluding no events occurred.

### 7.3. CPU Profiling

JFR execution samples help identify CPU-consuming call paths. Check:
- Top methods by sample count.
- Call trees and stack traces.
- CPU hot paths by thread.
- Allocations along hot paths.
- Whether multiple threads are executing the same code section.

Execution sampling is statistical sampling, not an instruction-by-instruction trace. A method not appearing in samples does not prove it did not run.

### 7.4. Allocation Profiling

Allocation events help find where objects are created:
- Which classes are heavily allocated.
- Which call sites generate allocations.
- When the allocation rate spiked.
- Whether large objects or allocations outside TLAB stand out.

JFR allocation is typically sampled or event-driven per configuration, not necessarily recording every single allocation. Use it to find hotspots; use heap dumps to find live objects and paths to GC roots.

### 7.5. Lock Contention and Thread Park

JFR can record monitor contention, thread park, and wait events depending on settings. Cross-check:
- Which thread is waiting.
- Lock owner or related stack.
- Duration and frequency.
- Whether it coincides with request latency spikes.
- Whether it is true contention or valid waiting on a queue/semaphore.

### 7.6. Socket and File I/O

JFR can record socket/file read-write events with duration and bytes depending on JDK/settings. Use it to identify:
- A dependency with high I/O latency.
- Prolonged file reads/writes.
- Frequent connects or socket churn.
- Threads waiting on I/O for long durations.

JFR does not replace packet captures, network metrics, or OS socket inspection. Events may be subject to thresholds/filters, so check configuration.

### 7.7. Reading Recordings

Files can be inspected using Java Mission Control (JMC) or the JFR CLI tool included with the JDK:

~~~bash
jfr summary /secure-dumps/incident.jfr
jfr print --events jdk.ExecutionSample,jdk.GarbageCollection /secure-dumps/incident.jfr
~~~

Event names and syntax can vary by JDK; check jfr help and the recording's event list. JMC supports interactive timelines, flame graphs/call trees, and event details more conveniently for interactive analysis.

## 8. Investigation Workflows by Symptom

### 8.1. High CPU, Low Throughput

1. Confirm CPU usage against cgroup quota, throttling, and run queue.
2. Capture a short JFR profile while symptoms are occurring.
3. Take 2–3 thread dumps spaced a few seconds apart.
4. Inspect execution samples and top stacks.
5. Distinguish busy loops, serialization/compression, lock contention, and GC CPU.
6. If GC consumes significant CPU, inspect GC logs for the same window.
7. Compare against request rate, task count, and deployment/config changes.

Do not take a heap dump immediately without evidence of heap retention. A heap dump can cause pauses and does not identify CPU hot paths.

### 8.2. High Latency with Low CPU

1. Check executor queue wait and worker states.
2. Capture repeated thread dumps.
3. Check whether many threads are waiting on sockets, connection pools, monitors, semaphores, or Futures.
4. Capture JFR with appropriate thread park/monitor/socket events.
5. Cross-check connection pool pending, acquire latency, and downstream latency.
6. Verify whether timeouts/cancellations actually stop old operations.

Low CPU with many WAITING threads may be I/O wait or pool starvation, not CPU shortage.

### 8.3. Rising Thread Count or Native Thread Failure

1. Record live thread count and OS PID/thread limits.
2. Take a thread dump and group by thread name/prefix.
3. Inspect stacks and states of threads in the same group.
4. Use JFR thread start/end events if captured in the recording.
5. Check whether an executor creates unbounded threads or tasks are held too long.
6. Check platform thread stack size, container PID limit, and native memory.
7. Correlate unable to create native thread errors with cgroup memory and OS limits.

A single thread dump only shows currently existing threads; you need a thread-start timeline or repeated snapshots to measure thread creation rate.

### 8.4. Deadlock or Lock Contention

1. Capture Thread.print -l.
2. Capture another dump after a short interval to confirm the state has not changed.
3. Find lock owners/waiters and monitor cycles.
4. Use JFR monitor contention/park events to determine duration and frequency.
5. Identify lock scope, code path, and acquisition order.
6. Check whether connections/files/permits are held while waiting for locks.

The JVM can detect some Java-level deadlocks, but not all wait cycles across databases, distributed locks, or callback chains.

### 8.5. Rising Heap, Suspected Memory Leak

1. Enable/read GC logs to determine post-GC live set.
2. Use JFR allocations to find allocation hotspots.
3. Verify heap headroom and disk space before dumping.
4. Capture a heap dump at a representative moment if risk is acceptable.
5. Analyze the dominator tree and retained heap.
6. Open paths to GC roots for memory-retaining objects.
7. Inspect cache capacity, ThreadLocals, static references, listeners, queues, and classloaders.
8. If possible, compare two dumps taken at different times under equivalent load.

If heap grows due to a legitimate queue backlog, investigate saturation/backpressure; do not just inspect the object graph.

### 8.6. Rising GC Pauses or Full GCs

1. Collect GC logs around the p99 latency spike window.
2. Identify collector, cause, and phase.
3. Compare pause duration, concurrent cycles, allocations, and post-GC occupancy.
4. Use JFR to correlate safepoints, allocations, and thread activity.
5. Check heap sizing, object lifetimes, large allocations, and promotions.
6. Determine whether Full GCs stem from explicit GC, metadata pressure, allocation failure, or collector behavior.

Do not change collectors or raise Xmx based on a single log line. Understand the cause and container/native memory budget.

### 8.7. Stable Heap While Container Memory Grows

A heap dump may not help much. Investigate:
- BufferPoolMXBean direct/mapped.
- Netty allocator metrics.
- Native Memory Tracking.
- Thread count and stacks.
- Process RSS.
- Cgroup memory.current/stat/events.
- mmap/page cache and auxiliary processes.
- JNI/native library ownership.

NMT does not cover every native allocation; compare JVM categories with RSS/cgroup to locate the gap.

### 8.8. Rising FDs/Sockets

1. Capture open FD count and process limits.
2. Categorize FDs by socket, file, pipe, and other types.
3. Check socket states such as CLOSE_WAIT, TIME_WAIT, and ESTABLISHED.
4. Use thread dumps to find workers blocked on socket/file I/O.
5. Use JFR socket/file events if available.
6. Inspect client/stream/channel closing and connection pool lifecycles.
7. Compare FD counts across multiple timestamps.

JFR can show I/O events, but it is not a complete tool for listing every open FD. Use OS tools such as /proc/<pid>/fd, lsof, or ss according to permissions and namespaces.

## 9. Combining Artifacts on a Single Timeline

Each artifact offers one perspective:
- Thread dump: thread states at time T.
- Heap dump: object graph at time T.
- GC log: sequence of collections and pauses over time.
- JFR: event timeline over the recording window.
- Metrics: continuous trends across process/container/service.
- Traces/logs: impact on logical requests and dependencies.

A correlation workflow:
1. Mark symptom start and end times.
2. Record timezone/UTC and JVM uptime.
3. Place thread dumps/JFR/GC logs onto the same timeline.
4. Compare with CPU, heap, cgroup, pool, and queue metrics.
5. Find events occurring before the latency/error spike.
6. Separate cause, consequence, and symptom.
7. Test the hypothesis with a targeted capture or reproduction.

For example, p99 rising right during a GC pause can show the pause affected requests; but if queue age had already climbed before GC, the backlog may be what drove heap pressure up. Chronological order prevents confusing cause with effect.

## 10. Impact Levels and Capture Priority Order

| Capture | Typical Impact | Notes |
| --- | --- | --- |
| Thread dump | Low to moderate | Large output if many threads; take intentionally spaced repeats |
| Short default/profile JFR | Low to moderate | Overhead depends on events/settings and workload |
| Pre-enabled GC log | Low | Generates I/O; requires rotation and disk budget |
| NMT summary | Has mode-dependent overhead | Must be enabled at startup for full data; misses some native allocators |
| Heap dump | High | Can cause pauses/full GC, large files, sensitive data |
| Class histogram | Varies by command/JDK | Some modes can trigger Full GC; read help and assess impact |

Prioritize existing metrics/traces, thread dumps, and short JFR recordings before using heap dumps if there is no evidence of heap retention. When a heap dump is necessary, pick an appropriate time and environment, ensuring disk space and access controls.

## 11. NMT and Supplementary Sources for Native Memory

Native Memory Tracking can be enabled at JVM startup:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Or higher detail if needed and the corresponding overhead is acceptable. Then use:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT categorizes JVM-tracked memory such as Thread, Class, Code, GC, Compiler, Internal, and Other. It is not a comprehensive allocator profiler and does not necessarily observe malloc calls from every JNI library.

Combine with:
- BufferPoolMXBean for direct/mapped buffers.
- Netty allocator metrics if using Netty.
- Process RSS and /proc.
- Cgroup memory.current, memory.stat, and memory.events.
- OS process/thread/FD limits.
- Library-specific metrics.

## 12. Data Safety and Operational Hygiene for Stored Artifacts

Thread dumps, heap dumps, and JFR recordings can contain internal information:
- Class names, package names, and paths.
- SQL statements or endpoints.
- Request context, tokens, and object payloads.
- Socket peers, file paths, or user data.
- Stack traces and sensitive runtime data.

Apply:
- Storage directories with restricted permissions.
- Encryption at rest/in transit if required by policy.
- Do not attach dumps to public tickets/chats.
- Do not put credentials in filenames or command history.
- Record who captured, timestamp, process, and incident ID.
- Bound retention and securely delete after investigation.
- Share only necessary filtered excerpts.

### 12.1. Do Not Let Diagnostics Cause Additional Incidents

Before capturing:
- Check disk and container ephemeral storage.
- Avoid heap dumps when the process is near its memory limit if risk is unacceptable.
- Limit JFR duration and recording count.
- Do not run multiple concurrent heap dumps.
- Do not capture thread dumps continuously at excessive frequency.
- Do not run heavy profilers fleet-wide when one canary can answer the question.
- Monitor CPU, pauses, and disk during capture.

## 13. Short Runbook Examples

### 13.1. Request p99 Increases, CPU 95%

- Check CPU quota/throttling and request rate.
- Start a short JFR profile.
- Take 3 thread dumps spaced a few seconds apart.
- Inspect hot methods, GC activity, and lock contention.
- If GC takes significant CPU, inspect the GC log for the exact window.
- Reduce batch/concurrency if contending for CPU.
- Do not blindly increase workers or heap.

### 13.2. Post-GC Heap Growing Steadily

- Confirm post-GC live set grows under equivalent load.
- Inspect GC logs and JFR allocations.
- Check disk/headroom.
- Capture one representative heap dump.
- Analyze dominators and GC roots.
- Identify the retaining owner and cleanup lifecycle.
- Monitor after the fix under the same workload and metrics.

### 13.3. Container OOMKilled While Heap Remains Low

- Inspect cgroup memory events/stat and RSS.
- Take NMT summary if enabled.
- Inspect direct/mapped buffer pools.
- Check thread count/stacks and native libraries.
- Check auxiliary processes, mmap, and page cache.
- Do not use a heap dump as the sole evidence.

### 13.4. Connection Pool Pending and WAITING Threads Increase

- Inspect pool active/max, pending, and acquire latency.
- Take thread dumps.
- Find stacks waiting on acquire or holding connections long.
- Use JFR/traces to measure query/HTTP/response body duration.
- Check whether retry/backoff holds leases.
- Verify cancellation and close lifecycles.
- Reduce admission/concurrency if the dependency is saturated.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Heap dump for every incident | Major pause and disk cost, little value for CPU/I/O issues | Choose artifact by symptom |
| Using one thread dump to declare stuck | Unknown if threads are making progress | Take multiple snapshots and correlate JFR |
| Treating RUNNABLE as definitely using CPU | Misdiagnoses native/I/O wait | Check stacks, JFR CPU samples, and OS thread CPU |
| Treating WAITING as an error | False positives on normal waits | Inspect owner, timeout, and progress |
| Treating heap dump as total process memory | Misses native/direct/cgroup memory | Combine NMT, RSS, and cgroup |
| Treating high pre-GC heap used as a leak | Misdiagnoses allocation bursts | Compare post-GC live set |
| Treating GC pause as the only cause | Misses queue backlogs or other safepoints | Correlate GC/JFR/metrics timelines |
| Running JFR profile too long | Overhead and large files | Short recordings, appropriate settings |
| Skipping disk checks before heap dump | Filesystem/container storage fills up | Check capacity and rotation |
| Unprotected dumps | Leaks tokens, payloads, and PII | Access controls, encryption, retention |
| Using host PID inside container | Attaches to wrong target or fails to find JVM | Verify PID namespace and user |
| Skipping timestamp alignment | Cannot establish causal order | Use UTC/uptime and clock sync |
| Assuming NMT sees all native allocations | Misses JNI/native library allocators | Combine RSS and allocator metrics |

## 15. Artifact Selection and Capture Checklist

- [ ] Clearly state the symptom and question to answer before capturing.
- [ ] Identify the exact PID, container, JDK version, and user.
- [ ] Record UTC timestamp, uptime, and CPU/memory/queue/pool metrics.
- [ ] Check disk, quota, permissions, and storage location.
- [ ] Take repeated thread dumps when needed to determine progress.
- [ ] Use dumps with lock info for deadlocks.
- [ ] Use heap dumps only when object graph/retained heap is needed.
- [ ] Understand Full GC/pause impact and exact JDK options.
- [ ] Ensure GC logs have rotation and timestamps.
- [ ] Ensure JFR has bounded duration, settings, and output path.
- [ ] Ensure NMT was enabled properly at startup if native analysis is needed.
- [ ] Correlate artifacts with metrics, traces, and logs on the same timeline.
- [ ] Distinguish snapshots, event timelines, and continuous metrics.
- [ ] Protect dumps, encrypt/share per policy, and delete on schedule.
- [ ] Verify the fix post-change using the same metrics/artifacts.

Selecting tools by symptom reduces investigation time and avoids adding load while the service is degraded. Thread dumps show where threads are; heap dumps show which objects are retained; GC logs show what the collector is having to do; JFR shows events unfolding over time. When combined with JVM/container metrics, queues, pools, traces, and unified timestamps, operations teams can distinguish CPU saturation, blocking, memory retention, GC pressure, and native resource exhaustion with concrete evidence.
