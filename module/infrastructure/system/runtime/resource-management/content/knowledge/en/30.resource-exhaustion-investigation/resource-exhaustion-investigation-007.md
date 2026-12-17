# Distinguishing High CPU, High GC, and Slow I/O

## Objectives

When requests slow down, CPU rises, or throughput drops, three groups of causes are often lumped together: application CPU execution, garbage collection (GC), and I/O. They can occur simultaneously, yet each requires different measurements.

- **High CPU**: a process or group of threads consumes substantial CPU time executing application code, runtime work, JIT, kernel work, or GC.
- **High GC**: the collector runs frequently, consumes significant CPU, causes long pauses, or fails to keep pace with allocation.
- **Slow I/O**: work progresses slowly because it waits on disk, network, databases, remote services, connection pools, or an associated queue layer.

Causes cannot be classified from a single metric. High CPU may stem from GC; long GC may result from an allocation burst; slow requests may stem from connection pool waits even when disk and network are healthy. Request latency, process/thread CPU, GC events, thread states, I/O metrics, and downstream timing must be correlated on the same timeline.

After this lesson, learners can:

- Distinguish CPU utilization, CPU time, wall-clock latency, and I/O wait.
- Identify threads or processes consuming CPU.
- Recognize GC CPU, GC pauses, allocation pressure, and heap pressure.
- Distinguish connection pool waits from network or disk waits.
- Use thread dumps, JFR, GC logs, and OS tools to gather evidence.
- Diagnose inside containers with CPU quotas or memory limits.
- Build decision trees and runbooks from symptoms to causes.
- Avoid wrong conclusions drawn solely from CPU, GC count, or thread states.

Examples use Linux and HotSpot/OpenJDK. Metric names, permissions, and log syntax vary across kernels, JDKs, container runtimes, and monitoring stacks; verify versions before applying.

## 1. Start from User Symptoms

Before opening a profiler, identify what is degrading:

- Did request rate drop or did latency rise?
- Did only p99/p999 rise, or did p50 rise too?
- Did errors, timeouts, retries, or rejections increase?
- Are all endpoints slow, or only endpoints calling one dependency?
- Did the incident start after a deploy, traffic spike, data change, or infrastructure change?
- Is one Pod affected or all replicas?

Record the exact time window and compare against a normal baseline. A brief CPU spike at startup means something different from sustained high CPU during peak hours.

## 2. Three Types of Time to Distinguish

| Quantity | What Does It Measure? | Example |
| --- | --- | --- |
| Wall-clock time | Elapsed time from start to end of an operation | Request takes 800 ms |
| CPU time | Time a thread/process actually executes on a CPU | Request thread uses 40 ms CPU |
| Wait time | Time an operation makes no progress waiting on a resource/event | Wait 300 ms on pool, 400 ms on network |

A request can take 800 ms while consuming only 40 ms of CPU. The remainder may be queuing, locks, I/O, or scheduler delays.

Low CPU time alone does not prove slow I/O: threads can also wait on locks, semaphores, executor queues, or be descheduled. Decompose each time interval.

## 3. Initial Signal Matrix

| Observation | First Hypothesis to Test |
| --- | --- |
| High process CPU, flat throughput | Hot loop, CPU contention, GC, retries, or too many workers |
| High CPU alongside rising GC CPU/pauses | Allocation pressure or GC work |
| Low CPU, high request latency | I/O wait, pool wait, locks, queues, or scheduler delays |
| Rising disk latency and I/O pressure | Storage bottleneck |
| Rising network RTT/downstream latency | Network or remote dependency |
| Rising connection pool pending | Pool exhaustion or slow connection acquisition |
| Post-GC heap rising over multiple cycles | Retention/leak or growing live set |
| Rising GC count with short pauses and flat latency | May be normal GC; inspect total cost |

These are investigation leads, not automatic conclusions. Multiple rows can be true at once.

## 4. CPU Utilization Does Not Equal Request CPU Time

CPU utilization is typically the ratio of CPU time within a measurement window. It can be aggregated by host, container, process, or core.

Distinguish:

- Host CPU: utilization across the entire node.
- Container CPU: CPU time charged to the cgroup.
- Process CPU: CPU of the JVM process.
- Thread CPU: CPU of individual threads.
- CPU quota/throttling: time tasks are throttled by the cgroup.

Idle CPU on the host does not guarantee a container can use more if its quota is exhausted. High process CPU also does not reveal which thread or code path is consuming CPU.

## 5. Identifying the JVM Process on Linux

Basic commands:

~~~bash
ps -eo pid,ppid,comm,%cpu,%mem,etime,args --sort=-%cpu | head
~~~

Locate the service's Java PID and use that PID for subsequent steps. Inside containers, PIDs shown in the container namespace may differ from host PIDs.

Do not send heap dumps or command outputs containing credentials, request bodies, or personal data to unauthorized locations.

## 6. Inspecting CPU per Thread

~~~bash
top -H -p <pid>
~~~

Or:

~~~bash
pidstat -t -p <pid> 1
~~~

These tools identify threads consuming high CPU within the observation window. High-CPU threads may be:

- Application workers.
- GC workers.
- JIT compiler threads.
- JVM service threads.
- Event loops.
- Threads handling serialization, compression, or crypto.

Do not conclude from a single sample. Take multiple samples while the symptom is occurring.

## 7. Matching OS Threads to Java Threads

In HotSpot, thread dumps can display native thread IDs in hex (`nid`). Convert a TID from `top -H` to hex:

~~~bash
printf '%x\n' <tid>
~~~

Locate the matching `nid=0x...` in the thread dump to inspect thread name and stack trace.

This mapping is helpful when a thread is CPU-bound. However, TID/PID mappings and formatting can vary across containers or JVM implementations; verify with a thread dump from the exact process.

## 8. Profiling CPU with JFR

Java Flight Recorder (JFR) collects events and execution samples with generally lower overhead than many full-tracing approaches, though overhead still depends on configuration and workload.

Start a recording with the appropriate JDK tool:

~~~bash
jcmd <pid> JFR.start name=cpu-investigation settings=profile duration=120s filename=/tmp/cpu-investigation.jfr
~~~

Verify jcmd syntax and attach permissions for the JDK/runtime. Recording files can contain sensitive data such as class names, stack traces, URLs, or metadata; protect files and bound retention.

In JFR, inspect:

- Execution samples and hot methods.
- Thread CPU load if the event is enabled/supported.
- Allocation events.
- GC events and pauses.
- Monitor contention.
- Socket/file I/O events if configured and provided by the JDK.

JFR samples are statistical evidence, not a complete trace of every instruction.

## 9. Profiling CPU with async-profiler or perf

async-profiler can generate CPU flame graphs and distinguish Java/native frames depending on configuration. `perf` can sample CPU at the Linux level when kernel permissions permit.

An async-profiler command example depends on version and installation:

~~~bash
asprof -d 30 -e cpu -f /tmp/cpu.html <pid>
~~~

If async-profiler is unavailable, `perf top` or `perf record` may be used per host policy. Containers may lack perf event permissions.

Reading flame graphs:

- Width represents share of samples.
- Stack height represents call depth, not absolute wall-clock time.
- Hot methods may reside in application code, JDK, native libraries, or GC.
- If most samples are in GC frames, cross-check GC logs and allocations.

## 10. Distinguishing Application CPU from GC CPU

Process CPU is the sum of multiple activities:

\[
CPU_{\text{process}} \approx
CPU_{\text{application}} +
CPU_{\text{GC}} +
CPU_{\text{JIT}} +
CPU_{\text{runtime/native}}
\]

This is a classification model, not an exact equation of metrics measurable in every JVM.

If CPU is high:

1. Check per-thread CPU rankings.
2. Check whether GC worker/JIT/compiler threads appear among the top consumers.
3. Cross-check JFR execution samples.
4. Cross-check GC logs in the same window.
5. Check allocation rate and heap occupancy.

Do not label every CPU spike in a JVM as an application hot path.

## 11. GC Count Is Insufficient to Conclude High GC

A rising GC count does not by itself prove GC is causing an incident. A collector may run many short young collections with small total pause time and good throughput.

Track:

- GC counts by type.
- Total GC time.
- Pause p50/p95/p99 and maximum.
- Concurrent cycle duration.
- Allocation rate.
- Promotion/tenuring and old-generation occupancy.
- Post-GC heap occupancy.
- GC worker CPU time if measurable.

A count metric without duration or impact is insufficient to evaluate GC overhead.

## 12. GC Pause and GC CPU Are Different Quantities

GC pause is the wall-clock time the application is stopped during a stop-the-world phase. GC CPU is the CPU time consumed by the collector.

Examples:

- GC workers use 40 ms of CPU while throttled by CPU quota, stretching the phase to 200 ms wall time.
- Concurrent GC can consume substantial CPU without corresponding pauses.
- A pause can be long due to safepoint coordination or page faults, not just GC workers lacking CPU.

Inspect pause duration, phase duration, safepoint duration, GC CPU, and cgroup throttling when running in containers.

## 13. Enabling GC Logging on Modern JDKs

For JDKs using unified logging:

~~~text
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
~~~

Ensure the directory is writable and configure rotation/retention. Overly verbose logging can generate large log volumes.

On JDK 8, common syntax is:

~~~text
-XX:+PrintGCDetails
-XX:+PrintGCDateStamps
-Xloggc:/var/log/app/gc.log
~~~

Flags and formats depend on vendor/build. Do not mix a JDK 8 GC log parser with modern unified logs without checking format.

## 14. Reading GC Logs Along a Timeline

When inspecting GC logs, determine:

- When each collection started and finished.
- How long the pause lasted.
- Heap before/after collection.
- Which young/old/full/concurrent phase ran.
- Whether allocation failures, promotion failures, or evacuation failures occurred.
- Whether concurrent cycles completed before allocation pressure climbed.
- Whether safepoints stretched beyond the GC portion.

Place GC events next to request latency and CPU charts. If p99 spikes right at stop-the-world pauses, GC may directly impact requests. If latency rises outside GC windows, look for additional causes.

## 15. Allocation Rate and Object Churn

A high allocation rate can make GC run frequently even when the live set is small.

Examples:

- Every request creates many Strings/byte arrays.
- Serialization creates intermediate buffers.
- Log formatting allocates objects even when logs are dropped.
- Retries recreate request/response objects.
- Repeated payload copying.

Measure allocated bytes/second, top allocating classes, and allocation stack traces using JFR/profilers. Separate allocation rate from retained heap: heavily allocated objects may die immediately, whereas long-lived objects form the live set.

## 16. Live Set and Post-GC Heap

Pre-GC heap used includes both live objects and uncollected garbage. Heap occupancy right after an appropriate collection approximates the live set more closely, depending on collector, concurrent phases, and measurement timing.

Signs requiring investigation:

- Post-GC heap climbs across multiple cycles under similar load.
- Old-generation occupancy fails to return to baseline.
- Abnormally high promotion.
- Growing caches/queues/in-flight objects.
- GC forced to run more frequently to maintain free space.

Rising post-GC heap can reflect legitimate retained workload data, not necessarily a leak. Use heap dumps/dominator trees to locate owners.

## 17. GC Pressure Across Collectors

Different collectors carry different trade-offs:

- G1 divides the heap into regions and balances pause goals with throughput.
- ZGC and Shenandoah target short pauses through greater concurrent work.
- Parallel GC prioritizes throughput using parallel stop-the-world phases.
- Serial GC fits certain small, simple workloads.

No collector is immune to CPU starvation, memory pressure, or allocation bursts. Concurrent work still consumes CPU; stop-the-world work remains subject to scheduler and cgroup constraints.

## 18. GC Workers and CPU Quotas

If a container has a low CPU limit:

- GC workers can compete for quota with application threads.
- Quota can exhaust early within a period.
- Concurrent cycles stretch out.
- Wall-clock pauses can increase.
- Application continues allocating while concurrent GC makes slow progress.

Increasing GC worker counts may boost parallelism when CPU headroom exists, but can exhaust quotas faster when quotas are tight. Reducing workers can reduce contention or prolong phases. Measure before and after changes under the same workload.

## 19. Safepoints Do Not Equal GC

The JVM can pause application threads for many operations beyond GC, such as certain deoptimizations, thread dumps, class redefinition, or runtime coordination.

Safepoint time includes time to reach the safepoint and time spent at the safepoint depending on logs/events. A long request pause around a safepoint is not necessarily caused by heap pressure.

Read safepoint logs and JFR events to separate:

- Time to reach safepoint.
- Time spent at safepoint.
- GC pause.
- Operation executed at the safepoint.

## 20. Slow I/O Does Not Necessarily Raise CPU

When threads wait on disk or network, their CPU usage is typically low while waiting. Yet the service can still saturate because workers are occupied, queues grow, and in-flight requests hold memory.

Example:

- 100 workers wait simultaneously on an HTTP dependency.
- CPU is only 15%.
- Executor active is 100/100.
- Queue depth rises.
- Request latency p99 breaches SLO.

This is I/O/dependency saturation, not a direct CPU shortage. Adding workers can worsen downstream overload.

## 21. Classifying I/O Waits

The phrase "slow I/O" can refer to multiple layers:

| Wait Layer | Examples | Metrics to Check |
| --- | --- | --- |
| Connection pool | Waiting to acquire a JDBC/HTTP connection | Pending, acquisition wait |
| Application queue | Waiting on an executor or bounded queue | Queue depth/age |
| Disk | File read/write, fsync | Device latency, IOPS, await |
| Network | TCP connect/read/write | RTT, retransmits, socket states |
| Remote service | API/database/search | Dependency latency, errors, quotas |
| Lock/coordination | Monitors, semaphores, futures | Thread dumps, contention |

Investigate the physical layer only after confirming where threads are actually waiting.

## 22. Connection Pool Wait Differs from Network Wait

A JDBC request may go through:

~~~text
Request
  -> wait for connection pool
  -> acquire connection
  -> send query
  -> wait for database
  -> read result
  -> return connection
~~~

If acquisition wait takes 300 ms while the query takes only 20 ms, the bottleneck is pool capacity/connection lifecycle or concurrency, not query execution.

Monitor:

- Active/idle connections.
- Pending borrowers.
- Acquisition latency.
- Connection usage duration.
- Validation/creation time.
- Query execution time.
- Timeout counts.

Measure each phase separately if driver/pool instrumentation supports it.

## 23. Measuring Disk I/O on Linux

Common commands:

~~~bash
iostat -xz 1
pidstat -d -p <pid> 1
vmstat 1
~~~

`iostat` inspects device throughput, queues, and latency-related fields; `pidstat -d` inspects per-process I/O; `vmstat` adds system state.

Interpret carefully:

- `await` semantics depend on device and kernel.
- `%util` does not always accurately represent saturation on SSD/NVMe or parallel devices.
- High throughput does not automatically mean high latency.
- A slow device may be masked by caches or separate mounts/devices.

Correlate device metrics with application file operation latency and container I/O limits.

## 24. Inspecting Per-Process I/O

`/proc/<pid>/io` can expose counters such as:

- `rchar`/`wchar`: bytes read/written by the process via syscalls.
- `read_bytes`/`write_bytes`: bytes actually accounted by the storage layer per kernel semantics.
- `cancelled_write_bytes`: certain cancelled/truncated writes.

These counters do not replace latency histograms and do not necessarily map 1:1 to physical device I/O. Buffered I/O, page cache, mmap, and shared pages complicate interpretation.

Take deltas over time rather than only viewing totals since process start.

## 25. File I/O and Page Cache

File reads can be served from the page cache without generating corresponding disk I/O. On cache misses, page faults may wait on storage.

Writes can be buffered and flushed later. A completed `write()` does not guarantee data is physically persisted; `fsync()` has different semantics and can take significant time.

Mapped files can trigger major page faults when pages must be read from storage. Minor page faults do not require reading disk from backing store in the same way.

To distinguish:

- Monitor major/minor page faults.
- Measure operation latency in the application.
- Inspect device I/O and page cache metrics.
- Check `fsync`/flush behavior.

## 26. Network I/O and TCP

Network delays can originate from:

- DNS resolution.
- TCP connect/handshake.
- TLS handshake.
- High RTT.
- Packet loss/retransmission.
- Receive/send buffer pressure.
- Remote server queuing.
- Proxies/load balancers.

Measure connect time, TLS time, time to first byte (TTFB), response transfer, and total duration separately if client instrumentation supports it.

A request slowed by a remote service may show low JVM CPU. Do not raise CPU limits before checking downstream timing.

## 27. Inspecting Sockets and TCP States

Useful commands:

~~~bash
ss -s
ss -tan
ss -ti
~~~

Observe:

- ESTABLISHED count.
- TIME_WAIT and CLOSE_WAIT.
- Retransmissions and RTT if exposed by `ss -ti`.
- Send/receive queues.
- Per-process socket counts if permissions permit.

Persistent CLOSE_WAIT can indicate the application failed to close sockets after the peer closed. High TIME_WAIT can occur from connection churn. Do not declare a leak from a single state count; check socket age, owner, and connection lifecycle.

## 28. DNS, Connect, and TLS Timing

An HTTP request can be slow before sending any payload:

1. DNS lookup.
2. TCP connect.
3. TLS handshake.
4. Proxy negotiation.
5. Request write.
6. Waiting for response headers.
7. Reading response body.

Connection reuse skips several steps. Compare requests opening new connections with requests reusing connections.

If DNS is slow, inspect resolver latency/caches. If connect is slow, inspect routes, SYN retries, backlogs, and endpoint health. If TLS is slow, inspect handshake rate, crypto CPU, and session reuse.

## 29. Thread Dumps When Suspecting Slow I/O

Capture thread dumps:

~~~bash
jcmd <pid> Thread.print
~~~

Or use `jstack` depending on the JDK. Capture multiple dumps spaced a few seconds apart to see whether threads keep identical stacks or progress.

Observe:

- Stacks inside socket reads/writes.
- JDBC driver or HTTP client waits.
- Connection pool acquisition.
- Executor queues or `Future.get`/`join`.
- Monitor/lock contention.
- Blocked event loops.

`RUNNABLE` in Java does not guarantee CPU consumption; the thread may be in native I/O or runnable while awaiting scheduler CPU. `WAITING` and `TIMED_WAITING` likewise do not automatically prove I/O. Read stack frames and combine OS/JFR metrics.

## 30. Distinguishing Lock Contention from I/O

`BLOCKED` threads are usually waiting on a monitor lock. `WAITING` can mean waiting on a condition, future, latch, or queue. Threads waiting on locks can slow down requests even when disk and network are healthy.

In JFR, inspect Java Monitor Enter/Wait and Thread Park events if enabled. Use thread dumps to identify lock owners and stack traces.

If multiple threads wait on the same lock:

- Identify the critical section.
- Check whether I/O happens inside a synchronized block.
- Inspect lock hold times.
- Check contention by thread and call path.

Do not label all waiting threads as I/O-bound.

## 31. Event Loops and Async I/O

In Netty or reactive stacks, one event-loop thread can manage many connections. When an event loop is blocked by file I/O, JDBC, or CPU-heavy callbacks, many requests slow down together.

Signs:

- Event-loop thread stacks show blocking calls.
- Event-loop task queues grow.
- Many connections show rising latency simultaneously.
- CPU may be low if the event loop is blocked.

Never run blocking operations on event loops. Offload to bounded executors with concurrency/queue limits and preserve backpressure.

## 32. Measuring I/O in JFR

JFR can provide socket read/write, file read/write, thread park, and monitor contention events depending on JDK and recording settings.

Inspect:

- Event durations and thresholds.
- Bytes read/written.
- Host/port or file path if present in the event.
- Thread performing the I/O.
- Call stack.
- Correlation with request traces.

Some events only record when duration exceeds a threshold or when explicitly enabled. Absence of events does not prove absence of I/O; check recording configuration.

## 33. Diagnosing High CPU: Workflow

1. Identify the process/container and the CPU spike window.
2. Compare process CPU with host/container CPU.
3. Check cgroup quota/throttling and CPU pressure.
4. Inspect top threads using `top -H` or `pidstat -t`.
5. Map native TIDs to Java thread dumps.
6. Capture a JFR CPU profile or flame graph.
7. Categorize hot stacks: application, GC, JIT, runtime/native.
8. Inspect retries, request rate, and concurrency.
9. Re-measure after changes under an equivalent workload.

If high CPU is mainly in application methods, optimize algorithms, serialization, compression, or duplicate work. If GC/JIT takes a large share, follow the corresponding branch.

## 34. Diagnosing High GC: Workflow

1. Determine GC counts, total duration, and pause percentiles.
2. Read GC/safepoint logs on the same timeline as latency.
3. Measure allocation rate and top allocating classes.
4. Inspect post-GC heap occupancy and old-generation trends.
5. Check promotions, humongous allocations, or evacuation failures depending on collector.
6. Check GC worker CPU and CPU throttling.
7. If the live set grows, use heap dumps/dominator trees to locate retention.
8. If churn is high, optimize allocation hot paths.
9. Change collectors/workers/heap only after establishing baselines and testing.

If GC pauses are low while CPU is high, the collector may not be the main culprit. If GC time is high while post-GC heap is steady, allocation churn may be the factor to address.

## 35. Diagnosing Slow I/O: Workflow

1. Break down requests into pool wait, connect, TLS, server wait, transfer, and processing.
2. Inspect thread dumps/JFR to identify waiting stacks.
3. If waiting on a connection pool, inspect pending/active/acquisition times.
4. If disk, inspect `iostat`, `pidstat`, page faults, and I/O pressure.
5. If network, inspect RTT, retransmits, socket queues, and connect timing.
6. If remote service/database, inspect latency/errors/quotas at the dependency.
7. Check whether event loops or executors are blocked.
8. Bound concurrency, queues, and deadlines.
9. Re-measure each phase after changes.

Do not increase thread pools before knowing which resource is waited on. More threads may only create more waiters.

## 36. General Decision Tree

~~~text
Request latency rising?
       |
       v
Process/container CPU rising?
       |
   +---+---+
   |       |
  Yes      No
   |       |
   v       v
Top threads? Where are threads/traces waiting?
   |                 |
   v                 +-- Pool/queue -> acquisition/queue metrics
GC/JIT/app?           +-- Disk -> iostat/page faults/PSI
   |                  +-- Network -> RTT/retransmit/dependency timing
   +-- GC -> GC logs/JFR/allocation/heap
   +-- App -> CPU profile/hot methods
   +-- JIT/runtime -> compiler/runtime events
~~~

If CPU and I/O wait rise together, the service may face multiple simultaneous bottlenecks. Continue breaking down by request class or dependency.

## 37. Reading CPU and I/O in Containers

Inside containers, inspect:

- CPU quota/period and `cpu.stat`.
- `nr_throttled`/throttled time deltas.
- CPU pressure if exposed.
- Cgroup memory pressure and OOM events.
- Cgroup I/O stats/limits if exposed by the runtime.
- PID and mount namespaces.

Low CPU usage in a container can result from threads waiting on I/O or from quota accounting/measurement windows. High host CPU does not necessarily mean container CPU.

When a container is throttled, wall-clock latency climbs even though threads need little CPU time. Correlate cgroup metrics with thread CPU and request latency.

## 38. I/O Pressure and cgroup v2

Linux PSI can expose `/proc/pressure/io` or `io.pressure` in cgroup v2 if supported by the kernel/configuration.

PSI reflects task stall time caused by I/O resource scarcity per kernel semantics. It complements device-level metrics but does not pinpoint which endpoint or code path caused the wait.

Read alongside:

- `io.stat` per device.
- `iostat -xz`.
- Application file/database/network latencies.
- Queue depth and worker waits.

Do not infer network waits from I/O PSI; network socket waits generally require network/client-layer telemetry.

## 39. Example: High CPU Due to Allocation Churn

Symptoms:

- Process CPU 90%.
- Request p99 rises.
- Young GC count climbs sharply.
- Post-GC heap remains low.
- JFR shows heavy allocation in a serializer.

Interpretation:

The live set has not grown significantly, but the application creates objects rapidly and the collector must continuously reclaim them. GC consumes part of the CPU while the serializer consumes the rest.

Remediation:

- Reduce buffer/object copying.
- Reuse objects only when ownership/lifecycles are safe.
- Stream payloads instead of materializing multiple copies.
- Reduce allocations on hot paths.
- Compare allocation rate, GC CPU, and p99 after optimization.

## 40. Example: High GC Pauses Due to Growing Live Set

Symptoms:

- Post-GC heap occupancy climbs over several hours.
- Old-generation collections take longer.
- Cache weights and retained object graphs grow.
- GC CPU rises as heap approaches threshold.

Interpretation:

A growing live set forces the collector to scan/retain more objects. If caches are unbounded or objects are held unexpectedly, GC cannot reclaim them.

Remediation:

- Identify dominators and GC roots.
- Check cache weights/eviction.
- Check queues and in-flight ownership.
- Reduce retained data or fix lifecycles.
- Do not merely raise heap if the container memory budget is insufficient.

## 41. Example: Slow I/O Due to Connection Pool Exhaustion

Symptoms:

- CPU 25%.
- Request p99 1.5 seconds.
- JDBC pool active hits maximum.
- Pending borrowers rise.
- Database query execution time remains around 30 ms.

Interpretation:

Requests wait for connections before querying. The bottleneck may be long connection usage duration, transactions holding connections too long, low pool cap, or burst concurrency.

Remediation:

- Measure acquisition wait and connection hold duration.
- Check connection leaks and transaction scopes.
- Reduce concurrency or shorten connection hold time.
- Check the database's global connection budget.
- Raise pool size only if the database has headroom.

## 42. Example: Slow Network/Downstream

Symptoms:

- Low JVM CPU.
- Many threads in socket read or long async completion waits.
- HTTP client pending/in-flight climbs.
- Dependency TTFB increases.
- Local disk and GC are normal.

Interpretation:

The application is waiting on a remote dependency. Adding workers will not make the dependency respond faster and can increase in-flight requests.

Remediation:

- Split DNS/connect/TLS/TTFB/body timings.
- Check RTT, retransmits, and proxies.
- Check downstream saturation/quotas.
- Cap in-flight calls with bulkheads.
- Use deadlines, retry budgets, and circuit breakers.

## 43. Correlation Does Not Prove Causation

CPU and GC can both rise because traffic rose. GC pauses and latency can both rise due to memory pressure. Disk I/O and CPU can both rise due to serialization/compression before or after I/O.

To test causality:

- Synchronize clocks and timelines across telemetry.
- Break down by Pod, endpoint, and workload class.
- Compare baseline and incident windows.
- Vary one variable in canary/load tests.
- Check whether the suspected predictive signal appears before the symptom.

Do not conclude "GC caused latency" just because two charts rose during the same minute.

## 44. Sampling Windows and Metric Aggregation

A 1-minute CPU metric can hide a 100 ms spike. GC pause histograms reveal tail behavior that averages conceal. Average network latency can hide a subset of timing-out requests.

Choose:

- Counter deltas for CPU time, GC count, I/O bytes.
- Rates over windows short enough to expose incidents without excessive noise.
- Histograms for latency/pause/acquisition times.
- Gauges for active counts, queues, heap, and connection states.
- Event traces/samples to tie metrics to call paths.

Keep units consistent: bytes, milliseconds/seconds, CPU cores, or ratios. Avoid comparing cumulative counters with instantaneous gauges.

## 45. Tools and Evidence by Hypothesis

| Hypothesis | Tools/Evidence |
| --- | --- |
| CPU hot path | top -H, pidstat -t, JFR CPU, async-profiler, perf |
| GC CPU/pauses | GC logs, JFR GC events, heap occupancy, allocation profile |
| Lock contention | Thread dumps, JFR monitor/park events |
| Disk I/O | iostat, pidstat -d, /proc/<pid>/io, page faults |
| Network | Client phase timing, ss -ti, RTT/retransmits, downstream metrics |
| Pool exhaustion | Pool active/idle/pending/acquisition histogram |
| CPU throttling | cgroup cpu.stat, CPU pressure, container metrics |
| Memory pressure | Heap/direct/native, RSS, cgroup memory events/PSI |

Choose less invasive tools first. Heap dumps, full tracing, strace, or heavy profilers can add overhead and require evaluation for production.

## 46. Sample Diagnostic Commands

~~~bash
# Process CPU and memory
ps -eo pid,comm,%cpu,%mem,etime,args --sort=-%cpu | head

# Per-thread CPU
top -H -p <pid>
pidstat -t -p <pid> 1

# Disk and process I/O
iostat -xz 1
pidstat -d -p <pid> 1
cat /proc/<pid>/io

# Socket state and TCP details
ss -s
ss -tan
ss -ti

# JVM thread dump and command-line flags
jcmd <pid> Thread.print
jcmd <pid> VM.flags

# JFR recording (check syntax for the installed JDK)
jcmd <pid> JFR.start name=incident settings=profile duration=120s filename=/tmp/incident.jfr
~~~

These commands are starting points. You need the right namespace PID, attach permissions, installed tools, and kernel access permissions. Do not run multiple heavy profilers simultaneously during an incident.

## 47. Avoiding Worsening the Incident During Investigation

- Do not generate large heap dumps on a nearly full filesystem.
- Do not enable unbounded verbose logging.
- Do not restart repeatedly before collecting baselines and evidence.
- Do not increase thread pools before knowing the bottleneck.
- Do not increase connection pools beyond the database budget.
- Do not force full GCs as a default fix.
- Do not retry in synchronized bursts after timeouts.
- Do not run strace/perf with heavy configurations without evaluating overhead.
- Protect JFR, heap dumps, and thread dumps because they may contain sensitive data.

Prioritize lightweight snapshots, record timestamps, and then make one controlled change.

## 48. General Runbook When Requests Are Slow

1. Record timestamp, endpoint, Pod, and latency percentiles.
2. Compare throughput, errors, timeouts, and retries.
3. Inspect process/container CPU and cgroup throttling.
4. Inspect top threads and thread dumps.
5. Cross-check GC pauses, GC CPU, allocations, and post-GC heap.
6. Break down I/O: pool wait, disk, network, downstream.
7. Check queues, locks, and in-flight concurrency.
8. Identify the hypothesis with the strongest evidence.
9. Apply the smallest rollback-safe mitigation.
10. Re-measure metrics and confirm symptom recovery.
11. Document root cause and guardrails to add.

## 49. Checklist for Distinguishing High CPU, High GC, and Slow I/O

- [ ] Symptoms and incident time window clearly recorded.
- [ ] Wall-clock latency distinguished from CPU time.
- [ ] CPU scope identified: host, cgroup, process, or thread.
- [ ] CPU quota/throttling checked when running in containers.
- [ ] Multiple thread CPU samples captured during the incident window.
- [ ] Native TIDs matched to Java threads when needed.
- [ ] JFR/flame graphs used to classify hot stacks.
- [ ] GC counts, total duration, pause percentiles, and concurrent cycles measured.
- [ ] GC/safepoint logs read alongside request timelines.
- [ ] Allocation rate and post-GC heap occupancy measured.
- [ ] GC CPU separated from application/JIT/runtime CPU.
- [ ] Connection-pool waits separated from query/network time.
- [ ] Disk checked via device metrics and process I/O.
- [ ] Network checked via connect/TTFB/RTT/retransmissions.
- [ ] Multiple thread dumps read without over-interpreting single states.
- [ ] Lock contention and event-loop blocking checked.
- [ ] Queue depth/age and in-flight concurrency monitored.
- [ ] Multiple evidence sources used rather than concluding from a single chart.
- [ ] Overhead evaluated and diagnostic files protected.
- [ ] Mitigation verified under matching metrics and workload windows.

Distinguishing high CPU, high GC, and slow I/O means breaking wall-clock latency down into CPU time, wait time, and runtime phases. CPU profiles show which code paths burn CPU; GC logs/JFR show how much time the collector spends and whether the heap faces allocation pressure; thread dumps paired with pool, disk, network, and downstream metrics show where requests are waiting. Always correlate sources on the same timeline, account for cgroup throttling, and avoid labeling every RUNNABLE thread as CPU-bound or every pause as GC. Choose mitigations matching the verified bottleneck, then re-measure latency, throughput, CPU, GC, and wait times to prove the system has recovered.
