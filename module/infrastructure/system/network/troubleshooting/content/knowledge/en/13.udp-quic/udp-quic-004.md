# Evaluating Socket Buffers, Dropped Packets, and Receiver Rate

## 1. Lesson Objectives

A UDP event-ingestion service sometimes fails to process enough messages during peak hours. Monitoring shows the network is up and average receiver CPU is low, yet `UdpRcvbufErrors` rises. Another QUIC-based HTTP/3 application reports lower throughput in one network region; an engineer tests TCP 443, sees a healthy connection, and hastily concludes “the network path has no issues.”

Both scenarios illustrate one principle: **a packet arriving at the NIC, a packet accepted by kernel UDP, data read by the application, and QUIC data delivered to the application layer are distinct milestones**. A successful TCP check or a zero interface counter is insufficient to confirm UDP/QUIC is operating normally.

This lesson belongs to the **UDP and QUIC** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is evidence-driven diagnostics: identifying symptoms and traffic direction, measuring socket buffers, packet drops, receiver rates, packet captures, and logs; connecting IP/routing, DNS, UDP, QUIC, TLS, and HTTP/3 evidence before proposing changes.

After this lesson, you will be able to:

- Distinguish **UDP datagrams**, socket receive buffers, NIC/driver queues, application buffers, and QUIC buffering/flow control.
- Read `Recv-Q`, `skmem`, `UdpInDatagrams`, `UdpInErrors`, `UdpRcvbufErrors`, `UdpNoPorts`, NIC errors, and application counters.
- Calculate receive rates in **datagrams/second**, **bits/second**, and the delta between arrival rate and application processing rate; understand calculation limits when counters belong to different layers.
- Separate network path issues from packets arriving at the host and dropped **before or at the socket**, and from failures **after the application read the packet**.
- Examine differences between UDP 443/QUIC and TCP 443, QUIC packet loss/congestion control/flow control, and application backpressure.
- Plan two-ended measurements in Linux, Windows, Docker, and Kubernetes without generating destructive load on production.

> **Principle:** Before calling a symptom “network packet loss,” specify **the measurement point, unit, time window, traffic direction, and the layer where data was lost**. `drop` counters on the NIC, UDP socket, and HTTP/3 cannot simply be summed into a single lost-packet count.

The addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` used below are documentation ranges, not live devices. Replace them with addresses and services **authorized for observation** during practice.

## 2. Where Can a UDP Packet Be Dropped on the Receiving Host?

UDP provides address/port-based datagram transport and **does not itself guarantee delivery, ordering, or retransmission**. An application may build ACK/retry at its own layer; QUIC is a protocol providing reliable delivery, congestion control, and encryption over UDP—it does not mean “QUIC doesn't handle packet loss.”

~~~text
Sender / transmitting app
        |
        v
IP routing / firewall / switch / Wi-Fi / WAN
        |
        v
NIC RX on receiving host
  PHY/MAC, CRC/FCS, RX ring, driver, interrupt/NAPI
        |
        v
Kernel network path
  IP, fragmentation/reassembly, policy, UDP checksum
        |
        v
UDP demultiplex by address/port/namespace
  socket receive queue / memory accounting / drop
        |
        v
Application calls recvfrom()/recvmsg()/recvmmsg()...
  reads datagram and processes or enqueues internally
        |
        +--- Standard UDP app: parse, process, store in DB, custom ACK if any
        |
        +--- QUIC app: decrypt, ACK/loss/congestion/flow control,
                       stream reassembly, HTTP/3 or app logic
~~~

**Key observation:** Even if the NIC receives a valid frame, the kernel can still drop the packet due to buffers, checksums, filters, or missing sockets. Even if the kernel queues the datagram onto the socket, the application may **not read fast enough**. And even if a QUIC application reads the UDP datagram, it may discard an invalid QUIC packet or delay stream delivery for protocol reasons—which is not necessarily a kernel UDP buffer issue.

### Four Easily Confused Statements

| Statement | Question That Must Be Clarified | Layer Involved |
| --- | --- | --- |
| “The network lost 2% of packets” | Comparing packet counts at which sender and receiver points? Are both ends counting the same unit over the same interval? | Link, IP, kernel, or application |
| “The UDP socket is dropping” | Are `RcvbufErrors`, `sk_drops`, or per-socket drops increasing? | Kernel UDP/socket receive path |
| “The app is receiving slowly” | Is it calling `recvmsg()` infrequently, draining internal queues slowly, or reading quickly yet writing to DB slowly? | Application runtime/workers/queues |
| “QUIC packet loss is high” | Is this a QUIC loss event inferred from ACKs, actual UDP drops, or un-ACKed packets due to path/scheduling? | QUIC transport and network path |

Never conclude root cause solely from a metric name, especially if the exporter does not document its definition, scope, and sampling method.

## 3. What Is a Socket Receive Buffer and What Is It Not?

A UDP socket has memory allocated to hold datagrams accepted by the kernel but **not yet drained by the application**. When traffic arrives faster than the application consumes it for a period, queued data grows. Once permitted limits/memory resources are exhausted, new datagrams may be dropped.

This differs from:

- **NIC RX descriptor/ring buffer:** resources prior to frames/packets entering the full kernel network stack. Insufficient RX ring space can increment `rx_missed_errors`, `rx_no_buffer`, or driver-specific NIC counters.
- **Kernel backlog/softnet processing:** packet processing overload when the driver hands packets up to the kernel. These stats do not automatically equal UDP `RcvbufErrors`.
- **Socket send buffer:** memory serving outbound transmission on the sender; not the receiver's receive queue.
- **Application buffer:** queues inside the process, worker pools, or QUIC library memory after datagrams are read out of the kernel.
- **QUIC stream receive window:** QUIC-layer flow control limiting how much stream/connection data the peer may send; not the OS UDP socket capacity.

### 3.1. Bind Address Still Matters for UDP

A UDP socket binds to a local address/port. On Linux, depending on application and permissions, you may observe:

~~~text
UNCONN  0  0  127.0.0.1:9000     0.0.0.0:*
UNCONN  0  0  0.0.0.0:9001       0.0.0.0:*
UNCONN  0  0  [::]:9002         [::]:*
~~~

- `127.0.0.1:9000` normally only receives traffic sent to IPv4 loopback within the **same network namespace**.
- `0.0.0.0:9001` is an IPv4 wildcard, not a destination IP an external client should target directly.
- `[::]:9002` is an IPv6 wildcard; whether it accepts IPv4-mapped traffic depends on `IPV6_V6ONLY`/runtime settings.
- UDP lacks TCP's `LISTEN` state and `accept()`. `UNCONN` in `ss` **does not mean the socket is inactive**; it can be a bound UDP socket ready to receive datagrams.

If an application inside a container binds `127.0.0.1`, runtime port publishing will not automatically deliver traffic arriving at the container's interface IP to that socket. With Kubernetes Services or load balancers, verify **protocol UDP**, port/targetPort, and the exact address the application binds.

### 3.2. `SO_RCVBUF`, `rmem_default`, and `rmem_max`

On Linux, applications can call `setsockopt(SO_RCVBUF)` to request receive buffer capacity; the kernel also maintains related defaults and limits:

~~~bash
# Read-only inspection of kernel values, do not modify configuration
sysctl net.core.rmem_default
sysctl net.core.rmem_max
sysctl net.ipv4.udp_rmem_min
sysctl net.ipv4.udp_mem
~~~

**Interpret accurately:**

1. `net.core.rmem_default` is the default receive socket buffer value when uncustomized; it does not mean every socket uses that exact number.
2. `net.core.rmem_max` caps standard application receive buffer requests. Privileged socket/kernel mechanisms may differ; verify the exact environment.
3. Linux typically **doubles the requested `SO_RCVBUF` value** to account for overhead and may report the doubled value via `getsockopt()`. Do not treat the displayed byte count as pure queueable UDP payload capacity.
4. `udp_rmem_min` and `udp_mem` relate to system-wide UDP memory; `udp_mem` typically sets memory-page thresholds and global pressure limits, **not the receive queue size of a single socket**.
5. Values depend on kernel, containers, memory pressure, and application settings; inspecting `ss -m`/socket info and live logs matters more than inferring from a single sysctl.

Do not blindly raise `rmem_max` or set huge buffers just because drops appear: extra memory absorbs brief bursts, yet **cannot fix** sustained slow application reads or network devices dropping packets before they reach the kernel.

## 4. Linux Tools: Looking From Interface to Socket

### 4.1. Checking IP, Interfaces, and UDP Sockets

~~~bash
# Identify interface names, addresses, and route toward peer
ip -br link
ip -br addr
ip -4 route
ip -4 route get 198.51.100.20

# View all UDP sockets and owning processes if permitted
ss -u -a -n -p

# Memory accounting details for UDP sockets
ss -u -a -n -m -p

# Filter sockets using local port 9000, ss/iproute2 filter syntax
ss -u -a -n -m -p 'sport = :9000'

# UDP sockets across both IPv4 and IPv6
ss -u -a -n -m -p -4
ss -u -a -n -m -p -6
~~~

If `ss -p` omits the PID, it may be due to insufficient permissions, the socket residing in another namespace, visibility rules, or the process exiting. Do not assume “no process exists.” With UDP sockets, multiple processes may share a socket or multiple `SO_REUSEPORT` sockets may share an endpoint, so inspect **each socket individually** rather than just port totals.

### 4.2. Reading `Recv-Q` and `skmem` on UDP

The output below is **strictly illustrative** of Linux formatting; exact fields vary by kernel and `ss` version:

~~~text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
UNCONN 262144  0      0.0.0.0:9000      0.0.0.0:*    users:(("collector",pid=4242,fd=8))
       skmem:(r262144,rb4194304,t0,tb212992,f0,w0,o0,bl0,d42)
~~~

| Field | Basic Meaning on Linux | Limitations |
| --- | --- | --- |
| `Recv-Q` on UDP | Data queued on the socket awaiting application read, displayed as byte/queue length per kernel and tool | Not simply datagram count and not lost datagrams |
| `Send-Q` | Data in the corresponding send path if present; for UDP usually unlike TCP send/ACK queues | Not a receive buffer limit |
| `skmem r...` | Memory currently accounted for the socket's receive path | Includes overhead; not identical to payload bytes |
| `skmem rb...` | Socket receive buffer limit/threshold per kernel | Not equivalent to “remaining datagrams that fit” |
| `skmem d...` | Per-socket packet drop counter (if supported by kernel/tool) | Requires taking deltas and does not reflect all network drops |
| `t, tb, f, w, o, bl` | Other kernel-accounted memory/queue fields | Exact meaning varies by version; do not sum blindly into traffic |

**Note on simulated numbers:** `r262144` is currently accounted memory, `rb4194304` is the displayed receive buffer limit, and `d42` is a cumulative per-socket value. Do not divide `262144 / 4194304` to assert the buffer has “exactly 93.75% free space for payload”: each datagram carries overhead, and utilization/accounting differ from raw payload. If `d42` is recorded at 10:00 and `d102` at 10:05, the socket-specific drop count **increased by 60**, not 102 packets newly lost in 5 minutes.

### 4.3. Kernel UDP Counters

~~~bash
# nstat is an iproute2 tool; -az lists available counters (if supported)
nstat -az | grep -E 'Udp(InDatagrams|InErrors|RcvbufErrors|NoPorts|InCsumErrors|OutDatagrams|SndbufErrors)'

# Alternative if net-tools is available
netstat -su

# Kernel statistics file (Udp: fields map header/value lines)
cat /proc/net/snmp

# Interface statistics and errors
ip -s -s link show dev eth0

# Driver-dependent NIC counter names
ethtool -S eth0 | grep -Ei 'rx.*(drop|miss|no.buff|over|err)|crc|fifo'
~~~

**Description of essential metrics:**

| Counter | Common Practical Meaning | Caveat |
| --- | --- | --- |
| `UdpInDatagrams` | UDP datagrams delivered to sockets/applications per kernel accounting | Not all packets reaching the NIC, nor proof the app processed them successfully |
| `UdpInErrors` | Aggregate of several errors on the UDP receive path | May include `RcvbufErrors` and other errors; **do not add** both as disjoint sets |
| `UdpRcvbufErrors` | UDP datagrams dropped due to receive socket buffer space/memory exhaustion | Indicates receiver buffer pressure; does not identify which app if multiple sockets exist |
| `UdpInCsumErrors` | UDP checksum errors counted by the kernel | Do not blame cabling automatically; check hardware offload, path, and packet capture |
| `UdpNoPorts` | UDP datagrams arriving with no matching socket/port along the receive path | Does not mean “buffer full”; check IP, port, namespace, firewall/policy |
| `UdpSndbufErrors` | UDP send buffer issue at the local sender, if supported by kernel | Not a receive buffer error |
| `rx_dropped` / NIC missed/no-buffer | Packets/frames dropped at interface/NIC/driver layer | Occurs **before** UDP sockets; port/application impact is unknown from this alone |

Different kernels/versions may add or omit counters. If a name is absent from output, verify metric availability before recording zero. **`nstat` and `/proc/net/snmp` are not per-socket measurements**. In containers or multi-workload hosts, attributing namespace/host-wide errors to one app requires socket-specific evidence, telemetry, or traffic controls.

### 4.4. Finding Socket-Specific and Namespace-Specific Drops

On some Linux kernels, `/proc/net/udp` and `/proc/net/udp6` include a `drops` column alongside hex local address/port and socket inode:

~~~bash
# Reads only the UDP tables of the network namespace where the command runs
cat /proc/net/udp
cat /proc/net/udp6

# Once the app process's host PID is verified
APP_PID=4242
readlink /proc/$APP_PID/ns/net
sudo nsenter -t "$APP_PID" -n -- ss -u -a -n -m -p
~~~

`/proc/<PID>/net/udp` reflects the PID's network namespace, **not just a single PID**; multiple sockets can exist in that namespace. With `SO_REUSEPORT`, the same address/port can correspond to multiple sockets/inodes with differing drop counts. If `ss` on the host does not show a pod/container socket, inspect the **correct network namespace**; do not alter host config files because a port isn't visible on the host.

### 4.5. Timestamped Snapshots Matter More Than Absolute Totals

Record at least two measurements during a live traffic window, e.g. 10:00 and 10:05:

~~~text
Point t1: source/dest IPs, app/socket, interface, namespace, timestamp
          ss UDP Recv-Q, skmem r/rb/d
          UdpInDatagrams, UdpInErrors, UdpRcvbufErrors, UdpNoPorts
          NIC rx_packets/rx_dropped, rx_missed/no_buffer
          Datagrams read by app, processed successfully, parse errors, queue depth

Point t2: repeat the exact same metrics, same scope and traffic type

Only for cumulative counters:
  delta = value(t2) - value(t1)
  rate = delta / window_seconds
~~~

`Recv-Q` and memory usage are **snapshots of queued backlog**, not cumulative counters. When counters decrease due to restarts, a new network namespace, resets, or wrapping, do not calculate a negative delta as zero loss; start a fresh measurement window and log the reset event.

## 5. Windows: Inspecting UDP Endpoints and OS Metrics

Windows does not use Linux's `ss -m`/`nstat` tools or accounting model. Basic read-only commands:

~~~powershell
# UDP endpoints published by Windows, address/port/PID
Get-NetUDPEndpoint |
    Sort-Object LocalPort |
    Format-Table LocalAddress, LocalPort, OwningProcess

# Port 9000 only
Get-NetUDPEndpoint -LocalPort 9000 |
    Format-Table LocalAddress, LocalPort, OwningProcess

# Find process by observed PID
Get-Process -Id 4242

# UDP/IP statistics provided by netstat
netstat -s -p udp

# Network interfaces, addresses, and routes
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
~~~

With Windows containers, WSL2, or VMs, verify which network compartment/host owns the endpoint. `Get-NetUDPEndpoint` shows address/port endpoints, **not application-specific receive queue depth**. Supplement with performance counters/ETW, runtime logs, UDP server metrics, NIC drop/overrun stats, and organization-standardized monitoring tools. Performance counter names and availability vary by version/locale/driver; do not translate Linux counter semantics verbatim onto Windows.

**UDP has no connection handshake like TCP.** Seeing a UDP endpoint listed does not guarantee client packets reach it or the app reads them; `Test-NetConnection -Port 9000` tests TCP and is meaningless for testing a UDP-only 9000 service.

## 6. Measuring Receiver Rate: Know Exactly What Is Counted

Receiver rate can mean **bits/second at the interface**, **datagrams/second delivered to the UDP socket**, **datagrams/second read by the application**, or **events/second successfully processed by the application**. These are distinct quantities.

| Metric | Appropriate Unit | Measurement Layer | Question It Answers |
| --- | --- | --- | --- |
| NIC RX bytes/packets | bit/s; frames/s or packets/s | Interface/NIC | How much traffic arrived at the interface and was counted by NIC/driver? |
| `UdpInDatagrams` delta | datagrams/s | Kernel UDP | How many UDP datagrams were accounted as delivered at the socket layer? |
| `UdpRcvbufErrors` delta | errors/s | Kernel UDP | Were additional drops caused by insufficient receive buffer? |
| `ss Recv-Q`, `skmem r/rb` | bytes / memory or queue length | Socket | Is there buffer pressure at this instant? |
| `recvmsg()/recvmmsg()` count | datagrams/s | Application | How many datagrams did the app drain from the socket? |
| Parser/worker queue depth | items, bytes, wait time | Application | Is the app reading packets yet processing them slowly? |
| QUIC ACKed bytes, delivery rate | bytes/s, bit/s | QUIC transport | How much QUIC data was acknowledged/estimated delivered by peer? |
| Successful HTTP/3 requests | requests/s, latency | Application | Are users receiving expected results? |

### 6.1. Core Formulas

Let `C` be a cumulative counter and `T` be the window duration in seconds:

~~~text
ΔC = C(t2) - C(t1)

Datagram receive rate (datagrams/s) = Δdatagrams_received / T
Payload rate (bit/s) = Δpayload_bytes * 8 / T

If measured at interface:
  link rate (bit/s) ≈ Δrx_bytes * 8 / T

Corresponding drop rate (errors/s) = Δdrop / T
~~~

**Do not** multiply UDP datagram count by an assumed packet size when live payloads vary in size and precision matters. NIC `rx_bytes` can differ from UDP payload due to headers/framing/driver definitions; explicitly record **the layer and definition of the byte counter**.

### 6.2. When Arrival Rate Exceeds Read Rate

Suppose a receiver averages **50,000 UDP datagrams/s**, each carrying **1,000 bytes of payload**. The application drains only **35,000 datagrams/s** because downstream processing is slow.

- Payload rate arriving at receiver: `50,000 × 1,000 × 8 = 400,000,000 bit/s` (about **400 Mbit/s payload**, excluding Ethernet/IP/UDP headers and overhead).
- Effective application read rate: `35,000 × 1,000 × 8 = 280 Mbit/s payload`.
- Deficit: `15,000 datagrams/s`, equivalent to **15 MB/s of payload tending to accumulate** absent drops, upper-layer flow control, or traffic shifts.
- Assuming an idealized queue **capable of holding 60,000 identical datagrams** starting empty, it fills in roughly `60,000 / 15,000 = 4 seconds`.

**This is a simplified rate model, not a formula for sizing `SO_RCVBUF`.** Linux socket buffers account for metadata/overhead, so each datagram consumes more memory than raw payload; uneven bursts, multiple sockets/workers, kernel scheduling, and packet drops also cause actual fill times to differ from simple division.

Key point: **increasing the buffer only buys extra time to absorb bursts**; it cannot sustain operation if arrival rate stays above drain rate.

### 6.3. Example 5-Minute Measurement Table

The numbers below are simulated data from the same network namespace, server, interface, and `10:00–10:05` window:

| Metric | 10:00 | 10:05 | Delta / Assessment |
| --- | ---: | ---: | --- |
| `UdpInDatagrams` | 4,000,000 | 7,600,000 | +3,600,000 (12,000 datagrams/s over 300s) |
| `UdpRcvbufErrors` | 2,000 | 14,000 | +12,000 (40 errors/s) |
| `UdpInErrors` | 2,300 | 14,550 | +12,250 |
| `UdpNoPorts` | 30 | 30 | +0 |
| Interface `rx_dropped` | 100 | 100 | +0 |
| `ss skmem d` on port 9000 socket | 100 | 12,100 | +12,000 |
| Socket `Recv-Q` (snapshot) | 32,768 bytes | 1,048,576 bytes | Significant queued backlog at t2 |
| App: datagrams read via recv | 3,800,000 | 7,390,000 | +3,590,000 (11,967 datagrams/s) |
| App: messages processed | 3,770,000 | 7,330,000 | +3,560,000 |

### Reading Results Without Double-Counting

1. `UdpRcvbufErrors` increased by **12,000** and `UdpInErrors` increased by **12,250**. Both counters **can overlap**: do not sum them into 24,250 erroneous packets.
2. The socket's `skmem d` rose by **12,000** over the error window, pointing to receive pressure on that socket; check kernel/driver specifics to understand its relationship with `RcvbufErrors`. Equal simulated numbers **do not prove** the two metrics are always identical across kernels.
3. NIC `rx_dropped` staying flat **does not rule out** UDP socket drops, since socket drops occur at a later layer.
4. A larger `Recv-Q` at t2 shows **queued** data grew; do not call the `Recv-Q` delta “lost packets.”
5. Namespace `UdpInDatagrams` can span **multiple sockets/apps**, whereas app count may reflect one socket or post-parse timing. You cannot subtract `3,600,000 - 3,590,000` to claim exactly 10,000 packets were lost in the app if scopes, timestamps, and definitions differ.
6. To compute a **meaningful loss rate**, you need a denominator from **the same flow and same measurement layer**, such as application sequence numbers or aligned sender/receiver counters after deduplicating retransmissions.

## 7. Pinpointing Causes by Incrementing Counters

| Simultaneous Signals | Priority Suspect Area | Discriminating Test |
| --- | --- | --- |
| NIC `rx_missed_errors`, `rx_no_buffer`, or `rx_dropped` rising; `RcvbufErrors` flat | NIC RX ring/driver/CPU/NAPI/interrupt or pre-UDP policy | NIC per-queue counters, CPU/softirq, interface/switch, two-point captures |
| `UdpRcvbufErrors` and per-socket `sk_drops` rising | Socket receive memory hit limit, slow app reads, or kernel pressure | `ss -m`, `recvmsg()` rate, app queue/CPU, socket options, burst timing |
| `UdpNoPorts` rising, no matching socket | UDP packets hitting unbound port or wrong address/namespace | `ss -u -a`, IP:port, Docker UDP publish, K8s Service/targetPort, captures |
| `UdpInCsumErrors` rising | UDP checksum error or packet corruption on receive path | Targeted capture, checksum offload, NIC/PHY, interface counters, two-end diff |
| No new UDP errors, app throughput drops | App workers, parser, DB, disk, QUIC flow/congestion, upstream dependencies | App events, queue depth, locks/GC, QUIC telemetry, retry/latency |
| NIC and sockets clean, QUIC loss events rising | Intermediate hop congestion/loss, reordering/ACK dynamics, or path migration | QUIC ACK/loss metrics, RTT, two-end captures, firewall/QoS/NAT path |
| UDP 443 times out, TCP 443/HTTP2 works | UDP 443 policy, QUIC listener, or middlebox; TCP fallback | UDP send/receive, firewall, UDP LB, HTTP/3 advertisement/negotiation, logs |
| Only one kernel socket in `SO_REUSEPORT` group drops heavily | Uneven flow distribution, varying workers, per-worker socket buffer | Per-socket `skmem`, thread/worker CPU, 5-tuple hash, SO_REUSEPORT policy |

**Never equate a host-wide aggregate counter with a single application's issue.** One host may run a DNS server, syslog collector, and QUIC proxy all using UDP. When `UdpRcvbufErrors` rises, pinpoint the socket/port, namespace, and error timestamp using per-socket `skmem d`/runtime metrics if available.

### 7.1. Low Overall CPU Does Not Rule Out a Receiver Bottleneck

On a multi-core machine, one socket-reading thread can hit 100% on **a single core** while machine-wide average CPU sits at 12%. Analogous bottlenecks include lock contention, GC pauses, blocked event loops, file descriptor limits, high rates of tiny datagrams, or internal worker queues.

When suspecting a receiver bottleneck:

- Inspect per-thread/core CPU, RX interrupts/softirq, event loop latency, batch read sizes, and `recvmsg()` error counts.
- Measure arrival rate and app **read** rate before diagnosing app **processing** speed.
- Compare `Recv-Q` and `RcvbufErrors` during traffic bursts. If the app reads adequately yet internal queues/DB backlogs grow, the bottleneck lies **past the socket**.
- Check datagram size: at 100 Mbit/s, 200-byte packets generate far more packets/s than 1,200-byte packets, increasing per-packet processing overhead.

### 7.2. Brief Queue Spikes Can Be Hidden by Long Polling Intervals

A 300 ms burst can fill a receive buffer and drop thousands of datagrams, while a 5-minute CPU average looks low and `Recv-Q` reads 0 at snapshot time. Favor **short-interval counter deltas**, queue depth/poll-interval histograms, or appropriately sampled event logs. Increase polling frequency reasonably without letting monitoring load worsen the incident.

## 8. How Does QUIC Differ From Plain UDP Regarding “Packet Loss”?

QUIC runs on UDP yet implements its own transport layer: encryption, packet numbers, ACKs, loss detection, retransmission of **needed frames/information** in new packets, congestion control, flow control, and multiple streams. One UDP datagram can carry one or more QUIC packets depending on phase and structure; **UDP datagram count, QUIC packet count, QUIC stream bytes, and HTTP request count are not 1:1 equivalents**.

### 8.1. Three Places Where QUIC Can Slow Down

| Category | Useful Observations | Interpretation |
| --- | --- | --- |
| **UDP socket receive pressure** | `RcvbufErrors`, `skmem d`, socket `Recv-Q`, app datagram read count | The QUIC endpoint may fail to receive packets that reached the host due to kernel drops |
| **QUIC congestion/loss recovery** | Packets lost/ACKed, RTT/RTT variation, bytes-in-flight, congestion window, PTO, delivery rate, retransmission | Network path or packet variability causes the endpoint to cut pacing/send rate even when socket buffers aren't full |
| **QUIC flow control/app backpressure** | Stream/connection `MAX_DATA`, `MAX_STREAM_DATA`, stream blocked, app read/consume rate | Peer could send more per congestion control, yet is capped by how much data the app allows or consumes |

**Congestion control** restricts sending rate/volume due to congestion signals from the network; **flow control** caps stream/connection data when the receiver isn't ready to consume it. **UDP socket buffers** sit below QUIC as an OS memory limit. These three mechanisms interact but cannot be reduced to “increasing the buffer will boost throughput.”

### 8.2. HTTP/3 Over QUIC Data Flow Model

~~~text
HTTP/3 Client
   |
   +---- UDP datagram containing QUIC packets -----> Server UDP socket
   |                                                   |
   |                                             QUIC endpoint reads datagram
   |                                                   |
   |                                             Decrypt, ACK/loss, streams
   |                                                   |
   |                                             HTTP/3 request / app
   |
   <------- QUIC ACK / STREAM / MAX_DATA ... ----------+

If server fails to drain UDP fast enough:
  socket buffer drop → QUIC packet never processed by application.

If server app processes streams slowly:
  flow-control credit/app queue can throttle sender,
  even with zero UDP socket drops.

If network is congested:
  RTT/loss/congestion control throttles sender, without needing
  the socket receive buffer to fill.
~~~

QUIC detects packet loss using packet numbers and ACKs; a packet declared lost is not always proof that “switch X dropped the frame”—reordering, ACK delay/loss, and path characteristics can also trigger it. Cross-reference endpoint telemetry with valid multi-point captures.

### 8.3. UDP 443 and TCP 443 Are Distinct Paths

HTTP/3 commonly uses QUIC over **UDP 443**; HTTPS via HTTP/1.1 or HTTP/2 commonly uses **TCP 443**. Organizations may permit TCP 443 while blocking UDP 443. Browsers often fall back automatically to HTTP/2, leaving websites working for users while latency or behavior differs.

~~~bash
# TCP 443: this probe DOES NOT test UDP/QUIC
nc -vz -w 4 192.0.2.20 443

# Only when curl is built with HTTP/3 support and authorized:
curl -v --http3-only --connect-timeout 4 --max-time 12 \
  https://app.example.com/

# HTTP/2 over TCP probe (if curl build supports it)
curl -v --http2 --connect-timeout 4 --max-time 12 \
  https://app.example.com/
~~~

`--http3-only` may **not be supported by the installed curl build**; an “option unsupported” error does not mean the network blocks QUIC. `--http3` (if used instead) may permit fallback depending on implementation; during diagnostics, always record the actual negotiated protocol. HTTP/3 requires the destination, load balancers/firewalls, and application all to support the proper UDP path. Never treat healthy `curl --http2` as proof that QUIC is healthy.

### 8.4. Measuring Loss/Latency via QUIC Instead of Host-Wide UDP Counts

If the QUIC library/runtime supports **qlog**, connection metrics, or policy-compliant transport telemetry, collect:

- Safe connection/session IDs for correlation without exposing sensitive data; QUIC connection IDs can change on migration.
- QUIC packets sent/acked/declared lost per **connection and path**, current/min/smoothed RTT, packet pacing, and congestion window.
- `bytes_in_flight`, PTO/loss events, stream send/receive windows, and blocked reasons.
- UDP socket drops and app read rates over the same window.
- IP:port changes, NAT rebinding or connection migration, and Wi-Fi/VPN/tunnel paths.

**Do not add** `QUIC lost packets` to `UdpRcvbufErrors`. An un-ACKed QUIC packet could reflect a receiver socket drop, in-transit loss, lost ACKs, or detection heuristics. Conversely, a UDP datagram holding multiple QUIC packets does not correspond to a single transport-level packet loss.

### 8.5. MTU, Fragmentation, and Large Packets

Large UDP datagrams can be affected by PMTU, IPv4 fragmentation, fragment-drop policies, or QUIC packetization. UDP/IP reassembly failures can occur **before** packets are counted as delivered to the socket, meaning `UdpRcvbufErrors` need not rise.

For QUIC, endpoints must enforce datagram size and path validation/PMTU rules per protocol version; avoid transmitting arbitrarily oversized datagrams to “test the network.” When suspecting a PMTU black hole, inspect packet sizes/ICMP Packet Too Big, IP fragmentation/reassembly counters, tunnel overhead, QUIC logs, and two-way comparisons rather than assuming every QUIC timeout is an undersized buffer.

## 9. Containers, Kubernetes, and Network Policies: Where to Measure?

### 9.1. Docker: Must Publish UDP Explicitly

Suppose a UDP collector inside a container binds `0.0.0.0:9000`. Docker port publishing must specify **the exact UDP protocol**; publishing TCP 9000 does not forward UDP 9000.

~~~bash
# Read-only runtime settings and port mappings
docker inspect --format '{{.HostConfig.NetworkMode}} {{.State.Pid}}' collector
docker port collector

# If tools are present inside container:
docker exec collector sh -c 'ip -br addr; ss -u -a -n -m -p'

# Host: per-namespace UDP/sockets may differ from container
ss -u -a -n -m -p
~~~

Check that the mapping reads `9000/udp` (not `9000/tcp`), the bound host IP/port, and the in-container listener. Docker handles NAT, user-mode forwarding, or network stacks differently across bridge/host/rootless/Desktop modes. If a UDP port on the host does not appear as an `UNCONN` socket in `ss`, **do not assume no NAT mapping exists**.

On the receiving side, host-level `UdpRcvbufErrors` does not automatically match statistics inside the **container's netns**. Measure inside the exact namespace/workload reading the datagrams alongside the host's NIC/uplink port.

### 9.2. Kubernetes: UDP Services Differ From TCP Services

A Kubernetes Service routing UDP must declare the proper protocol, e.g. `protocol: UDP`; `port` and `targetPort` must point to the pod's actual UDP socket. A Service DNS A/AAAA record only provides an address; it **does not guarantee a healthy UDP listener or that Pod IPs are permitted by policy**.

~~~bash
# Read Service, EndpointSlice, and corresponding pods
kubectl get svc -n demo
kubectl get svc -n demo collector -o yaml
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=collector
kubectl get pod -n demo -o wide

# If container image includes ss
kubectl exec -n demo collector-abc123 -c app -- ss -u -a -n -m -p

# Policies may depend on active CNI enforcement
kubectl get networkpolicy -n demo
~~~

When running `kubectl get ... -o yaml`, extract only necessary fields and avoid sharing full metadata/credentials. Minimal images lacking `ss` do not prove a socket is absent; rely on application metrics or approved debugging workflows.

**Cluster QUIC warning:** Load balancers, ingress/gateways, or firewalls must support the UDP/QUIC path if the service requires HTTP/3; a TCP/TLS-only ingress will not automatically act as an HTTP/3 endpoint. QUIC connection migration, NAT rebinding, and source port changes can affect load balancer routing; draw conclusions only after checking the protocol, 5-tuple, and actual affinity/path design.

### 9.3. When Capturing at Pod and Node

A CNI may pass packets across veth pairs, tunnels, eBPF, or virtual devices; source IPs may change behind NAT. Record clearly:

- Capture in pod/app netns: did the datagram reach the virtual interface?
- Node uplink/switch port: did the datagram enter the node, and are there NIC drop counters?
- Gateway/Service LB: was it forwarded per UDP port policy and Service endpoints?
- Application: was the datagram read (`recvmsg()`), or dropped after parsing/QUIC validation?

**Not seeing a packet in one capture does not prove the packet never existed.** You may be capturing on the wrong interface, namespace, time window, DNS/proxy/source context, or the packet may take an accelerated data path.

## 10. Packet Captures and Observer-Tool Drops

On an authorized machine, filter traffic by address, port, and packet count:

~~~bash
# Observe UDP datagrams arriving at collector port 9000
sudo tcpdump -ni eth0 -tttt -s 128 -c 120 \
  'host 198.51.100.20 and udp port 9000'

# Observe UDP 443 for a specific QUIC endpoint
sudo tcpdump -ni eth0 -tttt -s 128 -c 120 \
  'host 192.0.2.20 and udp port 443'
~~~

When `tcpdump` stops, it reports packets **captured**, **received by filter**, and **dropped by kernel**. Here, “dropped by kernel” refers to **the capture tool/libpcap's own capture ring during collection**, not the application socket's `UdpRcvbufErrors` or QUIC loss. A capture can drop packets under heavy load even when the app receives fine; conversely, a complete capture at one point does not prove the app processed them.

| Capture and Counter Observation | Correct Interpretation | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Packet seen at node uplink, missing at pod interface | Suspect CNI/bridge/namespace/policy path or wrong capture point | Exactly which CNI rule dropped it |
| Packet seen at pod interface, `UdpRcvbufErrors` rising | Suspect kernel socket receive pressure/UDP receive path | Whether observed packets belong exclusively to that socket |
| Packet seen at NIC, `rx_missed_errors` rising | Suspect NIC RX/driver pressure or pre-UDP bottleneck | All missed frames belong to the investigated app |
| Capture shows all UDP datagrams, yet app reports missing events | Check app parsing, sequence tracking, buffers, threading, or QUIC frame mapping | No loss occurred upstream of capture or inside the app |
| Capture reports dropped by kernel, app counters steady | Overloaded capture likely explains missing pcap packets | The app also dropped the same amount |
| QUIC capture shows steady UDP datagrams, HTTP/3 slow | QUIC loss recovery, flow control, TLS, or backend can still be factors | UDP socket buffer is definitely full |

Because QUIC payloads are encrypted, packet captures cannot read HTTP/3 stream contents like plaintext HTTP. When authorized, use **endpoint telemetry/qlog** to correlate packets/ACKs/loss with application flows. Logs and pcaps may contain IPs, client metadata, connection IDs, or sensitive data; minimize collection, restrict access, and never share credentials.

### 10.1. Interpreting Checksum Offload Correctly

A capture on a sending host may flag checksums as “bad” because hardware fills the checksum after the capture tap (*checksum offload*). Do not read checksum warnings in a sender-side pcap and conclude the receiver saw corrupted packets. Cross-check receiver-side captures if available, NIC counters, and live `UdpInCsumErrors` on the receiving host. Never disable offload to test on production without a change plan.

### 10.2. Do Not Use a Single `nc -u` Command as a Packet Loss Test

Some netcat variants support `-u` to send UDP, yet UDP has no three-way handshake; a command reporting “succeeded” does not prove the server has an application receiving datagrams. You need **application responses**, receive counters, or tests carrying application-layer IDs/sequences to verify delivery. Similarly, `ping` uses ICMP and `Test-NetConnection -Port ...` primarily tests TCP, neither replacing UDP/QUIC tests.

## 11. Active Traffic Testing: Only in Labs or Approved Windows

Tools such as `iperf3` can generate UDP traffic at target rates and report receiver/jitter/lost datagram stats. Generating load can **worsen a degraded production network or service**; execute only with approval, bounded bandwidth, bounded duration, and an isolated test target.

Example in an **isolated lab network**, once both ends are configured properly:

~~~bash
# On lab receiver, start iperf3 server using installed tool
iperf3 -s -p 5201

# On lab sender, single UDP run at target rate for 10 seconds
iperf3 -c 192.0.2.20 -p 5201 -u -b 5M -t 10
~~~

Notes:

- `-b 5M` is only a **target send rate**, not a guarantee the receiver actually receives 5 Mbit/s.
- The tool may use a **TCP control channel** for the test session even while measuring UDP data; firewalls must allow the control channel. Do not infer from TCP control success that UDP traffic arrived cleanly.
- Read **receiver-side** statistics and understand how the tool computes loss/jitter; compare with packet/socket/NIC counters, clocks, and sender stats if needed.
- An `iperf3` run differs from real QUIC flows: packet sizes, burst patterns, congestion/flow control, encryption, and load balancer paths may differ. Do not use healthy UDP `iperf3` to guarantee HTTP/3 is healthy.
- Different `iperf3` releases and builds may vary in flags/output format; record the version alongside results.

**Real-traffic checks carry more value than arbitrary load:** When an application already tracks sequence numbers, timestamps, or send/receive telemetry, measure transmitted, received, latency, duplicates, and gaps **on the live flow itself**. If permitted, supplement with safe-rate tests and clock alignment on both ends.

## 12. Evidence-Based Diagnostic Workflow

~~~text
UDP/QUIC application reports slowdown or missing data
                         |
                         v
    Correct IP:port/protocol (UDP), namespace, timestamp?
           | No → fix measurement, do not alter network
           | Yes
           v
    Do datagrams reach the target NIC / interface?
           | No → route, VLAN, Wi-Fi, firewall, LB, NAT,
           |      QUIC/UDP protocol support, and return path
           | Yes
           v
    Are NIC/driver/softnet rx_missed/rx_dropped rising?
           | Yes → NIC ring, softirq CPU, driver, bursts, RX queue
           | No / unclear
           v
    Does the UDP socket exist and receive on the right endpoint?
           | No → bind, namespace, UDP port mapping, NoPorts
           | Yes
           v
    Are RcvbufErrors / per-socket drops rising?
           | Yes → app read rate, socket memory, SO_RCVBUF,
           |       workers/CPU, bursts, and queue sizing
           | No
           v
    Is the app draining datagrams at pace and processing cleanly?
           | No → parser/worker/queue/DB/GC or QUIC library
           | Yes
           v
    For QUIC: loss/RTT/cwnd/PTO/flow control/HTTP3?
           | Issues found → correlate network path, QUIC, and backend
           | Unclear → collect more metrics in same time window
~~~

### Execution Steps

1. **Lock down the symptom:** Service name, client, UDP/QUIC endpoint, source/dest IPs, ports, traffic direction, timestamp, and business impact (lost events, jitter, HTTP/3 latency).
2. **Verify the real protocol:** Does the app use raw UDP, a UDP app protocol, or QUIC/HTTP3? Test TCP 443 and UDP 443 separately; never treat HTTP/2 fallback as the same path.
3. **Locate the exact socket/namespace:** `ss -u -a -m` or `Get-NetUDPEndpoint`; bind address, UDP port, PID, container/pod, socket options, `SO_REUSEPORT` group.
4. **Take two timestamped snapshots:** NIC RX/errors/drops, kernel UDP counters, per-socket drops, buffer occupancy, app datagram read and processing counts, plus QUIC telemetry if present.
5. **Correlate packets across hops:** Client send, uplink/gateway, receiving interface, app netns, socket/worker logs. Record exact capture point, source/dest 5-tuples, and NAT translations.
6. **Classify the boundary:** Never reached NIC; NIC/driver missed; kernel UDP/socket buffer drop; slow app read/parse; QUIC loss/congestion/flow control; slow business backend.
7. **Form falsifiable hypotheses:** Each hypothesis must predict which signal changes in the next test. Prefer reading telemetry or lab testing before tuning configuration.
8. **If changes are approved:** Record baseline, assess risk, execute under change control, and re-measure on the same flow/load, same points, and equivalent window. Never tune buffers, NIC rings, CNI, and app settings simultaneously.

## 13. Five Practice Scenarios With Solutions

### Scenario A — UDP Collector Fills Socket Receive Buffer

**Simulated context:** A server ingests UDP events on port 9000. During peak hours, users report missing events on dashboards.

| Metric During 2-Minute Failure Window | Result |
| --- | --- |
| NIC `rx_dropped` and `rx_missed` | Flat |
| `UdpRcvbufErrors` | +9,600 |
| `ss skmem d` for socket `0.0.0.0:9000` | +9,580 |
| `Recv-Q`/`skmem r` | Spikes near memory limit in multiple samples |
| App `recvmsg()`/s | Drops whenever DB writer thread blocks |
| DB write queue | Grows over the same interval |

**Assessment:** Strong evidence of **socket receive pressure caused by the app not draining datagrams fast enough**, likely tied to backend processing blocks. No evidence of NIC packet loss in this window. Separate the socket-reading goroutine/thread from DB writes if architecture allows, evaluate batch receives, worker queues/GC/locks, load distribution, and burst-aware buffering; test in a lab before increasing `SO_RCVBUF`.

**Limits:** The slight gap between `RcvbufErrors` and `skmem d` is not necessarily an error; scope and accounting differ. Do not claim exactly 9,600 business events were lost without sequence/ID tracking at both sender and receiver.

### Scenario B — NIC Drops Packets Before Reaching the UDP Socket

**Simulated context:** A UDP video receiver handles 8 Gbit/s RX on a 10 Gbit/s link, yet drops datagrams during traffic bursts even though `UdpRcvbufErrors` stays flat.

**Evidence:** Driver reports rising `rx_missed_errors` and `rx_no_buffer` on one RX queue; softirq CPU on the core servicing that queue is saturated; an upstream switch capture shows traffic reaching the port, while a post-NIC capture misses part of the burst.

**Assessment:** Priority focus is **NIC/driver RX queues, CPU/interrupt affinity, or pre-UDP burst handling**. Raising socket buffers will not solve drops occurring on the NIC. Inspect per-queue telemetry, IRQ/NAPI, offloads, and CPU scheduling per process; altering ring sizes or interrupt coalescing requires benchmarking and a rollback plan.

### Scenario C — Wrong UDP Port Forwarding in Kubernetes

**Simulated context:** A UDP receiver pod listens on port 9000. On the node, `kubectl exec` confirms socket `0.0.0.0:9000` inside the app; yet the Service declares `port: 9000, protocol: TCP`.

**Evidence:** Clients sending UDP to the Service get no app response; `kubectl get svc -o yaml` shows TCP Service protocol, EndpointSlice and Pod UDP listener mismatch protocols; direct UDP to the pod endpoint in a lab receives replies.

**Assessment:** Evidence points to **Service forwarding on the wrong protocol**, not a full socket receive buffer. Coordinate fixing the Service to `protocol: UDP` per approved design, verify NetworkPolicies and LB path, and retest from an authorized client. Do not raise `rmem_max` when packets aren't even routed to the UDP listener.

### Scenario D — HTTP/3 Slow While HTTP/2 Works

**Simulated context:** From a branch network at site A, HTTPS HTTP/2 over TCP 443 works cleanly, while HTTP/3 over QUIC/UDP 443 times out or falls back. From site B, HTTP/3 works.

**Evidence:** Site A's firewall blocks outbound UDP 443 by policy; TCP 443 is permitted. The QUIC server logs no matching UDP datagrams from site A; server socket drops do not increase.

**Assessment:** The issue is isolated to **policy-restricted outbound UDP 443 from site A**, with no evidence of an undersized server receive buffer. Operations must determine whether HTTP/3 is a business requirement at site A or TCP fallback is intended design; do not open UDP 443 broadly without policy review.

### Scenario E — QUIC Flow Control Limits Throughput With Zero UDP Drops

**Simulated context:** A QUIC server receives datagrams smoothly with flat `RcvbufErrors`/NIC drops, yet client stream send rate drops. Qlog/metrics record frequent blocked events from stream/connection flow control, while RTT/loss remain relatively stable. The server-side consumer reads stream data slowly due to sequential processing.

**Assessment:** Suspect **stream consumption rate or QUIC flow-control credits**, with no evidence of a full UDP socket. Measure app stream read rate, `MAX_DATA/MAX_STREAM_DATA`, queues/workers, and backend; do not automatically increase kernel socket buffers. If data instead shows congestion control is limiting (high cwnd saturation/RTT/loss), pivot investigation to path and congestion rather than flow control.

### Scenario F — Packets Reach the App, Yet Event Counters Still Miss Data

**Simulated context:** A UDP telemetry app reads the exact same number of datagrams the sender emitted in the lab, socket drops stay flat, yet the dashboard shows 3% missing events.

**Evidence:** Parser/validation logs record rejecting several messages due to schema errors; the downstream DB write queue also intentionally drops data whose TTL expired. Synchronized test datagram sequences show zero gaps.

**Assessment:** “Missing events” can occur **after reading UDP**, at parsing/queuing/persistence layers. This is why you must separate receiver `recvmsg()` rate, parse success, and durable store counts; dashboard numbers alone never prove network packet loss.

## 14. Incident Handoff Template

~~~text
Timestamp/timezone and impacted user/site scope: ...
Protocol and app: plain UDP / QUIC / HTTP/3 / other: ...
Source host / source IP:port / destination IP:port / transport: ...
DNS name, proxy/LB/NAT/ingress if any: ...
Host/node, interface, network namespace/container/pod: ...
UDP socket bind, PID, SO_REUSEPORT/worker count if known: ...
Snapshots t1, t2, with consistent traffic definitions: ...
NIC RX packets/bytes/drops/missed/errors (delta): ...
Kernel UdpInDatagrams/UdpInErrors/UdpRcvbufErrors/UdpNoPorts (delta): ...
Socket Recv-Q, skmem r/rb snapshot, skmem d delta: ...
Actual SO_RCVBUF or socket options; rmem_default/rmem_max: ...
Sender rate (datagrams/s, payload Mbit/s), packet-size distribution: ...
App recv rate (datagrams/s), parse success, queue depth, DB write rate: ...
If QUIC: ACKed/lost, RTT, cwnd, PTO, flow-control blocked, stream read rate: ...
Captures: at sender, gateway, NIC, pod, socket/app; capture dropped count: ...
Control variables: site, node, workload, IPv4/IPv6, UDP/TCP, LB: ...
Primary hypothesis, supporting evidence, and unexcluded factors: ...
Next discriminating test, owning team, safety limits: ...
~~~

**Handoff rule:** “`UdpRcvbufErrors` increased by 9,600 over 2 minutes in the collector's namespace, coinciding with a drop in app read rate and socket queue near limit” is a verifiable description. “The network lost 9,600 packets because the buffer is too small” overreaches without knowing socket counts, live app traffic, and sender packet totals.

Never attach sensitive packet payloads, user PII, tokens, cookies, QUIC/TLS encryption keys, or uncontrolled trace files. Collect only on authorized devices, interfaces, and apps; limit log/pcap retention and follow internal data-handling policies.

## 15. Self-Check Questions

**Question 1.** `ss -u -a -m` on Linux shows `UNCONN 0.0.0.0:9000`. Does that mean the UDP server is not listening?

**Answer:** No. UDP has no `LISTEN/accept()` like TCP; `UNCONN` can be a validly bound socket. Verify IP/port/namespace, app `recvmsg()`, and actual protocol responses.

**Question 2.** `UdpRcvbufErrors` increases by 5,000 and `UdpInErrors` increases by 5,200. Can you conclude 10,200 datagrams failed?

**Answer:** No. `UdpInErrors` is an aggregate stat that may include `RcvbufErrors`. Check exact counter definitions and do not sum overlapping sets.

**Question 3.** NIC `rx_dropped` is 0 while `UdpRcvbufErrors` increases. Is that a contradiction?

**Answer:** No. Packets can pass the NIC cleanly and then be dropped at the UDP receive socket due to memory pressure or slow app reads.

**Question 4.** Does `skmem rb=4194304` mean the socket holds exactly 4 MiB of UDP payload before dropping?

**Answer:** No. Linux accounts socket memory with overhead; `SO_RCVBUF` also doubles requested values and has other limits. Actual payload/packet capacity depends on datagram size, overhead, and memory pressure.

**Question 5.** A receiver gets 40,000 datagrams/s, yet the app only reads 30,000 datagrams/s. If traffic continues unchanged with no backpressure, what happens?

**Answer:** Receive queue backlog tends to grow by roughly 10,000 datagrams/s until hitting limits and causing drops. Raising the buffer only improves burst absorption and will not fix a sustained deficit.

**Question 6.** TCP 443 succeeds, UDP 443 fails. Can you say HTTP/3 works because HTTPS works?

**Answer:** No. HTTP/3 typically runs over QUIC/UDP 443, whereas HTTP/2 can run over TCP 443. Verify the UDP path, actual HTTP/3 handshake/protocol, and fallback behavior.

**Question 7.** `tcpdump` prints “dropped by kernel: 300” while `UdpRcvbufErrors` does not rise. Can you conclude the UDP app lost 300 datagrams?

**Answer:** No. `tcpdump`'s “dropped by kernel” normally describes packets dropped in the **capture pipeline**, not drops at the application socket. Inspect the app's own counters and telemetry.

**Question 8.** QUIC qlog records many lost packets while `UdpRcvbufErrors` is 0. Does that prove the network path lost zero packets?

**Answer:** No. QUIC loss inference also depends on ACKs, retransmission/reordering, congestion, and drops on other hops. An empty socket buffer does not rule out in-transit packet loss.

**Question 9.** A Kubernetes Service has an A record and the pod has a UDP socket on port 9000, yet the Service declares `protocol: TCP`. Where should you look first?

**Answer:** Check the Service/EndpointSlice protocol/port/targetPort and policy/LB, because a DNS name and pod socket do not prove the Service forwards **UDP** traffic.

**Question 10.** QUIC flow-control blocked events increase while kernel UDP drops remain zero. Should you immediately raise `rmem_max`?

**Answer:** Not yet. Check stream/connection credits, app stream read rate, workers/queues, and QUIC telemetry. Flow control differs from the kernel UDP buffer.

**Question 11.** Why can 100 Mbit/s composed of many small datagrams cause higher CPU load than 100 Mbit/s composed of large datagrams?

**Answer:** Many small datagrams produce higher packets/second, increasing per-packet handling, metadata, interrupts/polling, syscalls, or parsing; bit/s throughput does not directly reflect packets/s processing capacity.

**Question 12.** Why can't you subtract events written to the DB by the app from host-wide `UdpInDatagrams` to conclude packet loss?

**Answer:** The two metrics belong to different layers, scopes, and definitions: the kernel may count multiple sockets, and the app may parse one datagram into multiple events or reject valid messages per policy. You need same-flow, same-window metrics instrumented at exact measurement boundaries.

**End-of-Lesson Lab:** In an authorized lab, choose a UDP receiver or QUIC server that exports metrics. Measure **two windows**: baseline traffic and an approved safe burst. In each window record IP:port/protocol, network namespace, socket `Recv-Q/skmem`, deltas for `UdpRcvbufErrors/NoPorts/InErrors`, NIC drops, sender datagrams/s, and receiver app reads/s; for QUIC also record RTT/loss/flow-control/HTTP3 status. Calculate rates and list **at least two competing hypotheses** for any missing data. A satisfactory conclusion distinguishes **packets never reaching the NIC**, **packets dropped before/at the socket**, **packets read yet processed slowly**, and **QUIC transport constraints**, accompanied by follow-up measurements capable of falsifying hypotheses without disrupting production.
