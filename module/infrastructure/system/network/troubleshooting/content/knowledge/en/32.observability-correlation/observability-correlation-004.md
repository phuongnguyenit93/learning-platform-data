# Correlating NIC, TCP, Proxy, and Backend Metrics to Locate Bottlenecks

An API suddenly experiences a p99 latency spike from **180 ms to 4.2 seconds**. The server's NIC reports average bandwidth at only 30% of link speed, the proxy reports numerous upstream timeouts, and the backend shows 45% average CPU. Looking at each chart in isolation, an investigator might conclude “neither the network nor CPU is saturated.” Yet **a single CPU core handling network interrupts might be saturated**, **TCP retransmissions might have spiked during a brief 20-second burst**, **the proxy might be waiting on a tiny connection pool**, or **a slow dependency might be piling up requests in the backend**. Each scenario creates the exact same latency symptom while requiring remediation at a completely different layer.

Locating a bottleneck requires more than collecting lots of metrics—you must **correlate the exact requests, exact path, exact timestamps, exact units, and exact measurement scope** across **NIC → TCP → proxy/load balancer → backend application and dependencies**. One rising counter does not prove it caused the failures; a clean p99 histogram at the proxy does not refute requests timing out before ever reaching the proxy.

This lesson belongs to the **Observability Correlation** chapter of the `NETWORK_TROUBLESHOOTING` module, training DNS, IP, routing, TCP, TLS, and HTTP diagnostics using measurement tools and logs to **isolate the direct mechanism rather than guessing configuration changes**. Addresses **192.0.2.10**, **198.51.100.20**, **203.0.113.80**, hostname **api.example.test**, and illustrative figures do not represent real systems. Collect metrics/traces/packets and run load tests only within authorized scope.

## 1. Learning Outcomes

After this lesson, learners can:

1. Trace a request path across **client, NIC, TCP connection, proxy, backend, database**, and the return path.
2. Normalize **timestamps, source labels, units, intervals, counter resets, and sample denominators** before comparing dashboards.
3. Read **NIC utilization, packets/s, errors, drops, queues/drivers, and softirq**, distinguishing real congestion from low averages.
4. Read **TCP RTT, retransmissions, congestion window, receive window, socket buffers, SYN backlog, and accept queue**, understanding each signal's limits.
5. Read proxy **downstream vs. upstream**, connection reuse, pending requests, request timeouts, resets, circuit breakers, retries, and upstream latency.
6. Correlate backend **per-core/cgroup CPU, thread/event-loop/worker pools, GC, memory pressure, DB pools, queues, and dependency latency**.
7. Understand **request throughput, concurrency, latency**, and Little's Law in steady state; avoid adding/subtracting p99s.
8. Build an evidence matrix spanning multiple TCP hops and write conclusions **backed by evidence, explicit limitations, and next measurement steps**.
9. Design controlled experiments, protect PII/credentials, and validate improvements post-change.

## 2. View a Logical Request, Never Confuse It With One TCP Connection

~~~mermaid
flowchart LR
    C["Client / browser"] --> E["Client NIC and TCP"]
    E --> L["Load balancer / ingress"]
    L --> P["Proxy downstream → queue/route → upstream"]
    P --> B["Backend TCP accept → worker/event loop"]
    B --> D["DB/cache/remote dependency"]
    D --> B
    B --> P
    P --> L
    L --> C
~~~

This is the logical path. A proxy may **terminate TCP/TLS** and open a **different TCP connection** to the backend. One HTTP/2 connection carries many request streams; one logical request can trigger **multiple upstream attempts due to retries**; caches can return responses without ever reaching the backend. Therefore:

- **Request ID/trace ID** correlates the logical request.
- **5-tuple/TCP sequences** analyze **one TCP connection on one hop**.
- **Metric labels** align nodes/Pods/services/backends/zones over the same time window.
- **Timestamps and duration definitions** align stages chronologically.

**Do not compare TCP sequence numbers between client→proxy and proxy→backend as if they belonged to the same session.** Never subtract proxy p99 from backend p99—or vice versa—to infer “network” p99.

## 3. Four Layers That Form Queues, Five Types of Evidence

| Layer | Common Queues or Limits | Indicative Signals | Additional Evidence |
| --- | --- | --- | --- |
| **NIC/driver/kernel** | Link speed, TX/RX ring, qdisc, softnet backlog, IRQ/softirq | Drops, overruns, queue occupancy, interface errors | per-interface counters, qdisc stats, CPU softirq, capture |
| **TCP transport** | Congestion control, receive window, send/receive socket buffers, listen backlog | Elevated RTT, retrans, zero rwnd, send-q/recv-q, resets | ss -ti/-lnt, TcpExt, SYN/ACK capture |
| **Proxy/load balancer** | Connection pool, pending requests, concurrency cap, retry queue | Pending, upstream connect time, overflow, timeout, upstream reset | Proxy access-log timings/flags, per-cluster stats |
| **Backend/application** | Worker/thread pool, event loop, DB pool, GC/locks, dependencies | Busy workers, event loop lag, queue wait, DB wait, GC pauses | App traces, runtime metrics, dependency logs |

Five valuable types of evidence: **(1) client request outcomes, (2) per-hop counters, (3) trace latency breakdown, (4) per-connection flow/packet data, (5) timestamps of config or load changes**. You do not always need all five if fewer suffice to falsify the main hypotheses.

A **bottleneck** is where the system fails to keep up with current traffic or progress under a specific constraint. **Symptoms** like elevated p99, 503s, TCP timeouts, or long queues are outcomes; they do not automatically identify location or cause.

## 4. Start From User Symptoms and the Right Cohort

Before browsing dashboards, record:

~~~text
Incident: api.example.test /checkout slow
Time window UTC: 10:00–10:15, baseline 09:00–09:15
Client source: mobile users via edge region A
Target: HTTPS :443; backend service: payments
Outcome: p99 4.2 s; 5xx = 2.1%; client timeouts = 4.8%
Unaffected: desktop users via edge region B
Change near 10:00: deploy v2, impact not yet determined
~~~

**Do not pool all traffic together** when only one endpoint/region/version is failing. Global p99 can look normal because most requests come from healthy cohorts, while a smaller failing cohort suffers severe impact.

Useful dimensions: **service, route/method, client region, backend version, instance/node, AZ, protocol HTTP/1.1–HTTP/2/gRPC, IPv4/IPv6, response origin, error type**. Keep metric labels **bounded in cardinality**; never create metric labels for individual user IDs, trace IDs, or raw URLs containing identifiers.

## 5. Synchronize Time Before Joining NIC/TCP/Proxy/Backend

An event at client 10:00:00.500, proxy 09:59:59.930, and backend 10:00:01.100 **cannot be compared directly** when clocks differ:

- Logs may use UTC, local timezones, or epoch milliseconds.
- Proxy access logs often stamp **request completion time**, whereas application traces may stamp **start time**.
- Metric counters have 15–60 second **scrape intervals**, whereas packet captures have microsecond resolution.
- Metric pipelines can lag during ingestion, scrape server clocks may differ from host time, and exporter caching adds lag.
- Containers, hypervisors, VMs, and on-prem clocks can drift when NTP/PTP is unsynchronized.

**Normalize UTC/offsets**, and record timezones, sampling intervals, NTP status, and timestamp types: **event happened**, **log emitted**, **metric sampled**, **metric ingested**. When clock skew is significant, correlate via request IDs, flow tuples, handshake sequences, and durations instead of trusting raw clock ordering.

### Time Matrix

| Source | Timestamp to Record | Common Pitfall |
| --- | --- | --- |
| NIC counter | Counter read time, sampling interval | Subtracting snapshots across mismatched intervals |
| TCP stats | Socket/connection snapshot time, uptime | Comparing sockets whose state changed after timeout |
| Proxy access log | Start/end and duration semantics | Treating response-end as request-start |
| Backend trace | Span start, duration, trace ID | Treating one sampled span as the whole request population |
| App log | Emit time and request association | Log buffering delay or async flush |
| Packet capture | Capture clock, interface, drops | Clock skew making packets appear backward in time |

## 6. Distinguish Counters, Gauges, Histograms, and Event Logs

| Type | Examples | Proper Reading |
| --- | --- | --- |
| **Monotonic counter** | NIC rx_dropped, TCP retransmits, proxy request_total | Measure **rate/increase** over an interval; handle resets |
| **Gauge** | Active connections, pending queue, CPU utilization | Observe snapshots/trends; do not take arbitrary rates |
| **Histogram** | Request duration buckets, queue wait buckets | Compute quantiles from **aggregated distributions** over matching scope |
| **Summary/quantile** | Process-exported p95 latency | Never sum or average per-replica p95s to get service p95 |
| **Event/log** | upstream connection reset, packet drop reason | Join by request/flow/time; samples may be incomplete |
| **Trace spans** | proxy wait, backend handler, DB query | Explains sampled requests; subject to selection bias |

A **high cumulative counter** does not prove a new incident: a host up for 70 days with 2 million retransmissions may be completely healthy if its **current rate** is low. Conversely, a flat counter could mean a stalled exporter, a different NIC, or sampling missing the failure window.

## 7. Keep Rate Calculations Consistent

If NIC **rx_dropped** increases from 900 to 1,140 over 60 seconds:

\[
\text{drop rate}=\frac{1140-900}{60}=4\ \text{packets/s}
\]

If **rx_packets** rose by 1,200,000 packets over the same period, the drop fraction for that counter is:

\[
\text{drop fraction}=\frac{240}{1\,200\,000}=0.0002=0.02\%
\]

This is a **ratio over that specific counter population**, not **application packet loss rate** or proof of user errors; a few NIC drops might cause zero retransmissions or might cause tail latency depending on traffic. Know the **driver/hardware/kernel** counter definition, timing, and scope.

In Prometheus, use **rate(counter[window])** or **increase(counter[window])** on valid counters to handle resets properly; pick a window suited to scrape density and incident length:

~~~promql
rate(node_network_receive_drop_total{device="eth0"}[5m])
increase(node_network_receive_drop_total{device="eth0"}[5m])
~~~

Metric names depend on exporter/version; **device="eth0"** is illustrative and may not match your real interface. **Do not use `irate` for all long-term alerting** just because spikes look sharper; equally, avoid windows so long that microbursts disappear.

## 8. Throughput, Latency, Concurrency, and Little's Law

In a steady-state system with consistent boundary definitions, Little's Law states:

\[
L = \lambda W
\]

Where **L** is the average number of requests in the system, **λ** is average throughput (requests/second), and **W** is average time a request spends in the system (seconds).

Example: **500 requests/s** and **0.20 s** mean latency:

\[
L = 500 \times 0.20 = 100\ \text{requests in flight (average)}
\]

If throughput stays around 500/s while mean latency climbs to 1.2 s:

\[
L \approx 600\ \text{requests in flight}
\]

This indicates rising concurrency/queuing **if the system is near steady state over the same population**, though it does not pinpoint **NIC, proxy, or DB** as the accumulation point. During traffic ramp-ups, retries, timeouts/drops, rate limiting, or unbounded backlog growth, stationarity assumptions may break down.

**Never substitute p99 for W** in Little's Law to compute “p99 concurrency.” The formula applies to **means**, not quantiles.

## 9. p95/p99 Percentiles: Never Add or Subtract Across Hops

Suppose:

~~~text
Client p99 end-to-end: 1000 ms
Proxy p99 upstream:     600 ms
Backend p99 handler:    450 ms
~~~

**Never deduce “network p99 = 1000 − 600 − 450 = −50 ms.”** Those percentiles can belong to **different requests**; systems also have retries, parallel spans, sampling, and queues. For a specific request, analyze its **critical path** and overlapping phases:

~~~text
request-id=R123
client total             920 ms
  proxy downstream wait   80 ms
  upstream attempt #1    500 ms (timeout)
  upstream attempt #2    240 ms (backend processing 170 ms)
  response return         20 ms
  other/scheduling        80 ms
~~~

Numbers are illustrative; **span semantics must be explicit** to know whether phases are sequential or overlapping. With fan-out, the sum of child span durations can exceed end-to-end duration due to parallelism.

**SLOs must cover the true population of user operations**—never conclude the system is healthy from a p99 of **successful requests only** when timeouts were excluded from the histogram.

## 10. Units and Direction of Data Are Part of Root Cause

| Measurement | Common Units | Pitfall |
| --- | --- | --- |
| NIC speed | **bits/s** | Comparing against bytes/s while forgetting ×8 |
| Network packet rate | **packets/s** | Can saturate PPS while Mbps looks low |
| RTT | **ms** or **µs** | Off by 1,000× when joining |
| TCP retransmits | **segments/s** or **bytes/s** | Not equal to failed request count |
| Proxy duration | **ms, µs, ns, s** per product | Some duration metrics are histograms in seconds |
| Backend throughput | requests/s | Retries make backend attempts/s exceed client operations/s |
| CPU utilization | % of one core vs % of node/cgroup | 100% on one core hides inside an 8-core average |
| Queue length | requests/connections/packets | Does not replace queue wait duration |

A 10 Gbit/s NIC transmitting **400 MB/s** carries roughly **3.2 Gbit/s** of payload (at 8 bits/byte), **not 400 Mbit/s**. L2/L3/L4 overhead and how counters count bytes cause wire utilization to differ from application payload; compare only when **units and scope** are known.

## 11. NIC: Measuring Load by Direction, Bitrate, and Packet Rate

An interface can saturate **RX** while TX is idle, or vice versa. Measure:

- **RX bytes/s and TX bytes/s** against the corresponding link/shaping rate.
- **RX packets/s and TX packets/s**: high PPS from small packets can bottleneck CPU/drivers long before Mbps saturates.
- **RX/TX errors** (CRC, frame, carrier per driver) differ from **RX/TX drops** caused by buffer/queue exhaustion or policy.
- **Broadcast/multicast** and packet sizes; broadcast/ARP storms can burn CPU with little application throughput.
- **Interface state and negotiated speed/duplex** on physical links; inside VMs/veths, reported link speed may **not reflect actual hypervisor quotas**.

For instance, RX hovering near **900 Mbit/s on a 1 Gbit/s limit** alongside rising RX drops and TCP RTT points toward saturation. Yet **100% softirq on one CPU core at 150 Mbit/s with small packets** can equally be a choke point. Look at real limits, not just nominal link-speed percentages.

### Linux Commands to Read NIC Stats

~~~bash
ip -br link
ip -s link show dev eth0
cat /sys/class/net/eth0/statistics/rx_packets
cat /sys/class/net/eth0/statistics/rx_dropped
cat /sys/class/net/eth0/statistics/tx_packets
cat /sys/class/net/eth0/statistics/tx_dropped
~~~

**eth0 is an example name**; containers may use `veth`, hosts may use `ens5`, `bond0`, VLANs, tunnels, or cloud ENIs. Take **two timestamped readings** or use exporter metrics to compute rates; a single cumulative snapshot is insufficient. Never sum host NIC bytes and container veth bytes as two independent streams when they are the **same packets at two observation points**.

## 12. NIC Errors, Drops, and Discards Are Not Automatically On-Wire Loss

| Counter | What It May Indicate | What It Cannot Prove |
| --- | --- | --- |
| **rx_errors** | Receive errors at driver/hardware | Every errored packet was an app request |
| **rx_dropped** | Packets discarded per interface/driver definition | Dropped due to remote network congestion |
| **tx_dropped** | Kernel/driver TX failed to forward some packets | Destination missed them due to ISP fault |
| **rx_crc_errors** (if present) | Physical/L2 integrity issue | Application TLS error |
| **missed/overrun/no_buffer** | RX ring or driver could not keep up | Raising MTU alone will fix it |
| **queue_discards** | Packets dropped in qdisc/queue by policy | Physical NIC hardware failure |
| **ethtool driver stats** | NIC/firmware-specific counters | Vendors define identically named counters the same way |

**Counter names and meanings vary across drivers and kernels.** An `rx_dropped` counter may include packets dropped for reasons unrelated to physical errors. Check driver docs, time series, workload profile, and TCP outcomes to assess impact.

Read-only example commands (subject to permissions and feature support):

~~~bash
ethtool eth0
ethtool -S eth0
ethtool -g eth0
tc -s qdisc show dev eth0
~~~

**`ethtool -g`** reads ring parameters without changing them; **`tc -s qdisc show`** reads qdisc stats/counters. Never run **`ethtool -G`** or **`tc qdisc change`** during observational diagnostics without approval.

## 13. Qdisc, Kernel TX Queues, and Microbursts

A network averaging **200 Mbit/s** can still hit **microbursts up to the egress limit** for a few milliseconds, causing queue buildup or drops invisible on a 1-minute chart.

~~~text
10:00:00.001    0.2 Gbit/s
10:00:00.010   10.0 Gbit/s burst
10:00:00.015   qdisc queue full → drops
10:00:00.100    0.1 Gbit/s
1-minute average appears very low compared to port speed
~~~

Check:

1. **qdisc backlog/drops/overlimits** on the actual interface.
2. **NIC TX ring** and driver queue stats; virtualization/cloud may enforce hidden shaping/credits.
3. **Packet pacing, QoS, tc shaping**, and instance/ENI bandwidth caps.
4. **TCP send-q, RTT, retrans** in the exact same window.
5. **Per-second/sub-second monitoring** or authorized packet timestamps.

An **overlimits** counter tracks how often the qdisc hit shaping/pacing conditions per its definition—**not automatically dropped packets**. Know the qdisc algorithm (`fq`, `fq_codel`, `cake`, `tbf`, `mq`...) and its counter semantics.

## 14. Interrupts, Softirq, NAPI, and Per-Core CPU

Linux packet receive paths rely on **interrupts, NAPI polling, and softirq (`NET_RX`)**. When a receive queue is pinned or concentrated on one CPU, that core can saturate while **node CPU averages 30%**, causing queues/drops and TCP latency.

~~~bash
cat /proc/interrupts
cat /proc/softirqs
cat /proc/net/softnet_stat
mpstat -P ALL 1 5
~~~

**`mpstat`** belongs to sysstat and may not be installed. **`/proc/net/softnet_stat`** prints **hex values per CPU** whose column positions vary by kernel version; **never interpret a column without confirming the kernel version**. Compare **deltas over time** for the relevant backlog/drop/time_squeeze fields rather than drawing conclusions from raw cumulative numbers.

If one core shows very high **`%softirq`**, skewed per-queue NIC packet counts, and rising `rx_missed`/`rx_dropped`, suspect a **receive processing bottleneck**. Load distribution depends on RSS/RPS/IRQ affinity, CPU pinning, and container quotas; inspect the real topology. Never alter IRQ affinity, RSS, or CPU frequencies before measuring and assessing impact on other workloads.

## 15. Cloud Virtual NICs and Host-veth: Pick the Right Layer

A Kubernetes request may traverse:

~~~text
Pod eth0 (veth)
  → host veth peer
  → CNI overlay/eBPF/bridge
  → host NIC (ens5)
  → cloud fabric / underlay
~~~

Counters on Pod `eth0`, host `veth`, and host `ens5` are **different vantage points potentially seeing the same flow**, alongside traffic from other Pods, overlay encapsulation, NAT, and service routing. When only one Pod fails:

- Compare **Pod/namespace interfaces, Pod CPU throttling**, host NIC, and CNI drop/flow logs.
- Check **node placement** to see if failures are same-node, cross-node, or cross-zone.
- Distinguish **overlay MTU**, fragmentation/PMTU, and underlay errors.
- Check provider-specific cloud bandwidth/PPS quotas or accelerated networking policies.

**Do not sum NIC bytes across all layers into total system throughput.** Equally, **zero `rx_dropped` on the host NIC** does not rule out CNI/eBPF/NetworkPolicy drops upstream of the Pod. A virtual interface reporting 10 Gbit/s does not guarantee the cloud instance actually gets 10 Gbit/s.

## 16. TCP: Identifying the Exact Connection, Source, Destination, and State

~~~bash
ss -tn
ss -tin
ss -lnt
ss -s
~~~

In **`ss -tin`** output on compatible Linux/iproute2 versions, you may see **rtt, rttvar, cwnd, ssthresh, retrans, bytes_acked, bytes_received, delivery_rate, pacing_rate, rto**... Not every kernel exports all fields. Read the exact **5-tuple**, state (`ESTAB`/`SYN-SENT`), route/interface, and timestamp; one host holds thousands of connections with wildly different RTTs.

Common states:

| State | Indicates | Does Not Prove |
| --- | --- | --- |
| **SYN-SENT** | Client is attempting to open TCP | SYN reached the server |
| **SYN-RECV** | Server has an incomplete handshake | App accepted successfully |
| **ESTAB** | TCP handshake completed per kernel | TLS/HTTP/DB processing is healthy |
| **CLOSE-WAIT** | Peer sent FIN, local app has not closed socket | Every CLOSE-WAIT is a network bug |
| **TIME-WAIT** | Post-close TCP phase | Automatically a leak when count is large |
| **FIN-WAIT** | Partial shutdown state | Definite RST or packet loss |

Never use a **`netstat` snapshot counting `TIME-WAIT`** alone as justification to expand ephemeral ranges or tweak kernel sysctls; measure connection rates, port pressure, and per-process socket lifecycles.

## 17. RTT Is Not Application Latency

TCP **Round-Trip Time (RTT)** typically measures time from sending data to receiving its ACK per kernel estimation. **HTTP request duration** can be long due to:

- Waiting on a connection pool/queue before data hits a socket.
- TCP connect + TLS handshake + DNS (if not reused).
- Backend queue/wait, database calls, GC/locks.
- Proxy retries/multiple attempts or rate limiting.
- Large byte transfers over limited bandwidth.

Example:

~~~text
TCP smoothed RTT:       8 ms
HTTP response total: 1600 ms
  queue at proxy:      950 ms
  backend handler:    560 ms
  transfer/other:      90 ms
~~~

Here, an **8 ms RTT** does not explain the 1,600 ms latency. Conversely, RTT jumping from 8 ms to 180 ms alongside NIC queue buildup/packet drops is strong evidence of path congestion, though **not proof of a specific hop** without captures/counters on both sides.

## 18. TCP Retransmissions: Evidence of Loss or Missing ACKs, Not Root Cause

TCP retransmissions occur when the sender decides a segment must be resent (RTO/fast retransmission/recovery); causes include **lost packets or lost ACKs**, reordering, spurious retransmissions, path congestion, wireless/middlebox drops, or capture artifacts.

~~~bash
nstat -az
cat /proc/net/snmp
cat /proc/net/netstat
~~~

Counters like **`TcpRetransSegs`** or **`TcpExt`** fields show kernel-level totals; read **deltas and definitions** rather than assuming 1 retransmitted segment equals 1 failed HTTP request. **`nstat`** may be absent or field names may vary by kernel/sysstat.

Wireshark's **`tcp.analysis.retransmission`** is an analysis label, not confirmation a packet was physically dropped at a hop. Duplicate TCP sequences in a capture can arise from offloads, mirroring, duplicate taps, or observation points; cross-check **ACK/SACK/timestamps, `tcpdump` drops, and NIC offloads**.

When retransmits climb:

1. Match exact **TCP 5-tuple and direction**.
2. Inspect **RTT/RTO/cwnd/window**, NIC and qdisc drops, and reverse paths.
3. Capture **both sides** if possible to locate where packets/ACKs disappear.
4. Compare against **request timeouts and proxy upstream connect failures** over the same window.
5. Distinguish **load rising before retransmits** from retransmits rising before app load drops.

## 19. cwnd, rwnd, Zero Receive Window, and BDP

TCP throughput can be bounded by the **congestion window (cwnd)**, **receiver advertised window (rwnd)**, **RTT**, app send/receive speeds, and other limits. A simple intuitive approximation in some cases:

\[
\text{throughput}_{max}\lesssim\frac{\min(cwnd,rwnd)}{RTT}
\]

Convert cwnd/rwnd to **bytes** and RTT to seconds; Linux `ss` may report cwnd in segments, requiring MSS to convert. This is only an intuitive model, not a substitute for actual CUBIC/BBR, flow control, pacing, and application behavior.

**Bandwidth-delay product (BDP)**:

\[
BDP=bandwidth\times RTT
\]

For example, a 1 Gbit/s path at 80 ms RTT has a BDP of **10 MB** (roughly 10,000,000 decimal bytes). If the effective window is only 256 KiB without other mechanisms, a single flow cannot fill a 1 Gbit/s pipe. Yet **never blindly raise kernel TCP buffers** before verifying receiver windows, autotuning, application read rates, and policy.

**TCP ZeroWindow** often means the **receiver/application is not reading its socket fast enough**, indicating a backend bottleneck rather than network packet loss. Distinguish receiver-window constraints from sender congestion windows, app backpressure, and packet loss.

## 20. Listen Backlog and Accept Queue: TCP Established Does Not Mean App Accepted

On Linux:

~~~bash
ss -lnt
ss -lnt sport = :8080
nstat -az
~~~

For a **LISTEN socket** in typical Linux/iproute2, **`Recv-Q`** usually represents connections waiting to be **accepted** while **`Send-Q`** represents the configured backlog cap; verify exact version/semantics. Counters like **`TcpExtListenOverflows`** and **`TcpExtListenDrops`** (if exported by the kernel) reveal listen/accept queue pressure.

A process with **low average CPU** whose event loop is blocked or accept thread is unscheduled can let the backlog fill; clients see **connect timeouts/resets** despite low NIC bytes and healthy routing.

**SYN backlog** (incomplete handshakes) differs from the **accept queue** (completed handshakes awaiting `accept()`). SYN cookies or kernel tuning alter behavior. Never toggle SYN cookies, raise `somaxconn`, or change TCP backlogs before checking app accept latency, attack load, and ownership.

## 21. TCP Send-Q and Recv-Q: Separating Sender, Receiver, and Application

An ESTAB socket shows:

~~~text
Client A → Server B:
  Send-Q rises, high bytes outstanding
  TCP RTT rises / retrans rises

Server B:
  Recv-Q rises, application worker blocked
  Advertised receive window small or ZeroWindow
~~~

**High `Send-Q`** can mean bytes are unacknowledged or not yet flushed by the kernel per socket state; check **`ss -ti`** and real counters rather than assuming packet loss. **High `Recv-Q`** suggests the receiver has unread bytes; causes include backend event loops, CPU scheduling, thread locks, or intentional app backpressure.

When the receiver advertises **ZeroWindow**, TCP flow control stops the sender from sending more payload even on a zero-loss network. A team seeing low client throughput and buying more bandwidth will not fix a **receiver app that stopped reading**.

Inspect both sides of the **exact same TCP connection**, because proxy termination creates separate sockets; **`Recv-Q` on a proxy upstream connection** is not the backend's `Recv-Q` in all proxy topologies.

## 22. Connection Churn, TIME_WAIT, and Ephemeral Port Limits

An application opening **one TCP/TLS connection per HTTP request** instead of reusing connections can trigger:

- Elevated **SYN rate, TLS handshake rate, and CPU**.
- High **`TIME_WAIT`** counts on the active-closing side.
- High **SNAT port usage** on NAT gateways/proxies, risking port exhaustion.
- Rising **proxy `upstream_cx_connect_fail` / `connect_timeout`**.
- High p99 from DNS/connect/TLS overhead even with low RTT.

To differentiate:

~~~bash
ss -s
ss -tan state time-wait
ss -tan state syn-sent
cat /proc/sys/net/ipv4/ip_local_port_range
~~~

These commands are read-only, though socket listings can be huge and contain sensitive addresses; **never dump full lists into tickets**. **`TIME_WAIT` by itself is normal TCP state**, insufficient to conclude ephemeral port exhaustion. Measure **connection attempts/s, active connections, NAT port allocation failures, source IP/port clusters**, app pool config, and reuse ratio.

**Do not blindly enable `tcp_tw_reuse`, shrink `FIN_TIMEOUT`, expand ephemeral port ranges, or disable keep-alive** without design review and approval; such changes can break NAT/sequence safety or affect the entire host.

## 23. Packet Captures Must Match the Exact Hop and Direction

A TCP-terminating proxy:

~~~text
Client :53120 → Proxy :443     TCP connection #1
Proxy  :43618 → Backend :8080  TCP connection #2
Backend:8080  → Proxy :43618   response of #2
Proxy  :443   → Client :53120  response of #1
~~~

**TCP seq/ACK between #1 and #2 are not directly related.** Link them using proxy logs for **request ID, selected upstream host, timestamps, duration, and retry attempt index**; add trace IDs if present. With HTTPS, PCAPs outside TLS termination reveal only encrypted records and packet timing, not HTTP payloads unless legally decrypted.

~~~bash
# Example on an authorized Linux host; eth0 and IP are illustrative
sudo tcpdump -i eth0 -nn -s 160 -c 300 \
  'tcp and host 192.0.2.10 and port 8080'
~~~

When evaluating a capture, record **interface, direction, namespace, capture filter, wall clock/UTC, snaplen, drops, and offloads (TSO/GSO/GRO/LRO)**. NIC offloads make host-captured packet sizes and checksums differ from the wire; never disable production offloads just to make PCAPs look clean.

If one capture shows SYN leaving the source while the destination capture does not, check **clock skew, filter/namespace, NAT/TUN, mirror sampling, and capture packet drops** before blaming a specific hop. When backend capture shows ACKs yet the client times out, inspect **proxy downstream queues/return paths** rather than staring only at the backend.

## 24. Proxy Downstream and Upstream Are Two Distinct Measurement Domains

**Downstream** is the connection/request from client to proxy; **upstream** is the connection from proxy to backend. A proxy can:

- Receive a client request and **wait on route/cluster/connection pool** before making an upstream attempt.
- Reuse one upstream TCP connection across many logical requests.
- Return a **local reply** (403/503/429) **without sending anything to the backend**.
- Retry one operation across multiple upstream hosts.
- Buffer or stream request/response bodies under backpressure.
- Terminate TLS and open new TLS between proxy↔backend.

Example:

~~~text
T0  Client request arrived downstream at proxy
T1  Proxy route matched
T2  Request entered pending queue
T3  Upstream connection acquired (pooled or new)
T4  Backend received request
T5  Backend sent headers
T6  Proxy sent response downstream
~~~

These milestones are **not always exposed in a single log field**; verify your proxy's exact semantics. If T2→T3 = 1,200 ms while T4→T5 = 40 ms, **proxy pool/queuing** is far more likely than “slow backend compute,” though you still need pool metrics and backend concurrency to see **why the pool lacked capacity**.

## 25. Envoy: Using Cluster Metrics and Response Details to Pinpoint Location

In Envoy-based systems, metric names often include families such as:

| Metric Group (Common Examples) | What It Can Answer | Limitations |
| --- | --- | --- |
| **`upstream_cx_active` / `upstream_cx_total`** | Active/created upstream connections | TCP connections ≠ HTTP/2 streams |
| **`upstream_cx_connect_fail`** | Failed upstream connection attempts | Does not identify L3/L4/TLS root cause |
| **`upstream_rq_active`** | Currently active upstream requests | Can span multiple HTTP/2 streams |
| **`upstream_rq_pending_active`** | Requests waiting for upstream capacity | Gives no queue-wait p99 without timing |
| **`upstream_rq_pending_overflow`** | Requests rejected due to pending limit | Variants differ by version/cluster config |
| **`upstream_rq_timeout`** | Upstream request timeouts | Timeout could come from backend, network, or proxy budget |
| **`upstream_rq_retry`** | Retry attempts | Logical requests and attempts have different denominators |
| **`upstream_cx_pool_overflow`** | Connection pool / circuit breaker limit | Check limits and active workloads |
| **`upstream_rq_time`** | Upstream duration per Envoy histogram | Not total client duration by default |

**Stat names, structures, and scopes vary by Envoy version, config, and telemetry mapping**; the names above are investigative clues, not guarantees for every cluster. Use appropriate **service/cluster/route/backend** labels without merging ingress with sidecar outbound stats.

Access logs can record **`response_code_details`, `response_flags`, `upstream_host`, `upstream_cluster`, `duration`, `upstream_service_time`** when enabled. Flags like **UF, UT, UH, UO, NR** are clues—**they do not prove root cause alone** without matching cluster/EDS/policy and TCP evidence. A **503 from a backend** differs from an **Envoy local reply 503**; always identify response origin.

## 26. NGINX: Request Time and Upstream Time Have Different Meanings

For an NGINX reverse proxy, common timing variables are:

| Field | General Meaning | Pitfall |
| --- | --- | --- |
| **`$request_time`** | Total request processing time per NGINX, including client I/O | Skewed by slow client uploads/downloads |
| **`$upstream_connect_time`** | Time to establish upstream connection | Affected by connection reuse, TLS, and version |
| **`$upstream_header_time`** | Time until receiving upstream response headers | Includes both backend wait and network |
| **`$upstream_response_time`** | Time to receive upstream response per attempt | Does not equal total `$request_time` |
| **`$upstream_addr`** | Selected backend endpoint(s) | Multiple comma/colon values on retries |
| **`$upstream_status`** | HTTP status(es) of upstream attempts | Multiple statuses or dash if no upstream tried |

Fields can contain **hyphens or multiple comma/colon-separated values depending on retries/upstream groups**, not always a single number. Check the active log format; **never enable full request body/headers** just to capture timings. Very high **`$request_time` with low `$upstream_response_time`** can mean slow clients, response buffering, large uploads, or proxy queues before upstream; verify with logs/TCP.

NGINX does not emit full latency histograms out of the box if logging/modules are unconfigured. Any observability additions should be proposed with change control, sampling, and redaction.

## 27. HTTP/2 and gRPC: Connection Pools Are More Than Socket Counts

In HTTP/2, **multiple streams share one TCP connection**, bounded by **max concurrent streams, flow-control windows, and proxy scheduling**. Consequently:

- Low **`upstream_cx_active`** does not mean upstream is idle; one connection may carry many streams.
- High **pending requests** can come from per-connection stream caps, circuit breakers, or backend concurrency.
- A normal **TCP receive window** does not rule out **HTTP/2 stream-level flow control** or slow body reads in the backend.
- A **long-lived gRPC stream** holds concurrency even while requests/s looks low.
- **`grpc-status=14`** (`UNAVAILABLE`) is not synonymous with TCP packet loss; inspect deadlines, reset reasons, and upstream app status.

When comparing connections, requests, and streams, explicitly state whether the metric counts **TCP connections**, **HTTP streams**, **request attempts**, or **business operations**. Otherwise a chart saying “300 requests / 12 connections” cannot prove pool saturation.

## 28. Retry Amplification: Fewer Client Errors Does Not Mean a Healthy Backend

Suppose clients emit **1,000 logical requests/s** and the proxy retries once when **20%** fail on the first attempt:

\[
\text{upstream attempts/s}=1000+0.20\times1000=1200
\]

If the backend is near capacity, adding **200 extra attempts/s** grows queues and triggers a feedback loop:

~~~text
Slow backend → upstream timeout → proxy retry
   → higher backend load → even slower backend
   → circuit breaker / pending overflow / 503
~~~

**Do not count retried successes twice in the client success denominator.** Track:

- Client **operations/s** and error/timeout rates.
- Proxy **upstream attempts/s, retry attempts/s, per-try timeouts, selected hosts**.
- Backend **accepted requests/s, in-flight, rejected/shed/s, work cost**.
- **Idempotency**: retrying POST/payments can cause side effects if non-idempotent.

Never raise retry counts or global timeouts to “reduce 503s” while the backend is overloaded; first pinpoint **whether timeouts occur before or after backend processing**, bound retry budgets, and fix underlying capacity/queues.

## 29. Proxy Connection Pool: Saturation or Slow Backend?

Two different conditions produce identical **pending queues**:

| Condition | Proxy Pool | Backend | Verification Path |
| --- | --- | --- | --- |
| Max pool connections too small | Active hits limit, pending rises | CPU/DB low, handler fast | Pool config, queue wait, concurrency |
| Slow backend holds sockets | Active hits limit, pending rises | Busy workers/high DB wait | Backend spans, GC/DB metrics |

Never blindly raise pool limits: **widening the pool** can flood an already congested backend and worsen the outage. Conversely, adding backend replicas when the proxy **has not updated endpoints/EDS** or stays capped by connection limits will not increase throughput.

**Good diagnostics:** prove **where the queue starts** and **which resource caps it**. Compare timestamps of proxy active/pending, backend in-flight, backend service time, latency, and completion rate—not just CPU percentages.

## 30. Endpoint Discovery and Load Balancing Create Localized Bottlenecks

A Service may have 20 backend Pods while traffic piles onto 2 Pods because of:

- Stale xDS/EndpointSlice discovery.
- Session affinity/sticky cookies or connection pinning.
- Long-lived HTTP/2 connections/streams skewing load.
- Weighted routes/subset policies targeting one version.
- Healthcheck readiness/outlier ejection removing most endpoints.
- Client locality/zone preference, cached DNS answers, or LB target registration.

**25% cluster-wide backend CPU** can hide two Pods running at 100%. Inspect **per-Pod/per-endpoint request rates, pending counts, process CPU, GC, queues, and `upstream_host`**, plus healthy endpoint counts over time. An upstream cluster with **no healthy upstream** returns 503 even while NICs and other servers sit idle.

Do not change load-balancing policies or disable session affinity by guesswork; that can break stateful apps. First prove the request→backend mapping, health, and weights match design.

## 31. Backend Throughput, Concurrency, and Service Time Must Share the Same Population

A backend might serve **600 requests/s** at **50 ms mean handler time** (~30 in-flight requests inside the handler), while end-to-end requests also wait in proxy/worker queues.

Key quantities:

| Metric | Must Define |
| --- | --- |
| **Requests received/s** | Which requests count: HTTP attempts, gRPC streams, business operations? |
| **Completed/s** | Does it include 2xx/4xx/5xx/timeouts/cancellations? |
| **Active/in-flight** | Starts at ingress accept, thread assignment, or handler invocation? |
| **Queue wait duration** | Waiting for worker, connection, DB connection, semaphore, or event loop? |
| **Handler duration** | Includes DB/remote calls or CPU logic only? |
| **Dependency latency** | Shares the same request ID and parent span? |
| **Rejections/s** | Rejected before or after request admission? |

High **accepted requests/s** over an interval does not prove adequate backend capacity when **queue length keeps growing** and completions/s stalls. **Low average CPU** does not rule out single-threaded bottlenecks or DB pool exhaustion.

## 32. Average CPU vs. Per-Core / Cgroup CPU

A container on a 16-core node using **100% of 1 core** shows up on a node dashboard as **6.25% total node CPU**, even though a critical Java event loop or TLS worker is saturated. On Kubernetes, **CPU quota/throttling** can stall processes while the host node still has idle CPU.

If authorized:

~~~bash
top -H
ps -eo pid,tid,pcpu,comm --sort=-pcpu
cat /proc/stat
~~~

With cgroup v2, files like **`cpu.stat`**, **`cpu.max`**, and **`cpu.pressure`** are helpful, though cgroup paths and container mappings depend on the environment:

~~~bash
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
~~~

Do not read the root cgroup and apply it to a specific Pod running in a sub-cgroup. **CFS throttling** requires comparing **throttled periods/time** over an interval against workload; **CPU PSI** measures task stall time due to pressure per kernel semantics, which is not identical to a single core hitting 100%.

If proxy or backend **p99 spikes coincide with throttling and run-queue pressure**, suspect CPU scheduling/cgroup limits; confirm via traces/queue waits before raising quotas or scaling broadly.

## 33. Thread Pools, Event-Loop Lag, and Lock Contention

A backend can choke even with healthy TCP:

~~~text
Proxy → Backend TCP established
Backend accepted 1000 requests/s
Java HTTP executor: 100/100 worker threads busy
Task queue: grew from 50 to 8,000
Database call wait: only 10 ms
Client p99: rose from 100 ms to 6 s
~~~

**Candidate mechanism:** requests waiting on the worker/thread pool. Measure **executor active threads, queue depth, queue wait, event-loop lag, lock contention, bounded thread dumps, and per-thread CPU**.

In event-loop frameworks, blocking operations on the event loop prevent reading sockets and running callbacks, causing **TCP `Recv-Q` growth / ZeroWindow** alongside proxy upstream timeouts. That is **application-to-TCP backpressure**, not evidence of network packet loss.

**Do not blindly inflate thread pools**: if real work depends on a 20-connection DB pool, adding 500 workers merely shifts the queue from the worker pool to the DB pool while increasing memory/lock contention and p99.

## 34. Database Connection Pools Are Frequently Mistaken for Network Bottlenecks

Consider a backend with:

~~~text
HTTP requests/s:       400
DB pool max:           20
DB active connections: 20/20
DB pending requests:   180
DB query service time:  5 ms
DB connection acquire wait p99: 2.5 s
Proxy upstream timeout: 3 s
~~~

Even when DB queries average 5 ms, **connection acquisition wait** can explode if transactions hold connections too long or leak them. Separate **DB pool wait** from **DB query execution time**, and from **database CPU/locks/I/O**.

In Java with HikariCP, metric families like **`hikaricp_connections_active`**, **`hikaricp_connections_pending`**, and **`hikaricp_connections_timeout_total`** may appear when telemetry is enabled; label names depend on framework/exporter. Never assume every Java app uses HikariCP.

If **DB pending rises before proxy pending**, a strong hypothesis is that the **backend holds upstream connections open while waiting on the DB**, causing secondary proxy queueing. **Never adjust MTU or open firewalls just because the proxy returned 504** when traces prove DB wait.

## 35. Garbage Collection, Memory Pressure, and Stop-the-World Pauses

A backend JVM can show **low average CPU**, yet a **600 ms GC stop-the-world pause** stalls request processing, spiking proxy upstream p99, filling socket `Recv-Q`, and expiring HTTP deadlines.

Signals to inspect:

- **JVM GC pause duration distribution**, frequency, and collector type.
- **Heap occupancy/allocation rate**, old-gen promotion, direct/off-heap memory.
- **Process RSS, major page faults, host memory PSI/swap** (if applicable).
- **Java thread scheduling**, event-loop lag, and safepoint pauses.
- **Proxy upstream timeouts** with matching timestamps, request IDs, and backend instance.

GC logs/JFR may expose sensitive environment details and carry overhead; enable only per JDK/runbook, time cap, and authorization. **Never swap GC collectors or resize heaps** to cure a p99 spike without proving GC caused it and reviewing container OOM limits.

**A single 600 ms pause does not directly explain a 5 s timeout** unless requests retried multiple times or queued deeper; stitch the full timeline and cascading effects.

## 36. Storage, Dependencies, and Business Logic Driving Tail Latency

A backend may emit HTTP only after waiting on:

~~~text
Backend handler span 1.7 s
  app CPU work            30 ms
  DB connection acquire 900 ms
  DB query              450 ms
  external API call     270 ms
  scheduling/other       50 ms
~~~

If proxy logs show **`upstream_header_time` 1.8 s** and backend traces show **1.7 s handler**, most time likely went to **the backend/dependencies**, not the 8 ms TCP RTT path. However, the gap between proxy upstream send and backend span start can contain **backend accept/queueing**, so never assume all remaining difference is network.

Common dependency bottlenecks: **slow DB queries/locks, disk IOPS, cache misses, rate limits, external HTTP services, message brokers, filesystem mounts, DNS resolvers, and dependency TLS handshakes**. Match metrics to the actual resource and cohort; never blame “the DB” just because a trace contains a DB span if the bulk of the wait happened earlier in a queue.

## 37. OpenTelemetry and Distributed Tracing: Bridging Layers Without Replacing Counters

In systems supporting OpenTelemetry or equivalent tracing, one logical request can carry:

~~~text
trace_id = T-EXAMPLE
  client span
    gateway HTTP SERVER span
      proxy upstream CLIENT span
        backend HTTP SERVER span
          DB CLIENT span
~~~

**Trace ID** links spans in the same request context; **span ID** identifies each operation. Depending on deployment, the **proxy layer may not emit spans**, and retries may generate multiple CLIENT spans. Propagation headers like **`traceparent`/`tracestate`** must be validated, governed for sampling/privacy, and never used as security identities.

**Traces do not replace NIC/TCP metrics**, because most traces lack packet-level RTT, qdisc counters, or NAPI drops. Conversely, aggregate NIC counters lack direct trace IDs. Bridge them via **time window, source/backend instance, host/node, network interface, upstream host, and request cohort**.

### One Slow Trace Does Not Prove the Whole Service Is Slow

Sampling may retain:

- 1% random requests.
- Only high-latency traces (tail sampling).
- Only errors or requests with specific headers.

**Selection bias:** if only slow traces are kept, do not compute service-wide p99 or means from them without knowing sampling strategies and weights. Traces excel at **explaining mechanisms for individual requests**; population-accurate metrics/histograms **measure rates and blast radius**.

## 38. Exemplars and Histogram-to-Trace Linkage

A latency histogram can attach **exemplars** referencing a representative trace in a bucket (when supported by the ecosystem). Good workflow:

1. Check **p99 histogram by route/backend/version** to locate the bad window.
2. Pick **traces linked via exemplars/tracing** in that exact window and cohort.
3. Inspect the slow request's **critical path**: proxy wait, backend handler, DB.
4. Check **NIC/TCP counters** on the specific node/Pod of that trace, not cluster-wide averages.
5. Check **at least one fast control sample** from the same cohort to avoid generalizing from an outlier.
6. Cross-check counts of **untraced timeouts/errors** in the same window.

Never put **raw `trace_id` into metric labels** per request: cardinality explodes. Exemplars, log correlation, or the tracing backend handle event-level linkage.

## 39. Histogram Aggregation: Why You Never Average Replica p99s

Suppose a service has two replicas:

| Replica | Requests | p99 Latency |
| --- | ---: | ---: |
| A | 99,000 | 100 ms |
| B | 1,000 | 5,000 ms |

The unweighted average of the two p99s is **2,550 ms**, which is **not the p99 of the combined 100,000 requests**; even a weighted average is mathematically inaccurate. Computing service-wide p99 requires aggregating distributions from **raw observations** or **histogram buckets sharing identical boundaries/semantics** before estimating the quantile.

For a classic Prometheus histogram, illustrative query:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

**Metric names, units, labels, and histogram types depend on instrumentation.** This formula applies to **classic histograms with `le` buckets**; native histograms use different syntax/aggregation. **Never aggregate routes with different request semantics** or replicas with mismatched bucket boundaries and assume p99 is exact.

**The 99th percentile is only meaningful with enough samples**; 5 requests in a minute cannot produce a stable p99. Under low traffic, check observation counts, errors, and absolute durations.

## 40. Do Not Exclude Timeouts From Latency Just Because They Never Finished

An HTTP client issues 100 requests:

~~~text
95 requests complete in 100 ms
 5 requests time out after 10 s with no response status
~~~

If the histogram **only records requests that returned a response**, p99 looks great at ~100 ms while **5% of users suffer severe failures**. Monitor **end-to-end operation duration including timeouts**, error/timeout rates, and SLO burn; if failed operations omit durations, add dedicated metrics.

With proxy retries, one business request may generate 3 attempts; the backend attempt histogram and client operation histogram use **different denominators**, so do not compare their success rates as if they were the same population.

Define outcomes clearly: success, client timeout, 4xx, 5xx, cancelled, policy denied, circuit-breaker rejected. A **499 / client disconnect** can be user cancellation, deadline expiry, or slow upstream; read the timeline rather than calling it “network error.”

## 41. Observation Windows Must Span Before, During, and After the Incident

Example timeline:

~~~text
09:55–10:00   normal baseline
10:00:05      deployment v2
10:00:20      backend DB pending rises
10:00:22      proxy pending rises
10:00:25      client p99 rises
10:00:27      upstream timeouts / retries rise
10:01:00      NIC tx bytes/s rises slightly from retries
10:10:00      rollback
10:10:15      DB pending drops
10:10:25      proxy pending drops
10:10:30      client p99 recovers
~~~

**Chronological order supports hypotheses**, yet **correlation alone never proves causation**: a deployment and a traffic surge can coincide. Check **version cohorts, unaffected controls, dependency timings, and which variables actually changed**. When timestamps have skew or scrape lag, do not draw conclusions from 2-second differences.

For before/after comparisons, hold **route, source population, backend pool, protocol, traffic mix, payload size, concurrency, and interval** as constant as possible.

## 42. Designing Controlled Experiments Without Heavy Load in Production

An appropriate test needs:

- **Authorized source**, destination, request method, and synthetic data causing no side effects.
- **One or a few flows**, explicit timing, clear timeout, and sufficient sample count.
- **Comparable baseline and failing scenarios**: host, route, path, payload size, TLS/proxy.
- **Before and after** logs/counters/captures on synchronized clocks.
- A designated owner and **abort thresholds** (e.g., abnormal error rate/CPU).
- No **full request bodies, passwords, or tokens** logged; store results per access controls.

Example HTTP client timing check (if `curl` is available):

~~~bash
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 10 \
  --write-out 'lookup=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} code=%{http_code}\n' \
  https://api.example.test/health
~~~

`curl`'s **`time_*`** fields are generally **cumulative timestamps from request start**, not independent additive segments: **TLS alone ≈ `time_appconnect − time_connect`** when no proxy is used and definitions match. With HTTP proxies, reused connections, HTTP/2, DNS caching, or redirects, fields can be 0 or require different interpretation. **A single `curl` test does not represent the production traffic mix.**

Never run `iperf3` or load tests against real environments without capacity planning and approval; this lesson's goal is **isolation**, not adding congestion during an active incident.

## 43. Scenario A — RX Ring Drops Paired With TCP Retransmissions

**Context:** A node serving TCP/443 sees **NIC RX packets/s quadruple**, driver-specific `rx_missed`/`no_buffer` begin rising, client-to-node TCP retransmissions climb, and client p99 spikes. Backend handler p95 stays nearly flat.

~~~text
09:55  NIC RX packets/s 80k, rx_missed delta ~0
10:02  NIC RX packets/s 310k, rx_missed delta 15k/min
10:03  client-side TCP retrans rate rises
10:03  client p99: 180 ms → 1.6 s
10:03  backend handler p95 ~40 ms
~~~

**Strong hypothesis:** insufficient receive processing/ring capacity on the **affected node**. **Do not finalize** from `rx_missed` alone since driver semantics vary; add **per-queue stats, softirq/IRQ, captures/client retrans, and workload PPS**.

**Distinction:** If request packets drop before the TCP stack, the backend handler histogram only measures requests that arrived and thus looks clean. Never enlarge backend thread pools to cure pre-app packet loss. Fixes to NIC/RSS/rings/instance sizing require evaluating total load and obtaining approval.

## 44. Scenario B — Microbursts Trigger Qdisc Drops Despite Low Average Bandwidth

**Context:** A 10 Gbit/s proxy node shows a 1-minute TX average of only 1.2 Gbit/s; 503s/timeouts spike for 5 seconds when a batch job starts. **`tc -s qdisc`** and a sub-second exporter show qdisc backlog/TX drops during the burst.

**Candidate mechanism:** burst exceeds **instantaneous egress/shaping capacity**, causing queueing/drops while average utilization looks low. Proxy upstream TCP retrans and RTT rise in the same window.

**Corroboration:** per-second/sub-second byte/packet rates, qdisc drop deltas, NIC TX queues, cloud egress shaping limits, and burst source. Inspect TCP connection #2 (proxy→backend) rather than mixing in downstream TLS retransmits.

**Do not immediately mitigate** by raising HTTP timeouts or endlessly expanding buffers; larger queues add latency. Review traffic pacing, QoS, batch scheduling, capacity, and fairness through change control.

## 45. Scenario C — One Core Saturated by Softirq While Node CPU Averages 20%

**Context:** An 8-core node reports 20% total CPU usage. One core spends nearly 100% in **`NET_RX` softirq**; packets/s pile onto one RX queue, and softnet drop/`time_squeeze` deltas rise. Clients see bad TCP RTT and tail latency under many small packets.

**Candidate mechanism:** per-core network processing capacity, RSS/IRQ queue distribution, or CPU scheduling bottleneck. **Never claim “CPU is not bottlenecked”** from a 20% average.

**Corroboration:** `mpstat -P ALL`, `/proc/softirqs`, verified `softnet_stat` field mapping, `ethtool` per-RX-queue counters, NIC PPS, and TCP retrans/ACK timelines. Check container CPU throttling and core affinity before blaming the NIC directly.

**Post-proof remediation:** evaluate RSS/RPS/IRQ affinity, network-optimized instances, or PPS reduction; never change IRQ distribution without an owner, as it can break pinning/NUMA policies.

## 46. Scenario D — CNI Drops Inside Cluster While Host NIC Shows Zero Errors

**Context:** Only cross-node Pod→Pod traffic times out. Host `ens5` **`rx_dropped` stays zero**, yet CNI dataplane/flow logs record drops at egress policy or overlay encapsulation. Same-node requests succeed.

**Candidate mechanism:** NetworkPolicy, CNI routing/overlay, MTU, or eBPF policy/drop—**not necessarily a physical NIC fault**.

**Corroboration:** source Pod/node, destination PodIP/node, NetworkPolicy identity, CNI drop reason/time, routing/encapsulation, and captures at Pod `veth`/host NIC. If CNI drop reports lack exact 5-tuples/timestamps, do not attribute every timeout to that policy.

**Never delete NetworkPolicies or disable CNI** to “see if the error stops”; policy may be blocking unauthorized traffic. Identify exact scope/rules and request minimal approved changes.

## 47. Scenario E — Backend Stops Reading Socket, Advertising TCP ZeroWindow

**Context:** Proxy upstream socket is ESTAB; proxy→backend TCP connection shows **ZeroWindow** from the backend and proxy upstream timeouts; NIC shows zero drops and baseline TCP RTT is steady. Java backend event-loop lag climbs; a worker is blocked on filesystem I/O.

**Candidate mechanism:** the receiving application fails to read fast enough, closing the TCP **receive window**; the bottleneck originates in backend scheduling/I/O and surfaces as TCP backpressure. This is not evidence of network TCP congestion.

**Corroboration:** advertised TCP `rwnd`/ZeroWindow from the specific backend, backend `Recv-Q`, event-loop/thread/I/O metrics, proxy upstream write latency, and app traces. Check the **direction** of ZeroWindow: whichever peer advertises window 0 is the side unable to accept more data.

**Remediation:** fix blocking I/O, worker scheduling, or consumer throughput—do not buy more NIC bandwidth or bypass TCP flow control.

## 48. Scenario F — Accept Queue Overflow Causes Connect Failures

**Context:** Backend listens on port 8080, yet during connect-rate spikes **`ss -lnt`** shows `Recv-Q` near `Send-Q`, **`TcpExtListenOverflows`/`ListenDrops`** rise, and proxy `upstream_cx_connect_fail` rises; backend handler latency for admitted requests stays low.

**Candidate mechanism:** the accept queue is not drained fast enough; some clients time out or get resets before entering the handler. Causes include app accept loops, CPU scheduling, backlog sizing, or connection churn.

**Corroboration:** Linux listen socket stats for that exact port, app accept rate, connect-rate/TLS handshakes, proxy connection pooling, and OS counters. **Do not attribute `ListenDrops` unconditionally** when a host runs multiple services; map to the exact socket and time.

**Never raise `somaxconn` alone** when the app cannot accept/serve faster; it merely enlarges the queue and stretches wait times.

## 49. Scenario G — SYN Retransmissions From Return Path, Not Backend Handler

**Context:** Proxy on node A opens TCP to backend B:8080; B's capture sees SYN and emits SYN-ACK. Proxy A never sees SYN-ACK and keeps retransmitting SYN; backend CPU and service logs show zero HTTP requests.

**Candidate mechanism:** **return path** or policy/NAT state between B→A, not handler code. If B's capture proves SYN-ACK left the NIC while A never received it, the suspect zone lies **between the two capture points**.

**Corroboration:** post-NAT source/destination IPs, bidirectional route tables, security groups/NACLs/CNI policies, and captures with verified interfaces and timestamps. A **SYN-ACK seen on the backend** does not prove the underlay transmitted it; check offloads/filters/capture drops.

**Never add HTTP retries to fix TCP return-path faults**; retries can amplify internal SYN floods.

## 50. Scenario H — Proxy Pending Hits Limit While Backend Sits Idle

**Context:** Proxy route picks the right cluster with plenty of healthy endpoints. **Pending active** rises, **pending overflow/`UO`** appears, and active connections hit the configured cap. Backend requests/s is below proven capacity, worker/DB pools are idle, and handler p95 is 20 ms.

**Hypothesis:** configured upstream concurrency/connection pool cap is the choke point, or a route/cluster limit differs; backend capacity is not necessarily inadequate.

**Corroboration:** effective cluster circuit-breaker limits, active/pending connection/stream counts, endpoint selection, backend admitted/in-flight/completions, and proxy queue wait. Check `max concurrent streams` for HTTP/2.

**Never fix by setting pools to unlimited**; test small adjustments with guardrails/canary and confirm backend latency stays stable as concurrency rises.

## 51. Scenario I — DB Pool Bottleneck Makes Proxy the Victim

**Context:** Java backend receives requests and traces show **2.2 s** DB connection wait with 8 ms query execution; DB pool active is 20/20 and pending climbs from 0 to 180. Proxy upstream timeout is 3 s, and `upstream_rq_pending` rises shortly after.

**Candidate mechanism:** **DB connection acquisition/transaction holding time** slows the backend, holding upstream requests open, filling the proxy pool, and causing secondary pending growth.

**Key evidence:** timeline showing **DB pending rising before proxy pending**, DB acquire wait traces, active transactions, backend in-flight requests, `upstream_host`, and absence of NIC drops/TCP RTT spikes. If metrics have different scrape windows, normalize timestamps first.

**Do not raise proxy timeouts or backend thread pools first** before checking connection leaks, transaction length, DB locks/limits, and capacity; doing so builds deeper queues and retry storms.

## 52. Scenario J — Java GC Pauses Cause Periodic Proxy Timeouts

**Context:** Every 20–30 seconds, a backend JVM hits an **800 ms GC stop-the-world pause**; client p99 spikes periodically, proxy upstream response times spike, and some requests return 504. NIC drops and TCP retrans rates do not correlate with the spikes.

**Candidate mechanism:** the backend temporarily halts app processing during pauses, backing up queues/socket reads. Some timeouts exceed the pause length due to requests queued before/after.

**Corroboration:** controlled Java GC pauses/JFR/safepoint logs, backend thread/queue timings, per-backend proxy upstream durations, and exact timestamps; compare against non-pausing replicas. If proxy logs have clock skew, rely on trace span durations.

**Never raise heap size, swap collectors, or mass-restart JVMs** before inspecting allocation behavior, memory limits, GC tuning owners, and blast radius.

## 53. Scenario K — Too Many HTTP/2 Streams on Too Few TCP Connections

**Context:** Proxy holds 2 upstream TCP connections to a gRPC backend; dashboard “2 active connections” looks idle. In reality, **1,000 active streams** hit per-connection `max concurrent streams` and per-stream flow-control limits; pending queues and gRPC deadlines climb.

**Candidate mechanism:** L7 stream concurrency or flow control, which cannot be ruled out by low TCP socket counts.

**Corroboration:** active/pending HTTP/2 requests/streams, effective `max concurrent streams`, per-stream/window metrics if exported, gRPC deadlines, active application RPCs, and backend CPU/threads/event loops. Even when per-connection TCP `cwnd`/`rwnd` look normal, **HTTP/2-level** flow-control constraints can still choke throughput.

**Do not raise TCP listen backlogs to cure stream limits**; tune HTTP/2 concurrency/pools or workload fan-out only once proven and backed by capacity.

## 54. Scenario L — Retry Storm Increases NIC TX, Yet NIC Is Not Root Cause

**Context:** Slow backend DB makes 15% of upstream attempts time out; proxy retries twice. **Proxy NIC TX packets/s** rises alongside 5xx and p99; looking at the NIC chart first might suggest “the network is flooding packets.”

**Mechanism:** higher packet rates can be a **consequence of retry amplification**, not the initial cause of timeouts.

**Corroboration:** client logical operations/s steady, proxy retry attempts/s rising, backend accepted attempts/s rising, and DB wait rising **before** the NIC traffic spike. Distinguish retry-initiated connections from TCP retransmissions: an **HTTP retry** is a new logical request attempt, whereas a **TCP retransmission** resends a segment on the same connection.

**Never raise retry counts** to mask failures; cap retry budgets/backoff, enforce idempotency, and fix the dependency.

## 55. Scenario M — Sticky Load Balancing Overloads 2 of 20 Backends

**Context:** Out of 20 backend Pods, cluster average CPU is only 18%, yet proxy `upstream_host` shows 80% of requests hitting two Pods. Those two Pods have deep worker queues and 5 s p99, while 18 Pods sit idle.

**Candidate mechanism:** session affinity, long-lived HTTP/2 connections, traffic weights, subset/locality policies, or unbalanced endpoint health/discovery. Do not automatically call it a load balancer “bug” if user/session affinity is required.

**Corroboration:** per-Pod request rates, selected `upstream_host`, LB hashing/affinity, EDS/EndpointSlices, version labels, active streams, backend in-flight, and affected Pods. If one tenant/cohort is pinned, service-wide histograms may mask that tenant's outage.

**Remediation:** adjust workloads/affinity or scaling/weights with the owner after checking session state requirements; never strip sticky policies arbitrarily.

## 56. Scenario N — TLS Connection Churn Saturates CPU Before the Handler

**Context:** A proxy or backend creates **one TCP/TLS connection per HTTP request** without reuse. Client operations/s grows from 300 to 1,500; NIC bandwidth is nowhere near full, yet TLS handshakes/s, server crypto CPU, new connections/s, and accept queues surge. Backend handler service time stays 12 ms.

**Candidate mechanism:** **TLS/connection setup overhead** and churn cap capacity, not network payload congestion.

**Corroboration:** client connection reuse/keep-alive, proxy `upstream_cx_total` vs `requests_total`, TLS handshake time, per-core CPU, accept queues, session resumption, and cipher config. Note **new upstream connections/s** can differ from **new client connections/s** due to proxy pooling.

**Never disable TLS/mTLS** to “save CPU” in production; fix pooling/reuse, TLS termination capacity, and approved protocol behavior.

## 57. Scenario O — Errors Occur Only on the IPv6 Route

**Context:** Dual-stack clients pick AAAA; IPv6 TCP RTT/retrans/timeouts climb on one path while equivalent IPv4 requests stay healthy. A proxy dashboard aggregating both families shows only mild p99 elevation; overall NIC looks normal.

**Candidate mechanism:** IPv6 routing, MTU/ICMPv6 Packet Too Big, ACLs, peering, or distinct IPv6 backends. Do not assume IPv6 itself is broken if CDN/backend/proxy configs differ; keep FQDN/SNI consistent and verify IP selection.

**Corroboration:** actual remote address family, per-family routes/flows, TCP handshake/PMTU, NIC/interface, cloud ACLs, and app request IDs. If only the IPv6 TLS cert differs, shift to SNI/cert checks after TCP.

**Never disable IPv6 or delete AAAA records** merely because aggregated charts hide the issue; verify by family with the policy owner.

## 58. Scenario P — Slow Client Downloads Inflate Proxy `$request_time`

**Context:** NGINX logs **`$request_time=8 s`** and **`$upstream_response_time=0.09 s`**; the upstream backend delivered a small response in 90 ms. Mobile clients on slow links or closing sockets late cause the proxy to drain downstream responses slowly.

**Candidate mechanism:** downstream transfer/client backpressure or proxy buffering, not an 8 s backend handler.

**Corroboration:** bytes sent/body size, downstream TCP RTT/`rwnd`/retrans, client network cohort, upstream timing definitions, and proxy buffering/streaming mode. For large request uploads, upstream timers may start only after reading the body; confirm HTTP method and request body size.

**Never optimize DB queries** when the backend already responds in 90 ms and the rest is client transfer; equally, do not blame the ISP for slow downstream if the client application is simply reading its socket slowly.

## 59. Scenario Q — 503 No Healthy Upstream While NIC and TCP Are Healthy

**Context:** Ingress proxy returns HTTP 503 **No Healthy Upstream**; the Service's EndpointSlice lists addresses with `ready=false`, or the selected route subset has zero endpoints. NIC drops=0, TCP retrans is low, and backend CPU is low.

**Direct candidate mechanism:** the proxy has no **eligible upstream** to send requests to; not proven network congestion.

**Corroboration:** proxy `response_code_details`/`UH`/route, effective cluster endpoints, EndpointSlice readiness/serving state, subset labels, outlier ejection, config sync, and rollout timeline. Empty backend app logs are expected because **requests were never sent to the backend**.

**Never add network bandwidth or open firewalls**; fix readiness/discovery/routing with the appropriate owner. If the proxy did pick an endpoint and failed to connect, follow that separate branch.

## 60. Scenario R — Large Responses Throttled by Backend Disk/Streaming, Not Link Speed

**Context:** A 100 MiB API download takes 20 s; client TCP RTT is low and NIC TX sits at only 60 Mbit/s on a 1 Gbit/s link. The backend reads chunks from network storage and suffers **I/O wait/blocked reads**; between chunks, TCP has nothing new to send.

**Candidate mechanism:** **application producer/disk throughput** caps speed, not link bandwidth. To conclude link bandwidth is not the bottleneck for a TCP flow, check `cwnd`/`rwnd`/pacing and bytes in flight; starved send buffers also leave the wire idle.

**Corroboration:** backend file-read spans/durations, storage IOPS/throughput/latency, app write pacing, TCP `Send-Q` and wire rate, proxy buffering, and client receive speed. If the backend has data queued yet receiver `rwnd=0` or retrans is high, examine flow control/network rather than blaming storage.

**Never raise NIC link quotas** when the producer cannot supply bytes fast enough; fix storage/caching/prefetching/streaming per application design and test under large transfers, not just `/health`.

## 61. Synthesis Matrix: Which Signals Point to Which Investigation Layer?

| Co-Occurring Window Observations | NIC/TCP | Proxy | Backend | Suspect Direction |
| --- | --- | --- | --- | --- |
| RX drops + softnet pressure + retrans | NIC/kernel signs present | Connect/read timeouts may rise | Fast handler on admitted requests | Receive processing/L2/CNI or path |
| Qdisc TX drops + RTT rises in bursts | Egress queue pressure | Upstream timeouts | May be normal | Microburst/shaping/egress |
| Healthy NIC, TCP ZeroWindow from backend | Backend receiver not reading | Upstream write stalls | Event loop/worker busy | App receive/backpressure |
| SYN backlog/accept queue overflow | Listen drops/connect retries | Upstream connect fail | Missing some requests | Kernel accept/app scheduling |
| TCP established, proxy pending rises | Normal RTT | Pool/streams cap | Idle | Proxy limit/route/discovery |
| TCP established, proxy pending rises | Normal RTT | Pending is secondary effect | DB pending rises first | Backend/dependency bottleneck |
| NIC traffic rises after retries | Retrans may stay flat | Retry attempts rise | Initial overload | Retry amplification |
| TCP/TLS OK, 503 local reply | Network to proxy healthy | No healthy upstream/NR | Backend receives nothing | Discovery/health/routing |
| TCP/TLS OK, slow response | Network not necessarily congested | Slow upstream response | GC/DB/I/O wait | Backend critical path |
| Fast upstream, slow downstream | Check downstream rwnd/retrans | Large `request_time`, small `upstream_time` | Healthy handler | Client/network transfer/backpressure |

**This is a map for selecting the next measurement**, not a rigid law of causality. One incident can involve **multiple bottlenecks**: slow DB pool triggers retries, raising NIC packet rates until qdisc begins dropping. In such cases, identify both the **initiating mechanism** and the **amplifying mechanism** rather than picking a single chart.

### Per-Node and Per-TCP-Hop Evidence Template

~~~text
Incident window: UTC 10:00-10:05; baseline 09:00-09:05
Client cohort / route / method:
Logical request IDs / trace IDs:
Client -> Proxy TCP 5-tuple, handshake, RTT/retrans:
Proxy -> Backend TCP 5-tuple, RTT/retrans:
NIC RX/TX Mbps and PPS at proxy node:
NIC/qdisc errors/drops delta:
Per-core softirq, cgroup CPU throttling:
Proxy upstream cluster, selected endpoint, retries:
Proxy pending/active/overflow, connect/TTFB/duration:
Backend accepted/completed/s, handler p95/p99:
Backend worker queue, DB pool wait, GC/IO spans:
Returned HTTP/gRPC outcome and client deadline:
Change events, clock skew, sampling/metric gaps:
~~~

## 62. Decision Tree From User Latency to Bottleneck Location

~~~mermaid
flowchart TD
    A["Client p99/errors rise"] --> B["Select right cohort, time, outcome"]
    B --> C{"DNS/TCP/TLS connect succeeded?"}
    C -->|No| D["Routes/ACL/SYN-ACK, NIC/TCP and TLS leg"]
    C -->|Yes| E{"Request reached proxy? Response origin?"}
    E -->|No or missing log| F["Client→proxy path and logging gaps"]
    E -->|Local reply| G["Proxy route/policy/endpoints/limits"]
    E -->|Upstream attempt| H{"Proxy upstream queue/connect errors?"}
    H -->|Yes| I["Pending/overflow, pool, TCP connect, endpoint health"]
    H -->|No| J{"Backend received request and ran slowly?"}
    J -->|Yes| K["Worker/DB/GC/IO/dependency critical path"]
    J -->|No| L["Downstream transfer/flow control/proxy timing"]
    D --> M["Correlate NIC drops/PPS, TCP RTT/retrans, captures"]
    F --> M
    G --> N["Correlate timestamps, trace ID, attempts, backend IP"]
    I --> N
    K --> N
    L --> N
    M --> O["Identify bottleneck and amplifying cause"]
    N --> O
    O --> P["Approved mitigation, rollback, and verification"]
~~~

A request may be **absent from proxy access logs** because logging was disabled/sampled; a counter may be absent because an exporter was disabled. **Absence of telemetry does not automatically prove absence of traffic.** When a branch lacks evidence, prioritize **verifying the observation point and data quality** before concluding.

## 63. 22-Step Workflow to Correlate NIC, TCP, Proxy, and Backend

1. **Define user symptom**: route, protocol, request type, client region, response/error codes, and timeouts.
2. **Pick failing cohort and healthy control**: same version, source/zone, size, method, and load if possible.
3. **Normalize UTC and intervals**: log start/end, scrape intervals, clock skew, missing samples, exporter resets.
4. **Lock denominators**: business operations/s, proxy attempts/s, backend requests/s, success/fail/timeout populations.
5. **Map real topology**: DNS, LB/proxy, sidecars, CNI, backend host/Pod, and dependencies.
6. **Correlate request ID/trace ID** and proxy `upstream_host`/cluster with backend instance.
7. **Correlate TCP 5-tuples per hop**: client→proxy, proxy→backend, backend→dependency; note NAT.
8. **Read NIC RX/TX bytes/s and PPS** on the right interfaces against meaningful quotas/link speeds.
9. **Read NIC error/drop deltas**, driver-specific counters, and qdisc backlog/drops/overlimits.
10. **Read host per-core softirq/IRQ**, CPU throttling, and interface/veth/CNI stats if suspecting receive processing.
11. **Read TCP states and RTT/`rttvar`/`cwnd`/`rwnd`**, `send-q`/`recv-q`, retrans, and listen queues.
12. **Read SYN/SYN-ACK/ACK and captures** on both sides of the suspect hop for connect/packet faults.
13. **Read proxy response origin**: local reply, forwarded upstream status, connect/TLS failures.
14. **Read proxy pool/streams**: active/pending/overflow, upstream connect rate, timeouts, retries.
15. **Read proxy timing definitions**: request total, upstream connect, header, response, queue, and downstream transfer.
16. **Read backend admission**: requests received/completed/in-flight, worker/event-loop queues, rejections.
17. **Read backend dependencies**: DB pool wait/queries, GC/safepoints, locks, disk I/O, external APIs.
18. **Compare p95/p99 histograms with matching labels/denominators** and error/timeout rates; never average p99s.
19. **Check trends/causal ordering** across metric spikes, deploy/config changes, retries, and backlogs.
20. **Falsify alternative hypotheses**: e.g., stable RTT paired with high backend DB wait refutes network loss as primary cause.
21. **Propose minimal mitigation** with owner/approval/rollback; never inject heavy synthetic traffic or bypass security.
22. **Verify on the client cohort**: throughput, latency/error SLOs, and counters return to baseline without shifting the bottleneck elsewhere.

**Pick a few high-signal measurements first:** one slow request trace, its matching proxy upstream host, TCP socket stats, and backend queues usually beat turning on cluster-wide packet captures. Expand only when data falsifies your hypotheses.

## 64. Misconceptions That Lead to False Conclusions

| Hasty Claim | Accurate Understanding |
| --- | --- |
| “NIC is at 30%, so there cannot be a network bottleneck.” | PPS, microbursts, queues, per-core softirq, or cloud quotas can saturate |
| “`rx_dropped` rose, so the Internet is losing packets.” | Counter belongs to the observation point/driver, not path location |
| “`rx_errors=0`, so CNI/NetworkPolicy is not dropping.” | Kernel/eBPF/overlays drop at different hooks |
| “Counting packet drops gives failed request count.” | Retrans, ACK loss, batching, retries, and populations differ |
| “A counter of 10 million retrans means an active outage.” | Must measure **current rate**, accounting for uptime/resets and traffic |
| “Prometheus `rate[5m]` captures every 10 ms microburst.” | Smoothing/long windows hide bursts |
| “Just compare dashboard timestamps across all sources.” | Event vs ingest time, UTC/clock skew, scrape lag |
| “100% on one core shows 100% node CPU.” | Multi-core averaging hides hotspots |
| “`ss` ESTAB means the backend read the HTTP request.” | Could wait in accept/worker/recv queues and TLS |
| “8 ms TCP RTT means HTTP must take under 8 ms.” | Queues, backend work, proxies, handshakes, retries add up |
| “Small `cwnd` definitely means physical packet loss.” | Congestion control, pacing, receiver/app window, and RTT affect it |
| “ZeroWindow is an ISP fault.” | Receiver may not be reading its socket; inspect app |
| “Lots of `TIME_WAIT` means a socket leak.” | Often normal connection churn; measure attempts/port pressure |
| “Wireshark flags retransmission, so we know which hop dropped.” | Heuristic and capture offloads; need two-sided evidence |
| “Low proxy `upstream_cx_active` means backend is idle.” | HTTP/2 multiplexes many streams on few TCP sockets |
| “Rising proxy pending means proxy limit is root cause.” | Backend DB/GC may be holding upstream open |
| “Proxy 503 proves backend returned 503.” | Proxy can generate local 503 no healthy upstream |
| “An HTTP retry is a TCP retransmission.” | Retry is a logical attempt; TCP retrans is a segment resend |
| “High client success rate means upstream has zero errors.” | Proxy retries can mask failed attempts |
| “40% backend CPU means it isn't overloaded.” | Worker queues, DB pools, GC, per-core hotspots |
| “5 ms DB query means DB is unrelated.” | DB connection acquire wait can be 2.5 s |
| “Good backend handler p99 means good user p99.” | Unadmitted or timed-out requests drop out of the histogram |
| “Total p99 = proxy p99 + backend p99.” | Quantiles do not add linearly |
| “Averaging replica p99s gives service p99.” | Must aggregate histograms/raw observations with matching labels |
| “A sampled slow trace represents the whole service.” | Sampling bias; need metric counts and cohorts |
| “Missing proxy log means traffic never arrived.” | Logging disabled, sampled, wrong replica/cluster |
| “A single host packet capture is absolute truth.” | Capture drops, offloads, namespaces, clock skew |
| “Raising pool/concurrency always shrinks queues.” | Can shift congestion to DB/backend and worsen tail |
| “Adding retries makes the system healthier.” | Retry storms, duplicate side effects, amplification |
| “Raising timeouts fixes network delays.” | Only alters failure budgets and can mask queues |
| “One `curl /health` 200 is enough verification.” | Must verify exact route/cohort/error rate/load |

## 65. Investigation Report Template Spanning NIC/TCP/Proxy/Backend

~~~text
Incident ID, UTC window, timezone, clock/NTP status:
User-visible symptom, route, client cohort, region, version:
Error budget / p95/p99 / timeout rate and request counts:
Baseline window with comparable traffic mix:
Original DNS A/AAAA, network route, proxy/LB/mesh topology:
Logical request/trace ID(s) and sampling strategy:
Client operations/s, success/4xx/5xx/timeouts/cancelled:
Proxy downstream request rate, connection count, TLS handshakes:
Proxy upstream attempts/s and retry ratio:
Proxy local replies: code/details/flags, upstream_host:
Proxy pending/active/overflow, connect/timing histograms:
Backend service/version/Pod/node/zone; EndpointSlice/health:
Backend accepted/completed/inflight/queue/worker metrics:
Backend GC/per-core CPU/cgroup throttle/event loop:
Backend DB pool wait/active/pending/timeout and query spans:
Dependency IO/network/CPU/lock latency:
TCP connection #1 (client→proxy) 5-tuple, RTT/retrans/windows:
TCP connection #2 (proxy→backend) 5-tuple, RTT/retrans/windows:
Relevant NIC interfaces, speeds, and virtualization layers:
RX/TX bytes/s, packets/s, and bursts by interface:
NIC errors/drops, driver RX ring, qdisc, softnet deltas:
Capture point/interface/filter, clock, snaplen, drops, offloads:
SYN/ACK/RST/retrans/ZeroWindow and direction per TCP hop:
Route/NAT/ACL/CNI/SG evidence at suspected boundary:
Histogram bucket/quantile definitions and request population:
Client operations vs proxy attempts vs backend requests:
Change events (deploy, config, cert, scaling, LB, pool):
Evidence supporting bottleneck and falsifying alternatives:
Immediate mechanism vs root cause vs amplification:
Observation gaps/clock skew/sampling limits:
Owner, minimal mitigation, approval, rollback, blast radius:
Post-change new/old client cohorts and backend endpoints:
Outcome, p99/error rate, counters, security, and SLO:
~~~

### Conclusion With Insufficient Evidence

> “Client p99 rose alongside upstream timeouts. Proxy node NIC usage averaged 35%, no packet captures yet; backend CPU averaged 42%. This data is **insufficient to isolate NIC, TCP, proxy queue, or backend dependency**. Correlate `upstream_host` by request ID, proxy pending/attempts, and backend queue/DB spans in the same UTC window; add NIC PPS/qdisc/per-core softirq if retrans/drops appear.”

### Conclusion Pinpointing Backend DB Pool as Choke Point

> “In the `/checkout` cohort on backend-v2, DB connection pending began climbing at 10:00:20, with p99 connection acquire wait at 2.3 s; proxy upstream requests stayed open and pending rose starting 10:00:22. NIC RX/TX drop deltas were 0 on observed interfaces, proxy→backend TCP RTT held steady at 7–10 ms, and backend handler spans showed 85% of latency waiting on the DB pool. **The direct mechanism is backend DB connection pool wait**, while proxy pending/timeouts are secondary effects. Root cause of long DB connection holds still requires transaction lifecycle investigation before deciding to resize the pool.”

### Conclusion Identifying Network Queueing With Strong Evidence

> “During the 10-second incident, qdisc TX dropped on the proxy node rose, NIC PPS showed a burst, and TCP retrans on the exact proxy→backend upstream socket spiked right before proxy connect/response timeouts. Backend queue/GC/DB wait did not increase on admitted requests. **Evidence points toward egress queueing/drops on the proxy node**, though driver/cloud shaping counters and captures past qdisc are needed to locate the exact cap—do not blame switches/ISPs for packet loss from current numbers alone.”

## 66. Targeted, Bounded, and Verified Remediation

| Evidenced Mechanism | Potential Owner-Led Intervention | Risk If Done Recklessly |
| --- | --- | --- |
| NIC RX ring/softirq processing | Controlled tuning of RSS/RPS/IRQ, rings, or node sizing | CPU/NUMA imbalance, NIC outage |
| TX qdisc microburst | Pacing, shaping/QoS, scheduling, capacity | Longer queues, impacting other tenants |
| CNI/eBPF policy drop | Fix specific policy/endpoint routing/MTU | Bypassing segmentation, cluster impact |
| TCP retrans on return path | Fix route/NAT/ACL only after verification | Opening firewalls or breaking state |
| Listen/accept queue pressure | Optimize accept loop/pool, scale right layer, justified backlog | Shifting queues and increasing wait |
| Backend receiver ZeroWindow | Fix blocking read/event loop/consumer throughput | Kernel tuning will not fix app code |
| Proxy connection pool too small | Adjust pool/limits with canary and load envelope | Flooding backend with excess load |
| DB connection wait | Fix connection holds/queries/evidenced pool sizing | Too many DB sessions, contention |
| GC pauses | Reduce allocations/fix heap behavior, profile-guided tuning | OOM or triggering other pauses |
| Retry storm | Retry budgets/backoff/idempotency, fix upstream | Duplicate writes or amplified overload |
| Endpoint skew/health | Fix readiness/weights/affinity per service contract | Broken sessions, new hotspots |
| Slow downstream clients | Streaming/buffering/rate policy per design | Unfairness or dropping large transfers |
| TLS handshake churn | Connection reuse, HTTP/2, crypto capacity | Higher idle sockets/memory, protocol shifts |
| Slow disk/remote dependency | I/O/cache/query/worker optimization | Shifting bottleneck to another dependency |

### Things Never to Do Just to Test a Guess

**Never** open `Any/Any` firewalls, disable NetworkPolicies, flush qdisc/conntrack, set infinite retries, disable mTLS, reboot proxies/backends cluster-wide, scale 10× without knowing pool/DB capacity, tweak IRQ affinity/disable RSS, enable full-payload access logging, or run heavy `iperf3`/synthetic stress on production without approval. Such changes can **shift the bottleneck, erase evidence, trigger overload, or open security holes**.

### Post-Remediation Verification

1. **Previously failing client cohort** returns to SLO error/timeout rates and p95/p99 under the same denominator.
2. **Proxy attempts/retries** do not spike to mask client errors or generate background load.
3. **Backend active/pending/completed** stabilize, with queue wait and dependency latency down.
4. **NIC drops/qdisc/softirq and TCP retrans/RTT/windows** improve over the same window if that was the diagnosed mechanism.
5. **Neighboring cohorts** do not slow down or get rejected more due to pool/weight/priority changes.
6. **CPU/GC/DB pools** do not enter new saturation.
7. Maintain **security policy, data redaction, and logging rates** post-test.
8. Improvements hold under traffic growth, rollouts/failovers, and varying payload sizes.
9. Have **rollback** and an owner monitoring in case p99 or 5xx recurs.

## 67. Self-Practice Exercises and Suggested Answers

### Exercise 1 — Counter Increasing Over Time

NIC `rx_dropped` rises from 100 to 280 in 60 seconds. Compute the rate delta; is this enough to conclude 180 HTTP requests failed?

**Suggested answer:** delta **180 packets**, rate **3 packets/s**. No: drops have specific semantics, one HTTP request spans multiple packets, and TCP can retransmit; correlate flows/outcomes.

### Exercise 2 — Converting Mbps to MB/s

A NIC transmits 320 MB/s; roughly how many Gbit/s of payload is that by simple calculation?

**Suggested answer:** **320 × 8 = 2,560 Mbit/s ≈ 2.56 Gbit/s**; link-level wire overhead and counter definitions may differ.

### Exercise 3 — High PPS When Mbps Is Low

A host sees 200 Mbit/s yet 500,000 packets/s and one core saturated with softirq. Can we say the NIC is healthy because bandwidth has plenty of headroom?

**Suggested answer:** No. **PPS/softirq CPU/RX queue capacity** can be the limit; inspect per-queue stats, softnet deltas, and TCP outcomes.

### Exercise 4 — One-Minute Average Hiding a Burst

For 5 ms, NIC TX hits the shaping limit and qdisc drops climb, yet 1-minute average utilization is only 20%. Which metrics clarify this?

**Suggested answer:** **Sub-second queue/packet rates**, qdisc drops/backlog, driver counters, and TCP RTT/retrans in the exact same time window.

### Exercise 5 — Bytes on Pod veth and Host NIC

Kubernetes Pod `eth0` records 500 MiB RX, and host `ens5` also records related traffic. Can you add the two counters to get 1 GiB of application network traffic?

**Suggested answer:** No. They can be the **same packets crossing two observation points**, plus encapsulation/NAT and other Pods' traffic must be separated.

### Exercise 6 — TCP ESTAB

`ss` shows proxy↔backend TCP ESTAB, yet the backend still times out on HTTP. Can you conclude the application is processing fine?

**Suggested answer:** No. A completed TCP handshake does not prove the backend **accepted/read/handled** the request; check queues, app/proxy logs, TLS/HTTP, and responses.

### Exercise 7 — RTT vs. HTTP Latency

Proxy→backend TCP RTT is 7 ms; total HTTP request is 1,800 ms, with proxy pending 1,400 ms. Which layer does this strongly point to?

**Suggested answer:** **Proxy pending/connection pool/upstream capacity** or secondary effect of the backend holding connections; compare active/pending limits and backend queues.

### Exercise 8 — Retransmissions From Uptime Counter

Cumulative `TcpRetransSegs` is 3 million after 90 days. Is that enough to blame packet loss for an incident at 10:02?

**Suggested answer:** No. Use **windowed delta/rate**, select the right host/socket, and cross-check retrans/ACK/path.

### Exercise 9 — TCP ZeroWindow

Backend advertises ZeroWindow when the Java event loop is blocked; proxy upstream sends stall. Should you buy more WAN bandwidth?

**Suggested answer:** Not yet. **Receiver not reading** triggers flow control; inspect backend event loops, `Recv-Q`, and thread scheduling.

### Exercise 10 — Listen Queue

`ss -lnt` on port 8080 shows `Recv-Q` near `Send-Q`; `ListenOverflows` and proxy `connect_fail` rise. What should you measure before raising the backlog?

**Suggested answer:** App **accept rate/latency**, per-port listen metrics, SYN rate/connection reuse, CPU scheduling, and actual queue pressure.

### Exercise 11 — TCP Retrans vs. HTTP Retries

Proxy reports 500 HTTP retry attempts/s while kernel TCP retrans rises by 20 segments/s. Are these two numbers the same concept?

**Suggested answer:** No. An **HTTP retry** is a new logical attempt; a **TCP retransmission** is resending a segment on one TCP connection.

### Exercise 12 — HTTP/2 Connection Pool

Envoy has only two upstream TCP connections yet 900 active HTTP/2 streams and 700 pending requests. Can you conclude the proxy pool is idle?

**Suggested answer:** No. TCP connections ≠ HTTP streams; check effective max streams, pending limits, backend concurrency, and HTTP/2 flow control.

### Exercise 13 — Proxy Pending vs. Backend DB Pending

DB pool pending rises 2 seconds before proxy pending; backend handler spans wait 2.5 s on DB. NIC drops/retrans stay flat. Where does the primary cause likely sit?

**Suggested answer:** **Backend DB connection acquisition/transaction lifecycle** is a strong candidate. Proxy pending may be secondary; compare time windows and request IDs.

### Exercise 14 — Fast DB Query Does Not Mean Fast Backend

DB query execution p95=5 ms, yet DB pool acquire wait p99=2 s. Which times belong in the backend critical path?

**Suggested answer:** **Both connection acquire wait and query execution**, plus transaction/queue work. Measuring only query time misses the bottleneck.

### Exercise 15 — GC Pauses and HTTP p99

JVM GC pauses of 800 ms coincide with backend response stalls; proxy upstream timeouts spike while NIC counters stay normal. Can you assert the switch is overloaded?

**Suggested answer:** Not yet. **GC/safepoints/backpressure** are candidates requiring trace and backend-instance correlation; aggregate NIC stats alone cannot confirm or deny switches.

### Exercise 16 — Subtracting Percentiles

Client p99=900 ms, proxy p99=700 ms, backend p99=500 ms. Can you calculate network p99 = 900−700−500?

**Suggested answer:** No. **Percentiles do not add/subtract linearly**; requests, denominators, parallelism, and retries differ. Use critical paths of matching traces and histograms of the exact population.

### Exercise 17 — Little's Law Applied Properly

A steady-state service handles an average of 300 requests/s with a **mean sojourn time of 0.4 s**. Estimate average requests in the system.

**Suggested answer:** **L = 300 × 0.4 = 120 requests**. Never replace mean with p99, and do not apply verbatim while queues grow continuously or sampling is incomplete.

### Exercise 18 — Histogram p99 Across Replicas

Replica A receives 90% of traffic with p99=80 ms; replica B receives 10% with p99=3,000 ms. Can you average (80+3000)/2 for service-wide p99?

**Suggested answer:** No. Must **aggregate observations/histogram buckets** with matching definitions and sample counts; averaging quantiles never yields the combined quantile.

### Exercise 19 — Timeouts Excluded From Metrics

95 requests return 200 in 100 ms; 5 requests time out at 10 s and are omitted from the success latency histogram. Dashboard p99 remains 100 ms. Which metrics should be added?

**Suggested answer:** **Client operation outcomes and timeout rates/durations**, full-population histograms (if supported by instrumentation), and error budgets/SLOs. Never declare health from success-only p99.

### Exercise 20 — Retry Amplification

Clients send 2,000 logical requests/s; 25% of requests trigger one upstream retry. How many attempts/s will the backend receive assuming one retry per affected request?

**Suggested answer:** **2,000 + 0.25×2,000 = 2,500 attempts/s**. Excludes multi-retries/limits; check idempotency and backend caps.

### Exercise 21 — No Healthy Upstream

Proxy returns 503 `UH` when the selected route subset `v2` has zero healthy endpoints; backend NIC shows zero errors. What should you inspect?

**Suggested answer:** **Route/subset/EDS/EndpointSlice readiness, outlier ejection, and proxy config sync**—do not increase NIC bandwidth by guesswork.

### Exercise 22 — High `$request_time` With Fast Upstream

NGINX `$request_time=8 s`, `$upstream_response_time=0.1 s`. Can you conclude the backend spent 8 s processing?

**Suggested answer:** No. Inspect **client downstream transfer/uploads, proxy buffering, keepalive, response body size**, and field definitions; upstream answered quickly.

### Exercise 23 — Bottleneck From Sticky Sessions

A service has 20 Pods; two Pods receive 80% of requests and saturate workers while 18 Pods stay idle. Service average CPU is low. Investigation path?

**Suggested answer:** **LB session affinity, `upstream_host` distribution, long-lived HTTP/2 connections, subset/route weights, and EndpointSlice health**. Never drop sticky sessions if the app requires state.

### Exercise 24 — Error-Biased Trace Sampling

Tracing retains only error requests; 95% of traces show DB wait > 1 s. Can you say 95% of all service requests experience DB wait > 1 s?

**Suggested answer:** No. Trace collection is **biased toward errors**; measure the full population using metrics/histograms covering both successes and failures.

### Exercise 25 — Clock Skew

Client logs request completion at 10:00:05.100; backend logs request start at 10:00:05.300. Is that enough to conclude the backend started after the client finished?

**Suggested answer:** Not yet. **Clock skew, timezones, log emit delays, and start/end semantics** can invert ordering. Correlate trace durations, 5-tuples, and request IDs, and normalize UTC.

### Exercise 26 — Strange TCP Sequences in Packet Capture

A host PCAP shows packets larger than MTU and “bad” TCP checksums, yet end-to-end traffic succeeds. Can you conclude the NIC is corrupting packets?

**Suggested answer:** No. **TSO/GSO/GRO/checksum offload** create capture artifacts; verify at suitable capture points, counters, and peer ACK evidence.

### Exercise 27 — Non-Disruptive Testing

A production incident has 5% timeouts. An engineer wants to run a 50 Gbit/s `iperf3` test to the backend to “find max bandwidth.” Is that appropriate?

**Suggested answer:** No without approval/capacity envelopes. Start with **read-only counters, traces, socket stats, and a single authorized small request**, with clear abort thresholds if load testing is ever needed.

### Exercise 28 — Writing a Bounded Conclusion

Data: client p99 rises; NIC utilization 40%, no qdisc counters; proxy `upstream_rq_pending` rises; backend DB pool active near max without DB wait spans; TCP RTT unmeasured. Write the conclusion.

**Suggested answer:** “Observed **rising proxy pending** and **DB pool active near limit**, but have not yet verified where queueing starts or what initiated it. Collect **proxy pending wait, backend DB pool acquire wait/pending, request/trace correlation, TCP RTT/retrans, and NIC/qdisc drops** in the same window; 40% utilization cannot rule out microbursts/softirq. Propose no pool or network changes until evidenced.”

## 68. Key Takeaways

**Locating a bottleneck is not picking the chart with the tallest spike, but correlating observability data across the exact path, exact time, and exact denominator.** Start from client request outcomes, move through **NIC RX/TX/PPS/errors/drops/qdisc, TCP RTT/retrans/windows/listen queues, proxy downstream/upstream pending/attempts/retries, and backend worker/DB/GC/dependency spans**. One logical request can span multiple TCP connections and upstream attempts; link them via trace/request IDs, upstream hosts, and per-hop 5-tuples, never matching TCP sequences across proxies.

**Counters require rates/deltas and reset handling; histograms require matching populations/units/buckets—never average or subtract p99s.** Low RTT does not guarantee fast HTTP; low node CPU does not rule out per-core or DB pool saturation; 30% NIC utilization does not exclude PPS/microbursts; HTTP 503 does not default to the backend; healthy backend handlers do not guarantee requests reached them. **Missing evidence can stem from logging/sampling/clock/capture gaps** rather than absent traffic.

In every incident, establish **where the queue begins, which limit slows progress, whether retries or downstream flow control amplify failures, and what evidence falsifies alternative hypotheses**. Change only the targeted mechanism with an owner, approval, rollback, and verification on the **affected client cohort**, measuring error/timeout rates, latency, and security impact. Academic quality validation for the module continues in STEP 6; this lesson completes the technical material and diagnostic methodology.
