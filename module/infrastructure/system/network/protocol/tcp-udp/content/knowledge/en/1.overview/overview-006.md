# Bandwidth, Throughput, Latency, RTT, and Jitter

When evaluating a network connection, asking "is the network fast or slow?" is usually not specific enough. A link can have high bandwidth yet respond slowly; it may transfer files very well while voice calls stutter; or it may have low RTT when idle but spike sharply when multiple devices download data simultaneously. To diagnose accurately, five concepts must be distinguished: **bandwidth, throughput, latency, round-trip time (RTT), and jitter**.

In the TCP/UDP module, these metrics help explain why TCP can achieve low speeds on a high-RTT link, why UDP suits certain real-time applications, and why looking solely at link speed or `ping` results is insufficient to judge network quality.

After this lesson, you will be able to:

- Distinguish a link's maximum capacity from the amount of data actually transferred.
- Explain the components that make up latency and how RTT is measured.
- Recognize how jitter affects voice, video, and online games.
- Relate RTT, packet loss, TCP windows, and congestion control to throughput.
- Select appropriate tools and measurement methods to isolate issues.

## 1. Five Concepts to Distinguish

| Concept | Meaning | Question It Answers |
|---|---|---|
| Bandwidth | Maximum transmission capacity or nominal speed of a link under defined conditions | How many bits per second can the link carry? |
| Throughput | Actual amount of data passing a point within a time interval | How much data per second is currently being transferred? |
| Latency | Time taken for data to travel from sender to receiver | How long does a packet take to reach its destination? |
| RTT | Time from sending a packet or request until receiving its corresponding reply | How long does one send-and-receive round trip take? |
| Jitter | Variation in latency across packets or measurements | Is packet arrival timing consistent? |

These metrics are related but not interchangeable. Bandwidth and throughput are typically expressed in bits per second; latency, RTT, and jitter are typically expressed in milliseconds (ms).

### 1.1. Bandwidth

Bandwidth describes the data-carrying capacity of a link. In practice, people often use this term for the nominal speed of a network port or service plan, such as 100 Mb/s, 1 Gb/s, or 10 Gb/s. This is the limit or capacity of a link segment, not a guarantee that an application will always achieve that exact rate.

Think of a water pipe. The pipe's diameter determines the maximum volume of water that can flow through in a given time. Bandwidth is analogous to link capacity: a 1 Gb/s link has a higher nominal capacity than a 100 Mb/s link.

Units must be read accurately:

- `b` is bit; `B` is byte. One byte equals 8 bits.
- `Mb/s` is megabits per second; `MB/s` is megabytes per second.
- Under the decimal conversion commonly used for network speeds, 1 Mb/s = 1,000,000 bits/s and 1 GB = 1,000,000,000 bytes.
- A speed of 80 Mb/s corresponds to a maximum of roughly 10 MB/s before accounting for overhead and factors that reduce application speed.

Thus, when one tool reports 80 Mb/s while a file download dialog reports roughly 10 MB/s, the two numbers may be describing the same speed in two different units.

End-to-end bandwidth is also limited by the narrowest link along the path. For example, if a computer has a 1 Gb/s port but the Wi-Fi link, switch, router, or Internet segment at one hop only achieves 100 Mb/s, the end-to-end rate cannot sustain 1 Gb/s.

### 1.2. Throughput and Goodput

**Throughput** is the actual amount of data transmitted past a point per unit of time. If a link has a nominal bandwidth of 1 Gb/s but a measurement transfers only 620 Mb/s, the observed throughput is roughly 620 Mb/s.

Throughput is usually lower than bandwidth for several reasons:

- Multiple flows or devices share the link.
- Packets contain headers from Ethernet, IP, TCP/UDP, and other layers; not every bit on the wire is application data.
- TCP must handle ACKs, retransmissions upon packet loss, and send/receive window limits.
- Congestion, Wi-Fi interference, physical errors, CPU limits, memory limits, or disk read/write speeds reduce transfer rates.
- The server or service at the far end may enforce its own rate limit.

**Goodput** is the rate of useful application data, typically excluding headers, control data, and retransmitted data. For example, a network interface counter might record 100 Mb/s, while the application receives only 92 Mb/s of useful payload. When comparing tools, check which layer they measure throughput at.

One should not conclude a link "fails to meet its bandwidth" from a single file download. Identify the measurement point, protocol, target server, time of test, and devices sharing the link.

### 1.3. Latency

Latency is the time interval required for data to travel from source to destination. One-way latency depends on the route, physical distance, device processing speed, and queueing conditions along the network.

Latency across a network hop can be broken down into four main components:

1. **Processing delay:** time for a router, switch, or host to inspect headers, look up the routing table, and decide how to handle the packet.
2. **Queuing delay:** time a packet waits in a queue when the outgoing port is busy. This component often spikes sharply when the link is heavily loaded.
3. **Transmission delay:** time required to push all bits of the packet onto the link.
4. **Propagation delay:** time required for the signal to travel through the transmission medium.

Two simple formulas help distinguish transmission delay from propagation delay:

\[
d_{transmission} = \frac{L}{R}
\]

Where `L` is the packet size in bits and `R` is the link speed in bits/second.

\[
d_{propagation} = \frac{D}{S}
\]

Where `D` is the path length and `S` is the signal propagation speed in that medium.

For example, pushing a 1,500-byte packet onto a 10 Mb/s link takes roughly 1.2 ms (excluding other overhead). If that same packet crosses a 1 Gb/s link, transmission time is only about 0.012 ms. However, increasing link speed does not eliminate geographical distance: signals still need time to travel from Vietnam to a server in Europe.

End-to-end latency is the sum of these components across all hops, plus processing time at intermediate systems and the destination host. Long routes, overloaded devices, or deep queues can all increase latency.

### 1.4. RTT (Round-Trip Time)

RTT is the time from when a sender transmits a packet/request until it receives the corresponding response. With a `ping` measurement, RTT is typically measured from sending an Echo Request to receiving an Echo Reply. RTT includes the forward path, processing time at the remote end, and the return path.

If one-way latency is 20 ms in both directions and response processing time is negligible, RTT is approximately 40 ms. However, the forward and return paths can differ, so one should not always divide RTT by two and treat it as an exact one-way latency.

RTT is critical for TCP. TCP needs ACKs to confirm data arrival; RTT affects the duration of one send-and-acknowledge cycle. As RTT increases, a connection with a small data window may not keep enough data in flight on the wire to utilize the available bandwidth.

RTT can also vary with load. If `ping` is 18 ms on an idle network but jumps to 180 ms during a large file download, queues at the router or modem may be accumulating too much data. This phenomenon is commonly called *bufferbloat*.

### 1.5. Jitter

Jitter describes the variation in latency across packets or measurements. For instance, UDP packets are sent steadily every 20 ms, yet arrive after 25 ms, 26 ms, 48 ms, and 27 ms respectively. Arrival timing is inconsistent; the third packet is delayed significantly more than the others.

In a simple measurement, one can observe the variation in latency between two consecutive packets:

\[
J_i = |D_i - D_{i-1}|
\]

Where `D_i` is the latency of the `i`-th packet. Different tools and protocols may aggregate jitter differently, such as using a moving average or variation statistics over a measurement window. Therefore, check a tool's specific definition when reading reports.

High jitter is especially disruptive for real-time audio, video, and gaming applications. These applications typically receive data in a timed stream. They use a **jitter buffer** to hold a small amount of data, reorder it, and play it back smoothly. A larger buffer can make audio steadier but also increases end-to-end latency. If packets arrive too late or exceed buffer capacity, the application may drop packets, produce audio dropouts, or cause video stuttering.

Low jitter does not mean low latency. A path that consistently takes 120 ms to deliver packets can have low jitter if latency is stable; a path averaging 25 ms that swings between 20 ms and 90 ms can deliver a worse experience for interactive voice.

## 2. How Do the Metrics Affect One Another?

### 2.1. High Bandwidth Does Not Guarantee Low RTT

Bandwidth describes data-carrying capacity, whereas RTT describes the time for one send/receive round trip. These two quantities are conceptually independent.

For example:

- A server in the same city over a 100 Mb/s link may respond in 5 ms.
- A server on another continent over a 10 Gb/s link may still have an RTT of 180 ms due to distance and routing path.

The second link has much higher bandwidth but is not necessarily better suited for operations needing instant responsiveness. Conversely, downloading a large file can benefit from high bandwidth even with a relatively large RTT.

### 2.2. RTT, TCP Windows, and Bandwidth-Delay Product (BDP)

TCP can send substantial data before receiving an ACK, but the amount of data allowed in flight is bounded by the receive window and the congestion window. One way to estimate the in-flight data limit on a path is:

\[
BDP = Bandwidth \times RTT
\]

BDP (*Bandwidth-Delay Product*) indicates how much data must be in flight on the wire to fill a link at a given rate over one RTT. Use consistent units: bits/s multiplied by seconds yields bits.

For example, a 100 Mb/s link with a 40 ms RTT has:

\[
100,000,000 \times 0.04 = 4,000,000\ bits
\]

That is roughly 500,000 bytes, or approximately 500 kB in decimal units. If the effective TCP window only allows 64 kB of in-flight data, the connection cannot fully utilize the 100 Mb/s link even without any other congestion. TCP Window Scaling allows larger windows when needed.

This explains why a TCP connection over a long-distance network can achieve low speed even when a path bandwidth test shows high capacity. RTT, windows, packet loss, and the congestion control algorithm must be considered together.

### 2.3. Packet Loss and TCP Congestion Control

TCP provides a reliable, ordered byte stream. When data loss is detected, TCP can retransmit. Detecting loss and retransmitting ensures the application receives complete data, but increases completion time and consumes additional bandwidth.

TCP also adjusts its sending rate via congestion control. When the network shows signs of congestion, the congestion window may be reduced to avoid worsening queues and packet loss. Consequently, even a small packet loss rate can substantially reduce TCP throughput, especially on high-RTT links.

Flow control and congestion control address two different problems:

- **Flow control** protects the receiver from being sent data faster than it can accept and process.
- **Congestion control** regulates the amount of data injected into the network to limit congestion along the path.

When measuring TCP, low throughput may be caused by the receive window, congestion window, RTT, packet loss, or server-side limits; not everything can be blamed on link bandwidth.

### 2.4. UDP and Real-Time Requirements

UDP sends independent datagrams and does not natively provide acknowledgments, retransmission, ordering, or congestion control like TCP. Therefore, UDP applications can avoid some latency from waiting on retransmissions and prior data, but must decide how to handle packet loss, ordering, and sending rate when needed.

Voice and online games often prioritize fresh data arriving on time over waiting for a lost older packet to be retransmitted. An audio packet past its playback time may no longer have value. However, UDP does not make the network faster by itself and does not guarantee low jitter. Sending beyond link capacity with UDP can induce packet loss and degrade application quality.

Some applications pair UDP with custom mechanisms for rate control, packet numbering, jitter estimation, error correction, or selective retransmission. When evaluating an application, examine the application-layer protocol above UDP, not just the transport protocol name.

## 3. Examples of Choosing Metrics by Application Type

| Scenario | Metrics to Watch | Why |
|---|---|---|
| Large file transfer or backup | Throughput/goodput, bandwidth, RTT, packet loss | Needs to move large amounts of useful data; TCP and RTT can limit speed. |
| Voice call or video conferencing | One-way latency, jitter, packet loss | Late or uneven audio causes dropouts; buffers can only absorb a limited amount of jitter. |
| Online gaming | RTT, jitter, packet loss | Delayed and fluctuating responses make gameplay feel inconsistent. |
| API or website | RTT, server processing time, throughput under load | Each round trip incurs RTT cost; a slow server also increases response time. |
| Video on demand streaming | Steady throughput, packet loss, startup latency | Buffering absorbs short variations, but sustained throughput must cover the video bitrate. |

For example, a link with 300 Mb/s download throughput, 35 ms RTT, and low jitter can be great for video streaming and file downloads. Yet if RTT jumps to 250 ms under heavy load, concurrent interactive calls may lag even while download speed stays high. That is a sign to inspect router queues and traffic management.

## 4. Measuring and Observing in Practice

No single tool measures all five metrics. Choose measurements that match the question being asked, and test on the same network path at the same time when comparing results.

### 4.1. `ping`: RTT, Variation, and Packet Loss

On Linux or macOS:

```bash
ping -c 20 example.com
```

On Windows:

```powershell
ping -n 20 example.com
```

Output typically shows per-probe RTT, packets sent/received, packet loss percentage, and min/avg/max statistics. A large gap between min and max may suggest jitter or fluctuating queues, but inspect the sample series and exact calculation rather than treating max-min spread as a standard jitter definition.

`ping` uses ICMP Echo. Some hosts or network devices rate-limit, deprioritize, or block ICMP. Thus, a failed ping does not always prove the target TCP/UDP service is unreachable; a successful ping also does not guarantee the application works properly.

### 4.2. `traceroute` or `tracert`: Inspecting Hops

Linux/macOS:

```bash
traceroute example.com
```

Windows:

```powershell
tracert example.com
```

The tool displays hops along the path and probe response times. It helps identify which segment experiences a sharp latency increase or route change. An unresponsive hop may simply be filtering or rate-limiting probes; if subsequent hops respond normally, you cannot conclude that hop is dropping application traffic.

`mtr` combines the idea of traceroute with repeated probes, which is useful for observing latency and packet loss over time:

```bash
mtr -rw example.com
```

When reading output, pay attention to whether packet loss persists at subsequent hops and at the destination. Packet loss appearing only at one intermediate hop without appearing at later hops is often due to the device rate-limiting probe responses.

### 4.3. `iperf3`: TCP Throughput and UDP Load

`iperf3` measures performance between two endpoints you control. On the server:

```bash
iperf3 -s
```

On the client to measure TCP for 30 seconds:

```bash
iperf3 -c 192.0.2.10 -t 30
```

To measure in the reverse direction:

```bash
iperf3 -c 192.0.2.10 -R -t 30
```

To test UDP at a target send rate of 20 Mb/s:

```bash
iperf3 -c 192.0.2.10 -u -b 20M -t 30
```

In UDP mode, read the send rate, receive rate, jitter, and lost datagram count in the report. The `-b` flag sets the target send rate; it does not prove the path can sustain receiving at that rate. You can step up the load in an authorized test environment to find the threshold where packet loss begins.

For meaningful results, both endpoints must have sufficient CPU capacity, use a path representative of the real application, and not be throttled by firewalls or server configuration. Do not run heavy load tests on production networks without permission, as the test itself can cause congestion for others.

### 4.4. `ss`, `tcpdump`, and Wireshark

On Linux, `ss` can display TCP socket info and several connection metrics:

```bash
ss -ti
```

Depending on version and permissions, output may include estimated RTT, retransmissions, TCP state, and window information. This is useful data for inspecting a specific connection rather than measuring only ICMP.

`tcpdump` can capture packets for analysis:

```bash
sudo tcpdump -i eth0 -nn host 192.0.2.10
```

You can save a capture and open it in Wireshark to inspect packet arrival times, TCP handshakes, ACKs, retransmissions, spacing between UDP datagrams, and anomalies. When comparing timestamps across both ends, pay attention to clock synchronization; timestamps on one host reflect only observation times on that host.

Captures may contain IP addresses, hostnames, metadata, and unencrypted application data. Only capture on systems you are authorized to inspect, and protect capture files as sensitive operational data.

## 5. Troubleshooting Workflow for Slow or Unstable Networks

A practical workflow helps avoid jumping to conclusions from a single number:

1. **Define the symptom and measurement point.** Which application is affected? Only one host or many? Internal network or Internet? Continuously slow or only under heavy load?
2. **Measure an idle baseline.** Record RTT, packet loss, and throughput to an appropriate test host.
3. **Measure under load.** Repeat ping while running a TCP test or file transfer. If RTT spikes sharply under load, inspect router/modem queues and bufferbloat.
4. **Compare both directions.** Run forward and reverse tests to uncover asymmetric limits, such as upload being weaker than download.
5. **Inspect the route and per-hop behavior.** Use traceroute or mtr to spot route changes and anomalous segments; do not draw conclusions from a single unresponsive hop.
6. **Examine protocol metrics.** For TCP, check retransmissions, RTT, and windows; for UDP, check jitter, send/receive rates, and datagram loss.
7. **Check the endpoints.** Inspect CPU, Wi-Fi, drivers, cables, NIC ports, server load, and application limits.

The following table suggests initial investigation directions:

| Observation | Possibilities to Check |
|---|---|
| High nominal bandwidth but low throughput | Congested link, multiple users sharing, server/CPU/disk limits, overhead, or TCP tuning. |
| High RTT even when idle | Geographical distance, long routing path, intermediate processing, or satellite/cellular link. |
| RTT spikes only under load | Overly deep queues, bufferbloat, overloaded router/modem, or unsuitable QoS policy. |
| TCP shows many retransmissions and reduced throughput | Packet loss, link errors, Wi-Fi interference, congestion, or unstable path. |
| Acceptable average RTT but high jitter | Fluctuating queues, Wi-Fi interference, competing load, or route changes. |
| Good ping but application remains slow | Slow server processing, DNS/TLS, multiple round trips, application limits, or ICMP not representative of real flows. |
| UDP loses packets as send rate increases | Send rate exceeds path/receiver capacity, full queues, or packet loss along the route. |

Rows in this table are hypotheses to test, not automatic conclusions. Confirm them with measurements on the application flow or packet captures when needed.

## 6. Common Misconceptions

- **"A 1 Gb/s Internet plan means every application always gets 1 Gb/s."** Nominal bandwidth does not guarantee end-to-end throughput; network segments, devices, and servers can all impose limits.
- **"Low ping means file downloads will be fast."** Low RTT helps interactive round trips respond quickly, but throughput also depends on bandwidth, TCP windows, packet loss, and endpoint capacity.
- **"RTT is the same as one-way latency."** RTT includes both the forward and return paths plus response processing time; the two directions can be asymmetric.
- **"Jitter just means high ping."** Jitter is variation. High yet stable latency can still have low jitter.
- **"UDP is fast and never loses packets."** UDP reduces built-in transport reliability mechanisms, but datagrams can still be delayed, reordered, or dropped on the network.
- **"A traceroute hop showing packet loss is causing packet loss."** Intermediate devices may rate-limit probe replies while still forwarding normal traffic properly.
- **"A speed test represents the speed of every connection."** Results depend on the test server, stream count, protocol, timing, and the network path to that server.

## 7. Self-Check

**Scenario 1:** A link has a nominal bandwidth of 200 Mb/s. During a file download, the application receives only 12 MB/s. Does this number necessarily mean the link is faulty?

**Hint:** 12 MB/s equals roughly 96 Mb/s before accounting for how the tool calculates data. Check units, overhead, stream count, source server, shared devices, and endpoint limits before concluding.

**Scenario 2:** Idle `ping` shows an average RTT of 22 ms. During an upload, RTT jumps to 220 ms and voice calls stutter. What should be checked?

**Hint:** Load-induced latency spikes suggest queue buildup. Measure RTT and throughput concurrently under load, check whether upload is saturated, and inspect queue management/QoS settings on the router.

**Scenario 3:** A steady UDP stream reports high jitter and datagram loss. Is increasing the sending rate a fix?

**Hint:** Do not increase the rate without finding the cause. Lower the sending rate to find the stability threshold, identify where packet loss occurs, and check whether the application has appropriate bitrate adaptation, buffering, or error correction.

## Conclusion

Bandwidth indicates transmission capacity, throughput indicates actual achieved transfer, latency indicates one-way travel time, RTT measures one send/receive round trip, and jitter indicates arrival-time stability. When analyzing TCP, place RTT and packet loss alongside the receive window, congestion window, and retransmissions. For UDP, observe send/receive rates, jitter, and datagram loss. Combining `ping`, `traceroute`/`mtr`, `iperf3`, `ss`, and packet analysis helps determine whether the problem lies in the link, queues, protocol, or endpoints.
