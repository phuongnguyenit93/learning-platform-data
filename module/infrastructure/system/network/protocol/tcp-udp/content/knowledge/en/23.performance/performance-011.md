# Experimenting Before Changing sysctl or Socket Options

When TCP or UDP performs slowly, a common reflex is to raise send buffers, receive buffers, backlogs, or toggle a socket option. Those changes sometimes help, yet they can also increase memory usage, queuing latency, small-packet rates, or CPU load. A larger number does not automatically make the network faster. Before changing anything, identify the bottleneck, record a baseline, form a testable hypothesis, and run one controlled change at a time.

**sysctl** typically tunes parameters at the kernel or network namespace scope; socket options typically affect a specific socket. Both can interact with OS autotuning, resource caps, and application behavior. This lesson presents a safe experimentation workflow, what metrics to measure, how to inspect current state, TCP/UDP examples, and how to decide whether to keep or roll back a change.

## 1. Start from Symptoms and a Hypothesis

Never pick a parameter solely because its name sounds related to the issue. First, describe the symptom quantitatively:

- Is throughput below target?
- Is p95/p99 latency high while mean latency looks normal?
- Are TCP retransmissions rising?
- Are UDP receive drops or socket queue overflows occurring?
- Are requests waiting to acquire a connection or waiting on `accept`?
- Is CPU high while packet rate is low?
- Are socket buffers frequently full?
- Are connections resetting, timing out, or stalling during connection setup?

Then write a falsifiable hypothesis. For example:

| Symptom | Hypothesis to Test | Evidence Needed |
|---|---|---|
| Low TCP throughput on high-RTT path | Send/receive windows are too small to keep enough data in flight | Throughput, RTT, advertised window, socket memory, and retransmissions |
| UDP datagrams lost during bursts | Receive queue or socket receive buffer cannot absorb arrival rate | UDP receive errors/drops, socket memory, packet rate, and CPU |
| Many new connections rejected | Listen backlog or accept rate cannot handle bursts | SYN backlog, accept queue, pending connections, and accept rate |
| High latency for small messages | App is batching, waiting on ACKs, or hitting scheduling delays | Packet timing, write pattern, RTT, and application latency |
| CPU rises after enlarging buffers | Kernel holds more data or app processes queues slowly | Memory, queue depth, packet rate, context switches, and tail latency |

A good hypothesis specifies a mechanism and a measurement that can confirm or refute it. "Increase buffers to make the network faster" is not a clear hypothesis.

## 2. Create a Repeatable Baseline

A baseline is the measurement under the current configuration before any change. Without a baseline, you cannot tell whether a new configuration is better, worse, or simply reflecting load variation.

A useful baseline records:

1. OS, kernel, runtime, and networking library versions.
2. CPU, RAM, NIC, link speed, MTU, driver, and relevant offload states.
3. Addresses/ports, protocol, topology, RTT, packet loss, and measurement points.
4. Active sysctl settings and socket options.
5. Payload size, client count, connection count, concurrency, and workload duration.
6. Throughput, p50/p95/p99 latency, packet rate, retransmissions, drops, and CPU.
7. Results across multiple runs, including warm-up and actual measurement windows.

Do not compare an off-peak run against a peak-hour run. When possible, run A/B tests in an A-B-A sequence or repeat multiple runs to detect drift over time.

### Metrics to Monitor

| Category | Metrics | Significance |
|---|---|---|
| Application | Request rate, throughput, error rate | Outcomes actually experienced by users |
| Latency | p50, p95, p99, timeouts | Detects tail latency and stalled requests |
| TCP | RTT, retransmissions, duplicate ACKs, congestion window, receive window | Distinguishes packet loss, small windows, and congestion |
| UDP | Receive errors, socket drops, datagram loss, reordering | Detects app/kernel falling behind datagrams |
| Socket | Send/receive queues, buffers, socket counts, states | Identifies queuing or resource exhaustion |
| System | CPU, memory, context switches, softirqs, NIC drops | Reveals bottlenecks outside network parameters |
| Connections | SYN, accept queue, connection churn, `TIME_WAIT` | Analyzes open/close overhead and accept capacity |

Never look only at average throughput. A change might increase throughput by 5% while doubling p99 latency or spiking memory usage; that trade-off may be unacceptable for an interactive service.

## 3. Inspect Current State Before Editing

On Linux, read the relevant parameters rather than changing all sysctls blindly:

~~~bash
sysctl net.core.rmem_max
sysctl net.core.wmem_max
sysctl net.core.rmem_default
sysctl net.core.wmem_default
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
sysctl net.ipv4.tcp_moderate_rcvbuf
~~~

Parameter names and availability depend on kernel, loaded modules, and network namespaces. Some systems may not expose every key in this example.

Inspect socket state:

~~~bash
ss -tinm
ss -uanm
ss -ltn
~~~

`ss -ti` can show TCP info such as RTT, retransmissions, and congestion state; `-m` shows socket memory usage. For UDP, checking socket memory and queues shows whether data is piling up. Exact output depends on `iproute2` and kernel versions.

Inspect protocol statistics:

~~~bash
nstat -az
netstat -s
~~~

`nstat` and `netstat -s` expose system-wide TCP/UDP counters. Take snapshots before and after an identical workload and compare the deltas. Cumulative counters since boot do not pinpoint recent errors on their own.

Interface info:

~~~bash
ip -s link
ethtool -S eth0
~~~

Replace `eth0` with the actual interface name. NIC drops, ring overflows, or driver errors can drop packets even with large socket buffers. Not every driver exposes the same counters.

## 4. Distinguishing sysctl from Socket Options

These two configuration layers have different scopes and lifecycles:

| Type | Typical Scope | Examples | When It Takes Effect |
|---|---|---|---|
| sysctl | Kernel or network namespace | `net.core.rmem_max`, `net.core.somaxconn`, `net.ipv4.tcp_rmem` | Key-dependent: affects new sockets, existing sockets, or system behavior |
| Socket option | One specific socket | `SO_RCVBUF`, `SO_SNDBUF`, `TCP_NODELAY`, `SO_KEEPALIVE` | Usually set on a socket before or during use |
| Application parameter | One client, server, or pool | Batch size, queue limit, timeout, concurrency | Governed by application logic |

`sysctl` is not always global to the whole machine. Linux network namespaces can isolate certain parameters; containers may see a different key set than the host. Conversely, some resources or caps remain shared at the host level.

Socket options can also be capped by sysctls or OS privileges. For example, requesting `SO_RCVBUF` above the allowed limit may be clamped by the kernel. Always verify the effective value after calling `setsockopt`, not just whether the call returned success.

### Blast Radius of a Change

- Changing a `sysctl` can affect many applications sharing the same network namespace or host.
- Setting `SO_RCVBUF` on one socket usually affects only that socket.
- Changing library defaults can affect every socket the application creates afterward.
- Changing parameters inside a container is not automatically equivalent to changing the host.

Prefer testing at the narrowest feasible scope. If an issue affects only one socket of one service, a socket option is a lower-risk experiment than a kernel-wide change.

## 5. Experimenting with TCP Receive/Send Buffers

TCP uses send and receive buffers to hold data awaiting transmission or arrived data not yet read by the application. Buffers relate to flow control, advertised receive window, and the ability to keep data in flight on the link.

A common guiding principle is the bandwidth-delay product (BDP):

\[
BDP = bandwidth \times RTT
\]

For instance, a 1 Gbit/s link with 40 ms RTT has an approximate BDP of:

\[
1{,}000{,}000{,}000 \text{ bit/s} \times 0.04 \text{ s}
= 40{,}000{,}000 \text{ bit}
\]

That equals roughly 5 MB of data in flight. If the effective TCP window is much smaller than BDP, the sender may fail to keep enough data on the link to achieve maximum throughput. However, increasing buffers will not fix packet loss, congestion, CPU bottlenecks, or a slow-reading application.

### Linux TCP Autotuning

Linux automatically tunes TCP receive buffers within configured bounds. `net.ipv4.tcp_rmem` and `net.ipv4.tcp_wmem` specify min/default/max levels used by the kernel for TCP. `net.core.rmem_max` and `net.core.wmem_max` bound general socket buffer requests.

Read current values first:

~~~bash
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
sysctl net.core.rmem_max
sysctl net.core.wmem_max
~~~

Do not raise limits simply because a connection shows low throughput. First inspect `ss -ti` for RTT, congestion window, receive window, and retransmissions. If windows are already large relative to BDP, enlarging buffers may yield no benefit.

### SO_RCVBUF and SO_SNDBUF

An application can request buffer sizes for a socket:

~~~c
int requested = 256 * 1024;
setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
           &requested, sizeof(requested));

int actual = 0;
socklen_t length = sizeof(actual);
getsockopt(fd, SOL_SOCKET, SO_RCVBUF,
           &actual, &length);
~~~

On Linux, the kernel typically accounts for management overhead and the value reported via `getsockopt` can be double what the application requested. `rmem_max`/`wmem_max` limits can also cap requested values. Behavior and units differ across operating systems; measure effective values on the target platform.

On Linux, manually setting `SO_RCVBUF` can disable TCP receive autotuning for that socket. Thus, experiments should compare kernel autotuning against explicit sizing. Do not impose huge buffers on all sockets when only a subset of connections has high BDP.

### Controlled Testing Approach

1. Select one test connection or test client group.
2. Record current buffers, RTT, receive window, congestion window, and throughput.
3. Make a moderate adjustment to one buffer setting.
4. Run the same workload for the same duration.
5. Compare throughput, p99, memory per socket, retransmissions, and queuing.
6. Roll back if gains are unclear or resource cost rises excessively.

If throughput stays flat while socket memory climbs, the change did not address the bottleneck. If throughput improves on high-RTT paths while p99 and memory remain within budget, repeat under competing load and many connections before rolling out broadly.

## 6. Experimenting with UDP Receive Buffers

UDP lacks a transport-level receive window like TCP. If datagrams arrive faster than the application reads them, the socket queue can fill up and the kernel drops datagrams. Raising the receive buffer can absorb short bursts, but will not cure sustained slow application processing.

Signs to watch:

- Rising UDP receive errors.
- Socket memory or receive queue frequently near its limit.
- NIC or kernel reporting packet drops.
- Receive loop or worker CPU running high.
- Datagrams lost in bursts during traffic spikes.

On Linux, `net.core.rmem_max` caps `SO_RCVBUF` requests under normal rules. An application can set `SO_RCVBUF` on a UDP socket and read back the effective size via `getsockopt`.

Example:

~~~c
int requested = 512 * 1024;
setsockopt(fd, SOL_SOCKET, SO_RCVBUF,
           &requested, sizeof(requested));

int actual = 0;
socklen_t length = sizeof(actual);
getsockopt(fd, SOL_SOCKET, SO_RCVBUF,
           &actual, &length);
~~~

After raising the buffer, measure drop counts and queue depth. If drops fall while datagrams wait longer, latency may increase. For real-time media, oversized queues can retain datagrams past their playback deadline; dropping stale data may be better than queuing it further.

### Buffers Do Not Replace Backpressure

UDP does not slow down the sender based on receive buffer occupancy. If the receiver consistently falls behind, enlarging the buffer only delays drops and consumes more memory. The application needs one or more of:

- Sender rate control.
- More efficient datagram batching and processing.
- Multiple workers or `SO_REUSEPORT` where the workload model fits.
- Smaller payload sizes or lower send frequency.
- Dropping stale data if only the latest state matters.
- Application-layer rate-feedback signaling.

## 7. Experimenting with TCP_NODELAY and Small Writes

TCP can use Nagle's algorithm to coalesce small writes while previously sent data remains unacknowledged, reducing tiny segments. For interactive applications performing small writes followed by waiting for replies, coalescing can increase latency.

`TCP_NODELAY` disables Nagle on a TCP socket on supported platforms. It can lower latency for certain small-message workloads, while increasing segment count, packet rate, and header overhead.

~~~c
int enabled = 1;
setsockopt(fd, IPPROTO_TCP, TCP_NODELAY,
           &enabled, sizeof(enabled));
~~~

Before enabling it, check:

- Does the application actually perform many small writes?
- Can those writes be grouped at the application layer into one message?
- Does added latency come from Nagle/delayed ACK or from server scheduling/RTT?
- How will packet rate and CPU change when Nagle is turned off?

Another option is fixing how data is written: combine header and payload fields into one buffer and send once. This cuts syscalls and small segments without toggling socket options.

Do not enable `TCP_NODELAY` on every socket merely because the application wants low latency. Measure p95/p99 latency and packet rate before and after under identical workloads.

## 8. Experimenting with Backlog and Connection Accept Capacity

TCP servers maintain queues for connections mid-handshake and connections that finished the handshake but have not yet been accepted by the application. The `listen` backlog parameter and kernel limits affect burst absorption for new connections.

On Linux, `net.core.somaxconn` caps the listen backlog accepted by the kernel under certain conditions; the backlog passed to `listen()` may be clamped. `net.ipv4.tcp_max_syn_backlog` relates to the incomplete SYN queue. The two parameters serve distinct stages.

Do not raise backlog to hide a slow `accept()` loop. First measure:

- SYN arrival rate and connection completion rate.
- Connections in `SYN-RECV`.
- Whether the accept queue is filling up.
- `accept()` rate and handler initialization time.
- CPU, thread pool, and accept callback duration.

If the accept loop blocks on heavy business logic, decouple accepting from request processing or scale worker capacity appropriately. A larger backlog only absorbs bursts slightly longer; it does not increase sustained processing throughput.

Backlog parameters and queue reporting differ across operating systems. Do not translate Linux values directly to Windows or BSD without consulting platform documentation.

## 9. One Parameter, One Hypothesis, One Experiment

Changing several parameters at once makes it impossible to tell which factor produced the result. A concise A/B workflow:

| Phase | Action |
|---|---|
| A — Baseline | Keep current settings, run standard workload, save metrics |
| B — Hypothesis | State which mechanism the parameter should affect and which metrics will shift |
| C — Change | Adjust one parameter or inseparable group; record old and new values |
| D — Measure | Re-run identical workload, duration, load, and measurement points |
| E — Repeat | Run multiple times, alternating A/B order if possible to control drift |
| F — Decide | Keep, tune, or roll back based on goals and guardrails |

Example hypothesis: "Increasing `SO_RCVBUF` on the receiver's UDP socket from its current value to a test size will reduce `UdpRcvbufErrors` during a 10-second burst without raising p99 by more than 5 ms or exceeding the memory budget."

This hypothesis defines clear pass and stop criteria. It is far better than "raise buffer to stop packet loss" because it can be measured and falsified.

### Selecting a Representative Workload

The workload should reflect real operations:

- Small and large payloads.
- Single peer and multiple peers.
- One long-lived connection and many short-lived connections.
- Steady load and bursts.
- Low RTT and high RTT.
- Clean path and controlled loss/jitter in a test environment.
- Cold starts and warm/reused connections.

`iperf3` can generate TCP or UDP load to probe the path:

~~~bash
# TCP throughput
iperf3 -c 192.0.2.10 -t 30

# UDP at a controlled target rate
iperf3 -c 192.0.2.10 -u -b 50M -t 30
~~~

`192.0.2.10` is a documentation IP; substitute your test host. For UDP, pick a bitrate suited to the link and monitor loss/jitter. Never start at an excessively high rate on a shared network. `iperf3` measures path capacity under its own traffic model; it does not replace realistic application benchmarks.

## 10. Measuring Before and After with System Tools

### Linux

Snapshot current configuration values:

~~~bash
sysctl net.core.rmem_max
sysctl net.core.wmem_max
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
~~~

Inspect TCP:

~~~bash
ss -tinm
nstat -az
~~~

Inspect UDP:

~~~bash
ss -uanm
netstat -su
~~~

Inspect interfaces:

~~~bash
ip -s link
ethtool -S eth0
~~~

To compare counters, take a snapshot before the workload, run for an exact duration, snapshot again, and calculate deltas. Counters can increment due to unrelated host traffic; use network namespaces or dedicated test hosts when isolation is needed.

### Windows

Windows does not use the same Linux `net.*` sysctl hierarchy. Start with:

~~~powershell
netsh int tcp show global
Get-NetTCPSetting
Get-NetAdapterStatistics
Get-NetUDPEndpoint
Get-NetTCPConnection
~~~

These commands reveal part of TCP configuration, endpoints, and adapter statistics. Socket options are configured via Winsock or application libraries. Consult Windows documentation for each parameter; never guess Windows registry edits by translating Linux sysctl names.

### Packet Captures

Wireshark helps verify:

~~~text
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.window_size
udp.port == 9000
~~~

Captures can be affected by checksum offload, segmentation offload, and capture placement. For instance, a sending-host capture may display large segments before the NIC splits them into wire frames. When comparing sizes and packet rates, note whether captures were taken at host, switch mirror, or receiver.

## 11. Example Experiment with Rollback

Suppose a UDP receiver drops datagrams during short bursts. Steps:

1. Verify the application binds the right socket and the receive loop does not block for long durations.
2. Record current `SO_RCVBUF` via `getsockopt`.
3. Record UDP receive errors/drops, socket memory, CPU, and p99.
4. Run a fixed-rate, fixed-datagram-size, fixed-duration burst.
5. Update `SO_RCVBUF` on the test socket and read back the effective value.
6. Re-run the exact burst and compare counter deltas.
7. If drops decline, check queuing latency and memory under sustained load.
8. If there is no improvement or guardrails degrade, restore the old value and verify metrics return to baseline.

For `sysctl`, record the current value before modifying:

~~~bash
sysctl net.core.rmem_max
~~~

In an isolated test environment, change one key to the hypothesized and approved value:

~~~bash
sudo sysctl -w net.core.rmem_max=<test_value>
~~~

`<test_value>` is a placeholder, not a ready-to-run command. Never use one universal number for every host. After testing, restore the exact prior value:

~~~bash
sudo sysctl -w net.core.rmem_max=<previous_value>
~~~

Runtime `sysctl` changes do not survive reboot, yet take effect immediately and can impact multiple sockets/processes. Do not persist changes to config files or roll out broadly until validated with documented outcomes and operational procedures.

### Experiment Stop Criteria

Stop and roll back if:

- Packet loss or retransmissions rise past threshold.
- p95/p99 latency degrades significantly.
- Socket memory or host-wide memory climbs to unsafe levels.
- Softirq CPU or packet-processing CPU spikes sharply.
- Pending connections or timeouts increase.
- Other services in the same host/namespace are impacted.
- You cannot reliably restore the previous configuration.

## 12. Why Can Increasing Buffers Worsen Latency?

Large buffers absorb bursts, yet also allow more data to wait in line. If the application or network falls behind, data lingers in queues—a phenomenon tied to bufferbloat.

For example, a UDP receiver receives datagrams faster than workers process them. Enlarging the receive buffer may lower immediate packet drops, yet queues build up and stale data gets processed late. In telemetry, newer state may already have arrived while workers still process old samples. In real-time media, packets past their playback window are useless.

Likewise, an oversized TCP send buffer lets the application enqueue large amounts of data before the network drains it. That can mask backpressure and increase latency as queues stretch. Higher throughput in a bulk test does not guarantee better interactive latency.

Thus, buffer evaluations must inspect throughput, queue depth, latency percentiles, and memory—not drop counts alone.

## 13. Changes Not to Apply as Universal Recipes

Certain parameters circulate widely on forums or old runbooks, yet should not be applied blindly:

- Setting `net.core.rmem_max` and `net.core.wmem_max` to huge values on every server.
- Raising `net.core.somaxconn` without measuring the accept queue and accept rate.
- Switching the system-wide congestion control algorithm based on a single synthetic test.
- Disabling TCP timestamps, SACK, or safety mechanisms just to save a few header bytes.
- Enabling `TCP_NODELAY` on every socket without checking packet rates and write patterns.
- Enlarging UDP buffers while the receive loop or workers are already CPU-saturated.
- Changing MTU, offloads, or NIC rings at the same time as socket buffers, making root cause impossible to isolate.

TCP/IP behavior depends on kernel, driver, workload, RTT, and link characteristics. Settings tuned for a WAN file-transfer host can waste memory and inflate tail latency on a small-request API server.

## 14. Distinguishing Tuning from Fixing Design Flaws

Not every performance issue is solved by `sysctl` or socket options:

| True Root Cause | Preferred Remediation |
|---|---|
| Application reads socket too slowly | Profile handlers, eliminate blocking, improve workers/queues |
| Opening a new connection per request | Connection pooling or persistent connections |
| Too many tiny syscalls | Batching, application buffering, vectored I/O where appropriate |
| UDP sender exceeds receiver capacity | Rate control, batching, worker scaling, admission limits |
| Packet loss on link/NIC | Inspect cables, Wi-Fi, drivers, NIC counters, routes, and congestion |
| Slow DNS or TLS handshake | Appropriate caching, connection reuse, session resumption, and stage-by-stage timing |
| Overly long queues | Backpressure, bounded queues, load shedding, and faster processing |
| High physical RTT | Adjust placement/topology or application protocol; buffers do not erase propagation delay |

Kernel tuning should be chosen only when measurements prove a specific kernel/socket cap blocks the goal.

## 15. Standard Process Before Changing Configuration

1. **State the goal:** e.g., reduce UDP drops during bursts without pushing p99 past threshold.
2. **Measure baseline:** run a repeatable workload and save configs, metrics, logs, and needed captures.
3. **Locate the bottleneck layer:** application, queue, socket, TCP/UDP, IP, NIC, or intermediate network.
4. **Write a hypothesis:** specify the parameter, mechanism, and expected metric changes.
5. **Start narrow:** test on one socket, one process, or one network namespace before host-wide changes.
6. **Change one variable:** log old value, new value, timestamp, and operator.
7. **Measure the same workload:** repeat and compare p50/p95/p99, throughput, loss, retransmissions, memory, and CPU.
8. **Verify guardrails:** confirm no regressions in sibling services, tail latency, or resource consumption.
9. **Roll back if needed:** restore old values and verify metrics return to baseline.
10. **Roll out safely:** only after repeatable success, with documentation, monitoring, and a rollback plan.

## 16. Key Takeaways

- Never alter `sysctl` or socket options on gut instinct; start from symptoms and a testable hypothesis.
- Baselines must document config, workload, RTT, payloads, concurrency, throughput, latency percentiles, loss, retransmissions, CPU, and memory.
- `sysctl` generally operates at kernel/network-namespace scope; socket options apply per socket. Both can be capped and vary across OSes.
- TCP buffers must be evaluated alongside BDP, receive window, congestion window, and autotuning.
- UDP receive buffers can absorb bursts, yet cannot replace rate control or speed up receiver processing.
- `TCP_NODELAY` can cut latency for small writes while raising packet rate; inspect write patterns and packet captures first.
- Larger backlogs do not make applications accept faster; measure SYN queues, accept queues, and processing rates.
- Measure throughput, p95/p99, queue depth, drops, retransmissions, CPU, and memory together. Larger buffers can trade fewer drops for higher queuing latency.
- Test one change in a narrow scope, record old values, set guardrails, and prepare a rollback.
- Tuning is no substitute for fixing application bugs, adding backpressure, optimizing topology, or resolving NIC/link faults.

### Self-Check

1. Why can raising `SO_RCVBUF` reduce UDP drops during bursts while still increasing latency?
2. How does BDP relate to the receive window and TCP throughput on high-RTT paths?
3. On Linux, why must you read back `SO_RCVBUF` using `getsockopt` even after `setsockopt` succeeds?
4. How does `TCP_NODELAY` alter small-write sending behavior, and which metrics must you monitor?
5. Which queues do `net.core.somaxconn` and `net.ipv4.tcp_max_syn_backlog` govern? Why doesn't raising them fix a slow accept loop?
6. A benchmark shows throughput up 8%, p99 up 40%, and memory per socket doubled. What would you decide?
7. Why test a change in one socket or network namespace before applying a host-wide `sysctl`?
8. Give one example where a performance issue should be fixed in the application or NIC rather than changing socket buffers.
