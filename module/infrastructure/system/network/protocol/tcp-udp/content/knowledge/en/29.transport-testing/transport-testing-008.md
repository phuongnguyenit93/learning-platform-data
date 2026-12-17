# Controlled Measurement and Avoiding Tool-Induced Pitfalls

A TCP/UDP test is meaningful only when you know exactly what quantity is being measured, where, under what conditions, and which segment of the path the tool observed. A high throughput figure does not automatically prove an application is fast; a line showing retransmissions does not automatically prove the network dropped packets; and a successful UDP send does not prove the receiver got the datagram.

Controlled measurement means defining a hypothesis, fixing critical variables, recording configuration, running long enough, and repeating runs to confirm stability. You must distinguish throughput, goodput, RTT, latency, jitter, loss, retransmissions, and resource limits at sender/receiver. You also need to understand how tools generate traffic and how capture placement, checksum offloading, segmentation offloading, or filters can make displayed output differ from actual packets on the wire.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, **Transport Testing** chapter. It guides you through designing reproducible TCP/UDP measurements, reading outputs from iperf3 and OS tools, and avoiding false conclusions caused by misconfiguration or observation artifacts.

## Objectives

After this lesson, you will be able to:

- Select the right metric to measure: throughput, goodput, latency, RTT, jitter, loss, or retransmissions.
- Set up TCP and UDP tests under comparable conditions.
- Use iperf3 to measure TCP throughput and UDP transmit rate, loss, and jitter.
- Control transmission direction, duration, stream count, datagram size, and target bitrate.
- Distinguish network limits from CPU, NIC, socket buffer, or application limits.
- Understand why ping, traceroute, packet captures, and application benchmarks can yield different results.
- Recognize the impact of TSO/GSO/GRO/LRO and checksum offloading on packet captures.
- Repeat measurements, save configurations, and report reproducible results.

## 1. Define the Question Before Measuring

Before running any tool, write down the exact question the test must answer. For example:

- How much useful data per second can a single TCP flow transfer?
- At what bitrate can UDP be received steadily before loss climbs?
- How much does RTT rise when the path is under load?
- Does the receiver have sufficient CPU and receive buffers for the packet rate?
- Does the difference between two interfaces stem from MTU, Wi-Fi, routing, or the application?
- Does a configuration change yield a reproducible improvement?

Do not bundle every question into a single measurement. Throughput, latency, and packet loss can shift differently. A test focused on one or two hypothesis-aligned metrics is far easier to interpret.

### Network Benchmarks vs. Application Benchmarks

Synthetic network benchmarks commonly use tools like iperf3 to generate TCP streams or UDP datagrams between two endpoints. They measure the capacity of the transmission path and network stack under a chosen configuration.

Application benchmarks measure the entire request path: framing, encryption, authentication, parsing, queueing, databases, and business logic. An application can be slow even when iperf3 shows high throughput, or iperf3 can report low numbers due to a constraint that never occurs in real workloads.

Use network benchmarks to isolate the transport layer; use representative application workloads to confirm end-user experience.

## 2. Metrics to Distinguish

### Throughput

Throughput is the amount of data transferred across a point in a given interval. In networking reports, common units are bit/s, kbit/s, Mbit/s, or Gbit/s.

Specify whether throughput is measured at the sender or receiver. Bytes the sender submits to a socket can exceed bytes received at the receiver if there is loss, retransmission, or accounting differences.

### Goodput

Goodput is the rate of useful application data, generally excluding protocol headers, retransmissions, and control traffic. Two measurements with identical throughput can have different goodput if overhead or retransmissions differ.

When evaluating applications, goodput usually aligns closest with "how much usable data arrives per second?"

### Latency and RTT

Latency is the time for a data event to travel from one point to another. One-way latency requires clocks at both ends to be synchronized accurately enough with matching timestamps.

RTT (Round-Trip Time) is the time for a probe to reach a peer and for the response to return. Ping typically measures ICMP RTT; that number is not equivalent to TCP/UDP request latency or application latency.

### Jitter

Jitter describes delay variation across packets or samples. In practice, tools use distinct definitions and formulas. When reporting, specify the tool and the exact jitter field being read.

Jitter matters for voice, video, gaming, and real-time telemetry, where unstable delay degrades experience even if average throughput is high.

### Packet Loss

Packet loss is the ratio of packets sent that were not observed at the chosen receive point. In UDP benchmarks, tools can embed sequence numbers and estimate lost datagrams from received packets.

If the receiver host is overloaded, packets may reach the NIC yet be dropped inside the kernel or receive queue. Thus, application-measured loss does not automatically prove a router or link dropped packets.

### TCP Retransmission

TCP retransmission is the resending of data when TCP does not receive expected acknowledgments or performs loss recovery. Retransmission count does not equal actual wire packet loss: reordering, ACK loss, capture drops, or analyzer heuristics can alter what is observed.

Correlate retransmissions with RTT, congestion window if available, interface counters, and two-sided captures.

### Summary Table

| Metric | Question Answered | Common Pitfalls |
|---|---|---|
| Throughput | How many bits/bytes per second cross the measurement point? | Confusing sender with receiver, bits with bytes |
| Goodput | How much useful data reaches the application? | Ignoring overhead or retries |
| RTT | How long does a probe round trip take? | Using ICMP RTT as a stand-in for app latency |
| One-way latency | How long does one direction take? | Clock skew between the two ends |
| Jitter | How much does latency fluctuate? | Failing to specify the tool's formula |
| UDP loss | How many datagrams were not received? | Confusing host drops with network drops |
| TCP retransmissions | How much data did TCP recover? | Treating every retransmission as wire loss |
| CPU/queue drops | Is the endpoint keeping up? | Blaming the network when the host is overloaded |

## 3. Designing a Fair Comparison

A comparative measurement must fix or record the following variables:

- Both endpoints and actual IP addresses.
- Interfaces, routes, VLANs, tunnels, and transmission path.
- IP version: IPv4 or IPv6.
- Protocol: TCP or UDP.
- Direction: client-to-server or reverse.
- Duration, warm-up duration, and repetition count.
- Parallel stream count.
- Payload/datagram size.
- UDP target bitrate.
- Tool versions and OS versions.
- CPU, NIC, socket buffer, and offload settings.
- Time of measurement, background load, and configuration changes.

### Varying One Variable at a Time

If you change stream count, payload size, MTU, and buffers simultaneously, you will not know which variable caused the difference.

The workflow should be:

1. Run a baseline with recorded settings.
2. Change exactly one variable.
3. Repeat with identical duration and direction.
4. Compare across multiple runs.
5. Restore baseline before testing the next variable.

### Repeating Runs and Reporting Variance

A single run can be skewed by CPU scheduling, background traffic, caches, thermal throttling, or random bursts. Execute multiple independent runs and report the median along with min/max or suitable percentiles.

For latency, p50/p95/p99 are usually far more informative than averages alone. For throughput, report individual runs and spread instead of cherry-picking the best run.

### Warm-up and Duration

Some systems need time to reach steady state: TCP congestion control ramps its window, caches warm up, CPU frequencies scale, or buffers fill.

Separate warm-up from the measurement window if the tool supports it. Too short a duration mostly measures bursts; too long a duration can disrupt other workloads. Pick duration according to the question and record it.

## 4. Using iperf3 to Measure TCP

iperf3 generates traffic between client and server to measure transport performance. It does not replace application benchmarks, but helps establish link/stack capacity under test conditions.

### Starting the Server

On the receiving machine:

~~~bash
iperf3 -s
~~~

By default iperf3 uses TCP control port 5201 unless configured otherwise. Check firewall rules and verify client reachability to the server.

### Measuring a Single TCP Stream

On the client:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -i 1
~~~

Parameters:

- `-c`: server address.
- `-t 30`: run for 30 seconds.
- `-i 1`: print reports at 1-second intervals.

`192.0.2.20` belongs to the documentation address range; substitute an authorized test server.

Output typically includes per-interval reports and sender/receiver totals. Use receiver reports to see how much data arrived at the receiver; inspect sender reports, retransmissions, and other stats to understand transmit behavior.

### Measuring the Reverse Direction

Use reverse mode:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -i 1 -R
~~~

Directions can yield different results due to asymmetric routes, NICs, Wi-Fi, shaping, firewalls, CPU, or single-endpoint limits. Measure both directions if the real service transfers data both ways.

### Measuring Multiple Parallel Streams

~~~bash
iperf3 -c 192.0.2.20 -t 30 -i 1 -P 4
~~~

`-P 4` opens four parallel streams. Multiple streams can utilize multiple queues/CPUs or bypass per-flow limits, yet higher aggregate throughput does not prove a single application connection will reach the same rate.

State stream count explicitly. Never compare a single TCP stream against four streams as if the configurations matched.

### Omitting the Initial Period

Some iperf3 versions support omitting the first few seconds from statistics:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -O 3
~~~

Check your tool's version and help output before relying on this option. If using warm-up omission, record the omitted duration.

## 5. Using iperf3 to Measure UDP

UDP tests differ from TCP tests: the sender sets a target bitrate and transmits datagrams; the receiver reports received throughput, loss, and jitter as measured by the tool.

### Running UDP at a Target Bitrate

~~~bash
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30 -i 1
~~~

Meaning:

- `-u`: use UDP data traffic.
- `-b 20M`: 20 Mbit/s target bitrate.
- `-l 1200`: datagram size in the tool's byte unit.
- `-t 30`: run for 30 seconds.
- `-i 1`: report at 1-second intervals.

1200 bytes is just an example for keeping datagrams reasonably compact over many paths; it is not a universal limit. Choose payload sizes aligned with PMTU and the real protocol. Check `iperf3 --help` for your installed version because unit interpretation and defaults can differ across releases.

If bitrate is omitted, iperf3 uses its own default for UDP; never rely on defaults when comparing runs. Always specify `-b` explicitly and record it.

### Reading UDP Output

Inspect:

- Bitrate the sender attempted to transmit.
- Bitrate the receiver actually received.
- Datagrams lost/total and loss percentage.
- Jitter computed by the tool.
- Datagram length.
- Intervals where loss or jitter spiked.

If the sender transmits 20 Mbit/s yet the receiver sees only 17 Mbit/s, investigate the gap. It may stem from network loss, receive queue drops, CPU bottlenecks, shaping, or capture/reporting limitations.

### UDP Reverse Mode

Measure the reverse direction with:

~~~bash
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30 -R
~~~

Check output to confirm which endpoint transmits and which receives. Record transmission direction clearly in the report.

### UDP Tests Still Have a TCP Control Connection

iperf3 uses a TCP control connection to set up and coordinate tests, even when data traffic runs over UDP. Consequently, packet captures during a UDP test will show both TCP control traffic and UDP data traffic.

Do not conclude a test ran TCP data merely because the capture shows the TCP control port. Separate the control channel from the data channel.

## 6. Choosing Appropriate UDP Bitrate and Size

A UDP sender can try to transmit faster than the receiver or path can handle. In that case, rising loss is an expected outcome, not necessarily a tool bug.

### Stepping Bitrate Up Gradually

Example plan:

| Run | Target Bitrate | Purpose |
|---|---:|---|
| 1 | 5 Mbit/s | Confirm baseline |
| 2 | 10 Mbit/s | Observe changes |
| 3 | 20 Mbit/s | Test higher load |
| 4 | 30 Mbit/s | Find where loss/jitter begins climbing |

These are illustrative values; choose steps suited to network capacity and authorized limits. Never start with high load on production or shared networks.

### Datagram Size

Datagram size affects packet rate and overhead:

- Small datagrams: more packets for the same bitrate, raising per-packet CPU/NIC cost.
- Large datagrams: fewer packets, but risk exceeding PMTU and causing fragmentation or drops.
- Application size: may be smaller than UDP payload due to application headers.

When changing datagram length, keep target bitrate and duration fixed to isolate the effect of packet rate and size.

### Approximate Packet Rate Calculation

If bitrate is `R` bit/s and each UDP payload is `L` bytes, approximate payload packet rate is:

\[
\text{packets/s} \approx \frac{R}{8L}
\]

For example, 8 Mbit/s with a 1000-byte payload corresponds to roughly 1000 datagrams per second, excluding overhead and differences in how tools account for bitrate.

At the same bitrate, smaller payloads generate higher packet rates, which can bottleneck CPU, interrupts, or queues well before link bandwidth saturates.

## 7. Measuring Latency and RTT Properly

### What Does Ping Measure?

Ping normally sends ICMP Echo Requests and measures the time until Echo Replies return. That is the RTT of ICMP probes at the measurement point.

Ping is useful for:

- Confirming an endpoint responds to ICMP.
- Monitoring RTT and its variation over time.
- Spotting certain forms of loss or route changes.

Ping does not directly measure:

- TCP handshake time.
- How long an application takes to process a UDP request.
- API or database latency.
- Receiver capacity to read and process datagrams.

ICMP may be rate-limited or prioritized differently from application traffic. A host can serve TCP/UDP normally even if ping is blocked, or show great ping while the application remains slow.

### Measuring Application RTT

When you need request/response latency, embed timestamps or request IDs at the application layer:

1. Sender records timestamp before sending the request.
2. Receiver receives and processes the request.
3. Receiver sends the defined response/ACK.
4. Sender records timestamp upon receiving the response.
5. Compute elapsed time using the sender's monotonic clock.

This is application RTT. It includes receiver processing time and the return path, not pure one-way network latency.

### One-Way Latency and Clock Synchronization

To measure one-way latency using sender/receiver timestamps, both clocks must be synchronized with known accuracy bounds. NTP can suffice for coarse measurements; tight accuracy typically requires PTP or suitable hardware timestamping.

If clocks differ by 5 ms, one-way latency measurements skew accordingly. Never subtract timestamps from two machines without knowing clock offset and uncertainty.

## 8. Comparing TCP and UDP Under Equivalent Conditions

TCP and UDP have different semantics, so you cannot just run one command each and compare a single number.

A controlled comparison requires:

- Identical endpoints and transmission path.
- Identical IP version.
- Identical transmission direction.
- Identical measurement duration.
- Explicitly recorded TCP and UDP stream counts.
- Recorded TCP write block sizes / UDP datagram sizes if configured.
- Sensible UDP bitrates, without assuming UDP adapts automatically like TCP.
- Measuring receiver goodput, loss/jitter, and endpoint resources.
- Running tests under comparable background load.

### TCP Self-Regulates for Congestion

TCP congestion control adjusts sending rate based on network feedback. TCP throughput reflects congestion control, RTT, receive windows, loss, buffers, and endpoint capacity.

### UDP Holds the Configured Test Bitrate

UDP has no built-in congestion control. If configured for 50 Mbit/s, the sender tries to emit at that rate within tool and system limits. The receiver may receive less due to network loss or host drops.

Comparing TCP throughput against UDP *target* bitrate is unfair. Compare TCP achieved throughput against UDP *receiver* throughput while reporting UDP loss/jitter and target bitrate.

## 9. Finding Bottlenecks at Sender or Receiver

A network test can hit CPU or OS limits before physical bandwidth saturates.

### CPU

Check:

- Is any single core hitting 100%?
- Is the sender or receiver busy?
- Is encryption or compression on the test path?
- Is packet rate high due to small datagrams?
- Are context switches or softirqs spiking?

A single TCP stream can be bottlenecked by one CPU core or one queue. Multiple streams can raise throughput while changing the workload.

### NIC and Interface Counters

On Linux:

~~~bash
ip -s link show dev eth0
sudo ethtool -S eth0
~~~

Look for RX/TX errors, drops, missed packets, queue drops, and driver counters. Counter names vary by NIC and driver.

### Socket and UDP Counters

On Linux:

~~~bash
sudo ss -tuna -m
netstat -su
nstat -az
~~~

Use these commands to view socket states, memory/queues, and TCP/UDP statistics. Counters accumulate since boot or last reset; sample before and after tests and compare deltas instead of reading a cumulative total and attributing all of it to the test just run.

### TCP Retransmissions and Congestion

Watch retransmissions, RTT, and socket states. A low level of retransmissions can occur in some environments; what matters are trends, ratios, impact on goodput, and when spikes occur.

If retransmissions climb alongside falling throughput and rising RTT, congestion or loss may be occurring. Still, inspect capture completeness, reordering, and host counters before blaming the link.

## 10. Avoiding Confusion from Packet Captures and Offloading

A packet capture observes traffic at a specific point in the processing pipeline. Host captures do not necessarily match every individual frame leaving the NIC.

### Checksum Offload

With TX checksum offload, the kernel can hand packets to the NIC with incomplete checksums. A capture before the NIC may display bogus checksum errors. Verify with captures on the receiver or a TAP/SPAN before concluding packets on the wire are corrupt.

### TSO/GSO

TSO/GSO lets the host pass large buffers for the NIC or kernel to segment. A pre-segmentation capture can show packets larger than normal MTU. Those are not necessarily actual wire frames.

### GRO/LRO

GRO/LRO merges compatible incoming packets. Captures at some points may show larger coalesced units than what crossed the wire.

### Capture Drops

tcpdump may report "packets dropped by kernel" when ending a capture. This means the capture process could not keep up at the observation point; it does not directly mean the network lost that exact number of packets.

When capture drops rise:

- Narrow capture scope or use tighter capture filters.
- Increase capture capacity if needed.
- Record snaplen and buffer sizes.
- Avoid running multiple heavy analyzers concurrently.
- Cross-check NIC/kernel counters and captures on the peer endpoint.

Never rely on a capture with heavy capture drops to compute accurate network loss rates.

## 11. Loopback, LAN, Wi-Fi, and the Internet Are Not Equivalent

### Loopback

Loopback tests code, sockets, and parsers without crossing a physical NIC or router. It does not simulate real-network latency, MTU, congestion, or packet loss.

### Wired LAN

Results depend on NICs, switches, duplex, speed, VLANs, queues, drivers, and offload settings. Verify negotiated link speeds and interface counters before drawing conclusions.

### Wi-Fi

Wi-Fi involves contention, link-layer retransmissions, rate adaptation, roaming, and signal fluctuations. Displayed link rate is not application goodput. Measure in consistent locations, channels, and background loads for comparisons.

### VPN and Tunnels

Encapsulation adds overhead and can shrink effective MTU. Routing, crypto CPU, tunnel gateways, and policies also shape throughput/latency. Record explicitly whether tests ran inside or outside a tunnel.

### Internet

Internet paths can shift routes, congestion, and peering over time. One measurement does not represent every time of day. Repeat across multiple windows and record endpoint/path metadata.

## 12. Avoiding Unit Errors and Report Misreadings

### Bits vs. Bytes

1 byte = 8 bits. Mbit/s and MB/s differ by a factor of 8, aside from overhead and rounding.

For example, 80 Mbit/s equals at most roughly 10 MB/s by simple division before subtracting overhead. Never compare an Mbit/s report with an MB/s file copy rate without converting units.

### Decimal vs. Binary

Mbit/s commonly uses powers of 10; MiB/s uses powers of 2. Verify which units each tool reports.

### Sender vs. Receiver

For TCP, sender bytes and receiver bytes can differ due to retransmissions or accounting methods. For UDP, sender target bitrate is not receiver bitrate. State clearly which endpoint each figure comes from.

### Per-Stream vs. Aggregate

An aggregate four-stream total cannot be directly compared to single-stream speed. If the real application uses one flow, multi-stream aggregates can overestimate real workload capability.

### Intervals vs. Averages

A whole-test average can hide brief throughput dips, jitter spikes, or loss bursts. Inspect intervals to spot variance and report both summaries and temporal distributions.

## 13. Other Tools and Interpretation Limits

| Tool | Use For | Do Not Infer |
|---|---|---|
| iperf3 | TCP throughput, UDP rate/loss/jitter | Overall end-to-end application performance |
| ping | ICMP RTT/loss | Application latency or TCP handshake performance |
| traceroute/mtr | Path discovery and per-hop responses | Every silent hop is dropping forwarded packets |
| ss | Socket states, queues, and processes | Packets definitely reached the application |
| ethtool | NIC capabilities and counters | Every counter indicates wire faults |
| tcpdump/Wireshark | Packets at the capture point | Capture always matches wire frames |
| netstat/nstat | Network statistics | Cumulative counters all belong to the current test |
| Application metrics | Request latency, goodput, errors | Network root cause without correlating lower layers |

Traceroute/mtr may use different probes, and routers may rate-limit TTL-exceeded replies. A hop failing to reply does not mean transit traffic through that hop is lost; examine downstream hops and the final endpoint.

## 14. Reproducible Sample Measurement Scenario

Suppose you need to compare TCP throughput and UDP loss between two test hosts. The goal is finding the UDP load level the receiver handles steadily and measuring TCP goodput over the same path.

### Preparation

Record:

- Server IP and client IP.
- Interfaces and routes.
- Link speed, MTU, and IP version.
- iperf3 version.
- CPU and NIC on both machines.
- Firewall rules and test ports.
- Background load prior to starting.

Pick an authorized test window. Never push high traffic on production or shared networks without rate caps and a schedule.

### TCP Baseline

Server:

~~~bash
iperf3 -s
~~~

Client:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -i 1
~~~

Repeat at least several times; record receiver throughput, sender reports, retransmissions, and CPU at both ends. Then test reverse mode and record results separately.

### Stepped UDP Bitrates

~~~bash
iperf3 -c 192.0.2.20 -u -b 5M -l 1200 -t 30 -i 1
iperf3 -c 192.0.2.20 -u -b 10M -l 1200 -t 30 -i 1
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30 -i 1
~~~

Repeat each rate with identical payload, duration, and direction. Record sender target, receiver bitrate, lost/total, loss percentage, jitter, and CPU. Stop ramping when reaching predefined limits or when loss/jitter exceeds safe environmental bounds.

### Testing Loaded Latency

Run latency probes before the test for a baseline, then measure again during the TCP/UDP runs. If RTT climbs sharply under load, queueing/bufferbloat may be occurring. State whether probes measure ICMP RTT or application RTT.

### Saving Results

A report table should capture:

| Field | Value to Save |
|---|---|
| Test ID | Unique run identifier |
| Time | Start/end timestamps and timezone |
| Endpoints | Client/server IPs, hostnames |
| Path | Interfaces, routes, tunnels, VLANs |
| Protocol | TCP or UDP |
| Direction | Forward or reverse |
| Duration | Run duration and warm-up |
| Streams | Parallel stream count |
| Payload | Block/datagram size |
| Target rate | UDP bitrate if applicable |
| Result | Receiver throughput/goodput |
| Quality | Loss, jitter, retransmissions, RTT |
| Host limits | CPU, NIC counters, queue drops |
| Tool | iperf3 version and exact command |

Save raw outputs alongside the exact command run. One summary number is insufficient to reproduce or investigate discrepancies later.

## 15. Examples of Interpreting Results

### Case A: TCP Throughput Exceeds UDP Receiver Rate

TCP achieves 900 Mbit/s. UDP target is 1 Gbit/s, yet the receiver reports only 850 Mbit/s with 15% loss.

You cannot generally conclude "TCP is faster than UDP." UDP was transmitted at a target bitrate exceeding receiver capacity under test conditions, whereas TCP self-regulated. Step the UDP target bitrate down, check receiver CPU/queues, and compare at an acceptable loss level.

### Case B: UDP Loss Climbs with No NIC Errors

The receiving application reports 3% loss while the NIC shows no obvious RX errors. Packets may reach the NIC yet drop at the kernel socket queue or due to slow application reads. Check `RcvbufErrors`, `ss` socket memory, CPU, scheduling, and `recv` rates.

A clean physical NIC counter does not prove every datagram reached the application.

### Case C: Good Ping, Slow TCP Application

ICMP RTT is steady while API latency is high. Inspect TCP handshakes, DNS, TLS, server queues, databases, and application processing. Ping measures none of those stages.

### Case D: Wireshark Displays Packets Larger Than MTU

A host capture shows TCP packets larger than MTU. TSO/GSO can expose super-packets to host capture prior to segmentation. Capture off-host or on the receiver to verify actual wire segment sizes.

### Case E: Retransmissions Appear in Only One Capture

If a capture dropped packets or started mid-flow, Wireshark may classify packets using heuristics lacking full context. Compare two-sided captures, sequence/ACKs, capture drop counts, and socket statistics before blaming the link.

## 16. Pre-Publication Checklist

- [ ] Measurement question and success criteria are defined.
- [ ] Both endpoints, interfaces, routes, and IP version are recorded.
- [ ] Transmission direction and stream count are explicitly stated.
- [ ] Duration, warm-up, and repetition counts are fixed.
- [ ] UDP bitrate and datagram length are explicitly specified.
- [ ] Sender target is distinguished from receiver throughput.
- [ ] Bit/byte and decimal/binary units are verified.
- [ ] CPU, NIC counters, socket queues, and capture drops were inspected.
- [ ] Offload settings and capture placement are documented.
- [ ] Ping is interpreted as ICMP RTT, not application latency.
- [ ] Results include median/percentiles or appropriate variance metrics.
- [ ] Raw outputs and exact commands are saved for reproducibility.
- [ ] Test load stayed within authorized limits without disrupting other services.

## 17. Common Misconceptions

- **"A successful `send()` means data reached the receiver."** False. It only confirms the local API accepted the data.
- **"TCP throughput and UDP target bitrate are the same quantity."** False. TCP self-regulates; UDP target is what the sender tries to transmit.
- **"UDP loss proves a router dropped packets."** False. Drops can happen at the NIC, kernel queue, socket, or receiving application.
- **"Ping RTT is application latency."** False. Ping measures ICMP round-trip time, excluding full application processing.
- **"One TCP stream represents total link capacity."** Not necessarily. One flow can be limited by CPU, congestion window, or per-flow policies.
- **"Four streams being four times faster means one app connection achieves that speed."** False. Parallel streams create a different workload.
- **"Packets larger than MTU in a capture definitely crossed the wire."** False. TSO/GSO can expose pre-segmentation super-packets to host captures.
- **"Bad checksums in a sender capture always mean corrupt packets."** False. TX checksum offload can leave checksums uncomputed at pre-NIC capture points.
- **"Every retransmission is wire packet loss."** False. Reordering, ACK loss, and capture artifacts affect classification.
- **"Capture dropped packets equal network loss."** False. Capture drops mean the capture tool fell behind at the observation point.
- **"A single run is enough to draw conclusions."** False. Background load, CPU scheduling, and network jitter can skew any single run.
- **"Ramping UDP bitrate until packets drop is a safe benchmark strategy."** False. Cap load, monitor impact, and stop at predetermined thresholds.

## 18. Self-Check

**Question 1:** How do iperf3 TCP throughput and UDP target bitrate differ?

**Answer:** TCP throughput is the achieved transfer rate under congestion control; UDP target bitrate is the rate the sender tries to transmit. It must be compared against UDP receiver rate and loss/jitter.

**Question 2:** Why might a UDP receiver report loss while the NIC shows zero RX errors?

**Answer:** Datagrams can reach the NIC and then be dropped in the kernel, socket receive queue, or application because buffers or CPU cannot keep up. Inspect UDP counters and socket memory.

**Question 3:** Why measure both forward and reverse directions?

**Answer:** Routes, shaping, Wi-Fi, NICs, CPU, and network policies can be asymmetric. Good performance in one direction does not prove identical performance in reverse.

**Question 4:** Does ping RTT prove a TCP/UDP application has low latency?

**Answer:** No. Ping measures ICMP RTT. Application latency also includes transport setup, queueing, parsing, authentication, and business processing.

**Question 5:** Why can multiple TCP streams produce different numbers from a single stream?

**Answer:** Multiple streams can leverage multiple CPUs/queues or bypass per-flow limits, creating a different workload from a single connection. Reports must state stream count explicitly.

**Question 6:** Why is seeing packets larger than MTU in a capture insufficient to conclude oversized frames crossed the wire?

**Answer:** TSO/GSO can cause host-level captures to observe large buffers prior to segmentation. Cross-check with an off-host capture or on the receiver.

## Key Takeaways

Controlled TCP/UDP measurement starts with a clear question and well-defined metrics. Throughput, goodput, RTT, one-way latency, jitter, UDP loss, and TCP retransmissions describe distinct aspects. Run iperf3 with explicit duration, direction, stream count, UDP bitrate, and datagram length; inspect receiver rates instead of looking solely at sender targets. Check CPU, NICs, socket queues, and counters before blaming the network as the bottleneck. Ping measures only ICMP RTT; packet captures can be skewed by capture drops, checksum offloading, and segmentation/coalescing offloads. Repeat measurements, vary one variable at a time, save raw outputs, and document the full environment so results remain reproducible and properly interpreted.
