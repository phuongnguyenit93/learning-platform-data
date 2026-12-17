# Controlling Connection Capacity, Buffers, and Resources

A TCP/UDP service can stop accepting connections or drop datagrams even when CPU is below 100%. The cause often lies in resource limits: file descriptor counts, accept queues, socket buffers, kernel memory, ephemeral ports, worker counts, or the speed at which the application consumes data. Stable operation requires knowing what resources each connection consumes, how much work queues are holding, and which limit will be hit first.

No single parameter dictates maximum connection count. Actual capacity emerges from multiple simultaneous constraints: process resources, kernel settings, OS configuration, memory budget, application architecture, network path, and live workload. Increasing backlogs or socket buffers can absorb brief bursts, yet it also raises memory usage and queueing latency if consumers fall behind.

After this lesson, you will be able to:

- Distinguish listen backlog, SYN queue, accept queue, and active connections.
- Estimate resources consumed per TCP connection and UDP socket.
- Inspect file descriptors, ephemeral ports, socket memory, and queues on Linux.
- Understand send buffers, receive buffers, autotuning, and advertised receive windows.
- Choose appropriate limits for workers, connection pools, queues, and timeouts.
- Recognize symptoms of file descriptor, port, memory, or receive queue exhaustion.
- Use TCP/UDP metrics to separate application overload from network issues.
- Design load tests and capacity plans with headroom, alert thresholds, and recovery paths.

## 1. Resource Model of a Connection

A TCP connection is typically identified by a tuple consisting of protocol, source address/port, and destination address/port. For each connection, the kernel maintains dedicated state: sequence space, ACK state, congestion control, receive window, retransmission timers, socket buffers, and routing information. The application usually holds a file descriptor representing the accepted socket.

Consequently, adding connections can increase:

- Process file descriptors.
- Kernel socket memory and TCP metadata.
- Allocated or allocatable send/receive buffers.
- Entries in socket/conntrack/firewall tables.
- Workers, tasks, coroutines, or in-app state.
- Timers, keepalive probes, TLS state, and application session state.
- CPU for packet processing, encryption, parsing, and context switching.

UDP has no mandatory transport connection state like TCP. Still, each UDP socket consumes a file descriptor, socket memory, a receive queue, and metadata; the application itself may track sessions, peer tables, or reliability state. Sharing one UDP socket across many clients reduces socket count, while increasing queue management, peer demultiplexing, and concurrency demands.

| Component | TCP server | UDP server |
|---|---|---|
| Listening socket | One listening socket receiving SYNs and new connections | One socket bound to a port receiving datagrams |
| Per-peer socket | Usually a dedicated socket after `accept` | Can use one shared socket or multiple sockets depending on design |
| Transport state | Sequence, ACK, congestion, timers, window | No equivalent transport connection state |
| Buffers | Per-socket send and receive buffers | Per-socket send/receive queues |
| App state | Session/request/connection state | Peer/session state if needed by application |
| Common pressures | FDs, accept queue, socket memory, ephemeral ports | Receive queue overflow, packet bursts, per-peer state, and CPU |

## 2. Three Distinct Concepts: Backlog, Queue, and Active Connections

When a TCP server calls `listen()`, the kernel maintains queues supporting connection establishment. On Linux, distinguish:

- **SYN queue:** holds connection requests currently mid-handshake, prior to completing the handshake.
- **Accept queue:** holds connections that completed the handshake but have not yet been dequeued by the application calling `accept()`.
- **Listen backlog:** the limit passed by the application to `listen()` for the completed-connection queue; the effective value is capped by system limits such as `net.core.somaxconn`.

Linux also has `tcp_max_syn_backlog` controlling limits on incomplete SYN requests under certain conditions. SYN cookies can alter how the kernel handles SYN queue pressure. Never treat listen backlog as the cap on total active TCP connections.

A server can simultaneously have:

- 1 listening socket.
- 500 accepted, active connections.
- 100 handshake-completed connections waiting to be accepted.
- Some number of SYNs awaiting handshake completion.

If the application calls `accept()` slowly, the accept queue can fill up even while the server still has capacity to handle requests once connections are accepted. If the SYN queue comes under pressure, clients may see handshake timeouts or retries. If the file descriptor limit is hit, `accept()` can fail even when the queue holds entries.

### 2.1. Connection Lifecycle Illustration

~~~mermaid
flowchart TD
    A[Client sends SYN] --> B[SYN queue / handshake]
    B -->|Handshake completes| C[Accept queue]
    C -->|App calls accept| D[Accepted socket]
    D --> E[Worker or event loop processes]
    E --> F[Close socket and release resources]
    C -->|Queue full| G[Wait, retry, or impacted per config]
    B -->|SYN queue under pressure| H[Retry, timeout, or SYN cookie]
~~~

This diagram outlines the general stages. Exact behavior when queues fill depends on kernel, sysctl settings, SYN cookies, firewalls, and client retries.

### 2.2. Inspecting Backlogs on Linux

~~~bash
# System-wide accept backlog cap
sysctl net.core.somaxconn

# SYN backlog limit
sysctl net.ipv4.tcp_max_syn_backlog

# Listen overflow and drop stats if exported by kernel
nstat -az | grep -E 'ListenOverflows|ListenDrops|Syncookies'

# View listening sockets and current queues
ss -lnt
~~~

In `ss -lnt` output, the `Recv-Q` and `Send-Q` columns for listening sockets typically show the count of connections awaiting `accept()` and the effective backlog limit, respectively. Exact formatting depends on `iproute2`/kernel version. For established sockets, `Recv-Q`/`Send-Q` mean something different: bytes waiting for the application to read or waiting to be sent.

## 3. File Descriptors as a Real Limit

On Unix-like systems, processes access sockets through file descriptors (FDs). A TCP server typically needs at least one FD for the listening socket and one FD per accepted connection, in addition to FDs for logs, files, pipes, databases, and other resources.

If a process hits its FD limit, socket operations can fail with `EMFILE` (process out of FDs). If the entire system exhausts the file table, `ENFILE` can occur. These errors differ from connection refused or packet loss.

Inspection commands:

~~~bash
# Soft/hard FD limits of current shell
ulimit -Sn
ulimit -Hn

# Total open FDs for a process
ls /proc/1234/fd | wc -l

# Process FD limit
cat /proc/1234/limits | grep -i 'open files'

# Kernel FD overview
cat /proc/sys/fs/file-nr
~~~

Replace `1234` with the PID of the target process. Do not run commands to change limits without knowing which configuration your service manager applies.

### 3.1. Calculating an FD Budget

If a service holds 2,000 TCP connections, each taking one FD, plus listening sockets, logs, database pools, and internal FDs, total FDs can significantly exceed the raw connection count.

Illustrative rough budget:

| FD group | Estimated |
|---|---:|
| Accepted TCP connections | 2,000 |
| Listening sockets | 10 |
| Database/client pools | 100 |
| Logs, metrics, pipes, and other files | 80 |
| Headroom for bursts/rotation | 310 |
| Suggested total budget | 2,500 |

This is a capacity-planning example, not a universal default. Measure actual FDs on the process under representative load. Include headroom so limits are not breached during deploys, reconnect bursts, or log rotation.

### 3.2. Setting Service Limits

For systemd-managed services, `LimitNOFILE` can be configured in the unit or drop-in file. Verify the process's effective limit after restarting; changing shell `ulimit` does not necessarily affect an already running service.

~~~bash
systemctl show my-service -p LimitNOFILE
cat /proc/1234/limits | grep -i 'open files'
~~~

Do not raise limits infinitely. Higher FD limits let a process open more sockets, yet every socket still consumes kernel memory, CPU, and state. Raising the limit without controlling connection rates may simply shift the failure to RAM exhaustion or worker overload.

## 4. Ephemeral Ports and Outbound Connection Capacity

TCP clients typically use ephemeral source ports when connecting to servers. A connection is identified by its tuple; the same local port can appear with different remote endpoints, whereas an identical tuple cannot represent two simultaneous connections in the same network namespace.

An application opening many short-lived outbound connections can face ephemeral port pressure, especially when connecting to a single destination while closed connections remain in `TIME_WAIT`. NAT gateways also enforce their own mapping/port limits.

Linux inspection:

~~~bash
sysctl net.ipv4.ip_local_port_range
ss -tan state time-wait | wc -l
ss -s
~~~

The port range shows which local ports the kernel can auto-assign under current configuration. `TIME_WAIT` is a normal TCP state after an active close, ensuring delayed segments and final ACKs are handled safely. Do not arbitrarily disable or slash `TIME_WAIT` to paper over port exhaustion.

Reduce connection churn via connection pooling, sensible keepalives, connection reuse, concurrent reconnect limits, and backoff with jitter. When scaling outbound traffic, check port ranges, NAT capacity, destination count, and connection lifetimes together.

## 5. Socket Send Buffers and Receive Buffers

TCP sockets maintain buffers for outgoing and incoming data:

- **Send buffer:** holds data written by the application to the socket that TCP has not finished sending/ACKing per stack rules.
- **Receive buffer:** holds bytes received by the TCP stack that the application has not read yet.

If the application writes faster than the network can transmit, the send buffer can fill and `send()` blocks or returns a partial write/`EAGAIN` depending on socket mode. If the peer sends faster than the application reads, the receive buffer grows; as it fills, TCP advertises a smaller receive window or zero window to throttle the sender.

Socket buffers consume memory. Maximum configured values do not mean the kernel allocates that full amount immediately for every socket; allocation and autotuning depend on workload, kernel, and memory pressure. Even so, overly large buffers across thousands of connections can create a huge memory footprint.

### 5.1. Distinguish Receive Window from Congestion Window

- **Receive window (rwnd):** advertised by the receiver to reflect remaining receive capacity so the sender does not overflow buffers.
- **Congestion window (cwnd):** maintained by the sender to bound in-flight data according to network congestion.
- **Send/receive socket buffers:** local memory areas queuing outgoing/incoming data.

The amount of data TCP can place into the network is typically bounded by `min(cwnd, rwnd)`, among other constraints. Increasing the receive buffer does not automatically raise `cwnd`; raising `cwnd` also does nothing if the application fails to drain its receive queue.

### 5.2. Inspecting Buffers and Memory

~~~bash
# Default/max Linux socket buffer limits
sysctl net.core.rmem_default
sysctl net.core.rmem_max
sysctl net.core.wmem_default
sysctl net.core.wmem_max

# TCP receive buffer autotuning range
sysctl net.ipv4.tcp_rmem

# TCP send buffer autotuning range
sysctl net.ipv4.tcp_wmem

# Per-socket memory/queues
ss -m -tin
~~~

In `ss -m`, fields like `skmem` show current memory used, allowed limits, and socket bounds depending on `iproute2` formatting. Check your system's `ss(8)` man page to interpret each column accurately.

### 5.3. Autotuning and `SO_RCVBUF`/`SO_SNDBUF`

Linux can autotune TCP receive buffers based on connection conditions within configured bounds. Manually setting `SO_RCVBUF` or `SO_SNDBUF` can disable or constrain autotuning.

On Linux, reading back `getsockopt(SO_RCVBUF/SO_SNDBUF)` may return double the value requested because the kernel accounts for bookkeeping overhead; `net.core.rmem_max`/`wmem_max` also caps the effective value. This is a platform implementation detail, not a portable rule across all operating systems.

Do not enlarge buffers blindly just because throughput is low. First check RTT, `cwnd`/`rwnd`, application read/write rates, socket memory, and packet captures. Larger buffers can absorb bursts better while also increasing queueing latency and memory pressure.

## 6. UDP Receive Queues and Packet Drops

UDP has no transport flow control to force the sender to slow down when the receiver lags. If datagrams arrive faster than the application reads them, the receive queue can fill and the kernel drops new datagrams. The sender may have no visibility into those drops.

Common causes:

- Receiver does not call `recvfrom()`/`recvmsg()` fast enough.
- A single thread spends too long processing one payload before reading the next datagram.
- Receive buffer is too small for the burst size.
- CPU saturation or scheduling delays.
- Datagram rate too high, packets too large, or too many peers sending concurrently.
- NIC backlog, softnet backlog, or socket queue overflows before reaching the application.

Inspection commands:

~~~bash
# UDP sockets and memory
ss -uanm

# UDP errors and receive buffer errors
nstat -az | grep -E 'Udp(InErrors|RcvbufErrors|SndbufErrors|InDatagrams|NoPorts)'

# Interface drop/error counters
ip -s link

# Network softnet statistics
cat /proc/net/softnet_stat
~~~

Counter names and interpretations can vary across kernels. Increasing `UdpRcvbufErrors` signals a need to examine receive queues/buffers; it does not on its own distinguish drops at the interface from slow application reads. Cross-check NIC counters, softnet stats, socket queues, and captures.

### 6.1. `SO_RXQ_OVFL`

Linux supports the `SO_RXQ_OVFL` socket option to pass ancillary data to the application reporting how many packets were dropped due to socket receive queue overflow since socket creation. The application must use `recvmsg()` and parse control messages (`cmsg`) properly; plain `recvfrom()` does not expose this ancillary data.

This counter is helpful for attributing drops to a specific socket. It does not count every loss along the network path, does not catch drops occurring before the socket queue, and can wrap depending on counter width. Read deltas between samples and pair them with application-protocol sequence IDs.

## 7. Estimating Per-Connection Memory

Do not take a fixed number off the Internet as the memory cost for every TCP connection. Real memory usage depends on kernel version, buffer autotuning, socket options, TLS/application state, traffic direction, RTT, queue depth, and load level.

Build a budget through measurement:

1. Run the service idle with a known connection count.
2. Record process memory, kernel socket memory, and FD count.
3. Add connections in controlled steps.
4. Measure memory deltas once the system stabilizes.
5. Repeat under representative traffic, since buffers grow on demand.
6. Separate user-space memory from kernel socket memory where tools permit.

Rough estimate:

~~~text
total connection memory
    ≈ connection count × measured memory per connection
      + fixed process memory
      + worker/queue memory
      + safety headroom
~~~

For example, if measurements under representative workload show each connection uses on average 48 KiB in the kernel and 12 KiB in user space, 5,000 connections represent roughly 300 MiB for that portion alone, excluding fixed process memory, TLS state, queues, and burst buffers. This is an illustrative calculation; always measure on your actual kernel and application.

### 7.1. Headroom and Operational Limits

Set capacity targets below hard limits to leave room for:

- Connection bursts during deploys/reconnects.
- Traffic spikes and transient queues.
- FDs for logs, health checks, metrics, and dependencies.
- Kernel memory for packet/connection bursts.
- Worker restarts or rolling deployments skewing connection distribution.
- Connections not immediately cleaned up after timeout/close.

Sizing exactly to the maximum connection count seen in a load test without headroom allows a minor spike to trigger cascading failures.

## 8. Connection Pools, Worker Pools, and Concurrency Limits

Keeping TCP connections open longer generally cuts handshake, TLS setup, ephemeral port churn, and CPU costs. Connection pooling reuses connections to databases or downstream services, though overly large pools can exhaust FDs and memory on both client and server.

Worker pools cap concurrently executing tasks. If connections outnumber workers, data sits in socket receive buffers or application queues waiting for a worker. Larger queues do not make a system process faster; they merely delay overload detection and inflate latency.

Architectural options:

- **Thread-per-connection:** straightforward, but thread stacks, scheduler overhead, and context switching grow with connections.
- **Event loop/async I/O:** handles many sockets with fewer threads, yet must avoid blocking callbacks stalling the event loop.
- **Bounded worker pool:** limits concurrency and protects downstream dependencies.
- **Connection pool:** reuses dependency connections; configure max size, idle timeout, and acquisition timeout.
- **Admission control:** rejects or defers new work when the system nears saturation.

Do not size concurrency purely by core count. Network tasks may wait on I/O, while CPU work, TLS, serialization, and databases can become bottlenecks. Measure throughput, queue depth, CPU, and tail latency as you step up worker counts.

## 9. Using Little's Law to Estimate Concurrency

Little's Law relates average work items in a system (`L`), average arrival/completion rate (`\lambda`), and average residence time (`W`):

\[
L = \lambda W
\]

For example, a service processing an average of 800 requests/second where each request takes 50 ms (0.05 seconds):

\[
L = 800 \times 0.05 = 40
\]

On average, roughly 40 requests are in the system at steady state. This gives average concurrency under model assumptions—not optimal worker count or maximum capacity.

If queues grow continuously, arrival rate exceeds service rate over the observation window or the system is not in steady state. Increasing queue capacity only increases wait times; you need to raise service capacity, reduce arrival rate, or apply admission control.

## 10. Queue Sizing and Backpressure

Queues absorb brief bursts when consumers slow down momentarily. Too small a queue drops/rejects prematurely; too large a queue inflates memory and worsens tail latency.

A simple burst-queue approximation:

~~~text
queue capacity (items)
    ≈ excess arrival rate (items/s) × burst duration (s)
~~~

For example, a producer sends 1,200 messages/s while a consumer processes 1,000 messages/s over a 3-second burst:

~~~text
excess rate = 1,200 - 1,000 = 200 items/s
needed burst buffer ≈ 200 × 3 = 600 items
~~~

600 only absorbs the assumed burst. If overload persists, the queue keeps growing and eventually fills. Enforce queue bounds, an explicit full-queue policy, and queue age/depth metrics.

Backpressure can be applied through:

- TCP receive window shrinking automatically as receive buffers fill.
- Application temporarily pausing socket reads to throttle the sender via TCP.
- Bounded queues and caps on in-flight tasks.
- Pausing request acceptance or returning retryable overload errors.
- Per-client/per-tenant rate limits.
- UDP application-protocol credits, pacing, or rate feedback.

TCP flow control does not protect the entire pipeline. If the application drains sockets rapidly into unbounded internal queues, receive buffers stay empty while application memory runs out. Backpressure must extend end-to-end from network sockets through workers to dependencies.

## 11. Timeouts, Keepalives, and Connection Lifetimes

Long-lived connections hold FDs, socket memory, TLS state, and application sessions. Timeouts reclaim dead connections, whereas overly aggressive timeouts cut off slow or mobile clients.

Distinguish:

- **Connect timeout:** maximum time to establish a connection.
- **Read/write timeout:** bounds an I/O operation or stalled progress interval.
- **Request deadline:** total budget for a request, usually covering queuing and processing.
- **Idle timeout:** time a connection sits with no application activity before closing.
- **TCP keepalive:** TCP-layer probe detecting unresponsive peers/paths after idle time; OS defaults can be quite long.
- **Application heartbeat:** application-layer message capable of checking liveness and custom protocol state.

TCP keepalive does not replace request timeouts and does not verify healthy application processing. A process can still answer TCP ACKs while worker threads are hung. Application health checks must verify essential dependencies and state.

Coordinate connection lifetimes and idle timeouts across load balancers, NATs, proxies, and servers. If a middlebox has a shorter idle timeout than endpoints, connection state can be evicted mid-path while both processes believe the socket remains open.

## 12. TCP Backlogs and Connection Storms

During service restarts or deployments, many clients may reconnect nearly simultaneously. Connection storms spike SYN rate, accept rate, TLS handshake CPU, and worker initialization. Large backlogs can absorb short bursts, but cannot replace accept/handshake capacity.

Mitigations:

- Client reconnects with exponential backoff and jitter.
- Cap concurrent reconnects.
- Use health/readiness gates so traffic routes only once the service is ready.
- Warm up dependencies and connection pools at a controlled rate.
- Monitor SYN rate, accept rate, `ListenOverflows`, and TLS handshake latency.
- Apply load shedding when worker queues or FD usage cross thresholds.

Do not enlarge the backlog without measuring accept rate. If the application accepts 100 connections/s while clients open 5,000 connections/s continuously, queues will still fill regardless of backlog size.

## 13. UDP Capacity: Packet Rate and Receive Path

UDP workloads are frequently bottlenecked by packet rate and per-datagram processing cost rather than bit rate alone. Many small datagrams generate heavy interrupt/softirq and syscall overhead even at modest Mbit/s.

Factors to measure:

- Datagrams per second (pps) and bytes per second.
- Datagram sizes and size distribution.
- Peer/flow count and how sockets are sharded.
- NIC RX queues, CPU affinity, and softirq utilization.
- Socket receive queues and `SO_RXQ_OVFL`.
- Processing time per datagram and application queue depth.
- UDP errors, fragmentation, and ICMP feedback where present.

If a single UDP socket receives traffic across multiple cores/NIC queues, one single receiver thread can become a bottleneck. Consider multiple sockets, `SO_REUSEPORT`, worker sharding, or packet steering, benchmarking and verifying peer distribution semantics.

### 13.1. Datagram Size and MTU

Datagrams exceeding the path MTU can trigger IP fragmentation on some paths; losing one fragment breaks reassembly for the entire datagram. Some networks/firewalls drop fragments. Oversized datagrams also increase buffer footprints and copy costs.

Size payloads based on path MTU and IP/UDP/tunnel overhead. On standard 1500-byte IPv4 Ethernet without IP options or tunnels, maximum unfragmented UDP payload is under 1472 bytes; IPv6 and encapsulations yield different limits. Do not hardcode 1472 for all networks; account for path MTU discovery and tunnel overhead.

## 14. Limits and Queues on Linux: Inspection Commands

The following commands primarily read current state:

~~~bash
# Socket summary and TCP states
ss -s
ss -lnt
ss -tan state established
ss -uanm

# Per-socket memory
ss -m -tin

# Shell and process FD limits
ulimit -n
cat /proc/1234/limits

# Port range and buffer settings
sysctl net.ipv4.ip_local_port_range
sysctl net.core.rmem_max net.core.wmem_max
sysctl net.ipv4.tcp_rmem net.ipv4.tcp_wmem

# TCP/UDP counters
nstat -az

# Interface counters
ip -s link
~~~

Replace the example PID with the actual process ID. `/proc` files and counters may be absent or restricted inside containers. Record timestamps and deltas between readings; a single cumulative snapshot does not reveal error rates.

## 15. Resource Exhaustion Symptoms and How to Distinguish Them

| Symptom | Evidence to check | Likely cause |
|---|---|---|
| `accept()` reports Too many open files | FD count, `/proc/PID/limits`, `EMFILE` | Process hit `RLIMIT_NOFILE` |
| System reports file table overflow | `/proc/sys/fs/file-nr`, `ENFILE` | Kernel file table under pressure |
| TCP connection timeouts under load | SYN/accept queue, `ListenOverflows`, CPU, packet capture | Backlog/accept path or network drops |
| Client receives connection refused | RST, listener state, bind address/port | No listener or endpoint actively rejecting |
| UDP datagrams missing at receiver | `UdpRcvbufErrors`, `SO_RXQ_OVFL`, NIC/softnet counters | Receive queue or packet-processing overload |
| Memory grows with connections | `ss -m`, process RSS, socket count | Growing socket buffers or application sessions |
| Outbound connects fail under high churn | Ephemeral range, `TIME_WAIT`, NAT mappings | Port/tuple pressure or NAT capacity |
| p99 rises while throughput stalls | Queue depth/age, worker saturation, `cwnd`/`rwnd`, CPU | Queueing or downstream bottleneck |
| `CLOSE_WAIT` builds up over time | `ss` state, FD owner, app cleanup logs | Application failing to close sockets after EOF |
| UDP send succeeds while receiver misses data | Sequence IDs and receiver counters | Successful send API does not guarantee delivery |

Never diagnose resource exhaustion from a single symptom. Connection timeouts, for example, can stem from firewall drops, routing, or server overload. Combine socket states, counters, logs, and multi-point captures.

## 16. Designing Capacity Limits and Overload Policies

A service should define explicit caps for:

- Total TCP connections and per-tenant/per-client connections.
- In-flight requests per connection.
- Total workers and queue capacity.
- Connection pools to databases/downstream services.
- UDP datagram rate and maximum payload size.
- Total memory for queues, caches, and session state.
- FD usage and alert thresholds.
- Wait times for queues, connect, read/write, and request deadlines.

When limits are reached, the system must react intentionally:

- Reject new connections/requests in a protocol-appropriate manner.
- Return overload status or `retry-after` at the application layer when possible.
- Drop UDP datagrams per policy with logs/counters rather than exhausting memory.
- Prioritize critical traffic or tenants with explicit quotas.
- Throttle producers or ask clients to back off.
- Protect health checks and the control plane so the service remains manageable while the data plane is overloaded.

Never leave queues unbounded. Unbounded queues convert overload into unbounded latency and memory exhaustion. Bounded queues make systems fail fast, stay observable, and recover cleanly.

## 17. Alerts, Thresholds, and Headroom

Do not alert only after hitting hard ceilings. Track trends and set tiered thresholds:

| Metric | Example early warning | Example action threshold |
|---|---:|---:|
| FD usage / limit | > 70% | > 85% |
| Accept queue occupancy | > 60% sustained | > 85% or overflows rising |
| UDP receive drops | Sustained positive delta | Exceeds error budget |
| Socket memory | Rapid growth with connections | Approaches memory budget |
| Worker queue age | Consumes significant latency budget | Request deadlines regularly breached |
| Connection count | > 70% of tested capacity | > 85% of capacity or rejects rising |

Percentages are illustrative dashboard examples, not universal standards. Base thresholds on capacity testing and the time needed to scale or mitigate. Alerts should evaluate rates/deltas and sustained durations to avoid paging on brief spikes.

Headroom must cover bursts, rolling deployments, reconnect storms, and partial node/worker loss. Capacity planning must account for traffic shifting onto remaining healthy instances when one instance fails.

## 18. Capacity Testing Process

1. Define representative TCP/UDP profiles: connection count, payload sizes, request/packet rates, and duration.
2. Define correctness, latency, goodput, loss, and timeout budgets.
3. Capture low-load baselines: FDs, RSS, socket memory, queues, CPU, and counters.
4. Ramp connections step by step, holding steady workload at each level.
5. Record resources per connection and per request/datagram.
6. Ramp request rate or packet rate independently to locate service-rate bottlenecks.
7. Watch p95/p99, queue age, retransmissions, UDP drops, and dependency saturation.
8. Test controlled bursts/reconnects and verify recovery.
9. Stop ramping if safety limits are hit or shared environments show impact.
10. Repeat after tuning buffers, backlogs, workers, or pool sizes; change only one variable group at a time.
11. Determine sustainable capacity below the saturation knee.
12. Configure operational limits and alerts with headroom below hard limits.

Never run capacity tests against production without approved windows, scope, and load caps. Lab tests should use isolated namespaces, hosts, or staging environments.

## 19. Example Capacity Table

Suppose a load test measures a TCP service across these connection levels:

| Concurrent connections | FDs/process | Observed socket memory | p99 request latency | Goodput | Notes |
|---:|---:|---:|---:|---:|---|
| 500 | 620 | 90 MiB | 35 ms | 120 Mbit/s | Stable |
| 1,000 | 1,120 | 175 MiB | 42 ms | 220 Mbit/s | Stable |
| 2,000 | 2,120 | 360 MiB | 78 ms | 310 Mbit/s | Queues begin growing |
| 3,000 | 3,120 | 620 MiB | 210 ms | 315 Mbit/s | Throughput nearly saturated |

In this example, going from 2,000 to 3,000 connections barely improves goodput while p99 latency jumps sharply. Sustainable capacity should be set below 3,000 to preserve headroom and latency budgets. These are synthetic figures illustrating how to read a capacity curve; measure real numbers on your own service and environment.

## 20. Common Misconceptions

- **"Listen backlog is the total connection limit."** It mainly governs pending connections awaiting `accept()`; active connections are a separate state.
- **"Increasing backlog increases capacity."** It absorbs short bursts; it does not speed up `accept()` or workers.
- **"One TCP connection only costs one FD."** FDs are just one piece; kernel socket memory, TLS, and application state also consume resources.
- **"Increasing `SO_RCVBUF` always increases throughput."** Oversized buffers can raise memory use and queueing latency; measure the real bottleneck first.
- **"`rwnd` and `cwnd` are the same."** `rwnd` is advertised by the receiver; `cwnd` is managed by the sender's congestion control.
- **"Successful UDP send means the receiver got it."** UDP has no default ACK; use sequence IDs/responses/counters.
- **"UDP is connectionless so it has no resource state."** Sockets, queues, peer tables, and application sessions still consume resources.
- **"`TIME_WAIT` is a leak."** It is a normal TCP state; inspect connection churn and port pressure before tweaking kernel parameters.
- **"Adding more workers always makes things faster."** Too many workers add context switching, contention, and downstream overload.
- **"Bigger queues are always better."** Large queues can mask overload and inflate latency; use bounded queues and backpressure.
- **"One rising counter pinpoints the root cause."** You need deltas, counter scope, and evidence from sockets/apps/captures.

## 21. Operational Checklist

1. Maintain an FD budget covering listening sockets, active connections, dependencies, and headroom.
2. Define capacity targets for active connections, accept queues, and SYN handling.
3. Monitor ephemeral port ranges, `TIME_WAIT`, and NAT mappings when outbound churn is high.
4. Measure actual socket memory rather than assuming uniform buffer sizes across connections.
5. Distinguish `rwnd`, `cwnd`, and socket buffers.
6. For UDP, monitor packet rates, receive queue drops, and sequence gaps.
7. Use bounded worker pools, connection pools, and application queues.
8. Set connect/read/write/idle/request timeouts aligned with semantics.
9. Enforce clear backpressure, rate limits, and overload responses.
10. Set early alerts for FDs, queues, memory, drops, and connection counts.
11. Run stepped capacity tests with baselines and safety limits.
12. Keep rollback procedures ready for sysctl, firewall, and traffic-shaping changes.

## 22. Key Takeaways

Connection capacity emerges from FDs, socket memory, backlogs, ephemeral ports, workers, queues, CPU, and application state. For TCP, distinguish SYN queues, accept queues, and active connections; listen backlog is not maximum total connections. Send/receive buffers are socket memory, `rwnd` is advertised by the receiver, and `cwnd` is controlled by the sender. For UDP, receive queues can overflow because transport does not throttle senders; track packet rates, `SO_RXQ_OVFL`, and sequence gaps to locate drops.

Capacity plans must rely on per-connection/per-workload measurements with headroom and bounded queues. Raising backlogs, buffers, FD limits, or worker counts addresses only that specific constraint; tuning one knob without monitoring memory, queue age, latency, and downstream health may simply move the bottleneck elsewhere. Use `ss`, `sysctl`, `nstat`, `/proc`, application metrics, and packet captures to verify which limit is being hit before adjusting configuration.
