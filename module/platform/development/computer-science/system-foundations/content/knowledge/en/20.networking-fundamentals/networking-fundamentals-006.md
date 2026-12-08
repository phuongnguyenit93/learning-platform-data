# Bandwidth, Throughput, Latency, Jitter, and Packet Loss

When a video call stutters, a file download takes too long, or an online game responds sluggishly, the cause is often broadly described as "slow network." Yet these symptoms can stem from different issues: insufficient link capacity, overly long network queues, dropped packets, erratic transit times, or slow server processing.

Accurate diagnosis requires distinguishing five concepts:

- **Bandwidth:** maximum data rate that a link or path can carry under defined conditions.
- **Throughput:** actual rate of data transferred past a point or along a path during a measurement interval.
- **Latency:** time required for data to travel from source to destination; usually must specify one-way or round-trip.
- **Jitter:** variation in arrival time or delay between packets.
- **Packet loss:** proportion of sent packets that fail to arrive or are not validly received within the measurement interval.

These metrics are related but not interchangeable. A connection with high bandwidth can still have high latency; high throughput does not guarantee low jitter; even small packet loss can noticeably affect voice or TCP data transfers. This lesson explains how to measure, calculate, and relate these metrics to application behavior.

## 1. Bandwidth

Bandwidth describes the data-carrying capacity of a link. In computer networking, it is commonly expressed in bits per second:

- bps: bits per second.
- Kbps: kilobits per second.
- Mbps: megabits per second.
- Gbps: gigabits per second.

In the SI system used for network speeds, 1 Mbps is normally understood as 1,000,000 bits/s and 1 Gbps as 1,000,000,000 bits/s. Distinguish bits from bytes: 1 byte = 8 bits. Thus, a 100 Mbps link has a theoretical rate equivalent to 12.5 MB/s before protocol overhead and other limits.

### Bandwidth of a Link vs. an Entire Path

An end-to-end path typically traverses multiple links and devices. If sequential links have capacities of 1 Gbps, 500 Mbps, and 100 Mbps respectively, end-to-end transfer capability cannot exceed the 100 Mbps bottleneck while flows share that path.

~~~mermaid
flowchart LR
    A["Client"] -->|"1 Gbps"| R1["Router A"]
    R1 -->|"500 Mbps"| R2["Router B"]
    R2 -->|"100 Mbps"| S["Server"]
    S -.-> N["Bottleneck: 100 Mbps"]
~~~

For a simple path of sequential links, available bandwidth is generally bounded by the link with the smallest capacity. In real networks, multiple flows share links, routing can shift, and QoS policies can partition capacity; thus, a port's nominal bandwidth is not always dedicated bandwidth for one application.

### Nominal Bandwidth vs. Useful Speed

A provider may advertise a port speed or access plan of 1 Gbps. That figure usually describes the line rate at a specific boundary. Applications are also affected by:

- Ethernet, IP, TCP/UDP, TLS, and application protocol overhead.
- Capacity of intermediate links.
- Traffic from other users.
- Processing capacity of CPUs, NICs, routers, and servers.
- TCP window limits, congestion control, and storage read/write speeds.
- Signal quality and retransmissions along the path.

Therefore, advertised bandwidth should not be taken as the guaranteed file download speed.

### Bits, Bytes, and Reading Speeds

| Unit | Meaning |
|---|---|
| 1 bit | A single binary digit. |
| 1 byte (B) | 8 bits. |
| 1 Mbps | 1,000,000 bits/second. |
| 1 MB/s | 1,000,000 bytes/second, equivalent to 8 Mbps. |
| 1 MiB/s | 1,048,576 bytes/second. |

For example, a download speed of 80 Mbps corresponds to roughly 10 MB/s in decimal units, before subtracting overhead. Applications often display MB/s while network tools display Mbps; confusing bits and bytes causes an 8x discrepancy.

## 2. Throughput and Goodput

**Throughput** is the actual amount of data passing a measurement point per unit of time. A basic formula:

\[
\text{Throughput} =
\frac{\text{total bits transferred in measurement interval}}{\text{measurement duration}}
\]

For example, a connection transfers 60 MB in 8 seconds. In decimal units:

\[
\text{Throughput} =
\frac{60 \times 8 \text{ Mbit}}{8 \text{ s}}
= 60 \text{ Mbps}
\]

Throughput depends on where the measurement point is placed and which bytes are counted. Tools measuring at Ethernet, IP, TCP, and application layers can report different values because each layer includes different overhead.

### Goodput – Useful Data Reaching the Application

Goodput is the rate of useful data received by the application, generally excluding protocol headers, retransmitted data, and bytes not contributing to application payload.

For example, a 100 MB file finishes downloading in 10 seconds:

\[
\text{Goodput} =
\frac{100 \text{ MB} \times 8}{10 \text{ s}}
= 80 \text{ Mbps}
\]

If network-layer counters show 92 Mbps throughput, the difference may come from headers, acknowledgments, retransmissions, or control data. Exact figures depend on measurement tooling and how goodput is defined.

### Throughput Varies Over Time

Throughput is not necessarily constant. A 1-second measurement can differ from a 1-minute measurement because:

- TCP is growing its congestion window after connection startup.
- The application reads/writes data in intermittent bursts.
- Router queues fluctuate with load.
- Another flow starts or finishes transferring.
- Wi-Fi adapts modulation rates with signal quality.
- The server or storage device cannot supply data fast enough.

Therefore, throughput reports should include measurement duration, data size, stream count, protocol, measurement point, and load conditions.

### How Do Throughput and Goodput Differ?

| Metric | Data counted | Purpose |
|---|---|---|
| Link rate | Signal rate or nominal link speed | Describes link-layer capacity. |
| Network throughput | Bytes/bits observed at a network measurement point | Measures transfer rate through an interface or path. |
| Transport throughput | Data observed at TCP/UDP | Evaluates transport-layer throughput. |
| Application goodput | Useful application content received | Evaluates the rate actually delivered to the user. |

There is no single universal convention across every tool. When comparing numbers, check documentation to see how tools count headers, retransmissions, and duplicate data.

## 3. Latency

Latency is the time data takes to traverse a system. For a packet, one-way delay is the time from when the packet is sent at the source until it is received at the destination. Round-Trip Time (RTT) is the time from sending a message until receiving the corresponding response.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request / probe
    Note over C,S: One-way delay
    S-->>C: Response
    Note over C,S: RTT = request path + response path + processing
~~~

RTT does not necessarily equal twice the one-way latency. Outbound and return paths may differ; server processing time may also be included in RTT if the measurement waits for an application response.

### Components of Latency

Delay along a transmission path typically has four main components:

1. **Processing delay:** time a device takes to inspect headers, look up routing tables, apply policies, and handle packets.
2. **Queueing delay:** time a packet waits in a queue before being transmitted.
3. **Transmission delay:** time to push all bits of the packet onto the link.
4. **Propagation delay:** time for the signal to propagate across the physical medium.

~~~mermaid
flowchart LR
    A["Packet arrives"] --> B["Processing"]
    B --> C["Queueing"]
    C --> D["Transmission"]
    D --> E["Propagation"]
    E --> F["Next hop"]
~~~

Across a multi-hop path, components accumulate across hops. Some components can overlap across packets due to pipelining, yet a single packet's completion time still depends on the path and forwarding mechanisms.

### Transmission Delay

Transmission delay is the time needed to push an entire packet of size \(L\) bits onto a link of speed \(R\) bits/s:

\[
d_{trans} = \frac{L}{R}
\]

For example, transmitting a 1,500-byte packet over a 100 Mbps link (assuming 1,500 bytes is the entire bit count used in the division and ignoring other overhead):

\[
d_{trans} =
\frac{1500 \times 8}{100 \times 10^6}
= 0,00012 \text{ s}
= 0,12 \text{ ms}
\]

Packet size and link speed determine serialization time. Increasing bandwidth lowers transmission delay, yet does not make signals travel faster inside optical fiber.

### Propagation Delay

Propagation delay depends on distance and signal propagation velocity in the medium:

\[
d_{prop} = \frac{\text{distance}}{\text{propagation speed}}
\]

In optical fiber, propagation speed is roughly 200,000 km/s, slower than the speed of light in a vacuum. Over a distance of 2,000 km, one-way propagation delay is approximately:

\[
d_{prop} =
\frac{2000}{200000} \text{ s}
= 0,01 \text{ s}
= 10 \text{ ms}
\]

Even with very high bandwidth, signals still need physical time to cross distance. This is why intercontinental connections can have substantial RTTs despite links carrying tens of Gbps.

### Queueing Delay

Queueing delay arises when packets arrive at a device faster than the device can forward them. Packets wait behind earlier packets in a buffer.

Queueing delay fluctuates with load. When a link nears saturation, queues can grow quickly and latency rises sharply. If buffers are oversized, packets may not drop immediately yet wait a long time; this phenomenon can create bufferbloat.

### Processing Delay

Routers, firewalls, NATs, load balancers, or servers need time to process packets. Dedicated hardware usually processes quickly, yet complex features, large state tables, or overloaded CPUs can increase processing delay.

### Total Delay Along a Path

A simple model:

\[
d_{total} =
\sum_{h=1}^{H}
(d_{proc,h}+d_{queue,h}+d_{trans,h}+d_{prop,h})
\]

Where H is the number of hops. The formula is a decomposition model for analysis; real measurements may also include application processing, DNS, TCP/TLS setup, and host-side queues.

## 4. RTT, Application Latency, and Tail Latency

Ping typically measures RTT to a destination using ICMP Echo, yet ping RTT is not necessarily the same as the completion time of an HTTP or RPC request.

An application request may involve:

- DNS lookup.
- Establishing a TCP connection or reusing an existing connection.
- TLS handshake if needed.
- Transmitting the request.
- Server-side processing time.
- Querying databases or calling downstream services.
- Transmitting the response back to the client.

If a connection is reused, DNS/TCP/TLS may not appear on every request. Therefore, measure the exact phase causing slowness.

### Averages and Percentiles

Latency is commonly reported using p50, p95, and p99:

- p50: half of measurements have latency less than or equal to this value.
- p95: 95% of measurements are less than or equal to this value.
- p99: 99% of measurements are less than or equal to this value.

Averages can hide a small group of very slow requests. For instance, 99 requests taking 10 ms and one request taking 2 seconds yield an average of roughly 29.9 ms. With such a small sample, p99 depends on the percentile estimation method; under nearest-rank, p99 is the 99th observed value (10 ms), while the maximum is 2 seconds. Because boundary percentile definitions differ, keep a consistent method when comparing and inspect the maximum as well so outliers are not missed.

### Latency and Load

As load increases, queueing delay is usually the fastest-growing component. A system may show low latency with one client yet spike sharply when many clients transmit concurrently. Thus, measure latency across multiple load levels and record p95/p99, rather than measuring a single isolated request.

## 5. Bandwidth-Delay Product (BDP)

The Bandwidth-Delay Product describes how much data can be "in flight" on a path with bandwidth \(B\) and RTT \(T\):

\[
BDP = B \times RTT
\]

If bandwidth is in bits/second and RTT is in seconds, BDP is in bits. Divide by 8 to convert to bytes.

For example, a path with 100 Mbps bandwidth and 40 ms RTT:

\[
BDP = 100 \times 10^6 \times 0,04
= 4 \times 10^6 \text{ bit}
= 500.000 \text{ byte}
\]

To keep the pipe continuously busy under ideal conditions, the system needs enough data in flight along the path—approximately 500 KB in this example.

### Why Does BDP Matter for TCP?

TCP controls the amount of unacknowledged data in flight using the congestion window and receive window. If the effective window is smaller than BDP, the sender may have to wait for ACKs before sending more data, leaving the link underutilized.

An approximate model for the window limit:

\[
\text{Throughput} \lesssim
\frac{\min(cwnd,rwnd)}{RTT}
\]

Where cwnd and rwnd are in bytes; the formula omits overhead, loss, pacing, and other factors. The congestion window is bounded by the congestion control algorithm; the receive window reflects the peer's receiving capacity.

BDP explains why high-speed, long-distance connections require sufficiently large windows and TCP window scaling. Unbounded window growth is not the answer: if the network lacks capacity or is congested, sending more data increases queuing and packet loss.

## 6. Jitter – Delay Variation

Jitter describes variation in transit time or arrival time between packets. Two streams with the same average latency can still have very different jitter:

- Stream A: packets arrive after roughly 20 ms, 20 ms, 20 ms, 20 ms.
- Stream B: packets arrive after roughly 5 ms, 35 ms, 12 ms, 28 ms.

Looking only at averages, the two streams appear similar; yet Stream B has uneven arrival timing. For real-time voice and video, high jitter makes playback engines struggle to keep a steady cadence.

### Jitter Has No Single Universal Formula

In practice, the term jitter can refer to:

- Variation between consecutive inter-arrival intervals.
- Variation in one-way delay.
- Variation in inter-packet delay.
- A jitter estimate per the RTP protocol.

Therefore, when reporting jitter, specify the calculation method, units, measurement window, and observation point. Do not compare two jitter numbers if tools use different definitions.

### Interarrival Variation in RTP

RTP defines an interarrival jitter estimate based on transit-time differences between consecutive packets. If \(S_i\) is the RTP timestamp of packet i and \(R_i\) is the arrival time converted to the same RTP clock units, transit time is:

\[
T_i = R_i - S_i
\]

Transit difference between two consecutive packets:

\[
D(i-1,i) = |T_i - T_{i-1}|
\]

The jitter estimate is smoothed over time, typically as:

\[
J_i = J_{i-1} + \frac{D(i-1,i)-J_{i-1}}{16}
\]

This is the RTP estimation method and is not identical to every jitter definition in network measurement tools. Sender and receiver wall clocks do not need absolute synchronization to compute this variation: constant clock offset cancels out when taking consecutive transit differences. However, RTP timestamps and arrival times must be converted accurately to the same clock scale; clock skew, sampling differences, and packet reordering still affect results.

### Jitter Buffers

Voice/video applications can use a jitter buffer to hold early-arriving packets and play them out at a steadier pace. A larger buffer absorbs more variation at the cost of higher latency. A smaller buffer lowers latency but risks underruns when packets arrive late.

Applications must balance:

- Acceptable latency.
- Network jitter level.
- Packet-loss concealment capability.
- Playback cadence and audio/video synchronization.

A jitter buffer does not fix the network; it trades added latency to dampen the impact of arrival-time variation.

## 7. Packet Loss

Packet loss occurs when sent packets fail to reach the destination or are not validly received. Packet loss rate over a measurement interval can be calculated as:

\[
\text{Loss rate} =
\frac{\text{lost packets}}{\text{sent packets}}
\times 100\%
\]

For example, sending 10,000 packets and missing 20 packets:

\[
\text{Loss rate} =
\frac{20}{10000}\times 100\%
= 0,2\%
\]

You must clarify how lost packets are counted. Packets arriving after a timeout, duplicate packets, and out-of-order packets may be classified differently by different tools.

### Causes of Packet Loss

- **Congestion:** queues fill up, forcing devices to drop packets.
- **Physical errors:** noise, attenuation, faulty cables or connectors, weak radio signals.
- **Buffer overflow:** insufficient buffers at NICs, switches, routers, or hosts.
- **Policing:** devices drop packets exceeding committed traffic rates.
- **Routing or misconfiguration:** packets enter invalid paths or are blocked by firewalls.
- **Host overload:** kernel or application fails to drain packets fast enough, dropping them at receive queues.
- **Wireless interference:** collisions, channel interference, roaming, or link-layer retransmissions.

Packet loss at one point does not necessarily share the same cause as loss at another point. Pinpoint the drop location before changing configurations.

### How TCP Reacts to Packet Loss

TCP provides a reliable byte stream. When loss is detected, TCP can retransmit segments. Congestion control typically adjusts the sending rate or congestion window in response to congestion signals. Consequently, packet loss can cause:

- Longer completion times due to retransmissions.
- Lower throughput due to congestion window reductions.
- Higher latency while waiting for loss detection and retransmission.
- Subsequent bytes held back from the application layer because TCP preserves byte-stream order.

TCP hides much packet loss from applications, yet the cost still appears in latency and throughput. Do not interpret "the application reported no errors" as meaning the network has no packet loss.

### UDP and Packet Loss

UDP does not automatically retransmit or guarantee packet order. If a datagram is lost, the application may simply never receive it. Real-time applications sometimes tolerate small losses to keep latency low; other applications implement their own retransmissions, FEC, or error recovery.

Not every UDP application tolerates packet loss. For example, a file transfer protocol over UDP still needs application-layer reliability if complete data is required.

### Packet Loss vs. Reordering

**Packet reordering** means packets arrive out of send order. It is not necessarily packet loss: a delayed packet may still show up afterward. TCP may observe out-of-order segments and wait or trigger duplicate ACKs/SACKs; UDP applications need sequence numbers to detect ordering.

Do not count every out-of-order packet as packet loss if the tool confirms they eventually arrived.

## 8. Relationships Among Latency, Jitter, Loss, and Throughput

These metrics influence one another:

- Queueing delay rises when links congest; long queues also raise latency and jitter.
- Full buffers cause packet loss.
- TCP retransmissions after loss reduce useful throughput and increase latency.
- High RTT can limit throughput if data windows are too small.
- High jitter degrades real-time applications even when average throughput is sufficient.
- Low overall loss occurring in bursts (burst loss) can be more damaging than the same loss rate spread evenly.

~~~mermaid
flowchart TD
    A["Network load increases"] --> B["Queues grow"]
    B --> C["Queueing delay / jitter increases"]
    B --> D["Buffers fill"]
    D --> E["Packet loss"]
    E --> F["TCP retransmissions / smaller congestion window"]
    F --> G["Goodput drops, latency increases"]
~~~

### Common Symptom Patterns

| Symptom | Possible causes | Metrics to inspect |
|---|---|---|
| Slow file downloads yet steady ping | Low throughput, small TCP window, slow server or storage | Goodput, throughput, RTT, TCP retransmissions |
| Ping spikes sharply under heavy load | Queueing delay or bufferbloat | Idle vs. loaded RTT, queue length |
| Audio distorted or choppy | Jitter or burst loss | Jitter, packet loss over time |
| Consistently high RTT | Distance, long paths, processing delay | Per-hop RTT, one-way delay if clocks synced |
| Fluctuating throughput | Congestion, Wi-Fi rate adaptation, competing flows | Windowed throughput, loss, retransmissions, signal quality |
| Only one application is slow | DNS, TLS, server, database, or application logic | Request-level tracing, per-stage handling time |

A single symptom is insufficient to conclude root cause. Measure across multiple layers and compare against baselines.

## 9. Congestion, Queues, and Bufferbloat

Congestion occurs when traffic arriving at a network resource exceeds its serving capacity over an interval. Routers or switches queue packets; when buffers fill, incoming packets may be dropped.

### Drop-Tail Queues

A drop-tail queue holds packets until the buffer is full and then drops newly arriving packets. It is simple, yet can cause:

- Large queueing delays when buffers are deep.
- Multiple flows throttling down simultaneously when loss occurs.
- Global synchronization under certain TCP conditions.
- Burst loss when the queue overflows.

### Bufferbloat

Bufferbloat occurs when buffers are excessively large and queues hold many packets for extended durations. Packets are not dropped immediately, yet latency surges under load. Users may observe fast file downloads while calls, games, or SSH feel sluggish.

### Active Queue Management (AQM)

AQM such as RED or modern mechanisms like CoDel/PIE attempt to manage queues before buffers fill completely by marking or dropping packets according to policy. The goal is to keep queueing delay bounded and signal congestion earlier.

ECN (Explicit Congestion Notification) allows devices to mark congestion instead of dropping packets, provided path components support it and are compatibly configured. ECN does not eliminate congestion; it provides a signal for senders to adjust.

### Traffic Shaping and Policing

- **Shaping:** smooths traffic by queuing and releasing packets at a predetermined rate.
- **Policing:** checks traffic against a policy and may drop or re-mark packets exceeding thresholds.

Shaping typically trades bursts for queueing delay; policing can increase loss if sources exceed limits. Both mechanisms serve different resource-management goals.

## 10. TCP, Windows, and Throughput Limits

TCP throughput is bounded by several limits:

- Bottleneck bandwidth.
- RTT.
- Congestion window (cwnd).
- Receive window (rwnd).
- Packet loss and congestion control.
- CPU, socket buffers, and application read/write speeds.

In an approximate model, throughput is bounded by:

\[
\text{TCP throughput} \lesssim
\min\left(
\text{bottleneck bandwidth},
\frac{\text{effective window}}{RTT}
\right)
\]

The effective window normally does not exceed the smaller of cwnd and rwnd. The formula ignores protocol overhead and does not fully capture modern congestion control algorithms, yet is useful for grasping the relationship between RTT, window size, and rate.

### Example of an Undersized Window

Suppose RTT is 100 ms and the effective window is only 64 KiB:

\[
\text{Throughput} \lesssim
\frac{65536 \times 8}{0,1}
\approx 5,24 \text{ Mbps}
\]

Even if the bottleneck link is 1 Gbps, the small window caps speed at roughly 5.24 Mbps in this model. To utilize the link, windows must be large enough relative to BDP.

### Congestion Control

TCP congestion control regulates bytes in flight based on signals from the network. Algorithms may use loss, RTT, ECN, or combinations of signals. When congestion is detected, senders typically reduce their sending rate to avoid overloading the network.

Do not blindly inflate buffers or disable congestion control to "speed up." Doing so can shift queueing delay and loss onto other flows.

## 11. MTU, Packet Size, and Fragmentation

MTU (Maximum Transmission Unit) is the maximum payload size of a frame or packet for a specific technology and network layer. Standard Ethernet typically has a 1500-byte IP MTU, though some paths support jumbo frames or have lower MTUs due to encapsulation.

If a packet exceeds a link's MTU:

- IPv4 may fragment if permitted and devices handle fragmentation.
- IPv6 routers do not fragment packets; senders may need Path MTU Discovery.
- If required ICMP messages are blocked, PMTUD can hit a black hole: connections start, yet large transfers hang or fail.

Overly small packets increase the ratio of header overhead to useful data. Overly large packets increase retransmission cost upon loss, hit MTU limits, or require fragmentation. The right size depends on protocol, path, and application.

### Serialization and Packet Size

At the same bandwidth, a larger packet incurs longer transmission delay than a smaller packet. Yet larger packets can reduce per-byte overhead. This is a trade-off between transfer efficiency, latency, and MTU compatibility.

## 12. Wi-Fi and Transmission Media

Wi-Fi shares a radio medium. The link rate displayed by a device is not guaranteed application throughput.

Wi-Fi throughput is affected by:

- Distance and signal attenuation.
- Interference from other networks or electronic devices.
- Number of clients contending for airtime.
- Channel, channel width, and frequency band.
- MIMO, modulation/coding rates, and client/AP capabilities.
- MAC-layer retransmissions.
- Roaming between access points.

A client with strong signal strength can still experience slow speeds if the channel is crowded. In Wi-Fi, airtime is a critical shared resource; a client at a low link rate consumes more airtime to send the same amount of data.

When investigating Wi-Fi, measure signal quality, retry rates, channel utilization, link rates, and application throughput together. Looking at signal bars alone is insufficient.

## 13. QoS and Traffic Prioritization

Quality of Service (QoS) is a collection of mechanisms to classify, mark, queue, and regulate traffic to meet distinct goals. For example, real-time voice is generally more sensitive to latency/jitter than background file downloads.

A high-level QoS pipeline:

1. Classify packets by application, port, address, or policy.
2. Apply markings such as DSCP if permitted.
3. Place packets into appropriate queues.
4. Schedulers decide which queue transmits first or receives weights.
5. Shaping/policing enforces rate limits per policy.

QoS does not create physical bandwidth. It allocates existing capacity according to objectives. Over-prioritizing one class can starve other classes; policies require bounds and fairness.

DSCP markings operate end-to-end only if devices along the path preserve and enforce matching policies. Some networks strip or overwrite DSCP; do not assume client-side markings receive priority across the public Internet.

## 14. Measuring With Network Tools

No single tool measures bandwidth, throughput, latency, jitter, and loss comprehensively. Choose tools according to the question.

### Ping

Ping sends ICMP Echo Requests and measures the time until Echo Replies arrive. It is useful for:

- Testing IP reachability.
- Observing RTT over time.
- Detecting packet loss in ICMP probes.

Ping does not directly measure application throughput. Some devices deprioritize or block ICMP, so missing ping replies do not necessarily prove TCP/UDP services are down.

Example on Linux/macOS:

~~~bash
ping -c 20 example.com
~~~

On Windows:

~~~powershell
ping -n 20 example.com
~~~

### Traceroute / tracert

Traceroute observes hops along a path by incrementing TTL or Hop Limit. It helps locate where latency jumps or paths shift.

Example:

~~~bash
traceroute example.com
~~~

On Windows:

~~~powershell
tracert example.com
~~~

A non-responding hop is not necessarily dropping transit traffic; routers may rate-limit or ignore ICMP probes. Compare multiple runs and inspect subsequent hops before concluding.

### iperf3

iperf3 measures throughput between two endpoints controlled by the tester. One machine runs as server:

~~~bash
iperf3 -s
~~~

Client tests TCP:

~~~bash
iperf3 -c 192.0.2.10 -t 30
~~~

Test UDP with a target send rate:

~~~bash
iperf3 -c 192.0.2.10 -u -b 50M -t 30
~~~

UDP tests can report throughput, jitter, and loss as implemented by the tool. An overly high target send rate can induce congestion itself; start moderately and step up. Ensure neither endpoint is bottlenecked by CPU, NIC, or firewalls.

### Application-Layer Tools

For HTTP or RPC, measure:

- DNS lookup time.
- TCP connect time.
- TLS handshake time.
- Time to first byte (TTFB).
- Time to receive the full response.
- Payload size and goodput.
- Retry counts and timeout errors.

Distributed tracing separates time across client, proxy, service, and database. If RTT is low while TTFB is high, the cause may lie in server processing or dependencies rather than the network link.

### Packet Capture

Wireshark or tcpdump reveals retransmissions, duplicate ACKs, out-of-order segments, handshakes, and inter-packet timing. Captures must be placed at appropriate points with synchronized clocks when comparing two ends.

Do not share captures containing sensitive payloads or credentials without filtering and access controls.

## 15. Example: Investigating a Slow Connection

A user reports slow file downloads from a server. Their Internet plan advertises 500 Mbps bandwidth, yet the browser downloads at only about 8 MB/s.

Investigation workflow:

1. Verify units: 8 MB/s corresponds to roughly 64 Mbps, not 8 Mbps.
2. Measure throughput between client and server with iperf3 to isolate application limits from link limits.
3. Measure RTT while idle and under load to detect queueing delay/bufferbloat.
4. Check TCP retransmissions and packet loss.
5. Check TCP windows, RTT, and BDP to see whether windows cap throughput.
6. Check server CPU, disk reads, and rate limits.
7. Compare results over another network path to isolate whether the bottleneck sits in the LAN, ISP, or server.

Hypothetical results:

| Measurement | Result |
|---|---:|
| Plan access bandwidth | 500 Mbps |
| Idle RTT | 18 ms |
| Loaded RTT | 220 ms |
| iperf3 TCP | 70 Mbps |
| Browser goodput | 64 Mbps |
| TCP retransmissions | Elevated under load |

A steep RTT jump under load suggests queueing delay. iperf3 throughput and browser goodput are close, suggesting the server may not be the primary bottleneck. Inspect routers/buffers and loss along the path. This remains an evidence-backed hypothesis, not a final conclusion.

## 16. Common Misconceptions

- **Bandwidth equals throughput:** bandwidth is capacity or a link limit; throughput is the measured rate.
- **Throughput equals goodput:** throughput can include overhead and retransmissions; goodput focuses on useful application data.
- **Mbps equals MB/s:** a byte has 8 bits; convert units before comparing.
- **High bandwidth implies low latency:** bandwidth affects transmission delay and capacity, whereas propagation delay depends on distance and medium.
- **RTT equals twice one-way latency:** paths can be asymmetric and servers may process before replying.
- **Jitter is packet loss:** jitter is timing variation; loss is packets not received.
- **Ping measures Internet speed:** ping primarily measures RTT and loss of ICMP probes, not application throughput.
- **Missing traceroute replies prove that hop drops traffic:** routers may skip probe replies while still forwarding packets.
- **TCP never loses packets because it retransmits:** retransmission masks some loss yet raises latency and reduces throughput.
- **Bigger buffers are always better:** oversized buffers hold packets too long and create bufferbloat.
- **QoS creates extra bandwidth:** QoS prioritizes and distributes existing resources.
- **Wi-Fi link rate equals file download speed:** actual throughput depends on airtime, contention, retries, and overhead.
- **One measurement is enough to conclude:** multiple measurements, timestamps, and measurement points are required.

## 17. Network Quality Evaluation Workflow

When evaluating a connection or application, follow this order:

1. **Define the goal:** file transfer, voice/video, gaming, RPC, or data replication?
2. **Identify measurement points:** client, gateway, server, NIC, or between two services?
3. **Specify units:** bits/s or bytes/s; ms or s; percentage or packet count.
4. **Measure baseline:** throughput, RTT, jitter, and loss under low load.
5. **Measure under load:** observe queueing delay, p95/p99, retransmissions, and throughput.
6. **Separate layers:** link, IP, TCP/UDP, and application.
7. **Locate bottlenecks:** weakest link, TCP window, CPU, storage, queues, or Wi-Fi airtime.
8. **Test one controlled change:** vary one parameter and re-measure the same workload.
9. **Check side effects:** did improving throughput raise latency/jitter or starve another traffic class?
10. **Record results:** timestamp, topology, versions, configuration, stream count, payload size, and measurement method.

### Choosing Metrics by Application Type

| Application | Typically key metrics | Reason |
|---|---|---|
| File transfer / backup | Goodput, throughput, loss, retransmissions | Needs large volumes transferred accurately. |
| VoIP / video call | Latency, jitter, burst loss | Real-time interaction is sensitive to late arrivals. |
| Online gaming | RTT, jitter, loss | Fast, steady responsiveness matters more than huge throughput. |
| Video streaming | Steady throughput, loss, startup latency | Needs sufficient data to sustain playback buffers. |
| Inter-service RPC | p95/p99 latency, loss, connection setup, timeouts | Chained calls can amplify tail latency. |
| Replication | Throughput, RTT, loss, backlog/lag | Needs continuous transfer keeping up with the source. |

## 18. Self-Check

1. How does bandwidth differ from throughput and goodput?
2. Why does a 100 Mbps link not guarantee an application downloads at 12.5 MB/s?
3. How long does serialization take for a 1,500-byte packet on a 100 Mbps link?
4. What factors does propagation delay depend on?
5. Distinguish one-way latency from RTT.
6. How does queueing delay grow as a link nears saturation?
7. What is the BDP in bits and bytes for a 100 Mbps, 40 ms RTT connection?
8. Why can a small TCP window limit throughput on a high-speed path?
9. How does jitter differ from average latency?
10. How does a jitter buffer reduce jitter impact and what is the trade-off?
11. Which layers or devices can cause packet loss?
12. How does TCP handle packet loss and why do retransmissions still affect applications?
13. How does packet reordering differ from packet loss?
14. What symptoms does bufferbloat produce as network load rises?
15. How do shaping and policing differ in handling excess traffic?
16. Why cannot QoS create extra physical bandwidth?
17. Which different aspects do ping and iperf3 measure?
18. When RTT is low but TTFB is high, which components should be investigated?

If you can distinguish these five metrics, compute transmission delay and BDP, explain how TCP reacts to loss, and select measurement tools by symptom, you have the foundation to evaluate network performance instead of relying on a single speed figure.

## Conclusion

Bandwidth describes transmission capacity, throughput measures the actual data rate passing a measurement point, and goodput measures useful application data received. Latency reflects transit and processing time; jitter reflects arrival-time variation; packet loss reflects packet delivery reliability. These metrics interact through queuing, congestion control, retransmissions, TCP windows, and transmission medium characteristics.

Diagnosing a network requires identifying the right measurement points, units, and traffic type; measuring both idle and loaded states; isolating layers; and tracking tail percentiles rather than looking only at averages. Ping, traceroute, iperf3, packet captures, and application tracing complement each other. No single measurement alone suffices to evaluate overall network quality.
