# Network Congestion, Queues, and Packet Loss Signals

*Network congestion* occurs when the amount of data devices try to transmit across a network resource exceeds that resource's service capacity over a period of time. Routers, switches, modems, or network interfaces must place packets into a queue to wait for transmission. When queues grow long, latency increases; when buffers fill up, new packets may be dropped. This is a major cause of retransmissions, reduced throughput, and unstable application experience.

TCP uses congestion control to adjust its sending rate according to signals from the network. UDP does not have an equivalent built-in congestion control mechanism at the transport layer; applications using UDP still need to consider network load and may have to regulate their own sending rate. To understand these mechanisms, it is first necessary to recognize how queues form, why packets are delayed or lost, and how to distinguish congestion from other network faults.

After this lesson, you will be able to:

- Explain how congestion forms when incoming traffic exceeds the service capacity of a link or device.
- Distinguish transmission delay, processing delay, queueing delay, and propagation delay.
- Describe tail drop, bufferbloat, microbursts, and queue management mechanisms.
- Recognize common signs of congestion such as RTT increases under high load, packet loss, and retransmissions.
- Distinguish congestion from flow control, physical errors, rate limits, and application-side issues.
- Explain the roles of AQM, ECN, and congestion control in mitigating the impact of congestion.
- Use ping, traceroute, interface statistics, Wireshark, and queueing tools to gather evidence.

## 1. How Does Network Congestion Form?

Every network link has a finite service rate, typically expressed in bits per second. When the total data arrival rate at a bottleneck is lower than the rate at which that point can transmit, the queue usually remains short or empty. When incoming traffic grows faster than the service rate, packets must wait in a buffer.

For example, suppose multiple clients download data simultaneously over a 100 Mbit/s Internet uplink. If the combined rate they feed into the router reaches 150 Mbit/s for a long enough period, the router cannot transmit all of it immediately. Excess data accumulates in the queue. When the buffer fills up, the router must drop packets or apply another queue management mechanism.

```text
Data flows
      |       |       |
      v       v       v
  +-----------------------+
  | Router / bottleneck   |  egress rate: 100 Mbit/s
  |   [packet queue]      |
  +-----------------------+
              |
              v
        Outgoing link

  Total arrival rate > service rate
          -> queue grows
          -> delay increases
          -> buffer full: packets may be dropped
```

Congestion commonly appears where multiple flows contend for a shared resource: a switch uplink port, an edge router, a Wi-Fi link, a cable modem, a WAN link, or a server network interface. The entire Internet or the entire network does not need to be congested; just one segment along the path can slow down the data flow.

### Average Traffic vs. Bursts

Even when the average traffic rate is lower than the link speed, queues can still grow during short bursts. Many packets may arrive almost simultaneously, while the interface can only transmit bits serially at a fixed rate. If the buffer is large enough to absorb the burst, packets are only delayed temporarily. If the burst exceeds buffer capacity, some packets are dropped.

Therefore, you should not look solely at per-minute average throughput graphs to conclude there is no congestion. A microburst lasting only a few milliseconds can cause significant packet loss or latency spikes that coarsely sampled graphs fail to show clearly.

## 2. Four Components of Network Delay

The time it takes a packet to traverse a network consists of multiple components. To diagnose congestion, you need to know which component is increasing.

| Component | Meaning | Depends primarily on |
|---|---|---|
| Processing delay | Time a device takes to inspect headers, look up tables, and make forwarding decisions | CPU load, device architecture, and features |
| Queueing delay | Time a packet waits for preceding packets to be served | Load level, queue size, and link speed |
| Transmission delay | Time to push the entire packet onto the link | Packet size and link bit rate |
| Propagation delay | Time for the signal to travel through the transmission medium | Physical distance and propagation speed in the medium |

For a packet of size \(L\) bits on a link of speed \(R\) bits/second, transmission delay is approximately:

\[
T_{transmission} = \frac{L}{R}
\]

Propagation delay depends on physical distance; increasing load does not make signals propagate significantly faster or slower. Queueing delay, by contrast, varies strongly with load. When a link approaches saturation, a packet may have to wait for many other packets to finish transmitting before its turn comes.

### Queueing Delay Calculation Example

Suppose a queue holds 1 MB of data waiting on a 100 Mbit/s link. Ignoring overhead and assuming the link serves traffic continuously:

\[
T \approx \frac{1\;\text{MB} \times 8}{100\;\text{Mbit/s}} \approx 80\;\text{ms}
\]

A new packet arriving at the tail of the queue may have to wait about 80 ms before transmission even begins. If the queue grows to 5 MB, the corresponding wait time can be roughly 400 ms. This is why a large buffer can sometimes prevent packets from being dropped while making interactive applications feel sluggish.

## 3. Queues, Tail Drop, and Packet Loss

Network devices typically have buffers to absorb short-term mismatches between packet arrival rate and egress transmission rate. The simplest way to manage a FIFO queue is to hold incoming packets until the buffer is full; once full, newly arriving packets are discarded. This behavior of dropping packets when the queue is already full is commonly called **tail drop**.

```text
Incoming packet -> [P1][P2][P3][P4] -> outgoing link
                             ^
                      buffer is full

Newly arriving packet -> dropped (tail drop)
```

When tail drop occurs, packet loss can cause TCP to retransmit data. If multiple TCP flows share the same queue and experience packet drops together, they may reduce their rates simultaneously and then ramp back up together. This phenomenon of synchronized flow reactions is called *global synchronization* and can cause throughput oscillations.

Packet loss is not necessarily caused only by congestion. Packets can also be lost due to physical errors, Wi-Fi interference, faulty cables or ports, route changes, firewalls/ACLs, policers, full OS buffers, or a receiving process failing to read data fast enough. Evidence across multiple layers should be combined to identify the root cause.

## 4. Bufferbloat: Large Buffers Can Make the Network Slow

Large buffers help devices absorb bursts and reduce packet loss in certain scenarios. However, if a device holds too many packets in a queue, packets may wait a very long time before being transmitted. The phenomenon of severely increased latency caused by persistently large queues is called **bufferbloat**.

A link can still achieve high download speeds while interactive latency rises sharply. For example, when a host downloads or uploads a large file, a home router may queue many packets in its uplink or downlink buffer. Voice calls, games, and web interactions must wait behind the bulk transfer packets, resulting in delayed audio, sluggish responsiveness, or increased jitter.

Common symptoms include:

- Idle RTT is low, but RTT spikes sharply when uplink or downlink approaches saturation.
- Bulk file transfer throughput remains high, while calls or interactive sessions become choppy and laggy.
- Queue depth stays high for prolonged periods without necessarily causing immediate packet loss.
- Once heavy load stops, latency returns to normal levels.

Remediation may include configuring AQM, per-flow queue management, appropriate traffic shaping, or upgrading the link. Simply increasing buffer size usually does not solve the root cause of queueing delay.

## 5. Microbursts and Why Averages Can Hide Packet Loss

A **microburst** is a burst of traffic arriving at a very high rate over a very short time interval. A link may have only 40% average utilization and still experience microbursts that exceed its egress rate for a few milliseconds.

For example, multiple servers may send data simultaneously to a single 1 Gbit/s switch port. Each server transmits from a higher-speed port or sends synchronously on an application cadence. Packets pile into one egress port faster than that port can drain them. The buffer fills rapidly; if the buffer is insufficient, the switch drops packets.

Detecting microbursts requires high-time-resolution metrics, per-port queue drop counters, or switch/router telemetry. SNMP graphs polled every few minutes can miss short bursts completely. Packet captures taken on a host may also fail to see packets that were dropped before reaching that interface.

## 6. How Devices Manage Queues

FIFO and tail drop are easy to implement, but they have limitations under high load. **Active Queue Management (AQM)** techniques monitor queue conditions and can mark or drop packets before the buffer becomes completely full.

### 6.1. FIFO

FIFO (*First In, First Out*) serves packets in arrival order. It is simple, but large flows can occupy most of the queue, forcing interactive flows to wait a long time. With only a single shared queue, the device cannot easily separate latency-sensitive traffic from bulk file transfers.

### 6.2. AQM

AQM observes queue length or queue sojourn time and reacts proactively when the queue shows signs of excessive growth. Depending on the algorithm, the device may drop selected packets or apply ECN marking so senders adjust their rates before the queue overflows.

One commonly cited algorithm is CoDel (*Controlled Delay*), which targets controlling how long packets spend in the queue rather than relying solely on queued byte counts. FQ-CoDel combines flow classification with CoDel to reduce the impact of one large flow on other flows and keep latency lower across many load scenarios.

AQM does not create additional physical bandwidth. It manages queues and congestion signals better, helping prevent packets from being held too long or multiple flows from reacting in lockstep.

### 6.3. Fair Queueing and Traffic Classification

Fair Queueing divides traffic into separate queues, typically per flow, and serves them in turn so a single flow cannot easily monopolize transmission time. Some devices combine this with classification by application, service class, or QoS policy.

QoS does not make a link physically faster. It determines how resources are allocated during contention. If classification or priority settings are misconfigured, other traffic may be starved of bandwidth; therefore, measurement and appropriate policy design are essential.

### 6.4. Shaping and Policing

- **Traffic shaping** smooths traffic by buffering packets in a queue and transmitting them at a configured rate. Shaping typically adds queueing delay, but helps avoid excessive bursts downstream.
- **Policing** meters traffic rate or burst against a policy; packets exceeding the threshold may be dropped or remarked. Policing generally does not queue packets for delayed transmission.

Packet loss caused by a policer can look like congestion in a TCP capture, yet the cause is a rate-limiting policy. Check device counters and configuration to tell them apart.

## 7. ECN: Signaling Congestion Without Dropping Packets

Explicit Congestion Notification (**ECN**) allows capable network devices to signal congestion by marking packets instead of dropping them. ECN must be supported and enabled at both endpoints, and intermediate devices along the path must handle ECN fields properly.

In the IP header, the ECN bits can indicate an ECN-capable packet (*ECT*) or a non-ECN-capable packet (*Not-ECT*). When an ECN-enabled router detects incipient congestion in its queue, it can mark the packet with the **CE (Congestion Experienced)** codepoint instead of dropping it.

The receiving endpoint relays the congestion notification to TCP using the ECN-Echo mechanism in TCP; the sender responds by reducing its sending rate/congestion window according to its congestion control algorithm and sends the CWR flag to indicate it has reacted. Exact exchange details depend on the TCP version and negotiated ECN mode.

ECN does not guarantee zero packet loss. Packets can still be dropped due to full buffers, physical errors, or other policies. ECN simply provides an additional congestion signaling channel that can enable earlier detection and reduce packet loss in supporting networks.

## 8. Congestion Control vs. Flow Control

Both mechanisms can cause the sender to reduce the amount of data it transmits, but they protect different resources:

| Mechanism | Protects | Primary signal/limit | Example |
|---|---|---|---|
| Flow control | Peer's buffer and receiving capacity | Receive Window (`rwnd`) | Receiver advertises zero window because the application has not read data yet |
| Congestion control | The network and queues along the path | Congestion Window (`cwnd`), loss, ECN, and congestion signals | Sender slows down when packet loss or a CE mark is detected |

A receiver may still have plenty of buffer space while the intermediate network is congested; in that case, a large `rwnd` does not allow the sender to speed up. Conversely, the network may be idle while the receiver is busy processing and advertises a small window; that is a flow control limit.

TCP is typically constrained by both limits. UDP has neither `rwnd` nor `cwnd` managed by the UDP protocol itself. A UDP application must enforce its own rate limits, monitor packet loss/jitter if needed, and react so as not to worsen congestion for other flows.

## 9. Signs of Congestion

No single metric is sufficient to conclude congestion. Look for multiple concurrent indicators and compare idle network baselines against high-load conditions.

| Signal | May suggest | Further checks needed |
|---|---|---|
| RTT increases as load rises | Queueing delay at a bottleneck | Ping at multiple times, upload/download load tests, queue depth |
| Packet loss near link saturation | Full buffer or AQM drop/mark | Interface drop counters, queue drops, ECN counters |
| TCP retransmissions/duplicate ACKs | Missing or out-of-order segments | Sequence ranges, ACKs, SACKs, captures at both ends |
| TCP congestion window decreases | Sender reacting to congestion signals | Loss, ECN, RTO, congestion control algorithm |
| Throughput stops rising even with more senders | Link or resource is saturated | Link utilization, CPU, shaping/policing |
| Jitter spikes sharply | Variable queueing or path changes | Measure over time, Wi-Fi retries, route changes |
| Zero window | Receiver cannot consume fast enough | Socket buffers and application read rate; do not assume network congestion |

A strong sign of bufferbloat is loaded RTT rising dramatically compared to idle RTT while packet loss may remain low. A strong sign of packet loss from queue overflow is drop counters incrementing on the exact port or queue at the same time endpoints record retransmissions.

## 10. Distinguishing Congestion from Other Causes

Packet loss and latency have many possible causes. Check competing explanations before changing network settings.

### Physical or Link Errors

CRC errors, frame errors, symbol errors, loose cables, faulty ports, or Wi-Fi interference can cause packets/frames to be dropped. Check interface error counters, Wi-Fi retry rates, signal quality, and link-flap history. If physical error counters increment while utilization is low, congestion is likely not the primary cause.

### Firewalls, ACLs, NAT, and Filtering Policies

Firewalls or ACLs may drop certain flows by address, port, or connection state. NAT tables may exhaust resources or encounter mapping issues. A policer may drop packets exceeding rate policies. Check logs, rule counters, and intermediate devices along the exact path.

### Server or Application Limits

High server CPU, exhausted thread pools, slow disks, or slow application processing can delay responses even when the network is uncongested. Check CPU, memory, socket queues, processing latency, and application logs. If packets arrive at the host on time yet application responses remain slow, the issue likely lies above the network layer.

### Rate-Limited ICMP

Ping uses ICMP Echo, and some routers rate-limit or ignore ICMP replies. A hop not answering ping does not mean forwarded traffic passing through that hop is being dropped; the router may still forward transit traffic normally. Verify the end destination and real application flows.

## 11. Practical Diagnostic Workflow

When users report a slow network, move systematically from symptoms to evidence:

1. **Define scope:** one host, one VLAN, one application, one destination, or many users? Does it happen continuously or only during peak hours?
2. **Measure baseline:** measure RTT and packet loss while the network is idle; record the path, interfaces, and link speeds.
3. **Generate controlled load:** if permitted, measure RTT during upload or download load. Compare idle latency against loaded latency.
4. **Check utilization:** inspect link utilization, queue depth, queue drops, interface errors, CPU, and policer/AQM counters.
5. **Correlate TCP behavior:** look for duplicate ACKs, retransmissions, RTOs, ECN marks, and congestion window changes if telemetry is available.
6. **Compare both ends:** capture at sender and receiver or at two network points to pinpoint where packets disappear.
7. **Inspect the application:** if packets arrive intact yet responses are slow, examine socket queues, read rates, and application processing time.
8. **Change one factor at a time:** adjust shaping, queue disciplines, QoS, or application settings only after gathering evidence; re-measure to verify impact.

Do not conclude congestion from a single dropped ping. Nor should you conclude the network is healthy simply because ping shows no loss: ICMP may follow different policies and does not reflect application load.

## 12. Observation Tools and Commands

### Ping and Traceroute

```bash
ping <target_address>
traceroute <domain_name>
```

On Windows:

```powershell
ping <target_address>
tracert <domain_name>
```

Ping helps measure RTT and observe ICMP reply loss over time. Traceroute helps discover hops responding to probe packets. Both have limitations due to ICMP filtering, rate limiting, ECMP, and asymmetric return paths.

### Linux: Interface and Queue Statistics

```bash
ip -s link
ss -s
tc -s qdisc show
```

- `ip -s link` displays RX/TX counts, errors, and drops per interface.
- `ss -s` summarizes socket statistics.
- `tc -s qdisc show` displays queue discipline statistics, including packet/byte counts, drops, or backlog depending on the qdisc.

For detailed hardware statistics, you can use `ethtool -S <interface>` if the driver supports it. Counters should be read over an interval: record values before and after a test to see which counters actually increment.

### Windows: Adapters and Counters

```powershell
Get-NetAdapterStatistics
Get-NetAdapter
Get-NetTCPConnection
```

`Get-NetAdapterStatistics` provides per-adapter packet/byte/error/discard counters. Performance Monitor or `Get-Counter` can also track throughput, packet errors, and TCP counters depending on the Windows version. These commands do not replace router/switch queue telemetry; if the bottleneck is on an intermediate device, pull counters from that device.

### Wireshark

Useful display filters when investigating TCP:

| Filter | Purpose |
|---|---|
| `tcp.analysis.retransmission` | Find segments identified as retransmissions |
| `tcp.analysis.fast_retransmission` | Find Fast Retransmits |
| `tcp.analysis.duplicate_ack` | Find duplicate ACKs |
| `tcp.analysis.lost_segment` | Find signs of missing segments in the observed capture/stream |
| `tcp.analysis.out_of_order` | Find out-of-order segments |
| `tcp.flags.ece == 1` | Find TCP segments with the ECE flag set |
| `ip.dsfield.ecn == 3` | Find IPv4 packets with the CE ECN codepoint, if decoded by your Wireshark version |
| `ipv6.tclass.ecn == 3` | Find IPv6 packets with the CE ECN codepoint, if decoded by your Wireshark version |

Filter field names can vary across Wireshark versions. Use autocomplete in the display filter bar or inspect packet details to confirm the actual field name. Captures at a single endpoint can be affected by checksum/segmentation offload; when in doubt, compare captures at both ends or on an intermediate device.

## 13. Hands-On Labs

1. **Measure idle vs. loaded RTT:** ping a stable destination while the network is idle, then run a large file transfer in an authorized lab network. Compare median RTT and variation. Explain why queueing delay can increase under high load.
2. **Calculate queue wait time:** suppose 2 MB of packets are waiting in a queue on a 200 Mbit/s link. Calculate the approximate service time and state your assumptions.
3. **Distinguish loss from interface errors:** record `ip -s link` or `Get-NetAdapterStatistics` counters before and after a test. Check which error and drop counters increment; do not lump every drop type together as congestion.
4. **Observe TCP retransmissions:** capture a TCP stream in the lab and locate retransmissions and duplicate ACKs. Correlate them with RTT and load level at the time they occurred.
5. **Look for signs of bufferbloat:** measure idle RTT, then measure RTT while saturating the uplink. If RTT rises sharply while throughput remains high, investigate long queues on the uplink/router.
6. **Inspect AQM/queue stats:** on a lab router or Linux host where you have administrative access, inspect `tc -s qdisc show` before and after generating load. Compare backlog, drops, and qdisc counters.
7. **Compare TCP vs. UDP:** run tests with a tool such as iperf3 between two hosts you control. Observe TCP adapting its rate via congestion control; with UDP, set an explicit bitrate and record loss/jitter at the receiver. Do not push bitrates beyond controlled limits on shared networks.

When documenting results, state the topology, link speeds, measurement points, sampling duration, idle/loaded RTT, throughput, packet loss, and queue counters. Never alter qdiscs or router policies on production networks without a test environment and proper operational procedures.

## 14. Common Misconceptions

- **"Packet loss is always congestion."** Incorrect. Physical errors, firewalls, policers, routing issues, and application buffers can also drop packets.
- **"Increased RTT means propagation delay increased."** Not necessarily. During congestion, queueing delay is typically the component that spikes.
- **"Larger buffers always make the network better."** Incorrect. Oversized buffers can hold packets too long and cause bufferbloat.
- **"High throughput means low latency."** Incorrect. A link can push a lot of data while long queues make interactive traffic sluggish.
- **"A non-responding traceroute hop is where packets are being lost."** Incorrect. Routers may rate-limit or omit ICMP replies while forwarding transit traffic normally.
- **"Three duplicate ACKs prove congestion with certainty."** No. They signal missing data or reordering; additional context is required.
- **"UDP does not need to care about congestion because it has no ACKs."** Incorrect. UDP does not regulate congestion automatically; applications must avoid over-sending and follow appropriate congestion control principles.
- **"QoS creates extra bandwidth."** No. QoS allocates or prioritizes existing capacity; it does not increase a link's physical speed.
- **"ECN eliminates packet loss completely."** No. ECN can signal congestion via CE marks instead of drops in supporting networks, but other causes of packet loss still exist.
- **"Interface drop counters are always congestion queue drops."** No. You need to know what kind of drop the counter represents and at which layer the device records it.

## 15. Mastery Checklist

Before moving on to TCP congestion control details, test yourself on these questions:

- [ ] What relationship between arrival rate and service rate causes congestion to form?
- [ ] How does queueing delay differ from transmission delay and propagation delay?
- [ ] Why does tail drop occur when a buffer fills up?
- [ ] How does bufferbloat make interactive applications slow even when throughput remains high?
- [ ] How can microbursts be missed by averaged metrics?
- [ ] What problems do AQM and Fair Queueing solve?
- [ ] How does shaping differ from policing?
- [ ] How does ECN signal congestion and what support conditions does it require?
- [ ] What protected resources differentiate congestion control from flow control?
- [ ] What evidence helps distinguish congestion from physical errors or filtering policies?
- [ ] How do you combine RTT, retransmissions, interface counters, and queue stats to diagnose issues?

You have mastered this topic when you can trace the chain from overload to queueing, latency, and packet loss; identify signs of congestion; and verify competing causes before blaming the network.

## Key Terms to Remember

| Term | Meaning |
|---|---|
| Network congestion | Condition where incoming traffic exceeds the service capacity of a network resource |
| Queueing delay | Time a packet waits in a queue before transmission |
| Tail drop | Dropping newly arriving packets when the queue is full |
| Bufferbloat | Elevated latency caused by packets being held too long in oversized buffers |
| Microburst | A very high rate traffic burst over a short time interval |
| AQM | Active Queue Management by marking or dropping packets before the queue fills completely |
| CoDel | An AQM algorithm aimed at controlling how long packets remain in the queue |
| FQ-CoDel | Combination of Fair Queueing with CoDel |
| Traffic shaping | Smoothing sending rate by queueing packets and releasing them at a specified rate |
| Policing | Monitoring traffic rate and dropping or remarking traffic that exceeds policy |
| ECN | Mechanism for signaling congestion by marking packets instead of necessarily dropping them |
| CE mark | Codepoint indicating a packet experienced congestion |