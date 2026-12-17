# File Descriptor and Process or Thread Limits

In the **RUNTIME_RESOURCE_MANAGEMENT** module, learners manage CPU and memory, threads, files, sockets, connection pools, and buffers; control allocation lifecycles, timeouts, and load limits; and monitor JVM/container metrics to handle bottlenecks or leaks. On the operating system, these resources are subject to additional limits at the process, user, kernel, container, and service manager levels.

A JVM can have spare heap yet fail to open a new socket because it ran out of file descriptors (FDs). It can also have spare CPU yet fail to create a platform thread because it hit `RLIMIT_NPROC`, cgroup `pids.max`, or lacked native memory. These limits are independent and can block the application before the heap reaches `-Xmx`.

## 1. What Is a File Descriptor?

On Unix/Linux, a file descriptor is a non-negative integer used as a handle in a process's descriptor table. Processes use FDs to interact with files, directories, sockets, pipes, terminals, and many other kernel objects.

Three FDs are typically open when a process starts:

| FD | Standard name | Purpose |
|---:|---|---|
| 0 | stdin | Standard input |
| 1 | stdout | Standard output |
| 2 | stderr | Standard error output |

Operations such as `open()`, `socket()`, `accept()`, `pipe()`, `eventfd()`, or creating certain types of selectors can allocate additional descriptors. Each process has its own FD table; the same FD number in two processes does not necessarily point to the same resource.

### FDs Differ from Kernel File Objects

An FD is an entry in the process's table. That entry references a kernel open-file description or corresponding resource. Multiple FDs can reference the same open-file description after `dup()` or `fork()`. Therefore, counting FDs is not always equivalent to counting unique file inodes or socket peers.

## 2. Sockets and Connections Also Consume FDs

A TCP listening socket typically holds one FD. Each accepted connection typically has its own FD. Outbound TCP connections also hold FDs. Log files, temporary files, pipes, Unix domain sockets, and certain native event mechanisms also consume descriptors.

For instance, a service may use FDs for:

- Listening HTTP/HTTPS sockets.
- Inbound keep-alive connections.
- Outbound HTTP client connections.
- Database, Redis, and message broker connections.
- Log files, rotated log handles, and temporary files.
- Pipes used between processes or within the runtime.
- Selector/epoll/event descriptors and event-loop support.
- JARs, configurations, keystores, truststores, or open files being read.

HTTP/2/gRPC can multiplex many streams over one TCP connection, so concurrent requests need not equal socket count. Conversely, a client talking to many destinations or maintaining multiple pools can hold many sockets even at low request rates.

## 3. Per-Process FD Limits: `RLIMIT_NOFILE`

On Linux, `RLIMIT_NOFILE` specifies the maximum number of descriptors a process can open. It has two levels:

- **Soft limit:** the limit currently enforced on the process; unprivileged processes generally cannot exceed the soft limit.
- **Hard limit:** the ceiling to which a process can raise its own soft limit; raising the hard limit typically requires appropriate privileges.

Check in a shell:

```bash
ulimit -Sn
ulimit -Hn
ulimit -n
```

`ulimit -n` typically shows the soft limit. For a running process, inspect:

```bash
cat /proc/<pid>/limits
prlimit --pid <pid> --nofile
```

The `Max open files` value in `/proc/<pid>/limits` is the limit for that exact process. Do not check `ulimit` in your current terminal and assume the JVM service shares the same limit; the service manager/container runtime may launch it with a different limit.

## 4. `EMFILE` and `ENFILE`

Two common errors when FDs run out:

| Error | Meaning | Scope |
|---|---|---|
| `EMFILE` | The process has reached its own descriptor limit | Per-process FD table / `RLIMIT_NOFILE` |
| `ENFILE` | The system has exhausted global file handles | Kernel-wide file table / `fs.file-max` |

When encountering `EMFILE`, the process may fail to accept new connections, open log files, create pipes, or read configuration files. When encountering `ENFILE`, multiple processes on the node may be affected simultaneously even if individual processes have not hit their soft limits.

Do not handle either error by blindly increasing `ulimit -n`. Determine which limit was reached and which FDs are being held.

## 5. System-Wide File Handle Limits

Linux has related kernel settings:

- `fs.file-max`: system-wide limit on allocated file handles.
- `fs.nr_open`: kernel ceiling for a process's `RLIMIT_NOFILE` hard limit.
- `/proc/sys/fs/file-nr`: system-wide file handle statistics.

Check:

```bash
cat /proc/sys/fs/file-max
cat /proc/sys/fs/nr_open
cat /proc/sys/fs/file-nr
```

`file-nr` typically displays allocated handles, unused handles in the allocated pool, and the maximum limit; exact semantics of the second column can vary by kernel version. These are node-wide figures and do not replace counting per-process FDs.

## 6. Estimating an FD Budget for a Service

Do not set FD limits based solely on requests per second. Estimate concurrent descriptors by group:

\[
FD_{needed} = FD_{base} + FD_{inbound} + FD_{outbound} + FD_{files} + FD_{runtime} + FD_{headroom}
\]

Illustrative example:

| Group | Expected FDs |
|---|---:|
| stdin/stdout/stderr, logs, config | 30 |
| Listening sockets and runtime selectors | 20 |
| Inbound connections | 2,000 |
| Outbound HTTP/DB/cache connections | 800 |
| Temp files and active file operations | 200 |
| Headroom for bursts, rotation, and operations | 950 |
| **Total budget** | **4,000** |

This is only an example capacity model. Measure on the exact client, framework, and deployment; some runtimes use additional eventfd/epoll descriptors. If each replica is configured with 4,000 FDs across 20 replicas, total FDs/sockets on dependencies and nodes can grow substantially.

### Pool Sizes Must Fit Within the FD Budget

The sum of maximum connections across HTTP, JDBC, Redis, brokers, and other clients must be added together. Do not configure every pool up to the full `RLIMIT_NOFILE`. Keep headroom for inbound sockets, log rotation, file I/O, diagnostics, and resources accumulated during outages.

## 7. Counting FDs of a Running JVM

Common methods on Linux:

```bash
ls -1 /proc/<pid>/fd | wc -l
lsof -nP -p <pid>
lsof -nP -p <pid> | wc -l
```

`/proc/<pid>/fd` contains symbolic links for open descriptors. `lsof` reveals resource types and paths/endpoints; its output includes a header and can change while the process opens/closes FDs, so use it for diagnosis rather than treating it as an atomic snapshot.

To group by type, inspect link targets in `/proc/<pid>/fd` such as `socket:[...]`, `pipe:[...]`, or file paths. For sockets, combine with `ss -tanp` to inspect connection states and process owners where permissions allow.

## 8. How Do FD Leaks Typically Occur?

FD leaks happen when an operation ends without closing the descriptor or when ownership is unclear. Examples:

- Failing to close `InputStream`, `OutputStream`, `FileChannel`, or `DirectoryStream`.
- Failing to close `Socket`, `SocketChannel`, or HTTP client response bodies.
- Opening files in a loop while closing only on the happy path.
- Exceptions or cancellations bypassing cleanup.
- Repeatedly creating new HTTP clients/pools without closing old ones.
- Failing to drain/close response bodies, preventing connection reuse or release.
- Log rotation creating a new file handle while the logger holds the old handle.
- Native libraries opening FDs without exposing clear lifecycles.

Symptoms typically include rising FD counts over time, `EMFILE`, failures accepting/connecting/opening files, or large numbers of sockets stuck in abnormal states.

## 9. Deterministic Resource Closing in Java

Prefer try-with-resources for resources implementing `AutoCloseable`:

```java
import java.io.BufferedInputStream;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

try (InputStream input = new BufferedInputStream(
        Files.newInputStream(Path.of("data.bin")))) {
    process(input);
}
```

Resource scope must enclose the exact operation using it. If passing a stream/socket to an async task, transfer ownership explicitly so the new task takes responsibility for closing upon completion/cancellation.

Do not rely on GC, finalizers, or `Cleaner` to close FDs promptly. They are fallback mechanisms in certain APIs, not substitutes for deterministic closing.

## 10. Socket Lifecycles and Connection Pools

Connection pools reuse sockets/TLS sessions yet also hold FDs while idle. Configure and monitor:

- Max total connections and max connections per route/destination.
- Idle timeout and max lifetime.
- Connection acquire timeout and request deadline.
- Eviction/validation policies.
- Response body close/consume behavior.
- Graceful shutdown of the client/pool.

Do not create a new client per request if the library is designed to be shared. Repeatedly instantiating clients can spawn many selectors, event loops, sockets, and threads. During shutdown, stop issuing new leases, drain active operations, and close clients/pools via their lifecycle owner.

## 11. FD Inheritance and Process Lifecycles

FDs can be inherited across `fork()`; FDs not marked close-on-exec can survive across `exec()`. This can occasionally cause a child process to unintentionally hold a pipe/socket open, preventing the parent from seeing EOF or releasing the resource.

Modern runtimes/libraries typically use APIs that create descriptors close-on-exec atomically, such as `O_CLOEXEC` or `SOCK_CLOEXEC`; when writing native code, prefer these APIs to avoid races between opening an FD and setting the flag afterward.

Java applications rarely `fork()` child processes directly, yet launchers, native libraries, subprocesses, or sidecar tooling can still create inheritance relationships. Use `ProcessBuilder` with proper lifecycle management and close child process streams.

## 12. Process and Thread Limits Are Distinct Constraints

Linux represents both processes and threads as tasks in the kernel. Each process has a thread group; each thread has its own task/TID. JVM platform threads typically map one-to-one to native OS threads, so increasing thread count consumes kernel task slots and native memory.

Related limits:

| Limit | Scope/meaning | How to inspect |
|---|---|---|
| `RLIMIT_NPROC` | Processes/tasks per real UID; Linux counts threads too | `ulimit -Su`, `/proc/<pid>/limits` |
| cgroup `pids.max` | Tasks inside the cgroup; typically the container/pod limit | `pids.current`, `pids.max` |
| `kernel.threads-max` | System-wide maximum threads/tasks | `/proc/sys/kernel/threads-max` |
| `kernel.pid_max` | Ceiling PID value used by the allocator, not a dedicated JVM quota | `/proc/sys/kernel/pid_max` |
| systemd `TasksMax` | Task limit of the service/cgroup | `systemctl show <unit> -p TasksMax` |

`RLIMIT_NPROC` on Linux is tracked per real user ID and includes threads, not merely processes. Consequently, multiple JVMs running under the same UID draw from the same quota. Exceptions exist for certain privileged processes; do not rely on such exceptions in capacity design.

`kernel.pid_max` is the PID allocator range, not a guarantee that every process can spawn that many threads. `pids.max` and `RLIMIT_NPROC` are the quotas that typically block task creation directly.

## 13. Checking Process/Thread Limits on Linux

```bash
ulimit -Su
ulimit -Hu
cat /proc/<pid>/limits
cat /proc/sys/kernel/threads-max
cat /proc/sys/kernel/pid_max
ps -eLf | wc -l
ps -o pid,nlwp,cmd -p <pid>
```

`NLWP` is the count of lightweight processes/threads of the process in `ps` output. `ps -eLf` lists threads system-wide; numbers can change during the snapshot.

Counting threads of a specific JVM can also use:

```bash
ls -1 /proc/<pid>/task | wc -l
```

The `/proc/<pid>/task` directory holds one entry for each task/thread in the process's thread group.

## 14. `RLIMIT_NPROC` and `EAGAIN` Errors

`RLIMIT_NPROC` caps tasks per real UID. When a process calls `fork()` or `clone()` to spawn a new process/thread and exceeds the limit, the kernel typically returns `EAGAIN`.

Inspect soft/hard limits of the running process via `/proc/<pid>/limits`. `ulimit -u` in a shell reflects only the current shell and children spawned from it; systemd services or containers may have different configurations.

Do not confuse `RLIMIT_NPROC` with `RLIMIT_NOFILE`: one limits task count, the other limits FD count. Raising one does not fix failures caused by the other.

## 15. Cgroup `pids` Controller

Containers can be bounded on task count by the cgroup `pids` controller. On cgroup v2, common files include:

```bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
```

`pids.current` shows the current number of tasks in the cgroup; `pids.max` shows the limit or `max`; `pids.events` can record how many times the limit (`max`) was hit. Actual paths depend on cgroup mounts and container runtimes; in nested hierarchies, locate the cgroup of the exact process.

Cgroup `pids` limits count tasks/threads, not just the process leader. A single JVM with many platform threads can hit the `pids` limit despite having only one process.

## 16. systemd `TasksMax` and `LimitNOFILE`

For services managed by systemd, two settings commonly need review:

- `LimitNOFILE=` sets soft/hard open-file limits for the service.
- `TasksMax=` limits the number of tasks in the service cgroup, including threads.

Example unit override:

```ini
[Service]
LimitNOFILE=65536
TasksMax=4096
```

These are illustrative values, not default recommendations. After modifying unit configuration, reload systemd and restart the service so the new process inherits the limits. Verify actual values via `/proc/<pid>/limits` and cgroup `pids.max`; do not rely solely on reading the unit file.

Check configuration/runtime:

```bash
systemctl show my-service -p LimitNOFILE -p TasksMax
systemctl cat my-service
```

## 17. Docker and Container Runtimes

Docker can configure per-container ulimits and PID limits:

```bash
docker run --ulimit nofile=65536:65536 --pids-limit=4096 my-image
```

`--ulimit nofile=soft:hard` sets `RLIMIT_NOFILE` inherited by processes in the container; `--pids-limit` configures the `pids` controller for the container. Values must align with node limits and concurrent container counts.

Containers do not isolate every kernel resource completely. Node-wide file handles, kernel thread capacity, ephemeral ports, and certain network resources remain shared resources. Cgroup memory/pids and `RLIMIT_NOFILE` are distinct limit layers.

## 18. Kubernetes: Pod PID Limits and `nofile`

Kubernetes does not provide a portable field in Pod `securityContext` to set arbitrary `RLIMIT_NOFILE` values for containers. `RLIMIT_NOFILE` is typically provided by container runtime/node configuration and inherited by processes at startup.

Kubelet provides `podPidsLimit` to enforce a PID/task limit per pod on a node; values and configuration depend on version/kubelet setup. This is a node/kubelet setting, not a standard `ulimit` field in a Pod manifest.

For Kubernetes workloads:

- Check kubelet `podPidsLimit` and cgroup `pids` files of the exact pod/container.
- Check `nofile` limits in `/proc/<pid>/limits` of the running JVM.
- Check systemd/container runtime node configuration.
- Sum tasks/FDs across all containers and the node, not just one JVM.
- Do not assume increasing `resources.limits.memory` raises `pids.max` or `RLIMIT_NOFILE`.

## 19. JVM Platform Threads and Native Memory

Java platform threads typically map to native OS threads. Each thread requires a kernel task structure, native stack/address space, TLS, and runtime bookkeeping. Consequently, creating too many platform threads can hit both `pids` limits and memory limits.

Thread stacks are configured via `-Xss` or equivalent options. Example:

```bash
java -Xss512k -jar app.jar
```

Stack size affects native memory/virtual address space per platform thread. Do not naively assume every `-Xss` byte becomes immediately resident in RSS: actual commit depends on OS/JVM and stack depth used. Still, thread count times stack reservation remains a key element of native memory planning.

## 20. Estimating Thread Capacity

A rough model:

\[
T_{total} = T_{JVM} + T_{request} + T_{scheduler} + T_{client} + T_{GC/JIT} + T_{native}
\]

Include threads from frameworks, HTTP clients/event loops, JDBC drivers, schedulers, monitoring agents, GC/JIT, and native libraries. Do not count only threads created by application code.

Approximate native stack reservation can be examined as:

\[
M_{stack,reserved} \approx T_{platform} \times Xss
\]

This is an address-space/stack reservation estimate, not exact RSS. Account for native overhead, guard pages, thread-local storage, and memory of other subsystems; measure with Native Memory Tracking or OS metrics when needed.

## 21. `OutOfMemoryError: unable to create native thread`

This message does not necessarily mean the Java heap is full. Common causes include:

- Cgroup `pids.max` or systemd `TasksMax` reached.
- Per-UID `RLIMIT_NPROC` reached.
- Kernel `threads-max` or PID allocation pressure.
- Insufficient container/node memory for native thread stacks and metadata.
- Fragmented address space or address space limits.
- Thread leaks or unbounded thread pools.
- `-Xss` too large relative to expected thread count.

When hitting this error, collect thread count, `/proc/<pid>/limits`, `pids.current`/`max`, container memory/RSS, JVM heap, and native memory together. Raising `-Xmx` can worsen the situation by taking memory needed for native stacks.

## 22. Thread Leaks and How to Prevent Them

Thread leaks occur when threads are created without terminating after work finishes:

- Spawning a new thread per request or retry.
- Executors not shut down when components/services stop.
- Schedulers creating repeating tasks without cancellation.
- Blocking I/O without timeouts leaving workers stuck.
- Threads holding contexts/classloaders so they cannot be reclaimed.
- Clients creating new event loops/executors on each initialization.

Prefer bounded executors, thread pools with lifecycle owners, timeouts on blocking I/O, cancellation, and graceful shutdown. Do not use unbounded cached thread pools for workloads that can grow arbitrarily.

## 23. Virtual Threads Do Not Eliminate OS Limits

Virtual threads do not correspond to dedicated native OS threads throughout their lifetime. The JVM multiplexes many virtual threads onto a set of platform carrier threads. This helps scale blocking I/O workloads, yet does not eliminate limits on:

- File descriptors and sockets.
- Database/HTTP connection pools.
- Heap, direct memory, and payload buffers.
- CPU quota and downstream concurrency.
- Native carrier threads and scheduler resources.

Virtual threads blocked on I/O can yield their carriers per runtime behavior. Certain native/foreign calls or unmountable operations may still pin carriers depending on JDK version/runtime; exact behavior varies by JDK. Monitor both virtual thread counts and carrier/platform thread counts; traditional `ThreadMXBean` primarily observes platform threads.

Do not spawn unbounded virtual tasks holding large payloads or waiting on tiny connection pools. Admission control, bounded queues/bytes, and deadlines remain essential.

## 24. Java Diagnostics for Threads

The JVM can report platform thread counts:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
System.out.println("live=" + bean.getThreadCount());
System.out.println("peak=" + bean.getPeakThreadCount());
System.out.println("daemon=" + bean.getDaemonThreadCount());
```

To inspect stack traces:

```bash
jcmd <pid> Thread.print
jstack <pid>
```

Thread dumps help detect blocked threads, deadlocks, pool starvation, and thread names by subsystem. Capture multiple dumps spaced over time to separate progressing threads from stuck threads.

## 25. Native Memory Tracking

Native Memory Tracking (NMT) can help categorize JVM-managed native memory. It must be enabled at JVM startup, for example:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Afterward:

```bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

NMT incurs overhead and does not track all native memory allocated by third-party libraries or the kernel. Combine NMT with RSS, cgroup memory, thread counts, and allocator/client metrics; do not treat NMT as the absolute total memory of the process.

## 26. Diagnosing FD Leaks

Suggested procedure:

1. Read `Max open files` in `/proc/<pid>/limits`.
2. Count `/proc/<pid>/fd` and run `lsof -nP -p <pid>`.
3. Group FDs by sockets, pipes, files, deleted files, and event descriptors.
4. Take repeated snapshots to see which group grows over time.
5. Cross-check sockets with `ss -tanp`, connection pool metrics, and request rate.
6. Inspect file/stream/socket close paths on exceptions, timeouts, and cancellations.
7. Check client/pool lifecycles, log rotation, and subprocesses.
8. After fixing, verify FD count stabilizes under sustained load tests.

A high FD count is not automatically a leak: a service holding many keep-alive connections can have a high yet stable count. Suspicious signs are counts growing steadily without matching workload/connection growth, or FDs failing to drop after workload ends.

## 27. Diagnosing Process/Thread Limits

1. Retrieve the JVM's thread count via `ps -o nlwp` or `/proc/<pid>/task`.
2. Read `Max processes` in `/proc/<pid>/limits` to check `RLIMIT_NPROC`.
3. Inspect `pids.current`, `pids.max`, and `pids.events` in the cgroup.
4. Inspect systemd `TasksMax` if applicable.
5. Inspect `kernel.threads-max` and `kernel.pid_max` on the node.
6. Inspect thread dumps to classify pool, scheduler, client, blocked, and leaked threads.
7. Measure heap, RSS, native memory, and `-Xss`.
8. Determine whether thread growth correlates with request/connection load.
9. Bound executors, fix thread lifecycles, or adjust caps once the capacity model is confirmed.

Do not raise `TasksMax` or `RLIMIT_NPROC` before resolving a thread leak; raising limits may merely postpone the outage and overload the node.

## 28. Symptom and Limit-Layer Table

| Symptom | Likely involvement | Where to check first |
|---|---|---|
| `Too many open files` | `RLIMIT_NOFILE` / `EMFILE` | `/proc/<pid>/limits`, FD count |
| `ENFILE` | System-wide file table | `file-nr`, `file-max` |
| `unable to create native thread` | pids, NPROC, native memory, thread leak | `pids.current`/`max`, limits, thread count, RSS |
| `fork/clone EAGAIN` | NPROC, pids cgroup, kernel task capacity | limits, `pids.events`, `threads-max` |
| Cannot accept new connections | FD exhaustion, listen backlog, socket/resource pressure | FD count, `ss`, server metrics |
| Low CPU yet requests wait | Connection pools, blocked threads, downstream | Thread dumps, pool pending, queue age |
| Heap remains yet process `OOMKilled` | Container memory/native memory | cgroup memory, RSS, NMT, stack count |
| FDs rise after deploy/rotation | Client/log/file lifecycles | `lsof`, deleted files, close paths |

## 29. Sizing Limits Is Not Picking the Largest Possible Number

When setting limits, balance:

- Peak concurrent inbound/outbound sockets.
- Total pool max sizes per replica and across the fleet.
- File I/O, logs, temp files, and diagnostic headroom.
- Platform thread budgets and native stack memory.
- Cgroup pids/memory limits and node capacity.
- Replica count, rollout surge, and autoscaling maximum.
- Shared UIDs affecting `RLIMIT_NPROC`.

Limits that are too low cause premature errors; limits that are too high let one process exhaust node resources and impact other workloads. Every limit needs an owner, capacity rationale, alert threshold, and load test.

### Calculating Across the Fleet

If each replica has `P` connections and the service runs `N` replicas, total connections can approach `N × P`, plus other processes hitting the same dependency. Similarly, per-pod `TasksMax`/`pids` caps do not guarantee the node has enough total task capacity when many pods grow threads concurrently.

Include rollout surge and autoscaling max in capacity plans, not just steady-state replicas.

## 30. Changing Limits Safely

Before raising limits:

1. Identify the exact layer being hit: per-process, per-UID, cgroup, system-wide, or native memory.
2. Check for leaks and resource lifecycle bugs first.
3. Calculate capacity for peaks, replica counts, and headroom.
4. Verify parent cgroup/systemd/kernel hard caps permit the change.
5. Apply changes at the proper owner layer: systemd, container runtime, kubelet/node, or kernel.
6. Restart the process if limits are inherited only at launch.
7. Re-read limits from the running process and actual cgroups.
8. Load test and watch FD/thread/RSS/pool wait/error rates.

Do not merely run `ulimit` in a terminal and assume a running service receives the new limit. Resource limits are typically inherited at process creation; changing the current shell does not retroactively update a running JVM.

## 31. How Does Windows Differ from Linux?

Windows does not use POSIX file descriptors under the same model. Processes work with kernel handles; socket handles and file handles have different APIs/limits from Linux. Diagnosis typically uses Process Explorer, Resource Monitor, PowerShell, and Windows performance counters.

Lifecycle principles remain identical: handles must be closed/disposed, threads still consume stacks/native memory, and sockets/connections still require caps. Do not apply `ulimit`, `/proc`, or Linux cgroup commands directly on Windows.

## 32. Observability and Alerting

Track both usage and limits:

| Metric | Meaning |
|---|---|
| Open FD count / soft limit | Process descriptor usage |
| System file handles / `file-max` | Node-wide file handle pressure |
| Socket count by state | Inbound/outbound connections and `TIME_WAIT`/`ESTABLISHED` |
| Connection pool active/idle/pending | Client resource pressure |
| Live/peak platform threads | JVM thread usage |
| Cgroup `pids` current/max | Task count in container/pod |
| `RLIMIT_NPROC` usage context | Quota per UID/process context |
| Native stack / NMT categories | Off-heap memory tied to threads |
| RSS / cgroup memory | Actual process/container memory |
| Thread creation failures | Native thread creation errors |
| FD open/close rate | Resource churn or leaks |

Alert ahead of hard limits, such as sustained rises in FD utilization, `pids` utilization, or connection pool pending counts. Exact thresholds must reflect burst headroom and operational response time.

Do not use unbounded-cardinality metric labels like PID, FD number, socket ID, or full paths. Use normalized process/service, resource type, and reason labels.

## 33. Testing Limits and Cleanup

Tests should include:

1. Opening files/sockets up toward the soft FD limit in an isolated environment.
2. Verifying behavior when `EMFILE` occurs and cleanup after errors.
3. Driving system-wide FDs in a test node to verify `ENFILE` alerts/behavior if the environment allows.
4. Spawning platform threads in a controlled test to verify `pids`/`TasksMax` and native-memory headroom.
5. Testing `OutOfMemoryError: unable to create native thread` in a quota-limited test environment.
6. Restarting/rolling deploys to confirm old clients, sockets, and threads close cleanly.
7. Testing timeouts/cancellations while files/sockets are active.
8. Testing log rotation and subprocess FD inheritance.
9. Verifying pool sizing under autoscaling and rollout surge.
10. Confirming FD/thread counts return to baseline after workloads end.

Do not run exhaustion tests on production nodes serving live traffic. Use isolated containers/VMs with hard test caps.

## 34. Consolidated Procedure When the JVM Cannot Open FDs or Spawn Threads

1. Classify the error: `EMFILE`, `ENFILE`, `EAGAIN`, native-thread OOM, or container `OOMKilled`.
2. Record PID, container/pod, UID, and timestamp.
3. Read `/proc/<pid>/limits` and FD/thread counts.
4. Check system-wide `file-nr`/`file-max` and `threads-max` when errors are node-wide.
5. Check cgroup `pids.current`/`max`/`events` and memory limits.
6. For FDs, use `lsof`, `/proc/<pid>/fd`, and `ss` to identify long-held resources.
7. For threads, use `jcmd Thread.print`, `ThreadMXBean`, and NMT if enabled.
8. Cross-check pool sizes, queue depth, retries, connection churn, and autoscaling.
9. Fix leaks or reduce concurrency/resource hold times before raising limits.
10. Adjust limits at the proper layer, restart if needed, and verify runtime values.
11. Re-run load tests with headroom, bursts, and failure scenarios.

## 35. Key Takeaways

- An FD is an entry in a process's descriptor table; files, sockets, pipes, and many native resources can consume FDs.
- `RLIMIT_NOFILE` is the per-process soft/hard limit; `EMFILE` typically indicates a process hit its limit, while `ENFILE` indicates system-wide file handle exhaustion.
- `fs.file-max` and `fs.nr_open` are kernel-level settings distinct from `RLIMIT_NOFILE`.
- Pool max sizes must be summed together with inbound sockets, files, logs, and runtime descriptors.
- Java must close streams, channels, sockets, and response bodies per ownership; do not rely on GC to free FDs promptly.
- `RLIMIT_NPROC` on Linux counts tasks/threads per real UID; `pids.max` caps tasks within a cgroup.
- `kernel.threads-max`, `kernel.pid_max`, systemd `TasksMax`, and cgroup `pids` are distinct limit layers.
- Platform threads consume native OS threads and stacks; `-Xss` affects stack reservation, not necessarily full RSS immediately.
- `OutOfMemoryError: unable to create native thread` can stem from `pids` quota, NPROC, native memory, or thread leaks, not necessarily a full heap.
- Virtual threads reduce the need for one native thread per task, yet do not increase FDs, sockets, connection pools, or downstream capacity.
- Verify limits from the running process/container rather than inferring from terminal shells or unapplied configuration files.
- Raise limits only after ruling out leaks and verifying the node/container has headroom.

File descriptor and process/thread limits are OS-level guardrails that the JVM must obey. By understanding each limit layer, budgeting across replicas and resource pools, closing resources deterministically, and monitoring FDs/threads/native memory, services can prevent descriptor or task-slot exhaustion before it escalates into container-wide outages.
