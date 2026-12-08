# Combining JVM, Process, and OS TCP Metrics

> **Chapter:** Observability  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Scope:** Building asynchronous network clients and servers with Netty using EventLoop, Channel, pipelines, codecs, ByteBuf, backpressure, and TLS. This lesson focuses on combining observability data across Netty/JVM, process, container, and the OS TCP stack to investigate issues along the request path.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish metrics from **Netty applications**, **JVM**, **processes**, **cgroups/containers**, and **TCP/kernel**, and know the observation scope of each layer.
2. Explain why request latency can climb while **JVM CPU or heap stays normal**, or why RSS climbs even when heap does not.
3. Collect and correlate signals such as **EventLoop lag, GC pauses, CPU throttling, file descriptors, Send-Q/Recv-Q, RTT, retransmissions, and TCP resets** over the same time window.
4. Build an evidence-based diagnostic workflow without misattributing every timeout to the network or every memory increase to GC.
5. Design observability dashboards, alerts, and tests suited to Netty services deployed across multiple instances and containers.

## 1. Why Observe Across Multiple Layers?

Suppose a Netty server's p99 latency jumps from 50 ms to 900 ms for 10 minutes. The JVM dashboard shows steady heap and zero long GC pauses. Looking at the JVM alone makes it hard to tell whether the system is hitting:

- **a blocked EventLoop** stalled by blocking code or long CPU tasks;
- **container CPU throttling**, starving the process of scheduler runtime;
- **growing ByteBuf/direct memory or send queues**, creating off-heap memory pressure;
- **rising socket Send-Q** due to slow peer reads or network congestion;
- **elevated TCP retransmissions/RTT** caused by the network or remote endpoint;
- **exhausted accept backlog/file descriptors**, slowing or failing new connections.

A request traverses multiple queues and resources:

~~~mermaid
flowchart LR
    C[Client] --> K[TCP and network stack]
    K --> S[Socket / Netty Channel]
    S --> E[EventLoop / Pipeline]
    E --> B[Application / DB / external services]
    B --> E2[Netty write queue]
    E2 --> K2[TCP send buffer]
    K2 --> C
    J[JVM: Heap, GC, Direct memory, Threads] -.-> E
    P[Process: CPU, RSS, FDs] -.-> S
    G[Cgroup / Scheduler / Kernel] -.-> K
~~~

**A single signal is a piece of evidence, not proof of root cause.** Effective investigation builds a shared timeline across layers and checks which signal rose **before** versus **after** the incident began. Application latency and TCP metrics must be read together with EventLoop health, CPU, and downstream dependencies.

## 2. Identify Scope and Identity Before Comparing Metrics

Observability must answer which resource a metric actually describes. The following scopes are not interchangeable:

| Scope | Observation Unit | Examples | Interpretation Limits |
| --- | --- | --- | --- |
| Application/Netty | Service, instance, EventLoop, listener, route | EventLoop lag, active channels, pending writes | Depends on application instrumentation |
| JVM | One JVM/PID | Heap, GC pauses, thread counts, buffer pools | Does not cover all native memory or TCP |
| Process | PID on host/namespace | CPU time, RSS, threads, open FDs | Not identical to whole host or container |
| Container/cgroup | Group of processes | CPU quota, throttling, `memory.current`, OOM events | May hold multiple PIDs; differs from host totals |
| TCP/socket | Socket or TCP stack in a network namespace | RTT, retrans, socket states, Send-Q/Recv-Q | OS counters may aggregate across multiple processes |
| Host/NIC | Host, network interface | CPU steal, network drops, bandwidth | Shared across multiple workloads |

Consider a pod running a JVM and a sidecar. Host/pod-wide TCP counters might rise because of the sidecar or another workload, whereas `jvm_gc_pause` describes only the Netty JVM. Two metrics rising together do not prove causality unless host, network namespace, cgroup, and connection direction align.

For Prometheus metrics, standardize bounded label sets such as **service, environment, cluster, namespace, pod, node, instance, listener, protocol**. When correlating with host-level metrics, maintain an accurate mapping from **pod/container → node, PID, cgroup, network namespace** at the time of the incident—accounting for pod replacements, PID reuse, and autoscaling.

**Never attach Channel ID, remote IP:port, request ID, or user ID as time-series metric labels.** Those values explode cardinality; keep them in sampled logs/tracing and keep metrics aggregated.

## 3. Netty Metrics Tied to Network Symptoms

Netty does not ship an out-of-the-box full dashboard; wrap instrumentation around Channel lifecycles, handlers, EventLoops, connect/read/write paths, and allocators.

| Netty Signal | What It Measures | What Else to Check When It Shifts |
| --- | --- | --- |
| Request rate by route/status | Load level and app error ratio | Compare p95/p99, saturation, and upstream errors |
| Request duration histogram | End-to-end latency at a defined boundary | Split queueing/downstream/write durations |
| EventLoop lag | How late scheduled EventLoop tasks start | CPU quota, GC pauses, blocking handlers |
| Active Channels | Currently active Channels | TCP ESTABLISHED, FDs, reconnect rates |
| Connect/close rate, failure reasons | Connection setup/teardown frequency | TCP resets, timeouts, TLS handshake errors |
| `channel.isWritable()` / write-buffer occupancy | Netty outbound buffer backpressure signal | TCP Send-Q, slow peer reads, network throughput |
| Inbound/outbound byte rate | Actual bytes traversing the pipeline | NIC bytes and TCP retransmissions |
| Bounded pending task / queue counts | Work awaiting EventLoop or executor processing | CPU saturation, blocked handlers |
| TLS handshake duration/failures | TLS cost and errors when Netty terminates TLS | CPU, certificates, overload, handshake timeouts |
| `ByteBuf` allocator `usedDirectMemory`/`usedHeapMemory` | Memory tracked/estimated by Netty's allocator | RSS, GC, buffer pools, leak detection |

Exact measurement definitions matter:

- **EventLoop lag** is the delay between a task's scheduled deadline and when it actually starts. It is a scheduling signal, **not** directly network latency or GC time.
- **Request duration** requires consistent start/end points: request arrival, full body read, business start, response creation, or flush completion? Comparing two dashboards with different boundaries leads to false conclusions.
- **`writeAndFlush()` success** indicates Netty finished writing under its contract; **it does not mean the peer processed or received the full application message**.
- **`Channel.isWritable()`** reflects write-buffer watermarks and writability flags; it is not directly equivalent to whether the TCP peer is ready to read.
- Never assume **active Channels = TCP ESTABLISHED sockets** at all times: accepting channels, half-closes, HTTP/2 multiplexing, proxied connections, UDP Channels, scrape timing, and namespaces cause the two numbers to differ.

With HTTP/2, one TCP Channel carries **many concurrent streams/requests**. Track both active Channels and active HTTP/2 streams plus application concurrency.

### 3.1. Measuring EventLoop Lag with a Lightweight Task

Java example for Netty 4.x using one periodic probe **per EventLoop**; the metric callback must be ultra-lightweight, nonblocking, and allocate bounded memory:

~~~java
import io.netty.channel.EventLoop;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.LongConsumer;

final class EventLoopLagProbe implements Runnable {
    private static final long PERIOD_NANOS =
            TimeUnit.MILLISECONDS.toNanos(250);

    private final EventLoop loop;
    private final LongConsumer recordLagNanos;
    private final AtomicBoolean stopped = new AtomicBoolean(false);
    private long expectedNanos;

    EventLoopLagProbe(EventLoop loop, LongConsumer recordLagNanos) {
        this.loop = loop;
        this.recordLagNanos = recordLagNanos;
    }

    // Call once per EventLoop on service startup.
    void start() {
        loop.execute(() -> {
            expectedNanos = System.nanoTime() + PERIOD_NANOS;
            loop.schedule(this, PERIOD_NANOS, TimeUnit.NANOSECONDS);
        });
    }

    @Override
    public void run() {
        if (stopped.get()) return;
        long now = System.nanoTime();
        long lag = Math.max(0L, now - expectedNanos);

        // Example: record into nonblocking histogram, converting nanos -> seconds on export.
        recordLagNanos.accept(lag);

        expectedNanos = System.nanoTime() + PERIOD_NANOS;
        if (!stopped.get()) {
            loop.schedule(this, PERIOD_NANOS, TimeUnit.NANOSECONDS);
        }
    }

    void stop() {
        stopped.set(true);
    }
}
~~~

Manage probe lifecycle on `EventLoopGroup` shutdown; if the metric callback can throw, guard and count instrumentation errors so probes do not die silently. Export lag as a p95/p99 histogram per instance/worker pool; use **bounded, stable EventLoop slot labels within an instance's lifetime**, avoiding thread IDs that churn across restarts. Too frequent an interval adds overhead, while too sparse an interval misses spikes; validate sensitivity against your real SLOs.

### 3.2. ByteBuf, Allocators, and Backpressure

Netty commonly uses **pooled direct `ByteBuf`s** to avoid extra copies and allocations. When process memory grows, monitor:

- **`PooledByteBufAllocatorMetric.usedDirectMemory()`** and **`usedHeapMemory()`** on the actual allocator used by the app; some allocators/paths may not expose complete figures.
- Arena counts, caches, and active allocations/deallocations if supported by your Netty version; inspect behavior under steady load.
- Inbound aggregation, outbound queues, pending message counts, active Channels, and `channelUnregistered`/close rates.
- JVM direct buffer pool, heap, and RSS to detect divergences across layers.

Example of reading allocator stats:

~~~java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

PooledByteBufAllocator allocator = PooledByteBufAllocator.DEFAULT;
PooledByteBufAllocatorMetric metric = allocator.metric();

long pooledDirectBytes = metric.usedDirectMemory();
long pooledHeapBytes = metric.usedHeapMemory();
// Reflects only the measured allocator; not total JVM native memory.
~~~

If the app creates multiple allocators or uses unpooled/third-party direct memory, instrument the actual allocators in use. **RSS does not equal heap + `usedDirectMemory`**, because the process also contains metaspace, code cache, thread stacks, native libraries, memory mappings, allocator fragmentation, and other regions.

For leaks, enable **ResourceLeakDetector** in tests or via controlled sampling; highly detailed tracking modes add heavy overhead if turned on broadly in production. `ByteBuf` retain/release bugs can drive up direct memory while heap GC stays quiet. Conversely, a direct-memory pool caching chunks after a traffic burst **is not automatically** a leak: compare live allocations, post-load stability, and ownership trails.

## 4. JVM Metrics to Pair with Process Metrics

### 4.1. Heap, GC, and Threads

Recommended JVM metrics:

| Group | Metrics | How to Use |
| --- | --- | --- |
| Heap | Used/committed/max per pool, post-GC usage | Distinguish live object pressure from JVM retaining committed heap |
| GC | Pause counts, pause duration histograms, allocation rate | Check whether pauses coincide with p99 spikes |
| Threads | Live/daemon/peak counts, thread states | Detect thread growth from blocking executors, deadlocks, or misconfiguration |
| JIT/metaspace | Class loading, metaspace, code cache | Investigate non-heap/native growth |
| Direct/NIO | `BufferPoolMXBean` direct/mapped count, capacity, memory used | Supplements direct-buffer visibility; misses non-bean native allocations |
| Safepoints | Safepoint time/latency (if collected) | Separate non-GC pauses from GC pauses |

**Used heap, committed heap, and RSS are three distinct quantities:**

- **Used heap:** heap occupied by objects as measured by the JVM at sample time.
- **Committed heap:** heap memory reserved by the JVM for use; not all of it necessarily holds live objects.
- **RSS (Resident Set Size):** physical memory pages currently resident for the process, encompassing heap and many other regions, plus potential shared pages.

Example: RSS jumps by 1 GiB, post-GC heap barely moves, and pooled direct allocator rises 850 MiB. Primary hypotheses are direct buffers/caches or outbound backlogs; check Channel counts and `ByteBuf` lifetimes. Do not assume a JVM heap leak from RSS alone.

### 4.2. Checking Whether GC Causes Latency Spikes

To establish whether GC drove a spike, compare:

1. **Pause timestamps** against the request latency spike window.
2. **Pause duration and frequency**, not just heap used.
3. **EventLoop lag** around the same timestamps.
4. Process/cgroup CPU and work queues as the app resumes.

If p99 rises by 800 ms while GC pause p99 is only 8 ms, the primary cause likely sits in EventLoop blocking, queueing, network, or downstream dependencies. Conversely, a long stop-the-world pause stalls multiple EventLoops simultaneously and can trigger downstream TCP/application timeouts.

For deep dives, collect Java Flight Recorder (JFR), GC logs, or thread dumps under controlled procedures. These tools complement metrics yet carry operational cost; follow system policies when capturing them.

## 5. Process and Container Metrics: Layers Easily Confused with JVM

On Linux, inspect the **exact PID** running Netty:

| Signal | Meaning | Example Causes |
| --- | --- | --- |
| process CPU time / CPU usage | Actual CPU consumed by the process | Busy-spinning EventLoops, codecs, TLS, GC |
| per-thread CPU | Which threads burn CPU | EventLoops, GC workers, blocking thread pools |
| RSS, virtual size | Resident and virtual memory of the PID | Heap, native memory, memory mappings |
| Open file descriptors | Sockets, files, eventfds, and other FDs | Connection growth, FD leaks, `nofile` limits |
| Threads / context switches | Thread activity and scheduler switches | Oversized pools, scheduler contention |
| Major/minor page faults | Page faults; major faults may involve disk I/O | Memory pressure, memory-mapped files |
| I/O bytes/ops | Process disk I/O | Excessive logging, disk bottlenecks |

In containers, add **cgroup** metrics because a JVM can be throttled even when the host has idle CPU:

- **`cpu.max`** (cgroup v2): quota/period configuration; compare against assigned cores.
- **`cpu.stat`**: CPU time and throttling stats such as **`nr_throttled`, `throttled_usec`** when available.
- **`memory.current`, `memory.max`**: cgroup memory usage and limit.
- **`memory.events`**: events like `high`, `max`, `oom`, `oom_kill`, interpreted strictly within the cgroup scope.
- **`cpu.pressure`, `memory.pressure`** when PSI is enabled: time spent stalled waiting on scarce resources.
- **`pids.current`, `pids.max`**: task/process/thread limits inside the cgroup.

Host CPU can sit at just 35% while a container capped at a 1-core quota gets heavily throttled. EventLoops then lag and p99 climbs while host-level CPU charts look completely healthy.

**Avoid mismatched denominators:** process CPU is measured in core-seconds, host CPU spans all host cores, container CPU is bounded by quota, and tool `%CPU` can exceed 100% across multiple cores. Always annotate core counts or quotas.

Cgroup v1 and v2 expose different file names and semantics. Before trusting dashboards, verify your cgroup version, exporter setup, and visibility from inside containers.

## 6. Linux TCP Metrics: From Sockets to the Operating System

### 6.1. Critical Signals

| Group | Metric / Tool | Proper Interpretation |
| --- | --- | --- |
| Socket states | `ESTABLISHED`, `SYN-RECV`, `TIME-WAIT`, `CLOSE-WAIT` via `ss` | Lifecycle counts; high `TIME-WAIT` can be normal for short-lived traffic, not automatic proof of a bug |
| Listen queue | `Recv-Q`/`Send-Q` on `LISTEN` sockets on Linux | Reflects accept queue load and backlog; exact meanings depend on kernel/tool |
| Established socket queues | `Send-Q`/`Recv-Q` from `ss -tin` | `Send-Q`: unacknowledged outbound bytes (unsent or un-ACKed); `Recv-Q`: bytes awaiting app read; evaluate alongside RTT, peer, and drain speed |
| RTT/RTO/cwnd | `TCP_INFO`/`ss -ti` metrics | Rising RTT or shrinking congestion windows point to network/path issues |
| Retransmissions | TCP retransmission counters, per-socket if available | Segments were resent; does not isolate which NIC or hop dropped packets |
| Resets | TCP RST counters or scoped captures | Peer, load balancer, proxy, or app closed connections abnormally |
| `ListenOverflows`/`ListenDrops` | Extended kernel TCP counters | Accept queue/backlog may be overflowing; correlate with request/accept rates |
| Network drops/errors | NIC, veth, driver, kernel counters | Indicates packet drops at a layer; not necessarily the sole cause of all retrans |
| Conntrack/ephemeral ports | Conntrack counts, connect/bind failures | Full NAT tables or exhausted local ports can break outbound connects |

**High `Send-Q`** on established sockets often pairs with slow peer reads, tight TCP congestion windows, or path congestion. **High `Recv-Q`** can indicate the application is reading slowly or its receiving EventLoop/consumer is stalled. Treat these as hypotheses to verify with per-socket traces and rates.

**Host-wide TCP retransmission spikes** do not prove a Netty bug by themselves. Host counters aggregate multiple connections; isolate by node, network namespace, interface, and co-located workloads. An estimated ratio **retransmitted segments / outgoing segments** helps track trends, though counter semantics, retransmission counting, and sampling mean it is not an exact packet-loss probability.

### 6.2. Do Not Equate TCP, TLS, and Requests

One long-lived TCP socket can serve many sequential HTTP/1.1 requests, many concurrent HTTP/2 streams, or many messages in a custom protocol. When Netty terminates TLS via **`SslHandler`**, TLS handshake errors occur before any application request arrives. When a reverse proxy terminates TLS, Netty only sees connections from that proxy.

Consequently:

- **connect timeout:** investigate SYNs, accept backlogs, TCP connect latency, DNS, routing, and firewalls.
- **TLS handshake timeout:** check TCP connect results, TLS versions, ciphers, certificates, CPU, and handshake queues.
- **read/response timeout:** check whether the full request arrived, EventLoop health, app queues, downstream dependencies, and TCP RTT/retransmissions.
- **write timeout/backpressure:** check Netty write buffers, `Send-Q`, peer `Recv-Q` if accessible, network paths, and traffic shaping.

Timeouts carry distinct meanings. Metric names should specify the stage: **`tcp_connect`**, **`tls_handshake`**, **`request_headers`**, **`request_body`**, **`business_processing`**, **`write_response`**.

## 7. Collecting Live Metrics on Linux

The commands below are **read-only observations that do not alter configuration**. Run them inside authorized hosts/containers/network namespaces against the real PID and record capture timestamps. Some commands require elevated privileges.

~~~bash
# A Netty JVM: CPU, RSS (KiB), thread count, and process state.
ps -p "$PID" -o pid,%cpu,%mem,rss,nlwp,etime,stat

# Count open FDs for PID. Not identical to TCP connection count.
ls "/proc/$PID/fd" | wc -l

# Summary TCP stats in the current network namespace.
ss -s

# Established TCP sockets: queues + extended per-socket TCP metrics.
ss -tin state established

# Listening sockets: backlog/accept queue state.
ss -lnt

# Kernel TCP/network counters in the current namespace.
nstat -az

# Cgroup v2 stats if mounted here; paths may vary.
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

To inspect the JVM when attach permissions allow:

~~~bash
jcmd "$PID" GC.heap_info
# Native Memory Tracking yields useful data only if JVM started with NMT enabled.
jcmd "$PID" VM.native_memory summary
~~~

**Interpretation warning:** **`ss`** inside a container may see only the container's network namespace; **`nstat`** typically reads namespace-wide TCP counters and **does not filter by PID**. **`ps`**, **`jcmd`**, and **`/proc`** paths also depend on PID namespaces and attach permissions. When multiple pods share a node, use properly scoped node/namespace metrics rather than attributing host counters to a single JVM.

Some counters are unavailable on older kernels, and command outputs are not strictly atomic snapshots. Take multiple timestamped samples to verify **trends** rather than diagnosing from a single snapshot.

## 8. Turning Raw Numbers into Usable Time Series

### 8.1. Distinguishing Gauges, Counters, and Histograms

| Type | Examples | Usage |
| --- | --- | --- |
| Gauge | JVM heap used, process RSS, active channels, TCP Send-Q | Read current values and trends directly |
| Monotonic counter | Bytes sent, TCP retrans segments, total requests, GC pause count | Compute rates over windows; account for resets |
| Histogram | Request duration, EventLoop lag, GC pause duration | Compute quantiles across buckets within an observation window |

For monotonically increasing counters, estimated rate over a window is:

\[
\text{rate} \approx \frac{\Delta \text{counter}}{\Delta t}
\]

Counters **reset** on JVM/container/node restarts; tools like PromQL **`rate()`** handle resets cleanly within valid windows, whereas subtracting raw readings across separate process lifetimes produces broken results. Host TCP counters also reset across reboots or namespace changes.

PromQL examples assuming standard Prometheus/`node_exporter` metric names (always verify your actual collectors/versions):

~~~promql
# TCP retransmitted segments per second for a node_exporter target.
rate(node_netstat_Tcp_RetransSegs[5m])

# TCP outgoing segments per second, matching namespace and target.
rate(node_netstat_Tcp_OutSegs[5m])

# Network receive drop rate per interface, if collector is enabled.
rate(node_network_receive_drop_total[5m])

# CPU seconds/second for a JVM scraped via process exporter.
rate(process_cpu_seconds_total{job="netty"}[5m])
~~~

In the final example, a rate of `1.5` means the process consumed roughly **1.5 CPU-core seconds per second** over the window; do not read that as 150% of quota unless you know the container's quota.

An application latency histogram query, assuming the app exports matching buckets:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(netty_request_duration_seconds_bucket[5m])
  )
)
~~~

The metric name **`netty_request_duration_seconds_bucket`** is a **suggested instrumentation convention**, not an automatic Netty metric. Adjust queries if your app uses different names or native histograms.

### 8.2. Aligning Time and Labels to Avoid False Conclusions

Keep four rules in mind:

1. **Clocks:** synchronize time across nodes, proxies, and observability systems so timestamps align on one timeline.
2. **Windows:** compare 5-minute rates with 5-minute rates and matching p99 windows; never compare a 1-minute spike against a 15-minute smoothed line to argue which came first.
3. **Identity:** map pod/JVM PIDs to exact nodes, cgroups, network namespaces, and interfaces; update mappings across rolling restarts.
4. **Units:** bytes vs. KiB/MiB, nanos vs. seconds, core-seconds vs. %, host CPU vs. cgroup quota; label units clearly on axes.

Example incident correlation record:

~~~json
{
  "time": "2026-11-30T04:00:00Z",
  "service": "netty-api",
  "instance": "netty-api-7b5d",
  "pod": "netty-api-7b5d",
  "node": "node-a",
  "jvmPid": 1,
  "networkNamespace": "pod-netns",
  "windowSeconds": 300,
  "symptom": "p99 request latency increased"
}
~~~

This is an **illustrative schema** showing correlation fields, not real cluster output. In production, include namespace/container/runtime IDs and timestamp provenance.

### 8.3. Correlation, Causation, and Temporal Ordering

Seeing request latency rise whenever RTT rises shows correlation worth investigating, not proof that TCP caused it. A slow application reading sockets sluggishly can fill `Recv-Q` and trigger peer-side TCP flow control reactions.

Track **onset order**:

~~~text
t0: CPU throttling begins rising
t1: EventLoop lag rises
t2: Request duration p99 rises
t3: Client timeouts/reconnects rise
t4: TCP resets / retries rise
~~~

This sequence suggests investigating CPU quotas, yet **does not prove causation** without corroborating tests. Stronger evidence comes when raising quota in staging, reducing load, or removing blocking tasks makes both EventLoop lag and p99 recover together.

## 9. Symptom-Driven Diagnostic Playbooks

### 9.1. p99 Latency Rises While Heap Stays Flat

**Step 1:** verify request rate, error rate, affected routes, and where p99 is measured. Check application backlogs or downstream queues.

**Step 2:** overlay EventLoop lag with GC pauses and CPU. If specific EventLoops lag steadily, look for blocking I/O in handlers, CPU-bound codecs, or task floods on the EventLoop.

**Step 3:** inspect container CPU throttling and per-thread CPU. If host CPU is free while **`nr_throttled`/`throttled_usec`** surges, the service is hitting its quota.

**Step 4:** if EventLoops are healthy, inspect TCP RTT, retransmissions, `Send-Q`, and downstream dependencies. If network metrics look normal while DB query p99 jumps, the root cause likely sits downstream.

**Step 5:** capture representative traces spanning accept/read → decode → business → downstream → write. Never collapse the entire pipeline into a single timestamp.

### 9.2. RSS Rises While GC and Heap Look Normal

At the same timestamps, inspect:

- Pooled `ByteBuf` direct memory, active buffers, and allocated/deallocated bytes if instrumented.
- Direct `BufferPoolMXBean`, metaspace, thread counts/stacks, and native memory.
- Active Channels and pending outbound bytes; **slow-reading peers** can pin large numbers of `ByteBuf`s.
- Cgroup `memory.current`/`memory.events` and OOM events.
- RSS growth rate under steady load, after request cancellations, after Channel closes, and during drain periods.

If direct memory rises with pending writes and drains when load drops, pressure/backpressure is likely. If pending bytes drain and Channels close yet live-allocated memory keeps climbing, investigate retain/release leaks and long-lived caches.

### 9.3. New Connections Are Slow or Timing Out

Break down **TCP connect**, **TLS handshake**, **auth**, and time to first request:

| Observation | Hypothesis to Verify |
| --- | --- |
| `SYN-RECV` rises, listen overflows/drops rise | Accept backlog or accept CPU capacity insufficient |
| Open FDs near `nofile`, accept/connect fails with `EMFILE` | Process ran out of file descriptors |
| Connects fail with address/port exhaustion under heavy NAT | Ephemeral port or conntrack capacity limits |
| TCP connect normal, TLS handshake climbs | TLS CPU cost, CPU quota throttling, handshake timeouts |
| TCP + TLS normal, request latency climbs | EventLoop, business handlers, downstream, or write queues |

**High `TIME-WAIT` alone is not an error**; inspect port ranges, connection creation rate, reuse policies, and real connect failures before changing kernel tunables.

### 9.4. Clients Receive Responses Slowly While Server Thinks Writes Finished

Read two metric streams together:

- In Netty: write buffer occupancy, `channel.isWritable()`, in-flight responses, write latency.
- In kernel: `Send-Q`, RTT, RTO, retransmissions, and throughput for that socket or endpoint group.

If Netty write buffers stay small while `Send-Q` stays high, bytes reached the kernel but are waiting on network transmission or peer ACKs. If Netty write buffers grow while TCP metrics look clean, check backpressure/producers writing faster than sockets drain or Channel contention on shared EventLoops.

A **successful write `ChannelFuture` is not a business ACK** from the client. If your protocol requires confirmation of processing, implement application-layer message IDs, responses/ACKs, timeouts, and retries.

## 10. Sample Dashboard Combining All Layers and Containers

Organize dashboard rows in investigative order:

| Panel Group | Metrics to Plot on Same Timeline | Question |
| --- | --- | --- |
| User experience | Request rate, p50/p95/p99, 4xx/5xx, timeouts | How are users affected? |
| Netty scheduler | EventLoop lag p95/p99, pending tasks, active Channels | Is network scheduling keeping up? |
| Netty memory/backpressure | Pooled direct bytes, pending writes, writable ratio | Is data queueing or retained too long? |
| JVM | Heap used/committed, GC pauses, allocation rate, threads | Is JVM pausing or under allocation pressure? |
| Process/container | CPU core usage, CPU throttling, RSS, `memory.current`, FDs | Which process/cgroup limit is hitting a ceiling? |
| TCP | `ESTABLISHED`, `TIME-WAIT`, RTT, retrans/sec, resets, `Send-Q` | Are paths or peers misbehaving? |
| Host/network | NIC drops/errors, bandwidth, node CPU, PSI | Is the shared host or network congested? |
| Downstream | DB pools, queues, dependency p99, errors | Does the slowdown live behind Netty? |

Include a shared **service instance/pod/node** filter. On aggregate dashboards, show distributions across instances so one unhealthy node is not masked by cluster averages.

**Tie alerts to impact and corroborating evidence:** e.g., p99 breaching SLO across multiple windows **alongside** rising errors/timeouts; then use EventLoop lag, throttling, GC, and TCP panels to triage. Alerting on raw RSS or retransmission thresholds alone generates noise because baselines vary across traffic patterns and hosts.

## 11. Common Observability Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating heap as all memory | Misses direct/native leaks and RSS pressure | Pair heap, allocator, RSS, and cgroup metrics |
| Using host TCP retrans to blame one JVM | Misattributes another workload's faults | Match network namespaces, sockets/peers, and node traffic |
| Confusing counters and gauges | Broken rates across counter resets | Use `rate`/`increase` over windows |
| Tagging metrics with Channel ID / request ID | Time-series cardinality explosion | Keep IDs in sampled traces/logs |
| Averaging per-instance p99s into cluster p99 | Masks local spikes and miscomputes quantiles | Aggregate histogram buckets properly |
| Comparing 5-minute host CPU against 5-second EventLoop spikes | Misses short stalls | Align windows and keep sufficient resolution |
| Measuring from the wrong network namespace | Wrong connection counts and TCP errors | Verify exact PID/netns/cgroup of the service |
| Logging raw bodies/tokens while debugging timeouts | Data leaks and heavy I/O overhead | Redact/sample and cap log sizes |
| Running heavy heap dumps/tracing during peak load | Diagnostics themselves overload the app | Capture within budgets and safety plans |
| Proving causation from one chart | Misdiagnosis and reckless kernel tuning | Verify temporal order and test hypotheses |

**Quantile aggregation rule:** never average per-instance p99 values and call it cluster p99. With compatible bucketed histograms, sum **bucket rates** by `le` before computing `histogram_quantile`.

## 12. Hands-On Diagnosis of a Simulated Incident

Suppose a system handles a steady ~2,000 requests/sec. Over the same 5-minute window:

| Metric | Before Incident | During Incident |
| --- | ---: | ---: |
| HTTP request p99 | 70 ms | 780 ms |
| Netty EventLoop lag p99 | 3 ms | 260 ms |
| JVM GC pause p99 | 6 ms | 7 ms |
| JVM used heap | 1.2 GiB | 1.3 GiB |
| Process RSS | 2.8 GiB | 2.9 GiB |
| Container CPU | ~0.8 core | ~1.0 core |
| CPU throttled time (window rate) | Near 0 | Sharp spike |
| TCP RTT p95 | 12 ms | 13 ms |
| TCP retrans/sec | Steady | Steady |

**Evidence-based analysis:**

1. Real degradation in **p99** while throughput stays flat points to saturation rather than a traffic surge.
2. **EventLoop lag p99** rose sharply alongside it; requests are waiting on the EventLoop.
3. **GC pauses** barely changed; no evidence points to GC as primary cause.
4. **CPU throttling** spiked right as container CPU hit ~1.0 core quota—strong evidence of cgroup CPU throttling or CPU-heavy EventLoop work.
5. RTT and retransmissions stayed flat, giving little support to a network root cause here.

**Verification steps:** inspect per-thread CPU, logs/traces around lag windows, executor queues, and codecs; reproduce load in staging under equivalent quotas and benchmarks. If raising quota or removing blocking/heavy EventLoop work drops lag and p99 together, the hypothesis strengthens. Still double-check dependencies and traffic mix so correlation is not mistaken for causation.

### Contrast Case: When Evidence Points to TCP/Peer

If EventLoop lag and GC stay flat while **RTT, retransmissions, and `Send-Q` climb together**, accompanied by rising NIC drops and falling response throughput, focus investigation on network paths, slow receiving peers, proxies, or congestion limits. Still verify **specific sockets and namespaces**, especially on multi-tenant nodes.

## 13. Exercise and Evaluation Criteria

**Prompt:** a Netty TCP + TLS chat application runs on Kubernetes. After a new release, a subset of clients frequently reconnect and wait seconds for responses. The GC dashboard stays "green," yet node-wide socket counts climb.

Build an investigation plan covering:

1. **Measurement map:** list metrics across Netty, JVM, process, cgroup, and TCP, specifying counter, gauge, or histogram for each.
2. **Correlation chain:** explain how to match exact pod, PID, node, and network namespace, linked with trace IDs or sampled connection logs.
3. **Three competing hypotheses:** EventLoop blocking/CPU throttling; direct buffer/backpressure; TCP/network/peer. State which metrics refute or support each.
4. **Dashboard and alerts:** choose panels, windows, units, SLOs, and cardinality guards.
5. **Testing:** in staging, ramp load, simulate slow readers, inject controlled handler blocking, and cap container CPU. Observe the ordering of changes across EventLoop lag, RSS/direct memory, CPU throttling, `Send-Q`, and p99.

**Passing criteria:** explain where every metric originates, correlate across **matching instance and time windows**, never rely on a single metric to declare root cause, and propose reproducible verification steps.

## 14. Netty Observability Implementation Checklist

- [ ] Measure request/connection/TLS lifecycles at the right pipeline points with bounded labels.
- [ ] Measure EventLoop lag and backlogs without blocking the EventLoop.
- [ ] Monitor heap/GC, direct buffer allocators, and process RSS separately.
- [ ] Collect per-process CPU/FDs and container CPU throttling/memory events.
- [ ] Collect socket/TCP/netns metrics (RTT, retrans, queues, resets, backlog) mapped to nodes.
- [ ] Standardize timestamps, windows, units, metric types, and counter resets.
- [ ] Build dashboards aligning latency → Netty → JVM → process/cgroup → TCP → downstream.
- [ ] Test network disruptions, slow peers, and CPU/memory pressure to verify metrics reflect reality.
- [ ] Bound instrumentation overhead and redact sensitive data in logs/traces.

## Key Takeaways

A Netty service must be observed as **a workflow spanning layers**: TCP/sockets deliver bytes, EventLoops run handlers, the JVM manages multiple memory pools and threads, the OS process consumes CPU/RSS/FDs, and the kernel plus cgroups govern scheduling, quotas, and network behavior. Reliable diagnosis comes from aligning **timestamps, units, and metric scopes**, then verifying hypotheses via traces or controlled experiments.

**Implementation references:** Netty API docs for **EventLoop/Channel/PooledByteBufAllocatorMetric**, OpenJDK JVM/JFR monitoring guides, Linux manual pages **ss(8), proc(5), tcp(7)**, Linux kernel cgroup v2 documentation, Prometheus **metric types/`rate`/`histogram_quantile`**, and your telemetry platform's naming/label conventions.
