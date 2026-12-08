# Capturing Thread Dumps, JFR, and Socket State to Verify Root Cause

When a Netty service experiences rising latency, stops accepting connections, or leaves requests hanging, you must determine which layer is holding the process back: Java threads, EventLoop processing code, JVM scheduling, or TCP sockets in the kernel. Three complementary sources of evidence work together:

- **Thread dumps** capture stack traces and thread states at a point in time, helping identify which code EventLoops are running, which locks they wait on, or where they block.
- **Java Flight Recorder (JFR)** records activity over time, revealing CPU hotspots, wait durations, lock contention, GC, and JVM-observable I/O events.
- **Socket state** shows which connections the kernel maintains, whether TCP queues are backing up, and where connection-closing lifecycles stand.

No single source proves the entire root cause on its own. Reliable conclusions emerge when all three sources converge on one hypothesis, for the exact same process and time window.

## 1. Preparing a Correlatable Capture

Before collecting data, record:

- Incident start and end times, host timezone, and most recent deployment timestamp.
- Service name, node/container, JVM PID, JDK version, and Netty transport in use (NIO, epoll, kqueue, or other).
- Measured symptoms: request rate, p95/p99 latency, timeouts, connection count, CPU, heap, GC, and channel counts if instrumented.
- Listening ports, relevant local/remote addresses, and a representative request or correlation ID if available.

Synchronize clocks across nodes and monitoring systems. When synchronization is impossible, record clock skew explicitly so you do not correlate a stack trace with a socket queue spike from a different moment.

Find the exact PID inside the environment where the JVM runs. With containers, the host-visible PID can differ from the PID inside the container. `jcmd` must target the PID visible within the same PID namespace as the attach tool; `ss` must likewise run inside the network namespace holding the process's sockets. Execute commands inside the container itself or via appropriate namespace tooling on the host.

Capture data over a brief window covering the failure interval. Thread dumps and JFR recordings may expose thread names, paths, network addresses, class names, and application data inside custom events; store them per operational policy and restrict access accordingly.

## 2. Taking Thread Dumps to Find Threads Holding Work

### 2.1. Capturing Multiple Snapshots

Prefer `jcmd`, as it ships with the JDK and usually produces clear output:

```bash
jcmd <PID> Thread.print -l > /tmp/netty-threads-1.txt
sleep 5
jcmd <PID> Thread.print -l > /tmp/netty-threads-2.txt
sleep 5
jcmd <PID> Thread.print -l > /tmp/netty-threads-3.txt
```

In PowerShell, adjust paths and redirection appropriately:

```powershell
$targetPid = 1234
jcmd $targetPid Thread.print -l | Out-File -Encoding utf8 C:\Temp\netty-threads-1.txt
Start-Sleep -Seconds 5
jcmd $targetPid Thread.print -l | Out-File -Encoding utf8 C:\Temp\netty-threads-2.txt
Start-Sleep -Seconds 5
jcmd $targetPid Thread.print -l | Out-File -Encoding utf8 C:\Temp\netty-threads-3.txt
```

Replace `1234` with the actual PID. Three snapshots spaced a few seconds apart separate a persistently stuck thread from one caught transiently in a stack. If the failure fluctuates rapidly, shorten the interval; if dumping creates noticeable load, widen the interval and take fewer snapshots.

If `jcmd` is unavailable, you can run:

```bash
jstack -l <PID> > /tmp/netty-jstack.txt
```

On Linux/Unix, `kill -3 <PID>` signals the JVM to print a thread dump to the process's stdout/stderr; this signal does not terminate the JVM. Use it only when you know the log destination and how to retrieve output. Never run `kill -9` to grab a thread dump: it terminates the process without generating useful diagnostics.

If attaching fails, check PID, user permissions, JDK/JRE tooling inside containers, JVM attach support, and namespaces. Normally, the user running `jcmd` must match the OS user owning the Java process.

### 2.2. Reading Thread Dumps in a Netty Application

Locate EventLoop threads first. Thread names depend on the application's `ThreadFactory`, though stacks typically show classes or methods like:

- `io.netty.channel.nio.NioEventLoop.run`
- `io.netty.channel.nio.NioEventLoop.processSelectedKeys`
- `io.netty.util.concurrent.SingleThreadEventExecutor`
- `io.netty.channel.epoll.EpollEventLoop.run` when using the native epoll transport.

One EventLoop normally serves many Channels. If a handler runs long or blocks the EventLoop thread, all Channels assigned to that EventLoop can suffer read, write, and event-handling delays together. Consequently, one slow request can manifest as latency rising across many connections.

Read thread state together with its stack trace:

| State | How to interpret | What to verify |
|---|---|---|
| `RUNNABLE` | Thread is running or inside a runnable native call | Compare stacks across snapshots and check CPU/JFR; `RUNNABLE` does not automatically mean high CPU usage |
| `BLOCKED` | Waiting on a Java monitor lock | Find the thread holding the lock and the synchronized code block |
| `WAITING` | Waiting indefinitely, typically via `wait`, `park`, or executor idle wait | Determine whether this is normal idle waiting or waiting on work that never completes |
| `TIMED_WAITING` | Waiting with a timeout, e.g. `sleep` or timed park | Inspect timeouts, task schedules, and wait mechanisms |

An EventLoop sitting in `Selector.select`, `epollWait`, or an equivalent event-polling call is normally idle and healthy. Do not mistake that for a hung EventLoop. Conversely, if the same EventLoop repeatedly appears inside JDBC, a synchronous HTTP client, file reads, synchronous DNS, `Future.get()`, `CompletableFuture.join()`, `Thread.sleep()`, or an application lock across multiple snapshots, that is strong evidence of blocking on the EventLoop.

Pay special attention to:

- **Custom handlers:** stacks stuck inside `channelRead`, `channelRead0`, `write`, `flush`, or business methods called from handlers.
- **Waiting on Futures:** EventLoop calling `.sync()`, `.await()`, `.get()`, or `.join()` on work that may require the same EventLoop to progress.
- **Shared locks:** multiple EventLoops or workers waiting on one monitor/lock while another thread holds that lock across I/O or long work.
- **Synchronous logging:** EventLoop thread blocked inside a slow log appender or sink.
- **TLS/codec/serialization:** stacks inside decoding, encoding, compression, or TLS with high CPU; check JFR to separate CPU-heavy work from waiting.

A single stack is just a snapshot. Compare all three snapshots: an unchanging stack can be normal waiting, yet an unchanging stack inside blocking business code while latency and queues climb is strong evidence requiring deeper investigation.

If JVM CPU is high, inspect per-thread CPU on Linux:

```bash
top -H -p <PID>
```

Match the OS thread TID to the `nid` field in the thread dump (usually formatted in hex). Converting TID to hex is valid only when both tools view the exact same PID namespace. On Windows, use Process Explorer or equivalent thread monitors to locate CPU-burning threads.

## 3. Recording JFR to Inspect Activity Across a Time Window

Thread dumps show where threads stood at a few instants. JFR adds execution samples and timed events, checking whether a stack is truly hot, waiting long on locks, or coinciding with GC pauses when latency spikes.

### 3.1. Starting and Stopping a Recording

On a JDK supporting JFR, start a time-bounded recording:

```bash
jcmd <PID> JFR.start name=netty-triage settings=profile duration=120s filename=/tmp/netty-triage.jfr
```

On Windows, supply a valid path such as `C:\Temp\netty-triage.jfr`. The recording automatically stops after 120 seconds. Pick a duration long enough to cover the incident yet short enough to keep file size and overhead bounded.

To manually control dump timing:

```bash
jcmd <PID> JFR.start name=netty-triage settings=profile
jcmd <PID> JFR.check
jcmd <PID> JFR.dump name=netty-triage filename=/tmp/netty-triage.jfr
jcmd <PID> JFR.stop name=netty-triage
```

`JFR.dump` writes captured data so far to a file; `JFR.stop` ends the recording. If using `duration` and `filename`, wait until completion and inspect the generated file. Run `jcmd <PID> JFR.check` to verify recording status.

### 3.2. Reading the Recording

Use the JDK's `jfr` tool for summaries and printing relevant events:

```bash
jfr summary /tmp/netty-triage.jfr
jfr print --events jdk.ExecutionSample,jdk.ThreadPark,jdk.JavaMonitorEnter,jdk.SocketRead,jdk.SocketWrite,jdk.GarbageCollection /tmp/netty-triage.jfr
```

You can open the file in Java Mission Control (JMC) to view timelines, thread activity, hot methods, lock contention, allocations, and GC. Exact event names and detail vary by JDK version, recording settings, and runtime.

Focus on these event groups:

- **Execution samples / CPU:** which methods recur most frequently in EventLoop or worker stack samples. A handler, codec, or serialization call appearing densely explains high CPU.
- **Thread park and monitor enter:** which threads wait longest, on what condition/lock, and whether waits align with slow requests.
- **Socket read/write:** if your JDK and I/O path emit these events, inspect durations, threads, and endpoints. Absence of events does not prove absence of I/O; some Netty native/non-blocking paths may not emit JFR socket events completely.
- **GC and allocation:** whether pauses or allocation spikes coincide with latency spikes. Check both timestamps and durations rather than blaming GC for every latency spike.
- **CPU load and exceptions:** useful for pinpointing CPU spikes or recurring errors if those events are enabled in the recording.

The `profile` configuration carries varying overhead and event coverage across JDK versions. In production, prefer short recordings and verify target disk paths, free space, and permissions upfront. Never leave recordings running indefinitely waiting for an incident without a disk-management plan.

## 4. Capturing Kernel Socket State

Thread dumps reflect Java thread states; socket snapshots reflect kernel TCP states. Combining these two views shows whether the app fails to read/write fast enough, connections stall during handshakes, or peers closed connections.

### 4.1. Linux

Take an overview and per-PID snapshot:

```bash
date -Ins
ss -s
ss -lntp
ss -antp
ss -tanp state established
ss -tanp state close-wait
ss -tanp state time-wait
ss -tanp state syn-recv
ss -tanp state syn-sent
ss -tinp
lsof -nP -p <PID> -i
```

- `ss -lntp` lists TCP listeners. For listening sockets, `Recv-Q` shows connections awaiting `accept`; `Send-Q` shows the active backlog cap.
- `ss -antp` lists TCP sockets along with process info when OS permissions allow.
- `ss -tinp` adds TCP internals such as queues, RTT, retransmissions, and transfer metrics depending on the kernel.
- `lsof` correlates file descriptors/sockets to PIDs; requires appropriate permissions.
- `date -Ins` timestamps the snapshot to align with thread dumps and JFR.

Repeat key commands a few seconds apart to see whether counts and queues are growing, shrinking, or steady. A single isolated snapshot without baseline or trend is rarely conclusive.

### 4.2. Windows

PowerShell can group TCP connections by state and filter by PID:

```powershell
$targetPid = 1234
Get-NetTCPConnection -OwningProcess $targetPid |
  Group-Object -Property State |
  Select-Object Name, Count

Get-NetTCPConnection -OwningProcess $targetPid |
  Sort-Object State, RemoteAddress, RemotePort |
  Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

Get-NetUDPEndpoint -OwningProcess $targetPid
netstat -ano -p tcp
```

`Get-NetTCPConnection` inspects endpoints and TCP states; `netstat -ano` helps cross-reference PIDs with ports quickly. Run the terminal with appropriate privileges if the OS hides process or endpoint details.

### 4.3. Interpreting TCP States

| State | TCP-level meaning | Investigation direction |
|---|---|---|
| `LISTEN` | Socket awaiting new connections | Check bind port, backlog, and accept rate |
| `SYN_RECV` / `SYN_RECEIVED` | Received SYN and awaiting handshake completion | Track counts over time, backlog, accept load, and TCP counters |
| `SYN_SENT` | Outbound connection awaiting handshake reply | Check destination, routes, firewall, DNS, and connect timeout |
| `ESTABLISHED` | Connection established | Compare against expected Channel counts, traffic, and queues; high count alone does not prove a bug |
| `CLOSE_WAIT` | Peer sent FIN, local side has not closed the socket yet | Check `channelInactive` handling, close logic, and error/timeout branches |
| `TIME_WAIT` | Kernel holds state after one side actively closed TCP | Check connection creation/close rates and baseline; many `TIME_WAIT`s can reflect normal connection churn |
| `FIN_WAIT*` / `LAST_ACK` | Connection in the process of closing | Check which side initiated close, peer state, and close timing |

Continuously rising `CLOSE_WAIT` is a notable signal because the local side failed to finish closing the socket after the peer closed. In Netty, inspect Channel close paths, exception handling, timeouts, and whether the application retains Channel references in maps/registries. A few transient `CLOSE_WAIT` sockets can appear normally; a sustained upward trend is stronger evidence.

`TIME_WAIT` typically remains kernel-owned state after the file descriptor closes, so a PID may no longer appear attached to those sockets in `ss -p` or equivalent output. Never conclude a socket leak solely from total `TIME_WAIT` count; compare connection churn rate, connection lifetime, and client/server architecture.

Rising `SYN_RECV` alongside a full accept queue can indicate the server cannot accept fast enough or is under connection pressure. On Linux, if a listener's `Recv-Q` approaches `Send-Q`, inspect the accept EventLoop, CPU, configured backlog, and kernel TCP counters.

### 4.4. Reading Send/Receive Queues

In `ss`, `Recv-Q` and `Send-Q` carry different meanings by socket type and state:

- On connected TCP sockets, persistently large `Recv-Q` indicates the application is not reading data fast enough or the EventLoop is not draining read events promptly.
- Persistently large `Send-Q` indicates the kernel has not drained outbound data, the peer reads slowly, the network is congested, or the app writes faster than the consumer drains.
- On listening sockets, `Recv-Q` is connections awaiting `accept` and `Send-Q` is the effective maximum backlog.

Connect this to Netty's backpressure mechanism: when the outbound buffer crosses the high watermark, the Channel flips non-writable. Check `Channel.isWritable()`, `ChannelOutboundBuffer`, `WriteBufferWaterMark`, pending bytes, and whether the app continues enqueuing writes when peers read slowly. Kernel socket queues and Netty outbound buffers are two distinct layers; monitor both if instrumented.

TCP socket states do not apply to UDP in the same manner. For UDP, use `ss -uapn` on Linux or `Get-NetUDPEndpoint` on Windows to inspect endpoints, PIDs, and ports; never interpret UDP using `TIME_WAIT` or `ESTABLISHED`.

## 5. Combining All Three Evidence Sources to Verify Hypotheses

Build a unified timeline aligned by timestamp, PID, node, and endpoint. Match EventLoop stacks in thread dumps against execution samples/lock events in JFR, then check socket states and queues over the exact same window. For example:

| Observed symptom | Thread dump / JFR | Socket | Hypothesis to verify |
|---|---|---|---|
| Latency rises across many requests | EventLoop repeatedly inside a handler or blocking call; JFR shows samples in that method | `ESTABLISHED`, `Recv-Q` growing or reads stalled | EventLoop blocked or reading too slowly |
| JVM CPU spikes | JFR execution samples cluster in codec, serialization, compression, TLS, or business loops | Sockets remain `ESTABLISHED`; queues climb if app falls behind | CPU-bound processing on EventLoop/worker |
| `CLOSE_WAIT` climbs over time | May show incomplete close/exception paths; JFR may show no special event | Many `CLOSE_WAIT` persisting across snapshots | Application fails to close Channel/socket after peer closes |
| New inbound connections time out | Accept EventLoop busy, blocked, or starved of scheduling | `SYN_RECV` and listener `Recv-Q` climb | Accept backlog under pressure or server failing to accept promptly |
| Outbound connections time out | Stacks may look unblocked because Netty connect is async; inspect callbacks and timeouts | `SYN_SENT` persists long | Destination unresponsive, route/firewall bug, or unsuitable connect timeout |
| Writes slow down | JFR shows write waits or processing; app may enqueue heavily | Large `Send-Q`, rising retransmissions/RTT; Channel may be non-writable | Peer reading slowly, network congestion, or missing backpressure |

### Example: Latency Spikes While CPU Stays Low

Suppose p99 spikes abruptly while JVM CPU stays low and many Channels slow down together. Three thread dumps show one EventLoop persistently inside `channelRead0` calling a synchronous HTTP client. JFR records that thread waiting heavily inside that exact call; socket snapshots show TCP connections remaining `ESTABLISHED` with `Recv-Q` climbing on several sockets.

This evidence set supports the hypothesis that the EventLoop is blocked by synchronous I/O. Inspect the HTTP call, its timeouts, and where it is called inside the handler. Typical remediation is moving the blocking operation to a dedicated executor, dispatching Channel updates back onto the right EventLoop when needed, and returning results asynchronously to the pipeline. After the fix, re-collect all three sources to confirm the EventLoop returns to event processing and queues stop growing.

### Example: Many CLOSE_WAIT Connections

If `CLOSE_WAIT` climbs across multiple snapshots while application Channel counts do not drop, match local/remote tuples against Channel ID logs and close events. Locate code paths skipping `Channel.close()` on exceptions, timeouts, or client cancellations. Also check custom handlers storing Channels/references in maps or registries after connections end. Never forcefully kill all live sockets just to lower the number; fix Channel lifecycle handling and confirm via post-fix snapshots.

### Example: Listener Accept Queue Growing

If a listener's `Recv-Q` climbs near `Send-Q`, verify whether the EventLoop handling accepts is occupied by other handlers. In Netty, `ServerBootstrap` can configure `SO_BACKLOG`, yet raising backlog only absorbs bounded bursts; it cannot fix a blocked EventLoop or processing capacity below connection arrival rate. Compare CPU, thread dumps, accept rate, and retransmission/overflow counters before tuning OS settings.

## 6. Execution Workflow During an Incident

1. **Lock down scope:** record timestamp, node/container, PID, JDK, transport, ports, and metrics showing the incident.
2. **Capture thread dumps:** take three snapshots spaced a few seconds apart; save timestamps and avoid changing app config between captures.
3. **Record JFR:** run a time-bounded recording covering the incident; verify the recording finishes and the file is readable.
4. **Capture socket state:** record listeners, overall TCP states, notable states, and queues; repeat captures to establish trends.
5. **Align the timeline:** mark when latency/timeouts began, which EventLoops or workers show abnormal stacks, prominent JFR events, and socket queue/state shifts.
6. **Form a falsifiable hypothesis:** e.g. "EventLoop X was blocked by synchronous HTTP calls from handler Y between 10:02 and 10:04," listing supporting evidence and missing data.
7. **Verify after change:** re-collect metrics under comparable load; confirm latency, stacks, JFR, and socket queues shift as predicted.

When multiple nodes exist, capture from both an affected node and a healthy node as a control if feasible. Compare matching load, version, and time; differences between nodes often narrow the scope far faster than a single node's snapshots.

## 7. Common Mistakes When Reading Data

- **Assuming `RUNNABLE` means high CPU:** this state also appears during native I/O or polling. Correlate with per-thread CPU and JFR execution samples.
- **Mistaking `Selector.select` for a hung EventLoop:** that is normally healthy idle polling. Look for repeated application stacks combined with growing queues.
- **Concluding deadlock from a single thread dump:** take multiple snapshots, inspect lock owners, and check deadlock reports at the end of the dump if present.
- **Treating all `TIME_WAIT` sockets as socket leaks:** that is usually valid post-close TCP state; check connection churn rate and baseline.
- **Treating all `ESTABLISHED` sockets as leaked connections:** Netty services may intentionally maintain long-lived connections. Compare against expected Channel counts, idle timeouts, and app metrics.
- **Simply raising backlogs or timeouts:** larger limits delay symptoms without fixing blocking handlers, slow-reading peers, or missing backpressure.
- **Mixing data from different times or namespaces:** thread dumps, JFR, and socket snapshots must match the exact PID/node and carry clear timestamps.
- **Assuming JFR records every I/O event:** coverage depends on JDK, settings, and transport path; missing socket events do not rule out network issues.
- **Omitting baselines:** socket counts or wait times are meaningful only relative to normal baselines and trends over time.

## 8. Result Documentation Template

You can use this brief template in incident tickets:

```text
Incident:
Node/container:
JVM PID / JDK / Netty transport:
Time window and timezone:
Symptoms and metrics:
Thread dump:
- Snapshot 1:
- Snapshot 2:
- Snapshot 3:
- Notable EventLoops/workers:
JFR:
- Recording:
- Execution samples / locks / parks / GC / socket events:
Socket:
- Listener and backlog:
- ESTABLISHED / CLOSE_WAIT / TIME_WAIT / SYN_RECV / SYN_SENT:
- Recv-Q / Send-Q / retransmissions:
Hypothesis:
Supporting evidence:
Contradicting or missing evidence:
Verification change:
Post-change results:
```

A solid conclusion names the specific threads or endpoints involved, the time window, evidence from each source, and the verification check performed. When thread dumps, JFR, and socket state do not point to the same cause, keep the hypothesis unverified and capture aligned data for the exact window.
