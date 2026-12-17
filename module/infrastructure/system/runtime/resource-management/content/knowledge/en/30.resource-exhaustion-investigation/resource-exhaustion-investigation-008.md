# Investigating Rising File Descriptors, Long-Lived Sockets, and Growing Direct Memory

When a long-running JVM service shows steadily increasing file descriptors (FDs), open sockets, or direct memory, you must determine which resource is actually being retained and which component owns its lifecycle. These three signals are related yet distinct: a socket usually consumes one FD in the process, whereas direct memory is native memory managed by Java through buffers or allocators; they may rise together due to hung requests, or rise independently.

A dashboard showing only rising open FDs, rising TCP connections, or rising RSS is insufficient to prove a leak. HTTP keep-alive, connection pools, TLS, DNS, file watchers, logging, memory mapping, direct buffer pools, and higher traffic can all legitimately raise these numbers. You must establish baselines, classify the resource, observe trends after traffic drops, and link the resource to a specific owner and lifecycle.

Within **RUNTIME_RESOURCE_MANAGEMENT**, this lesson guides learners in investigating three signal groups: abnormal FD growth, long-lived sockets or sockets transitioning into abnormal TCP states, and growing direct/native memory. The focus is on collecting Linux, container, and JVM evidence; distinguishing leaks from intentional pooling/caching; fixing allocation/reclamation lifecycles; and verifying that resources stabilize after remediation.

## Learning Objectives

After this lesson, learners can:

- Distinguish file descriptors, sockets, TCP connections, connection pool leases, and in-flight requests.
- Distinguish FD leaks from legitimate socket increases due to traffic or keep-alive.
- Inspect process FDs via procfs, lsof, and process limits.
- Classify sockets by TCP state and remote endpoint using ss.
- Explain CLOSE_WAIT, TIME_WAIT, ESTABLISHED, SYN_SENT, and FIN_WAIT.
- Read BufferPoolMXBean to monitor direct buffer count, memory used, and total capacity.
- Distinguish Java heap, direct buffer memory, native memory, RSS, and cgroup memory.
- Use Native Memory Tracking (NMT), JFR, and JVM diagnostics within their proper scope.
- Investigate DirectByteBuffer, JNI/native allocations, and pooled allocators.
- Audit ownership, close/release paths, and cancellation in Java/Netty.
- Design baselines, hypotheses, before/after measurements, and remediation verification criteria.
- Write incident runbooks to reduce risk when FDs or native memory approach limits.

## 1. Viewing the Three Resource Types Correctly

### 1.1. File Descriptors Are Process-Level Handles

On Linux, a file descriptor is an integer a process uses to reference an open file description or corresponding kernel resource. An FD can represent:

- Regular files, log files, and temporary files.
- TCP/UDP/Unix domain sockets.
- Pipes and FIFOs.
- Eventfds, epoll instances, and certain kernel objects.
- Devices or descriptors opened by native libraries.

FDs are a per-process resource governed by RLIMIT_NOFILE. One process can exhaust its FDs even while the node still has plenty of available FDs.

### 1.2. Sockets and TCP Connections

A socket is a communication endpoint. A connected TCP socket typically holds one FD in its owning process. However, socket count does not equal request count:

- HTTP/1.1 keep-alive reuses a single connection sequentially across multiple requests.
- HTTP/2 multiplexes multiple streams over a single TCP connection.
- A pool may hold idle sockets open.
- A listening socket does not correspond to a single request.
- Sockets in TIME_WAIT have usually already been closed by the process; the kernel retains that state to protect the TCP lifecycle, and it is no longer an open FD in the process.

Therefore, TCP entry counts from ss cannot be used as a substitute for process open FD counts.

### 1.3. Direct Memory and Native Memory

Direct ByteBuffers can hold memory outside the Java heap for more efficient I/O. The Java wrapper object representing the buffer resides on the heap, while the payload backing can reside in native memory.

Other sources of native memory include:

- JVM structures, Metaspace, and code cache.
- Thread stacks.
- JNI or native libraries.
- TLS, compression, database drivers, and networking libraries.
- Memory-mapped files.
- Framework-managed allocators/pools.

Growing direct memory is not necessarily Java heap growth. Growing RSS or cgroup memory alone is also insufficient to conclude direct buffers are leaking.

## 2. Baseline Before Investigating

Before restarting or changing pool limits, record within the same time window:

- Timestamp, PID, container, node, and replica.
- Request rate, in-flight requests, goodput, and p95/p99 latency.
- Current open FDs and RLIMIT_NOFILE.
- FDs by target type: socket, file, pipe, anon_inode, deleted file.
- Socket counts by TCP state and remote endpoint.
- Connection pool active, idle, pending acquire, and timeouts.
- Direct buffer count, memoryUsed, and totalCapacity.
- Heap used/committed/max, GC activity, and allocation rate.
- Process RSS, container memory.current/working set, and memory limit.
- JVM version, startup flags, NMT state, and framework allocator metrics.

### 2.1. Sampling Over Time

A single snapshot does not prove a leak. Take samples at multiple milestones:

1. After startup and warm-up.
2. After traffic stabilizes.
3. During peak load.
4. After traffic drops and in-flight work has drained.
5. After an idle period long enough for pool/cache cleanup to complete.

If a resource grows with requests and settles at a stable plateau, that may reflect pooling/caching. If it grows monotonically with cumulative processed requests and fails to drop after owners finish, investigate retention or leaks.

### 2.2. Using Deltas Instead of Totals Alone

For counters or gauges sampled over time, compare:

\[
\Delta FD = FD_{t_2} - FD_{t_1}
\]

\[
\Delta Direct = DirectMemory_{t_2} - DirectMemory_{t_1}
\]

Place deltas alongside traffic, pool activity, GC, and drain duration. Do not compare two samples from different PIDs without noting a process restart.

### 2.3. Preserving Evidence

Restarting a process usually frees FDs and native memory, but also erases ownership evidence. If the incident permits, collect:

- FD inventory and socket states.
- JVM metrics and NMT summary.
- Thread dumps/JFR if needed.
- Pool metrics and timeout/rejection logs.
- Container memory and cgroup data.

Only then restart or scale/recycle per the runbook. When facing imminent OOM or complete traffic loss, prioritize restoring the service per the system's incident procedure.

## 3. Investigating Open File Descriptors

### 3.1. Counting a Process's FDs

On Linux:

~~~bash
PID=12345
ls -1 /proc/$PID/fd | wc -l
cat /proc/$PID/limits
~~~

The Open files entry in proc limits displays the process soft/hard limits. Substitute the Java process PID inside the container or corresponding host PID.

If open FDs approach the soft limit, the application may receive Too many open files errors when opening new files or sockets. Hard limits and how the container runtime sets ulimit must also be verified.

In addition to per-process limits, check the node-wide file handle budget:

~~~bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
~~~

file-max is the system-wide file handle limit. file-nr contains three fields: allocated handles, free handles in the allocated pool (typically 0 on modern kernels), and maximum limit. This is a different scope from RLIMIT_NOFILE. If the node hits the global limit, multiple processes can fail even if no individual process reached its soft limit.

### 3.2. Seeing What FDs Point To

~~~bash
ls -l /proc/$PID/fd
lsof -nP -p $PID
~~~

Symlinks in procfs can reveal:

- File paths.
- Socket inodes.
- Pipe inodes.
- anon_inode or eventpoll.
- Files that were unlinked while the process still holds them open, typically shown as deleted.

lsof summarizes FDs by process, type, device, and name. Minimal containers may not have lsof installed; procfs remains the fundamental inspection source.

### 3.3. Grouping FDs

Do not count only the total. Classify by:

| Group | Examples | Investigation Direction |
|---|---|---|
| Regular file | Logs, temp files, uploads | Stream/reader/writer ownership, rotation |
| Socket | TCP, UDP, Unix sockets | Pools, peer state, close lifecycle |
| Pipe | Process pipes, subprocesses | Process lifecycle and stream draining |
| anon_inode | eventpoll, eventfd | Selector/event loop/library ownership |
| Deleted file | Unlinked logs/temp files | Process still holds FD, rotation/reopen |
| Device/other | Devices or native handles | Native libraries and cleanup APIs |

### 3.4. Deleted-But-Open Files

Deleting a file from the filesystem does not reclaim disk space if a process still keeps an FD open to it. lsof may display the filename tagged with deleted. This is a common reason disk usage stays high even when files no longer appear in directory listings.

Check:

- Does log rotation require the process to reopen the file?
- Do writers hold onto old streams after rotation?
- Are temp files closed before unlinking?
- Are live memory mappings holding the file mapping?

Do not treat file deletion or restarts as a lifecycle fix. Fix the owner to close descriptors and reopen files at the right time.

### 3.5. FD Count Over Time

Track open FDs for the same PID. When a process restarts, the PID may change and the count drops low; correlate with process start time or container identity so a restart is not mistaken for a resolved leak.

An FD leak typically has a clear signature: open FDs grow with the number of completed operations and do not return to baseline after operations finish. Socket pools or file watchers may grow with load yet stabilize at a bounded plateau.

## 4. Investigating Sockets and TCP States

### 4.1. Listing Sockets

~~~bash
ss -s
ss -tanp
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
~~~

ss displays socket states, local/peer addresses, ports, queues, and process mappings where permissions suffice. For UDP or Unix sockets, use appropriate flags and inspect separately because TCP states do not apply.

### 4.2. ESTABLISHED

ESTABLISHED is an active TCP connection. Many ESTABLISHED connections can be valid when:

- HTTP keep-alive pools retain idle connections.
- The service communicates with many downstreams.
- HTTP/2 uses a few long-lived connections with many streams.
- WebSockets or streaming connections require long lifetimes.

Compare ESTABLISHED count against pool max, active/idle counts, remote endpoints, request concurrency, and traffic. If connections exceed pool max or fail to drop after draining, inspect socket creation/close paths.

### 4.3. CLOSE_WAIT

CLOSE_WAIT occurs when the peer has sent FIN and the kernel notified the application that the remote side closed the connection; the local application has not yet closed its own socket. A large, persistent CLOSE_WAIT count usually points to code failing to close sockets or finish cleanup upon peer disconnect.

Check:

- Are HTTP responses/bodies fully consumed or closed?
- Are client response streams closed in finally/try-with-resources?
- Do cancellations or timeouts reach the socket owner?
- Do exception paths skip closing?
- Does a pool retain leases after requests complete?

CLOSE_WAIT is a signal to find the local owner. Raising timeouts or raising FD limits does not fix the cause.

### 4.4. TIME_WAIT

TIME_WAIT typically appears on the side that actively closed the TCP connection. The kernel holds this state for a TCP-defined interval to handle delayed segments and ensure safe tuple reuse.

High TIME_WAIT can reflect connection churn: the application repeatedly opens/closes outbound sockets instead of reusing a pool. However, TIME_WAIT is no longer an open FD inside the process once closed; do not add it to open FD counts as though the process still holds the socket.

Investigate:

- Is a new client/connection pool being created per request?
- Is keep-alive disabled or are response bodies left unconsumed?
- Do retries open bursts of new connections?
- Does DNS/service discovery continuously rotate endpoints?
- Are ephemeral port ranges and NAT/conntrack capacities under pressure?

### 4.5. SYN_SENT and SYN_RECV

SYN_SENT can grow when clients open many connections whose handshakes have not completed. Causes include unresponsive remote endpoints, network paths, firewalls, connection storms, or server-side backlogs.

SYN_RECV on a server indicates connections in the handshake phase. Sharp spikes may relate to backlogs/traffic bursts or network behavior. This is not evidence of a JVM-specific FD leak.

### 4.6. FIN_WAIT and LAST_ACK

FIN_WAIT relates to the TCP close handshake. If it persists abnormally long, inspect peer behavior, network paths, and how the application closes sockets. LAST_ACK indicates the endpoint is waiting for the final ACK after sending FIN.

Do not handle these states by killing connections en masse before understanding peers and lifecycles; doing so can trigger retry storms or dropped requests.

### 4.7. Queues and Socket Memory

ss can display Recv-Q/Send-Q and memory details depending on options/kernel. Large queues can indicate slow application reads/writes or peers not receiving data. Socket memory also contributes to kernel/container accounting depending on the environment.

Distinguish:

- Many sockets each holding little data.
- Few sockets with large Send-Q/Recv-Q.
- Sockets kept long due to valid keep-alive.
- Sockets held open because request/response bodies were never consumed or closed.

## 5. Separating FD Leaks, Socket Churn, and Connection Pooling

| Signal | FD Leak | Socket Churn | Pooled Connections |
|---|---|---|---|
| Open FDs | Rises and does not drop | May fluctuate | Rises to a plateau |
| TIME_WAIT | Not primary indicator | Often rises | Typically lower with good reuse |
| CLOSE_WAIT | May rise if local fails to close | Not necessarily | May rise if response lifecycle breaks |
| Pool metrics | May diverge from sockets | High create/close rate | Active/idle within bounds |
| After load drops | FDs stay high | TIME_WAIT decays per TCP timeout | Idle pool stabilizes or evicts |

Common patterns:

- FDs rise, sockets do not: inspect files, pipes, eventfds, deleted files, and native libraries.
- ESTABLISHED sockets rise alongside pool active: may be valid load/concurrency growth.
- ESTABLISHED sockets rise while pool metrics do not: look for another client/pool, unpooled connections, or missing metrics.
- CLOSE_WAIT rises: inspect response/socket cleanup paths.
- TIME_WAIT rises, open FDs stay flat: suspect connection churn rather than an FD leak.
- FDs and direct memory rise together: look for long-held requests/streams, allocator retention, or missed cleanup; do not assume a single leak automatically.

## 6. Monitoring Direct Buffers with JVM Metrics

### 6.1. BufferPoolMXBean

The JVM provides BufferPoolMXBean for buffer pools such as direct and mapped. For the direct pool, three useful metrics are:

- count: number of buffers in the pool.
- memoryUsed: memory reported by the pool as currently in use.
- totalCapacity: total capacity of the buffers.

Accessible via ManagementFactory:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
        BufferPoolMXBean.class)) {
    System.out.printf(
        "pool=%s count=%d memoryUsed=%d totalCapacity=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getMemoryUsed(),
        pool.getTotalCapacity());
}
~~~

Track direct and mapped pools separately. memoryUsed is a buffer pool metric; it is not all process native memory and does not necessarily equal RSS.

Per the BufferPoolMXBean contract, some values may be -1 if the runtime does not supply the corresponding measurement. When exporting metrics, handle -1 as unavailable/unknown rather than recording negative memory or zero.

### 6.2. Reading Trends

If count and memoryUsed grow with traffic and then hit a plateau, the allocator may be retaining buffers for reuse. If memoryUsed keeps rising across load cycles and fails to drop after drain/cleanup, inspect reference retention, buffer ownership, or pool behavior.

totalCapacity and memoryUsed are not necessarily equal. A buffer may have a large capacity while only a fraction holds data; direct buffer memory accounting still relates to allocated capacity, not just active payload bytes.

### 6.3. JMX and Metric Export

Expose BufferPoolMXBean attributes via JMX or Micrometer/JMX exporter. Specify byte units explicitly and name metrics consistently. Build dashboards by pool name and instance, then aggregate by service.

Do not create high-cardinality labels by buffer identity or request ID. Count/byte metrics should be gauges; to measure allocation/free rates, instrument explicitly rather than taking deltas of a gauge and calling it a counter.

## 7. Direct Memory Differs from Heap and RSS

### 7.1. Java Heap

The heap holds Java objects, including wrappers like DirectByteBuffer and objects retaining references to buffers. A heap dump can locate the object graph retaining wrappers, but it does not contain the full native payload the way an on-heap byte array does.

### 7.2. Direct Buffer Memory

ByteBuffer.allocateDirect allocates memory off-heap. The wrapper and Cleaner/attachment hold metadata and reference lifecycles. Memory can be freed once the buffer becomes unreachable and cleanup runs, though cleanup timing is not synchronous with method return.

Do not rely on System.gc() as a resource management mechanism. GC may not run immediately, and forcing GC does not replace explicit ownership/close/release.

### 7.3. MaxDirectMemorySize

The `-XX:MaxDirectMemorySize` flag can cap direct buffer memory managed by corresponding JDK APIs/implementations. Verify the specific JDK and runtime defaults; do not assume this flag caps all native allocations.

It does not cap arbitrary JNI mallocs, all third-party allocators, total Metaspace, thread stacks, or total RSS. If the container memory limit sits too close to Xmx plus direct memory cap, the process can still OOM from other native areas.

### 7.4. RSS and Cgroup Memory

RSS reflects resident pages of the process; cgroup memory may additionally account file cache, kernel memory, or shared usage depending on version/configuration. Some native allocations may not yet be resident or may follow different accounting.

Compare simultaneously:

- Heap used/committed.
- Direct buffer memoryUsed.
- Mapped buffer metrics.
- NMT categories.
- Process RSS.
- Cgroup memory.current/working set.

If RSS climbs while heap and direct pools remain flat, expand the investigation to native libraries, thread stacks, mmap, allocator pools, and page cache.

## 8. Native Memory Tracking

### 8.1. Enabling NMT

Native Memory Tracking must be enabled at JVM startup. Example:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Detail mode provides more granularity but can carry higher overhead. Pick the level needed and benchmark overhead in an appropriate environment. NMT cannot be fully enabled after the JVM is already running.

### 8.2. Taking a Summary

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

To compare changes, take a baseline and then view the diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Run baseline at a stable point, then take diff in the same process after a defined load/idle period.

### 8.3. What Does NMT Show?

NMT classifies JVM-tracked memory regions such as Java Heap, Class/Metaspace, Thread, Code, GC, Compiler, and Internal. Results help detect growing JVM native categories and separate them from heap.

NMT is not a profiler covering every malloc in every third-party native library. Not seeing an allocation in NMT does not prove that allocation does not exist.

### 8.4. Combining NMT with BufferPoolMXBean

If direct buffer memory climbs and the related NMT category climbs as well, use both sources to cross-check the trend. If BufferPoolMXBean climbs while NMT does not fully explain it, that may reflect tracking scope or JDK implementation; continue checking allocator/framework metrics and RSS.

If NMT native categories climb while the direct buffer pool stays flat, investigate thread stacks, class metadata, code cache, GC, JNI, or native libraries.

## 9. JFR, Heap Dumps, and Supplementary Tools

### 9.1. Java Flight Recorder

JFR is useful for observing heap allocations, GC, thread activity, socket I/O, and JVM events over time. It helps connect workloads with Java activity, but does not replace FD inventories or native allocator profiling.

Example starting a time-bounded recording:

~~~bash
jcmd <pid> JFR.start name=resource-investigation settings=profile duration=120s filename=/tmp/resource-investigation.jfr
~~~

Check syntax and file write permissions for the running JDK. Profile recordings have overhead; tune duration/settings and run in permitted environments.

### 9.2. Heap Dump

Heap dumps help identify objects retaining DirectByteBuffer wrappers, channels, streams, or request contexts. They do not contain full native memory payloads and do not show allocations made directly through JNI.

Look for:

- Many still-reachable DirectByteBuffer wrappers.
- Reference chains from caches, queues, sessions, or request objects.
- Attachments/parent buffers retaining backing memory regions.
- Unclosed streams/channels and the object graph holding them.

Heap dumps can be large and cause pauses/IO; capture only per incident procedure and store securely.

### 9.3. OS-Level Profiling

When RSS grows and JVM metrics do not explain it, use native profiling tools suited to the OS/kernel and operational permissions. Inspect process maps/smaps, allocator statistics, or a profiler capable of tracking native allocations.

Do not conclude from a single pmap command or RSS snapshot. Compare the same PID over time and distinguish anonymous memory, file-backed mappings, shared pages, and thread stacks.

## 10. Investigating DirectByteBuffer and Java Resource Lifecycles

### 10.1. allocateDirect

ByteBuffer.allocateDirect allocates off-heap memory. If code continuously creates direct buffers and holds references in collections, queues, caches, or callbacks, memory cannot be reclaimed.

Check:

- Is a new buffer allocated for every request?
- Are buffers cached without eviction/maximum bytes?
- Do queues hold ByteBuffers after requests finish?
- Do slices/duplicates retain larger backing buffers than expected?
- Are references retained in async callbacks or retry state?

### 10.2. Channels and Streams

FileChannel, SocketChannel, InputStream, OutputStream, and HTTP response bodies need clear ownership. Use try-with-resources for resources implementing AutoCloseable:

~~~java
try (var channel = java.nio.channels.FileChannel.open(path)) {
    // Read or write using the channel.
}
~~~

Ensure close runs across normal paths, exception paths, and cancellations. If ownership transfers to another component, explicitly document which component is responsible for closing.

### 10.3. ByteBuffer Is Not AutoCloseable

Standard direct ByteBuffers do not provide a universal close() like streams/channels. Do not assume try-with-resources releases a ByteBuffer's backing memory. Manage them via reference lifetimes, bounded pools, or allocators with explicit release APIs.

Avoid relying on internal/unsupported cleaner APIs as a default solution. When deterministic release is required, use abstractions whose cleanup contract is supported by the library/JDK in use.

### 10.4. Slice and Duplicate

slice/duplicate creates views that can share backing memory with the original buffer. A small view can keep an entire large allocation alive longer than intended. If storing views in long-lived caches/queues, check parent/backing buffer retention.

### 10.5. Cancellation and Timeouts

A request timeout does not automatically close every resource. On timeout:

- Stop reading further input.
- Cancel running operations if APIs support it.
- Close response bodies/channels/sockets per ownership.
- Cancel timers/callbacks/subscriptions.
- Release allocator buffers or permits.
- Do not let async continuations hold references indefinitely.

Verify cancellation propagation from the HTTP request through service calls, executors, and downstream clients.

## 11. Netty and Reference-Counted Allocators

Some networking frameworks use pooled direct memory and reference counting. Lifecycles then differ from standard ByteBuffers.

### 11.1. retain/release

With reference-counted buffers, each retain increments the reference count and each corresponding release must decrement it once. When the reference count hits zero, the allocator can reuse or free the memory region.

Check:

- Does every retain have a matching release?
- Is ownership passed cleanly through the pipeline?
- Do exception/cancel paths release buffers?
- Is there double-release or use-after-release?
- Do async callbacks retain buffers after the framework already released them?

### 11.2. Leak Detector

Netty provides ResourceLeakDetector with varying inspection levels. Use elevated levels in tests/staging or controlled investigations; detailed modes can add overhead. Leak logs must be read alongside allocation/last-access hints and ownership flows.

Do not leave expensive detection modes enabled across all production instances indefinitely without evaluating overhead.

### 11.3. Pooled Allocators Do Not Mean Leaks

A pooled allocator may retain allocated memory for reuse. RSS/direct memory may stay at a plateau after traffic drops instead of returning immediately to the OS. Inspect allocator active/used/arena/chunk metrics and leak detectors before concluding a leak.

A pool must still have appropriate bounds/eviction. If pooled memory grows unboundedly with workload or exceeds budget, investigate pool configuration, fragmentation, and allocation patterns.

## 12. JNI and Native Libraries

### 12.1. Native Allocations Without Clear Java Owners

JNI or native libraries can allocate via malloc or custom allocators. Without matching free/destroy calls, RSS grows even while heap and direct buffer pools stay stable.

Inspect API lifecycles:

- Does create/open pair with destroy/close/free?
- Do Java objects have Cleaner/finalizer fallbacks or explicit close contracts?
- Are native handles tracked and closed on exceptions?
- Do callbacks/native threads retain objects or buffers?
- Does the library maintain bounded native caches/pools?

### 12.2. Cleaners and Finalization

Cleaners/finalization serve as fallbacks for certain resources and should not replace explicit close. Cleanup timing depends on GC/implementation and is not guaranteed to meet timely reclamation needs under resource scarcity.

### 12.3. Native Memory Outside NMT

If NMT does not explain growing RSS, inspect native allocator metrics, JNI wrappers, library-specific stats, and OS process mappings. Record library versions and recent changes to narrow down regressions.

## 13. Correlating FDs, Sockets, and Direct Memory

### 13.1. All Three Rising Together

A single request/stream can simultaneously hold a socket, response body, and direct buffer. If consumers are slow or cancellation fails to propagate, FDs, sockets, and direct memory can all grow together.

Trace a request lifecycle:

1. Socket is created or leased from a pool.
2. Response/body or stream is opened.
3. Buffer is allocated/retained.
4. Consumer reads or writes.
5. Operation completes, times out, or cancels.
6. Socket/body is closed/released.
7. Buffer reference or ref count is released.

Locate which lifecycle step is skipped or abnormally delayed.

### 13.2. FDs Rising, Direct Memory Stable

Prioritize FD classification: files, deleted files, pipes, eventfds, and sockets. If sockets are not growing, inspect log writers, temp files, file watchers, subprocesses, or native handles.

### 13.3. Sockets Rising, FDs Rising, Direct Memory Stable

Check connection pool creation, keep-alive, CLOSE_WAIT, connection churn, and retries. A new pool may be created per request or response bodies may go unconsumed/unclosed.

### 13.4. Direct Memory/RSS Rising, FDs Stable

Check direct buffer retention, pooled allocators, JNI/native allocations, mmap, and thread stacks. Compare BufferPoolMXBean against NMT and process mappings.

### 13.5. Heap Rising While Direct Memory Is Stable

Check Java object retention, queues/caches, response body wrappers, ByteBuffer wrappers, request contexts, and GC behavior. Rising heap may be retaining direct buffer wrappers, though native payloads represent the larger memory footprint.

## 14. Hypothesis-Driven Investigation Workflow

### Step 1: Confirm Which Resource Limit Is Being Approached

Determine process FD soft limit, container memory limit, node pressure, direct memory cap if any, and socket/connection counts. Record current levels and growth rates.

### Step 2: Determine Scope

Compare across replicas:

- Is one Pod growing or are all Pods growing?
- Only one node/zone or the entire fleet?
- Only after a rollout/version change or tied to traffic?
- Only one downstream endpoint or all of them?

One anomalous Pod suggests a local leak, traffic skew, or node issue.

### Step 3: Classify Resources

FD inventory, TCP states, BufferPoolMXBean, and NMT form the initial picture. Never merge socket counts into FD counts or direct memory into heap.

### Step 4: Connect Resources to Owners

Locate the responsible class, pool, client, channel, stream, allocator, JNI library, or subsystem. Use thread dumps, JFR, heap dumps, and library metrics depending on the hypothesis.

### Step 5: Audit Lifecycles

Inspect success, exception, timeout, retry, cancellation, shutdown, and scale-in paths. Verify resources are closed/released by the proper owner.

### Step 6: Check Load and Pool Policies

Correlate peak traffic, concurrency, pool max, idle timeout, eviction, buffer caches, queue capacities, and payload sizes. Healthy pools must have upper bounds and plateaus.

### Step 7: Apply a Small Fix, Re-Measure

Change one factor at a time: close paths, pool caps, timeouts, cancellation, allocator limits, or connection reuse. Canary or run controlled load tests before wide rollout.

### Step 8: Confirm Recovery

After load drops and work drains:

- Open FDs return to the expected plateau.
- CLOSE_WAIT stops accumulating.
- ESTABLISHED connections stay within pool/traffic budgets.
- TIME_WAIT decays per TCP lifecycle.
- Direct buffer memory returns to a sensible plateau/allocator baseline.
- RSS/cgroup memory stops growing inexplicably.
- Error rate, p99, and pool waits stabilize.

## 15. Example: Rising FDs and CLOSE_WAIT After HTTP Calls

Suppose a JVM service's open FDs grow from 600 to 3500 during peak hours. ss shows CLOSE_WAIT rising steadily; connection pool active count does not rise proportionally.

Workflow:

1. Record PID, RLIMIT_NOFILE, and FD inventory.
2. Filter process sockets and group by peer/state.
3. Find that most CLOSE_WAIT sockets belong to a single remote API.
4. Inspect HTTP client code paths when response statuses are errors.
5. Discover error paths read headers and skip closing the response body.
6. Fix ownership with try-with-resources or proper close APIs.
7. Test success, non-2xx, timeout, retry, and cancellation paths.
8. Monitor CLOSE_WAIT and open FDs in a soak test.

If CLOSE_WAIT stops rising and FDs stabilize after drain, the hypothesis is supported. Do not just raise ulimit or recycle Pods and claim it fixed.

## 16. Example: High TIME_WAIT While Open FDs Stay Stable

A service opens many outbound TCP connections to one endpoint. Long-term open FDs do not grow, yet TIME_WAIT climbs sharply and ephemeral ports/NAT experience pressure.

Check:

- Is an HTTP client/pool being recreated per request?
- Is keep-alive disabled by client/proxy/server?
- Do retries create new connections?
- Are response bodies consumed to allow connection reuse?
- Does DNS or endpoint rotation churn the pool?

The fix is usually reusing clients/pools, closing responses properly, tuning keep-alive/lifetimes, and capping connection creation rate. Verify via new connections/second, TIME_WAIT trends, latency, and remote errors.

## 17. Example: Growing Direct Memory While Heap Stays Stable

Suppose post-GC heap used remains near 1 GiB, yet BufferPoolMXBean direct memory climbs from 300 MiB to 2.5 GiB and container RSS rises accordingly.

Workflow:

1. Record count, memoryUsed, and totalCapacity of the direct pool.
2. Inspect allocator/framework metrics if available.
3. Use NMT baseline/diff to inspect JVM native categories.
4. Take a controlled heap dump to locate reachable DirectByteBuffer wrappers.
5. Trace reference chains back to queues, caches, or async callbacks.
6. Check whether buffers are released/evicted when tasks cancel or finish.
7. Run fixed load followed by idle to see whether direct memory plateaus or keeps growing.
8. Enforce byte budgets and cap pending work to protect the container.

If direct pool memory grows while reachable wrappers do not explain it, inspect pooled allocators, Cleaner timing, native libraries, and JDK reporting behavior. Do not conclude solely from a heap dump.

## 18. Reference Investigation Tools and Commands

| Target | Tool | Question |
|---|---|---|
| Count FDs | procfs, lsof | How many FDs does the process hold and of what types? |
| FD limit | /proc/PID/limits, ulimit | What are the soft/hard limits? |
| TCP states | ss | For which peers are ESTABLISHED/CLOSE_WAIT/TIME_WAIT rising? |
| Socket summary | ss -s | What are total TCP/UDP counts and state trends? |
| Direct buffers | BufferPoolMXBean/JMX | How are direct/mapped counts and bytes growing? |
| JVM native | jcmd VM.native_memory | Which native categories are growing? |
| JVM events | JFR | What anomalies appear in GC, allocations, threads, and sockets? |
| Object retention | Heap dump | Which objects/references retain wrappers or streams? |
| Container memory | cgroup metrics | Is RSS/working set approaching limits? |
| Native mappings | proc maps/smaps, native profiler | Which anonymous/file-backed mappings are growing? |

### 18.1. Sample Linux Commands

~~~bash
PID=12345

cat /proc/$PID/limits
ls -1 /proc/$PID/fd | wc -l
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
lsof -nP -p $PID
ss -s
ss -tanp
ss -tan state close-wait
ss -tan state time-wait
jcmd $PID VM.native_memory summary scale=MB
~~~

Commands may require running as the same user or root. In containers, PID namespaces and mount namespaces can make paths differ from the host. Run inside the target namespace or use a verified host PID.

## 19. Alerting and Dashboard Design

Monitor simultaneously:

- Open FDs / soft limit and FD growth rate.
- FDs by type and deleted-open file count.
- Socket counts by state and remote endpoint.
- CLOSE_WAIT count and socket age if observable.
- Connection pool active/idle/pending/acquire timeouts.
- Connection creation/close rates.
- Direct buffer count, memoryUsed, and totalCapacity.
- Mapped buffer metrics.
- Post-GC heap, allocation rate, GC pauses.
- NMT categories when enabled.
- RSS, cgroup memory.current/working set, and memory limit.

### 19.1. Ratio-Based Alerts

Example:

\[
FD_{\text{utilization}} =
\frac{FD_{\text{open}}}{FD_{\text{soft limit}}}
\]

Alerts should account for both headroom and growth rate. A process with 30% FD headroom remaining that grows by 500 FDs per minute may hit its limit soon.

### 19.2. Rate and Plateau Alerts

Do not alert simply because direct memory or socket count is large. A pool may have a high yet stable baseline. Alerting is more useful when:

- Resources grow continuously over a sufficiently long window.
- Resources fail to drop after traffic falls and work drains.
- CLOSE_WAIT grows persistently.
- FD utilization nears its limit.
- Direct memory approaches its cap or container memory limit.
- Pool pending/acquire timeouts rise alongside resource growth.

### 19.3. Aggregate and Per-Instance Views

Dashboards need both fleet totals and per-Pod drill-downs. Aggregates can mask one leaking replica if other replicas are low; per-Pod charts pinpoint outliers. Include restart count/PID start time to separate restart resets from real recovery.

## 20. Preventive Measures

### 20.1. Clear Ownership

Every file, stream, channel, socket, and response body has one owner responsible for closing it. Ownership transfers must be explicit and tested across exception/cancel paths.

### 20.2. Bounded Pools and Caches

Set max size, max bytes, idle timeouts, lifetimes, eviction, and backpressure for pools/caches. Never retain connections or direct buffers unboundedly just to avoid allocation.

### 20.3. Reuse Clients and Connections

Reuse HTTP clients, database pools, and channels appropriately per framework. Avoid creating clients/pools per request. Use keep-alive when aligned with server/proxy policies.

### 20.4. Timeouts and Cancellation

Set appropriate connect, read, response, acquire, and overall deadlines. Cancellation must reach stream/socket/buffer owners and release resources. Without propagation, timeouts only stop caller waiting.

### 20.5. Byte-Based Backpressure

Limit total pending bytes, not just task count. Use weighted semaphores or allocator budgets for large payloads and streaming. Cancel or reject new work once the budget is reached.

### 20.6. Direct Memory Budgets

Monitor direct buffer pools, set MaxDirectMemorySize when appropriate, cap allocators/queues, and leave headroom for other native memory. Never set the direct cap equal to all remaining container memory.

### 20.7. Soak and Lifecycle Testing

Run extended tests with steady traffic, spikes, timeouts, remote disconnects, cancellations, retries, and graceful shutdowns. Monitor FDs, socket states, direct memory, and RSS across multiple load cycles.

## 21. Incident Runbook

**1. Assess severity.** Are FDs near limit, container near OOM, requests failing, or connection storms occurring? If necessary, reduce traffic/scale per approved policy.

**2. Preserve evidence.** Record PID, limits, FD inventory, ss output, BufferPoolMXBean, NMT, RSS, and pool metrics.

**3. Classify.** Which FD types, which socket states, or which direct/native pools are growing?

**4. Isolate scope.** One Pod, one node, one remote peer, or the entire fleet?

**5. Formulate hypotheses.** Ownership leak, unbounded pool, churn, unpropagated cancellation, native allocator, or traffic skew.

**6. Mitigate safely.** Reduce concurrency, close/drain properly, cap admission, or recycle per incident procedure if needed.

**7. Fix root cause.** Add close/release, fix ownership, reuse pools, cap bytes/connections, or fix native lifecycles.

**8. Verify.** Run success/error/timeout/cancel/peer-disconnect and soak tests; confirm resources plateau and stop growing.

**9. Update operations.** Dashboards, alerts, capacity budgets, regression tests, and runbooks.

## 22. Common Misconceptions

- **All FD growth is a socket leak:** FDs can be files, pipes, eventfds, or native handles.
- **TIME_WAIT is an FD leak:** TIME_WAIT typically persists after the process has already closed the socket.
- **CLOSE_WAIT happens because the peer hasn't closed:** the peer already sent FIN; the local application has not closed its side of the socket.
- **ESTABLISHED is always a leak:** keep-alive, HTTP/2, WebSockets, and pools legitimately retain connections.
- **Socket count equals request count:** multiplexing and pooling decouple this relationship.
- **Stable heap means stable memory:** direct/native memory, mmap, and thread stacks can still grow.
- **Rising RSS proves a direct buffer leak:** RSS includes many other memory regions.
- **NMT covers all native allocations:** third-party native libraries can fall outside tracking scope.
- **System.gc frees direct memory immediately:** cleanup is not a deterministic lifecycle API.
- **Standard ByteBuffer has close:** DirectByteBuffer lacks a universal close contract.
- **Pooled memory not returned to the OS is a leak:** allocators may retain pools for reuse; check plateaus and bounds.
- **Timeouts automatically close sockets:** cancellation must propagate to the owner.
- **Raising ulimit fixes a leak:** it only raises the ceiling and delays exhaustion if resources keep accumulating.
- **A restart confirms a fix:** restarts merely reset process state; run soak tests after remediation.

## 23. Investigation Checklist

- [ ] PID, container, node, start time, and resource limits recorded.
- [ ] Multiple samples taken from the same process across load phases.
- [ ] FDs counted and classified into socket/file/pipe/anon_inode/deleted file.
- [ ] RLIMIT_NOFILE and open FD headroom inspected.
- [ ] TCP states and remote endpoints classified.
- [ ] CLOSE_WAIT distinguished from TIME_WAIT.
- [ ] Socket counts correlated with connection pool metrics.
- [ ] Direct/mapped BufferPoolMXBean metrics read.
- [ ] Heap, NMT, RSS, and cgroup memory cross-checked.
- [ ] Allocators/JNI/native libraries checked if NMT does not explain growth.
- [ ] Java resource ownership audited across success/error/timeout/cancel paths.
- [ ] Netty refCnt/retain/release audited if reference counting is used.
- [ ] Evidence collected before restart when conditions permit.
- [ ] A verifiable cause fixed.
- [ ] Soak tests run and FDs/sockets/direct memory confirmed to plateau.
- [ ] Dashboards, alerts, and regression coverage updated.

Investigating abnormal resource growth must separate FDs, socket states, and direct/native memory into distinct measurements. FD leaks are proven by handles rising without being closed; socket churn is identified via creation/close rates and TIME_WAIT; sockets unclosed by the local app show up via CLOSE_WAIT; direct buffer retention is inspected via BufferPoolMXBean and ownership/reference paths. Combining procfs/lsof/ss with JVM metrics, NMT, JFR, and lifecycle tests identifies the true owner, fixes cleanup paths, and confirms resources stabilize after load drains.
